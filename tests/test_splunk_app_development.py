"""Exercise policy and evidence checks for the splunk-app-development entry point."""

import hashlib
import io
import sys
import tarfile
from pathlib import Path

import pytest

sys.path.insert(
    0,
    str(Path(__file__).resolve().parents[1] / "skills/splunk-app-development/scripts"),
)
import validation as v  # noqa: E402


def package_fixture(tmp_path, additional=None):
    project = tmp_path / "project"
    project.mkdir()
    v.save(
        project / "project.json",
        {"app_id": "demo", "version": "1.0.0", "starter": "parsing", "target": "dual"},
    )
    package = project / "demo-1.0.0.tgz"
    files = {
        "demo/default/app.conf": b"[package]\nid = demo\n[launcher]\nversion = 1.0.0\n"
    }
    files.update(additional or {})
    with tarfile.open(package, "w:gz") as archive:
        for name, value in files.items():
            info = tarfile.TarInfo(name)
            info.size = len(value)
            archive.addfile(info, io.BytesIO(value))
    return project, package


def runtime_checks(meta, names, observed="fixture readback"):
    return [
        {
            "name": key,
            "observed": observed if key != "installed-version" else meta["version"],
            "status": "passed",
            **(
                {"app_id": meta["app_id"], "app_version": meta["version"]}
                if key == "installed-version"
                else {}
            ),
        }
        for key in names
    ]


@pytest.mark.parametrize(
    "additional",
    [
        {"demo/local/savedsearches.conf": b"private"},
        {"demo/default/config.conf": b"[auth]\nclient_secret = fixture-value\n"},
        {"../second/app.conf": b"test"},
        {"wrong/default/app.conf": b"test"},
        {"demo/.env": b"test"},
        {"demo/default/app.conf": b"[package]\nid=other\n[launcher]\nversion=1.0.0"},
    ],
)
def test_preflight_refuses_unsafe_contents(tmp_path, additional):
    project, package = package_fixture(tmp_path, additional)
    with pytest.raises(ValueError):
        v.inspect_contents(v.identity(project, package), package, tmp_path / "scratch")


def test_preflight_accepts_empty_credential_followed_by_setting(tmp_path):
    project, package = package_fixture(
        tmp_path,
        {"demo/default/config.conf": b"[auth]\npassword =\nusername = admin\n"},
    )
    v.inspect_contents(v.identity(project, package), package, tmp_path / "scratch")


def test_inspection_and_smoke_are_bound_to_bytes(tmp_path, monkeypatch):
    project, package = package_fixture(tmp_path)
    report = {
        "reports": [
            {
                "app_package_id": "demo",
                "app_version": "1.0.0",
                "summary": {"success": 4, "failure": 0, "error": 0},
                "groups": [
                    {
                        "name": "check_app",
                        "checks": [
                            {"name": f"ok_{i}", "result": "success"} for i in range(4)
                        ],
                    }
                ],
            }
        ]
    }
    monkeypatch.setattr(v.shutil, "which", lambda _: "splunk-appinspect")

    def runner(command, check):
        assert v.digest(Path(command[2])) == v.digest(package)
        assert command.count("--included-tags") == 4
        v.save(Path(command[command.index("--output-file") + 1]), report)
        return type("Result", (), {"returncode": 0})

    monkeypatch.setattr(v.subprocess, "run", runner)
    inspected = v.verify_local(project, package, {})
    meta = v.verified_package(project, package)
    assert (
        inspected["sha256"]
        == meta["sha256"]
        == hashlib.sha256(package.read_bytes()).hexdigest()
    )
    smoke = dict(
        meta,
        platform="cloud",
        cloud_experience="victoria",
        environment="nonproduction",
        topology="sh1",
        platform_build="test",
        status="passed",
        checks=[dict(name="installed-version", status="passed", observed="1.0.0")],
    )
    v.save(v.runtime_path(project, meta, "nonproduction", "cloud"), smoke)
    with pytest.raises(ValueError, match="Missing runtime"):
        v.verified_runtime(project, meta)
    report["reports"][0]["summary"]["error"] = 1
    with pytest.raises(ValueError, match="did not complete"):
        v.verify_local(project, package, {})
    with pytest.raises(ValueError):
        v.verified_package(project, package)
    package.write_bytes(b"changed")
    with pytest.raises(ValueError):
        v.verified_package(project, package)


def test_cloud_disposition_is_scoped_to_target_and_check():
    identity = {"app_id": "demo", "version": "1.0.0", "target": "enterprise-only"}
    report = {
        "reports": [
            {
                "app_package_id": "demo",
                "app_version": "1.0.0",
                "summary": {"failure": 1, "success": 5, "error": 0},
                "groups": [
                    {
                        "name": "Cloud Operations",
                        "checks": [
                            {"name": "example", "result": "failure", "tags": ["cloud"]},
                            *[
                                {"name": f"ok_{i}", "result": "success"}
                                for i in range(5)
                            ],
                        ],
                    }
                ],
            }
        ]
    }
    assert (
        v.check_report(
            report, identity, {"example": "Requires a customer-managed runtime"}
        )["failure"]
        == 1
    )
    with pytest.raises(ValueError):
        v.check_report(report, dict(identity, target="dual"), {"example": "Reviewed"})
    report["reports"][0]["groups"][0]["name"] = "check_security"
    with pytest.raises(ValueError, match="example"):
        v.check_report(report, identity, {"example": "Reviewed"})


def test_cloud_smoke_is_bound_to_the_qualified_experience(tmp_path):
    project, package = package_fixture(tmp_path)
    meta = v.identity(project, package)
    report = dict(
        meta,
        environment="nonproduction",
        platform="cloud",
        cloud_experience="victoria",
        platform_build="10.6",
        topology="Victoria SHC",
        status="passed",
        checks=runtime_checks(
            meta, ("installed-version", "ingest", "fields", "dashboard-inventory")
        ),
    )
    v.save(v.runtime_path(project, meta, "nonproduction", "cloud", "victoria"), report)
    assert v.verified_runtime(project, meta, experience="victoria") == report
    v.save(v.runtime_path(project, meta, "nonproduction", "cloud", "classic"), report)
    with pytest.raises(ValueError, match="different Cloud experience"):
        v.verified_runtime(project, meta, experience="classic")


def test_runtime_evidence_is_separate_per_product_version(tmp_path):
    project, package = package_fixture(tmp_path)
    meta = v.identity(project, package)
    report = dict(
        meta,
        environment="nonproduction",
        platform="enterprise",
        platform_build="10.6",
        topology="standalone",
        status="passed",
        checks=runtime_checks(
            meta, ("installed-version", "ingest", "fields", "dashboard-inventory")
        ),
    )
    v.save(
        v.runtime_path(
            project, meta, "nonproduction", "enterprise", product_version="10.6"
        ),
        report,
    )
    assert (
        v.verified_runtime(
            project, meta, "nonproduction", "enterprise", product_version="10.6"
        )
        == report
    )
    with pytest.raises(ValueError, match="Missing nonproduction runtime evidence"):
        v.verified_runtime(
            project, meta, "nonproduction", "enterprise", product_version="10.7"
        )


def test_record_runtime_cli_writes_versioned_receipt_and_consumes_it(
    tmp_path, monkeypatch
):
    project, package = package_fixture(tmp_path)
    meta = v.identity(project, package)
    smoke = dict(
        meta,
        environment="nonproduction",
        platform="enterprise",
        platform_build="10.6.0.5 build 86587d4e3b27",
        topology="standalone",
        status="passed",
        checks=runtime_checks(
            meta, ("installed-version", "ingest", "fields", "dashboard-inventory")
        ),
    )
    smoke_path = tmp_path / "smoke.json"
    v.save(smoke_path, smoke)
    monkeypatch.setattr(v, "verified_package", lambda *_: meta)
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "validation.py",
            "record-runtime",
            "--project",
            str(project),
            "--package",
            str(package),
            "--smoke-report",
            str(smoke_path),
        ],
    )
    v.main()

    def qualified(version):
        return v.verified_runtime(
            project, meta, "nonproduction", "enterprise", product_version=version
        )

    other = {**smoke, "platform_build": "9.4.2"}
    v.record_runtime(project, meta, other)
    assert qualified("9.4") == other
    assert (
        v.verified_runtime(
            project, meta, "nonproduction", "enterprise", product_version="10.6"
        )["platform_build"]
        == "10.6.0.5 build 86587d4e3b27"
    )
    assert qualified("10.6.0.5") == smoke
    with pytest.raises(ValueError):
        qualified("10.6.0.6")
    cloud = {
        **smoke,
        "platform": "cloud",
        "cloud_experience": "victoria",
        "platform_build": "86587d4e3b27",
        "product_version": "10.6.2605",
    }
    v.record_runtime(project, meta, cloud)
    assert v.verified_runtime(project, meta, experience="victoria") == cloud
    assert v.verified_runtime(project, meta, product_version="10.6") == cloud
    failed = {
        **cloud,
        "status": "failed",
        "checks": [{**check, "status": "failed"} for check in cloud["checks"]],
    }
    with pytest.raises(ValueError, match="qualification failed"):
        v.record_runtime(project, meta, failed)
    with pytest.raises(ValueError, match="qualification failed"):
        v.verified_runtime(project, meta, product_version="10.6")


def test_enterprise_exceptions_do_not_waive_appinspect_execution_errors(
    tmp_path, monkeypatch
):
    project, package = package_fixture(tmp_path)
    v.save(
        project / "project.json",
        {
            "app_id": "demo",
            "version": "1.0.0",
            "starter": "parsing",
            "target": "enterprise-only",
            "enterprise_only_reason": "Requires Enterprise tier",
        },
    )
    report = {
        "reports": [
            {
                "app_package_id": "demo",
                "app_version": "1.0.0",
                "summary": {"success": 5, "failure": 1, "error": 0},
                "groups": [
                    {
                        "name": "check_cloud_constraints",
                        "checks": [{"name": "example", "result": "failure"}],
                    }
                ],
            }
        ]
    }
    monkeypatch.setattr(v.shutil, "which", lambda _: "splunk-appinspect")

    def runner(command, check):
        v.save(Path(command[command.index("--output-file") + 1]), report)
        return type("Result", (), {"returncode": 1})

    monkeypatch.setattr(v.subprocess, "run", runner)
    with pytest.raises(ValueError, match="AppInspect exited 1"):
        v.verify_local(
            project, package, {"example": "Requires customer-managed Enterprise tier"}
        )
    meta = v.identity(project, package)
    evidence = v.local_evidence(project, meta)
    assert not (evidence / "inspection.json").exists()
    v.save(
        evidence / "inspection.json",
        dict(
            meta,
            exceptions={"example": "Reviewed Cloud check"},
            report_sha256=v.digest(evidence / "appinspect.json"),
        ),
    )
    with pytest.raises(ValueError, match="successful AppInspect process exit"):
        v.verified_package(project, package)


def test_family_claim_blocks_when_patch_has_unresolved_failure_and_clears_on_pass(
    tmp_path,
):
    project, package = package_fixture(tmp_path)
    meta = v.identity(project, package)
    base = dict(
        meta,
        environment="nonproduction",
        platform="enterprise",
        platform_build="10.6.0.5",
        topology="standalone",
        status="passed",
        checks=runtime_checks(
            meta, ("installed-version", "ingest", "fields", "dashboard-inventory")
        ),
    )
    failed = {
        **base,
        "status": "failed",
        "checks": [{**c, "status": "failed"} for c in base["checks"]],
    }
    with pytest.raises(ValueError, match="qualification failed"):
        v.record_runtime(project, meta, failed)
    v.record_runtime(project, meta, {**base, "platform_build": "10.6.1.2"})
    with pytest.raises(ValueError, match="10.6.0.5"):
        v.verified_runtime(
            project, meta, "nonproduction", "enterprise", product_version="10.6"
        )
    v.record_runtime(project, meta, base)
    assert (
        v.verified_runtime(
            project, meta, "nonproduction", "enterprise", product_version="10.6"
        )["platform_build"]
        == "10.6.0.5"
    )


@pytest.mark.parametrize(
    "member,payload",
    [
        ("demo/lib/grpc.so", b"\xcf\xfa\xed\xfe" + b"\x00" * 16),
        ("demo/lib/win.pyd", b"MZ" + b"\x00" * 16),
    ],
)
def test_dual_target_rejects_macos_macho_and_windows_pe_binaries(
    tmp_path, member, payload
):
    project, package = package_fixture(tmp_path, {member: payload})
    with pytest.raises(ValueError, match="non-Linux native binary"):
        v.inspect_contents(v.identity(project, package), package, tmp_path / "scratch")


def test_dual_target_allows_java_class_and_x86_64_elf_but_rejects_aarch64_elf(
    tmp_path,
):
    java_class = b"\xca\xfe\xba\xbe\x00\x00\x00\x41" + b"\x00" * 16
    x86_64_elf = b"\x7fELF\x02\x01\x01" + b"\x00" * 11 + b"\x3e\x00" + b"\x00" * 16
    aarch64_elf = b"\x7fELF\x02\x01\x01" + b"\x00" * 11 + b"\xb7\x00" + b"\x00" * 16

    (tmp_path / "ok").mkdir()
    (tmp_path / "bad").mkdir()
    project, package = package_fixture(
        tmp_path / "ok",
        {"demo/bin/Helper.class": java_class, "demo/bin/native.so": x86_64_elf},
    )
    v.inspect_contents(v.identity(project, package), package, tmp_path / "ok/scratch")

    bad_project, bad_package = package_fixture(
        tmp_path / "bad", {"demo/bin/arm.so": aarch64_elf}
    )
    with pytest.raises(ValueError, match="unsupported ELF binary"):
        v.inspect_contents(
            v.identity(bad_project, bad_package),
            bad_package,
            tmp_path / "bad/scratch",
        )


def test_runtime_gate_rejects_wrong_installed_app_version(tmp_path):
    project, package = package_fixture(tmp_path)
    meta = v.identity(project, package)
    bad = dict(
        meta,
        environment="nonproduction",
        platform="enterprise",
        platform_build="10.6.0.5",
        topology="standalone",
        status="passed",
        checks=[
            {
                "name": "installed-version",
                "observed": "9.9.9",
                "status": "passed",
                "app_id": meta["app_id"],
                "app_version": "9.9.9",
            },
            {"name": "ingest", "observed": "ok", "status": "passed"},
            {"name": "fields", "observed": "ok", "status": "passed"},
            {"name": "dashboard-inventory", "observed": "none", "status": "passed"},
        ],
    )
    with pytest.raises(ValueError, match="archive identity"):
        v.record_runtime(project, meta, bad)


def test_check_report_rejects_missing_groups_or_mismatched_counts():
    identity = {"app_id": "demo", "version": "1.0.0", "target": "dual"}
    with pytest.raises(ValueError, match="omitted detailed check groups"):
        v.check_report(
            {
                "reports": [
                    {
                        "app_package_id": "demo",
                        "app_version": "1.0.0",
                        "summary": {"success": 1, "failure": 0, "error": 0},
                    }
                ]
            },
            identity,
            {},
        )
    with pytest.raises(ValueError, match="disagree"):
        v.check_report(
            {
                "reports": [
                    {
                        "app_package_id": "demo",
                        "app_version": "1.0.0",
                        "summary": {
                            "success": 1,
                            "failure": 0,
                            "error": 0,
                            "manual_check": 0,
                        },
                        "groups": [
                            {
                                "name": "check_app",
                                "checks": [
                                    {"name": "ok_0", "result": "success"},
                                    {"name": "man_0", "result": "manual_check"},
                                ],
                            }
                        ],
                    }
                ]
            },
            identity,
            {},
        )


def test_standalone_pass_does_not_clear_cluster_failure(tmp_path):
    project, package = package_fixture(tmp_path)
    meta = v.identity(project, package)
    cluster_fail = dict(
        meta,
        environment="nonproduction",
        platform="enterprise",
        platform_build="10.6.0.5",
        topology="3-member SHC",
        status="failed",
        checks=[
            {
                "name": key,
                "observed": "failed",
                "status": "failed",
                **(
                    {"app_id": meta["app_id"], "app_version": meta["version"]}
                    if key == "installed-version"
                    else {}
                ),
            }
            for key in ("installed-version", "ingest", "fields", "dashboard-inventory")
        ],
    )
    with pytest.raises(ValueError, match="qualification failed"):
        v.record_runtime(project, meta, cluster_fail)
    standalone_pass = {
        **cluster_fail,
        "topology": "standalone",
        "status": "passed",
        "checks": [
            {**c, "status": "passed", "observed": "ok"} for c in cluster_fail["checks"]
        ],
    }
    v.record_runtime(project, meta, standalone_pass)
    with pytest.raises(ValueError, match="3-member SHC"):
        v.verified_runtime(
            project, meta, "nonproduction", "enterprise", product_version="10.6"
        )
    v.record_runtime(
        project,
        meta,
        {
            **cluster_fail,
            "status": "passed",
            "checks": [
                {**c, "status": "passed", "observed": "ok"}
                for c in cluster_fail["checks"]
            ],
        },
    )
    assert (
        v.verified_runtime(
            project, meta, "nonproduction", "enterprise", product_version="10.6"
        )["status"]
        == "passed"
    )


def test_enterprise_only_allows_omitted_package_id(tmp_path):
    project, package = package_fixture(
        tmp_path,
        {"demo/default/app.conf": b"[launcher]\nversion = 1.0.0\n"},
    )
    v.save(
        project / "project.json",
        {
            "app_id": "demo",
            "version": "1.0.0",
            "starter": "parsing",
            "target": "enterprise-only",
            "enterprise_only_reason": "Internal Enterprise app",
        },
    )
    v.inspect_contents(v.identity(project, package), package, tmp_path / "scratch")


def test_failed_installed_version_supersedes_prior_pass(tmp_path):
    project, package = package_fixture(tmp_path)
    meta = v.identity(project, package)
    good = dict(
        meta,
        environment="nonproduction",
        platform="enterprise",
        platform_build="10.6.0.5",
        topology="standalone",
        status="passed",
        checks=[
            {
                "name": "installed-version",
                "observed": "1.0.0",
                "status": "passed",
                "app_id": meta["app_id"],
                "app_version": meta["version"],
            },
            {"name": "ingest", "observed": "ok", "status": "passed"},
            {"name": "fields", "observed": "ok", "status": "passed"},
            {"name": "dashboard-inventory", "observed": "none", "status": "passed"},
        ],
    )
    v.record_runtime(project, meta, good)
    assert (
        v.verified_runtime(project, meta, "nonproduction", "enterprise")["status"]
        == "passed"
    )

    mismatch = {
        **good,
        "checks": [
            {"name": "installed-version", "observed": "0.9.0", "status": "passed"},
            *good["checks"][1:],
        ],
    }
    with pytest.raises(ValueError, match="Installed app identity"):
        v.record_runtime(project, meta, mismatch)
    with pytest.raises(ValueError, match="qualification failed"):
        v.verified_runtime(project, meta, "nonproduction", "enterprise")


def test_incomplete_failed_required_check_is_recorded_and_blocks_prior_pass(tmp_path):
    project, package = package_fixture(tmp_path)
    meta = v.identity(project, package)
    good = dict(
        meta,
        environment="nonproduction",
        platform="enterprise",
        platform_build="10.6.0.5",
        topology="standalone",
        status="passed",
        checks=runtime_checks(
            meta, ("installed-version", "ingest", "fields", "dashboard-inventory")
        ),
    )
    v.record_runtime(project, meta, good)
    stopped = {
        **good,
        "status": "failed",
        "checks": [
            {
                "name": "installed-version",
                "observed": "wrong app returned",
                "status": "failed",
            }
        ],
    }
    with pytest.raises(ValueError, match="qualification failed"):
        v.record_runtime(project, meta, stopped)
    with pytest.raises(ValueError, match="qualification failed"):
        v.verified_runtime(project, meta, "nonproduction", "enterprise")


def test_smoke_writer_rejects_malformed_check_before_receipt_write(tmp_path):
    project, package = package_fixture(tmp_path)
    meta = v.identity(project, package)
    malformed = dict(
        meta,
        environment="nonproduction",
        platform="enterprise",
        platform_build="10.6.0.5",
        topology="standalone",
        status="failed",
        checks=[{"name": "ingest", "status": "failed"}],
    )
    with pytest.raises(ValueError, match="Each runtime check"):
        v.record_runtime(project, meta, malformed)
    assert not (project / "evidence" / "runtime").exists()


def test_legacy_receipt_failure_is_cleared_by_matching_topology_retest(tmp_path):
    project, package = package_fixture(tmp_path)
    meta = v.identity(project, package)
    failed = dict(
        meta,
        environment="nonproduction",
        platform="cloud",
        cloud_experience="victoria",
        platform_build="10.6.2605",
        topology="Victoria SHC",
        status="failed",
        checks=[
            {
                "name": key,
                "observed": "failed",
                "status": "failed",
                **(
                    {"app_id": meta["app_id"], "app_version": meta["version"]}
                    if key == "installed-version"
                    else {}
                ),
            }
            for key in ("installed-version", "ingest", "fields", "dashboard-inventory")
        ],
    )
    index = v.runtime_path(
        project, meta, "nonproduction", "cloud", "victoria", "10.6.2605"
    ).with_name("receipts.json")
    v.save(
        index,
        {
            "reports": {"nonproduction-cloud-victoria-10.6.2605": failed},
            "selectors": {
                "nonproduction-cloud-victoria-10.6": "nonproduction-cloud-victoria-10.6.2605"
            },
        },
    )
    passed = {
        **failed,
        "status": "passed",
        "checks": [
            {**c, "status": "passed", "observed": "1.0.0"} for c in failed["checks"]
        ],
    }
    v.record_runtime(project, meta, passed)
    assert (
        v.verified_runtime(
            project, meta, "nonproduction", "cloud", "victoria", product_version="10.6"
        )["status"]
        == "passed"
    )


def test_enterprise_only_check_report_surfaces_package_id_finding_when_null():
    identity = {"app_id": "demo", "version": "1.0.0", "target": "enterprise-only"}
    report = {
        "reports": [
            {
                "app_package_id": None,
                "app_version": "1.0.0",
                "summary": {"success": 4, "failure": 1, "error": 0},
                "groups": [
                    {
                        "name": "check_package_id",
                        "checks": [
                            {"name": "check_for_valid_package_id", "result": "failure"},
                            *[
                                {"name": f"ok_{i}", "result": "success"}
                                for i in range(4)
                            ],
                        ],
                    }
                ],
            }
        ]
    }
    with pytest.raises(ValueError, match="check_for_valid_package_id"):
        v.check_report(report, identity, {})


def test_smoke_template_and_release_summary(tmp_path):
    project, package = package_fixture(tmp_path)
    tmpl = v.smoke_template(
        project,
        package,
        environment="nonproduction",
        platform="cloud",
        experience="victoria",
    )
    assert tmpl["cloud_experience"] == "victoria"
    names = {c["name"] for c in tmpl["checks"]}
    assert names == {"installed-version", "ingest", "fields", "dashboard-inventory"}
    meta = v.identity(project, package)
    with pytest.raises(ValueError):
        v.record_runtime(project, meta, tmpl)
    tmpl["status"] = "passed"
    tmpl["checks"] = runtime_checks(meta, sorted(names))
    tmpl["platform_build"] = "10.6.2605"
    tmpl["topology"] = "Victoria SHC"
    v.record_runtime(project, v.identity(project, package), tmpl)
    summary = v.release_summary(project, package)
    assert summary["local_inspection"]["status"] == "unverified"
    assert len(summary["runtime_observations"]) == 1
    assert summary["runtime_observations"][0]["status"] == "passed"


def test_summary_marks_unbound_hosted_receipt_as_unverified(tmp_path):
    project, package = package_fixture(tmp_path)
    meta = v.identity(project, package)
    path = project / "release-evidence" / "hosted" / meta["sha256"] / "public"
    v.save(path / "receipt.json", {"state": "passed", "request_id": "old"})
    summary = v.release_summary(project, package)
    assert summary["hosted_inspections"]["public"]["state"] == "unverified"


def test_summary_includes_legacy_runtime_receipt(tmp_path):
    project, package = package_fixture(tmp_path)
    meta = v.identity(project, package)
    receipt = {
        **meta,
        "environment": "nonproduction",
        "platform": "enterprise",
        "status": "passed",
        "platform_build": "10.6.0",
        "topology": "standalone",
        "checks": runtime_checks(
            meta, {"installed-version"} | v.REQUIRED_OBSERVATIONS["parsing"]
        ),
    }
    v.save(v.runtime_path(project, meta, "nonproduction", "enterprise"), receipt)
    observations = v.release_summary(project, package)["runtime_observations"]
    assert [row["status"] for row in observations] == ["passed"]


def test_flat_runtime_failure_survives_pass_for_another_topology(tmp_path):
    project, package = package_fixture(tmp_path)
    meta = v.identity(project, package)
    passed = dict(
        meta,
        environment="nonproduction",
        platform="enterprise",
        platform_build="10.6.0",
        topology="cluster",
        status="passed",
        checks=runtime_checks(
            meta, {"installed-version"} | v.REQUIRED_OBSERVATIONS["parsing"]
        ),
    )
    failed = {
        **passed,
        "status": "failed",
        "checks": [
            {"name": "ingest", "status": "failed", "observed": "No events received"}
        ],
    }
    v.save(v.runtime_path(project, meta, "nonproduction", "enterprise"), failed)
    v.record_runtime(project, meta, {**passed, "topology": "standalone"})
    with pytest.raises(ValueError, match="unresolved.*cluster"):
        v.verified_runtime(
            project, meta, "nonproduction", "enterprise", product_version="10.6"
        )
    summary = v.release_summary(project, package)
    assert {r["status"] for r in summary["runtime_observations"]} == {
        "passed",
        "failed",
    }
    v.record_runtime(project, meta, passed)
    assert (
        v.verified_runtime(project, meta, "nonproduction", "enterprise")["status"]
        == "passed"
    )
    assert all(
        r["status"] == "passed"
        for r in v.release_summary(project, package)["runtime_observations"]
    )
