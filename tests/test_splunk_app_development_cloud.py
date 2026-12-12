from __future__ import annotations

import json
import hashlib
from io import BytesIO
from urllib.error import HTTPError
from pathlib import Path
from types import SimpleNamespace

import pytest

import importlib.util
import subprocess


_MODULE = Path(__file__).parents[1] / "skills/splunk-app-development/scripts/cloud.py"
_SPEC = importlib.util.spec_from_file_location("splunk_app_development_cloud", _MODULE)
assert _SPEC and _SPEC.loader
cloud = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(cloud)


def make_project(tmp_path: Path, *, target: str = "dual") -> tuple[Path, Path]:
    project = tmp_path / "project"
    project.mkdir()
    (project / "project.json").write_text(
        json.dumps({"app_id": "demo_app", "version": "1.0.0", "target": target}),
        encoding="utf-8",
    )
    package = tmp_path / "demo_app-1.0.0.tgz"
    package.write_bytes(b"package bytes")
    package_sha = hashlib.sha256(package.read_bytes()).hexdigest()
    evidence = project / "evidence" / "local" / package_sha / target
    evidence.mkdir(parents=True)
    evidence_path = evidence / "appinspect.json"
    evidence_path.write_text(
        json.dumps(
            {
                "reports": [
                    {
                        "app_package_id": "demo_app",
                        "app_version": "1.0.0",
                        "summary": {"success": 1, "failure": 0, "error": 0},
                        "groups": [
                            {
                                "name": "check_app",
                                "checks": [{"name": "ok_0", "result": "success"}],
                            }
                        ],
                    }
                ]
            }
        ),
        encoding="utf-8",
    )
    report_sha = hashlib.sha256(evidence_path.read_bytes()).hexdigest()
    (evidence / "inspection.json").write_text(
        json.dumps(
            {
                "app_id": "demo_app",
                "version": "1.0.0",
                "target": target,
                "sha256": package_sha,
                "report_sha256": report_sha,
                "exceptions": {},
            }
        ),
        encoding="utf-8",
    )
    return project, package


def test_verified_package_requires_matching_appinspect_digest(tmp_path: Path) -> None:
    project, package = make_project(tmp_path)
    metadata = cloud.verified_package(project, package)
    assert metadata["app_id"] == "demo_app"
    assert len(metadata["sha256"]) == 64

    inspection = next((project / "evidence" / "local").glob("*/dual/inspection.json"))
    data = json.loads(inspection.read_text(encoding="utf-8"))
    data["sha256"] = "0" * 64
    inspection.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(ValueError, match="does not match"):
        cloud.verified_package(project, package)


def test_enterprise_only_is_rejected_before_mutation(tmp_path: Path, capsys) -> None:
    project, package = make_project(tmp_path, target="enterprise-only")
    assert (
        cloud.main(
            [
                "--project",
                str(project),
                "--package",
                str(package),
                "--stack",
                "example",
                "--experience",
                "victoria",
                "--environment",
                "nonproduction",
                "--scope",
                "all",
                "--opt-in",
            ]
        )
        == 2
    )
    assert "Enterprise-only" in capsys.readouterr().err


def test_dry_run_requires_local_target_search_head(tmp_path: Path, capsys) -> None:
    project, package = make_project(tmp_path)
    assert (
        cloud.main(
            [
                "--project",
                str(project),
                "--package",
                str(package),
                "--stack",
                "example",
                "--experience",
                "victoria",
                "--environment",
                "nonproduction",
                "--scope",
                "local",
                "--dry-run",
            ]
        )
        == 2
    )
    assert "target-search-head" in capsys.readouterr().err


def test_dry_run_has_private_package_guard_and_no_restart(
    tmp_path: Path, capsys
) -> None:
    project, package = make_project(tmp_path)
    assert (
        cloud.main(
            [
                "--project",
                str(project),
                "--package",
                str(package),
                "--stack",
                "example",
                "--experience",
                "victoria",
                "--environment",
                "nonproduction",
                "--scope",
                "all",
                "--dry-run",
            ]
        )
        == 0
    )
    output = json.loads(capsys.readouterr().out)
    assert output["operation"] == "install"
    assert output["status"] == "planned"


def test_installer_exposes_private_selector_and_uploaded_is_pending() -> None:
    installer = (
        Path(__file__).parents[1] / "skills/splunk-app-install/scripts/install_app.sh"
    )
    result = subprocess.run(
        ["bash", str(installer), "--help"], capture_output=True, text=True, check=True
    )
    assert "--private-package-only" in result.stdout
    rejected = subprocess.run(
        ["bash", str(installer), "--private-package-only", "--source", "splunkbase"],
        capture_output=True,
        text=True,
    )
    assert rejected.returncode != 0
    assert "requires a local or remote package" in rejected.stdout + rejected.stderr
    source = installer.read_text(encoding="utf-8")
    assert "uploaded|pending|installing" in source
    assert "PRIVATE_PACKAGE_ONLY" in source
    function = source.split("cloud_prefer_splunkbase_for_known_package()", 1)[1].split(
        "# Accept flags", 1
    )[0]
    assert function.index("PRIVATE_PACKAGE_ONLY") < function.index(
        'SOURCE="splunkbase"'
    )


def test_pending_journal_never_reposts(tmp_path: Path, monkeypatch, capsys) -> None:
    project, package = make_project(tmp_path)
    monkeypatch.setattr(cloud, "_hosted", lambda *a: {"request_id": "req-1"})
    monkeypatch.setattr(cloud, "_read_token", lambda *a: "dummy")
    observations = iter(
        [None, None, {"name": "demo_app", "status": "installed", "version": "1.0.0"}]
    )
    monkeypatch.setattr(cloud, "acs_readback", lambda *a, **k: next(observations))
    writes = []

    def submit(*a, **kw):
        writes.append(a)
        return {"name": "demo_app", "status": "uploaded"}

    monkeypatch.setattr(cloud, "acs_request", submit)
    args = [
        "--project",
        str(project),
        "--package",
        str(package),
        "--stack",
        "example",
        "--experience",
        "victoria",
        "--environment",
        "nonproduction",
        "--scope",
        "all",
        "--poll-attempts",
        "1",
        "--opt-in",
        "--accept-acs-legal",
    ]
    assert cloud.main(args) == 3
    assert cloud.main(args) == 0
    assert len(writes) == 1


@pytest.mark.parametrize("failure", ["truncated", "http408"])
def test_ambiguous_acs_response_preserves_journal(
    tmp_path: Path, monkeypatch, capsys, failure
) -> None:
    project, package = make_project(tmp_path)
    monkeypatch.setattr(cloud, "_hosted", lambda *a: {"request_id": "req-1"})
    monkeypatch.setattr(cloud, "_read_token", lambda *a: "dummy")
    attempts = []
    readbacks = iter(
        [None, None, {"name": "demo_app", "status": "installed", "version": "1.0.0"}]
    )

    def accepted_then_unreadable(request, **kwargs):
        if request.get_method() == "GET":
            observation = next(readbacks)
            if observation is None:
                raise HTTPError(
                    request.full_url,
                    404,
                    "Not found",
                    {},
                    BytesIO(b'{"code":"404-app-not-found"}'),
                )
            return BytesIO(json.dumps(observation).encode())
        attempts.append(request.data.read())
        if failure == "http408":
            raise HTTPError(request.full_url, 408, "Timeout", {}, None)
        return BytesIO(b'{"appID":')

    monkeypatch.setattr(cloud, "_open", accepted_then_unreadable)
    args = [
        "--project",
        str(project),
        "--package",
        str(package),
        "--stack",
        "example",
        "--experience",
        "victoria",
        "--environment",
        "nonproduction",
        "--scope",
        "all",
        "--poll-attempts",
        "1",
        "--opt-in",
        "--accept-acs-legal",
    ]
    assert cloud.main(args) == 2
    assert (
        "unreadable" if failure == "truncated" else "408"
    ) in capsys.readouterr().err
    # The second invocation sees the submitting receipt and refuses to POST.
    assert cloud.main(args) == 2
    assert "uncertain outcome" in capsys.readouterr().err
    assert cloud.main(args) == 0
    assert attempts == [package.read_bytes()]


def test_acs_identity_accepts_documented_app_id_field(tmp_path, monkeypatch):
    project, package = make_project(tmp_path)
    monkeypatch.setattr(cloud, "_hosted", lambda *a: {})
    monkeypatch.setattr(cloud, "_read_token", lambda *a: "dummy")
    monkeypatch.setattr(cloud, "verified_runtime", lambda *a, **k: {})
    observations = iter(
        [
            None,
            {"appID": "demo_app", "status": "installed", "version": "1.0.0"},
        ]
    )
    monkeypatch.setattr(cloud, "acs_readback", lambda *a, **k: next(observations))
    monkeypatch.setattr(
        cloud,
        "acs_request",
        lambda *a, **k: {"appID": "demo_app", "status": "installed"},
    )
    args = [
        "--project",
        str(project),
        "--package",
        str(package),
        "--stack",
        "example",
        "--experience",
        "victoria",
        "--environment",
        "nonproduction",
        "--scope",
        "all",
        "--poll-attempts",
        "1",
        "--opt-in",
        "--accept-acs-legal",
    ]
    assert cloud.main(args) == 0


def test_acs_identity_rejects_conflicting_name_and_app_id():
    with pytest.raises(ValueError, match="conflicting app identities"):
        cloud._response_app_id({"name": "demo_app", "appID": "other_app"})


def test_readback_rejects_successful_empty_json(tmp_path, monkeypatch):
    class Response:
        def __enter__(self):
            return self

        def __exit__(self, *_):
            pass

        def read(self):
            return b"{}"

    monkeypatch.setattr(cloud, "_read_token", lambda *a: "dummy")
    monkeypatch.setattr(cloud, "_open", lambda *a, **k: Response())
    with pytest.raises(ValueError, match="invalid app status"):
        cloud.acs_readback(
            "stack", "victoria", "demo_app", scope="all", target_search_head=""
        )


def test_readback_retries_short_rate_limit_once(tmp_path, monkeypatch):
    class Response:
        def __enter__(self):
            return self

        def __exit__(self, *_):
            pass

        def read(self):
            return b'{"name":"demo_app","status":"installed","version":"1.0.0"}'

    attempts = []
    sleeps = []

    def opener(request, **kwargs):
        attempts.append(request.full_url)
        if len(attempts) == 1:
            raise HTTPError(
                request.full_url,
                429,
                "Too Many Requests",
                {"Retry-After": "1"},
                BytesIO(),
            )
        return Response()

    monkeypatch.setattr(cloud, "_read_token", lambda *a: "dummy")
    monkeypatch.setattr(cloud, "_open", opener)
    monkeypatch.setattr(cloud.time, "sleep", sleeps.append)
    result = cloud.acs_readback(
        "stack", "victoria", "demo_app", scope="all", target_search_head=""
    )
    assert result["version"] == "1.0.0"
    assert len(attempts) == 2
    assert sleeps == [1.0]


def test_readback_long_rate_limit_fails_with_actionable_retry(tmp_path, monkeypatch):
    sleeps = []

    def opener(request, **kwargs):
        raise HTTPError(
            request.full_url, 429, "Too Many Requests", {"Retry-After": "30"}, BytesIO()
        )

    monkeypatch.setattr(cloud, "_read_token", lambda *a: "dummy")
    monkeypatch.setattr(cloud, "_open", opener)
    monkeypatch.setattr(cloud.time, "sleep", sleeps.append)
    with pytest.raises(ValueError, match="retry after approximately 30 seconds"):
        cloud.acs_readback(
            "stack", "victoria", "demo_app", scope="all", target_search_head=""
        )
    assert sleeps == []


def test_post_rate_limit_prints_retry_advice_without_replaying(tmp_path, monkeypatch):
    project, package = make_project(tmp_path)
    metadata = cloud.verified_package(project, package)
    args = SimpleNamespace(
        project=project,
        package=package,
        environment="nonproduction",
        update=False,
        accept_acs_legal=True,
        stack="example",
        experience="victoria",
    )
    monkeypatch.setattr(cloud, "_hosted", lambda *a: {"request_id": "req-1"})

    def reject(*a, **kwargs):
        raise HTTPError(
            "https://admin.splunk.com/example",
            429,
            "Too Many",
            {"Retry-After": "2"},
            None,
        )

    monkeypatch.setattr(cloud, "acs_request", reject)
    with cloud.journal(project) as entries:
        with pytest.raises(HTTPError, match="retry after approximately 2 seconds"):
            cloud._submit_install(
                args, metadata, "private-victoria", entries, "cloud:key", {}, None, {}
            )
        assert "cloud:key" not in entries


def test_unresolved_different_release_cannot_repost_same_destination(
    tmp_path, monkeypatch, capsys
):
    project, package = make_project(tmp_path)
    monkeypatch.setattr(cloud, "_hosted", lambda *a: {})
    monkeypatch.setattr(cloud, "_read_token", lambda *a: "dummy")
    monkeypatch.setattr(cloud, "verified_runtime", lambda *a, **k: {})
    monkeypatch.setattr(
        cloud, "acs_readback", lambda *a, **k: pytest.fail("readback must be gated")
    )
    with cloud.journal(project) as entries:
        entries["cloud:previous-build"] = {
            "app_id": "demo_app",
            "sha256": "1" * 64,
            "stack": "example",
            "experience": "victoria",
            "scope": "all",
            "target_search_head": "",
            "environment": "nonproduction",
            "operation": "install",
            "status": "submitted",
        }
    args = [
        "--project",
        str(project),
        "--package",
        str(package),
        "--stack",
        "example",
        "--experience",
        "victoria",
        "--environment",
        "production",
        "--scope",
        "all",
        "--poll-attempts",
        "1",
        "--opt-in",
        "--accept-acs-legal",
    ]
    assert cloud.main(args) == 2
    assert "uncertain outcome" in capsys.readouterr().err


def test_victoria_acs_request_binds_target_and_headers(
    tmp_path: Path, monkeypatch
) -> None:
    cloud_token = tmp_path / "cloud"
    cloud_token.write_text("cloud-jwt")
    inspect_token = tmp_path / "inspect"
    inspect_token.write_text("inspect-jwt")
    cloud_token.chmod(0o600)
    inspect_token.chmod(0o600)
    monkeypatch.setenv("SPLUNK_CLOUD_JWT_FILE", str(cloud_token))
    monkeypatch.setenv("SPLUNK_APPINSPECT_TOKEN_FILE", str(inspect_token))
    captured = {}

    class Response:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

        def read(self):
            return b'{"status":"uploaded","request_id":"r1"}'

    def opener(request, **kwargs):
        captured.update(
            url=request.full_url,
            headers=dict(request.header_items()),
            body=request.data.read(),
        )
        return Response()

    monkeypatch.setattr(cloud, "_open", opener)
    package = tmp_path / "app.tgz"
    package.write_bytes(b"x")
    result = cloud.acs_request(
        "stack",
        "victoria",
        "demo_app",
        package,
        expected_sha256=__import__("hashlib").sha256(b"x").hexdigest(),
        scope="local",
        target_search_head="shc1",
        update=False,
        legal=True,
    )
    assert result["request_id"] == "r1"
    assert (
        captured["url"]
        == "https://admin.splunk.com/shc1.stack/adminconfig/v2/apps/victoria?scope=local"
    )
    assert captured["headers"]["X-splunk-authorization"] == "inspect-jwt"
    assert captured["headers"]["Acs-legal-ack"] == "Y"


def test_private_selector_stops_known_package_substitution():
    installer = (
        Path(__file__).parents[1] / "skills/splunk-app-install/scripts/install_app.sh"
    )
    source = installer.read_text()
    begin = source.index("cloud_prefer_splunkbase_for_known_package()")
    end = source.index("# Accept flags", begin)
    shell = (
        source[begin:end]
        + """
    cloud_known_splunkbase_metadata_from_package() { echo '123|license'; }
    log() { :; }
    SOURCE=local APP_FILE=app.tgz APP_ID='' APP_VERSION=1.0.0 LICENSE_ACK_URL='' EXPECTED_SHA256=''
    PRIVATE_PACKAGE_ONLY=true
    if cloud_prefer_splunkbase_for_known_package "$APP_FILE"; then exit 1; fi
    [[ "$SOURCE" == local && "$APP_FILE" == app.tgz && -z "$APP_ID" ]] || exit 2
    PRIVATE_PACKAGE_ONLY=false
    cloud_prefer_splunkbase_for_known_package "$APP_FILE" || exit 3
    [[ "$SOURCE" == splunkbase && "$APP_ID" == 123 ]]
    """
    )
    subprocess.run(["bash", "-eu", "-c", shell], check=True)


def test_classic_uses_private_package_and_token_form(tmp_path, monkeypatch):
    captured = []
    monkeypatch.setattr(
        cloud,
        "_read_token",
        lambda name: "acs-fixture" if "CLOUD" in name else "inspect-fixture",
    )

    class Response:
        def __enter__(self):
            return self

        def __exit__(self, *_):
            pass

        def read(self):
            return b'{"status":"uploaded"}'

    def upload(request, **kwargs):
        captured.append((request, request.data.read()))
        return Response()

    monkeypatch.setattr(cloud, "_open", upload)
    package = tmp_path / "pkg.tgz"
    package.write_bytes(b"exact-bytes")
    kwargs = dict(scope="all", target_search_head="", update=False, legal=True)
    cloud.acs_request(
        "stack",
        "classic",
        "demo",
        package,
        expected_sha256=hashlib.sha256(b"exact-bytes").hexdigest(),
        **kwargs,
    )
    request, data = captured[0]
    assert request.full_url == "https://admin.splunk.com/stack/adminconfig/v2/apps"
    assert b'name="token"' in data and b"inspect-fixture" in data
    assert b'name="package"' in data and b"exact-bytes" in data
    with pytest.raises(ValueError, match="changed"):
        cloud.acs_request(
            "stack", "classic", "demo", package, expected_sha256="0" * 64, **kwargs
        )
    assert len(captured) == 1


def test_update_rejects_downgrade_before_upload(tmp_path, monkeypatch, capsys):
    project, package = make_project(tmp_path)
    monkeypatch.setattr(cloud, "_hosted", lambda *_: {})
    monkeypatch.setattr(cloud, "_read_token", lambda *_: "fixture")
    monkeypatch.setattr(
        cloud,
        "acs_readback",
        lambda *a, **k: {"name": "demo_app", "version": "2.0.0", "status": "installed"},
    )
    monkeypatch.setattr(
        cloud, "acs_request", lambda *a, **k: pytest.fail("unexpected install")
    )
    args = [
        "--project",
        str(project),
        "--package",
        str(package),
        "--stack",
        "example",
        "--experience",
        "victoria",
        "--environment",
        "nonproduction",
        "--scope",
        "all",
        "--update",
        "--opt-in",
        "--accept-acs-legal",
    ]
    assert cloud.main(args) == 2
    assert "newer version" in capsys.readouterr().err


@pytest.mark.parametrize("rejection", [400, 413, 415, 429])
def test_acs_client_error_does_not_wedge_journal_and_in_progress_accepted(
    tmp_path: Path, monkeypatch, capsys, rejection
) -> None:
    import urllib.error

    project, package = make_project(tmp_path)
    monkeypatch.setattr(cloud, "_hosted", lambda *a: {"request_id": "req-1"})
    monkeypatch.setattr(cloud, "_read_token", lambda *a: "dummy")
    readback_urls = []

    class FakeResp:
        def __init__(self, payload: bytes) -> None:
            self.payload = payload

        def __enter__(self):
            return self

        def __exit__(self, *a):
            pass

        def read(self):
            return self.payload

    def fake_open(req, **kw):
        readback_urls.append(req.full_url)
        if len(readback_urls) <= 2:
            raise urllib.error.HTTPError(
                req.full_url,
                404,
                "Not Found",
                {},
                BytesIO(b'{"code":"404-app-not-found"}'),
            )
        return FakeResp(
            json.dumps(
                {"name": "demo_app", "status": "installed", "version": "1.0.0"}
            ).encode("utf-8")
        )

    monkeypatch.setattr(cloud, "_open", fake_open)
    attempts = {"count": 0}

    def flaky_request(*a, **kw):
        attempts["count"] += 1
        if attempts["count"] == 1:
            raise urllib.error.HTTPError(
                "https://admin.splunk.com/example/adminconfig/v2/apps/victoria",
                rejection,
                "Rejected",
                {},
                None,
            )
        return {"name": "demo_app", "status": "in-progress"}

    monkeypatch.setattr(cloud, "acs_request", flaky_request)
    args = [
        "--project",
        str(project),
        "--package",
        str(package),
        "--stack",
        "example",
        "--experience",
        "victoria",
        "--environment",
        "nonproduction",
        "--scope",
        "local",
        "--target-search-head",
        "shc1",
        "--poll-attempts",
        "1",
        "--opt-in",
        "--accept-acs-legal",
    ]
    assert cloud.main(args) == 2
    assert cloud.main(args) == 0
    assert attempts["count"] == 2
    assert all(url.endswith("?scope=local") for url in readback_urls)


def test_completed_cloud_install_allows_reinstall_after_admin_uninstall(
    tmp_path: Path, monkeypatch
) -> None:
    project, package = make_project(tmp_path)
    monkeypatch.setattr(cloud, "_hosted", lambda *a: {"request_id": "req-1"})
    monkeypatch.setattr(cloud, "_read_token", lambda *a: "dummy")
    observations = iter(
        [
            None,
            {"name": "demo_app", "status": "installed", "version": "1.0.0"},
            None,
            {"name": "demo_app", "status": "installed", "version": "1.0.0"},
        ]
    )
    monkeypatch.setattr(cloud, "acs_readback", lambda *a, **k: next(observations))
    writes = []

    def submit(*a, **kw):
        writes.append(a)
        return {"status": "uploaded"}

    monkeypatch.setattr(cloud, "acs_request", submit)
    args = [
        "--project",
        str(project),
        "--package",
        str(package),
        "--stack",
        "example",
        "--experience",
        "victoria",
        "--environment",
        "nonproduction",
        "--scope",
        "all",
        "--poll-attempts",
        "1",
        "--opt-in",
        "--accept-acs-legal",
    ]
    assert cloud.main(args) == 0
    assert cloud.main(args) == 0
    assert len(writes) == 2


def test_production_cloud_revalidates_runtime_under_journal_lock(
    tmp_path: Path, monkeypatch, capsys
) -> None:
    project, package = make_project(tmp_path)
    monkeypatch.setattr(cloud, "_hosted", lambda *a: {"request_id": "req-1"})
    monkeypatch.setattr(cloud, "_read_token", lambda *a: "dummy")
    runtime_ok = {"status": True}

    def check_runtime(*a, **kw):
        if not runtime_ok["status"]:
            raise ValueError("Runtime qualification failed")
        return {"topology": "shc", "platform_build": "10.6"}

    monkeypatch.setattr(cloud, "verified_runtime", check_runtime)

    def readback_and_fail_runtime(*a, **k):
        runtime_ok["status"] = False
        return None

    monkeypatch.setattr(cloud, "acs_readback", readback_and_fail_runtime)
    monkeypatch.setattr(
        cloud, "acs_request", lambda *a, **k: pytest.fail("must not upload")
    )
    args = [
        "--project",
        str(project),
        "--package",
        str(package),
        "--stack",
        "example",
        "--experience",
        "victoria",
        "--environment",
        "production",
        "--scope",
        "all",
        "--opt-in",
        "--accept-acs-legal",
    ]
    assert cloud.main(args) == 2
    assert "qualification failed" in capsys.readouterr().err


def test_classic_readback_with_empty_name_correlates_package_and_version(
    tmp_path: Path, monkeypatch
) -> None:
    project, package = make_project(tmp_path)
    monkeypatch.setattr(cloud, "_hosted", lambda *a: {"request_id": "req-1"})
    monkeypatch.setattr(cloud, "_read_token", lambda *a: "dummy")
    observations = iter(
        [
            None,
            {
                "name": "",
                "status": "installed",
                "package": "demo_app-1.0.0.tgz",
                "version": "1.0.0",
            },
        ]
    )
    monkeypatch.setattr(cloud, "acs_readback", lambda *a, **k: next(observations))
    monkeypatch.setattr(cloud, "acs_request", lambda *a, **k: {"status": "uploaded"})
    args = [
        "--project",
        str(project),
        "--package",
        str(package),
        "--stack",
        "example",
        "--experience",
        "classic",
        "--environment",
        "nonproduction",
        "--scope",
        "all",
        "--poll-attempts",
        "1",
        "--opt-in",
        "--accept-acs-legal",
    ]
    assert cloud.main(args) == 0


@pytest.mark.parametrize(
    ("experience", "observation", "expected"),
    [
        (
            "classic",
            {"name": "", "package": "demo_app-0.9.0.tar.gz", "version": "0.9.0"},
            True,
        ),
        (
            "classic",
            {"name": "", "package": "demo_app_other-1.0.0.tgz", "version": "1.0.0"},
            False,
        ),
        ("classic", {"status": "installed", "version": "1.0.0"}, False),
        (
            "victoria",
            {"name": "", "package": "demo_app-1.0.0.tgz", "version": "1.0.0"},
            False,
        ),
        (
            "classic",
            {"name": "different", "package": "demo_app-1.0.0.tgz", "version": "1.0.0"},
            False,
        ),
    ],
)
def test_install_readback_requires_correlated_app(experience, observation, expected):
    metadata = {"app_id": "demo_app", "version": "1.0.0"}
    assert (
        cloud._matches_readback_identity(
            observation, metadata, "demo_app-1.0.0.tgz", experience
        )
        is expected
    )


def test_completed_upgrade_can_be_reapplied_after_rollback(tmp_path, monkeypatch):
    project, package = make_project(tmp_path)
    monkeypatch.setattr(cloud, "_hosted", lambda *_: {"request_id": "approved"})
    versions = iter(["0.9.0", "1.0.0", "0.9.0", "1.0.0"])
    monkeypatch.setattr(
        cloud,
        "acs_readback",
        lambda *a, **kw: {
            "name": "demo_app",
            "status": "installed",
            "version": next(versions),
        },
    )
    writes = []

    def submit(*a, **kw):
        writes.append(kw["expected_sha256"])
        return {"status": "uploaded"}

    monkeypatch.setattr(cloud, "acs_request", submit)
    args = [
        "--project",
        str(project),
        "--package",
        str(package),
        "--stack",
        "example",
        "--experience",
        "victoria",
        "--environment",
        "nonproduction",
        "--scope",
        "all",
        "--update",
        "--opt-in",
        "--accept-acs-legal",
        "--poll-attempts",
        "1",
    ]
    assert cloud.main(args) == cloud.main(args) == 0
    assert len(writes) == 2


@pytest.mark.parametrize("body", [b'{"code":"404-stack-not-found"}', b""])
def test_unknown_stack_or_unidentified_404_cannot_authorize_upload(monkeypatch, body):
    def missing_stack(request, **kwargs):
        raise HTTPError(request.full_url, 404, "Not Found", {}, BytesIO(body))

    monkeypatch.setattr(cloud, "_read_token", lambda *_: "fixture")
    monkeypatch.setattr(cloud, "_open", missing_stack)
    with pytest.raises(ValueError, match="could not confirm app absence"):
        cloud.acs_readback(
            "example", "classic", "demo", scope="all", target_search_head=""
        )


def test_cloud_status_readback_only_polls_without_mutation_flags(
    tmp_path: Path, monkeypatch
) -> None:
    project, package = make_project(tmp_path)
    monkeypatch.setattr(cloud, "_hosted", lambda *a: {"request_id": "req-1"})
    monkeypatch.setattr(cloud, "_read_token", lambda *a: "dummy")
    observations = iter(
        [
            None,
            None,
            {"name": "demo_app", "status": "installed", "version": "1.0.0"},
        ]
    )
    monkeypatch.setattr(cloud, "acs_readback", lambda *a, **k: next(observations))
    writes = []
    monkeypatch.setattr(
        cloud,
        "acs_request",
        lambda *a, **k: writes.append(1) or {"status": "uploaded"},
    )
    base_args = [
        "--project",
        str(project),
        "--package",
        str(package),
        "--stack",
        "example",
        "--experience",
        "victoria",
        "--environment",
        "nonproduction",
        "--scope",
        "all",
        "--poll-attempts",
        "1",
    ]
    assert cloud.main([*base_args, "--opt-in", "--accept-acs-legal"]) == 3
    assert cloud.main([*base_args, "--readback-only"]) == 0
    assert len(writes) == 1


def test_cloud_resolves_token_paths_from_credentials_file(
    tmp_path: Path, monkeypatch
) -> None:
    token_file = tmp_path / "cloud.jwt"
    token_file.write_text("jwt-from-file", encoding="utf-8")
    token_file.chmod(0o600)
    creds = tmp_path / "credentials"
    creds.write_text(f'SPLUNK_CLOUD_JWT_FILE="{token_file}"\n', encoding="utf-8")
    creds.chmod(0o600)
    monkeypatch.delenv("SPLUNK_CLOUD_JWT_FILE", raising=False)
    monkeypatch.setenv("SPLUNK_CREDENTIALS_FILE", str(creds))
    assert cloud._read_token("SPLUNK_CLOUD_JWT_FILE") == "jwt-from-file"
