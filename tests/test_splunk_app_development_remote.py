"""Mock service traffic at the HTTP boundary. No Splunk account is used."""

import hashlib
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(
    0,
    str(Path(__file__).resolve().parents[1] / "skills/splunk-app-development/scripts"),
)
import remote  # noqa: E402


def test_explicit_service_opt_ins():
    parser = remote.build_parser()
    for action in ("inspect-hosted", "submit-splunkbase"):
        with pytest.raises(SystemExit):
            parser.parse_args(
                [action, "--project", "p", "--package", "x", "--token-file", "t"]
            )


def test_no_untrusted_base_url_and_no_redirect():
    with pytest.raises(ValueError):
        remote.request_json("http://example.test/")
    with pytest.raises(RuntimeError):
        remote._NoRedirect().redirect_request(
            None, None, 302, "", {}, "https://evil.test/"
        )


def hosted_test(tmp_path, monkeypatch, *, target="dual"):
    package = tmp_path / "demo.tgz"
    package.write_bytes(b"release")
    meta = dict(
        app_id="demo",
        version="1.0.0",
        target=target,
        sha256=hashlib.sha256(b"release").hexdigest(),
    )
    token = tmp_path / "token"
    token.write_text("dummy-token")
    token.chmod(0o600)
    args = remote.build_parser().parse_args(
        [
            "inspect-hosted",
            "--project",
            str(tmp_path),
            "--package",
            str(package),
            "--route",
            "private-victoria",
            "--token-file",
            str(token),
            "--opt-in",
            "--poll-attempts",
            "1",
        ]
    )
    monkeypatch.setattr(remote, "verified_package", lambda *_: meta)
    return args, meta


def test_upload_pending_resume_and_gate(tmp_path, monkeypatch):
    args, meta = hosted_test(tmp_path, monkeypatch)
    statuses = iter(["PROCESSING", "SUCCESS"])
    calls = []

    def service(url, **kwargs):
        calls.append(url)
        if url.endswith("/validate"):
            wire_body = kwargs["body"].read()
            assert b"release" in wire_body
            assert int(kwargs["headers"]["Content-Length"]) == len(wire_body)
            return {"request_id": "abc"}
        assert url.endswith("?included_tags=private_victoria")
        if "/status/" in url:
            return {"request_id": "abc", "status": next(statuses)}
        return {
            "request_id": "abc",
            "reports": [
                {
                    "app_package_id": "demo",
                    "app_name": "Demo",
                    "app_version": "1.0.0",
                    "app_hash": "a" * 32,
                    "summary": {
                        "failure": 0,
                        "success": 5,
                        "error": 0,
                        "manual_check": 0,
                    },
                    "groups": [
                        {
                            "name": "check_app",
                            "checks": [
                                {"name": f"ok_{i}", "result": "success"}
                                for i in range(5)
                            ],
                        }
                    ],
                }
            ],
        }

    monkeypatch.setattr(remote, "request_json", service)
    with pytest.raises(ValueError, match="pending"):
        remote.inspect_hosted(args)
    receipt = remote.inspect_hosted(args, read_only=True)
    assert receipt == remote.verified_hosted(tmp_path, meta, "private-victoria")
    assert calls.count(remote.APPINSPECT_BASE + "app/validate") == 1
    journal = tmp_path / "release-evidence/journal.json"
    original = journal.read_bytes()
    entries = json.loads(original)
    entry = next(iter(entries.values()))
    entry["request_id"] = "different-inspection"
    journal.write_text(json.dumps(entries))
    with pytest.raises(ValueError, match="journaled inspection"):
        remote.verified_hosted(tmp_path, meta, args.route)
    journal.write_text("{}")
    with pytest.raises(ValueError, match="no matching journal entry"):
        remote.inspect_hosted(args)
    assert calls.count(remote.APPINSPECT_BASE + "app/validate") == 1
    journal.write_bytes(original)
    report = next(tmp_path.rglob("report.json"))
    report.write_text("{}")
    with pytest.raises(ValueError, match="changed"):
        remote.verified_hosted(tmp_path, meta, "private-victoria")


def test_upload_revalidates_package_identity_inside_qualification_lock(
    tmp_path, monkeypatch
):
    args, meta = hosted_test(tmp_path, monkeypatch)
    identities = iter([meta, {**meta, "sha256": "b" * 64}])
    monkeypatch.setattr(remote, "verified_package", lambda *a: next(identities))
    monkeypatch.setattr(
        remote,
        "request_json",
        lambda *a, **k: pytest.fail("package identity must fail before upload"),
    )
    with pytest.raises(ValueError, match="changed after local verification"):
        remote.inspect_hosted(args)


def test_unknown_write_outcome_prevents_duplicate_upload(tmp_path, monkeypatch):
    args, _ = hosted_test(tmp_path, monkeypatch)

    def disconnected(*_, **__):
        raise TimeoutError

    monkeypatch.setattr(remote, "request_json", disconnected)
    with pytest.raises(TimeoutError):
        remote.inspect_hosted(args)
    with pytest.raises(ValueError, match="ambiguous"):
        remote.inspect_hosted(args)
    journal = tmp_path / "release-evidence/journal.json"
    assert journal.stat().st_mode & 0o077 == 0
    assert "dummy-token" not in json.dumps(json.loads(journal.read_text()))


def test_cloud_route_fails_before_upload(tmp_path, monkeypatch):
    args, _ = hosted_test(tmp_path, monkeypatch, target="enterprise-only")
    with pytest.raises(ValueError, match="Enterprise-only"):
        remote.inspect_hosted(args)


@pytest.mark.parametrize(
    "report", [{}, {"reports": []}, {"reports": [{"summary": {}}]}]
)
def test_empty_reports_rejected(report):
    with pytest.raises(ValueError):
        remote._gate(
            report, {"app_id": "a", "version": "1", "target": "dual"}, "general"
        )


@pytest.mark.parametrize("manual_count", [None, 1])
def test_private_gate_requires_zero_reported_manual_checks(manual_count):
    summary = {"success": 3, "failure": 0, "error": 0}
    if manual_count is not None:
        summary["manual_check"] = manual_count
    checks = [{"name": f"ok_{i}", "result": "success"} for i in range(3)]
    if manual_count:
        checks.append({"name": "manual_0", "result": "manual_check"})
    report = {
        "reports": [
            {
                "app_name": "Demo",
                "app_hash": "abcd",
                "app_version": "1",
                "summary": summary,
                "groups": [
                    {
                        "name": "check_app",
                        "checks": checks,
                    }
                ],
            }
        ]
    }
    with pytest.raises(ValueError, match="manual"):
        remote._gate(
            report,
            {"app_id": "a", "version": "1", "target": "dual"},
            "private-victoria",
        )


def test_hosted_enterprise_uses_only_reviewed_local_cloud_checks(tmp_path):
    meta = dict(
        app_id="demo", version="1.0.0", target="enterprise-only", sha256="a" * 64
    )
    local = remote._validation.local_evidence(tmp_path, meta) / "inspection.json"
    remote._validation.save(
        local,
        {
            "exceptions": {
                "reviewed": "Requires a local tier",
                "absent": "Other local-only constraint",
            }
        },
    )
    check = {"name": "reviewed", "result": "failure", "tags": ["cloud"]}
    report = {
        "reports": [
            {
                "app_package_id": "demo",
                "app_name": "Demo",
                "app_version": "1.0.0",
                "app_hash": "a" * 32,
                "summary": {"success": 10, "failure": 1, "error": 0},
                "groups": [
                    {
                        "name": "Cloud Operations",
                        "checks": [
                            check,
                            *[
                                {"name": f"ok_{i}", "result": "success"}
                                for i in range(10)
                            ],
                        ],
                    }
                ],
            }
        ]
    }
    assert remote._gate(report, meta, "general", tmp_path)["failure"] == 1
    with pytest.raises(ValueError, match="AppInspect failed"):
        remote._gate(report, meta, "private-victoria", tmp_path)
    check["name"] = "new_finding"
    with pytest.raises(ValueError, match="new_finding"):
        remote._gate(report, meta, "general", tmp_path)


def test_operator_can_pin_archive_before_upload(tmp_path, monkeypatch):
    args, _ = hosted_test(tmp_path, monkeypatch)
    args.expected_sha256 = "f" * 64
    monkeypatch.setattr(
        remote, "request_json", lambda *_a, **_k: pytest.fail("unexpected upload")
    )
    with pytest.raises(ValueError, match="SHA-256 selected"):
        remote.inspect_hosted(args)


def test_upload_stream_is_a_stable_copy_and_has_an_exact_content_length(tmp_path):
    path = tmp_path / "app.tgz"
    release = b"fixture" * (1024 * 1024)
    path.write_bytes(release)
    digest = hashlib.sha256(release).hexdigest()
    with remote.upload_body(path, digest) as (body, headers):
        path.write_bytes(b"replacement")
        assert int(headers["Content-Length"]) == len(release)
        assert hashlib.sha256(body.read()).hexdigest() == digest
    assert body.closed
    with pytest.raises(ValueError, match="changed"):
        with remote.upload_body(path, digest):
            pytest.fail("a changed package was accepted")


def test_status_rejects_ambiguous_submission_and_error_stops_repolling(
    tmp_path, monkeypatch
):
    args, _ = hosted_test(tmp_path, monkeypatch)
    monkeypatch.setattr(
        remote, "request_json", lambda *a, **k: (_ for _ in ()).throw(TimeoutError())
    )
    with pytest.raises(TimeoutError):
        remote.inspect_hosted(args)

    status_args = remote.build_parser().parse_args(
        [
            "status",
            "--project",
            str(tmp_path),
            "--package",
            str(args.package),
            "--route",
            "private-victoria",
            "--token-file",
            args.token_file,
            "--service",
            "appinspect",
            "--request-id",
            "req-42",
        ]
    )
    calls = []

    def error_service(url, **kwargs):
        calls.append(url)
        return {"request_id": "req-42", "status": "ERROR"}

    monkeypatch.setattr(remote, "request_json", error_service)
    with pytest.raises(ValueError, match="ambiguous"):
        remote.inspect_hosted(status_args, read_only=True)
    assert not calls


def test_new_inspection_explicitly_supersedes_legacy_attempt(tmp_path, monkeypatch):
    args, _ = hosted_test(tmp_path, monkeypatch)
    monkeypatch.setattr(
        remote, "request_json", lambda *a, **k: (_ for _ in ()).throw(TimeoutError())
    )
    with pytest.raises(TimeoutError):
        remote.inspect_hosted(args)

    fresh = remote.build_parser().parse_args(
        [
            "inspect-hosted",
            "--project",
            str(tmp_path),
            "--package",
            str(args.package),
            "--route",
            "private-victoria",
            "--token-file",
            args.token_file,
            "--opt-in",
            "--new-inspection",
            "--poll-attempts",
            "1",
        ]
    )
    calls = []

    def service(url, **kwargs):
        calls.append(url)
        if url.endswith("/validate"):
            return {"request_id": "fresh"}
        if "/status/" in url:
            return {"request_id": "fresh", "status": "SUCCESS"}
        assert kwargs["headers"]["Content-Type"] == "application/json"
        return {
            "request_id": "fresh",
            "reports": [
                {
                    "app_name": "Demo",
                    "app_version": "1.0.0",
                    "app_hash": "a" * 32,
                    "summary": {
                        "failure": 0,
                        "success": 5,
                        "error": 0,
                        "manual_check": 0,
                    },
                    "groups": [
                        {
                            "name": "check_app",
                            "checks": [
                                {"name": f"ok_{i}", "result": "success"}
                                for i in range(5)
                            ],
                        }
                    ],
                }
            ],
        }

    monkeypatch.setattr(remote, "request_json", service)
    receipt = remote.inspect_hosted(fresh)
    assert receipt["request_id"] == "fresh"
    journal = json.loads((tmp_path / "release-evidence/journal.json").read_text())
    assert any(":superseded:" in key for key in journal)

    def pending(url, **kwargs):
        if url.endswith("/validate"):
            return {"request_id": "replacement"}
        return {"request_id": "replacement", "status": "PROCESSING"}

    monkeypatch.setattr(remote, "request_json", pending)
    with pytest.raises(ValueError, match="pending"):
        remote.inspect_hosted(fresh)
    with pytest.raises(ValueError, match="Cannot read"):
        remote.verified_hosted(tmp_path, receipt["identity"], fresh.route)
    archived = list(
        tmp_path.glob("release-evidence/hosted/*/*/superseded/*/receipt.json")
    )
    assert [json.loads(p.read_text()) for p in archived] == [receipt]


def test_status_refuses_legacy_request_for_another_build_of_same_version(
    tmp_path, monkeypatch
):
    args, meta = hosted_test(tmp_path, monkeypatch)
    other_build = tmp_path / "previous.tgz"
    other_build.write_bytes(b"previous contents")
    assert remote._validation.digest(other_build) != meta["sha256"]
    key = f"appinspect:{meta['sha256']}:{meta['target']}:{args.route}"
    with remote.journal(tmp_path) as entries:
        # Older status commands persisted an externally supplied ID with no upload binding.
        entries[key] = dict(
            identity=meta, state="submitted", route=args.route, request_id="previous"
        )
    args.request_id = "previous"
    monkeypatch.setattr(
        remote, "request_json", lambda *a, **kw: pytest.fail("unexpected HTTP call")
    )
    with pytest.raises(ValueError, match="verified-byte"):
        remote.inspect_hosted(args, read_only=True)
    assert not list(tmp_path.rglob("receipt.json"))


def test_rejected_hosted_upload_can_retry_after_authentication(tmp_path, monkeypatch):
    args, _ = hosted_test(tmp_path, monkeypatch)

    def denied(*args, **kwargs):
        raise remote.ServiceHTTPError(401)

    monkeypatch.setattr(remote, "request_json", denied)
    for _ in range(2):
        with pytest.raises(remote.ServiceHTTPError, match="401"):
            remote.inspect_hosted(args)
    with remote.journal(tmp_path) as entries:
        assert not entries


def test_remote_resolves_token_file_from_credentials_file(tmp_path, monkeypatch):
    token_file = tmp_path / "appinspect.token"
    token_file.write_text("tok", encoding="utf-8")
    token_file.chmod(0o600)
    creds = tmp_path / "credentials"
    creds.write_text(f"SPLUNK_APPINSPECT_TOKEN_FILE={token_file}\n", encoding="utf-8")
    creds.chmod(0o600)
    monkeypatch.delenv("SPLUNK_APPINSPECT_TOKEN_FILE", raising=False)
    monkeypatch.setenv("SPLUNK_CREDENTIALS_FILE", str(creds))
    assert remote.resolve_token_file(None, "SPLUNK_APPINSPECT_TOKEN_FILE") == str(
        token_file
    )


def test_explicit_credentials_file_does_not_fall_back_to_project_credentials(
    tmp_path, monkeypatch
):
    project_token = tmp_path / "project.token"
    project_token.write_text("project", encoding="utf-8")
    project_credentials = tmp_path / "credentials"
    project_credentials.write_text(
        f"SPLUNK_APPINSPECT_TOKEN_FILE={project_token}\n", encoding="utf-8"
    )
    alternate = tmp_path / "alternate-credentials"
    alternate.write_text("SPLUNKBASE_TOKEN_FILE=/secure/publisher\n", encoding="utf-8")
    alternate.chmod(0o600)
    monkeypatch.setenv("SPLUNK_CREDENTIALS_FILE", str(alternate))
    monkeypatch.setattr(
        remote,
        "__file__",
        str(tmp_path / "skills/splunk-app-development/scripts/remote.py"),
    )
    # The selected alternate file has no AppInspect key; a project credential
    # must not be silently selected for this operation.
    with pytest.raises(ValueError, match="Provide --token-file"):
        remote.resolve_token_file(None, "SPLUNK_APPINSPECT_TOKEN_FILE")


def test_project_credentials_precede_home_credentials(tmp_path, monkeypatch):
    root = tmp_path / "repo"
    (root / "skills/splunk-app-development/scripts").mkdir(parents=True)
    project_token = tmp_path / "project.token"
    project_token.write_text("project", encoding="utf-8")
    project_credentials = root / "credentials"
    project_credentials.write_text(
        f"SPLUNK_APPINSPECT_TOKEN_FILE={project_token}\n", encoding="utf-8"
    )
    project_credentials.chmod(0o600)
    home = tmp_path / "home"
    (home / ".splunk").mkdir(parents=True)
    home_token = tmp_path / "home.token"
    home_token.write_text("home", encoding="utf-8")
    home_credentials = home / ".splunk/credentials"
    home_credentials.write_text(
        f"SPLUNK_APPINSPECT_TOKEN_FILE={home_token}\n", encoding="utf-8"
    )
    home_credentials.chmod(0o600)
    monkeypatch.delenv("SPLUNK_CREDENTIALS_FILE", raising=False)
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setattr(
        remote,
        "__file__",
        str(root / "skills/splunk-app-development/scripts/remote.py"),
    )
    assert remote.resolve_token_file(None, "SPLUNK_APPINSPECT_TOKEN_FILE") == str(
        project_token
    )


@pytest.mark.parametrize("mode", [0o644, 0o666])
def test_credentials_file_requires_owner_only_mode(tmp_path, monkeypatch, mode):
    creds = tmp_path / "credentials"
    creds.write_text("SPLUNK_APPINSPECT_TOKEN_FILE=/secure/token\n", encoding="utf-8")
    creds.chmod(mode)
    monkeypatch.setenv("SPLUNK_CREDENTIALS_FILE", str(creds))
    with pytest.raises(ValueError, match="permissions"):
        remote.resolve_token_file(None, "SPLUNK_APPINSPECT_TOKEN_FILE")
