import os
import subprocess
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def test_disk_input_requires_inspected_installed_version(tmp_path):
    script = ROOT / "skills/cisco-intersight-setup/scripts/setup.sh"
    source = script.read_text().replace(
        'source "${SCRIPT_DIR}/../../shared/lib/credential_helpers.sh"',
        'source "${SCRIPT_DIR}/helpers.sh"',
    ).replace(
        'source "${SCRIPT_DIR}/../../shared/lib/platform_version_helpers.sh"',
        '',
    )
    local_script = tmp_path / "setup.sh"
    local_script.write_text(source)
    (tmp_path / "helpers.sh").write_text('''
log() { echo "$*"; }
require_arg() { [ "$2" -ge 2 ]; }
warn_if_current_skill_role_unsupported() { :; }
load_splunk_credentials() { SPLUNK_URI=https://example.invalid; }
get_session_key() { echo session; }
rest_check_app() { return 0; }
rest_get_app_version() { echo "$TEST_APP_VERSION"; }
form_urlencode_pairs() { printf '%s ' "$@"; }
rest_create_input() { printf '%s\\n' "$*" >> "$TEST_MUTATIONS"; }
rest_get_live_input_counts() { echo '1 1 0'; }
log_platform_restart_guidance() { :; }
''')
    marker = tmp_path / "mutations"
    for version, expected in (("3.1.1", False), ("3.3.1", True), ("3.3.2", False)):
        marker.unlink(missing_ok=True)
        result = subprocess.run(
            ["bash", str(local_script), "--enable-inputs", "--account", "A",
             "--index", "intersight", "--input-type", "physical_disk_metrics",
             "--target-splunk-version", "10.6", "--accept-unsupported-platform"],
            env={**os.environ, "TEST_APP_VERSION": version, "TEST_MUTATIONS": str(marker)},
            text=True, capture_output=True, check=False,
        )
        assert (result.returncode == 0) is expected, result.stdout + result.stderr
        assert marker.exists() is expected
        if expected:
            body = marker.read_text()
            assert "A_physical_disk_metrics" in body
            assert "interval 1800" in body
            assert "metrics physical_disk physical_disk_metrics All" in body

    for version, disk_expected in (("3.1.1", False), ("3.3.1", True)):
        marker.unlink(missing_ok=True)
        result = subprocess.run(
            ["bash", str(local_script), "--enable-inputs", "--account", "A",
             "--index", "intersight", "--input-type", "all",
             "--target-splunk-version", "10.6", "--accept-unsupported-platform"],
            env={**os.environ, "TEST_APP_VERSION": version, "TEST_MUTATIONS": str(marker)},
            text=True, capture_output=True, check=False,
        )
        assert result.returncode == 0, result.stdout + result.stderr
        assert ("A_physical_disk_metrics" in marker.read_text()) is disk_expected
