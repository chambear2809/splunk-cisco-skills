#!/usr/bin/env python3
"""Regression tests for Cisco TA and host bootstrap shell scripts."""

import getpass
import io
import json
import os
import subprocess
import tarfile
import tempfile
import textwrap
import time
import unittest
from pathlib import Path

from tests.regression_helpers import (
    REPO_ROOT,
    ShellScriptRegressionBase,
    sha512_hex,
    write_executable,
    write_mock_curl,
    write_remote_shell_mocks,
)


class CiscoTARegressionTests(ShellScriptRegressionBase):
    def test_new_cisco_helpers_reject_secret_equals_without_echoing_value(self):
        secret = "SECRET_SHOULD_NOT_LEAK"
        cases = [
            (
                "skills/cisco-webex-setup/scripts/configure_account.sh",
                "--client-secret",
                "--client-secret-file",
            ),
            (
                "skills/cisco-webex-setup/scripts/configure_account.sh",
                "--access-token",
                "--access-token-file",
            ),
            (
                "skills/cisco-webex-setup/scripts/configure_account.sh",
                "--refresh-token",
                "--refresh-token-file",
            ),
            (
                "skills/cisco-webex-setup/scripts/configure_account.sh",
                "--proxy-password",
                "--proxy-password-file",
            ),
            (
                "skills/cisco-ucs-ta-setup/scripts/configure_server.sh",
                "--password",
                "--password-file",
            ),
            (
                "skills/cisco-talos-intelligence-setup/scripts/configure_service_account.sh",
                "--service-account",
                "--service-account-file",
            ),
        ]
        for script, flag, file_flag in cases:
            with self.subTest(script=script, flag=flag):
                result = self.run_script_no_env(script, f"{flag}={secret}")
                output = result.stdout + result.stderr
                self.assertNotEqual(result.returncode, 0)
                self.assertNotIn(secret, output)
                self.assertIn(file_flag, output)

    def test_security_cloud_smoke_flow(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_path = Path(tmpdir)
            env, secrets_dir, state_file, install_log, curl_log = self.build_mock_cisco_skill_env(tmp_path)

            setup_result = self.run_script(
                "skills/cisco-security-cloud-setup/scripts/setup.sh",
                "--install",
                "--set-log-level",
                "DEBUG",
                "--no-restart",
                env=env,
            )
            self.assertEqual(setup_result.returncode, 0, msg=setup_result.stdout + setup_result.stderr)
            self.assertIn("Set CiscoSecurityCloud log level to DEBUG.", setup_result.stdout)
            self.assertIn("Installed app: CiscoSecurityCloud", setup_result.stdout)

            xdr_result = self.run_script(
                "skills/cisco-security-cloud-setup/scripts/configure_product.sh",
                "--product",
                "xdr",
                "--set",
                "region",
                "us",
                "--set",
                "auth_method",
                "client_id",
                "--set",
                "client_id",
                "example-client-id",
                "--set",
                "xdr_import_time_range",
                "7 days ago",
                "--secret-file",
                "refresh_token",
                str(secrets_dir / "xdr_refresh_token"),
                env=env,
            )
            self.assertEqual(xdr_result.returncode, 0, msg=xdr_result.stdout + xdr_result.stderr)
            self.assertIn("Configuring Cisco XDR via xdr", xdr_result.stdout)

            syslog_result = self.run_script(
                "skills/cisco-security-cloud-setup/scripts/configure_product.sh",
                "--product",
                "secure_firewall_syslog",
                "--set",
                "type",
                "udp",
                "--set",
                "port",
                "514",
                "--set",
                "sourcetype",
                "cisco:sfw:syslog",
                "--set",
                "event_types",
                "connection,security",
                env=env,
            )
            self.assertEqual(syslog_result.returncode, 0, msg=syslog_result.stdout + syslog_result.stderr)
            self.assertIn("Configuring Cisco Secure Firewall Syslog via secure_firewall_syslog", syslog_result.stdout)

            json_syslog = self.run_script(
                "skills/cisco-security-cloud-setup/scripts/configure_product.sh",
                "--product", "secure_firewall_json_syslog",
                "--set", "type", "udp",
                "--set", "port", "5514",
                "--set", "event_types", "connection,security",
                env=env,
            )
            self.assertEqual(json_syslog.returncode, 0, msg=json_syslog.stdout + json_syslog.stderr)

            cii_result = self.run_script(
                "skills/cisco-security-cloud-setup/scripts/configure_product.sh",
                "--product",
                "cii_webhook",
                "--set",
                "cii_client_id",
                "cii-client-id",
                "--set",
                "cii_api_url",
                "https://cii.example/api",
                "--set",
                "cii_token_url",
                "https://cii.example/token",
                "--set",
                "cii_audience",
                "api://cii",
                "--set",
                "integration_method",
                "webhook",
                "--set",
                "hec_url",
                "https://splunk.example:8088",
                "--secret-file",
                "cii_client_secret",
                str(secrets_dir / "cii_client_secret"),
                env=env,
            )
            self.assertEqual(cii_result.returncode, 0, msg=cii_result.stdout + cii_result.stderr)
            self.assertIn("Configuring Cisco Identity Intelligence Webhook via cii_webhook", cii_result.stdout)

            validate_result = self.run_script(
                "skills/cisco-security-cloud-setup/scripts/validate.sh",
                env=env,
            )
            self.assertEqual(validate_result.returncode, 0, msg=validate_result.stdout + validate_result.stderr)
            self.assertIn("At least one Cisco Security Cloud input is configured", validate_result.stdout)

            validate_xdr_result = self.run_script(
                "skills/cisco-security-cloud-setup/scripts/validate.sh",
                "--product",
                "xdr",
                "--name",
                "XDR_Default",
                env=env,
            )
            self.assertEqual(validate_xdr_result.returncode, 0, msg=validate_xdr_result.stdout + validate_xdr_result.stderr)
            self.assertIn("sbg_xdr_input 'XDR_Default' is configured", validate_xdr_result.stdout)

            state = json.loads(state_file.read_text(encoding="utf-8"))
            self.assertEqual(state["security_cloud_settings"]["loglevel"], "DEBUG")
            self.assertIn("cisco_xdr", state["indexes"])
            self.assertIn("cisco_sfw_ftd_syslog", state["indexes"])
            self.assertIn("cisco_cii", state["indexes"])
            self.assertIn("XDR_Default", state["security_cloud_handlers"]["CiscoSecurityCloud_sbg_xdr_input"])
            self.assertIn(
                "SecureFirewall_Syslog_Default",
                state["security_cloud_handlers"]["CiscoSecurityCloud_sbg_sfw_syslog_input"],
            )
            json_handler = state["security_cloud_handlers"]["CiscoSecurityCloud_sbg_sfw_json_syslog_input"]
            self.assertIn("SecureFirewall_JSON_Syslog_Default", json_handler)
            self.assertIn("cisco:ftd:syslog:json", json.dumps(json_handler))
            self.assertIn(
                "CII_Webhook_Default",
                state["security_cloud_handlers"]["CiscoSecurityCloud_sbg_cii_input"],
            )

            install_lines = install_log.read_text(encoding="utf-8").splitlines()
            self.assertTrue(
                any("--app-id 7404" in line for line in install_lines),
                msg="Cisco Security Cloud install was not invoked through the shared installer",
            )
            security_install = next(line for line in install_lines if "--app-id 7404" in line)
            self.assertNotIn(
                "--app-version",
                security_install,
                msg="Cisco Security Cloud must let the shared installer choose its verified pin by default",
            )
            self.assertTrue(curl_log.exists(), msg="Expected mock curl log to be written")


    def test_secure_access_smoke_flow(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_path = Path(tmpdir)
            env, secrets_dir, state_file, install_log, curl_log = self.build_mock_cisco_skill_env(tmp_path)

            setup_result = self.run_script(
                "skills/cisco-secure-access-setup/scripts/setup.sh",
                "--install",
                "--no-restart",
                env=env,
            )
            self.assertEqual(setup_result.returncode, 0, msg=setup_result.stdout + setup_result.stderr)
            self.assertIn("Installed app: cisco-cloud-security", setup_result.stdout)

            account_result = self.run_script(
                "skills/cisco-secure-access-setup/scripts/configure_account.sh",
                "--discover-org-id",
                "--base-url",
                "https://api.us.security.cisco.com",
                "--timezone",
                "UTC",
                "--storage-region",
                "us",
                "--api-key-file",
                str(secrets_dir / "sa_api_key"),
                "--api-secret-file",
                str(secrets_dir / "sa_api_secret"),
                "--investigate-index",
                "cisco_secure_access_investigate",
                "--privateapp-index",
                "cisco_secure_access_private_apps",
                "--appdiscovery-index",
                "cisco_secure_access_app_discovery",
                env=env,
            )
            self.assertEqual(account_result.returncode, 0, msg=account_result.stdout + account_result.stderr)
            self.assertIn("Discovered org ID: org-123", account_result.stdout)
            self.assertIn("Created Cisco Secure Access org account 'org-123'.", account_result.stdout)

            settings_result = self.run_script(
                "skills/cisco-secure-access-setup/scripts/configure_settings.sh",
                "--org-id",
                "org-123",
                "--bootstrap-roles",
                "--accept-terms",
                "--apply-dashboard-defaults",
                "--cloudlock-name",
                "Cloudlock_Default",
                "--cloudlock-url",
                "https://cloudlock.example",
                "--cloudlock-token-file",
                str(secrets_dir / "cloudlock_token"),
                "--cloudlock-start-date",
                "20/03/2026",
                "--cloudlock-incident-details",
                "true",
                "--cloudlock-ueba",
                "false",
                "--destination-list",
                "123",
                "Important list",
                "cs_admin",
                "--dns-index",
                "cisco_secure_access_dns",
                "--proxy-index",
                "cisco_secure_access_proxy",
                "--firewall-index",
                "cisco_secure_access_firewall",
                env=env,
            )
            self.assertEqual(settings_result.returncode, 0, msg=settings_result.stdout + settings_result.stderr)
            self.assertIn("Bootstrapped Cisco Secure Access roles.", settings_result.stdout)
            self.assertIn("Recorded Secure Access terms acceptance", settings_result.stdout)
            self.assertIn("Updated Cisco Secure Access app settings for org 'org-123'.", settings_result.stdout)

            validate_result = self.run_script(
                "skills/cisco-secure-access-setup/scripts/validate.sh",
                "--org-id",
                "org-123",
                env=env,
            )
            self.assertEqual(validate_result.returncode, 0, msg=validate_result.stdout + validate_result.stderr)
            for expected in (
                "Org account 'org-123' exists",
                "Terms acceptance record present",
                "Dashboard search interval configured: 12",
                "Refresh rate configured: 0",
                "Cloudlock settings present: Cloudlock_Default (active)",
                "Selected destination lists configured: 1",
                "S3-backed indexes configured",
            ):
                self.assertIn(expected, validate_result.stdout)

            state = json.loads(state_file.read_text(encoding="utf-8"))
            self.assertTrue(state["secure_access"]["roles_bootstrapped"])
            self.assertEqual(
                state["secure_access"]["collections"]["global_org"][0]["orgId"],
                "org-123",
            )
            self.assertEqual(
                state["secure_access"]["collections"]["dashboard_settings"][0]["search_interval"],
                "12",
            )
            self.assertEqual(
                state["secure_access"]["collections"]["refresh_rate"][0]["refresh_rate"],
                "0",
            )
            self.assertEqual(
                state["secure_access"]["collections"]["cloudlock_settings"][0]["configName"],
                "Cloudlock_Default",
            )
            self.assertEqual(
                state["secure_access"]["collections"]["selected_destination_lists"][0]["orgId"],
                "org-123",
            )
            self.assertEqual(
                state["secure_access"]["collections"]["s3_indexes"][0]["dns_index"],
                "cisco_secure_access_dns",
            )

            install_lines = install_log.read_text(encoding="utf-8").splitlines()
            self.assertTrue(
                any("--app-id 7569" in line for line in install_lines),
                msg="Cisco Secure Access add-on install was not invoked through the shared installer",
            )
            self.assertTrue(
                any("--app-id 5558" in line for line in install_lines),
                msg="Cisco Secure Access install was not invoked through the shared installer",
            )
            self.assertTrue(curl_log.exists(), msg="Expected mock curl log to be written")

    def test_secure_access_json_payload_keeps_secrets_off_python_argv(self):
        script_text = (
            REPO_ROOT / "skills/cisco-secure-access-setup/scripts/configure_account.sh"
        ).read_text(encoding="utf-8")

        self.assertNotIn('python3 - "$@"', script_text)
        self.assertIn('printf \'%s\\0\' "${arg}"', script_text)
        self.assertIn("sys.stdin.buffer.read()", script_text)
        self.assertNotIn('args_file="$(mktemp)"', script_text)
        self.assertIn("-d @-", script_text)
        self.assertNotIn('-d "${payload}"', script_text)

    def test_secure_access_rejects_unsafe_secret_before_discovery_or_index_creation(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_path = Path(tmpdir)
            env, secrets_dir, state_file, _, _ = self.build_mock_cisco_skill_env(tmp_path)
            (secrets_dir / "sa_api_key").chmod(0o644)
            state = json.loads(state_file.read_text(encoding="utf-8"))
            state["installed_apps"]["cisco-cloud-security"] = {"version": "1.0.53"}
            state_file.write_text(json.dumps(state), encoding="utf-8")

            result = self.run_script(
                "skills/cisco-secure-access-setup/scripts/configure_account.sh",
                "--discover-org-id",
                "--base-url",
                "https://api.us.security.cisco.com",
                "--timezone",
                "UTC",
                "--storage-region",
                "us",
                "--api-key-file",
                str(secrets_dir / "sa_api_key"),
                "--api-secret-file",
                str(secrets_dir / "sa_api_secret"),
                "--investigate-index",
                "cisco_secure_access_investigate",
                env=env,
            )

            output = result.stdout + result.stderr
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("Could not securely read Secure Access API key", output)
            self.assertNotIn("secure-access-api-key", output)
            state = json.loads(state_file.read_text(encoding="utf-8"))
            self.assertEqual(state["indexes"], [])


    def test_thousandeyes_hec_observation_failure_cannot_trigger_mutation(self):
        """Deferred regression: a failed production read must not become create."""
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_path = Path(tmpdir)
            bin_dir = tmp_path / "bin"
            bin_dir.mkdir()
            credentials_file = tmp_path / "credentials"
            mutation_marker = tmp_path / "hec-mutation-reached"
            credentials_file.write_text(
                textwrap.dedent(
                    """\
                    SPLUNK_PLATFORM="enterprise"
                    SPLUNK_TARGET_ROLE="search-tier"
                    SPLUNK_SEARCH_API_URI="https://search.example.invalid:8089"
                    SPLUNK_URI="${SPLUNK_SEARCH_API_URI}"
                    SPLUNK_USER="user"
                    SPLUNK_PASS="pass"
                    """
                ),
                encoding="utf-8",
            )
            write_executable(
                bin_dir / "curl",
                """\
                #!/usr/bin/env python3
                import os
                import sys
                from pathlib import Path
                from urllib.parse import urlparse

                args = sys.argv[1:]
                method = "GET"
                url = ""
                i = 0
                while i < len(args):
                    if args[i] == "-X" and i + 1 < len(args):
                        method = args[i + 1]
                        i += 2
                        continue
                    if args[i] == "-d" and i + 1 < len(args):
                        if method == "GET":
                            method = "POST"
                        i += 2
                        continue
                    if args[i].startswith(("http://", "https://")):
                        url = args[i]
                    i += 1

                path = urlparse(url).path
                if path.endswith("/services/auth/login"):
                    sys.stdout.write(
                        "<response><sessionKey>test-session</sessionKey></response>"
                    )
                    raise SystemExit(0)
                if "/services/data/inputs/http" in path:
                    if method != "GET":
                        Path(os.environ["HEC_MUTATION_MARKER"]).touch()
                        raise SystemExit(0)
                    raise SystemExit(1)
                raise SystemExit(0)
                """,
            )
            env = os.environ.copy()
            env["PATH"] = f"{bin_dir}:{env['PATH']}"
            env["SPLUNK_CREDENTIALS_FILE"] = str(credentials_file)
            env["SPLUNK_PLATFORM"] = "enterprise"
            env["HEC_MUTATION_MARKER"] = str(mutation_marker)

            result = self.run_script(
                "skills/cisco-thousandeyes-setup/scripts/setup.sh",
                "--hec-only",
                env=env,
            )

            output = result.stdout + result.stderr
            self.assertNotEqual(result.returncode, 0, msg=output)
            self.assertIn("Could not inspect HEC token", output)
            self.assertFalse(
                mutation_marker.exists(),
                msg="HEC mutation followed a failed read",
            )

            validation = self.run_script(
                "skills/cisco-thousandeyes-setup/scripts/validate.sh",
                env=env,
            )
            validation_output = validation.stdout + validation.stderr
            self.assertNotEqual(validation.returncode, 0, msg=validation_output)
            self.assertIn("Could not inspect HEC token", validation_output)

    def test_thousandeyes_cloud_hec_list_failure_cannot_trigger_create(self):
        """Deferred regression: an ACS list failure is not a missing token."""
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_path = Path(tmpdir)
            bin_dir = tmp_path / "bin"
            bin_dir.mkdir()
            credentials_file = tmp_path / "credentials"
            mutation_marker = tmp_path / "acs-hec-mutation-reached"
            legacy_marker = tmp_path / "acs-legacy-fallback-reached"
            credentials_file.write_text(
                textwrap.dedent(
                    """\
                    SPLUNK_PLATFORM="cloud"
                    SPLUNK_CLOUD_STACK="example-stack"
                    SPLUNK_SEARCH_API_URI="https://example.invalid:8089"
                    SPLUNK_URI="${SPLUNK_SEARCH_API_URI}"
                    SPLUNK_USER="user"
                    SPLUNK_PASS="pass"
                    """
                ),
                encoding="utf-8",
            )
            write_executable(
                bin_dir / "acs",
                """\
                #!/usr/bin/env python3
                import os
                import sys
                from pathlib import Path

                args = sys.argv[1:]
                command = " ".join(args)
                if "config current-stack" in command:
                    print("Stack: example-stack")
                    raise SystemExit(0)
                if "hec-token list" in command and "--help" in args:
                    raise SystemExit(0)
                if "hec-token list" in command:
                    raise SystemExit(1)
                if "http-event-collectors" in command:
                    Path(os.environ["ACS_LEGACY_MARKER"]).touch()
                    print('[{"type":"http","status":404}]')
                    raise SystemExit(1)
                if "hec-token create" in command or "http-event-collectors create" in command:
                    Path(os.environ["ACS_HEC_MUTATION_MARKER"]).touch()
                raise SystemExit(0)
                """,
            )
            env = os.environ.copy()
            env["PATH"] = f"{bin_dir}:{env['PATH']}"
            env["SPLUNK_CREDENTIALS_FILE"] = str(credentials_file)
            env["SPLUNK_PLATFORM"] = "cloud"
            env["ACS_HEC_MUTATION_MARKER"] = str(mutation_marker)
            env["ACS_LEGACY_MARKER"] = str(legacy_marker)

            result = self.run_script(
                "skills/cisco-thousandeyes-setup/scripts/setup.sh",
                "--hec-only",
                env=env,
            )

            output = result.stdout + result.stderr
            self.assertNotEqual(result.returncode, 0, msg=output)
            self.assertIn("Could not inspect HEC token", output)
            self.assertIn("refusing mutation", output)
            self.assertFalse(
                mutation_marker.exists(),
                msg="ACS create followed a failed token inventory",
            )
            self.assertFalse(
                legacy_marker.exists(),
                msg="Modern ACS transport failure incorrectly triggered legacy fallback",
            )

    def test_thousandeyes_cloud_acs_create_requires_successful_readback(self):
        """Deferred regression: ACS command success alone is not create success."""
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_path = Path(tmpdir)
            bin_dir = tmp_path / "bin"
            bin_dir.mkdir()
            credentials_file = tmp_path / "credentials"
            mutation_marker = tmp_path / "acs-hec-create-reached"
            credentials_file.write_text(
                textwrap.dedent(
                    """\
                    SPLUNK_PLATFORM="cloud"
                    SPLUNK_CLOUD_STACK="example-stack"
                    SPLUNK_SEARCH_API_URI="https://example.invalid:8089"
                    SPLUNK_URI="${SPLUNK_SEARCH_API_URI}"
                    SPLUNK_USER="user"
                    SPLUNK_PASS="pass"
                    """
                ),
                encoding="utf-8",
            )
            write_executable(
                bin_dir / "acs",
                """\
                #!/usr/bin/env python3
                import json
                import os
                import sys
                from pathlib import Path

                command = " ".join(sys.argv[1:])
                marker = Path(os.environ["ACS_HEC_MUTATION_MARKER"])
                if "config current-stack" in command:
                    print("Stack: example-stack")
                    raise SystemExit(0)
                if "hec-token create" in command:
                    marker.touch()
                    raise SystemExit(0)
                if "hec-token list" in command:
                    if marker.exists() and "--count 100" in command:
                        raise SystemExit(1)
                    print(json.dumps({"tokens": []}))
                    raise SystemExit(0)
                if "http-event-collectors" in command:
                    raise SystemExit(1)
                raise SystemExit(0)
                """,
            )
            env = os.environ.copy()
            env["PATH"] = f"{bin_dir}:{env['PATH']}"
            env["SPLUNK_CREDENTIALS_FILE"] = str(credentials_file)
            env["SPLUNK_PLATFORM"] = "cloud"
            env["ACS_HEC_MUTATION_MARKER"] = str(mutation_marker)

            result = self.run_script(
                "skills/cisco-thousandeyes-setup/scripts/setup.sh",
                "--hec-only",
                env=env,
            )

            output = result.stdout + result.stderr
            self.assertNotEqual(result.returncode, 0, msg=output)
            self.assertTrue(mutation_marker.exists(), msg="Fixture did not reach ACS create")
            self.assertIn("Could not read back HEC token", output)
            self.assertNotIn("created via ACS", output)

    def test_thousandeyes_failed_acs_create_cannot_fall_through_to_rest_create(self):
        """Deferred regression: an uncertain ACS create is never followed by REST create."""
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_path = Path(tmpdir)
            bin_dir = tmp_path / "bin"
            bin_dir.mkdir()
            credentials_file = tmp_path / "credentials"
            acs_marker = tmp_path / "acs-hec-create-attempted"
            rest_marker = tmp_path / "rest-hec-create-reached"
            credentials_file.write_text(
                textwrap.dedent(
                    """\
                    SPLUNK_PLATFORM="cloud"
                    SPLUNK_CLOUD_STACK="example-stack"
                    SPLUNK_SEARCH_API_URI="https://example.invalid:8089"
                    SPLUNK_URI="${SPLUNK_SEARCH_API_URI}"
                    SPLUNK_USER="user"
                    SPLUNK_PASS="pass"
                    """
                ),
                encoding="utf-8",
            )
            write_executable(
                bin_dir / "acs",
                """\
                #!/usr/bin/env python3
                import json
                import os
                import sys
                from pathlib import Path

                args = sys.argv[1:]
                command = " ".join(args)
                if "config current-stack" in command:
                    print("Stack: example-stack")
                    raise SystemExit(0)
                if "hec-token list" in command:
                    print(json.dumps({"tokens": []}))
                    raise SystemExit(0)
                if "hec-token create" in command:
                    Path(os.environ["ACS_CREATE_MARKER"]).touch()
                    raise SystemExit(1)
                if "http-event-collectors" in command:
                    raise SystemExit(1)
                raise SystemExit(0)
                """,
            )
            write_executable(
                bin_dir / "curl",
                """\
                #!/usr/bin/env python3
                import os
                import sys
                from pathlib import Path
                from urllib.parse import urlparse

                args = sys.argv[1:]
                method = "GET"
                url = ""
                i = 0
                while i < len(args):
                    if args[i] == "-X" and i + 1 < len(args):
                        method = args[i + 1]
                        i += 2
                        continue
                    if args[i] == "-d" and i + 1 < len(args):
                        method = "POST"
                        i += 2
                        continue
                    if args[i].startswith(("http://", "https://")):
                        url = args[i]
                    i += 1
                path = urlparse(url).path
                if path.endswith("/services/auth/login"):
                    print("<response><sessionKey>test-session</sessionKey></response>", end="")
                    raise SystemExit(0)
                if "/services/data/inputs/http" in path and method == "GET":
                    print('{"entry":[]}')
                    print("200")
                    raise SystemExit(0)
                if "/services/data/inputs/http" in path:
                    Path(os.environ["REST_CREATE_MARKER"]).touch()
                    print("{}")
                    print("201")
                    raise SystemExit(0)
                raise SystemExit(1)
                """,
            )
            env = os.environ.copy()
            env["PATH"] = f"{bin_dir}:{env['PATH']}"
            env["SPLUNK_CREDENTIALS_FILE"] = str(credentials_file)
            env["SPLUNK_PLATFORM"] = "cloud"
            env["ACS_CREATE_MARKER"] = str(acs_marker)
            env["REST_CREATE_MARKER"] = str(rest_marker)

            result = self.run_script(
                "skills/cisco-thousandeyes-setup/scripts/setup.sh",
                "--hec-only",
                env=env,
            )

            output = result.stdout + result.stderr
            self.assertNotEqual(result.returncode, 0, msg=output)
            self.assertTrue(acs_marker.exists(), msg="Fixture did not attempt ACS create")
            self.assertFalse(rest_marker.exists(), msg="Ambiguous ACS create reached REST create")
            self.assertIn("refusing a second create operation", output)

    def test_thousandeyes_cloud_verified_absence_allows_verified_create(self):
        """Deferred regression: a valid empty inventory retains create behavior."""
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_path = Path(tmpdir)
            bin_dir = tmp_path / "bin"
            bin_dir.mkdir()
            credentials_file = tmp_path / "credentials"
            mutation_marker = tmp_path / "acs-hec-create-reached"
            credentials_file.write_text(
                textwrap.dedent(
                    """\
                    SPLUNK_PLATFORM="cloud"
                    SPLUNK_CLOUD_STACK="example-stack"
                    SPLUNK_SEARCH_API_URI="https://example.invalid:8089"
                    SPLUNK_URI="${SPLUNK_SEARCH_API_URI}"
                    SPLUNK_USER="user"
                    SPLUNK_PASS="pass"
                    """
                ),
                encoding="utf-8",
            )
            write_executable(
                bin_dir / "acs",
                """\
                #!/usr/bin/env python3
                import json
                import os
                import sys
                from pathlib import Path

                command = " ".join(sys.argv[1:])
                marker = Path(os.environ["ACS_HEC_MUTATION_MARKER"])
                if "config current-stack" in command:
                    print("Stack: example-stack")
                    raise SystemExit(0)
                if "hec-token create" in command:
                    marker.touch()
                    raise SystemExit(0)
                if "hec-token list" in command:
                    tokens = []
                    if marker.exists():
                        tokens.append({"name": "thousandeyes", "disabled": False})
                    print(json.dumps({"tokens": tokens}))
                    raise SystemExit(0)
                if "http-event-collectors" in command:
                    raise SystemExit(1)
                raise SystemExit(0)
                """,
            )
            env = os.environ.copy()
            env["PATH"] = f"{bin_dir}:{env['PATH']}"
            env["SPLUNK_CREDENTIALS_FILE"] = str(credentials_file)
            env["SPLUNK_PLATFORM"] = "cloud"
            env["ACS_HEC_MUTATION_MARKER"] = str(mutation_marker)

            result = self.run_script(
                "skills/cisco-thousandeyes-setup/scripts/setup.sh",
                "--hec-only",
                env=env,
            )

            output = result.stdout + result.stderr
            self.assertEqual(result.returncode, 0, msg=output)
            self.assertTrue(mutation_marker.exists(), msg="Verified absence did not reach create")
            self.assertIn("created via ACS", output)

    def test_thousandeyes_cloud_hec_searches_all_pages_before_create(self):
        """Deferred regression: a page-two token is present, not missing."""
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_path = Path(tmpdir)
            bin_dir = tmp_path / "bin"
            bin_dir.mkdir()
            credentials_file = tmp_path / "credentials"
            create_marker = tmp_path / "acs-hec-create-reached"
            credentials_file.write_text(
                textwrap.dedent(
                    """\
                    SPLUNK_PLATFORM="cloud"
                    SPLUNK_CLOUD_STACK="example-stack"
                    SPLUNK_SEARCH_API_URI="https://example.invalid:8089"
                    SPLUNK_URI="${SPLUNK_SEARCH_API_URI}"
                    SPLUNK_USER="user"
                    SPLUNK_PASS="pass"
                    """
                ),
                encoding="utf-8",
            )
            write_executable(
                bin_dir / "acs",
                """\
                #!/usr/bin/env python3
                import json
                import os
                import sys
                from pathlib import Path

                args = sys.argv[1:]
                command = " ".join(args)
                if "config current-stack" in command:
                    print("Stack: example-stack")
                    raise SystemExit(0)
                if "hec-token list" in command:
                    if "--help" in args:
                        raise SystemExit(0)
                    if "--count" in args and args[args.index("--count") + 1] == "1":
                        print(json.dumps({"tokens": [{"name": "probe", "disabled": False}]}))
                        raise SystemExit(0)
                    offset = int(args[args.index("--offset") + 1])
                    if offset == 0:
                        tokens = [
                            {"name": f"decoy-{number}", "disabled": False}
                            for number in range(100)
                        ]
                    elif offset == 100:
                        tokens = [{"name": "thousandeyes", "disabled": False}]
                    else:
                        tokens = []
                    print(json.dumps({"tokens": tokens}))
                    raise SystemExit(0)
                if "hec-token create" in command or "http-event-collectors create" in command:
                    Path(os.environ["ACS_HEC_CREATE_MARKER"]).touch()
                if "http-event-collectors" in command:
                    raise SystemExit(1)
                raise SystemExit(0)
                """,
            )
            env = os.environ.copy()
            env["PATH"] = f"{bin_dir}:{env['PATH']}"
            env["SPLUNK_CREDENTIALS_FILE"] = str(credentials_file)
            env["SPLUNK_PLATFORM"] = "cloud"
            env["ACS_HEC_CREATE_MARKER"] = str(create_marker)

            result = self.run_script(
                "skills/cisco-thousandeyes-setup/scripts/setup.sh",
                "--hec-only",
                env=env,
            )

            output = result.stdout + result.stderr
            self.assertEqual(result.returncode, 0, msg=output)
            self.assertIn("already exists in Splunk Cloud", output)
            self.assertFalse(create_marker.exists(), msg="Page-two token was duplicated")

    def test_thousandeyes_cloud_disabled_token_requires_enable_readback(self):
        """Deferred regression: a disabled token is never reported ready."""
        for enable_sticks in (False, True):
            with self.subTest(enable_sticks=enable_sticks), tempfile.TemporaryDirectory() as tmpdir:
                tmp_path = Path(tmpdir)
                bin_dir = tmp_path / "bin"
                bin_dir.mkdir()
                credentials_file = tmp_path / "credentials"
                mutation_marker = tmp_path / "acs-hec-enable-reached"
                credentials_file.write_text(
                    textwrap.dedent(
                        """\
                        SPLUNK_PLATFORM="cloud"
                        SPLUNK_CLOUD_STACK="example-stack"
                        SPLUNK_SEARCH_API_URI="https://example.invalid:8089"
                        SPLUNK_URI="${SPLUNK_SEARCH_API_URI}"
                        SPLUNK_USER="user"
                        SPLUNK_PASS="pass"
                        """
                    ),
                    encoding="utf-8",
                )
                write_executable(
                    bin_dir / "acs",
                    """\
                    #!/usr/bin/env python3
                    import json
                    import os
                    import sys
                    from pathlib import Path

                    command = " ".join(sys.argv[1:])
                    marker = Path(os.environ["ACS_HEC_MUTATION_MARKER"])
                    if "config current-stack" in command:
                        print("Stack: example-stack")
                        raise SystemExit(0)
                    if "hec-token list" in command:
                        disabled = not (
                            marker.exists() and os.environ["ACS_ENABLE_STICKS"] == "true"
                        )
                        print(
                            json.dumps(
                                {"tokens": [{"name": "thousandeyes", "disabled": disabled}]}
                            )
                        )
                        raise SystemExit(0)
                    if "hec-token update" in command:
                        marker.touch()
                        raise SystemExit(0)
                    if "hec-token create" in command or "http-event-collectors create" in command:
                        raise SystemExit(2)
                    if "http-event-collectors" in command:
                        raise SystemExit(1)
                    raise SystemExit(0)
                    """,
                )
                env = os.environ.copy()
                env["PATH"] = f"{bin_dir}:{env['PATH']}"
                env["SPLUNK_CREDENTIALS_FILE"] = str(credentials_file)
                env["SPLUNK_PLATFORM"] = "cloud"
                env["ACS_HEC_MUTATION_MARKER"] = str(mutation_marker)
                env["ACS_ENABLE_STICKS"] = "true" if enable_sticks else "false"

                result = self.run_script(
                    "skills/cisco-thousandeyes-setup/scripts/setup.sh",
                    "--hec-only",
                    env=env,
                )

                output = result.stdout + result.stderr
                self.assertTrue(mutation_marker.exists(), msg="Fixture did not reach ACS enable")
                self.assertNotIn("already exists in Splunk Cloud", output)
                if enable_sticks:
                    self.assertEqual(result.returncode, 0, msg=output)
                    self.assertIn("enabled and read back through ACS", output)
                else:
                    self.assertNotEqual(result.returncode, 0, msg=output)
                    self.assertIn("did not read back as enabled", output)

    def test_thousandeyes_hec_management_uses_ingest_profile_on_enterprise(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_path = Path(tmpdir)
            bin_dir = tmp_path / "bin"
            bin_dir.mkdir()
            credentials_file = tmp_path / "credentials"
            state_file = tmp_path / "thousandeyes_state.json"
            curl_log = tmp_path / "curl.log"

            state_file.write_text(json.dumps({"hec_tokens": {}}), encoding="utf-8")
            credentials_file.write_text(
                textwrap.dedent(
                    """\
                    SPLUNK_PLATFORM="enterprise"
                    SPLUNK_TARGET_ROLE="search-tier"
                    SPLUNK_SEARCH_API_URI="https://search.example.invalid:8089"
                    SPLUNK_URI="${SPLUNK_SEARCH_API_URI}"
                    SPLUNK_USER="user"
                    SPLUNK_PASS="pass"
                    SPLUNK_INGEST_PROFILE="hf"
                    PROFILE_hf__SPLUNK_PLATFORM="enterprise"
                    PROFILE_hf__SPLUNK_TARGET_ROLE="heavy-forwarder"
                    PROFILE_hf__SPLUNK_SEARCH_API_URI="https://hf.example.invalid:8089"
                    PROFILE_hf__SPLUNK_URI="${PROFILE_hf__SPLUNK_SEARCH_API_URI}"
                    PROFILE_hf__SPLUNK_USER="user"
                    PROFILE_hf__SPLUNK_PASS="pass"
                    PROFILE_hf__SPLUNK_HEC_URL="https://hf-hec.example.invalid:8088/services/collector/event"
                    """
                ),
                encoding="utf-8",
            )

            write_executable(
                bin_dir / "curl",
                """\
                #!/usr/bin/env python3
                import json
                import os
                import sys
                from pathlib import Path
                from urllib.parse import parse_qs, urlparse

                state_path = Path(os.environ["TE_STATE_FILE"])
                state = json.loads(state_path.read_text(encoding="utf-8"))
                args = sys.argv[1:]
                method = "GET"
                data = ""
                url = ""
                write_code = False
                output_target = None

                def save() -> None:
                    state_path.write_text(json.dumps(state), encoding="utf-8")

                def out(body: str = "", code: int | None = None) -> None:
                    if output_target == "/dev/null" and write_code and code is not None:
                        sys.stdout.write(str(code))
                        raise SystemExit(0)
                    if body:
                        sys.stdout.write(body)
                    if write_code and code is not None:
                        sys.stdout.write(f"\\n{code}")
                    raise SystemExit(0)

                i = 0
                while i < len(args):
                    arg = args[i]
                    if arg == "-X" and i + 1 < len(args):
                        method = args[i + 1]
                        i += 2
                        continue
                    if arg == "-d" and i + 1 < len(args):
                        if args[i + 1] == "@-":
                            data = sys.stdin.read()
                        else:
                            data = args[i + 1]
                        if method == "GET":
                            method = "POST"
                        i += 2
                        continue
                    if arg == "-o" and i + 1 < len(args):
                        output_target = args[i + 1]
                        i += 2
                        continue
                    if "%{http_code}" in arg:
                        write_code = True
                    if arg.startswith("http://") or arg.startswith("https://"):
                        url = arg
                    i += 1

                if url:
                    with Path(os.environ["CURL_LOG"]).open("a", encoding="utf-8") as handle:
                        handle.write(url + "\\n")

                parsed = urlparse(url)
                path = parsed.path

                if path.endswith("/services/auth/login"):
                    out("<response><sessionKey>test-session</sessionKey></response>")

                if "/services/apps/local/ta_cisco_thousandeyes" in path:
                    out(
                        json.dumps({"entry": [{"name": "ta_cisco_thousandeyes", "content": {"version": "1.0.0"}}]}),
                        200 if write_code else None,
                    )

                if path.endswith("/services/data/inputs/http") and method == "POST":
                    body = parse_qs(data, keep_blank_values=True)
                    name = body.get("name", ["thousandeyes"])[-1]
                    state["hec_tokens"][name] = {"default_index": "thousandeyes_metrics"}
                    save()
                    out("", 201)

                if path.endswith("/services/data/inputs/http"):
                    entries = [
                        {
                            "name": f"http://{name}",
                            "content": {
                                "default_index": token.get("default_index", "thousandeyes_metrics"),
                                "index": token.get("default_index", "thousandeyes_metrics"),
                                "disabled": token.get("disabled", "false"),
                            },
                        }
                        for name, token in sorted(state["hec_tokens"].items())
                    ]
                    out(json.dumps({"entry": entries}), 200 if write_code else None)

                out("", 200)
                """,
            )

            env = os.environ.copy()
            env["PATH"] = f"{bin_dir}:{env['PATH']}"
            env["SPLUNK_CREDENTIALS_FILE"] = str(credentials_file)
            env["TE_STATE_FILE"] = str(state_file)
            env["CURL_LOG"] = str(curl_log)

            result = self.run_script(
                "skills/cisco-thousandeyes-setup/scripts/setup.sh",
                "--hec-only",
                env=env,
            )

            output = result.stdout + result.stderr
            self.assertEqual(result.returncode, 0, msg=output)
            self.assertIn("HEC token 'thousandeyes' created via REST.", output)
            curl_requests = curl_log.read_text(encoding="utf-8")
            self.assertIn(
                "https://hf.example.invalid:8089/services/data/inputs/http?output_mode=json",
                curl_requests,
            )
            self.assertNotIn(
                "https://search.example.invalid:8089/services/data/inputs/http?output_mode=json",
                curl_requests,
            )

            curl_log.write_text("", encoding="utf-8")
            validate_result = self.run_script(
                "skills/cisco-thousandeyes-setup/scripts/validate.sh",
                env=env,
            )
            self.assertEqual(validate_result.returncode, 0, msg=validate_result.stdout + validate_result.stderr)
            validate_requests = curl_log.read_text(encoding="utf-8")
            self.assertIn(
                "https://hf.example.invalid:8089/services/data/inputs/http?output_mode=json",
                validate_requests,
            )
            self.assertNotIn(
                "https://search.example.invalid:8089/services/data/inputs/http?output_mode=json",
                validate_requests,
            )


    def test_thousandeyes_clustered_ingest_uses_bundle_managed_hec(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_path = Path(tmpdir)
            bin_dir = tmp_path / "bin"
            bin_dir.mkdir()
            credentials_file = tmp_path / "credentials"
            curl_log = tmp_path / "curl.log"
            apply_log = tmp_path / "bundle-apply.log"
            splunk_home = tmp_path / "cluster-manager"
            (splunk_home / "bin").mkdir(parents=True)

            credentials_file.write_text(
                textwrap.dedent(
                    """\
                    SPLUNK_PLATFORM="enterprise"
                    SPLUNK_TARGET_ROLE="search-tier"
                    SPLUNK_SEARCH_API_URI="https://search.example.invalid:8089"
                    SPLUNK_URI="${SPLUNK_SEARCH_API_URI}"
                    SPLUNK_USER="user"
                    SPLUNK_PASS="pass"
                    SPLUNK_INGEST_PROFILE="idx"
                    SPLUNK_CLUSTER_MANAGER_PROFILE="cm"
                    PROFILE_idx__SPLUNK_PLATFORM="enterprise"
                    PROFILE_idx__SPLUNK_TARGET_ROLE="indexer"
                    PROFILE_idx__SPLUNK_SEARCH_API_URI="https://indexer.example.invalid:8089"
                    PROFILE_idx__SPLUNK_URI="${PROFILE_idx__SPLUNK_SEARCH_API_URI}"
                    PROFILE_idx__SPLUNK_USER="user"
                    PROFILE_idx__SPLUNK_PASS="pass"
                    PROFILE_idx__SPLUNK_HEC_URL="https://idx-hec.example.invalid:8088/services/collector/event"
                    PROFILE_cm__SPLUNK_PLATFORM="enterprise"
                    PROFILE_cm__SPLUNK_SEARCH_API_URI="https://localhost:8089"
                    PROFILE_cm__SPLUNK_URI="${PROFILE_cm__SPLUNK_SEARCH_API_URI}"
                    PROFILE_cm__SPLUNK_USER="cm-user"
                    PROFILE_cm__SPLUNK_PASS="cm-pass"
                    """
                ),
                encoding="utf-8",
            )

            write_executable(
                bin_dir / "curl",
                """\
                #!/usr/bin/env python3
                import os
                import sys
                from pathlib import Path
                from urllib.parse import urlparse

                args = sys.argv[1:]
                url = ""
                for arg in args:
                    if arg.startswith("http://") or arg.startswith("https://"):
                        url = arg

                if url:
                    with Path(os.environ["CURL_LOG"]).open("a", encoding="utf-8") as handle:
                        handle.write(url + "\\n")

                if urlparse(url).path.endswith("/services/auth/login"):
                    sys.stdout.write("<response><sessionKey>test-session</sessionKey></response>")
                    raise SystemExit(0)

                raise SystemExit(0)
                """,
            )
            write_executable(
                splunk_home / "bin" / "splunk",
                """\
                #!/usr/bin/env bash
                printf '%s\\n' "$*" >> "${BUNDLE_APPLY_LOG}"
                exit 0
                """,
            )

            env = os.environ.copy()
            env["PATH"] = f"{bin_dir}:{env['PATH']}"
            env["SPLUNK_CREDENTIALS_FILE"] = str(credentials_file)
            env["CURL_LOG"] = str(curl_log)
            env["SPLUNK_HOME"] = str(splunk_home)
            env["SPLUNK_LOCAL_SUDO"] = "false"
            env["SPLUNK_BUNDLE_OS_USER"] = getpass.getuser()
            env["BUNDLE_APPLY_LOG"] = str(apply_log)

            result = self.run_script(
                "skills/cisco-thousandeyes-setup/scripts/setup.sh",
                "--hec-only",
                env=env,
            )

            output = result.stdout + result.stderr
            self.assertEqual(result.returncode, 0, msg=output)
            self.assertIn("HEC token 'thousandeyes' created via cluster-manager bundle.", output)
            inputs_conf = (
                splunk_home
                / "etc"
                / "manager-apps"
                / "ZZZ_cisco_skills_hec"
                / "local"
                / "inputs.conf"
            ).read_text(encoding="utf-8")
            self.assertIn("[http://thousandeyes]", inputs_conf)
            self.assertIn("index = thousandeyes_metrics", inputs_conf)
            self.assertIn("indexes = thousandeyes_metrics,thousandeyes_traces,thousandeyes_events,thousandeyes_activity,thousandeyes_alerts,thousandeyes_pathvis", inputs_conf)
            apply_text = apply_log.read_text(encoding="utf-8")
            self.assertIn("apply cluster-bundle", apply_text)
            self.assertNotIn("-auth", apply_text)
            self.assertNotIn("cm-pass", apply_text)
            self.assertNotIn("/services/data/inputs/http", curl_log.read_text(encoding="utf-8"))


    def test_thousandeyes_setup_enables_path_visualization_by_default(self):
        script_text = (REPO_ROOT / "skills/cisco-thousandeyes-setup/scripts/setup.sh").read_text(encoding="utf-8")

        self.assertIn("PATHVIS_ENABLED=true", script_text)
        self.assertIn('related_paths "1"', script_text)
        self.assertIn("--no-pathvis", script_text)
        self.assertIn("--hec-url", script_text)


    def test_thousandeyes_configure_account_avoids_eval_for_network_data(self):
        script_text = (
            REPO_ROOT / "skills/cisco-thousandeyes-setup/scripts/configure_account.sh"
        ).read_text(encoding="utf-8")

        self.assertNotIn('eval "$(parse_device_authorization_response', script_text)
        self.assertNotIn('eval "$(parse_token_success_response', script_text)
        self.assertNotIn('eval "$(parse_token_error_response', script_text)

    def test_thousandeyes_configure_account_does_not_put_bearer_token_on_curl_argv(self):
        script_text = (
            REPO_ROOT / "skills/cisco-thousandeyes-setup/scripts/configure_account.sh"
        ).read_text(encoding="utf-8")

        self.assertNotIn('-H "Authorization: Bearer ${bearer_token}"', script_text)
        self.assertIn('chmod 600 "${auth_config}"', script_text)
        self.assertEqual(script_text.count('-K "${auth_config}"'), 1)
        self.assertIn('rm -f "${auth_config}"', script_text)

    def test_thousandeyes_oauth_curl_transport_is_fail_closed(self):
        script_text = (
            REPO_ROOT / "skills/cisco-thousandeyes-setup/scripts/configure_account.sh"
        ).read_text(encoding="utf-8")

        self.assertEqual(script_text.count("curl -q -sS"), 2)
        self.assertEqual(script_text.count("credential_curl_validate_request_args false"), 2)
        self.assertIn('credential_curl_validate_auth_config "${auth_config}"', script_text)
        self.assertEqual(script_text.count("--connect-timeout 10"), 2)
        self.assertEqual(script_text.count("--max-time 120"), 2)
        self.assertEqual(script_text.count('"${CREDENTIAL_CURL_TRANSPORT_ARGS[@]}"'), 2)
        self.assertNotIn("curl -sS", script_text)
        self.assertNotIn("--location", script_text)

    def test_thousandeyes_oauth_poll_values_are_validated_before_arithmetic(self):
        script = REPO_ROOT / "skills/cisco-thousandeyes-setup/scripts/configure_account.sh"
        with tempfile.TemporaryDirectory() as tmpdir:
            marker = Path(tmpdir) / "injected"
            env = {**os.environ, "MARKER": str(marker)}
            result = subprocess.run(
                [
                    "bash",
                    str(script),
                    "--poll-timeout",
                    'x[$(touch "$MARKER")]',
                ],
                cwd=REPO_ROOT,
                env=env,
                capture_output=True,
                text=True,
                check=False,
                timeout=10,
            )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("must be a decimal integer", result.stderr)
        self.assertFalse(marker.exists())

    def test_thousandeyes_account_output_is_atomic_and_nofollow(self):
        script_text = (
            REPO_ROOT / "skills/cisco-thousandeyes-setup/scripts/configure_account.sh"
        ).read_text(encoding="utf-8")

        self.assertIn("write_account_output_file", script_text)
        self.assertIn("os.O_NOFOLLOW", script_text)
        self.assertIn("os.O_EXCL", script_text)
        self.assertIn("os.replace", script_text)
        self.assertNotIn('printf \'%s\\n\' "${account_email}" > "${ACCOUNT_OUTPUT_FILE}"', script_text)

    def test_configure_scripts_reject_direct_secret_cli_values(self):
        cases = [
            ("skills/cisco-catalyst-ta-setup/scripts/configure_account.sh", "--password", "--password-file"),
            ("skills/cisco-catalyst-ta-setup/scripts/configure_account.sh", "--api-token", "--api-token-file"),
            ("skills/cisco-dc-networking-setup/scripts/configure_account.sh", "--password", "--password-file"),
            ("skills/cisco-appdynamics-setup/scripts/configure_account.sh", "--client-secret", "--client-secret-file"),
            ("skills/cisco-appdynamics-setup/scripts/configure_analytics.sh", "--analytics-secret", "--analytics-secret-file"),
            ("skills/cisco-intersight-setup/scripts/configure_account.sh", "--client-secret", "--client-secret-file"),
            ("skills/cisco-meraki-ta-setup/scripts/configure_account.sh", "--api-key", "--api-key-file"),
            ("skills/cisco-spaces-setup/scripts/configure_stream.sh", "--token", "--token-file"),
        ]

        for script, option, file_option in cases:
            with self.subTest(script=script, option=option):
                result = self.run_script_no_env(script, option, "not-a-real-secret")
                self.assertNotEqual(result.returncode, 0)
                output = result.stdout + result.stderr
                self.assertIn(f"{option} would expose a secret in process listings", output)
                self.assertIn(file_option, output)


    def test_catalyst_configure_account_no_verify_ssl(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_path = Path(tmpdir)
            env, curl_log = self._build_configure_account_env(tmp_path)
            password_file = tmp_path / "device_password"

            result = self.run_script(
                "skills/cisco-catalyst-ta-setup/scripts/configure_account.sh",
                "--type", "catalyst_center",
                "--name", "TestDNAC",
                "--host", "https://10.100.0.60",
                "--username", "admin",
                "--password-file", str(password_file),
                "--no-verify-ssl",
                env=env,
            )
            self.assertEqual(result.returncode, 0, msg=result.stdout + result.stderr)

            log_text = curl_log.read_text(encoding="utf-8")
            account_posts = [
                line for line in log_text.splitlines()
                if "CONF_POST" in line and "TA_cisco_catalyst_account" in line
            ]
            self.assertTrue(
                any("verify_ssl=false" in line for line in account_posts),
                msg=f"Expected per-account verify_ssl=false, got: {account_posts}",
            )
            settings_posts = [
                line for line in log_text.splitlines()
                if "CONF_POST" in line and "ta_cisco_catalyst_settings" in line
            ]
            self.assertEqual(
                settings_posts,
                [],
                msg="Per-account TLS configuration must not mutate the legacy global setting",
            )


    def test_dc_networking_configure_account_no_verify_ssl(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_path = Path(tmpdir)
            env, curl_log = self._build_configure_account_env(tmp_path)
            password_file = tmp_path / "device_password"

            result = self.run_script(
                "skills/cisco-dc-networking-setup/scripts/configure_account.sh",
                "--type", "aci",
                "--name", "TestACI",
                "--hostname", "10.0.0.1",
                "--username", "admin",
                "--password-file", str(password_file),
                "--no-verify-ssl",
                env=env,
            )
            self.assertEqual(result.returncode, 0, msg=result.stdout + result.stderr)
            self.assertIn("verify_ssl=False", result.stdout)
            self.assertIn("cisco_dc_networking_app_for_splunk_settings", result.stdout)

            log_text = curl_log.read_text(encoding="utf-8")
            settings_posts = [
                line for line in log_text.splitlines()
                if "CONF_POST" in line and "cisco_dc_networking_app_for_splunk_settings" in line
            ]
            self.assertTrue(
                len(settings_posts) > 0,
                msg="Expected a POST to cisco_dc_networking_app_for_splunk_settings conf",
            )
            self.assertTrue(
                any("verify_ssl" in line and "False" in line for line in settings_posts),
                msg=f"Expected verify_ssl=False in settings POST, got: {settings_posts}",
            )
            conf_posts = [
                line for line in log_text.splitlines()
                if "CONF_POST" in line
            ]
            self.assertGreaterEqual(len(conf_posts), 2, msg=f"Expected settings and account POSTs, got: {conf_posts}")
            self.assertIn(
                "cisco_dc_networking_app_for_splunk_settings",
                conf_posts[0],
                msg=f"Expected verify_ssl settings POST before account create, got: {conf_posts}",
            )
            self.assertIn(
                "cisco_dc_networking_app_for_splunk_aci_account",
                conf_posts[1],
                msg=f"Expected account POST after verify_ssl settings POST, got: {conf_posts}",
            )


    def test_dc_networking_classinfo_preset_creates_and_enables_custom_input(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            env, curl_log = self._build_configure_account_env(Path(tmpdir))

            result = self.run_script(
                "skills/cisco-dc-networking-setup/scripts/setup.sh",
                "--classinfo-preset", "application-atlas",
                "--account", "MY_FABRIC",
                "--index", "cisco_dc",
                env=env,
            )
            self.assertEqual(result.returncode, 0, msg=result.stdout + result.stderr)

            log_lines = curl_log.read_text(encoding="utf-8").splitlines()
            creates = [
                line for line in log_lines
                if "METHOD=POST" in line
                and line.split()[0].endswith("/data/inputs/cisco_nexus_aci")
            ]
            self.assertEqual(len(creates), 1, msg="\n".join(log_lines))
            self.assertIn("/servicesNS/nobody/cisco_dc_networking_app_for_splunk/", creates[0])
            for field in (
                "name=classInfo_adm",
                "apic_account=MY_FABRIC",
                "apic_input_type=classInfo",
                "apic_arguments=fabricLink+lldpAdjEp+vzBrCP+vzSubj+vzRsSubjFiltAtt+vzEntry+l3extInstP+l3extSubnet",
                "interval=300",
                "index=cisco_dc",
            ):
                self.assertIn(field, creates[0])
            self.assertTrue(
                any(
                    "METHOD=POST" in line and "/cisco_nexus_aci/classInfo_adm/enable" in line
                    for line in log_lines
                ),
                msg="Expected the custom input to be enabled after creation",
            )

            validate = self.run_script(
                "skills/cisco-dc-networking-setup/scripts/validate.sh",
                "--classinfo-preset", "application-atlas",
                "--index", "cisco_dc",
                "--strict",
                env=env,
            )
            output = validate.stdout + validate.stderr
            self.assertNotEqual(validate.returncode, 0, msg=output)
            self.assertIn("PASS: cisco_nexus_aci://classInfo_adm is a classInfo input", output)
            self.assertIn(
                "FAIL: No cisco:dc:aci:class events from cisco_nexus_aci://classInfo_adm in index 'cisco_dc'",
                output,
            )

    def test_dc_networking_adm_policy_preset_renders_policy_classes(self):
        result = self.run_script_no_env(
            "skills/cisco-dc-networking-setup/scripts/setup.sh",
            "--classinfo-preset", "adm-policy",
            "--account", "MY_FABRIC", "--index", "cisco_dc", "--dry-run",
        )
        self.assertEqual(result.returncode, 0, msg=result.stdout + result.stderr)
        self.assertIn("[cisco_nexus_aci://classInfo_adm_policy]", result.stdout)
        self.assertIn(
            "apic_arguments = fvCtx fvAEPg fvEPg fvESg vzAny vzRsAnyToCons vzRsAnyToProv "
            "vzRsAnyToConsIf vzInTerm vzOutTerm vzTaboo fvRsProtBy vzRsSubjGraphAtt\n",
            result.stdout,
        )
        self.assertIn("interval = 300", result.stdout)
        alias = self.run_script_no_env(
            "skills/cisco-dc-networking-setup/scripts/setup.sh",
            "--classinfo-preset", "adm",
            "--account", "MY_FABRIC", "--index", "cisco_dc", "--dry-run",
        )
        self.assertEqual(alias.returncode, 0, msg=alias.stdout + alias.stderr)
        self.assertIn("[cisco_nexus_aci://classInfo_adm]", alias.stdout)

    def test_dc_networking_validate_adm_policy_preset_checks_policy_input(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            env, _curl_log = self._build_configure_account_env(Path(tmpdir))
            created = self.run_script(
                "skills/cisco-dc-networking-setup/scripts/setup.sh",
                "--classinfo-preset", "adm-policy",
                "--account", "MY_FABRIC", "--index", "cisco_dc",
                env=env,
            )
            self.assertEqual(created.returncode, 0, msg=created.stdout + created.stderr)
            validate = self.run_script(
                "skills/cisco-dc-networking-setup/scripts/validate.sh",
                "--classinfo-preset", "adm-policy", "--index", "cisco_dc", "--strict",
                env=env,
            )
            output = validate.stdout + validate.stderr
            self.assertIn("PASS: cisco_nexus_aci://classInfo_adm_policy is a classInfo input", output)
            self.assertIn("No cisco:dc:aci:class events from cisco_nexus_aci://classInfo_adm_policy", output)

    def test_dc_networking_classinfo_dry_run_renders_without_contacting_splunk(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            env, curl_log = self._build_configure_account_env(Path(tmpdir))

            result = self.run_script(
                "skills/cisco-dc-networking-setup/scripts/setup.sh",
                "--classinfo-input", "classInfo_links",
                "--classinfo-classes", " fabricLink  lldpAdjEp fabricLink ",
                "--interval", "600",
                "--account", "FABRIC_A,FABRIC_B",
                "--index", "cisco_aci",
                "--dry-run",
                env=env,
            )
            self.assertEqual(result.returncode, 0, msg=result.stdout + result.stderr)
            self.assertIn("[cisco_nexus_aci://classInfo_links]", result.stdout)
            self.assertIn("apic_account = FABRIC_A,FABRIC_B", result.stdout)
            self.assertIn("apic_input_type = classInfo", result.stdout)
            self.assertIn("apic_arguments = fabricLink lldpAdjEp\n", result.stdout)
            self.assertIn("interval = 600", result.stdout)
            self.assertFalse(curl_log.exists() and curl_log.read_text(encoding="utf-8").strip())

    def test_dc_networking_classinfo_rejects_unsafe_or_conflicting_requests(self):
        base = ["--account", "MY_FABRIC", "--index", "cisco_aci", "--dry-run"]
        cases = [
            (["--classinfo-input", "classInfo_faultInst", "--classinfo-classes", "fvCEp"], "shipped default input"),
            (["--classinfo-input", "1bad", "--classinfo-classes", "fvCEp"], "--classinfo-input must start with a letter"),
            (["--classinfo-input", "ok", "--classinfo-classes", "fvCEp;rm"], "APIC class names may contain only"),
            (["--classinfo-input", "ok", "--classinfo-classes", "*"], "APIC class names may contain only"),
            (["--classinfo-input", "ok", "--classinfo-classes", "   "], "must list at least one APIC class"),
            (["--classinfo-input", "ok", "--classinfo-classes", "fvCEp", "--interval", "0"], "--interval must be a positive integer"),
            (["--classinfo-preset", "application-atlas", "--classinfo-input", "x"], "cannot be combined"),
            (["--classinfo-preset", "unknown"], "Unknown --classinfo-preset"),
        ]
        for extra, expected in cases:
            with self.subTest(extra=extra):
                result = self.run_script_no_env(
                    "skills/cisco-dc-networking-setup/scripts/setup.sh", *extra, *base
                )
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(expected, result.stdout + result.stderr)
        for account in ("bad account", "MY_FABRIC\n[evil]", "x" * 51):
            with self.subTest(account=account):
                result = self.run_script_no_env(
                    "skills/cisco-dc-networking-setup/scripts/setup.sh",
                    "--classinfo-preset", "application-atlas",
                    "--account", account, "--index", "cisco_aci", "--dry-run",
                )
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("--account must be one or more comma-separated", result.stdout + result.stderr)
        for index in ("bad index", "_internal", "a" * 81):
            with self.subTest(index=index):
                result = self.run_script_no_env(
                    "skills/cisco-dc-networking-setup/scripts/setup.sh",
                    "--classinfo-preset", "application-atlas",
                    "--account", "MY_FABRIC", "--index", index, "--dry-run",
                )
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("--index must begin with a letter or digit", result.stdout + result.stderr)

    def test_dc_networking_validate_rejects_unsafe_classinfo_search_values(self):
        cases = [
            (["--classinfo-input", 'x" | delete'], "--classinfo-input must start with a letter"),
            (["--classinfo-input", "ok", "--index", "a b"], "--index contains unsupported characters"),
            (["--classinfo-input", "ok", "--expect-classes", "a|b"], "--expect-classes may contain only"),
            (["--expect-classes", "fvCEp"], "--expect-classes requires --classinfo-input"),
        ]
        for extra, expected in cases:
            with self.subTest(extra=extra):
                result = self.run_script_no_env(
                    "skills/cisco-dc-networking-setup/scripts/validate.sh", *extra
                )
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(expected, result.stdout + result.stderr)

    def test_catalyst_configure_account_defaults_to_per_account_ssl_verification(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_path = Path(tmpdir)
            env, curl_log = self._build_configure_account_env(tmp_path)
            password_file = tmp_path / "device_password"

            result = self.run_script(
                "skills/cisco-catalyst-ta-setup/scripts/configure_account.sh",
                "--type", "catalyst_center",
                "--name", "TestDNAC",
                "--host", "https://10.100.0.60",
                "--username", "admin",
                "--password-file", str(password_file),
                env=env,
            )
            self.assertEqual(result.returncode, 0, msg=result.stdout + result.stderr)

            log_text = curl_log.read_text(encoding="utf-8")
            account_posts = [
                line for line in log_text.splitlines()
                if "CONF_POST" in line and "TA_cisco_catalyst_account" in line
            ]
            self.assertTrue(
                any("verify_ssl=true" in line for line in account_posts),
                msg=f"Expected per-account verify_ssl=true, got: {account_posts}",
            )
            settings_posts = [
                line for line in log_text.splitlines()
                if "CONF_POST" in line and "ta_cisco_catalyst_settings" in line
            ]
            self.assertEqual(
                len(settings_posts), 0,
                msg="Should not POST to settings conf when --no-verify-ssl is not passed",
            )

    def test_catalyst_iosxe_account_fails_closed_when_handler_is_unavailable(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_path = Path(tmpdir)
            env, curl_log = self._build_configure_account_env(tmp_path)
            env["MOCK_MISSING_CATALYST_3244_HANDLERS"] = "1"
            password_file = tmp_path / "device_password"

            result = self.run_script(
                "skills/cisco-catalyst-ta-setup/scripts/configure_account.sh",
                "--type", "iosxe_cli",
                "--name", "EDGE_01",
                "--host", "edge01.example.invalid",
                "--username", "splunk_ro",
                "--password-file", str(password_file),
                "--host-key-fingerprint", f"SHA256:{'A' * 43}",
                env=env,
            )

            self.assertNotEqual(result.returncode, 0)
            self.assertIn("does not expose the IOS-XE CLI account handler", result.stdout)
            self.assertNotIn("CONF_POST", curl_log.read_text(encoding="utf-8"))

    def test_catalyst_setup_capability_gates_new_handlers_and_names_cli_inputs(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_path = Path(tmpdir)
            env, curl_log = self._build_configure_account_env(tmp_path)
            env["MOCK_MISSING_CATALYST_3244_HANDLERS"] = "1"

            catalyst_result = self.run_script(
                "skills/cisco-catalyst-ta-setup/scripts/setup.sh",
                "--enable-inputs",
                "--account", "CATC_01",
                "--index", "catalyst",
                "--input-type", "catalyst_center",
                env=env,
            )

            self.assertEqual(
                catalyst_result.returncode,
                0,
                msg=catalyst_result.stdout + catalyst_result.stderr,
            )
            self.assertIn("Skipping cisco_catalyst_dnac_swim", catalyst_result.stdout)
            self.assertIn("Skipping cisco_catalyst_dnac_application_traffic", catalyst_result.stdout)
            post_lines = [
                line for line in curl_log.read_text(encoding="utf-8").splitlines()
                if "METHOD=POST" in line
            ]
            self.assertFalse(any("cisco_catalyst_dnac_swim" in line for line in post_lines))
            self.assertFalse(any("cisco_catalyst_dnac_application_traffic" in line for line in post_lines))

            curl_log.write_text("", encoding="utf-8")
            cli_result = self.run_script(
                "skills/cisco-catalyst-ta-setup/scripts/setup.sh",
                "--enable-inputs",
                "--account", "EDGE_01",
                "--index", "sdwan",
                "--input-type", "iosxe_cli",
                "--command-id", "version",
                env={key: value for key, value in env.items() if key != "MOCK_MISSING_CATALYST_3244_HANDLERS"},
            )

            self.assertEqual(cli_result.returncode, 0, msg=cli_result.stdout + cli_result.stderr)
            self.assertIn(
                "/cisco_catalyst_cli_command/CLI_EDGE_01_version",
                curl_log.read_text(encoding="utf-8"),
            )

    def test_intersight_validate_reads_vendor_settings_conf_for_ssl_validation(self):
        script_text = (
            REPO_ROOT / "skills/cisco-intersight-setup/scripts/validate.sh"
        ).read_text(encoding="utf-8")

        self.assertIn(
            '"Splunk_TA_Cisco_Intersight_settings" "verify_ssl" "ssl_validation"',
            script_text,
        )
        self.assertNotIn(
            '"splunk_ta_cisco_intersight_settings" "verify_ssl" "ssl_validation"',
            script_text,
        )

    def test_product_setup_meraki_macro_uses_valid_in_syntax(self):
        script_text = (
            REPO_ROOT / "skills/cisco-product-setup/scripts/setup.sh"
        ).read_text(encoding="utf-8")

        self.assertIn('definition="index IN (${index_name})"', script_text)
        self.assertNotIn('definition="index IN(${index_name})"', script_text)


    def test_meraki_setup_devices_group_includes_all_supported_device_inputs(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_path = Path(tmpdir)
            env, curl_log = self._build_meraki_setup_env(tmp_path)

            result = self.run_script(
                "skills/cisco-meraki-ta-setup/scripts/setup.sh",
                "--enable-inputs",
                "--account",
                "CVF",
                "--index",
                "meraki",
                "--input-type",
                "devices",
                env=env,
            )

            self.assertEqual(result.returncode, 0, msg=result.stdout + result.stderr)
            self.assertIn("Device inputs enabled (7 inputs).", result.stdout)
            self.assertIn("Live input status: total=7, enabled=7, disabled=0", result.stdout)

            log_text = curl_log.read_text(encoding="utf-8")
            expected_types = [
                "cisco_meraki_devices",
                "cisco_meraki_devices_availabilities",
                "cisco_meraki_device_availabilities_change_history",
                "cisco_meraki_device_uplink_addresses_by_device",
                "cisco_meraki_devices_uplinks_loss_and_latency",
                "cisco_meraki_power_modules_statuses_by_device",
                "cisco_meraki_firmware_upgrades",
            ]
            for input_type in expected_types:
                self.assertIn(
                    f"INPUT_POST type={input_type}",
                    log_text,
                    msg=f"Expected device input enablement for {input_type}",
                )

    def test_meraki_all_inputs_preserve_package_polling_intervals(self):
        from urllib.parse import parse_qs

        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_path = Path(tmpdir)
            helper = tmp_path / "helpers.sh"
            helper.write_text(r'''
log() { :; }
warn_if_current_skill_role_unsupported() { :; }
require_arg() { [ "$2" -ge 2 ]; }
load_splunk_credentials() { SPLUNK_URI=https://example.invalid; }
get_session_key() { echo mock-session; }
rest_check_app() { return 0; }
rest_get_live_input_counts() { echo "42 42 0"; }
log_platform_restart_guidance() { :; }
form_urlencode_pairs() {
    while [ "$#" -gt 0 ]; do printf '%s=%s&' "$1" "$2"; shift 2; done
}
rest_create_input() { printf '%s\t%s\n' "$4" "$6" >> "$CURL_LOG"; }
''')
            source = (REPO_ROOT / "skills/cisco-meraki-ta-setup/scripts/setup.sh").read_text()
            script = tmp_path / "setup.sh"
            script.write_text(source.replace(
                'source "${SCRIPT_DIR}/../../shared/lib/credential_helpers.sh"',
                'source "${SCRIPT_DIR}/helpers.sh"',
            ))
            log = tmp_path / "requests.log"
            result = subprocess.run(
                ["bash", str(script), "--enable-inputs", "--account", "CVF",
                 "--index", "meraki", "--input-type", "all"],
                env={**os.environ, "CURL_LOG": str(log)},
                text=True, capture_output=True, check=False, timeout=20,
            )
            self.assertEqual(result.returncode, 0, msg=result.stdout + result.stderr)
            inputs = dict(line.split("\t", 1) for line in log.read_text().splitlines())
            self.assertEqual(len(inputs), 42)
            hourly = {
                "cisco_meraki_device_availabilities_change_history",
                "cisco_meraki_power_modules_statuses_by_device",
                "cisco_meraki_assurance_alerts",
            }
            security = {"cisco_meraki_organizationsecurity", "cisco_meraki_securityappliances"}
            self.assertTrue(hourly | security <= inputs.keys())
            for name, body in inputs.items():
                fields = parse_qs(body)
                expected = "3600" if name in hourly else "360" if name in security else "86400"
                self.assertEqual(fields["interval"], [expected], msg=name)
                if name in ("cisco_meraki_airmarshal", "cisco_meraki_audit"):
                    self.assertEqual(fields["start_from_days_ago"], ["7"])

    def test_meraki_current_package_only_inputs_are_documented(self):
        skill = (REPO_ROOT / "skills/cisco-meraki-ta-setup/SKILL.md").read_text(
            encoding="utf-8"
        )
        reference = (
            REPO_ROOT / "skills/cisco-meraki-ta-setup/reference.md"
        ).read_text(encoding="utf-8")

        self.assertIn("49 input stanzas and 48 shipped views", skill)
        self.assertIn("851652e2bc6bb730e553bacb5837393317182414adaafd4cdaede4fbc498c5bf", skill)
        for input_name in (
            "cisco_meraki_switch_xcvr_readings_history",
            "cisco_meraki_wlc_avail_change_history",
            "cisco_meraki_wlc_iface_usage_history",
            "cisco_meraki_wlc_iface_pkts_overview",
            "cisco_meraki_wireless_devices_by_wlc",
            "cisco_meraki_custom_api",
        ):
            self.assertIn(f"`{input_name}://<name>`", reference)

    def test_spaces_health_validation_is_version_bound(self):
        source = (
            REPO_ROOT / "skills/cisco-spaces-setup/scripts/validate.sh"
        ).read_text(encoding="utf-8")

        self.assertIn('health_expected=false', source)
        self.assertIn('>= (2, 0, 1)', source)
        self.assertIn("installed TA ${version} ships this sourcetype", source)
        self.assertIn("predates the documented health sourcetype", source)
        self.assertIn("version is unavailable or unrecognized", source)

    def _build_configure_account_env(self, tmp_path: Path) -> tuple[dict, Path]:
        """Build a mock environment for configure_account.sh integration tests."""
        bin_dir = tmp_path / "bin"
        bin_dir.mkdir()
        curl_log = tmp_path / "curl.log"
        credentials_file = tmp_path / "credentials"
        password_file = tmp_path / "device_password"

        credentials_file.write_text(
            textwrap.dedent(
                """\
                SPLUNK_SEARCH_API_URI="https://example.invalid:8089"
                SPLUNK_USER="user"
                SPLUNK_PASS="pass"
                """
            ),
            encoding="utf-8",
        )
        password_file.write_text("device-secret", encoding="utf-8")
        password_file.chmod(0o600)

        write_executable(
            bin_dir / "nc",
            """\
            #!/usr/bin/env bash
            exit 0
            """,
        )
        write_executable(
            bin_dir / "curl",
            """\
            #!/usr/bin/env python3
            import json
            import os
            import sys
            from pathlib import Path
            from urllib.parse import parse_qs, urlparse, unquote

            log_path = Path(os.environ["CURL_LOG"])
            state_path = log_path.with_suffix(".state.json")
            try:
                state = json.loads(state_path.read_text(encoding="utf-8"))
            except (FileNotFoundError, json.JSONDecodeError):
                state = {}
            state.setdefault("_mock_conf_by_stanza", {})
            state.setdefault("_mock_input_by_name", {})
            args = sys.argv[1:]
            method = "GET"
            data = ""
            url = ""
            write_code = False
            output_target = None

            def log(msg: str) -> None:
                with log_path.open("a", encoding="utf-8") as handle:
                    handle.write(msg + "\\n")

            def save() -> None:
                state_path.write_text(json.dumps(state), encoding="utf-8")

            def out(body: str = "", code: int | None = None) -> None:
                if output_target == "/dev/null" and write_code and code is not None:
                    sys.stdout.write(str(code))
                    raise SystemExit(0)
                if body:
                    sys.stdout.write(body)
                if write_code and code is not None:
                    sys.stdout.write(f"\\n{code}")
                raise SystemExit(0)

            i = 0
            while i < len(args):
                arg = args[i]
                if arg == "-d" and i + 1 < len(args):
                    if args[i + 1] == "@-":
                        data = sys.stdin.read()
                    else:
                        data = args[i + 1]
                    if method == "GET":
                        method = "POST"
                    i += 2
                    continue
                if arg == "-o" and i + 1 < len(args):
                    output_target = args[i + 1]
                    i += 2
                    continue
                if "%{http_code}" in arg:
                    write_code = True
                if arg.startswith("http://") or arg.startswith("https://"):
                    url = arg
                i += 1

            parsed = urlparse(url)
            path = parsed.path
            normalized_path = unquote(path)
            log(f"URL={url} METHOD={method} DATA={data!r}")

            if method == "POST" and data and (
                "/configs/conf-" in path or "/data/inputs/" in path
            ):
                state["_mock_last_post_fields"] = parse_qs(data, keep_blank_values=True)
                save()

            if "/services/auth/login" in path:
                out("<response><sessionKey>test-session</sessionKey></response>")

            if os.environ.get("MOCK_MISSING_CATALYST_3244_HANDLERS") == "1":
                unavailable_paths = (
                    "/TA_cisco_catalyst_cli_account",
                    "/data/inputs/cisco_catalyst_cli_command",
                    "/data/inputs/cisco_catalyst_dnac_swim",
                    "/data/inputs/cisco_catalyst_dnac_application_traffic",
                )
                if path.endswith(unavailable_paths) and method == "GET":
                    out("", 404)

            if (
                ("/configs/conf-" in path or "_account" in path or "_settings" in path)
                and method == "POST"
            ):
                log(f"CONF_POST path={path} data={data!r}")
                parsed_body = parse_qs(data, keep_blank_values=True)
                if "/configs/conf-" in path:
                    stanza = parsed_body.get("name", [""])[-1]
                    resource_path = (
                        f"{normalized_path.rstrip('/')}/{stanza}"
                        if stanza
                        else normalized_path
                    )
                    fields = {
                        key: values for key, values in parsed_body.items() if key != "name"
                    }
                    state[resource_path] = fields
                    if stanza:
                        state["_mock_conf_by_stanza"][stanza] = fields
                        state["_mock_last_conf_stanza"] = stanza
                        state["_mock_last_conf_fields"] = fields
                    save()
                out("", 200)

            if method == "GET" and "/configs/conf-" in path:
                content_state = state.get(normalized_path)
                if content_state is None:
                    content_state = state["_mock_conf_by_stanza"].get(
                        normalized_path.rsplit("/", 1)[-1]
                    )
                if content_state is None and state.get("_mock_last_conf_stanza") == normalized_path.rsplit("/", 1)[-1]:
                    content_state = state.get("_mock_last_conf_fields")
                if content_state is None:
                    content_state = state.get("_mock_last_post_fields")
                if content_state is None:
                    out("", 404)
                content = {key: values[-1] for key, values in content_state.items()}
                out(
                    json.dumps(
                        {"entry": [{"name": normalized_path.rsplit("/", 1)[-1], "content": content}]}
                    ),
                    200,
                )

            if method == "GET" and "/data/inputs/" in path:
                input_name = unquote(path.rsplit("/", 1)[-1])
                content_state = state.get(normalized_path)
                if content_state is None:
                    content_state = state["_mock_input_by_name"].get(input_name)
                if content_state is None and state.get("_mock_last_input_name") == input_name:
                    content_state = state.get("_mock_last_input_fields")
                if content_state is None:
                    content_state = state.get("_mock_last_post_fields")
                if content_state is None:
                    out("", 404)
                content = {key: values[-1] for key, values in content_state.items()}
                content.setdefault("disabled", "0")
                out(
                    json.dumps(
                        {"entry": [{"name": input_name, "content": content}]}
                    ),
                    200,
                )

            if method == "POST" and "/data/inputs/" in path:
                parsed_body = parse_qs(data, keep_blank_values=True)
                posted_name = parsed_body.get("name", [""])[-1]
                resource_path = (
                    normalized_path.rsplit("/", 1)[0]
                    if path.endswith(("/enable", "/disable"))
                    else f"{normalized_path.rstrip('/')}/{posted_name}" if posted_name else normalized_path
                )
                state.setdefault(resource_path, {})
                state[resource_path].update(parsed_body)
                if posted_name:
                    state["_mock_input_by_name"][posted_name] = state[resource_path]
                if path.endswith("/enable"):
                    state[resource_path]["disabled"] = ["0"]
                elif path.endswith("/disable"):
                    state[resource_path]["disabled"] = ["1"]
                input_resource_name = posted_name or resource_path.rsplit("/", 1)[-1]
                state["_mock_last_input_name"] = input_resource_name
                state["_mock_last_input_fields"] = state[resource_path]
                save()

            out("", 200)
            """,
        )

        env = os.environ.copy()
        env["PATH"] = f"{bin_dir}:{env['PATH']}"
        env["CURL_LOG"] = str(curl_log)
        env["SPLUNK_CREDENTIALS_FILE"] = str(credentials_file)
        env["SPLUNK_PLATFORM"] = "enterprise"

        return env, curl_log

    def _build_meraki_setup_env(self, tmp_path: Path) -> tuple[dict, Path]:
        """Build a mock environment for Meraki setup.sh input enablement tests."""
        bin_dir = tmp_path / "bin"
        bin_dir.mkdir()
        curl_log = tmp_path / "curl.log"
        state_file = tmp_path / "state.json"
        credentials_file = tmp_path / "credentials"

        credentials_file.write_text(
            textwrap.dedent(
                """\
                SPLUNK_SEARCH_API_URI="https://example.invalid:8089"
                SPLUNK_USER="user"
                SPLUNK_PASS="pass"
                """
            ),
            encoding="utf-8",
        )
        state_file.write_text(json.dumps({"inputs": {}}), encoding="utf-8")

        write_executable(
            bin_dir / "nc",
            """\
            #!/usr/bin/env bash
            exit 0
            """,
        )
        write_executable(
            bin_dir / "curl",
            """\
            #!/usr/bin/env python3
            import json
            import os
            import sys
            from pathlib import Path
            from urllib.parse import parse_qs, urlparse, unquote

            state_path = Path(os.environ["MOCK_STATE"])
            log_path = Path(os.environ["CURL_LOG"])
            state = json.loads(state_path.read_text(encoding="utf-8"))
            state.setdefault("input_aliases", {})

            args = sys.argv[1:]
            method = "GET"
            data = ""
            url = ""
            write_code = False
            output_target = None

            def log(msg: str) -> None:
                with log_path.open("a", encoding="utf-8") as handle:
                    handle.write(msg + "\\n")

            def save() -> None:
                state_path.write_text(json.dumps(state), encoding="utf-8")

            def out(body: str = "", code: int | None = None) -> None:
                if output_target == "/dev/null" and write_code and code is not None:
                    sys.stdout.write(str(code))
                    raise SystemExit(0)
                if body:
                    sys.stdout.write(body)
                if write_code and code is not None:
                    sys.stdout.write(f"\\n{code}")
                raise SystemExit(0)

            def decode_form(raw: str) -> dict[str, str]:
                parsed_body = parse_qs(raw, keep_blank_values=True)
                return {key: values[-1] for key, values in parsed_body.items()}

            i = 0
            while i < len(args):
                arg = args[i]
                if arg == "-d" and i + 1 < len(args):
                    if args[i + 1] == "@-":
                        data = sys.stdin.read()
                    else:
                        data = args[i + 1]
                    if method == "GET":
                        method = "POST"
                    i += 2
                    continue
                if arg == "-o" and i + 1 < len(args):
                    output_target = args[i + 1]
                    i += 2
                    continue
                if "%{http_code}" in arg:
                    write_code = True
                if arg.startswith("http://") or arg.startswith("https://"):
                    url = arg
                i += 1

            parsed = urlparse(url)
            path = parsed.path
            log(f"URL={url} METHOD={method} DATA={data!r}")

            if "/services/auth/login" in path:
                out("<response><sessionKey>test-session</sessionKey></response>")

            if "/services/apps/local/Splunk_TA_cisco_meraki" in path:
                if output_target == "/dev/null" and write_code:
                    out(code=200)
                out(
                    json.dumps({"entry": [{"name": "Splunk_TA_cisco_meraki", "content": {"version": "3.3.0"}}]}),
                    200 if write_code else None,
                )

            if path.endswith("/services/data/inputs/all"):
                entries = []
                for name, content in state["inputs"].items():
                    entries.append(
                        {
                            "name": name,
                            "acl": {"app": "Splunk_TA_cisco_meraki"},
                            "content": content,
                        }
                    )
                out(json.dumps({"entry": entries}))

            if "/servicesNS/nobody/Splunk_TA_cisco_meraki/data/inputs/" in path:
                suffix = path.split("/servicesNS/nobody/Splunk_TA_cisco_meraki/data/inputs/", 1)[1]
                parts = suffix.split("/")
                input_type = parts[0]
                existing_name = unquote(parts[1]) if len(parts) > 1 else ""

                if method == "GET":
                    stored_name = existing_name
                    if stored_name not in state["inputs"]:
                        requested_suffix = stored_name.rsplit("://", 1)[-1]
                        stored_name = next(
                            (
                                candidate
                                for candidate in state["inputs"]
                                if candidate.rsplit("://", 1)[-1] == requested_suffix
                            ),
                            stored_name,
                        )
                    if stored_name not in state["inputs"]:
                        stored_name = state["input_aliases"].get(
                            f"{input_type}://{existing_name}", stored_name
                        )
                    exists = stored_name in state["inputs"]
                    if output_target == "/dev/null" and write_code:
                        out(code=200 if exists else 404)
                    if exists:
                        out(
                            json.dumps(
                                {
                                    "entry": [
                                        {
                                            "name": stored_name,
                                            "acl": {"app": "Splunk_TA_cisco_meraki"},
                                            "content": state["inputs"][stored_name],
                                        }
                                    ]
                                }
                            ),
                            200 if write_code else None,
                        )
                    # Splunk's item endpoint reports an absent input as 404;
                    # keep the fixture's absence signal distinct from a
                    # successful collection response with no observations.
                    out(json.dumps({"entry": []}), 404 if write_code else None)

                body = decode_form(data)
                input_name = existing_name or body.pop("name", "")
                alias = f"{input_type}://{input_name}"
                canonical_name = state["input_aliases"].get(alias, input_name)
                content = state["inputs"].get(canonical_name, {})
                content.update(body)
                content.setdefault("disabled", "0")
                state["inputs"][canonical_name] = content
                state["input_aliases"][alias] = canonical_name
                save()
                log(f"INPUT_POST type={input_type} name={input_name} data={data!r}")
                out("", 200 if existing_name else 201)

            out("", 200)
            """,
        )

        env = os.environ.copy()
        env["PATH"] = f"{bin_dir}:{env['PATH']}"
        env["CURL_LOG"] = str(curl_log)
        env["MOCK_STATE"] = str(state_file)
        env["SPLUNK_CREDENTIALS_FILE"] = str(credentials_file)
        env["SPLUNK_PLATFORM"] = "enterprise"

        return env, curl_log


    def test_host_bootstrap_validate_local_mode_uses_localhost_for_rest(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_path = Path(tmpdir)
            bin_dir = tmp_path / "bin"
            bin_dir.mkdir()
            splunk_home = tmp_path / "splunk"
            (splunk_home / "bin").mkdir(parents=True)
            curl_log = tmp_path / "curl.log"
            credentials_file = tmp_path / "credentials"
            password_file = tmp_path / "admin_password"
            current_user = subprocess.check_output(["id", "-un"], text=True).strip()

            credentials_file.write_text('SPLUNK_HOST="wrong.example.com"\n', encoding="utf-8")
            password_file.write_text("changeme\n", encoding="utf-8")
            password_file.chmod(0o600)

            write_executable(
                bin_dir / "curl",
                """\
                #!/usr/bin/env python3
                import os
                import sys
                from pathlib import Path

                url = ""
                for arg in reversed(sys.argv[1:]):
                    if arg.startswith("http://") or arg.startswith("https://"):
                        url = arg
                        break
                with Path(os.environ["CURL_LOG"]).open("a", encoding="utf-8") as handle:
                    handle.write(url + "\\n")
                if url.endswith("/services/auth/login"):
                    sys.stdout.write("<response><sessionKey>test-session</sessionKey></response>")
                elif "/services/server/info" in url:
                    sys.stdout.write('{"entry":[{"name":"server-info","content":{"version":"10.6.0.5"}}]}')
                elif "/services/kvstore/status" in url:
                    sys.stdout.write('{"entry":[{"content":{"current":{"status":"ready","migrationStatus":"NotStarted"},"cohosted":{"status":"ready","type":"Pdl"}}}]}')
                """,
            )
            write_executable(
                splunk_home / "bin" / "splunk",
                """\
                #!/usr/bin/env bash
                case "$1" in
                    status) echo "splunkd is running"; exit 0 ;;
                    version) echo "Splunk 10.0.0"; exit 0 ;;
                    btool) exit 0 ;;
                    show) exit 0 ;;
                    *) exit 0 ;;
                esac
                """,
            )

            env = os.environ.copy()
            env.update(
                {
                    "PATH": f"{bin_dir}:{env['PATH']}",
                    "CURL_LOG": str(curl_log),
                    "SPLUNK_CREDENTIALS_FILE": str(credentials_file),
                }
            )

            result = self.run_script(
                "skills/splunk-enterprise-host-setup/scripts/validate.sh",
                "--execution", "local",
                "--host-bootstrap-role", "standalone-search-tier",
                "--splunk-home", str(splunk_home),
                "--service-user", current_user,
                "--admin-password-file", str(password_file),
                env=env,
            )
            self.assertEqual(result.returncode, 0, msg=result.stdout + result.stderr)

            curl_requests = curl_log.read_text(encoding="utf-8")
            self.assertIn("https://localhost:8089/services/auth/login", curl_requests)
            self.assertIn("https://localhost:8089/services/server/info?output_mode=json", curl_requests)
            self.assertIn("https://localhost:8089/services/kvstore/status?output_mode=json", curl_requests)
            self.assertNotIn("wrong.example.com", curl_requests)


    def test_host_bootstrap_validate_fails_closed_when_cohosted_kvstore_is_not_ready(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_path = Path(tmpdir)
            bin_dir = tmp_path / "bin"
            bin_dir.mkdir()
            splunk_home = tmp_path / "splunk"
            (splunk_home / "bin").mkdir(parents=True)
            credentials_file = tmp_path / "credentials"
            password_file = tmp_path / "admin_password"
            credentials_file.write_text("", encoding="utf-8")
            password_file.write_text("changeme\n", encoding="utf-8")
            password_file.chmod(0o600)
            current_user = subprocess.check_output(["id", "-un"], text=True).strip()

            write_executable(
                bin_dir / "curl",
                """\
                #!/usr/bin/env python3
                import sys

                url = next((arg for arg in reversed(sys.argv[1:]) if arg.startswith(("http://", "https://"))), "")
                if url.endswith("/services/auth/login"):
                    sys.stdout.write("<response><sessionKey>test-session</sessionKey></response>")
                elif "/services/server/info" in url:
                    sys.stdout.write('{"entry":[{"name":"server-info","content":{"version":"10.6.0.5"}}]}')
                elif "/services/kvstore/status" in url:
                    sys.stdout.write('{"entry":[{"content":{"current":{"status":"ready","migrationStatus":"NotStarted"},"cohosted":{"status":"unknown","type":"Pdl"}}}]}')
                """,
            )
            write_executable(
                splunk_home / "bin" / "splunk",
                """\
                #!/usr/bin/env bash
                case "$1" in
                    status) echo "splunkd is running"; exit 0 ;;
                    version) echo "Splunk Enterprise 10.6.0.5"; exit 0 ;;
                    btool) exit 0 ;;
                    *) exit 0 ;;
                esac
                """,
            )

            env = os.environ.copy()
            env.update({
                "PATH": f"{bin_dir}:{env['PATH']}",
                "SPLUNK_CREDENTIALS_FILE": str(credentials_file),
            })
            result = self.run_script(
                "skills/splunk-enterprise-host-setup/scripts/validate.sh",
                "--execution", "local",
                "--host-bootstrap-role", "standalone-search-tier",
                "--splunk-home", str(splunk_home),
                "--service-user", current_user,
                "--admin-password-file", str(password_file),
                "--kvstore-ready-timeout-seconds", "1",
                env=env,
            )
            self.assertNotEqual(result.returncode, 0, msg=result.stdout + result.stderr)
            self.assertIn("KV Store did not become ready within 1s", result.stdout + result.stderr)
            self.assertIn("member=ready, cohosted=unknown", result.stdout + result.stderr)

    def test_host_bootstrap_validate_ssh_uses_target_loopback_for_rest(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_path = Path(tmpdir)
            bin_dir = tmp_path / "bin"
            bin_dir.mkdir()
            splunk_home = tmp_path / "splunk"
            (splunk_home / "bin").mkdir(parents=True)
            credentials_file = tmp_path / "credentials"
            password_file = tmp_path / "admin_password"
            known_hosts = tmp_path / "known_hosts"
            curl_log = tmp_path / "curl.log"
            ssh_args_log = tmp_path / "ssh_args.log"
            current_user = subprocess.check_output(["id", "-un"], text=True).strip()
            credentials_file.write_text("", encoding="utf-8")
            password_file.write_text("changeme\n", encoding="utf-8")
            password_file.chmod(0o600)
            known_hosts.write_text(
                "labhost ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAINSJyCDYXSJxp6bB9KeJSRtOlh4rPq8iaCWyiLC59I+b\n",
                encoding="utf-8",
            )
            known_hosts.chmod(0o600)

            write_executable(
                bin_dir / "ssh",
                """\
                #!/usr/bin/env python3
                import os
                import shlex
                import subprocess
                import sys
                from pathlib import Path

                with Path(os.environ["SSH_ARGS_LOG"]).open("a", encoding="utf-8") as handle:
                    handle.write(" ".join(sys.argv[1:]) + "\\n")
                remote_argv = shlex.split(sys.argv[-1])
                if len(remote_argv) >= 3 and remote_argv[0:2] == ["bash", "-lc"]:
                    remote_command = remote_argv[2]
                else:
                    raise SystemExit("unexpected mocked SSH command")
                result = subprocess.run(
                    remote_command,
                    shell=True,
                    input=sys.stdin.buffer.read(),
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    check=False,
                )
                sys.stdout.buffer.write(result.stdout)
                sys.stderr.buffer.write(result.stderr)
                raise SystemExit(result.returncode)
                """,
            )
            write_executable(
                bin_dir / "curl",
                """\
                #!/usr/bin/env python3
                import os
                import sys
                from pathlib import Path

                url = next((arg for arg in reversed(sys.argv[1:]) if arg.startswith(("http://", "https://"))), "")
                request_input = sys.stdin.read()
                with Path(os.environ["CURL_LOG"]).open("a", encoding="utf-8") as handle:
                    handle.write(url + "\\n")
                if url.endswith("/services/auth/login"):
                    if "username=admin" not in request_input or "password=changeme" not in request_input:
                        raise SystemExit("password form was not streamed over stdin")
                    sys.stdout.write("<response><sessionKey>ssh-test-session</sessionKey></response>")
                elif "/services/server/info" in url:
                    if "Authorization: Splunk ssh-test-session" not in request_input:
                        raise SystemExit("session key was not streamed over stdin")
                    sys.stdout.write('{"entry":[{"name":"server-info","content":{"version":"10.6.0.5"}}]}')
                elif "/services/kvstore/status" in url:
                    if "Authorization: Splunk ssh-test-session" not in request_input:
                        raise SystemExit("session key was not streamed over stdin")
                    sys.stdout.write('{"entry":[{"content":{"current":{"status":"ready","migrationStatus":"NotStarted"},"cohosted":{"status":"ready","type":"Pdl"}}}]}')
                """,
            )
            write_executable(
                splunk_home / "bin" / "splunk",
                """\
                #!/usr/bin/env bash
                case "$1" in
                    status) echo "splunkd is running"; exit 0 ;;
                    version) echo "Splunk Enterprise 10.6.0.5"; exit 0 ;;
                    btool) exit 0 ;;
                    *) exit 0 ;;
                esac
                """,
            )

            env = os.environ.copy()
            env.update({
                "PATH": f"{bin_dir}:{env['PATH']}",
                "SPLUNK_CREDENTIALS_FILE": str(credentials_file),
                "SPLUNK_SSH_HOST": "labhost",
                "SPLUNK_SSH_USER": current_user,
                "SPLUNK_SSH_AUTH_METHOD": "key",
                "SPLUNK_SSH_KNOWN_HOSTS_FILE": str(known_hosts),
                "SPLUNK_REMOTE_SUDO": "true",
                "CURL_LOG": str(curl_log),
                "SSH_ARGS_LOG": str(ssh_args_log),
            })
            for key in ("SPLUNK_HOST", "SPLUNK_URI", "SPLUNK_SEARCH_API_URI", "SPLUNK_SSH_PASS", "SPLUNK_USER", "SPLUNK_PASS"):
                env.pop(key, None)
            result = self.run_script(
                "skills/splunk-enterprise-host-setup/scripts/validate.sh",
                "--execution", "ssh",
                "--host-bootstrap-role", "standalone-search-tier",
                "--splunk-home", str(splunk_home),
                "--service-user", current_user,
                "--mgmt-port", "28089",
                "--admin-password-file", str(password_file),
                env=env,
            )
            self.assertEqual(result.returncode, 0, msg=result.stdout + result.stderr)
            self.assertIn("OK: REST authentication succeeded", result.stdout)
            self.assertIn("OK: KV Store is ready", result.stdout)
            self.assertIn("https://127.0.0.1:28089/services/server/info?output_mode=json", curl_log.read_text(encoding="utf-8"))
            self.assertIn("https://127.0.0.1:28089/services/kvstore/status?output_mode=json", curl_log.read_text(encoding="utf-8"))
            self.assertNotIn("changeme", ssh_args_log.read_text(encoding="utf-8"))


    def test_host_bootstrap_validate_heavy_forwarder_accepts_server_list_without_mode_flag(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_path = Path(tmpdir)
            bin_dir = tmp_path / "bin"
            bin_dir.mkdir()
            splunk_home = tmp_path / "splunk"
            (splunk_home / "bin").mkdir(parents=True)
            curl_log = tmp_path / "curl.log"
            credentials_file = tmp_path / "credentials"
            password_file = tmp_path / "admin_password"
            current_user = subprocess.check_output(["id", "-un"], text=True).strip()

            credentials_file.write_text("", encoding="utf-8")
            password_file.write_text("changeme\n", encoding="utf-8")
            password_file.chmod(0o600)

            write_executable(
                bin_dir / "curl",
                """\
                #!/usr/bin/env python3
                import os
                import sys
                from pathlib import Path

                url = ""
                for arg in reversed(sys.argv[1:]):
                    if arg.startswith("http://") or arg.startswith("https://"):
                        url = arg
                        break
                with Path(os.environ["CURL_LOG"]).open("a", encoding="utf-8") as handle:
                    handle.write(url + "\\n")
                if url.endswith("/services/auth/login"):
                    sys.stdout.write("<response><sessionKey>test-session</sessionKey></response>")
                elif "/services/server/info" in url:
                    sys.stdout.write('{"entry":[{"name":"server-info","content":{"version":"10.6.0.5"}}]}')
                elif "/services/kvstore/status" in url:
                    sys.stdout.write('{"entry":[{"content":{"current":{"status":"ready","migrationStatus":"NotStarted"},"cohosted":{"status":"ready","type":"Pdl"}}}]}')
                """,
            )
            write_executable(
                splunk_home / "bin" / "splunk",
                """\
                #!/usr/bin/env bash
                if [[ "$1" == "status" ]]; then
                    echo "splunkd is running"
                    exit 0
                fi
                if [[ "$1" == "version" ]]; then
                    echo "Splunk 10.0.0"
                    exit 0
                fi
                if [[ "$1" == "btool" && "$2" == "outputs" ]]; then
                    cat <<'EOF'
[tcpout]
defaultGroup = default-autolb-group
indexAndForward = false
[tcpout:default-autolb-group]
server = idx01.example.com:9997,idx02.example.com:9997
EOF
                    exit 0
                fi
                exit 0
                """,
            )

            env = os.environ.copy()
            env.update(
                {
                    "PATH": f"{bin_dir}:{env['PATH']}",
                    "CURL_LOG": str(curl_log),
                    "SPLUNK_CREDENTIALS_FILE": str(credentials_file),
                }
            )

            result = self.run_script(
                "skills/splunk-enterprise-host-setup/scripts/validate.sh",
                "--execution", "local",
                "--host-bootstrap-role", "heavy-forwarder",
                "--splunk-home", str(splunk_home),
                "--service-user", current_user,
                "--admin-password-file", str(password_file),
                env=env,
            )
            self.assertEqual(result.returncode, 0, msg=result.stdout + result.stderr)
            self.assertIn("outputs.conf uses a static server list", result.stdout)


    def test_host_bootstrap_setup_requires_current_shc_member_for_existing_cluster(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_path = Path(tmpdir)
            credentials_file = tmp_path / "credentials"
            credentials_file.write_text("", encoding="utf-8")
            env = os.environ.copy()
            env["SPLUNK_CREDENTIALS_FILE"] = str(credentials_file)

            result = self.run_script(
                "skills/splunk-enterprise-host-setup/scripts/setup.sh",
                "--phase", "cluster",
                "--execution", "local",
                "--deployment-mode", "clustered",
                "--host-bootstrap-role", "shc-member",
                env=env,
            )
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("--current-shc-member-uri", result.stdout + result.stderr)


    def test_host_bootstrap_setup_cluster_adds_shc_member_without_inline_auth(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_path = Path(tmpdir)
            splunk_home = tmp_path / "splunk"
            (splunk_home / "bin").mkdir(parents=True)
            credentials_file = tmp_path / "credentials"
            password_file = tmp_path / "admin_password"
            shc_secret_file = tmp_path / "shc_secret"
            idxc_secret_file = tmp_path / "idxc_secret"
            cmd_log = tmp_path / "splunk_args.log"
            stdin_log = tmp_path / "splunk_stdin.log"
            current_user = subprocess.check_output(["id", "-un"], text=True).strip()

            credentials_file.write_text("", encoding="utf-8")
            password_file.write_text("changeme\n", encoding="utf-8")
            shc_secret_file.write_text("shc-secret\n", encoding="utf-8")
            idxc_secret_file.write_text("idxc-secret\n", encoding="utf-8")
            password_file.chmod(0o600)
            shc_secret_file.chmod(0o600)
            idxc_secret_file.chmod(0o600)

            write_executable(
                splunk_home / "bin" / "splunk",
                """\
                #!/usr/bin/env python3
                import json
                import os
                import sys
                from pathlib import Path

                args = sys.argv[1:]
                if "version" in args:
                    sys.stdout.write("Splunk 10.4.1\\n")
                    sys.stdout.flush()
                if args and args[0] == "login":
                    sys.stdout.write("Username: ")
                    sys.stdout.flush()
                    entered_user = sys.stdin.readline()
                    sys.stdout.write("Password: ")
                    sys.stdout.flush()
                    entered_password = sys.stdin.readline()
                    cache = Path(sys.argv[0]).resolve().parents[1] / ".splunk"
                    cache.mkdir(mode=0o700, exist_ok=True)
                    token = cache / "authToken_local_8089"
                    token.write_text("synthetic-token\\n", encoding="utf-8")
                    token.chmod(0o600)
                    stdin_data = entered_user + entered_password
                else:
                    # The real CLI command does not consume a pipe. Keep the
                    # fixture non-blocking for version/status/authenticated calls.
                    stdin_data = ""
                with Path(os.environ["SPLUNK_CMD_LOG"]).open("a", encoding="utf-8") as handle:
                    handle.write(json.dumps(args) + "\\n")
                with Path(os.environ["SPLUNK_STDIN_LOG"]).open("a", encoding="utf-8") as handle:
                    handle.write(json.dumps({"args": args, "stdin": stdin_data}) + "\\n")
                if args and args[0] == "version":
                    sys.stdout.write("Splunk 10.4.1")
                elif args and args[0] == "status":
                    sys.stdout.write("splunkd is running")
                """,
            )

            env = os.environ.copy()
            env.update(
                {
                    "SPLUNK_CREDENTIALS_FILE": str(credentials_file),
                    "SPLUNK_LOCAL_SUDO": "false",
                    "SPLUNK_CMD_LOG": str(cmd_log),
                    "SPLUNK_STDIN_LOG": str(stdin_log),
                }
            )

            result = self.run_script(
                "skills/splunk-enterprise-host-setup/scripts/setup.sh",
                "--phase", "cluster",
                "--execution", "local",
                "--deployment-mode", "clustered",
                "--host-bootstrap-role", "shc-member",
                "--splunk-home", str(splunk_home),
                "--service-user", current_user,
                "--admin-password-file", str(password_file),
                "--shc-secret-file", str(shc_secret_file),
                "--idxc-secret-file", str(idxc_secret_file),
                "--deployer-uri", "https://deployer.example.com:8089",
                "--cluster-manager-uri", "https://cm.example.com:8089",
                "--current-shc-member-uri", "https://sh1.example.com:8089",
                "--advertise-host", "sh2.example.com",
                env=env,
            )
            self.assertEqual(
                result.returncode,
                0,
                msg=result.stdout + result.stderr +
                ("\nmock commands:\n" + cmd_log.read_text() if cmd_log.exists() else ""),
            )

            server_conf = splunk_home / "etc" / "system" / "local" / "server.conf"
            self.assertTrue(server_conf.exists())
            server_conf_text = server_conf.read_text(encoding="utf-8")
            self.assertIn("mgmt_uri = https://sh2.example.com:8089", server_conf_text)
            self.assertIn("conf_deploy_fetch_url = https://deployer.example.com:8089", server_conf_text)
            self.assertIn("pass4SymmKey = shc-secret", server_conf_text)
            self.assertIn("manager_uri = https://cm.example.com:8089", server_conf_text)
            self.assertIn("pass4SymmKey = idxc-secret", server_conf_text)

            command_lines = cmd_log.read_text(encoding="utf-8").splitlines()
            self.assertTrue(
                any("add" in line and "shcluster-member" in line for line in command_lines),
                msg=f"Expected add shcluster-member command, got: {command_lines}",
            )
            self.assertTrue(
                all("-auth" not in line and "-secret" not in line and "shc-secret" not in line and "idxc-secret" not in line for line in command_lines),
                msg=f"Did not expect inline auth or secret arguments, got: {command_lines}",
            )

            stdin_lines = stdin_log.read_text(encoding="utf-8")
            self.assertIn("admin\\nchangeme", stdin_lines)
            self.assertTrue(any("current_member_uri" in line for line in command_lines))


    def test_host_bootstrap_setup_rejects_deb_auto_with_custom_home(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_path = Path(tmpdir)
            credentials_file = tmp_path / "credentials"
            package_file = tmp_path / "splunk-10.0.0-linux-amd64.deb"
            password_file = tmp_path / "admin_password"

            credentials_file.write_text("", encoding="utf-8")
            package_file.write_text("deb-package-placeholder", encoding="utf-8")
            password_file.write_text("changeme\n", encoding="utf-8")
            password_file.chmod(0o600)

            env = os.environ.copy()
            env["SPLUNK_CREDENTIALS_FILE"] = str(credentials_file)

            result = self.run_script(
                "skills/splunk-enterprise-host-setup/scripts/setup.sh",
                "--phase", "install",
                "--execution", "local",
                "--host-bootstrap-role", "standalone-search-tier",
                "--source", "local",
                "--file", str(package_file),
                "--package-type", "auto",
                "--splunk-home", str(tmp_path / "custom-splunk"),
                "--admin-password-file", str(password_file),
                env=env,
            )
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("DEB installs only support /opt/splunk", result.stdout + result.stderr)


    def test_host_bootstrap_setup_rejects_existing_non_splunk_custom_tgz_target(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_path = Path(tmpdir)
            credentials_file = tmp_path / "credentials"
            package_file = tmp_path / "splunk-10.0.0-linux-x86_64.tgz"
            password_file = tmp_path / "admin_password"
            target_home = tmp_path / "existing-target"

            credentials_file.write_text("", encoding="utf-8")
            package_file.write_text("tgz-package-placeholder", encoding="utf-8")
            password_file.write_text("changeme\n", encoding="utf-8")
            password_file.chmod(0o600)
            target_home.mkdir()

            env = os.environ.copy()
            env["SPLUNK_CREDENTIALS_FILE"] = str(credentials_file)

            result = self.run_script(
                "skills/splunk-enterprise-host-setup/scripts/setup.sh",
                "--phase", "install",
                "--execution", "local",
                "--host-bootstrap-role", "standalone-search-tier",
                "--source", "local",
                "--file", str(package_file),
                "--package-type", "auto",
                "--splunk-home", str(target_home),
                "--admin-password-file", str(password_file),
                env=env,
            )
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("already exists but is not a Splunk install", result.stdout + result.stderr)


    def test_host_bootstrap_remote_staging_uses_user_tmp_before_privileged_tmpdir(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_path = Path(tmpdir)
            local_file = tmp_path / "pkg.tgz"
            local_file.write_text("package", encoding="utf-8")
            bin_dir = tmp_path / "bin"
            bin_dir.mkdir()
            cmd_log = tmp_path / "cmd.log"
            sshpass_log = tmp_path / "sshpass.log"

            write_executable(
                bin_dir / "sshpass",
                """\
                #!/usr/bin/env bash
                printf '%s\n' "$*" >> "${SSHPASS_LOG}"
                exit 0
                """,
            )

            helper_script = textwrap.dedent(
                f"""\
                source "{REPO_ROOT / 'skills/shared/lib/host_bootstrap_helpers.sh'}"
                load_splunk_ssh_credentials() {{ :; }}
                hbs_run_target_cmd() {{
                    printf '%s\\n' "$2" >> "{cmd_log}"
                    return 0
                }}
                export SPLUNK_SSH_USER="bootstrap"
                export SPLUNK_SSH_HOST="hf.example.com"
                export SPLUNK_SSH_PORT="22"
                export SPLUNK_SSH_PASS="secret"
                export SPLUNK_SSH_ALLOW_TOFU="true"
                export SPLUNK_REMOTE_TMPDIR="/var/tmp/splunk"
                result="$(hbs_stage_file_for_execution ssh "{local_file}" "pkg.tgz")"
                printf '%s\\n' "$result"
                """
            )

            env = os.environ.copy()
            env.update(
                {
                    "PATH": f"{bin_dir}:{env['PATH']}",
                    "SSHPASS_LOG": str(sshpass_log),
                }
            )

            result = subprocess.run(
                ["bash", "-c", helper_script],
                cwd=REPO_ROOT,
                env=env,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(result.returncode, 0, msg=result.stdout + result.stderr)
            self.assertEqual(result.stdout.strip(), "/var/tmp/splunk/pkg.tgz")

            sshpass_text = sshpass_log.read_text(encoding="utf-8")
            self.assertIn("scp", sshpass_text)
            self.assertIn("/tmp/pkg.tgz.stage.", sshpass_text)
            self.assertNotIn("hf.example.com:/var/tmp/splunk/pkg.tgz", sshpass_text)

            cmd_text = cmd_log.read_text(encoding="utf-8")
            self.assertIn("mkdir -p /var/tmp/splunk", cmd_text)
            self.assertIn("install -m 600 /tmp/pkg.tgz.stage.", cmd_text)
            self.assertIn("/var/tmp/splunk/pkg.tgz", cmd_text)

    def test_host_bootstrap_remote_staging_supports_ssh_key_auth(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_path = Path(tmpdir)
            local_file = tmp_path / "pkg.tgz"
            local_file.write_text("package", encoding="utf-8")
            bin_dir = tmp_path / "bin"
            bin_dir.mkdir()
            ssh_log = tmp_path / "ssh.log"
            scp_log = tmp_path / "scp.log"

            write_executable(
                bin_dir / "ssh",
                """\
                #!/usr/bin/env bash
                printf '%s\\n' "$*" >> "${SSH_LOG}"
                exit 0
                """,
            )
            write_executable(
                bin_dir / "scp",
                """\
                #!/usr/bin/env bash
                printf '%s\\n' "$*" >> "${SCP_LOG}"
                exit 0
                """,
            )

            helper_script = textwrap.dedent(
                f"""\
                source "{REPO_ROOT / 'skills/shared/lib/host_bootstrap_helpers.sh'}"
                load_splunk_ssh_credentials() {{ :; }}
                hbs_run_target_cmd() {{ return 0; }}
                export SPLUNK_SSH_USER="bootstrap"
                export SPLUNK_SSH_HOST="hf.example.com"
                export SPLUNK_SSH_PORT="22"
                export SPLUNK_SSH_AUTH_METHOD="key"
                export SPLUNK_SSH_ALLOW_TOFU="true"
                export SPLUNK_REMOTE_TMPDIR="/var/tmp/splunk"
                hbs_stage_file_for_execution ssh "{local_file}" "pkg.tgz"
                """
            )

            env = os.environ.copy()
            env.update(
                {
                    "PATH": f"{bin_dir}:{env['PATH']}",
                    "SSH_LOG": str(ssh_log),
                    "SCP_LOG": str(scp_log),
                }
            )
            result = subprocess.run(
                ["bash", "-c", helper_script],
                cwd=REPO_ROOT,
                env=env,
                capture_output=True,
                text=True,
                check=False,
            )

            self.assertEqual(result.returncode, 0, msg=result.stdout + result.stderr)
            scp_text = scp_log.read_text(encoding="utf-8")
            self.assertIn("BatchMode=yes", scp_text)
            self.assertIn("PreferredAuthentications=publickey", scp_text)
            self.assertNotIn("PubkeyAuthentication=no", scp_text)
            self.assertFalse(ssh_log.exists())

    def test_splunk_ssh_credentials_accept_key_auth_without_password(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            credentials_file = Path(tmpdir) / "credentials"
            credentials_file.write_text(
                "SPLUNK_HOST=hf.example.com\n"
                "SPLUNK_SSH_HOST=hf.example.com\n"
                "SPLUNK_SSH_PORT=22\n"
                "SPLUNK_SSH_USER=bootstrap\n"
                "SPLUNK_SSH_AUTH_METHOD=key\n",
                encoding="utf-8",
            )
            helper_script = textwrap.dedent(
                f"""\
                source "{REPO_ROOT / 'skills/shared/lib/credential_helpers.sh'}"
                load_splunk_ssh_credentials
                printf '%s|%s|%s' "${{SPLUNK_SSH_AUTH_METHOD}}" "${{SPLUNK_SSH_USER}}" "${{SPLUNK_SSH_PASS:-}}"
                """
            )
            env = os.environ.copy()
            env["SPLUNK_CREDENTIALS_FILE"] = str(credentials_file)
            env.pop("SPLUNK_SSH_PASS", None)

            result = subprocess.run(
                ["bash", "-c", helper_script],
                cwd=REPO_ROOT,
                env=env,
                capture_output=True,
                text=True,
                check=False,
            )

            self.assertEqual(result.returncode, 0, msg=result.stdout + result.stderr)
            self.assertEqual(result.stdout, "key|bootstrap|")


    def test_host_bootstrap_remote_staging_reports_noninteractive_sudo_requirement(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_path = Path(tmpdir)
            local_file = tmp_path / "pkg.tgz"
            local_file.write_text("package", encoding="utf-8")
            bin_dir = tmp_path / "bin"
            remote_root = tmp_path / "remote-root"
            bin_dir.mkdir()

            write_remote_shell_mocks(bin_dir)
            write_executable(
                bin_dir / "sshpass",
                """\
                #!/usr/bin/env bash
                shift 2
                if [[ "${1:-}" == "scp" ]]; then
                    exit 0
                fi
                if [[ "${1:-}" == "ssh" ]]; then
                    shift
                    exec "$(dirname "$0")/ssh" "$@"
                fi
                exec "$@"
                """,
            )

            helper_script = textwrap.dedent(
                f"""\
                source "{REPO_ROOT / 'skills/shared/lib/host_bootstrap_helpers.sh'}"
                load_splunk_ssh_credentials() {{ :; }}
                export SPLUNK_SSH_USER="bootstrap"
                export SPLUNK_SSH_HOST="hf.example.com"
                export SPLUNK_SSH_PORT="22"
                export SPLUNK_SSH_PASS="secret"
                export SPLUNK_SSH_ALLOW_TOFU="true"
                export REMOTE_ROOT="{remote_root}"
                hbs_stage_file_for_execution ssh "{local_file}" "pkg.tgz"
                """
            )

            env = os.environ.copy()
            env.update(
                {
                    "PATH": f"{bin_dir}:{env['PATH']}",
                    "REMOTE_ROOT": str(remote_root),
                    "REMOTE_SUDO_MODE": "require_stdin",
                }
            )

            result = subprocess.run(
                ["bash", "-lc", helper_script],
                cwd=REPO_ROOT,
                env=env,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("either use the -S option", result.stdout + result.stderr)


    def test_host_bootstrap_install_preserves_local_package_and_cleans_user_seed_artifacts(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_path = Path(tmpdir)
            bin_dir = tmp_path / "bin"
            bin_dir.mkdir()
            current_user = subprocess.check_output(["id", "-un"], text=True).strip()
            credentials_file = tmp_path / "credentials"
            password_file = tmp_path / "admin_password"
            package_file = tmp_path / "splunk-10.0.0-linux-x86_64.tgz"
            splunk_home = tmp_path / "installed-splunk"
            package_root = tmp_path / "package-root" / "splunk"
            (package_root / "bin").mkdir(parents=True)
            jemalloc_dir = package_root / "opt" / "jemalloc-4k-nostats" / "lib"
            jemalloc_dir.mkdir(parents=True)
            (package_root / "lib").mkdir()
            (jemalloc_dir / "libjemalloc.so").write_text("jemalloc", encoding="utf-8")
            (package_root / "lib" / "libjemalloc.so").symlink_to(
                "../opt/jemalloc-4k-nostats/lib/libjemalloc.so"
            )

            credentials_file.write_text("", encoding="utf-8")
            password_file.write_text("changeme\n", encoding="utf-8")
            password_file.chmod(0o600)

            write_executable(
                bin_dir / "sudo",
                """\
                #!/usr/bin/env bash
                exec "$@"
                """,
            )
            write_executable(
                bin_dir / "chown",
                """\
                #!/usr/bin/env bash
                exit 0
                """,
            )
            write_executable(
                bin_dir / "ss",
                """\
                #!/usr/bin/env bash
                exit 0
                """,
            )
            write_executable(
                package_root / "bin" / "splunk",
                """\
                #!/usr/bin/env bash
                case "$1" in
                    start)
                        splunk_home="$(cd "$(dirname "$0")/.." && pwd)"
                        test -s "$splunk_home/etc/system/local/user-seed.conf" || exit 8
                        mkdir -p "$splunk_home/etc"
                        printf 'initial-admin-record\\n' > "$splunk_home/etc/passwd"
                        echo "started"
                        exit 0
                        ;;
                    restart) echo "started"; exit 0 ;;
                    status) echo "splunkd is running"; exit 0 ;;
                    version) echo "Splunk 10.0.0"; exit 0 ;;
                    enable) echo "Authentication needed, run splunk login" >&2; exit 9 ;;
                    *) exit 0 ;;
                esac
                """,
            )

            with tarfile.open(package_file, "w:gz") as archive:
                archive.add(package_root, arcname="splunk")

            env = os.environ.copy()
            env.update(
                {
                    "PATH": f"{bin_dir}:{env['PATH']}",
                    "SPLUNK_CREDENTIALS_FILE": str(credentials_file),
                    "SPLUNK_LOCAL_SUDO": "false",
                }
            )

            install_args = (
                "--phase", "install",
                "--execution", "local",
                "--host-bootstrap-role", "standalone-search-tier",
                "--source", "local",
                "--file", str(package_file),
                "--splunk-home", str(splunk_home),
                "--service-user", current_user,
                "--mgmt-port", "28189",
                "--web-port", "28000",
                "--appserver-port", "28065",
                "--kvstore-port", "28191",
                "--ipc-broker-port", "28194",
                "--admin-password-file", str(password_file),
                "--no-boot-start",
            )

            first_result = self.run_script(
                "skills/splunk-enterprise-host-setup/scripts/setup.sh",
                "--phase", "all", *install_args[2:],
                env=env,
            )
            self.assertEqual(first_result.returncode, 0, msg=first_result.stdout + first_result.stderr)
            self.assertIn("Verified the initial admin seed is present", first_result.stdout)
            self.assertIn("Verified Splunk created its initial local account database", first_result.stdout)
            self.assertIn("Splunk Web was configured before the first start", first_result.stdout)
            self.assertTrue(package_file.exists(), msg="Local package should not be deleted after install")
            self.assertTrue((splunk_home / "etc/passwd").is_file())
            self.assertTrue((splunk_home / "lib/libjemalloc.so").is_symlink())
            self.assertFalse((splunk_home / "etc/system/local/user-seed.conf").exists())
            self.assertEqual(list((splunk_home / "etc/system/local").glob("user-seed.conf.bak.*")), [])
            system_local = splunk_home / "etc/system/local"
            server_conf = (system_local / "server.conf").read_text(encoding="utf-8")
            web_conf = (system_local / "web.conf").read_text(encoding="utf-8")
            self.assertIn("[kvstore]\nport = 28191", server_conf)
            self.assertIn("[ipc_broker]\nport = 28194", server_conf)
            self.assertNotIn("postgres:postgres:address", server_conf)
            self.assertNotIn("nascent:etcd_peer:address", server_conf)
            self.assertIn("mgmtHostPort = 0.0.0.0:28189", web_conf)
            self.assertIn("httpport = 28000", web_conf)
            self.assertIn("appServerPorts = 28065", web_conf)
            self.assertIn("startwebserver = 1", web_conf)

            stale_backup = splunk_home / "etc/system/local/user-seed.conf.bak.stale"
            stale_backup.parent.mkdir(parents=True, exist_ok=True)
            stale_backup.write_text("stale", encoding="utf-8")
            package_file.write_text("not-a-tarball\n", encoding="utf-8")

            second_result = self.run_script(
                "skills/splunk-enterprise-host-setup/scripts/setup.sh",
                *install_args,
                env=env,
            )
            self.assertEqual(second_result.returncode, 0, msg=second_result.stdout + second_result.stderr)
            self.assertTrue(package_file.exists(), msg="Local package should remain after repeated install runs")
            self.assertIn("already matches the requested package", second_result.stdout)
            self.assertFalse(stale_backup.exists(), msg="Repeated same-version install should clean stale user-seed backups")

    def test_host_bootstrap_rejects_duplicate_isolated_service_ports(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            credentials_file = Path(tmpdir) / "credentials"
            credentials_file.write_text("", encoding="utf-8")
            env = os.environ.copy()
            env["SPLUNK_CREDENTIALS_FILE"] = str(credentials_file)

            result = self.run_script(
                "skills/splunk-enterprise-host-setup/scripts/setup.sh",
                "--phase", "install",
                "--execution", "local",
                "--host-bootstrap-role", "standalone-search-tier",
                "--mgmt-port", "28000",
                "--web-port", "28000",
                "--appserver-port", "28065",
                "--kvstore-port", "28191",
                "--ipc-broker-port", "28194",
                env=env,
            )

            self.assertNotEqual(result.returncode, 0)
            self.assertIn("must be distinct", result.stdout + result.stderr)

    def test_host_bootstrap_rejects_duplicate_sidecar_ports(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            package_file = Path(tmpdir) / "splunk-10.6.0.5-linux-x86_64.tgz"
            package_file.write_bytes(b"")
            credentials_file = Path(tmpdir) / "credentials"
            credentials_file.write_text("", encoding="utf-8")
            env = os.environ.copy()
            env["SPLUNK_CREDENTIALS_FILE"] = str(credentials_file)

            result = self.run_script(
                "skills/splunk-enterprise-host-setup/scripts/setup.sh",
                "--phase", "install",
                "--execution", "local",
                "--host-bootstrap-role", "standalone-search-tier",
                "--source", "local",
                "--file", str(package_file),
                "--postgres-port", "8191",
                env=env,
            )

            self.assertNotEqual(result.returncode, 0)
            self.assertIn("must be distinct", result.stdout + result.stderr)

    def test_host_bootstrap_rejects_privileged_sidecar_ports(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            package_file = Path(tmpdir) / "splunk-10.6.0.5-linux-x86_64.tgz"
            package_file.write_bytes(b"")
            credentials_file = Path(tmpdir) / "credentials"
            credentials_file.write_text("", encoding="utf-8")
            env = os.environ.copy()
            env["SPLUNK_CREDENTIALS_FILE"] = str(credentials_file)

            result = self.run_script(
                "skills/splunk-enterprise-host-setup/scripts/setup.sh",
                "--phase", "install",
                "--execution", "local",
                "--host-bootstrap-role", "standalone-search-tier",
                "--source", "local",
                "--file", str(package_file),
                "--postgres-port", "1023",
                env=env,
            )

            self.assertNotEqual(result.returncode, 0)
            self.assertIn("must be from 1024 through 65535", result.stdout + result.stderr)

    def test_host_bootstrap_install_rejects_unsafe_tgz_members(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_path = Path(tmpdir)
            current_user = subprocess.check_output(["id", "-un"], text=True).strip()
            credentials_file = tmp_path / "credentials"
            password_file = tmp_path / "admin_password"
            package_file = tmp_path / "splunk-10.0.0-linux-x86_64.tgz"
            splunk_home = tmp_path / "installed-splunk"
            escape_path = tmp_path / "escaped.txt"

            credentials_file.write_text("", encoding="utf-8")
            password_file.write_text("changeme\n", encoding="utf-8")
            password_file.chmod(0o600)
            with tarfile.open(package_file, "w:gz") as archive:
                data = b"escape"
                info = tarfile.TarInfo("../escaped.txt")
                info.size = len(data)
                archive.addfile(info, io.BytesIO(data))

            env = os.environ.copy()
            env.update(
                {
                    "SPLUNK_CREDENTIALS_FILE": str(credentials_file),
                    "SPLUNK_LOCAL_SUDO": "false",
                }
            )

            result = self.run_script(
                "skills/splunk-enterprise-host-setup/scripts/setup.sh",
                "--phase", "install",
                "--execution", "local",
                "--host-bootstrap-role", "standalone-search-tier",
                "--source", "local",
                "--file", str(package_file),
                "--splunk-home", str(splunk_home),
                "--service-user", current_user,
                "--admin-password-file", str(password_file),
                "--no-boot-start",
                env=env,
            )

            self.assertNotEqual(result.returncode, 0)
            self.assertIn("Unsafe package archive member", result.stdout + result.stderr)
            self.assertFalse(escape_path.exists())

    def test_host_bootstrap_install_rejects_escaping_tgz_symlinks(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_path = Path(tmpdir)
            bin_dir = tmp_path / "bin"
            bin_dir.mkdir()
            current_user = subprocess.check_output(["id", "-un"], text=True).strip()
            credentials_file = tmp_path / "credentials"
            password_file = tmp_path / "admin_password"
            package_file = tmp_path / "splunk-10.0.0-linux-x86_64.tgz"
            splunk_home = tmp_path / "installed-splunk"

            credentials_file.write_text("", encoding="utf-8")
            password_file.write_text("changeme\n", encoding="utf-8")
            password_file.chmod(0o600)
            write_executable(bin_dir / "ss", "#!/usr/bin/env bash\nexit 0\n")
            with tarfile.open(package_file, "w:gz") as archive:
                link = tarfile.TarInfo("splunk/lib/libescape.so")
                link.type = tarfile.SYMTYPE
                link.linkname = "../../../../../../etc/passwd"
                archive.addfile(link)

            env = os.environ.copy()
            env.update(
                {
                    "PATH": f"{bin_dir}:{env['PATH']}",
                    "SPLUNK_CREDENTIALS_FILE": str(credentials_file),
                    "SPLUNK_LOCAL_SUDO": "false",
                }
            )
            result = self.run_script(
                "skills/splunk-enterprise-host-setup/scripts/setup.sh",
                "--phase", "install",
                "--execution", "local",
                "--host-bootstrap-role", "standalone-search-tier",
                "--source", "local",
                "--file", str(package_file),
                "--splunk-home", str(splunk_home),
                "--service-user", current_user,
                "--mgmt-port", "28189",
                "--web-port", "28000",
                "--appserver-port", "28065",
                "--kvstore-port", "28191",
                "--ipc-broker-port", "28194",
                "--admin-password-file", str(password_file),
                "--no-boot-start",
                env=env,
            )

            self.assertNotEqual(result.returncode, 0)
            self.assertIn("Unsafe package archive member", result.stdout + result.stderr)
            self.assertFalse(splunk_home.exists())


    def test_host_bootstrap_install_upgrades_tgz_without_admin_password_and_preserves_local_files(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_path = Path(tmpdir)
            current_user = subprocess.check_output(["id", "-un"], text=True).strip()
            credentials_file = tmp_path / "credentials"
            package_file = tmp_path / "splunk-10.4.1-linux-x86_64.tgz"
            splunk_home = tmp_path / "installed-splunk"
            package_root = tmp_path / "package-root" / "splunk"
            cmd_log = tmp_path / "splunk.log"

            credentials_file.write_text("", encoding="utf-8")
            (splunk_home / "bin").mkdir(parents=True)
            (splunk_home / "etc/test").mkdir(parents=True)
            (package_root / "bin").mkdir(parents=True)
            (package_root / "etc/test").mkdir(parents=True)

            (splunk_home / "etc/test/default.txt").write_text("old-default\n", encoding="utf-8")
            (splunk_home / "etc/test/local-only.conf").write_text("keep-me\n", encoding="utf-8")
            (package_root / "etc/test/default.txt").write_text("new-default\n", encoding="utf-8")

            write_executable(
                splunk_home / "bin" / "splunk",
                """\
                #!/usr/bin/env python3
                import os
                import sys
                from pathlib import Path

                command = sys.argv[1] if len(sys.argv) > 1 else ""
                with Path(os.environ["SPLUNK_CMD_LOG"]).open("a", encoding="utf-8") as handle:
                    handle.write(f"old:{command}\\n")
                if command == "version":
                    sys.stdout.write("Splunk 10.0.0")
                elif command == "status":
                    sys.stdout.write("splunkd is running")
                elif command in {"stop", "start", "restart"}:
                    sys.stdout.write(command)
                raise SystemExit(0)
                """,
            )
            write_executable(
                package_root / "bin" / "splunk",
                """\
                #!/usr/bin/env python3
                import os
                import sys
                from pathlib import Path

                command = sys.argv[1] if len(sys.argv) > 1 else ""
                with Path(os.environ["SPLUNK_CMD_LOG"]).open("a", encoding="utf-8") as handle:
                    handle.write(f"new:{command}\\n")
                if command == "version":
                    sys.stdout.write("Splunk 10.4.1")
                elif command == "status":
                    sys.stdout.write("splunkd is running")
                elif command in {"stop", "start", "restart"}:
                    sys.stdout.write(command)
                raise SystemExit(0)
                """,
            )

            with tarfile.open(package_file, "w:gz") as archive:
                archive.add(package_root, arcname="splunk")

            env = os.environ.copy()
            env.update(
                {
                    "SPLUNK_CREDENTIALS_FILE": str(credentials_file),
                    "SPLUNK_LOCAL_SUDO": "false",
                    "SPLUNK_CMD_LOG": str(cmd_log),
                }
            )

            result = self.run_script(
                "skills/splunk-enterprise-host-setup/scripts/setup.sh",
                "--phase", "install",
                "--execution", "local",
                "--host-bootstrap-role", "standalone-search-tier",
                "--source", "local",
                "--file", str(package_file),
                "--splunk-home", str(splunk_home),
                "--service-user", current_user,
                "--no-boot-start",
                env=env,
            )
            self.assertEqual(result.returncode, 0, msg=result.stdout + result.stderr)
            self.assertIn("Upgrading Splunk from 10.0.0 to 10.4.1", result.stdout)
            self.assertEqual((splunk_home / "etc/test/default.txt").read_text(encoding="utf-8"), "new-default\n")
            self.assertEqual((splunk_home / "etc/test/local-only.conf").read_text(encoding="utf-8"), "keep-me\n")

            commands = cmd_log.read_text(encoding="utf-8").splitlines()
            self.assertIn("old:version", commands)
            self.assertIn("old:stop", commands)
            self.assertIn("new:start", commands)
            self.assertLess(commands.index("old:stop"), commands.index("new:start"))


    def test_host_bootstrap_install_warns_that_clustered_upgrades_are_per_host_only(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_path = Path(tmpdir)
            current_user = subprocess.check_output(["id", "-un"], text=True).strip()
            credentials_file = tmp_path / "credentials"
            package_file = tmp_path / "splunk-10.4.1-linux-x86_64.tgz"
            splunk_home = tmp_path / "cluster-manager"
            package_root = tmp_path / "package-root" / "splunk"

            credentials_file.write_text("", encoding="utf-8")
            (splunk_home / "bin").mkdir(parents=True)
            (package_root / "bin").mkdir(parents=True)

            write_executable(
                splunk_home / "bin" / "splunk",
                """\
                #!/usr/bin/env bash
                case "$1" in
                    version) echo "Splunk 10.0.0"; exit 0 ;;
                    status) echo "splunkd is running"; exit 0 ;;
                    stop|start|restart) echo "$1"; exit 0 ;;
                    *) exit 0 ;;
                esac
                """,
            )
            write_executable(
                package_root / "bin" / "splunk",
                """\
                #!/usr/bin/env bash
                case "$1" in
                    version) echo "Splunk 10.4.1"; exit 0 ;;
                    status) echo "splunkd is running"; exit 0 ;;
                    stop|start|restart) echo "$1"; exit 0 ;;
                    *) exit 0 ;;
                esac
                """,
            )

            with tarfile.open(package_file, "w:gz") as archive:
                archive.add(package_root, arcname="splunk")

            env = os.environ.copy()
            env.update(
                {
                    "SPLUNK_CREDENTIALS_FILE": str(credentials_file),
                    "SPLUNK_LOCAL_SUDO": "false",
                }
            )

            result = self.run_script(
                "skills/splunk-enterprise-host-setup/scripts/setup.sh",
                "--phase", "install",
                "--execution", "local",
                "--host-bootstrap-role", "cluster-manager",
                "--deployment-mode", "clustered",
                "--source", "local",
                "--file", str(package_file),
                "--splunk-home", str(splunk_home),
                "--service-user", current_user,
                "--no-boot-start",
                env=env,
            )
            self.assertEqual(result.returncode, 0, msg=result.stdout + result.stderr)
            self.assertIn("Clustered upgrades are per-host only", result.stdout)


    def test_host_bootstrap_install_upgrades_remote_rpm_without_admin_password(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_path = Path(tmpdir)
            bin_dir = tmp_path / "bin"
            remote_root = tmp_path / "remote-root"
            remote_home = remote_root / "opt/splunk"
            current_user = subprocess.check_output(["id", "-un"], text=True).strip()
            credentials_file = tmp_path / "credentials"
            admin_password_file = tmp_path / "admin-password"
            package_file = tmp_path / "splunk-10.4.1-linux-x86_64.rpm"
            cmd_log = tmp_path / "splunk.log"
            install_log = tmp_path / "rpm.log"
            new_splunk = tmp_path / "new-rpm-splunk"

            bin_dir.mkdir()
            (remote_home / "bin").mkdir(parents=True)
            credentials_file.write_text("", encoding="utf-8")
            admin_password_file.write_text("changeme", encoding="utf-8")
            package_file.write_text("rpm-package-placeholder", encoding="utf-8")

            write_remote_shell_mocks(bin_dir)
            write_executable(
                remote_home / "bin" / "splunk",
                """\
                #!/usr/bin/env python3
                import os
                import sys
                from pathlib import Path

                command = sys.argv[1] if len(sys.argv) > 1 else ""
                with Path(os.environ["SPLUNK_CMD_LOG"]).open("a", encoding="utf-8") as handle:
                    handle.write(f"old:{command}\\n")
                if command == "version":
                    sys.stdout.write("Splunk 10.0.0")
                elif command == "status":
                    sys.stdout.write("splunkd is running")
                elif command in {"stop", "start", "restart"}:
                    sys.stdout.write(command)
                raise SystemExit(0)
                """,
            )
            write_executable(
                new_splunk,
                """\
                #!/usr/bin/env python3
                import os
                import sys
                from pathlib import Path

                command = sys.argv[1] if len(sys.argv) > 1 else ""
                with Path(os.environ["SPLUNK_CMD_LOG"]).open("a", encoding="utf-8") as handle:
                    handle.write(f"new:{command}\\n")
                if command == "version":
                    sys.stdout.write("Splunk 10.4.1")
                elif command == "status":
                    sys.stdout.write("splunkd is running")
                elif command in {"stop", "start", "restart"}:
                    sys.stdout.write(command)
                raise SystemExit(0)
                """,
            )
            write_executable(
                bin_dir / "rpm",
                f"""\
                #!/usr/bin/env bash
                printf '%s\\n' "$*" >> "{install_log}"
                install -m 755 "{new_splunk}" "${{REMOTE_ROOT}}/opt/splunk/bin/splunk"
                """,
            )

            env = os.environ.copy()
            env.update(
                {
                    "PATH": f"{bin_dir}:{env['PATH']}",
                    "REMOTE_ROOT": str(remote_root),
                    "SPLUNK_CMD_LOG": str(cmd_log),
                    "SPLUNK_CREDENTIALS_FILE": str(credentials_file),
                    "SPLUNK_SSH_HOST": "idx01.example.com",
                    "SPLUNK_SSH_PORT": "22",
                    "SPLUNK_SSH_USER": current_user,
                    "SPLUNK_SSH_PASS": "ssh-password",
                    "SPLUNK_SSH_ALLOW_TOFU": "true",
                }
            )

            result = self.run_script(
                "skills/splunk-enterprise-host-setup/scripts/setup.sh",
                "--phase", "install",
                "--execution", "ssh",
                "--host-bootstrap-role", "standalone-search-tier",
                "--source", "local",
                "--file", str(package_file),
                "--package-type", "rpm",
                "--advertise-host", "idx01.example.com",
                "--service-user", current_user,
                "--admin-password-file", str(admin_password_file),
                "--no-boot-start",
                env=env,
            )
            self.assertEqual(result.returncode, 0, msg=result.stdout + result.stderr)
            self.assertIn("Upgrading Splunk from 10.0.0 to 10.4.1", result.stdout)
            self.assertIn("-Uvh", install_log.read_text(encoding="utf-8"))

            commands = cmd_log.read_text(encoding="utf-8").splitlines()
            self.assertIn("old:stop", commands)
            self.assertIn("new:start", commands)


    def test_host_bootstrap_install_upgrades_remote_deb_without_admin_password(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_path = Path(tmpdir)
            bin_dir = tmp_path / "bin"
            remote_root = tmp_path / "remote-root"
            remote_home = remote_root / "opt/splunk"
            current_user = subprocess.check_output(["id", "-un"], text=True).strip()
            credentials_file = tmp_path / "credentials"
            admin_password_file = tmp_path / "admin-password"
            package_file = tmp_path / "splunk-10.4.1-linux-amd64.deb"
            cmd_log = tmp_path / "splunk.log"
            install_log = tmp_path / "dpkg.log"
            new_splunk = tmp_path / "new-deb-splunk"

            bin_dir.mkdir()
            (remote_home / "bin").mkdir(parents=True)
            credentials_file.write_text("", encoding="utf-8")
            admin_password_file.write_text("changeme", encoding="utf-8")
            package_file.write_text("deb-package-placeholder", encoding="utf-8")

            write_remote_shell_mocks(bin_dir)
            write_executable(
                remote_home / "bin" / "splunk",
                """\
                #!/usr/bin/env python3
                import os
                import sys
                from pathlib import Path

                command = sys.argv[1] if len(sys.argv) > 1 else ""
                with Path(os.environ["SPLUNK_CMD_LOG"]).open("a", encoding="utf-8") as handle:
                    handle.write(f"old:{command}\\n")
                if command == "version":
                    sys.stdout.write("Splunk 10.0.0")
                elif command == "status":
                    sys.stdout.write("splunkd is running")
                elif command in {"stop", "start", "restart"}:
                    sys.stdout.write(command)
                raise SystemExit(0)
                """,
            )
            write_executable(
                new_splunk,
                """\
                #!/usr/bin/env python3
                import os
                import sys
                from pathlib import Path

                command = sys.argv[1] if len(sys.argv) > 1 else ""
                with Path(os.environ["SPLUNK_CMD_LOG"]).open("a", encoding="utf-8") as handle:
                    handle.write(f"new:{command}\\n")
                if command == "version":
                    sys.stdout.write("Splunk 10.4.1")
                elif command == "status":
                    sys.stdout.write("splunkd is running")
                elif command in {"stop", "start", "restart"}:
                    sys.stdout.write(command)
                raise SystemExit(0)
                """,
            )
            write_executable(
                bin_dir / "dpkg",
                f"""\
                #!/usr/bin/env bash
                printf '%s\\n' "$*" >> "{install_log}"
                install -m 755 "{new_splunk}" "${{REMOTE_ROOT}}/opt/splunk/bin/splunk"
                """,
            )

            env = os.environ.copy()
            env.update(
                {
                    "PATH": f"{bin_dir}:{env['PATH']}",
                    "REMOTE_ROOT": str(remote_root),
                    "SPLUNK_CMD_LOG": str(cmd_log),
                    "SPLUNK_CREDENTIALS_FILE": str(credentials_file),
                    "SPLUNK_SSH_HOST": "sh01.example.com",
                    "SPLUNK_SSH_PORT": "22",
                    "SPLUNK_SSH_USER": current_user,
                    "SPLUNK_SSH_PASS": "ssh-password",
                    "SPLUNK_SSH_ALLOW_TOFU": "true",
                }
            )

            result = self.run_script(
                "skills/splunk-enterprise-host-setup/scripts/setup.sh",
                "--phase", "install",
                "--execution", "ssh",
                "--host-bootstrap-role", "standalone-search-tier",
                "--source", "local",
                "--file", str(package_file),
                "--package-type", "deb",
                "--advertise-host", "sh01.example.com",
                "--service-user", current_user,
                "--admin-password-file", str(admin_password_file),
                "--no-boot-start",
                env=env,
            )
            self.assertEqual(result.returncode, 0, msg=result.stdout + result.stderr)
            self.assertIn("Upgrading Splunk from 10.0.0 to 10.4.1", result.stdout)
            self.assertIn("-i", install_log.read_text(encoding="utf-8"))

            commands = cmd_log.read_text(encoding="utf-8").splitlines()
            self.assertIn("old:stop", commands)
            self.assertIn("new:start", commands)


    def test_host_bootstrap_install_remote_deb_reports_noninteractive_sudo_requirement(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_path = Path(tmpdir)
            bin_dir = tmp_path / "bin"
            remote_root = tmp_path / "remote-root"
            remote_home = remote_root / "opt/splunk"
            current_user = subprocess.check_output(["id", "-un"], text=True).strip()
            credentials_file = tmp_path / "credentials"
            package_file = tmp_path / "splunk-10.4.1-linux-amd64.deb"

            bin_dir.mkdir()
            (remote_home / "bin").mkdir(parents=True)
            credentials_file.write_text("", encoding="utf-8")
            package_file.write_text("deb-package-placeholder", encoding="utf-8")

            write_remote_shell_mocks(bin_dir)
            write_executable(
                remote_home / "bin" / "splunk",
                """\
                #!/usr/bin/env bash
                case "$1" in
                    version) echo "Splunk 10.0.0"; exit 0 ;;
                    status) echo "splunkd is running"; exit 0 ;;
                    stop|start|restart) echo "$1"; exit 0 ;;
                    *) exit 0 ;;
                esac
                """,
            )

            env = os.environ.copy()
            env.update(
                {
                    "PATH": f"{bin_dir}:{env['PATH']}",
                    "REMOTE_ROOT": str(remote_root),
                    "REMOTE_SUDO_MODE": "require_stdin",
                    "SPLUNK_CREDENTIALS_FILE": str(credentials_file),
                    "SPLUNK_SSH_HOST": "sh01.example.com",
                    "SPLUNK_SSH_PORT": "22",
                    "SPLUNK_SSH_USER": current_user,
                    "SPLUNK_SSH_PASS": "ssh-password",
                    "SPLUNK_SSH_ALLOW_TOFU": "true",
                }
            )

            result = self.run_script(
                "skills/splunk-enterprise-host-setup/scripts/setup.sh",
                "--phase", "install",
                "--execution", "ssh",
                "--host-bootstrap-role", "standalone-search-tier",
                "--source", "local",
                "--file", str(package_file),
                "--package-type", "deb",
                "--advertise-host", "sh01.example.com",
                "--service-user", current_user,
                "--no-boot-start",
                env=env,
            )
            self.assertNotEqual(result.returncode, 0)
            combined = result.stdout + result.stderr
            self.assertTrue(
                "either use the -S option" in combined
                or "a password is required" in combined,
                msg=combined,
            )


    def test_host_bootstrap_configure_heavy_forwarder_does_not_require_admin_password(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_path = Path(tmpdir)
            bin_dir = tmp_path / "bin"
            bin_dir.mkdir()
            splunk_home = tmp_path / "splunk"
            (splunk_home / "bin").mkdir(parents=True)
            credentials_file = tmp_path / "credentials"
            current_user = subprocess.check_output(["id", "-un"], text=True).strip()

            credentials_file.write_text("", encoding="utf-8")

            write_executable(
                bin_dir / "sudo",
                """\
                #!/usr/bin/env bash
                exec "$@"
                """,
            )
            write_executable(
                splunk_home / "bin" / "splunk",
                """\
                #!/usr/bin/env bash
                case "$1" in
                    version) echo "Splunk 10.4.1"; exit 0 ;;
                    status) echo "splunkd is running"; exit 0 ;;
                    restart|start) exit 0 ;;
                    *) exit 0 ;;
                esac
                """,
            )

            env = os.environ.copy()
            env.update(
                {
                    "PATH": f"{bin_dir}:{env['PATH']}",
                    "SPLUNK_CREDENTIALS_FILE": str(credentials_file),
                    "SPLUNK_LOCAL_SUDO": "false",
                }
            )

            result = self.run_script(
                "skills/splunk-enterprise-host-setup/scripts/setup.sh",
                "--phase", "configure",
                "--execution", "local",
                "--host-bootstrap-role", "heavy-forwarder",
                "--splunk-home", str(splunk_home),
                "--service-user", current_user,
                "--server-list", "idx01.example.com:9997",
                env=env,
            )
            self.assertEqual(result.returncode, 0, msg=result.stdout + result.stderr)
            outputs_conf = (
                splunk_home / "etc/apps/ZZZ_cisco_skills_forwarding/local/outputs.conf"
            ).read_text(encoding="utf-8")
            self.assertIn("server = idx01.example.com:9997", outputs_conf)


    def test_host_bootstrap_cluster_manager_does_not_require_admin_password(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_path = Path(tmpdir)
            bin_dir = tmp_path / "bin"
            bin_dir.mkdir()
            splunk_home = tmp_path / "splunk"
            (splunk_home / "bin").mkdir(parents=True)
            credentials_file = tmp_path / "credentials"
            idxc_secret_file = tmp_path / "idxc_secret"
            current_user = subprocess.check_output(["id", "-un"], text=True).strip()

            credentials_file.write_text("", encoding="utf-8")
            idxc_secret_file.write_text("idxc-secret\n", encoding="utf-8")
            idxc_secret_file.chmod(0o600)

            write_executable(
                bin_dir / "sudo",
                """\
                #!/usr/bin/env bash
                exec "$@"
                """,
            )
            write_executable(
                splunk_home / "bin" / "splunk",
                """\
                #!/usr/bin/env bash
                case "$1" in
                    version) echo "Splunk 10.4.1"; exit 0 ;;
                    status) echo "splunkd is running"; exit 0 ;;
                    restart|start) exit 0 ;;
                    *) exit 0 ;;
                esac
                """,
            )

            env = os.environ.copy()
            env.update(
                {
                    "PATH": f"{bin_dir}:{env['PATH']}",
                    "SPLUNK_CREDENTIALS_FILE": str(credentials_file),
                    "SPLUNK_LOCAL_SUDO": "false",
                }
            )

            result = self.run_script(
                "skills/splunk-enterprise-host-setup/scripts/setup.sh",
                "--phase", "cluster",
                "--execution", "local",
                "--deployment-mode", "clustered",
                "--host-bootstrap-role", "cluster-manager",
                "--splunk-home", str(splunk_home),
                "--service-user", current_user,
                "--idxc-secret-file", str(idxc_secret_file),
                env=env,
            )
            self.assertEqual(result.returncode, 0, msg=result.stdout + result.stderr)
            server_conf = (
                splunk_home / "etc/apps/ZZZ_cisco_skills_enterprise_role/local/server.conf"
            ).read_text(encoding="utf-8")
            self.assertIn("mode = manager", server_conf)


    def test_host_bootstrap_download_without_url_resolves_latest_official_tgz_and_verifies_sha512(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_path = Path(tmpdir)
            bin_dir = tmp_path / "bin"
            bin_dir.mkdir()
            credentials_file = tmp_path / "credentials"
            curl_log = tmp_path / "curl.log"
            mock_state_file = tmp_path / "mock-curl-state.json"
            package_name = "splunk-10.2.1-c892b66d163d-linux-amd64.tgz"
            old_package_name = "splunk-10.1.0-abcdef123456-linux-amd64.tgz"
            package_url = f"https://download.splunk.com/products/splunk/releases/10.2.1/linux/{package_name}"
            old_package_url = f"https://download.splunk.com/products/splunk/releases/10.1.0/linux/{old_package_name}"
            sha_url = f"{package_url}.sha512"
            old_sha_url = f"{old_package_url}.sha512"
            package_content = "tgz-package"
            metadata_path = REPO_ROOT / "splunk-ta" / ".latest-splunk-enterprise-tgz.json"
            package_path = REPO_ROOT / "splunk-ta" / package_name

            self.addCleanup(lambda: package_path.unlink(missing_ok=True))
            self.addCleanup(lambda: metadata_path.unlink(missing_ok=True))

            credentials_file.write_text("", encoding="utf-8")
            write_mock_curl(bin_dir / "curl")
            mock_state_file.write_text(
                json.dumps(
                    {
                        "text": {
                            "https://www.splunk.com/en_us/download/splunk-enterprise.html": textwrap.dedent(
                                f"""\
                                Splunk Enterprise 10.2.1
                                wget -O {old_package_name} "{old_package_url}"
                                {old_package_url}
                                {old_sha_url}
                                wget -O {package_name} "{package_url}"
                                {package_url}
                                {sha_url}
                                """
                            ),
                            sha_url: f"{sha512_hex(package_content)}  {package_name}\n",
                            old_sha_url: f"{sha512_hex('older-package')}  {old_package_name}\n",
                        },
                        "files": {
                            package_url: package_content,
                        },
                    }
                ),
                encoding="utf-8",
            )

            env = os.environ.copy()
            env.update(
                {
                    "PATH": f"{bin_dir}:{env['PATH']}",
                    "CURL_LOG": str(curl_log),
                    "MOCK_CURL_STATE": str(mock_state_file),
                    "SPLUNK_CREDENTIALS_FILE": str(credentials_file),
                }
            )

            result = self.run_script(
                "skills/splunk-enterprise-host-setup/scripts/setup.sh",
                "--phase", "download",
                "--execution", "local",
                "--source", "auto",
                "--package-type", "tgz",
                env=env,
            )
            self.assertEqual(result.returncode, 0, msg=result.stdout + result.stderr)
            self.assertIn("Resolved latest Splunk Enterprise 10.2.1 package", result.stdout)
            self.assertIn("Verifying", result.stdout)
            self.assertTrue(package_path.exists())
            self.assertTrue(metadata_path.exists())

            metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
            self.assertEqual(metadata["version"], "10.2.1")
            self.assertEqual(metadata["package_url"], package_url)
            self.assertEqual(metadata["sha512"], sha512_hex(package_content))

            curl_requests = curl_log.read_text(encoding="utf-8")
            self.assertIn("https://www.splunk.com/en_us/download/splunk-enterprise.html", curl_requests)
            self.assertIn(package_url, curl_requests)
            self.assertIn(sha_url, curl_requests)
            self.assertNotIn(old_package_url, curl_requests)


    def test_host_bootstrap_download_without_url_resolves_latest_official_deb_when_requested(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_path = Path(tmpdir)
            bin_dir = tmp_path / "bin"
            bin_dir.mkdir()
            credentials_file = tmp_path / "credentials"
            curl_log = tmp_path / "curl.log"
            mock_state_file = tmp_path / "mock-curl-state.json"
            package_name = "splunk-10.2.1-c892b66d163d-linux-amd64.deb"
            package_url = f"https://download.splunk.com/products/splunk/releases/10.2.1/linux/{package_name}"
            sha_url = f"{package_url}.sha512"
            package_content = "deb-package"
            package_path = REPO_ROOT / "splunk-ta" / package_name
            metadata_path = REPO_ROOT / "splunk-ta" / ".latest-splunk-enterprise-deb.json"

            self.addCleanup(lambda: package_path.unlink(missing_ok=True))
            self.addCleanup(lambda: metadata_path.unlink(missing_ok=True))

            credentials_file.write_text("", encoding="utf-8")
            write_mock_curl(bin_dir / "curl")
            mock_state_file.write_text(
                json.dumps(
                    {
                        "text": {
                            "https://www.splunk.com/en_us/download/splunk-enterprise.html": textwrap.dedent(
                                f"""\
                                Splunk Enterprise 10.2.1
                                wget -O {package_name} "{package_url}"
                                {package_url}
                                {sha_url}
                                """
                            ),
                            sha_url: f"{sha512_hex(package_content)}  {package_name}\n",
                        },
                        "files": {
                            package_url: package_content,
                        },
                    }
                ),
                encoding="utf-8",
            )

            env = os.environ.copy()
            env.update(
                {
                    "PATH": f"{bin_dir}:{env['PATH']}",
                    "CURL_LOG": str(curl_log),
                    "MOCK_CURL_STATE": str(mock_state_file),
                    "SPLUNK_CREDENTIALS_FILE": str(credentials_file),
                }
            )

            result = self.run_script(
                "skills/splunk-enterprise-host-setup/scripts/setup.sh",
                "--phase", "download",
                "--execution", "local",
                "--source", "remote",
                "--package-type", "deb",
                env=env,
            )
            self.assertEqual(result.returncode, 0, msg=result.stdout + result.stderr)
            self.assertIn("Resolved latest Splunk Enterprise 10.2.1 package", result.stdout)
            self.assertTrue(package_path.exists())
            self.assertTrue(metadata_path.exists())

            curl_requests = curl_log.read_text(encoding="utf-8")
            self.assertIn("https://www.splunk.com/en_us/download/splunk-enterprise.html", curl_requests)
            self.assertIn(package_url, curl_requests)
            self.assertIn(sha_url, curl_requests)


    def test_host_bootstrap_download_without_url_auto_selects_deb_from_remote_target_os(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_path = Path(tmpdir)
            bin_dir = tmp_path / "bin"
            bin_dir.mkdir()
            credentials_file = tmp_path / "credentials"
            curl_log = tmp_path / "curl.log"
            mock_state_file = tmp_path / "mock-curl-state.json"
            package_name = "splunk-10.2.1-c892b66d163d-linux-amd64.deb"
            package_url = f"https://download.splunk.com/products/splunk/releases/10.2.1/linux/{package_name}"
            sha_url = f"{package_url}.sha512"
            package_path = REPO_ROOT / "splunk-ta" / package_name
            metadata_path = REPO_ROOT / "splunk-ta" / ".latest-splunk-enterprise-deb.json"

            self.addCleanup(lambda: package_path.unlink(missing_ok=True))
            self.addCleanup(lambda: metadata_path.unlink(missing_ok=True))

            credentials_file.write_text("", encoding="utf-8")
            write_mock_curl(bin_dir / "curl")
            write_executable(
                bin_dir / "sshpass",
                """\
                #!/usr/bin/env bash
                shift 2
                exec "$@"
                """,
            )
            write_executable(
                bin_dir / "ssh",
                """\
                #!/usr/bin/env bash
                printf 'ID=ubuntu\nID_LIKE=debian\n'
                """,
            )
            mock_state_file.write_text(
                json.dumps(
                    {
                        "text": {
                            "https://www.splunk.com/en_us/download/splunk-enterprise.html": textwrap.dedent(
                                f"""\
                                Splunk Enterprise 10.2.1
                                wget -O {package_name} "{package_url}"
                                {package_url}
                                {sha_url}
                                """
                            ),
                            sha_url: f"{sha512_hex('deb-package-remote')}  {package_name}\n",
                        },
                        "files": {
                            package_url: "deb-package-remote",
                        },
                    }
                ),
                encoding="utf-8",
            )

            env = os.environ.copy()
            env.update(
                {
                    "PATH": f"{bin_dir}:{env['PATH']}",
                    "CURL_LOG": str(curl_log),
                    "MOCK_CURL_STATE": str(mock_state_file),
                    "SPLUNK_CREDENTIALS_FILE": str(credentials_file),
                    "SPLUNK_SSH_HOST": "cm01.example.com",
                    "SPLUNK_SSH_USER": "splunk",
                    "SPLUNK_SSH_PASS": "ssh-password",
                    "SPLUNK_SSH_ALLOW_TOFU": "true",
                }
            )

            result = self.run_script(
                "skills/splunk-enterprise-host-setup/scripts/setup.sh",
                "--phase", "download",
                "--execution", "ssh",
                "--source", "remote",
                "--package-type", "auto",
                env=env,
            )
            self.assertEqual(result.returncode, 0, msg=result.stdout + result.stderr)
            self.assertIn("Auto-selected deb", result.stdout)
            self.assertIn("Resolved latest Splunk Enterprise 10.2.1 package", result.stdout)
            self.assertTrue(package_path.exists())


    def test_host_bootstrap_download_without_url_fails_when_page_version_disagrees_with_package_version(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_path = Path(tmpdir)
            bin_dir = tmp_path / "bin"
            bin_dir.mkdir()
            credentials_file = tmp_path / "credentials"
            mock_state_file = tmp_path / "mock-curl-state.json"
            package_name = "splunk-10.1.0-abcdef123456-linux-amd64.tgz"
            package_url = f"https://download.splunk.com/products/splunk/releases/10.1.0/linux/{package_name}"
            sha_url = f"{package_url}.sha512"

            credentials_file.write_text("", encoding="utf-8")
            write_mock_curl(bin_dir / "curl")
            mock_state_file.write_text(
                json.dumps(
                    {
                        "text": {
                            "https://www.splunk.com/en_us/download/splunk-enterprise.html": textwrap.dedent(
                                f"""\
                                Splunk Enterprise 10.2.1
                                wget -O {package_name} "{package_url}"
                                {package_url}
                                {sha_url}
                                """
                            ),
                            sha_url: f"{sha512_hex('bad-package')}  {package_name}\n",
                        },
                        "files": {
                            package_url: "bad-package",
                        },
                    }
                ),
                encoding="utf-8",
            )

            env = os.environ.copy()
            env.update(
                {
                    "PATH": f"{bin_dir}:{env['PATH']}",
                    "MOCK_CURL_STATE": str(mock_state_file),
                    "SPLUNK_CREDENTIALS_FILE": str(credentials_file),
                }
            )

            result = self.run_script(
                "skills/splunk-enterprise-host-setup/scripts/setup.sh",
                "--phase", "download",
                "--execution", "local",
                "--source", "remote",
                "--package-type", "tgz",
                env=env,
            )
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("Failed to resolve the latest official Splunk Enterprise tgz package", result.stdout + result.stderr)


    def test_host_bootstrap_download_without_url_can_use_stale_latest_metadata_when_allowed(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_path = Path(tmpdir)
            bin_dir = tmp_path / "bin"
            bin_dir.mkdir()
            credentials_file = tmp_path / "credentials"
            curl_log = tmp_path / "curl.log"
            mock_state_file = tmp_path / "mock-curl-state.json"
            package_name = "splunk-10.2.1-c892b66d163d-linux-amd64.tgz"
            package_url = f"https://download.splunk.com/products/splunk/releases/10.2.1/linux/{package_name}"
            sha_url = f"{package_url}.sha512"
            package_content = "stale-tgz-package"
            package_path = REPO_ROOT / "splunk-ta" / package_name
            metadata_path = REPO_ROOT / "splunk-ta" / ".latest-splunk-enterprise-tgz.json"

            self.addCleanup(lambda: package_path.unlink(missing_ok=True))
            self.addCleanup(lambda: metadata_path.unlink(missing_ok=True))

            credentials_file.write_text("", encoding="utf-8")
            metadata_path.write_text(
                json.dumps(
                    {
                        "cached_at": "2026-03-22T00:00:00Z",
                        "cached_at_epoch": int(time.time()),
                        "package_type": "tgz",
                        "package_url": package_url,
                        "sha512": sha512_hex(package_content),
                        "sha512_url": sha_url,
                        "source_page_url": "https://www.splunk.com/en_us/download/splunk-enterprise.html",
                        "version": "10.2.1",
                    },
                    indent=2,
                    sort_keys=True,
                )
                + "\n",
                encoding="utf-8",
            )
            write_mock_curl(bin_dir / "curl")
            mock_state_file.write_text(
                json.dumps(
                    {
                        "fail": [
                            "https://www.splunk.com/en_us/download/splunk-enterprise.html",
                        ],
                        "files": {
                            package_url: package_content,
                        },
                    }
                ),
                encoding="utf-8",
            )

            env = os.environ.copy()
            env.update(
                {
                    "PATH": f"{bin_dir}:{env['PATH']}",
                    "CURL_LOG": str(curl_log),
                    "MOCK_CURL_STATE": str(mock_state_file),
                    "SPLUNK_CREDENTIALS_FILE": str(credentials_file),
                }
            )

            result = self.run_script(
                "skills/splunk-enterprise-host-setup/scripts/setup.sh",
                "--phase", "download",
                "--execution", "local",
                "--source", "remote",
                "--package-type", "tgz",
                "--allow-stale-latest",
                env=env,
            )
            self.assertEqual(result.returncode, 0, msg=result.stdout + result.stderr)
            self.assertIn("attempting stale metadata fallback", result.stdout)
            self.assertTrue(package_path.exists())
            curl_requests = curl_log.read_text(encoding="utf-8")
            self.assertIn("https://www.splunk.com/en_us/download/splunk-enterprise.html", curl_requests)
            self.assertIn(package_url, curl_requests)
            self.assertNotIn(sha_url, curl_requests)


    def test_host_bootstrap_download_without_url_fails_without_allow_stale_latest(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_path = Path(tmpdir)
            bin_dir = tmp_path / "bin"
            bin_dir.mkdir()
            credentials_file = tmp_path / "credentials"
            mock_state_file = tmp_path / "mock-curl-state.json"

            credentials_file.write_text("", encoding="utf-8")
            write_mock_curl(bin_dir / "curl")
            mock_state_file.write_text(
                json.dumps(
                    {
                        "fail": [
                            "https://www.splunk.com/en_us/download/splunk-enterprise.html",
                        ],
                    }
                ),
                encoding="utf-8",
            )

            env = os.environ.copy()
            env.update(
                {
                    "PATH": f"{bin_dir}:{env['PATH']}",
                    "MOCK_CURL_STATE": str(mock_state_file),
                    "SPLUNK_CREDENTIALS_FILE": str(credentials_file),
                }
            )

            result = self.run_script(
                "skills/splunk-enterprise-host-setup/scripts/setup.sh",
                "--phase", "download",
                "--execution", "local",
                "--source", "remote",
                "--package-type", "tgz",
                env=env,
            )
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("--allow-stale-latest", result.stdout + result.stderr)


    def test_host_bootstrap_download_without_url_rejects_stale_metadata_older_than_30_days(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_path = Path(tmpdir)
            bin_dir = tmp_path / "bin"
            bin_dir.mkdir()
            credentials_file = tmp_path / "credentials"
            mock_state_file = tmp_path / "mock-curl-state.json"
            package_name = "splunk-10.2.1-c892b66d163d-linux-amd64.tgz"
            package_url = f"https://download.splunk.com/products/splunk/releases/10.2.1/linux/{package_name}"
            metadata_path = REPO_ROOT / "splunk-ta" / ".latest-splunk-enterprise-tgz.json"

            self.addCleanup(lambda: metadata_path.unlink(missing_ok=True))

            credentials_file.write_text("", encoding="utf-8")
            metadata_path.write_text(
                json.dumps(
                    {
                        "cached_at": "2026-01-01T00:00:00Z",
                        "cached_at_epoch": int(time.time()) - (31 * 24 * 60 * 60),
                        "package_type": "tgz",
                        "package_url": package_url,
                        "sha512": sha512_hex("stale-package"),
                        "sha512_url": f"{package_url}.sha512",
                        "source_page_url": "https://www.splunk.com/en_us/download/splunk-enterprise.html",
                        "version": "10.2.1",
                    },
                    indent=2,
                    sort_keys=True,
                )
                + "\n",
                encoding="utf-8",
            )
            write_mock_curl(bin_dir / "curl")
            mock_state_file.write_text(
                json.dumps(
                    {
                        "fail": [
                            "https://www.splunk.com/en_us/download/splunk-enterprise.html",
                        ],
                    }
                ),
                encoding="utf-8",
            )

            env = os.environ.copy()
            env.update(
                {
                    "PATH": f"{bin_dir}:{env['PATH']}",
                    "MOCK_CURL_STATE": str(mock_state_file),
                    "SPLUNK_CREDENTIALS_FILE": str(credentials_file),
                }
            )

            result = self.run_script(
                "skills/splunk-enterprise-host-setup/scripts/setup.sh",
                "--phase", "download",
                "--execution", "local",
                "--source", "remote",
                "--package-type", "tgz",
                "--allow-stale-latest",
                env=env,
            )
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("older than 30 days", result.stdout + result.stderr)


    def test_host_bootstrap_smoke_latest_resolution_checks_live_metadata_without_downloading_package(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_path = Path(tmpdir)
            bin_dir = tmp_path / "bin"
            bin_dir.mkdir()
            credentials_file = tmp_path / "credentials"
            curl_log = tmp_path / "curl.log"
            mock_state_file = tmp_path / "mock-curl-state.json"
            package_name = "splunk-10.2.1-c892b66d163d-linux-amd64.tgz"
            package_url = f"https://download.splunk.com/products/splunk/releases/10.2.1/linux/{package_name}"
            sha_url = f"{package_url}.sha512"
            package_path = REPO_ROOT / "splunk-ta" / package_name
            metadata_path = REPO_ROOT / "splunk-ta" / ".latest-splunk-enterprise-tgz.json"

            package_path.unlink(missing_ok=True)
            metadata_path.unlink(missing_ok=True)
            self.addCleanup(lambda: package_path.unlink(missing_ok=True))
            self.addCleanup(lambda: metadata_path.unlink(missing_ok=True))

            credentials_file.write_text("", encoding="utf-8")
            write_mock_curl(bin_dir / "curl")
            mock_state_file.write_text(
                json.dumps(
                    {
                        "text": {
                            "https://www.splunk.com/en_us/download/splunk-enterprise.html": textwrap.dedent(
                                f"""\
                                <h1>Splunk Enterprise 10.2.1</h1>
                                <a data-link="{package_url}" data-wget='wget -O {package_name} &#34;{package_url}&#34;' data-sha512="{sha_url}" data-version="10.2.1" href="#">
                                  Download Now
                                </a>
                                """
                            ),
                            sha_url: f"{sha512_hex('smoke-only')}  {package_name}\n",
                        },
                    }
                ),
                encoding="utf-8",
            )

            env = os.environ.copy()
            env.update(
                {
                    "PATH": f"{bin_dir}:{env['PATH']}",
                    "CURL_LOG": str(curl_log),
                    "MOCK_CURL_STATE": str(mock_state_file),
                    "SPLUNK_CREDENTIALS_FILE": str(credentials_file),
                }
            )

            result = self.run_script(
                "skills/splunk-enterprise-host-setup/scripts/smoke_latest_resolution.sh",
                "--package-type", "tgz",
                env=env,
            )
            self.assertEqual(result.returncode, 0, msg=result.stdout + result.stderr)
            self.assertIn("Smoke check passed for tgz (live)", result.stdout)
            self.assertIn(package_url, result.stdout)
            self.assertIn(sha_url, result.stdout)
            self.assertFalse(package_path.exists())
            self.assertFalse(metadata_path.exists())

            curl_requests = curl_log.read_text(encoding="utf-8")
            self.assertIn("https://www.splunk.com/en_us/download/splunk-enterprise.html", curl_requests)
            self.assertIn(sha_url, curl_requests)
            self.assertNotIn(package_url + "\n", curl_requests)


if __name__ == "__main__":
    unittest.main()
