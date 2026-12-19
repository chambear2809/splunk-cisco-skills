"""Physical disk completion requires matching data and both packaged views."""

import os
import subprocess
from pathlib import Path

import pytest

SCRIPT = (
    Path(__file__).resolve().parents[1]
    / "skills/cisco-intersight-setup/scripts/validate.sh"
)


@pytest.mark.parametrize(
    "case", ["ok", "wrong-macro", "hidden", "no-disk", "no-model", "invalid-count"]
)
def test_disk_completion(case, tmp_path):
    marker = 'source "${SCRIPT_DIR}/../../shared/lib/credential_helpers.sh"'
    stubs = r"""
log() { echo "$*"; }
validate_splunk_index_name() { [[ "$1" == test_disk ]]; }
warn_if_current_skill_role_unsupported() { :; }
load_splunk_credentials() { SPLUNK_URI=https://example.invalid; }
get_session_key() { echo session; }
rest_check_app() { :; }
rest_get_app_version() { echo 3.3.1; }
platform_check_index() { [[ "$3" == test_disk ]]; }
rest_get_conf_value() {
    if [[ "$4" != macros ]]; then echo true
    elif [[ "$CASE" == wrong-macro ]]; then echo 'index IN (test_disk_old)'
    else echo 'index IN (test_disk)'; fi
}
splunk_curl() {
    local hidden=false
    if [[ "$CASE" == hidden ]]; then hidden=true; fi
    echo '{"entry":[{"name":"disk_health_overview"},{"name":"server_disk_troubleshooting","content":{"disabled":'"$hidden"'}}]}'
}
rest_list_ta_stanzas() { echo '{"entry":[{"name":"test"}]}'; }
rest_count_live_inputs() { echo 1; }
rest_count_conf_stanzas() { echo 1; }
rest_oneshot_search() {
    if [[ "$CASE" == invalid-count ]]; then echo invalid
    elif [[ "$CASE" == no-disk || "$3" != *"index=test_disk earliest=-24h sourcetype=cisco:intersight:metrics source=physical_disk"* ]]; then echo 0
    else echo 2; fi
}
form_urlencode_pairs() { echo "$*"; }
splunk_curl_post() {
    if [[ "$2" == *"nodename=cisco_intersight.cisco_intersight_physical_disk index=test_disk"* && "$CASE" != no-model ]]; then
        echo '{"results":[{"count":"2"}]}'
    else echo '{"results":[]}'; fi
}
"""
    local_script = tmp_path / "validate.sh"
    assert marker in SCRIPT.read_text()
    local_script.write_text(SCRIPT.read_text().replace(marker, stubs))
    result = subprocess.run(
        [
            "bash",
            str(local_script),
            "--completion",
            "--index",
            "test_disk",
            "--physical-disk-metrics",
        ],
        env=dict(os.environ, CASE=case),
        text=True,
        capture_output=True,
        check=False,
    )
    assert "Validation Summary" in result.stdout, result.stderr
    assert (result.returncode == 0) == (case == "ok"), result.stdout + result.stderr
