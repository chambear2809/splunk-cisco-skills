from pathlib import Path
import os
import subprocess
import tarfile
import tempfile


ROOT = Path(__file__).parents[1]
REVIEW = ROOT / "docs" / "cisco-package-review-network-dc-2026-11-16.md"


def test_network_data_center_review_records_downloaded_binary_evidence():
    text = REVIEW.read_text(encoding="utf-8")
    for app_id, version, digest in (
        (
            "6872",
            "4.0.0",
            "94722579e0f120e0b5c93c9eac2873fb94f4749134b08652f578bb398803fc52",
        ),
        (
            "7777",
            "2.0.0",
            "297cab257d5b608e2f9aee987eea3f2041b8944c93e2bc5e6a57fd1371fc09a9",
        ),
        (
            "7828",
            "3.2.2",
            "5046084bbe9d0ce76dcdd442e1b231f9f0a86cc5aef5bb3536d0e73b2c333a5f",
        ),
        (
            "2731",
            "5.0.0",
            "dbda2c808b0cd56881e34b43c07ccfb0d6de4ec8623e9ffc6d6356efae181570",
        ),
    ):
        assert f"| {app_id} |" in text
        assert version in text
        assert digest in text


def test_review_records_preserved_pins_and_latest_contract_boundaries():
    text = REVIEW.read_text(encoding="utf-8")
    assert "7538 `4.0.60`" in text
    assert "7539 `4.0.20`" in text
    assert "remain unchanged" in text
    assert "cisco_catalyst_app_index" in text
    assert "summariesonly=false allow_old_summaries=true" in text
    assert "43 modular-input stanzas" in text


def test_netflow_fallback_accepts_the_current_vendor_archive_name_without_pin_drift():
    setup = (
        ROOT / "skills/cisco-catalyst-enhanced-netflow-setup/scripts/setup.sh"
    ).read_text(encoding="utf-8")
    reference = (
        ROOT / "skills/cisco-catalyst-enhanced-netflow-setup/reference.md"
    ).read_text(encoding="utf-8")
    assert "cisco-enterprise-networking-netflow-add-on-for-splunk_*" in setup
    assert "cisco-catalyst-enhanced-netflow-add-on-for-splunk_*" in setup
    assert "94722579e0f120e0b5c93c9eac2873fb94f4749134b08652f578bb398803fc52" in reference
    assert "do not substitute an unverified archive or change the `2.1.0` pin" in " ".join(reference.split())
    assert '--app-id "${APP_ID}" --app-version "${VERIFIED_APP_VERSION}"' in setup
    assert "`targetWorkloads` | `_forwarders`, `_search_heads`" in reference
    assert "default/data/ui/views/home.xml" in reference
    assert "does not declare `state_change_requires_restart`" in reference


def test_local_netflow_install_rejects_current_unverified_archive_at_reviewed_pin():
    installer = ROOT / "skills/splunk-app-install/scripts/install_app.sh"
    with tempfile.TemporaryDirectory() as temp_dir:
        root = Path(temp_dir) / "splunk_app_stream_ipfix_cisco_hsl"
        default = root / "default"
        default.mkdir(parents=True)
        (default / "app.conf").write_text(
            "[launcher]\nversion = 4.0.0\n"
            "[package]\nid = splunk_app_stream_ipfix_cisco_hsl\n",
            encoding="utf-8",
        )
        package = Path(temp_dir) / "netflow-400.tgz"
        with tarfile.open(package, "w:gz") as archive:
            archive.add(root, arcname=root.name)

        result = subprocess.run(
            [
                "bash",
                str(installer),
                "--source",
                "local",
                "--file",
                str(package),
                "--app-id",
                "6872",
                "--app-version",
                "2.1.0",
                "--no-update",
            ],
            cwd=ROOT,
            env={**os.environ, "SPLUNK_PLATFORM": "enterprise", "SPLUNK_TARGET_VERSION": "10.6"},
            text=True,
            capture_output=True,
        )
        assert result.returncode != 0
        assert "does not match expected '2.1.0'" in result.stderr


def test_dc_classinfo_dry_run_serializes_the_reviewed_input_contract():
    script = ROOT / "skills/cisco-dc-networking-setup/scripts/setup.sh"
    result = subprocess.run(
        [
            "bash",
            str(script),
            "--classinfo-preset",
            "application-atlas",
            "--account",
            "FABRIC_A",
            "--index",
            "cisco_aci",
            "--dry-run",
        ],
        cwd=ROOT,
        text=True,
        capture_output=True,
        check=True,
    )
    assert "apic_account = FABRIC_A" in result.stdout
    assert "apic_input_type = classInfo" in result.stdout
    assert "index = cisco_aci" in result.stdout
    assert "fabricLink lldpAdjEp" in result.stdout


def test_setup_help_exposes_reviewed_pins_and_ucs_dashboard_contract():
    checks = (
        (
            ROOT / "skills/cisco-intersight-setup/scripts/setup.sh",
            "repo-verified 3.1.1",
        ),
        (
            ROOT / "skills/cisco-ucs-ta-setup/scripts/validate.sh",
            "Monitoring Dashboard",
        ),
    )
    for script, expected in checks:
        result = subprocess.run(
            ["bash", str(script), "--help"], cwd=ROOT, text=True, capture_output=True
        )
        assert result.returncode == 0
        assert expected in (result.stdout + result.stderr)


def test_intersight_guards_all_supported_targets_and_direct_account_path():
    setup = (ROOT / "skills/cisco-intersight-setup/scripts/setup.sh").read_text(
        encoding="utf-8"
    )
    account = (
        ROOT / "skills/cisco-intersight-setup/scripts/configure_account.sh"
    ).read_text(encoding="utf-8")
    assert 'VERIFIED_APP_VERSION="3.1.1"' in setup
    assert 'TARGET_SPLUNK_VERSION}" == "10.5" ]] || return 0' not in setup
    assert 'VERIFIED_APP_VERSION="3.1.1"' in account
    assert "rest_get_app_version" in account


def _run_intersight_account_mock(tmp_path, *, override: bool):
    scripts = tmp_path / "scripts"
    scripts.mkdir()
    helper = scripts / "helpers.sh"
    marker = tmp_path / "mutation"
    helper.write_text(
        r'''
log() { echo "$*"; }
require_arg() { [ "$2" -ge 2 ]; }
reject_secret_arg() { return 0; }
load_splunk_credentials() { SPLUNK_URI=https://example.invalid; }
get_session_key() { echo mock-session; }
read_secret_file() { tr -d '\\r\\n' < "$1"; }
rest_get_app_version() { echo 3.2.2; }
rest_set_verify_ssl() { return 0; }
form_urlencode_pairs() { echo "$*"; }
rest_create_or_update_account() { touch "$MUTATION_MARKER"; echo 201; }
'''
    )
    source = (
        ROOT / "skills/cisco-intersight-setup/scripts/configure_account.sh"
    ).read_text(encoding="utf-8")
    source = source.replace(
        'source "${SCRIPT_DIR}/../../shared/lib/credential_helpers.sh"',
        'source "${SCRIPT_DIR}/helpers.sh"',
    )
    script = scripts / "configure_account.sh"
    script.write_text(source)
    secret = tmp_path / "client-secret"
    secret.write_text("test-secret\n")
    env = {**os.environ, "MUTATION_MARKER": str(marker)}
    if override:
        env["SPLUNK_ACCEPT_UNSUPPORTED_PLATFORM"] = "true"
    else:
        env.pop("SPLUNK_ACCEPT_UNSUPPORTED_PLATFORM", None)
    result = subprocess.run(
        [
            "bash",
            str(script),
            "--name",
            "TEST_ACCOUNT",
            "--client-id",
            "test-client-id",
            "--client-secret-file",
            str(secret),
        ],
        env=env,
        text=True,
        capture_output=True,
        check=False,
    )
    return result, marker


def test_intersight_direct_account_rejects_unapproved_version_before_mutation(tmp_path):
    result, marker = _run_intersight_account_mock(tmp_path, override=False)
    assert result.returncode == 1
    assert "Refusing account mutation" in result.stdout
    assert not marker.exists()


def test_intersight_direct_account_override_allows_intended_mutation(tmp_path):
    result, marker = _run_intersight_account_mock(tmp_path, override=True)
    assert result.returncode == 0, result.stdout + result.stderr
    assert "Explicit vendor-approved override accepted" in result.stdout
    assert "SUCCESS: Intersight account" in result.stdout
    assert marker.exists()


def test_enterprise_networking_rejects_unapproved_4x_on_enterprise_10_6():
    result = subprocess.run(
        ["bash", str(ROOT / "skills/cisco-enterprise-networking-setup/scripts/setup.sh"),
         "--macros-only", "--app-version", "4.0.20", "--target-splunk-version", "10.6"],
        cwd=ROOT, text=True, capture_output=True, check=False,
    )
    assert result.returncode == 1
    assert "not the repo-reviewed package contract" in result.stdout
    assert "Refusing configuration before any REST mutation" in result.stdout


def test_ucs_enablement_matches_shipped_disabled_default_and_wrapper_override():
    report = (ROOT / "docs/cisco-package-review-network-dc-2026-11-16.md").read_text(
        encoding="utf-8"
    )
    wrapper = (ROOT / "skills/cisco-ucs-ta-setup/scripts/configure_task.sh").read_text(
        encoding="utf-8"
    )
    assert "disabled (`disabled=1`)" in report
    assert "300-second default" in report
    assert 'disabled "0"' in wrapper
