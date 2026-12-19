"""Exercise the package dashboard checks without authenticating to Splunk."""

import json
import os
import subprocess
from pathlib import Path

import pytest

VALIDATOR = (
    Path(__file__).resolve().parents[1]
    / "skills/cisco-secure-email-web-gateway-setup/scripts/validate.sh"
)


@pytest.fixture
def validator(tmp_path):
    stubs = r"""
SPLUNK_URI=https://mock.example
log() { echo "$*"; }
warn_if_current_skill_role_unsupported() { :; }
load_splunk_credentials() { :; }
get_session_key() { echo mock; }
rest_check_app() { :; }
rest_get_app_version() { echo example; }
platform_check_index() { :; }
rest_get_conf_value() { echo "$DEFINITION"; }
splunk_curl() { echo "$VIEW"; }
form_urlencode_pairs() { echo "$*"; }
splunk_curl_post() { [[ "$2" == *"index=$EXPECTED_INDEX "* && "$3" == */"$EXPECTED_APP"/search/jobs ]] || return 1; echo "$RESULT"; }
validate_splunk_index_name() { [[ "$1" =~ ^[a-z_]+$ ]]; }
require_arg() { :; }
"""
    path = tmp_path / "validate.sh"
    marker = 'source "${SCRIPT_DIR}/../../shared/lib/credential_helpers.sh"'
    source = VALIDATOR.read_text()
    assert marker in source
    path.write_text(source.replace(marker, stubs))
    return path


@pytest.mark.parametrize("product,index", [("esa", "email"), ("wsa", "netproxy")])
@pytest.mark.parametrize(
    "case",
    ["valid", "hidden", "wrong-index", "wrong-app", "no-data", "error", "wrong-macro"],
)
def test_selected_gateway_dashboard(validator, product, index, case):
    macro = f"Cisco_{product.upper()}_Index" if case != "wrong-macro" else "Other"
    content = {
        "isVisible": case != "hidden",
        "eai:data": f"<form><query>index IN `{macro}`</query></form>",
    }
    entry = {
        "name": f"cisco_{product}_dashboard",
        "content": content,
        "acl": {
            "app": "other" if case == "wrong-app" else f"Splunk_TA_cisco-{product}"
        },
    }
    definition = f'("default","{index}{"_old" if case == "wrong-index" else ""}")'
    result = {"results": [{"count": "0" if case == "no-data" else "3"}]}
    if case == "error":
        result["messages"] = [{"type": "ERROR"}]
    env = dict(
        os.environ,
        EXPECTED_INDEX=index,
        EXPECTED_APP=f"Splunk_TA_cisco-{product}",
        DEFINITION=definition,
        VIEW=json.dumps({"entry": [entry]}),
        RESULT=json.dumps(result),
    )
    run = subprocess.run(
        ["bash", str(validator), "--product", product, "--strict"],
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert (run.returncode == 0) == (case == "valid"), run.stdout + run.stderr
    assert "Validation Summary" in run.stdout
