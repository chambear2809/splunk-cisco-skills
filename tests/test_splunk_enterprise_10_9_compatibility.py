"""Regression checks for the self-managed Splunk Enterprise 10.9 contract."""

from __future__ import annotations

import importlib.util
import json
import shutil
import subprocess
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "skills/shared/lib"))
from platform_versions import (  # noqa: E402
    classify_enterprise_version,
    platform_default,
    platform_minor_train,
)


def load_audit():
    path = ROOT / "skills/shared/scripts/audit_splunk_enterprise_10_9_compatibility.py"
    spec = importlib.util.spec_from_file_location("enterprise_10_9_audit", path)
    module = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(module)
    return module


def test_enterprise_10_9_version_classification_and_defaults() -> None:
    assert platform_default("enterprise_version") == "10.9.0.3"
    assert platform_default("enterprise_image") == "splunk/splunk:10.9.0.3"
    assert platform_default("enterprise_doc_train") == "10.9"
    assert platform_minor_train("10.9.0.3") == "10.9"
    assert classify_enterprise_version("10.9.0.3") == "supported"
    assert classify_enterprise_version("10.7.0") == "cloud-only"
    assert classify_enterprise_version("10.8.0") == "cloud-only"
    assert classify_enterprise_version("10.5.2605") == "not-publicly-released"
    assert classify_enterprise_version("9.4.15", today=date(2026, 12, 25)) == "end-of-support"
    assert classify_enterprise_version("9.4.15", today=date(2026, 12, 1)) == "supported"


def test_all_canonical_skills_have_explicit_enterprise_10_9_status() -> None:
    payload = load_audit().audit()
    assert payload["ok"] is True, payload["findings"]
    assert payload["skill_count"] == len(list((ROOT / "skills").glob("*/SKILL.md")))
    assert payload["counts"]["blocked"] == 1
    assert payload["counts"]["supported"] > 0
    assert payload["counts"]["conditional"] > 0
    assert payload["counts"]["delegated"] > 0
    assert payload["counts"]["not-applicable"] > 0


def test_generated_enterprise_10_9_matrix_is_current() -> None:
    module = load_audit()
    payload = module.audit()
    assert (ROOT / "SPLUNK_ENTERPRISE_10_9_COMPATIBILITY.md").read_text(
        encoding="utf-8"
    ) == module.render(payload)


def test_enterprise_10_9_supported_skills_require_explicit_10_9_package_evidence() -> None:
    payload = load_audit().audit()
    for row in payload["skills"]:
        if row["packages"] and row["status"] == "supported":
            assert all(package["supports"] for package in row["packages"]), row["skill"]


def test_host_setup_rejects_root_service_user_for_enterprise_10_9() -> None:
    for bad_user in ("root", "ROOT", "0", "00", ""):
        result = subprocess.run(
            [
                "bash",
                str(ROOT / "skills/splunk-enterprise-host-setup/scripts/setup.sh"),
                "--phase",
                "download",
                "--service-user",
                bad_user,
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        assert result.returncode != 0, f"expected refusal for --service-user {bad_user!r}"
        assert "10.9" in (result.stderr + result.stdout)


def test_host_setup_sidecars_enabled_for_enterprise_10_6_and_10_9() -> None:
    script = f"""
set -euo pipefail
source <(sed -n '/^enterprise_106_sidecars_enabled()/,/^}}/p' "{ROOT}/skills/splunk-enterprise-host-setup/scripts/setup.sh")
for v in 10.6.0.5 10.6.2.5 10.9.0.3 11.0.0; do
  PACKAGE_VERSION="$v"
  enterprise_106_sidecars_enabled || {{ echo "EXPECTED ENABLED: $v" >&2; exit 1; }}
done
for v in 10.4.3 10.2.7 10.0.5 9.4.15 ""; do
  PACKAGE_VERSION="$v"
  if enterprise_106_sidecars_enabled; then
    echo "EXPECTED DISABLED: $v" >&2
    exit 1
  fi
done
"""
    result = subprocess.run(["bash", "-c", script], capture_output=True, text=True, check=False)
    assert result.returncode == 0, result.stderr


def test_uf_setup_renders_s2s_auth_mode_and_supports_macos_arm64(tmp_path: Path) -> None:
    out_dir = tmp_path / "uf-out"
    result = subprocess.run(
        [
            "bash",
            str(ROOT / "skills/splunk-universal-forwarder-setup/scripts/setup.sh"),
            "--phase",
            "render",
            "--target-os",
            "macos",
            "--target-arch",
            "arm64",
            "--source",
            "local",
            "--file",
            str(tmp_path / "splunkforwarder-10.9.0.3-ea9017c935fa-darwin-arm64.tgz"),
            "--enroll",
            "enterprise-indexers",
            "--server-list",
            "idx01.example.com:9997",
            "--s2s-auth-mode",
            "auto",
            "--output-dir",
            str(out_dir),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    outputs_conf = next(out_dir.rglob("outputs.conf")).read_text(encoding="utf-8")
    assert "s2sAuthMode = auto" in outputs_conf
    metadata = json.loads(next(out_dir.rglob("metadata.json")).read_text(encoding="utf-8"))
    assert metadata["target_arch"] == "arm64"
    assert metadata["s2s_auth_mode"] == "auto"

    win_dir = tmp_path / "uf-win"
    win_result = subprocess.run(
        [
            "bash",
            str(ROOT / "skills/splunk-universal-forwarder-setup/scripts/setup.sh"),
            "--phase",
            "render",
            "--target-os",
            "windows",
            "--source",
            "local",
            "--file",
            str(tmp_path / "splunkforwarder-10.9.0.3-ea9017c935fa-windows-x64.msi"),
            "--enroll",
            "enterprise-indexers",
            "--server-list",
            "idx01.example.com:9997",
            "--s2s-auth-mode",
            "strict",
            "--output-dir",
            str(win_dir),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert win_result.returncode == 0, win_result.stderr
    ps1 = next(win_dir.rglob("install-universal-forwarder.ps1")).read_text(encoding="utf-8")
    assert "$S2sAuthMode = 'strict'" in ps1
    assert "s2sAuthMode = $S2sAuthMode" in ps1


def test_federated_search_renders_allow_loopback_provider_and_enforces_10_9_guards(
    tmp_path: Path,
) -> None:
    renderer = ROOT / "skills/splunk-federated-search-setup/scripts/render_assets.py"
    spec_path = tmp_path / "spec.json"
    spec_path.write_text(
        json.dumps(
            {
                "providers": [
                    {
                        "name": "local_std",
                        "type": "splunk",
                        "mode": "standard",
                        "host_port": "sh01.example.com:8089",
                        "service_account": "fed_svc",
                        "password_file": "/tmp/fed_pass",
                        "allow_loopback_provider": True,
                    }
                ]
            }
        ),
        encoding="utf-8",
    )
    out_dir = tmp_path / "fed-out"
    result = subprocess.run(
        [sys.executable, str(renderer), "--spec", str(spec_path), "--output-dir", str(out_dir)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    federated_conf = next(out_dir.rglob("federated.conf.template")).read_text(encoding="utf-8")
    apply_rest = next(out_dir.rglob("apply-rest.sh")).read_text(encoding="utf-8")
    status_sh = next(out_dir.rglob("status.sh")).read_text(encoding="utf-8")
    assert "allowLoopbackProvider = true" in federated_conf
    assert "'allowLoopbackProvider': \"true\"" in apply_rest
    assert "allowLoopbackProvider" in status_sh

    # Transparent mode rejects allow_loopback_provider.
    bad_transparent = tmp_path / "bad-transparent.json"
    bad_transparent.write_text(
        json.dumps(
            {
                "providers": [
                    {
                        "name": "trans_std",
                        "type": "splunk",
                        "mode": "transparent",
                        "host_port": "sh02.example.com:8089",
                        "service_account": "fed_svc",
                        "password_file": "/tmp/fed_pass",
                        "allow_loopback_provider": True,
                    }
                ]
            }
        ),
        encoding="utf-8",
    )
    bad_res = subprocess.run(
        [sys.executable, str(renderer), "--spec", str(bad_transparent), "--output-dir", str(tmp_path / "bad-t")],
        capture_output=True,
        text=True,
        check=False,
    )
    assert bad_res.returncode != 0
    assert "standard mode" in (bad_res.stderr + bad_res.stdout)

    # Case-only duplicate provider names must fail across S2S and specialized handoff types.
    dup_spec = tmp_path / "dup.json"
    dup_spec.write_text(
        json.dumps(
            {
                "providers": [
                    {
                        "name": "MyProvider",
                        "type": "splunk",
                        "mode": "standard",
                        "host_port": "sh01.example.com:8089",
                        "service_account": "fed_svc",
                        "password_file": "/tmp/fed_pass",
                    },
                    {
                        "name": "myprovider",
                        "type": "aws_lake",
                    },
                ]
            }
        ),
        encoding="utf-8",
    )
    dup_res = subprocess.run(
        [sys.executable, str(renderer), "--spec", str(dup_spec), "--output-dir", str(tmp_path / "bad-dup")],
        capture_output=True,
        text=True,
        check=False,
    )
    assert dup_res.returncode != 0
    assert "case-insensitive" in (dup_res.stderr + dup_res.stdout)


def test_latest_enterprise_download_parser_tolerates_stale_banner_and_fails_closed(
    tmp_path: Path,
) -> None:
    ent_html = tmp_path / "ent.html"
    ent_html.write_text(
        """
        <h1>Splunk Enterprise 10.4.2</h1>
        <h2>Splunk Enterprise 10.9.0.3</h2>
        <a data-link="https://download.splunk.com/products/splunk/releases/10.9.0.3/linux/splunk-10.9.0.3-ea9017c935fa-linux-amd64.tgz"
           data-sha512="https://download.splunk.com/products/splunk/releases/10.9.0.3/linux/splunk-10.9.0.3-ea9017c935fa-linux-amd64.tgz.sha512"
           data-version="10.9.0.3">Download</a>
        """,
        encoding="utf-8",
    )
    no_prose_html = tmp_path / "no-prose.html"
    no_prose_html.write_text(
        """
        <a data-link="https://download.splunk.com/products/splunk/releases/10.9.0.3/linux/splunk-10.9.0.3-ea9017c935fa-linux-amd64.tgz"
           data-sha512="https://download.splunk.com/products/splunk/releases/10.9.0.3/linux/splunk-10.9.0.3-ea9017c935fa-linux-amd64.tgz.sha512"
           data-version="10.9.0.3">Download</a>
        """,
        encoding="utf-8",
    )
    conflict_html = tmp_path / "conflict.html"
    conflict_html.write_text(
        """
        <h1>Splunk Enterprise 10.4.2</h1>
        <h2>Splunk Enterprise 10.9.0.3</h2>
        <a data-link="https://download.splunk.com/products/splunk/releases/10.9.0.3/linux/splunk-10.9.0.3-ea9017c935fa-linux-amd64.tgz"
           data-sha512="https://download.splunk.com/products/splunk/releases/10.9.0.3/linux/splunk-10.9.0.3-ea9017c935fa-linux-amd64.tgz.sha512"
           data-version="10.9.0.3">Download</a>
        <a data-link="https://download.splunk.com/products/splunk/releases/10.6.2.5/linux/splunk-10.6.2.5-aaaaaaaaaaaa-linux-amd64.deb"
           data-sha512="https://download.splunk.com/products/splunk/releases/10.6.2.5/linux/splunk-10.6.2.5-aaaaaaaaaaaa-linux-amd64.deb.sha512"
           data-version="10.6.2.5">Download</a>
        """,
        encoding="utf-8",
    )
    uf_html = tmp_path / "uf.html"
    uf_html.write_text(
        """
        <h1>Splunk Universal Forwarder 10.4.2</h1>
        <h2>Splunk Universal Forwarder 10.9.0.3</h2>
        <a data-arch="ARM"
           data-link="https://download.splunk.com/products/universalforwarder/releases/10.9.0.3/osx/splunkforwarder-10.9.0.3-ea9017c935fa-darwin-arm64.tgz"
           data-sha512="https://download.splunk.com/products/universalforwarder/releases/10.9.0.3/osx/splunkforwarder-10.9.0.3-ea9017c935fa-darwin-arm64.tgz.sha512"
           data-version="10.9.0.3">Download</a>
        """,
        encoding="utf-8",
    )
    script = f"""
set -euo pipefail
source "{ROOT}/skills/shared/lib/credential_helpers.sh"
source "{ROOT}/skills/shared/lib/host_bootstrap_helpers.sh"
hbs_fetch_url_text() {{ cat "$1"; }}
ent="$(hbs_resolve_latest_enterprise_download_metadata tgz "{ent_html}")"
uf="$(hbs_resolve_latest_universal_forwarder_download_metadata macos arm64 tgz "{uf_html}")"
if hbs_resolve_latest_enterprise_download_metadata tgz "{no_prose_html}" >/dev/null 2>&1; then
  echo "EXPECTED FAILURE FOR MISSING PROSE" >&2
  exit 1
fi
if hbs_resolve_latest_enterprise_download_metadata tgz "{conflict_html}" >/dev/null 2>&1; then
  echo "EXPECTED FAILURE FOR CONFLICTING DOWNLOAD VERSIONS" >&2
  exit 1
fi
printf '%s\\n%s\\n' "$ent" "$uf"
"""
    result = subprocess.run(["bash", "-c", script], capture_output=True, text=True, check=False)
    assert result.returncode == 0, result.stderr
    lines = result.stdout.strip().splitlines()
    assert len(lines) == 2
    ent_data = json.loads(lines[0])
    uf_data = json.loads(lines[1])
    assert ent_data["version"] == "10.9.0.3"
    assert ent_data["package_url"].endswith("splunk-10.9.0.3-ea9017c935fa-linux-amd64.tgz")
    assert uf_data["version"] == "10.9.0.3"
    assert uf_data["target_arch"] == "arm64"
    assert uf_data["filename"] == "splunkforwarder-10.9.0.3-ea9017c935fa-darwin-arm64.tgz"


def test_enterprise_10_9_audit_runs_relocated_without_git(tmp_path: Path) -> None:
    relocated = tmp_path / "relocated 10 9 library"
    shutil.copytree(ROOT / "skills/shared", relocated / "skills/shared")
    shutil.copy2(ROOT / "skills/catalog.yaml", relocated / "skills/catalog.yaml")
    for path in (ROOT / "skills").glob("*/SKILL.md"):
        destination = relocated / path.relative_to(ROOT)
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, destination)
    result = subprocess.run(
        [
            sys.executable,
            "-S",
            str(relocated / "skills/shared/scripts/audit_splunk_enterprise_10_9_compatibility.py"),
            "--json",
        ],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        check=False,
        timeout=30,
    )
    assert result.returncode == 0, result.stderr
    payload = json.loads(result.stdout)
    assert payload["ok"] is True
    assert payload["skill_count"] == len(list((ROOT / "skills").glob("*/SKILL.md")))
