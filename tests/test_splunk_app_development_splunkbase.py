import hashlib
import sys
from pathlib import Path

import pytest

sys.path.insert(
    0,
    str(Path(__file__).resolve().parents[1] / "skills/splunk-app-development/scripts"),
)
import remote  # noqa: E402
import splunkbase as sb  # noqa: E402
import validation  # noqa: E402


def release(tmp_path, monkeypatch):
    package = tmp_path / "demo.tgz"
    package.write_bytes(b"a")
    token = tmp_path / "token"
    token.write_text("test-token")
    token.chmod(0o600)
    meta = dict(
        app_id="demo",
        version="1.0.0",
        target="dual",
        sha256=hashlib.sha256(b"a").hexdigest(),
    )
    args = remote.build_parser().parse_args(
        [
            "submit-splunkbase",
            "--project",
            str(tmp_path),
            "--package",
            str(package),
            "--token-file",
            str(token),
            "--opt-in",
            "--name",
            "Demo",
            "--product-version",
            "10.6",
            "--clear-cim-versions",
            "--public",
            "--submit-review",
            "--accept-agreement",
            "--poll-attempts",
            "1",
        ]
    )
    monkeypatch.setattr(sb, "verified_package", lambda *_: meta)
    monkeypatch.setattr(remote, "verified_hosted", lambda *a: {})
    gates = []

    def runtime(p, m, e, v, *, product_version):
        gates.append((v, product_version))
        return {"checks": [{"status": "passed", "name": "os-independent"}]}

    monkeypatch.setattr(sb, "verified_runtime", runtime)
    return args, gates


def test_resume_and_submission_sequence(tmp_path, monkeypatch):
    args, gates = release(tmp_path, monkeypatch)
    calls = []
    status = iter(["Pending", "Pass"])

    def service(url, **kw):
        path = url.removeprefix(sb.API)
        calls.append((path, kw.get("method", "GET")))
        if path == "apps/":
            assert b'name="draft"' in kw["body"]
            return {"id": 17}
        if path == "apps/17/":
            return {"app_id": "demo", "draft": ("apps/17/submit/", "POST") not in calls}
        if path == "presigned_url/":
            return {
                "url": "https://s3.amazonaws.com/bucket",
                "fields": {"key": "k", "policy": "test-policy"},
            }
        if path.endswith("/upload/"):
            assert b'name="s3_key"' in kw["body"]
            return {"id": 41}
        if path.endswith("validation/41/"):
            return {"result": next(status)}
        if path.endswith("packages/41/"):
            return {"release_id": 23}
        if path.endswith("required_fields/"):
            return {"missing_fields": []}
        if path == "agreement/":
            return {"agreement": {"id": 9}}
        return {}

    class Uploaded:
        status = 204

        def __enter__(self):
            return self

        def __exit__(self, *_):
            pass

    def s3(req, **kw):
        assert all(k.lower() != "authorization" for k, v in req.header_items())
        assert b"test-policy" in req.data.read()
        return Uploaded()

    monkeypatch.setattr(remote, "request_json", service)
    monkeypatch.setattr(remote._OPENER, "open", s3)
    with pytest.raises(ValueError, match="pending"):
        sb.submit_splunkbase(args)
    result = sb.submit_splunkbase(args)
    assert result["state"] == "submitted"
    assert (result["app_id"], result["package_id"], result["release_id"]) == (
        "17",
        "41",
        "23",
    )
    assert sb.submit_splunkbase(args) == result
    assert calls.count(("apps/17/upload/", "POST")) == 1
    assert calls.count(("apps/17/submit/", "POST")) == 1
    assert ("apps/17/agreements/9/owner_accept/", "POST") in calls
    assert set(gates) == {("enterprise", "10.6"), ("cloud", "10.6")}
    assert "test-policy" not in (tmp_path / "release-evidence/journal.json").read_text()


def test_wrong_existing_listing_fails_before_upload(tmp_path, monkeypatch):
    args, _ = release(tmp_path, monkeypatch)
    args.app_id = "22"
    monkeypatch.setattr(remote, "request_json", lambda *a, **kw: {"app_id": "wrong"})
    with pytest.raises(ValueError, match="different package IDs"):
        sb.submit_splunkbase(args)


@pytest.mark.parametrize(
    ("code", "expected_state"), [(403, "new"), (503, "draft_uncertain")]
)
def test_draft_creation_distinguishes_rejection_from_uncertain_write(
    tmp_path, monkeypatch, code, expected_state
):
    args, _ = release(tmp_path, monkeypatch)

    def reject(*a, **kw):
        raise remote.ServiceHTTPError(code)

    monkeypatch.setattr(remote, "request_json", reject)
    with pytest.raises(remote.ServiceHTTPError):
        sb.submit_splunkbase(args)
    with remote.journal(tmp_path) as entries:
        assert next(iter(entries.values()))["state"] == expected_state


def test_published_listing_cannot_use_draft_submission_endpoint(tmp_path, monkeypatch):
    args, _ = release(tmp_path, monkeypatch)
    args.app_id = "22"
    calls = []

    def service(url, **kw):
        calls.append((url.removeprefix(sb.API), kw.get("method", "GET")))
        if url.endswith("apps/22/"):
            return {"app_id": "demo", "draft": False}
        raise AssertionError(f"unexpected write before lifecycle gate: {url}")

    monkeypatch.setattr(remote, "request_json", service)
    with pytest.raises(ValueError, match="draft listing"):
        sb.submit_splunkbase(args)
    assert calls == [("apps/22/", "GET")]


def test_existing_published_listing_updates_release_without_draft_operations(
    tmp_path, monkeypatch
):
    args, _ = release(tmp_path, monkeypatch)
    args.submit_review = args.accept_agreement = False
    args.app_id = "22"
    writes = []

    def service(url, **kw):
        path = url.removeprefix(sb.API)
        if kw.get("method") in {"POST", "PATCH"}:
            writes.append(path)
        return {
            "apps/22/": {"app_id": "demo", "draft": False},
            "presigned_url/": {},
            "apps/22/upload/": {"id": 41},
            "apps/validation/41/": {"result": "Pass"},
            "apps/22/packages/41/": {"release_id": 23},
            "apps/22/releases/": {
                "results": [
                    {
                        "release_id": 23,
                        "release_name": "1.0.0",
                        "sha256": hashlib.sha256(b"a").hexdigest(),
                        "public": True,
                    }
                ]
            },
            "apps/22/releases/23/": {},
        }[path]

    monkeypatch.setattr(remote, "request_json", service)
    monkeypatch.setattr(sb, "upload_object", lambda *a: "object")
    assert sb.submit_splunkbase(args)["release_id"] == "23"
    assert writes == ["presigned_url/", "apps/22/upload/", "apps/22/releases/23/"]


@pytest.mark.parametrize("public", [True, False])
def test_release_metadata_requires_qualified_operating_system_and_cim(
    tmp_path, monkeypatch, public
):
    args, _ = release(tmp_path, monkeypatch)
    args.public = public
    args.submit_review = False
    args.platform = "linux"
    args.cim_version = ["5.x"]
    monkeypatch.setattr(
        remote, "request_json", lambda *a, **kw: pytest.fail("unexpected API call")
    )
    with pytest.raises(ValueError, match="cim-5.x, os-linux"):
        sb.submit_splunkbase(args)


def test_only_presigned_s3_destinations():
    with pytest.raises(ValueError, match="destination"):
        sb.upload_object(
            {"url": "https://attacker.example/upload", "fields": {"key": "k"}},
            "demo.tgz",
            b"a",
        )


def test_unqualified_second_version_stops_publication_before_any_request(
    tmp_path, monkeypatch
):
    args, _ = release(tmp_path, monkeypatch)
    meta = sb.verified_package(args.project, args.package)
    validation.save(tmp_path / "project.json", {"starter": "dashboard"})
    for platform, build in [("enterprise", "10.6.0.5"), ("cloud", "10.6.2605")]:
        report = dict(
            meta,
            environment="nonproduction",
            platform=platform,
            platform_build=build,
            topology="fixture",
            status="passed",
            checks=[
                dict(
                    name=name,
                    status="passed",
                    observed="synthetic test fixture",
                    **(
                        {"app_id": meta["app_id"], "version": meta["version"]}
                        if name == "installed-version"
                        else {}
                    ),
                )
                for name in (
                    "installed-version",
                    "dashboard-visible",
                    "panel-results",
                    "os-linux",
                )
            ],
        )
        if platform == "cloud":
            report["cloud_experience"] = "victoria"
        validation.record_runtime(tmp_path, meta, report)
    monkeypatch.setattr(sb, "verified_runtime", validation.verified_runtime)
    monkeypatch.setattr(
        remote, "request_json", lambda *a, **kw: pytest.fail("unexpected API call")
    )
    args.platform = "linux"
    sb.verify_compatibility(args, meta, args.platform)
    args.product_version.append("9.4")
    with pytest.raises(ValueError, match=r"enterprise 9\.4"):
        sb.submit_splunkbase(args)


def test_stale_qualification_blocks_publication_after_polling(tmp_path, monkeypatch):
    args, _ = release(tmp_path, monkeypatch)
    runtime_ok = {"status": True}

    def check_runtime(*a, **kw):
        if not runtime_ok["status"]:
            raise ValueError("Runtime qualification failed")
        return {"checks": [{"name": "os-independent", "status": "passed"}]}

    monkeypatch.setattr(sb, "verified_runtime", check_runtime)

    def service(url, **kw):
        path = url.removeprefix(sb.API)
        if path == "apps/":
            return {"id": 17}
        if path == "apps/17/":
            return {"app_id": "demo", "draft": True}
        if path == "presigned_url/":
            return {
                "url": "https://s3.amazonaws.com/bucket",
                "fields": {"key": "k"},
            }
        if path.endswith("/upload/"):
            return {"id": 41}
        if path.endswith("validation/41/"):
            runtime_ok["status"] = False
            return {"result": "Pass"}
        if path.endswith("packages/41/"):
            return {"release_id": 23}
        if kw.get("method") == "PATCH":
            pytest.fail("PATCH must not run after runtime qualification failed")
        return {}

    class Uploaded:
        status = 204

        def __enter__(self):
            return self

        def __exit__(self, *_):
            pass

    monkeypatch.setattr(remote, "request_json", service)
    monkeypatch.setattr(remote._OPENER, "open", lambda req, **kw: Uploaded())
    with pytest.raises(ValueError, match="qualification failed"):
        sb.submit_splunkbase(args)


def test_editing_release_notes_omits_untouched_public_and_cim_fields(
    tmp_path, monkeypatch
):
    package = tmp_path / "demo.tgz"
    package.write_bytes(b"a")
    token = tmp_path / "token"
    token.write_text("test-token")
    token.chmod(0o600)
    meta = dict(
        app_id="demo",
        version="1.0.0",
        target="dual",
        sha256=hashlib.sha256(b"a").hexdigest(),
    )
    args = remote.build_parser().parse_args(
        [
            "submit-splunkbase",
            "--project",
            str(tmp_path),
            "--package",
            str(package),
            "--token-file",
            str(token),
            "--opt-in",
            "--app-id",
            "17",
            "--release-notes",
            "Updated notes",
        ]
    )
    monkeypatch.setattr(sb, "verified_package", lambda *_: meta)
    patch_bodies = []
    visibility = {}

    def service(url, **kw):
        path = url.removeprefix(sb.API)
        if path == "apps/17/":
            return {"app_id": "demo"}
        if path == "presigned_url/":
            return {"url": "https://s3.amazonaws.com/bucket", "fields": {"key": "k"}}
        if path.endswith("/upload/"):
            return {"id": 41}
        if path.endswith("validation/41/"):
            return {"result": "Pass"}
        if path.endswith("packages/41/"):
            return {"release_id": 23}
        if path.endswith("releases/") and kw.get("method", "GET") == "GET":
            return {
                "results": [
                    {
                        "release_id": 23,
                        "release_name": "1.0.0",
                        "sha256": hashlib.sha256(b"a").hexdigest(),
                        **visibility,
                    }
                ]
            }
        if kw.get("method") == "PATCH":
            patch_bodies.append(kw["body"])
        return {}

    class Uploaded:
        status = 204

        def __enter__(self):
            return self

        def __exit__(self, *_):
            pass

    monkeypatch.setattr(remote, "request_json", service)
    monkeypatch.setattr(remote._OPENER, "open", lambda req, **kw: Uploaded())
    with pytest.raises(ValueError, match="visibility"):
        sb.submit_splunkbase(args)
    assert not patch_bodies
    visibility["public"] = False
    sb.submit_splunkbase(args)
    assert patch_bodies == [{"release_notes": "Updated notes"}]


def test_enterprise_only_public_release_edit_requires_listing_confirmation(
    tmp_path, monkeypatch
):
    args, _ = release(tmp_path, monkeypatch)
    args.app_id = "17"
    args.public = None
    args.submit_review = args.accept_agreement = False
    args.product_version = ["10.6"]
    args.cim_version = []
    args.platform = None
    args.release_notes = "Updated notes"
    meta = dict(
        app_id="demo",
        version="1.0.0",
        target="enterprise-only",
        sha256=hashlib.sha256(b"a").hexdigest(),
    )
    monkeypatch.setattr(sb, "verified_package", lambda *_: meta)
    monkeypatch.setattr(
        remote,
        "verified_hosted",
        lambda *a: pytest.fail("hosted inspection must not run without confirmation"),
    )

    def service(url, **kw):
        path = url.removeprefix(sb.API)
        if path == "apps/17/":
            return {"app_id": "demo", "draft": False}
        if path == "presigned_url/":
            return {"url": "https://s3.amazonaws.com/bucket", "fields": {"key": "k"}}
        if path.endswith("/upload/"):
            return {"id": 41}
        if path.endswith("validation/41/"):
            return {"result": "Pass"}
        if path.endswith("packages/41/"):
            return {"release_id": 23}
        if path.endswith("releases/"):
            return {
                "results": [
                    {
                        "release_id": 23,
                        "release_name": "1.0.0",
                        "sha256": meta["sha256"],
                        "public": True,
                    }
                ]
            }
        pytest.fail(f"unexpected API call: {url}")

    monkeypatch.setattr(remote, "request_json", service)
    monkeypatch.setattr(sb, "upload_object", lambda *a: "object")
    with pytest.raises(ValueError, match="Enterprise-only listing selection"):
        sb.submit_splunkbase(args)


@pytest.mark.parametrize(
    ("code", "expected_state"), [(429, "validated"), (503, "metadata_uncertain")]
)
def test_metadata_patch_rejection_and_uncertain_outcome_are_journaled(
    tmp_path, monkeypatch, code, expected_state
):
    args, _ = release(tmp_path, monkeypatch)
    args.app_id = "17"
    args.public = None
    args.submit_review = args.accept_agreement = False
    args.product_version = []
    args.cim_version = []
    args.platform = None
    args.release_notes = "Updated notes"
    meta = dict(
        app_id="demo",
        version="1.0.0",
        target="dual",
        sha256=hashlib.sha256(b"a").hexdigest(),
    )
    monkeypatch.setattr(sb, "verified_package", lambda *_: meta)
    monkeypatch.setattr(sb, "upload_object", lambda *a: "object")

    def service(url, **kw):
        path = url.removeprefix(sb.API)
        if path == "apps/17/":
            return {"app_id": "demo", "draft": False}
        if path == "presigned_url/":
            return {"url": "https://s3.amazonaws.com/bucket", "fields": {"key": "k"}}
        if path.endswith("/upload/"):
            return {"id": 41}
        if path.endswith("validation/41/"):
            return {"result": "Pass"}
        if path.endswith("packages/41/"):
            return {"release_id": 23}
        if path.endswith("releases/"):
            return {
                "results": [
                    {
                        "release_id": 23,
                        "release_name": "1.0.0",
                        "sha256": meta["sha256"],
                        "public": False,
                    }
                ]
            }
        if kw.get("method") == "PATCH":
            raise remote.ServiceHTTPError(code)
        pytest.fail(f"unexpected API call: {url}")

    monkeypatch.setattr(remote, "request_json", service)
    with pytest.raises(remote.ServiceHTTPError):
        sb.submit_splunkbase(args)
    with remote.journal(tmp_path) as entries:
        assert next(iter(entries.values()))["state"] == expected_state


def test_splunkbase_edit_merges_existing_public_claims_before_patch(
    tmp_path, monkeypatch
):
    package = tmp_path / "demo.tgz"
    package.write_bytes(b"a")
    token = tmp_path / "token"
    token.write_text("test-token")
    token.chmod(0o600)
    meta = dict(
        app_id="demo",
        version="1.0.0",
        target="dual",
        sha256=hashlib.sha256(b"a").hexdigest(),
    )
    args = remote.build_parser().parse_args(
        [
            "submit-splunkbase",
            "--project",
            str(tmp_path),
            "--package",
            str(package),
            "--token-file",
            str(token),
            "--opt-in",
            "--app-id",
            "17",
            "--product-version",
            "9.4",
        ]
    )
    monkeypatch.setattr(sb, "verified_package", lambda *_: meta)
    monkeypatch.setattr(
        remote,
        "verified_hosted",
        lambda *a: pytest.fail("must fail runtime check before hosted"),
    )
    seen = []
    monkeypatch.setattr(
        sb,
        "verified_runtime",
        lambda p, m, e, plat, *, product_version: (
            seen.append((plat, product_version))
            or {"checks": [{"name": "installed-version", "status": "passed"}]}
        ),
    )

    def service(url, **kw):
        path = url.removeprefix(sb.API)
        if path == "apps/17/":
            return {"app_id": "demo"}
        if path == "presigned_url/":
            return {"url": "https://s3.amazonaws.com/bucket", "fields": {"key": "k"}}
        if path.endswith("/upload/"):
            return {"id": 41}
        if path.endswith("validation/41/"):
            return {"result": "Pass"}
        if path.endswith("packages/41/"):
            return {"release_id": 23}
        if path.endswith("releases/") and kw.get("method", "GET") == "GET":
            return {
                "results": [
                    {
                        "release_id": 23,
                        "release_name": "1.0.0",
                        "sha256": hashlib.sha256(b"a").hexdigest(),
                        "public": True,
                        "platform": "linux",
                        "cim_compatibility": [{"name": "5.2"}],
                        "version_compatibility": [{"name": "10.6"}],
                    }
                ]
            }
        if kw.get("method") == "PATCH":
            pytest.fail("PATCH must not run without 9.4 linux + CIM_versions")
        return {}

    class Uploaded:
        status = 204

        def __enter__(self):
            return self

        def __exit__(self, *_):
            pass

    monkeypatch.setattr(remote, "request_json", service)
    monkeypatch.setattr(remote._OPENER, "open", lambda req, **kw: Uploaded())
    with pytest.raises(ValueError, match=r"Missing enterprise 9\.4 compatibility"):
        sb.submit_splunkbase(args)
    assert seen == [("enterprise", "9.4"), ("cloud", "9.4"), ("enterprise", "9.4")]


def test_splunkbase_journal_allows_clear_cim_and_followup_notes_on_submitted_release(
    tmp_path, monkeypatch
):
    args, _ = release(tmp_path, monkeypatch)
    patch_bodies = []

    def service(url, **kw):
        path = url.removeprefix(sb.API)
        if path == "apps/":
            return {"id": 17}
        if path == "apps/17/":
            return {"app_id": "demo", "draft": True}
        if path == "presigned_url/":
            return {"url": "https://s3.amazonaws.com/bucket", "fields": {"key": "k"}}
        if path.endswith("/upload/"):
            return {"id": 41}
        if path.endswith("validation/41/"):
            return {"result": "Pass"}
        if path.endswith("packages/41/"):
            return {"release_id": 23}
        if path.endswith("required_fields/"):
            return {"missing_fields": []}
        if path == "agreement/":
            return {"agreement": {"id": 9}}
        if path.endswith("releases/") and kw.get("method", "GET") == "GET":
            return {
                "results": [
                    {
                        "release_id": 23,
                        "release_name": "1.0.0",
                        "sha256": hashlib.sha256(b"a").hexdigest(),
                        "public": False,
                    }
                ]
            }
        if kw.get("method") == "PATCH":
            patch_bodies.append(kw["body"])
        return {}

    class Uploaded:
        status = 204

        def __enter__(self):
            return self

        def __exit__(self, *_):
            pass

    monkeypatch.setattr(remote, "request_json", service)
    monkeypatch.setattr(remote._OPENER, "open", lambda req, **kw: Uploaded())
    assert sb.submit_splunkbase(args)["state"] == "submitted"

    followup = remote.build_parser().parse_args(
        [
            "submit-splunkbase",
            "--project",
            str(tmp_path),
            "--package",
            str(args.package),
            "--token-file",
            args.token_file,
            "--opt-in",
            "--app-id",
            "17",
            "--clear-cim-versions",
            "--release-notes",
            "Corrected notes",
        ]
    )
    res = sb.submit_splunkbase(followup)
    assert res["state"] == "submitted"
    assert patch_bodies[-1] == {"CIM_versions": [], "release_notes": "Corrected notes"}
    assert sb.submit_splunkbase(args)["submitted"]
    patch_bodies.clear()
    sb.submit_splunkbase(followup)
    assert patch_bodies == [{"CIM_versions": [], "release_notes": "Corrected notes"}]


def test_splunkbase_409_conflict_allows_retry(tmp_path, monkeypatch):
    args, _ = release(tmp_path, monkeypatch)
    attempts = {"upload": 0}

    def service(url, **kw):
        path = url.removeprefix(sb.API)
        if path == "apps/":
            return {"id": 17}
        if path == "apps/17/":
            return {"app_id": "demo", "draft": True}
        if path == "presigned_url/":
            return {"url": "https://s3.amazonaws.com/bucket", "fields": {"key": "k"}}
        if path.endswith("/upload/"):
            attempts["upload"] += 1
            if attempts["upload"] == 1:
                raise remote.ServiceHTTPError(409)
            return {"id": 41}
        if path.endswith("validation/41/"):
            return {"result": "Pass"}
        if path.endswith("packages/41/"):
            return {"release_id": 23}
        if path.endswith("required_fields/"):
            return {"missing_fields": []}
        if path == "agreement/":
            return {"agreement": {"id": 9}}
        if path.endswith("releases/") and kw.get("method", "GET") == "GET":
            return {
                "results": [
                    {
                        "release_id": 23,
                        "release_name": "1.0.0",
                        "sha256": hashlib.sha256(b"a").hexdigest(),
                        "public": True,
                    }
                ]
            }
        return {}

    class Uploaded:
        status = 204

        def __enter__(self):
            return self

        def __exit__(self, *_):
            pass

    monkeypatch.setattr(remote, "request_json", service)
    monkeypatch.setattr(remote._OPENER, "open", lambda req, **kw: Uploaded())
    with pytest.raises(remote.ServiceHTTPError):
        sb.submit_splunkbase(args)
    assert sb.submit_splunkbase(args)["state"] == "submitted"
    assert attempts["upload"] == 2


def test_splunkbase_release_lookup_paginates_with_release_id_and_total(
    tmp_path, monkeypatch
):
    args, _ = release(tmp_path, monkeypatch)
    args.app_id = "17"
    args.submit_review = args.accept_agreement = False
    args.public = None
    args.product_version = []
    args.platform = None
    args.release_notes = "Updated"
    pages = []

    def service(url, **kw):
        path = url.removeprefix(sb.API)
        if path == "apps/17/":
            return {"app_id": "demo", "draft": False}
        if path == "presigned_url/":
            return {"url": "https://s3.amazonaws.com/bucket", "fields": {"key": "k"}}
        if path.endswith("/upload/"):
            return {"id": 41}
        if path.endswith("validation/41/"):
            return {"result": "Pass"}
        if path.endswith("packages/41/"):
            return {"release_id": 23}
        if path == "apps/17/releases/":
            pages.append(1)
            return {
                "page": 1,
                "limit": 1,
                "total": 2,
                "results": [
                    {
                        "release_id": 10,
                        "release_name": "0.9.0",
                        "sha256": hashlib.sha256(b"old").hexdigest(),
                        "public": False,
                    }
                ],
            }
        if path == "apps/17/releases/?page=2":
            pages.append(2)
            return {
                "page": 2,
                "limit": 1,
                "total": 2,
                "results": [
                    {
                        "release_id": 23,
                        "release_name": "1.0.0",
                        "sha256": hashlib.sha256(b"a").hexdigest(),
                        "public": False,
                        "version_compatibility": ["10.6"],
                    }
                ],
            }
        return {}

    class Uploaded:
        status = 204

        def __enter__(self):
            return self

        def __exit__(self, *_):
            pass

    monkeypatch.setattr(remote, "request_json", service)
    monkeypatch.setattr(remote._OPENER, "open", lambda req, **kw: Uploaded())
    assert sb.submit_splunkbase(args)["state"] == "prepared"
    assert pages == [1, 2]


def test_splunkbase_release_lookup_rejects_missing_official_checksum(
    monkeypatch,
):
    meta = {"sha256": hashlib.sha256(b"a").hexdigest(), "version": "1.0.0"}
    monkeypatch.setattr(
        remote,
        "request_json",
        lambda *a, **k: {
            "total": 1,
            "results": [{"release_id": "23", "release_name": "1.0.0", "public": False}],
        },
    )
    with pytest.raises(ValueError, match="SHA-256"):
        sb._find_release(sb.API + "apps/17/", "23", meta, "token")
