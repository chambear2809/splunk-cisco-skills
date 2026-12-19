"""Regression coverage for the AppDynamics topology input on inspected releases."""

from pathlib import Path
import os
import subprocess


ROOT = Path(__file__).resolve().parents[1]
SETUP = ROOT / "skills/cisco-appdynamics-setup/scripts/setup.sh"
VALIDATE = ROOT / "skills/cisco-appdynamics-setup/scripts/validate.sh"


def test_topology_input_matches_331_package_contract_and_is_release_gated() -> None:
    text = SETUP.read_text(encoding="utf-8")
    assert 'TOPOLOGY_MIN_VERSION="3.3.1"' in text
    assert 'create_named_input "appdynamics_topology"' in text
    assert 'type "Topology"' in text
    assert 'global_account "${account}"' in text
    assert 'interval "3600"' in text
    assert 'application_list' in text
    assert "appdynamics_topology is qualified only for exact releases" in text
    assert "topology) enable_topology_input" in text
    assert "Topology input skipped: all mode automatically includes it only" in text


def test_version_gate_accepts_only_exact_331(tmp_path: Path) -> None:
    text = SETUP.read_text(encoding="utf-8")
    start = text.index("version_equals() {")
    end = text.index("\n}\n\nensure_topology_supported", start) + 2
    helper = tmp_path / "version-gate.sh"
    helper.write_text(
        "#!/usr/bin/env bash\nset -euo pipefail\n"
        + text[start:end]
        + "\nprintf '%s\\n' \"$(version_equals 3.3.1 3.3.1)\"\n"
        + "printf '%s\\n' \"$(version_equals 3.3.0 3.3.1)\"\n"
        + "printf '%s\\n' \"$(version_equals 3.3.2 3.3.1)\"\n"
        + "printf '%s\\n' \"$(version_equals 3.3.1-beta 3.3.1)\"\n",
        encoding="utf-8",
    )
    helper.chmod(0o700)
    result = subprocess.run(["bash", str(helper)], capture_output=True, text=True, check=True)
    assert result.stdout.splitlines() == ["yes", "no", "no", "no"]


def test_all_mode_preserves_reviewed_330_behavior() -> None:
    text = SETUP.read_text(encoding="utf-8")
    all_start = text.index("enable_all_inputs() {")
    all_end = text.index("\n}\n\nshow_dashboard_index_note", all_start)
    all_body = text[all_start:all_end]
    assert "Topology input skipped: all mode automatically includes it only" in all_body
    assert "ensure_topology_supported || return 1" not in all_body
    assert "8 inputs; analytics, custom, and unqualified topology excluded" in all_body


def test_validator_counts_topology_inputs() -> None:
    text = VALIDATE.read_text(encoding="utf-8")
    assert 'topology_inputs=$(rest_count_conf_stanzas' in text
    assert '"appdynamics_topology://"' in text
    assert 'Topology=${topology_inputs}' in text


def test_topology_mutation_requires_an_inspected_installed_release(tmp_path: Path) -> None:
    source = SETUP.read_text(encoding="utf-8").replace(
        'source "${SCRIPT_DIR}/../../shared/lib/credential_helpers.sh"',
        'source "${SCRIPT_DIR}/helpers.sh"',
    )
    script = tmp_path / "setup.sh"
    script.write_text(source, encoding="utf-8")
    (tmp_path / "helpers.sh").write_text('''
log() { echo "$*"; }
require_arg() { [ "$2" -ge 2 ]; }
warn_if_current_skill_role_unsupported() { :; }
load_splunk_credentials() { SPLUNK_URI=https://example.invalid; }
get_session_key() { echo session; }
rest_check_app() { return 0; }
rest_get_app_version() { printf '%s' "$TEST_APP_VERSION"; }
form_urlencode_pairs() { printf '%s ' "$@"; }
rest_create_input() { printf '%s\\n' "$*" >> "$TEST_MUTATIONS"; }
rest_get_live_input_counts() { echo '1 1 0'; }
log_platform_restart_guidance() { :; }
''', encoding="utf-8")
    marker = tmp_path / "mutations"
    for version, expected in (("3.3.0", True), ("3.3.1", True), ("3.3.1-beta", False), ("", False)):
        marker.unlink(missing_ok=True)
        result = subprocess.run(
            ["bash", str(script), "--enable-inputs", "--account", "A", "--index", "appdynamics", "--input-type", "topology"],
            env={**os.environ, "TEST_APP_VERSION": version, "TEST_MUTATIONS": str(marker)},
            text=True, capture_output=True, check=False,
        )
        assert (result.returncode == 0) is expected, result.stdout + result.stderr
        assert marker.exists() is expected
        if expected:
            assert "appdynamics_topology A_topology" in marker.read_text()

    marker.unlink(missing_ok=True)
    result = subprocess.run(
        ["bash", str(script), "--enable-inputs", "--account", "A", "--index", "bad.index", "--input-type", "topology"],
        env={**os.environ, "TEST_APP_VERSION": "3.3.0", "TEST_MUTATIONS": str(marker)},
        text=True, capture_output=True, check=False,
    )
    assert result.returncode != 0
    assert "requires an index" in result.stdout
    assert not marker.exists()


def test_controller_account_override_is_optional_on_create_and_update(tmp_path: Path) -> None:
    script = tmp_path / "configure_account.sh"
    script.write_text(
        SETUP.with_name(script.name).read_text().replace(
            'source "${SCRIPT_DIR}/../../shared/lib/credential_helpers.sh"',
            'source "${SCRIPT_DIR}/helpers.sh"',
        )
    )
    (tmp_path / "helpers.sh").write_text("""
log() { :; }
require_arg() { [ "$2" -ge 2 ]; }
read_secret_file() { echo fixture; }
load_splunk_credentials() { SPLUNK_URI=https://example.invalid; }
get_session_key() { echo session; }
form_urlencode_pairs() { printf '%s ' "$@"; }
rest_create_or_update_account() {
    printf '%s\\n' "$4" "$5" > "$SCRIPT_DIR/forms"
    echo 200
}
""")
    for extra in ([], ["--controller-account", "tenant"]):
        subprocess.run(
            [
                "bash", str(script), "--name", "connection",
                "--controller-url", "https://example.invalid", "--client-name", "api",
                "--client-secret-file", str(tmp_path / "fixture"), *extra,
            ],
            check=True,
        )
        create, update = (tmp_path / "forms").read_text().splitlines()
        assert create == "name connection " + update
        assert ("appd_account_name tenant" in update) == bool(extra)
        if not extra:
            assert "appd_account_name" not in update
