"""Regression checks for inspected Exchange and Microsoft Security package surfaces."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

from tests.regression_helpers import REPO_ROOT


def run_renderer(skill: str, args: list[str], tmp_path: Path) -> Path:
    if skill == "splunk-microsoft-security-ta-setup":
        args = [*args, "--output-dir", str(tmp_path)]
        command = ["bash", str(REPO_ROOT / "skills" / skill / "scripts" / "setup.sh"), *args]
    else:
        command = ["bash", str(REPO_ROOT / "skills" / skill / "scripts" / "setup.sh"), *args,
                   "--output-dir", str(tmp_path), "--json"]
    result = subprocess.run(
        command,
        cwd=REPO_ROOT, capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    return tmp_path


def test_exchange_render_covers_package_source_types_and_perfmon_handoffs(tmp_path: Path) -> None:
    run_renderer("splunk-microsoft-exchange-ta-setup", ["--phase", "render", "--products", "exchange"], tmp_path)
    out = tmp_path / "splunk-microsoft-exchange-ta"
    inputs = (out / "inputs.local.conf.template").read_text(encoding="utf-8")
    validation = (out / "validation-searches.spl").read_text(encoding="utf-8")
    for value in ("MSExchange:2013:ThrottlingPolicy", "MSExchange:2013:Database-Stats", "MSWindows:2003:IIS", "MSWindows:2012:IIS"):
        assert value in validation or value in inputs
    for stanza in ("Total_Processor_Time", "DotNET_CLR_Memory", "MSExchange_Control_Panel", "MSExchangeAB"):
        assert f"[perfmon://{stanza}]" in inputs
    assert inputs.count("disabled = 1") >= 20


def test_microsoft_security_validation_records_legacy_package_sourcetypes(tmp_path: Path) -> None:
    run_renderer("splunk-microsoft-security-ta-setup", ["--render", "--feeds", "incidents"], tmp_path)
    out = tmp_path / "splunk-microsoft-security-ta"
    validation = (out / "validation-searches.spl").read_text(encoding="utf-8")
    metadata = json.loads((out / "metadata.json").read_text(encoding="utf-8"))
    for value in ("ms:defender:atp", "stash_ms_advance_hunt", "stash_ms_update_incident"):
        assert value in validation
        assert value in metadata["sourcetypes"]
    assert "validation-only" in validation


def test_microsoft_security_validator_help() -> None:
    result = subprocess.run(
        ["bash", str(REPO_ROOT / "skills/splunk-microsoft-security-ta-setup/scripts/validate.sh"), "--help"],
        cwd=REPO_ROOT, capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0
