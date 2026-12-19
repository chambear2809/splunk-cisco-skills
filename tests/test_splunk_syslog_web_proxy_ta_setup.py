"""Regression coverage for package-backed F5 and NGINX input surfaces."""

from __future__ import annotations

import json
import subprocess
import tempfile
from pathlib import Path

from tests.regression_helpers import REPO_ROOT


RENDER = REPO_ROOT / "skills/splunk-syslog-web-proxy-ta-setup/scripts/render_assets.py"


def render(products: str, output_dir: str) -> dict:
    result = subprocess.run(
        [
            "python3",
            str(RENDER),
            "--products",
            products,
            "--output-dir",
            output_dir,
            "--json",
        ],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    return json.loads(result.stdout)


def test_nginx_package_input_and_api_source_type_are_rendered() -> None:
    with tempfile.TemporaryDirectory() as tmpdir:
        render("nginx", tmpdir)
        out = Path(tmpdir) / "splunk-syslog-web-proxy-ta"
        inputs = (out / "inputs.local.conf.template").read_text(encoding="utf-8")
        account = (out / "account-setup.md").read_text(encoding="utf-8")
        assert "[nginx_status://nginx_plus_status]" in inputs
        assert "sourcetype = nginx:plus:api" in inputs
        assert "nginx_plus_types = processes,connections,slabs,http,stream,resolvers,ssl" in inputs
        assert "nginx_status://nginx_plus_status" in account


def test_f5_package_input_and_exact_icontrol_source_types_are_rendered() -> None:
    with tempfile.TemporaryDirectory() as tmpdir:
        render("f5", tmpdir)
        out = Path(tmpdir) / "splunk-syslog-web-proxy-ta"
        inputs = (out / "inputs.local.conf.template").read_text(encoding="utf-8")
        handoff = (out / "transport-handoff.md").read_text(encoding="utf-8")
        account = (out / "account-setup.md").read_text(encoding="utf-8")
        assert "[f5_task://f5_api_collection]" in inputs
        assert "hec_name =" in inputs
        for sourcetype in (
            "f5:bigip:ltm:locallb:icontrol",
            "f5:bigip:gtm:globallb:icontrol",
            "f5:bigip:system:systeminfo:icontrol",
            "f5:bigip:system:statistics:icontrol",
            "f5:bigip:system:disk:icontrol",
        ):
            assert sourcetype in handoff
        assert "f5_task://f5_api_collection" in account


def test_api_stubs_are_disabled_and_do_not_embed_credentials() -> None:
    with tempfile.TemporaryDirectory() as tmpdir:
        render("nginx,f5", tmpdir)
        inputs = (
            Path(tmpdir) / "splunk-syslog-web-proxy-ta" / "inputs.local.conf.template"
        ).read_text(encoding="utf-8")
        assert inputs.count("disabled = 1") >= 2
        assert "password" not in inputs.lower()
        assert "token" not in inputs.lower()
