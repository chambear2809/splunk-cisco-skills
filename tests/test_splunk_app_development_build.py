from __future__ import annotations

import json
import os
import shutil
import subprocess
import tarfile
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SETUP = ROOT / "skills/splunk-app-development/scripts/setup.sh"


def run(
    *args: str, check: bool = True, env: dict[str, str] | None = None
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["bash", str(SETUP), *args],
        cwd=ROOT,
        text=True,
        capture_output=True,
        check=check,
        env=env,
    )


def test_init_and_build_all_starters(tmp_path: Path) -> None:
    for starter in ("parsing", "ucc", "dashboard", "spl2"):
        if starter == "ucc" and not shutil.which("ucc-gen"):
            continue
        project = tmp_path / starter
        run(
            "--phase",
            "init",
            "--project",
            str(project),
            "--starter",
            starter,
            "--app-id",
            f"demo_{starter}",
            "--name",
            "Demo App",
        )
        result = run("--phase", "build", "--project", os.path.relpath(project, ROOT))
        evidence = json.loads((project / "build-evidence.json").read_text())
        assert evidence["target"] == "dual"
        archive = Path(evidence["archive"])
        assert archive.is_file()
        with tarfile.open(archive) as handle:
            names = handle.getnames()
            assert all(item.mode in (0o600, 0o700) for item in handle)
            if starter == "ucc":
                config = json.load(
                    handle.extractfile(
                        "demo_ucc/appserver/static/js/build/globalConfig.json"
                    )
                )
                services = config["pages"]["inputs"]["services"]
                assert any(service["name"] == "sample_input" for service in services)
        assert archive.stat().st_mode & 0o777 == 0o400
        assert names and all(
            name == f"demo_{starter}" or name.startswith(f"demo_{starter}/")
            for name in names
        )
        assert result.stdout


def test_enterprise_only_requires_explicit_confirmation_and_reason(
    tmp_path: Path,
) -> None:
    project = tmp_path / "enterprise"
    failed = run(
        "--phase",
        "init",
        "--project",
        str(project),
        "--starter",
        "parsing",
        "--app-id",
        "demo_enterprise",
        "--target",
        "enterprise-only",
        check=False,
    )
    assert failed.returncode != 0
    run(
        "--phase",
        "init",
        "--project",
        str(project),
        "--starter",
        "parsing",
        "--app-id",
        "demo_enterprise",
        "--target",
        "enterprise-only",
        "--accept-enterprise-only",
        "--reason",
        "requires Enterprise-local workload management",
    )
    manifest = json.loads((project / "project.json").read_text())
    assert manifest["target"] == "enterprise-only"
    assert manifest["enterprise_only_reason"]


def test_ucc_requires_official_generator(tmp_path: Path) -> None:
    env = os.environ.copy()
    env["PATH"] = "/usr/bin:/bin"
    failed = run(
        "--phase",
        "init",
        "--project",
        str(tmp_path / "missing"),
        "--starter",
        "ucc",
        "--app-id",
        "demo_missing",
        check=False,
        env=env,
    )
    assert failed.returncode != 0
    assert "official ucc-gen" in failed.stderr


def test_build_removes_local_user_state(tmp_path: Path) -> None:
    project = tmp_path / "state"
    run(
        "--phase",
        "init",
        "--project",
        str(project),
        "--starter",
        "dashboard",
        "--app-id",
        "demo_state",
    )
    (project / "demo_state/local").mkdir()
    (project / "demo_state/local/user.conf").write_text("secret=state\n")
    run("--phase", "build", "--project", str(project))
    evidence = json.loads((project / "build-evidence.json").read_text())
    with tarfile.open(evidence["archive"]) as handle:
        assert all("/local/" not in name for name in handle.getnames())


def test_starter_layouts_are_product_specific(tmp_path: Path) -> None:
    dashboard = tmp_path / "dashboard"
    run(
        "--phase",
        "init",
        "--project",
        str(dashboard),
        "--starter",
        "dashboard",
        "--app-id",
        "demo_dashboard",
    )
    studio_view = dashboard / "demo_dashboard/default/data/ui/views/dashboard.xml"
    assert (
        "is_visible = 1" in (dashboard / "demo_dashboard/default/app.conf").read_text()
    )
    assert studio_view.is_file()
    assert 'version="2"' in studio_view.read_text()
    assert not (
        dashboard / "demo_dashboard/default/data/ui/views/dashboard.json"
    ).exists()

    spl2 = tmp_path / "spl2"
    run(
        "--phase",
        "init",
        "--project",
        str(spl2),
        "--starter",
        "spl2",
        "--app-id",
        "demo_spl2",
    )
    assert (spl2 / "demo_spl2/default/data/spl2/_resources.spl2").is_file()
    assert not (spl2 / "demo_spl2/default/spl2").exists()

    if shutil.which("ucc-gen"):
        ucc = tmp_path / "ucc"
        run(
            "--phase",
            "init",
            "--project",
            str(ucc),
            "--starter",
            "ucc",
            "--app-id",
            "demo_ucc",
        )
        assert (ucc / "globalConfig.json").is_file()
        manifest = json.loads((ucc / "demo_ucc/package/app.manifest").read_text())
        assert manifest["schemaVersion"] == "2.0.0"
        assert (ucc / "demo_ucc/package/app.manifest").is_file()

    parsing = tmp_path / "parsing"
    run(
        "--phase",
        "init",
        "--project",
        str(parsing),
        "--starter",
        "parsing",
        "--app-id",
        "demo_parsing",
    )
    assert (parsing / "fixtures/sample.log").is_file()
    assert not (parsing / "demo_parsing/fixtures/sample.log").exists()


def test_build_is_reproducible(tmp_path: Path) -> None:
    project = tmp_path / "repeat"
    run(
        "--phase",
        "init",
        "--project",
        str(project),
        "--starter",
        "dashboard",
        "--app-id",
        "demo_repeat",
    )
    run("--phase", "build", "--project", str(project))
    first = (project / "dist/demo_repeat-0.1.0.tgz").read_bytes()
    run("--phase", "build", "--project", str(project))
    assert first == (project / "dist/demo_repeat-0.1.0.tgz").read_bytes()


def test_ucc_keeps_explicit_python_requirements_stanza_by_stanza():
    import sys

    sys.path.insert(0, str(SETUP.parent))
    from build import with_python_requirements

    explicit = "[input_a]\npython.required = 3.13, 3.14\npython.version = python3\n"
    source = explicit + "[input_b]\npython.version = python3\n"
    assert with_python_requirements(source) == source + "python.required = 3.13\n"


def test_generic_starters_emit_release_build_without_invalid_reload_triggers(
    tmp_path: Path,
) -> None:
    project = tmp_path / "parsing"
    run(
        "--phase",
        "init",
        "--project",
        str(project),
        "--starter",
        "parsing",
        "--app-id",
        "demo_parse",
        "--build",
        "7",
    )
    conf = (project / "demo_parse/default/app.conf").read_text()
    assert "state = enabled" in conf
    assert "build = 7" in conf
    assert "is_visible = 0" in conf
    assert "[triggers]" not in conf
    assert "reload.props" not in conf
    assert "reload.transforms" not in conf


def test_version_upgrade_advances_generated_build(tmp_path: Path) -> None:
    project = tmp_path / "upgrade"
    run(
        "--phase",
        "init",
        "--project",
        str(project),
        "--starter",
        "parsing",
        "--app-id",
        "demo_upgrade",
        "--build",
        "4",
    )
    run("--phase", "build", "--project", str(project))
    manifest = json.loads((project / "project.json").read_text())
    manifest["version"] = "0.2.0"
    (project / "project.json").write_text(json.dumps(manifest))
    run("--phase", "build", "--project", str(project))
    evidence = json.loads((project / "build-evidence.json").read_text())
    assert evidence["build"] == 5
    with tarfile.open(project / "dist/demo_upgrade-0.2.0.tgz") as archive:
        assert (
            "build = 5"
            in archive.extractfile("demo_upgrade/default/app.conf").read().decode()
        )
    # Rebuilding the same version must preserve the automatically advanced build.
    run("--phase", "build", "--project", str(project))
    evidence = json.loads((project / "build-evidence.json").read_text())
    assert evidence["build"] == 5
    assert json.loads((project / "project.json").read_text())["build"] == 5
    with tarfile.open(project / "dist/demo_upgrade-0.2.0.tgz") as archive:
        assert (
            "build = 5"
            in archive.extractfile("demo_upgrade/default/app.conf").read().decode()
        )


def test_legacy_project_preserves_source_build(tmp_path: Path) -> None:
    project = tmp_path / "legacy"
    run(
        "--phase",
        "init",
        "--project",
        str(project),
        "--starter",
        "parsing",
        "--app-id",
        "demo_legacy",
        "--build",
        "9",
    )
    manifest = json.loads((project / "project.json").read_text())
    manifest.pop("build")
    (project / "project.json").write_text(json.dumps(manifest))
    run("--phase", "build", "--project", str(project))
    evidence = json.loads((project / "build-evidence.json").read_text())
    assert evidence["build"] == 9


def test_ucc_build_rewrites_generated_release_build() -> None:
    from build import with_app_build, with_app_identity

    source = "[install]\nenabled = true\nbuild = 1\n\n[launcher]\nversion = 1.0.0\n"
    assert "build = 9" in with_app_build(source, 9)

    source = "[launcher]\nlabel = unchanged\n\n[id]\nversion = 1.0.0\n"
    updated = with_app_identity("[install]\nbuild = 1\n\n" + source, "2.0.0", 9)
    assert "[launcher]\nlabel = unchanged" in updated
    assert "[id]\nversion = 2.0.0" in updated


def test_rebuild_preserves_immutable_artifact_by_sha256(tmp_path: Path) -> None:
    project = tmp_path / "immutable"
    run(
        "--phase",
        "init",
        "--project",
        str(project),
        "--starter",
        "parsing",
        "--app-id",
        "demo_imm",
    )
    run("--phase", "build", "--project", str(project))
    first_evidence = json.loads((project / "build-evidence.json").read_text())
    first_immutable = Path(first_evidence["immutable_archive"])
    assert first_immutable.is_file()
    first_bytes = first_immutable.read_bytes()

    (project / "demo_imm/README.md").write_text("updated\n", encoding="utf-8")
    run("--phase", "build", "--project", str(project))
    second_evidence = json.loads((project / "build-evidence.json").read_text())
    second_immutable = Path(second_evidence["immutable_archive"])
    assert second_immutable != first_immutable
    assert first_immutable.read_bytes() == first_bytes
    assert second_immutable.is_file()


def test_corrupted_immutable_artifact_is_replaced_with_verified_copy(
    tmp_path: Path,
) -> None:
    project = tmp_path / "corrupt"
    run(
        "--phase",
        "init",
        "--project",
        str(project),
        "--starter",
        "parsing",
        "--app-id",
        "demo_corrupt",
    )
    run("--phase", "build", "--project", str(project))
    evidence = json.loads((project / "build-evidence.json").read_text())
    immutable = Path(evidence["immutable_archive"])
    expected_bytes = (project / "dist/demo_corrupt-0.1.0.tgz").read_bytes()

    immutable.chmod(0o600)
    immutable.write_bytes(expected_bytes[:20])
    run("--phase", "build", "--project", str(project))
    assert immutable.read_bytes() == expected_bytes


def test_init_rejects_reserved_app_ids(tmp_path: Path) -> None:
    for reserved in ("NUL", "con", "COM1.app"):
        failed = run(
            "--phase",
            "init",
            "--project",
            str(tmp_path / reserved),
            "--starter",
            "parsing",
            "--app-id",
            reserved,
            check=False,
        )
        assert failed.returncode != 0


def test_bump_phase_syncs_version_build_and_app_manifest(tmp_path: Path) -> None:
    project = tmp_path / "bump"
    run(
        "--phase",
        "init",
        "--project",
        str(project),
        "--starter",
        "parsing",
        "--app-id",
        "demo_bump",
    )
    run("--phase", "bump", "--project", str(project), "--version", "1.2.3")
    run("--phase", "bump", "--project", str(project), "--version", "1.2.3")
    assert (
        run(
            "--phase",
            "bump",
            "--project",
            str(project),
            "--version",
            "1.2.4",
            "--build",
            "1",
            check=False,
        ).returncode
        != 0
    )
    proj = json.loads((project / "project.json").read_text())
    assert proj["version"] == "1.2.3"
    assert proj["build"] == 2
    manifest = json.loads((project / "demo_bump/app.manifest").read_text())
    assert manifest["info"]["id"]["version"] == "1.2.3"
    run("--phase", "build", "--project", str(project))
    with tarfile.open(project / "dist/demo_bump-1.2.3.tgz") as archive:
        conf = archive.extractfile("demo_bump/default/app.conf").read().decode()
        assert "build = 2" in conf
        assert "version = 1.2.3" in conf


def test_parsing_starter_includes_magic_six_props_and_app_manifest(
    tmp_path: Path,
) -> None:
    project = tmp_path / "magic6"
    run(
        "--phase",
        "init",
        "--project",
        str(project),
        "--starter",
        "parsing",
        "--app-id",
        "demo_magic",
    )
    props = (project / "demo_magic/default/props.conf").read_text()
    for key in (
        "SHOULD_LINEMERGE = false",
        "LINE_BREAKER =",
        "TIME_PREFIX =",
        "TIME_FORMAT =",
        "MAX_TIMESTAMP_LOOKAHEAD =",
        "TRUNCATE =",
    ):
        assert key in props
    assert (project / "demo_magic/app.manifest").is_file()


def test_legacy_ucc_build_reads_packaged_app_conf(tmp_path):
    from build import release_build

    source = tmp_path / "legacy"
    conf = source / "package/default/app.conf"
    conf.parent.mkdir(parents=True)
    conf.write_text("[install]\nbuild = 17\n")
    assert release_build(tmp_path, {"starter": "ucc"}, source) == 17


def test_build_accepts_inline_version_comment(tmp_path):
    project = tmp_path / "comments"
    run(
        "--phase",
        "init",
        "--project",
        str(project),
        "--starter",
        "parsing",
        "--app-id",
        "comment_app",
    )
    conf = project / "comment_app/default/app.conf"
    conf.write_text(
        conf.read_text().replace("version = 0.1.0", "version = 0.1.0 # release")
    )
    run("--phase", "build", "--project", str(project))
