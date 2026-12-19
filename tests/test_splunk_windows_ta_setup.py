"""Regression coverage for the Windows TA's full ingest readiness contract."""

from __future__ import annotations

import subprocess
import os
from pathlib import Path

from tests.regression_helpers import REPO_ROOT


VALIDATE = REPO_ROOT / "skills/splunk-windows-ta-setup/scripts/validate.sh"


def test_windows_validate_help_is_available() -> None:
    result = subprocess.run(
        ["bash", str(VALIDATE), "--help"],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0
    assert "--completion" in result.stdout


def test_dns_monitor_renders_disabled(tmp_path: Path) -> None:
    result = subprocess.run(
        ["python3", str(REPO_ROOT / "skills/splunk-windows-ta-setup/scripts/render_assets.py"),
         "--output-dir", str(tmp_path)],
        cwd=REPO_ROOT, capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    files = list(tmp_path.rglob("inputs.local.conf.template"))
    assert len(files) == 1
    dns = files[0].read_text(encoding="utf-8").split("[MonitorNoHandle://", 1)[1]
    assert "disabled = 1" in dns
    assert "sourcetype = MSAD:NT6:DNS" in dns


def test_rendered_validation_covers_rendered_inputs(tmp_path: Path) -> None:
    result = subprocess.run(
        ["python3", str(REPO_ROOT / "skills/splunk-windows-ta-setup/scripts/render_assets.py"),
         "--output-dir", str(tmp_path)],
        cwd=REPO_ROOT, capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    spl = next(tmp_path.rglob("validation-searches.spl")).read_text(encoding="utf-8")
    for sourcetype in (
        "WinEventLog:Security",
        "WinEventLog:Microsoft-Windows-Windows Defender/Operational",
        "WinEventLog:Microsoft-Windows-PowerShell/Operational",
        "WinEventLog:Microsoft-Windows-TaskScheduler/Operational",
        "MSAD:NT6:DNS",
        "Perfmon:PhysicalDisk",
        "Perfmon:System",
        "WinHostMon",
    ):
        assert sourcetype in spl


def _mocked_validator(tmp_path: Path) -> Path:
    """Copy the validator with REST/credential calls replaced by deterministic mocks."""
    source = VALIDATE.read_text(encoding="utf-8")
    marker = 'source "${SCRIPT_DIR}/../../shared/lib/credential_helpers.sh"'
    stubs = r'''
SPLUNK_URI="https://mock.example"
log() { printf '%s\n' "$*"; }
load_splunk_credentials() { return 0; }
get_session_key() { printf 'mock-session\n'; }
check_current_skill_role_for_validation() { return 0; }
rest_check_app() { return 0; }
rest_get_app_version() { printf '12.0.0\n'; }
rest_count_live_inputs() { printf '1\n'; }
platform_check_index() { return 0; }
splunk_curl() {
    if [[ "${TEST_NO_DASHBOARD:-}" == 1 ]]; then printf '%s\n' '{"entry":[]}';
    else printf '%s\n' '{"entry":[{"name":"microsoft_windows_dashboard","content":{"disabled":"0"}}]}'; fi
}
rest_oneshot_search() {
    case "$*" in
        *'earliest=-4h'*) printf '3\n' ;;
        *'WinEventLog:System'*) printf '0\n' ;;
        *'WinEventLog:Security'*) printf '3\n' ;;
        *'Perfmon:CPU'*) printf '2\n' ;;
        *) printf '0\n' ;;
    esac
}
validate_splunk_index_name() { return 0; }
require_arg() { return 0; }
'''
    assert marker in source
    path = tmp_path / "windows-validator.sh"
    path.write_text(source.replace(marker, stubs), encoding="utf-8")
    path.chmod(0o755)
    return path


def test_windows_completion_only_requires_selected_channels(tmp_path: Path) -> None:
    script = _mocked_validator(tmp_path)
    selected = subprocess.run(
        ["bash", str(script), "--completion", "--event-channels", "Security"],
        capture_output=True, text=True, check=False,
    )
    assert selected.returncode == 0, selected.stdout + selected.stderr

    missing_selected = subprocess.run(
        ["bash", str(script), "--completion", "--event-channels", "System"],
        capture_output=True, text=True, check=False,
    )
    assert missing_selected.returncode != 0
    assert "No WinEventLog:System events" in missing_selected.stdout

    perfmon = subprocess.run(
        ["bash", str(script), "--completion", "--perfmon-objects", "CPU,Memory"],
        capture_output=True, text=True, check=False,
    )
    assert perfmon.returncode != 0
    assert "No Perfmon:Memory events" in perfmon.stdout

    dashboard = subprocess.run(
        ["bash", str(script), "--completion", "--event-channels", "Security"],
        env={**os.environ, "TEST_NO_DASHBOARD": "1"},
        capture_output=True, text=True, check=False,
    )
    assert dashboard.returncode != 0
    assert "Dashboard is missing, disabled, or inaccessible" in dashboard.stdout

    # An empty event-channel selection is valid when only Perfmon is being
    # reviewed; it must not create an unsupported empty-channel failure.
    perfmon_only = subprocess.run(
        ["bash", str(script), "--completion", "--event-channels", "  ", "--perfmon-objects", "CPU"],
        capture_output=True, text=True, check=False,
    )
    assert perfmon_only.returncode == 0, perfmon_only.stdout + perfmon_only.stderr

    whitespace_both_empty = subprocess.run(
        ["bash", str(script), "--completion", "--event-channels", " \t ", "--perfmon-objects", " \t "],
        capture_output=True, text=True, check=False,
    )
    assert whitespace_both_empty.returncode != 0
    assert "No event channels or Perfmon objects selected" in whitespace_both_empty.stdout
