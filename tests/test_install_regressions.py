#!/usr/bin/env python3
"""Regression tests for app install, uninstall, cloud batch, and validator shell scripts."""

import base64
import getpass
import hashlib
import io
import json
import os
import re
import tarfile
import tempfile
import textwrap
from pathlib import Path

from tests.regression_helpers import REPO_ROOT, ShellScriptRegressionBase, write_executable


def write_splunk_package(path: Path, app_name: str, version: str) -> None:
    payload = (
        f"[package]\nid = {app_name}\n\n[launcher]\nversion = {version}\n"
    ).encode()
    with tarfile.open(path, "w:gz") as archive:
        info = tarfile.TarInfo(f"{app_name}/default/app.conf")
        info.size = len(payload)
        archive.addfile(info, io.BytesIO(payload))


def write_authoritative_cloud_uninstall_mocks(
    bin_dir: Path, *, current_search_head: str | None
) -> None:
    """Write exact ACS/REST state mocks used by single-uninstall delegation tests."""
    acs_script = """\
    #!/usr/bin/env python3
    import json
    import os
    import sys
    from pathlib import Path

    log_path = Path(os.environ["ACS_LOG"])
    state_path = log_path.with_name("authoritative-uninstall.state")
    current_search_head = __CURRENT_SEARCH_HEAD__
    command = " ".join(sys.argv[1:])
    with log_path.open("a", encoding="utf-8") as handle:
        handle.write(command + "\\n")

    if "config current-stack" in command:
        if current_search_head:
            print("Stack: example-stack")
            print(f"Current Search Head: {current_search_head}")
            raise SystemExit(0)
        raise SystemExit(1)
    if "apps describe example_app" in command:
        if state_path.exists():
            print("app example_app not found", file=sys.stderr)
            raise SystemExit(1)
        print(json.dumps({"name": "example_app", "version": "1.0.0", "status": "installed"}))
        raise SystemExit(0)
    if "apps uninstall example_app" in command:
        state_path.write_text("absent", encoding="utf-8")
        raise SystemExit(0)
    raise SystemExit(0)
    """.replace("__CURRENT_SEARCH_HEAD__", repr(current_search_head))
    write_executable(bin_dir / "acs", acs_script)
    write_executable(
        bin_dir / "curl",
        """\
        #!/usr/bin/env python3
        import json
        import os
        import sys
        from pathlib import Path
        from urllib.parse import urlparse

        log_path = Path(os.environ["CURL_LOG"])
        state_path = log_path.with_name("authoritative-uninstall.state")
        args = sys.argv[1:]
        url = next((arg for arg in args if arg.startswith(("http://", "https://"))), "")
        with log_path.open("a", encoding="utf-8") as handle:
            handle.write(url + "\\n")
        path = urlparse(url).path
        if path.endswith("/services/auth/login"):
            sys.stdout.write("<response><sessionKey>test-session</sessionKey></response>")
            raise SystemExit(0)
        if "/services/apps/local/example_app" in path:
            if state_path.exists():
                sys.stdout.write("{}\\n404")
            else:
                payload = {"entry": [{"name": "example_app", "content": {"version": "1.0.0"}}]}
                sys.stdout.write(json.dumps(payload) + "\\n200")
            raise SystemExit(0)
        raise SystemExit(0)
        """,
    )


class InstallRegressionTests(ShellScriptRegressionBase):
    def test_app_install_and_uninstall_reject_invalid_platform_before_target_commands(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_path = Path(tmpdir)
            bin_dir = tmp_path / "bin"
            bin_dir.mkdir()
            marker = tmp_path / "target-command-ran"
            credentials_file = tmp_path / "credentials"
            credentials_file.write_text(
                "SPLUNK_PLATFORM=cluod\nSPLUNK_URI=https://enterprise.example.invalid:8089\n",
                encoding="utf-8",
            )
            command = """\
                #!/usr/bin/env python3
                import os
                from pathlib import Path
                Path(os.environ["TARGET_COMMAND_MARKER"]).touch()
                raise SystemExit(0)
            """
            for name in ("acs", "curl", "splunk"):
                write_executable(bin_dir / name, command)

            env = os.environ.copy()
            env["PATH"] = f"{bin_dir}:{env['PATH']}"
            env["SPLUNK_CREDENTIALS_FILE"] = str(credentials_file)
            env["TARGET_COMMAND_MARKER"] = str(marker)
            for key in ("SPLUNK_PLATFORM", "SPLUNK_PROFILE", "SPLUNK_URI"):
                env.pop(key, None)

            cases = (
                (
                    "skills/splunk-app-install/scripts/install_app.sh",
                    ("--source", "splunkbase", "--app-id", "7538", "--no-restart"),
                ),
                (
                    "skills/splunk-app-install/scripts/uninstall_app.sh",
                    ("--app-name", "synthetic_app", "--yes", "--no-restart"),
                ),
            )
            for script, args in cases:
                with self.subTest(script=script):
                    marker.unlink(missing_ok=True)
                    result = self.run_script(script, *args, env=env)
                    output = result.stdout + result.stderr
                    self.assertNotEqual(result.returncode, 0, msg=output)
                    self.assertIn("SPLUNK_PLATFORM must be cloud or enterprise", output)
                    self.assertFalse(marker.exists())

    def build_selected_release_cloud_env(self, tmp_path: Path) -> tuple[dict, Path]:
        """Build a Cloud/ACS mock that preserves selected install versions."""
        bin_dir = tmp_path / "bin"
        bin_dir.mkdir()
        acs_log = tmp_path / "acs.log"
        credentials_file = tmp_path / "credentials"

        write_executable(
            bin_dir / "acs",
            """\
            #!/usr/bin/env python3
            import json
            import os
            import sys
            from pathlib import Path

            args = sys.argv[1:]
            cmd = " ".join(args)
            with Path(os.environ["ACS_LOG"]).open("a", encoding="utf-8") as handle:
                handle.write(cmd + "\\n")

            apps = {
                "7538": ("TA_cisco_catalyst", "3.1.0"),
                "7539": ("cisco-catalyst-app", "3.2.0"),
                "1761": ("Splunk_TA_cisco-esa", "1.8.0"),
            }

            if "config current-stack" in cmd:
                print("Stack: example-stack")
                print("Current Search Head: sh-i-release-test")
                raise SystemExit(0)

            if "apps list" in cmd:
                installed = {}
                prior = Path(os.environ["ACS_LOG"]).read_text(encoding="utf-8").splitlines()
                marker = "apps install splunkbase --splunkbase-id "
                for line in prior:
                    if marker not in line:
                        continue
                    app_id = line.split(marker, 1)[1].split()[0]
                    app_name, public_version = apps[app_id]
                    version = public_version
                    if " --version " in f" {line} ":
                        version = line.split(" --version ", 1)[1].split()[0]
                    installed[app_id] = {
                        "name": app_name,
                        "splunkbaseID": app_id,
                        "version": version,
                        "status": "installed",
                    }
                print(json.dumps({"apps": list(installed.values())}))
                raise SystemExit(0)

            marker = "apps install splunkbase --splunkbase-id "
            if marker in cmd:
                app_id = cmd.split(marker, 1)[1].split()[0]
                app_name, public_version = apps[app_id]
                version = public_version
                if " --version " in f" {cmd} ":
                    version = cmd.split(" --version ", 1)[1].split()[0]
                print(json.dumps({"name": app_name, "version": version, "status": "installed"}))
                raise SystemExit(0)

            marker = "apps describe "
            if marker in cmd:
                app_name = cmd.split(marker, 1)[1].strip()
                app_id, public_version = next(
                    (app_id, version)
                    for app_id, (name, version) in apps.items()
                    if name == app_name
                )
                version = public_version
                install_marker = f"apps install splunkbase --splunkbase-id {app_id}"
                prior = Path(os.environ["ACS_LOG"]).read_text(encoding="utf-8").splitlines()
                install_cmd = next((line for line in reversed(prior) if install_marker in line), "")
                if " --version " in f" {install_cmd} ":
                    version = install_cmd.split(" --version ", 1)[1].split()[0]
                print(json.dumps({"name": app_name, "version": version, "status": "installed"}))
                raise SystemExit(0)

            print(json.dumps({}))
            raise SystemExit(0)
            """,
        )
        write_executable(
            bin_dir / "curl",
            """\
            #!/usr/bin/env python3
            import json
            import sys
            from urllib.parse import unquote, urlparse

            args = sys.argv[1:]
            url = next((arg for arg in args if arg.startswith(("http://", "https://"))), "")
            path = urlparse(url).path
            if path.endswith("/services/auth/login"):
                print("<response><sessionKey>test-session</sessionKey></response>", end="")
                raise SystemExit(0)
            if "/configs/conf-app/package" in path:
                app_name = unquote(path.split("/servicesNS/nobody/", 1)[1].split("/", 1)[0])
                print(json.dumps({"entry": [{"content": {"id": app_name}}]}), end="")
                raise SystemExit(0)
            if "%{http_code}" in args:
                print("200", end="")
            raise SystemExit(0)
            """,
        )
        write_executable(bin_dir / "nc", "#!/usr/bin/env bash\nexit 0\n")
        credentials_file.write_text(
            textwrap.dedent(
                """\
                SPLUNK_PLATFORM="cloud"
                SPLUNK_CLOUD_STACK="example-stack"
                SPLUNK_CLOUD_SEARCH_HEAD="sh-i-release-test"
                ACS_SERVER="https://staging.admin.splunk.com"
                STACK_TOKEN="token"
                SPLUNK_SEARCH_API_URI="https://sh-i-release-test.example-stack.stg.splunkcloud.com:8089"
                SPLUNK_USER="user"
                SPLUNK_PASS="pass"
                """
            ),
            encoding="utf-8",
        )

        env = os.environ.copy()
        env["PATH"] = f"{bin_dir}:{env['PATH']}"
        env["ACS_LOG"] = str(acs_log)
        env["SPLUNK_CREDENTIALS_FILE"] = str(credentials_file)
        env["SPLUNK_SKIP_ALLOWLIST"] = "true"
        return env, acs_log

    def test_splunk_ai_assistant_cloud_install_uses_acs_without_preinstall_rest_auth(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_path = Path(tmpdir)
            bin_dir = tmp_path / "bin"
            bin_dir.mkdir()
            credentials_file = tmp_path / "credentials"
            acs_log = tmp_path / "acs.log"
            curl_log = tmp_path / "curl.log"

            write_executable(
                bin_dir / "acs",
                """\
                #!/usr/bin/env python3
                import json
                import os
                import sys
                from pathlib import Path

                args = sys.argv[1:]
                if args[:2] == ["--format", "structured"]:
                    args = args[2:]
                if args[:2] == ["--server", "https://staging.admin.splunk.com"]:
                    args = args[2:]

                cmd = " ".join(args)
                log_path = Path(os.environ["ACS_LOG"])
                with log_path.open("a", encoding="utf-8") as handle:
                    handle.write(cmd + "\\n")

                if cmd == "config current-stack":
                    print("Stack: example-stack")
                    print("Current Search Head: sh-i-123")
                    raise SystemExit(0)

                if cmd == "apps list --splunkbase --count 100 --offset 0":
                    print(json.dumps({"apps": []}))
                    raise SystemExit(0)

                if cmd.startswith("apps install splunkbase --splunkbase-id 7245"):
                    print(json.dumps({"name": "Splunk AI Assistant for SPL", "version": os.environ["MOCK_INSTALL_VERSION"], "status": "installed"}))
                    raise SystemExit(0)

                if cmd == "apps describe Splunk AI Assistant for SPL":
                    print(json.dumps({"name": "Splunk AI Assistant for SPL", "version": os.environ["MOCK_INSTALL_VERSION"], "status": "installed"}))
                    raise SystemExit(0)

                if cmd == "status current-stack":
                    print(json.dumps({"infrastructure": {"status": "Ready"}, "messages": {"restartRequired": False}}))
                    raise SystemExit(0)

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

                args = sys.argv[1:]
                url = ""
                for arg in args:
                    if arg.startswith("http://") or arg.startswith("https://"):
                        url = arg

                log_path = Path(os.environ["CURL_LOG"])
                with log_path.open("a", encoding="utf-8") as handle:
                    handle.write(url + "\\n")

                if url.endswith("/services/auth/login"):
                    raise SystemExit(99)

                if url == "https://checkip.amazonaws.com" or url == "https://api.ipify.org":
                    raise SystemExit(0)

                raise SystemExit(0)
                """,
            )
            write_executable(
                bin_dir / "nc",
                """\
                #!/usr/bin/env bash
                exit 0
                """,
            )

            credentials_file.write_text(
                textwrap.dedent(
                    """\
                    SPLUNK_PLATFORM="cloud"
                    SPLUNK_CLOUD_STACK="example-stack"
                    ACS_SERVER="https://staging.admin.splunk.com"
                    STACK_TOKEN="token"
                    STACK_USERNAME="stack-user"
                    STACK_PASSWORD="stack-pass"
                    SPLUNK_SEARCH_API_URI="https://example-stack.stg.splunkcloud.com:8089"
                    SPLUNK_URI="${SPLUNK_SEARCH_API_URI}"
                    """
                ),
                encoding="utf-8",
            )

            env = os.environ.copy()
            env["PATH"] = f"{bin_dir}:{env['PATH']}"
            env["ACS_LOG"] = str(acs_log)
            env["CURL_LOG"] = str(curl_log)
            env["SPLUNK_CREDENTIALS_FILE"] = str(credentials_file)
            env["SPLUNK_SKIP_ALLOWLIST"] = "true"

            # Exercise the explicitly selected public release without changing the pin.
            registry = json.loads((REPO_ROOT / "skills/shared/app_registry.json").read_text())
            app = next(a for a in registry["apps"] if a["splunkbase_id"] == "7245")
            version = app["latest_release_version"]
            env["MOCK_INSTALL_VERSION"] = version
            result = self.run_script(
                "skills/splunk-ai-assistant-setup/scripts/setup.sh",
                "--install",
                "--app-version",
                version,
                env=env,
            )

            self.assertEqual(result.returncode, 0, msg=result.stdout + result.stderr)
            self.assertIn(
                f"apps install splunkbase --splunkbase-id 7245 --version {version}",
                acs_log.read_text(encoding="utf-8"),
            )
            self.assertIn(
                "apps install splunkbase --splunkbase-id 7245",
                acs_log.read_text(encoding="utf-8"),
            )
            curl_output = curl_log.read_text(encoding="utf-8") if curl_log.exists() else ""
            self.assertNotIn(
                "/services/auth/login",
                curl_output,
            )


    def test_splunk_ai_assistant_enterprise_install_uses_rest_precheck_and_passes_update(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_path = Path(tmpdir)
            bin_dir = tmp_path / "bin"
            bin_dir.mkdir()
            credentials_file = tmp_path / "credentials"
            curl_log = tmp_path / "curl.log"
            install_log = tmp_path / "install.log"
            fake_install = tmp_path / "fake_install_app.sh"

            write_executable(
                fake_install,
                """\
                #!/usr/bin/env bash
                printf '%s\n' "$*" >> "${INSTALL_LOG}"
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
                from urllib.parse import urlparse

                args = sys.argv[1:]
                url = ""
                output_target = None
                write_format = ""
                for i, arg in enumerate(args):
                    if arg == "-o" and i + 1 < len(args):
                        output_target = args[i + 1]
                    elif arg == "-w" and i + 1 < len(args):
                        write_format = args[i + 1]
                    elif arg.startswith("http://") or arg.startswith("https://"):
                        url = arg

                with Path(os.environ["CURL_LOG"]).open("a", encoding="utf-8") as handle:
                    handle.write(url + "\\n")

                def emit(body: str = "", code: int | None = None) -> None:
                    if output_target == "/dev/null" and code is not None and "%{http_code}" in write_format:
                        sys.stdout.write(str(code))
                        raise SystemExit(0)
                    if body:
                        sys.stdout.write(body)
                    if code is not None and "%{http_code}" in write_format:
                        sys.stdout.write("\\n" + str(code))
                    raise SystemExit(0)

                path = urlparse(url).path
                if path.endswith("/services/auth/login"):
                    emit("<response><sessionKey>test-session</sessionKey></response>")
                if path.endswith("/services/apps/local/Splunk_AI_Assistant_Cloud"):
                    emit(json.dumps({"entry": [{"name": "Splunk_AI_Assistant_Cloud", "content": {"version": "1.5.1"}}]}), 200)

                emit("", 200)
                """,
            )
            write_executable(
                bin_dir / "nc",
                """\
                #!/usr/bin/env bash
                exit 0
                """,
            )

            credentials_file.write_text(
                textwrap.dedent(
                    """\
                    SPLUNK_SEARCH_API_URI="https://example.invalid:8089"
                    SPLUNK_URI="${SPLUNK_SEARCH_API_URI}"
                    SPLUNK_USER="user"
                    SPLUNK_PASS="pass"
                    """
                ),
                encoding="utf-8",
            )

            env = os.environ.copy()
            env["PATH"] = f"{bin_dir}:{env['PATH']}"
            env["CURL_LOG"] = str(curl_log)
            env["INSTALL_LOG"] = str(install_log)
            env["APP_INSTALL_SCRIPT"] = str(fake_install)
            env["SPLUNK_CREDENTIALS_FILE"] = str(credentials_file)

            result = self.run_script(
                "skills/splunk-ai-assistant-setup/scripts/setup.sh",
                "--install",
                env=env,
            )

            self.assertEqual(result.returncode, 0, msg=result.stdout + result.stderr)
            install_output = install_log.read_text(encoding="utf-8")
            self.assertIn("--source splunkbase --app-id 7245 --update", install_output)
            curl_output = curl_log.read_text(encoding="utf-8")
            self.assertIn("/services/auth/login", curl_output)
            self.assertIn("/services/apps/local/Splunk_AI_Assistant_Cloud", curl_output)


    def test_splunk_ai_assistant_submit_onboarding_posts_expected_json_and_header(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_path = Path(tmpdir)
            bin_dir = tmp_path / "bin"
            bin_dir.mkdir()
            credentials_file = tmp_path / "credentials"
            request_log = tmp_path / "requests.jsonl"

            write_executable(
                bin_dir / "curl",
                """\
                #!/usr/bin/env python3
                import json
                import os
                import sys
                from pathlib import Path
                from urllib.parse import urlparse

                args = sys.argv[1:]
                url = ""
                headers = []
                data = ""
                output_target = None
                write_format = ""
                method = "GET"

                i = 0
                while i < len(args):
                    arg = args[i]
                    if arg == "-X" and i + 1 < len(args):
                        method = args[i + 1]
                        i += 2
                        continue
                    if arg == "-H" and i + 1 < len(args):
                        headers.append(args[i + 1])
                        i += 2
                        continue
                    if arg == "-d" and i + 1 < len(args):
                        data = args[i + 1]
                        i += 2
                        continue
                    if arg == "-o" and i + 1 < len(args):
                        output_target = args[i + 1]
                        i += 2
                        continue
                    if arg == "-w" and i + 1 < len(args):
                        write_format = args[i + 1]
                        i += 2
                        continue
                    if arg.startswith("http://") or arg.startswith("https://"):
                        url = arg
                    i += 1

                with Path(os.environ["REQUEST_LOG"]).open("a", encoding="utf-8") as handle:
                    handle.write(json.dumps({"url": url, "headers": headers, "data": data, "method": method}) + "\\n")

                def emit(body: str = "", code: int | None = None) -> None:
                    if output_target == "/dev/null" and code is not None and "%{http_code}" in write_format:
                        sys.stdout.write(str(code))
                        raise SystemExit(0)
                    if body:
                        sys.stdout.write(body)
                    if code is not None and "%{http_code}" in write_format:
                        sys.stdout.write("\\n" + str(code))
                    raise SystemExit(0)

                path = urlparse(url).path
                if path.endswith("/services/auth/login"):
                    emit("<response><sessionKey>test-session</sessionKey></response>")
                if path.endswith("/services/server/info"):
                    emit(json.dumps({"entry": [{"content": {"version": "10.2.2"}}]}), 200)
                if path.endswith("/services/kvstore/status"):
                    emit(json.dumps({"entry": [{"content": {"current": {"status": "ready"}}}]}), 200)
                if path.endswith("/services/apps/local/Splunk_AI_Assistant_Cloud"):
                    emit(json.dumps({"entry": [{"name": "Splunk_AI_Assistant_Cloud", "content": {"version": "1.5.1", "visible": True, "configured": False}}]}), 200)
                if path.endswith("/servicesNS/nobody/Splunk_AI_Assistant_Cloud/version"):
                    emit(json.dumps({"version": "1.0.0"}), 200)
                if path.endswith("/servicesNS/nobody/Splunk_AI_Assistant_Cloud/submitonboardingform"):
                    emit(json.dumps({"value": "encoded-onboarding-data"}), 200)
                if path.endswith("/servicesNS/nobody/Splunk_AI_Assistant_Cloud/storage/collections/data/cloud_connected_configurations"):
                    emit(json.dumps([{"scs_region": "usa", "encoded_onboarding_data": "{onboarding_blob}"}]), 200)
                if path.endswith("/servicesNS/nobody/Splunk_AI_Assistant_Cloud/cloudconnectedproxysettings"):
                    emit(json.dumps({"proxy_settings": {}}), 200)
                emit("", 200)
                """,
            )
            write_executable(
                bin_dir / "nc",
                """\
                #!/usr/bin/env bash
                exit 0
                """,
            )

            credentials_file.write_text(
                textwrap.dedent(
                    """\
                    SPLUNK_SEARCH_API_URI="https://example.invalid:8089"
                    SPLUNK_URI="${SPLUNK_SEARCH_API_URI}"
                    SPLUNK_USER="user"
                    SPLUNK_PASS="pass"
                    SPLUNK_PLATFORM="enterprise"
                    """
                ),
                encoding="utf-8",
            )

            env = os.environ.copy()
            env["PATH"] = f"{bin_dir}:{env['PATH']}"
            env["REQUEST_LOG"] = str(request_log)
            env["SPLUNK_CREDENTIALS_FILE"] = str(credentials_file)

            result = self.run_script(
                "skills/splunk-ai-assistant-setup/scripts/setup.sh",
                "--submit-onboarding-form",
                "--email",
                "ops@example.com",
                "--region",
                "us",
                "--company-name",
                "Example Co",
                "--tenant-name",
                "example-prod",
                env=env,
            )

            self.assertEqual(result.returncode, 0, msg=result.stdout + result.stderr)
            requests = [json.loads(line) for line in request_log.read_text(encoding="utf-8").splitlines()]
            submit_request = next(
                item for item in requests if item["url"].endswith("/servicesNS/nobody/Splunk_AI_Assistant_Cloud/submitonboardingform?output_mode=json")
            )
            self.assertEqual(submit_request["method"], "POST")
            self.assertIn("Source-App-ID: Splunk_AI_Assistant_Cloud", submit_request["headers"])
            self.assertEqual(
                json.loads(submit_request["data"]),
                {
                    "email": "ops@example.com",
                    "region": "usa",
                    "company_name": "Example Co",
                    "tenant_name": "example-prod",
                },
            )
            self.assertIn("Normalizing onboarding region 'us' to 'usa'.", result.stdout)
            self.assertIn("Validation will now confirm the pending setup state.", result.stdout)
            self.assertIn("Onboarding form has been submitted but activation is still pending", result.stdout)
            self.assertIn("Remaining blocker: apply the Splunk-issued activation code/token", result.stdout)


    def test_splunk_ai_assistant_set_proxy_posts_expected_json_and_header(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_path = Path(tmpdir)
            bin_dir = tmp_path / "bin"
            bin_dir.mkdir()
            credentials_file = tmp_path / "credentials"
            request_log = tmp_path / "requests.jsonl"
            proxy_password_file = tmp_path / "proxy_password"
            proxy_password_file.write_text("proxy-pass\n", encoding="utf-8")
            proxy_password_file.chmod(0o600)

            write_executable(
                bin_dir / "curl",
                """\
                #!/usr/bin/env python3
                import json
                import os
                import sys
                from pathlib import Path
                from urllib.parse import urlparse

                args = sys.argv[1:]
                url = ""
                headers = []
                data = ""
                output_target = None
                write_format = ""
                method = "GET"

                i = 0
                while i < len(args):
                    arg = args[i]
                    if arg == "-X" and i + 1 < len(args):
                        method = args[i + 1]
                        i += 2
                        continue
                    if arg == "-H" and i + 1 < len(args):
                        headers.append(args[i + 1])
                        i += 2
                        continue
                    if arg == "-d" and i + 1 < len(args):
                        data = args[i + 1]
                        i += 2
                        continue
                    if arg == "-o" and i + 1 < len(args):
                        output_target = args[i + 1]
                        i += 2
                        continue
                    if arg == "-w" and i + 1 < len(args):
                        write_format = args[i + 1]
                        i += 2
                        continue
                    if arg.startswith("http://") or arg.startswith("https://"):
                        url = arg
                    i += 1

                with Path(os.environ["REQUEST_LOG"]).open("a", encoding="utf-8") as handle:
                    handle.write(json.dumps({"url": url, "headers": headers, "data": data, "method": method}) + "\\n")

                def emit(body: str = "", code: int | None = None) -> None:
                    if output_target == "/dev/null" and code is not None and "%{http_code}" in write_format:
                        sys.stdout.write(str(code))
                        raise SystemExit(0)
                    if body:
                        sys.stdout.write(body)
                    if code is not None and "%{http_code}" in write_format:
                        sys.stdout.write("\\n" + str(code))
                    raise SystemExit(0)

                path = urlparse(url).path
                if path.endswith("/services/auth/login"):
                    emit("<response><sessionKey>test-session</sessionKey></response>")
                if path.endswith("/services/apps/local/Splunk_AI_Assistant_Cloud"):
                    emit(json.dumps({"entry": [{"name": "Splunk_AI_Assistant_Cloud", "content": {"version": "1.5.1", "visible": True, "configured": False}}]}), 200)
                if path.endswith("/servicesNS/nobody/Splunk_AI_Assistant_Cloud/cloudconnectedproxysettings"):
                    emit(json.dumps({"status": "success"}), 200)
                emit("", 200)
                """,
            )
            write_executable(
                bin_dir / "nc",
                """\
                #!/usr/bin/env bash
                exit 0
                """,
            )

            credentials_file.write_text(
                textwrap.dedent(
                    """\
                    SPLUNK_SEARCH_API_URI="https://example.invalid:8089"
                    SPLUNK_URI="${SPLUNK_SEARCH_API_URI}"
                    SPLUNK_USER="user"
                    SPLUNK_PASS="pass"
                    SPLUNK_PLATFORM="enterprise"
                    """
                ),
                encoding="utf-8",
            )

            env = os.environ.copy()
            env["PATH"] = f"{bin_dir}:{env['PATH']}"
            env["REQUEST_LOG"] = str(request_log)
            env["SPLUNK_CREDENTIALS_FILE"] = str(credentials_file)

            result = self.run_script(
                "skills/splunk-ai-assistant-setup/scripts/setup.sh",
                "--set-proxy",
                "--proxy-url",
                "https://proxy.example.com:8443",
                "--proxy-username",
                "proxy-user",
                "--proxy-password-file",
                str(proxy_password_file),
                env=env,
            )

            self.assertEqual(result.returncode, 0, msg=result.stdout + result.stderr)
            requests = [json.loads(line) for line in request_log.read_text(encoding="utf-8").splitlines()]
            proxy_request = next(
                item for item in requests if item["url"].endswith("/servicesNS/nobody/Splunk_AI_Assistant_Cloud/cloudconnectedproxysettings?output_mode=json")
            )
            self.assertEqual(proxy_request["method"], "POST")
            self.assertIn("Source-App-ID: Splunk_AI_Assistant_Cloud", proxy_request["headers"])
            self.assertEqual(
                json.loads(proxy_request["data"]),
                {
                    "proxy_settings": {
                        "type": "https",
                        "hostname": "proxy.example.com",
                        "port": "8443",
                        "username": "proxy-user",
                        "password": "proxy-pass",
                    }
                },
            )
            self.assertIn("Configured cloud-connected proxy: https://proxy.example.com:8443 with auth.", result.stdout)


    def test_splunk_ai_assistant_complete_onboarding_reads_activation_code_file_and_auto_validates(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_path = Path(tmpdir)
            bin_dir = tmp_path / "bin"
            bin_dir.mkdir()
            credentials_file = tmp_path / "credentials"
            request_log = tmp_path / "requests.jsonl"
            state_file = tmp_path / "state.json"
            activation_file = tmp_path / "activation_code"
            state_file.write_text(json.dumps({"activated": False}), encoding="utf-8")
            activation_file.write_text("encoded-activation-code\n", encoding="utf-8")
            activation_file.chmod(0o600)

            write_executable(
                bin_dir / "curl",
                """\
                #!/usr/bin/env python3
                import json
                import os
                import sys
                from pathlib import Path
                from urllib.parse import urlparse

                state_path = Path(os.environ["STATE_FILE"])
                state = json.loads(state_path.read_text(encoding="utf-8"))
                args = sys.argv[1:]
                url = ""
                headers = []
                data = ""
                output_target = None
                write_format = ""
                method = "GET"

                i = 0
                while i < len(args):
                    arg = args[i]
                    if arg == "-X" and i + 1 < len(args):
                        method = args[i + 1]
                        i += 2
                        continue
                    if arg == "-H" and i + 1 < len(args):
                        headers.append(args[i + 1])
                        i += 2
                        continue
                    if arg == "-d" and i + 1 < len(args):
                        data = args[i + 1]
                        i += 2
                        continue
                    if arg == "-o" and i + 1 < len(args):
                        output_target = args[i + 1]
                        i += 2
                        continue
                    if arg == "-w" and i + 1 < len(args):
                        write_format = args[i + 1]
                        i += 2
                        continue
                    if arg.startswith("http://") or arg.startswith("https://"):
                        url = arg
                    i += 1

                with Path(os.environ["REQUEST_LOG"]).open("a", encoding="utf-8") as handle:
                    handle.write(json.dumps({"url": url, "headers": headers, "data": data, "method": method}) + "\\n")

                def emit(body: str = "", code: int | None = None) -> None:
                    if output_target == "/dev/null" and code is not None and "%{http_code}" in write_format:
                        sys.stdout.write(str(code))
                        raise SystemExit(0)
                    if body:
                        sys.stdout.write(body)
                    if code is not None and "%{http_code}" in write_format:
                        sys.stdout.write("\\n" + str(code))
                    raise SystemExit(0)

                path = urlparse(url).path
                if path.endswith("/services/auth/login"):
                    emit("<response><sessionKey>test-session</sessionKey></response>")
                if path.endswith("/services/server/info"):
                    emit(json.dumps({"entry": [{"content": {"version": "10.2.2"}}]}), 200)
                if path.endswith("/services/kvstore/status"):
                    emit(json.dumps({"entry": [{"content": {"current": {"status": "ready"}}}]}), 200)
                if path.endswith("/services/apps/local/Splunk_AI_Assistant_Cloud"):
                    emit(
                        json.dumps(
                            {
                                "entry": [
                                    {
                                        "name": "Splunk_AI_Assistant_Cloud",
                                        "content": {
                                            "version": "1.5.1",
                                            "visible": True,
                                            "configured": state["activated"],
                                        },
                                    }
                                ]
                            }
                        ),
                        200,
                    )
                if path.endswith("/servicesNS/nobody/Splunk_AI_Assistant_Cloud/version"):
                    emit(json.dumps({"version": "1.0.0"}), 200)
                if path.endswith("/servicesNS/nobody/Splunk_AI_Assistant_Cloud/completeonboarding"):
                    state["activated"] = True
                    state_path.write_text(json.dumps(state), encoding="utf-8")
                    emit(
                        json.dumps(
                            {
                                "tenant_name": "example-prod",
                                "tenant_hostname": "example-prod.api.us.scs.splunk.com",
                            }
                        ),
                        200,
                    )
                if path.endswith("/servicesNS/nobody/Splunk_AI_Assistant_Cloud/cloudconnectedproxysettings"):
                    emit(json.dumps({"proxy_settings": {}}), 200)
                if path.endswith("/servicesNS/nobody/Splunk_AI_Assistant_Cloud/storage/collections/data/cloud_connected_configurations"):
                    if state["activated"]:
                        emit(
                            json.dumps(
                                [
                                    {
                                        "tenant_name": "example-prod",
                                        "tenant_hostname": "example-prod.api.us.scs.splunk.com",
                                        "scs_region": "us",
                                        "service_principal": "spn-123",
                                        "scs_token": "token-123",
                                        "scs_token_expiry": "1712345678",
                                        "last_setup_timestamp": "1712340000",
                                        "encoded_onboarding_data": "",
                                    }
                                ]
                            ),
                            200,
                        )
                    emit(json.dumps([{}]), 200)
                emit("", 200)
                """,
            )
            write_executable(
                bin_dir / "nc",
                """\
                #!/usr/bin/env bash
                exit 0
                """,
            )

            credentials_file.write_text(
                textwrap.dedent(
                    """\
                    SPLUNK_SEARCH_API_URI="https://example.invalid:8089"
                    SPLUNK_URI="${SPLUNK_SEARCH_API_URI}"
                    SPLUNK_USER="user"
                    SPLUNK_PASS="pass"
                    SPLUNK_PLATFORM="enterprise"
                    """
                ),
                encoding="utf-8",
            )

            env = os.environ.copy()
            env["PATH"] = f"{bin_dir}:{env['PATH']}"
            env["REQUEST_LOG"] = str(request_log)
            env["STATE_FILE"] = str(state_file)
            env["SPLUNK_CREDENTIALS_FILE"] = str(credentials_file)

            result = self.run_script(
                "skills/splunk-ai-assistant-setup/scripts/setup.sh",
                "--complete-onboarding",
                "--activation-code-file",
                str(activation_file),
                env=env,
            )

            self.assertEqual(result.returncode, 0, msg=result.stdout + result.stderr)
            requests = [json.loads(line) for line in request_log.read_text(encoding="utf-8").splitlines()]
            activation_request = next(
                item for item in requests if item["url"].endswith("/servicesNS/nobody/Splunk_AI_Assistant_Cloud/completeonboarding?output_mode=json")
            )
            self.assertEqual(
                json.loads(activation_request["data"]),
                {"activation_code": "encoded-activation-code"},
            )
            self.assertIn("Completed cloud-connected activation for example-prod", result.stdout)
            self.assertIn("configured state matches expected state (true)", result.stdout)
            self.assertIn("onboarded state matches expected state (true)", result.stdout)


    def test_splunk_ai_assistant_validate_reports_pending_onboarding_state_and_expectations(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_path = Path(tmpdir)
            bin_dir = tmp_path / "bin"
            bin_dir.mkdir()
            credentials_file = tmp_path / "credentials"
            request_log = tmp_path / "requests.jsonl"
            onboarding_blob = base64.urlsafe_b64encode(
                json.dumps(
                    {
                        "tenant_name": "example-prod",
                        "region": "usa",
                        "email": "ops@example.com",
                    }
                ).encode("utf-8")
            ).decode("utf-8").rstrip("=")

            write_executable(
                bin_dir / "curl",
                f"""\
                #!/usr/bin/env python3
                import json
                import os
                import sys
                from pathlib import Path
                from urllib.parse import urlparse

                args = sys.argv[1:]
                url = ""
                headers = []
                output_target = None
                write_format = ""
                method = "GET"

                i = 0
                while i < len(args):
                    arg = args[i]
                    if arg == "-X" and i + 1 < len(args):
                        method = args[i + 1]
                        i += 2
                        continue
                    if arg == "-H" and i + 1 < len(args):
                        headers.append(args[i + 1])
                        i += 2
                        continue
                    if arg == "-o" and i + 1 < len(args):
                        output_target = args[i + 1]
                        i += 2
                        continue
                    if arg == "-w" and i + 1 < len(args):
                        write_format = args[i + 1]
                        i += 2
                        continue
                    if arg.startswith("http://") or arg.startswith("https://"):
                        url = arg
                    i += 1

                with Path(os.environ["REQUEST_LOG"]).open("a", encoding="utf-8") as handle:
                    handle.write(json.dumps({{"url": url, "headers": headers, "method": method}}) + "\\n")

                def emit(body: str = "", code: int | None = None) -> None:
                    if output_target == "/dev/null" and code is not None and "%{{http_code}}" in write_format:
                        sys.stdout.write(str(code))
                        raise SystemExit(0)
                    if body:
                        sys.stdout.write(body)
                    if code is not None and "%{{http_code}}" in write_format:
                        sys.stdout.write("\\n" + str(code))
                    raise SystemExit(0)

                path = urlparse(url).path
                if path.endswith("/services/auth/login"):
                    emit("<response><sessionKey>test-session</sessionKey></response>")
                if path.endswith("/services/server/info"):
                    emit(json.dumps({{"entry": [{{"content": {{"version": "10.2.2"}}}}]}}), 200)
                if path.endswith("/services/kvstore/status"):
                    emit(json.dumps({{"entry": [{{"content": {{"current": {{"status": "ready"}}}}}}]}}), 200)
                if path.endswith("/services/apps/local/Splunk_AI_Assistant_Cloud"):
                    emit(json.dumps({{"entry": [{{"name": "Splunk_AI_Assistant_Cloud", "content": {{"version": "1.5.1", "visible": True, "configured": False}}}}]}}), 200)
                if path.endswith("/servicesNS/nobody/Splunk_AI_Assistant_Cloud/version"):
                    emit(json.dumps({{"version": "1.0.0"}}), 200)
                if path.endswith("/servicesNS/nobody/Splunk_AI_Assistant_Cloud/storage/collections/data/cloud_connected_configurations"):
                    emit(json.dumps([{{"scs_region": "usa", "encoded_onboarding_data": "{onboarding_blob}"}}]), 200)
                if path.endswith("/servicesNS/nobody/Splunk_AI_Assistant_Cloud/cloudconnectedproxysettings"):
                    emit(json.dumps({{"proxy_settings": {{}}}}), 200)
                emit("", 200)
                """,
            )
            write_executable(
                bin_dir / "nc",
                """\
                #!/usr/bin/env bash
                exit 0
                """,
            )

            credentials_file.write_text(
                textwrap.dedent(
                    """\
                    SPLUNK_SEARCH_API_URI="https://example.invalid:8089"
                    SPLUNK_URI="${SPLUNK_SEARCH_API_URI}"
                    SPLUNK_USER="user"
                    SPLUNK_PASS="pass"
                    SPLUNK_PLATFORM="enterprise"
                    """
                ),
                encoding="utf-8",
            )

            env = os.environ.copy()
            env["PATH"] = f"{bin_dir}:{env['PATH']}"
            env["REQUEST_LOG"] = str(request_log)
            env["SPLUNK_CREDENTIALS_FILE"] = str(credentials_file)

            result = self.run_script(
                "skills/splunk-ai-assistant-setup/scripts/validate.sh",
                "--expect-configured",
                "false",
                "--expect-onboarded",
                "false",
                "--expect-proxy-enabled",
                "false",
                env=env,
            )

            self.assertEqual(result.returncode, 0, msg=result.stdout + result.stderr)
            self.assertIn("Onboarding form has been submitted but activation is still pending", result.stdout)
            self.assertIn("Remaining blocker: apply the Splunk-issued activation code/token", result.stdout)
            self.assertIn("Pending onboarding tenant: example-prod", result.stdout)
            self.assertIn("Pending onboarding region: usa", result.stdout)
            self.assertIn("configured state matches expected state (false)", result.stdout)
            self.assertIn("onboarded state matches expected state (false)", result.stdout)
            self.assertIn("proxy-enabled state matches expected state (false)", result.stdout)

            requests = [json.loads(line) for line in request_log.read_text(encoding="utf-8").splitlines()]
            custom_requests = [
                item
                for item in requests
                if item["url"].endswith("/servicesNS/nobody/Splunk_AI_Assistant_Cloud/version?output_mode=json")
                or item["url"].endswith("/servicesNS/nobody/Splunk_AI_Assistant_Cloud/cloudconnectedproxysettings?output_mode=json")
            ]
            for request in custom_requests:
                self.assertIn("Source-App-ID: Splunk_AI_Assistant_Cloud", request["headers"])


    def test_validators_report_auth_failures_without_unbound_variable_crashes(self):
        validator_scripts = [
            "skills/cisco-enterprise-networking-setup/scripts/validate.sh",
            "skills/cisco-catalyst-enhanced-netflow-setup/scripts/validate.sh",
            "skills/cisco-security-cloud-setup/scripts/validate.sh",
            "skills/cisco-secure-access-setup/scripts/validate.sh",
            "skills/cisco-dc-networking-setup/scripts/validate.sh",
            "skills/cisco-catalyst-ta-setup/scripts/validate.sh",
            "skills/cisco-intersight-setup/scripts/validate.sh",
            "skills/cisco-meraki-ta-setup/scripts/validate.sh",
            "skills/cisco-thousandeyes-setup/scripts/validate.sh",
            "skills/splunk-itsi-setup/scripts/validate.sh",
            "skills/splunk-ai-assistant-setup/scripts/validate.sh",
            "skills/splunk-connect-for-syslog-setup/scripts/validate.sh",
            "skills/splunk-connect-for-snmp-setup/scripts/validate.sh",
            "skills/splunk-stream-setup/scripts/validate.sh",
        ]

        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_path = Path(tmpdir)
            bin_dir = tmp_path / "bin"
            bin_dir.mkdir()
            credentials_file = tmp_path / "credentials"

            write_executable(
                bin_dir / "curl",
                """\
                #!/usr/bin/env python3
                import sys

                args = " ".join(sys.argv[1:])
                if "%{http_code}" in args:
                    sys.stdout.write("401")
                raise SystemExit(0)
                """,
            )
            write_executable(
                bin_dir / "nc",
                """\
                #!/usr/bin/env bash
                exit 0
                """,
            )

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

            env = os.environ.copy()
            env["PATH"] = f"{bin_dir}:{env['PATH']}"
            env["SPLUNK_CREDENTIALS_FILE"] = str(credentials_file)

            for script in validator_scripts:
                with self.subTest(script=script):
                    result = self.run_script(script, env=env)
                    output = result.stdout + result.stderr
                    self.assertEqual(result.returncode, 1, msg=output)
                    self.assertIn("Validation Summary", output)
                    self.assertNotIn("unbound variable", output.lower())


    def test_cloud_batch_scripts_use_local_scope_when_search_head_is_pinned(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_path = Path(tmpdir)
            bin_dir = tmp_path / "bin"
            bin_dir.mkdir()
            acs_log = tmp_path / "acs.log"
            uninstall_state = tmp_path / "uninstalled.flag"
            install_state = tmp_path / "installed.flag"
            credentials_file = tmp_path / "credentials"

            write_executable(
                bin_dir / "acs",
                """\
                #!/usr/bin/env python3
                import json
                import os
                import sys
                from pathlib import Path

                log_path = Path(os.environ["ACS_LOG"])
                state_path = Path(os.environ["UNINSTALL_STATE"])
                install_state = Path(os.environ["INSTALL_STATE"])
                command = " ".join(sys.argv[1:])
                with log_path.open("a", encoding="utf-8") as handle:
                    handle.write(command + "\\n")
                if "config current-stack" in command:
                    print("Stack: example-stack")
                    print("Current Search Head: shc1")
                    raise SystemExit(0)
                if "apps describe example_app" in command:
                    if state_path.exists():
                        print("app not found", file=sys.stderr)
                        raise SystemExit(1)
                    print(json.dumps({"name": "example_app", "version": "1.2.3", "status": "installed"}))
                    raise SystemExit(0)
                if "apps list" in command:
                    apps = []
                    if install_state.exists():
                        apps.append({"name": "unknown_app", "splunkbaseID": "1234", "version": "1.2.3", "status": "installed"})
                    print(json.dumps({"apps": apps}))
                    raise SystemExit(0)
                if "apps install splunkbase --splunkbase-id 1234" in command:
                    install_state.touch()
                    print(json.dumps({"name": "unknown_app", "version": "1.2.3", "status": "installed"}))
                    raise SystemExit(0)
                if "apps describe unknown_app" in command:
                    print(json.dumps({"name": "unknown_app", "version": "1.2.3", "status": "installed"}))
                    raise SystemExit(0)
                if "apps uninstall example_app" in command:
                    state_path.touch()
                raise SystemExit(0)
                """,
            )
            write_executable(
                bin_dir / "curl",
                """\
                #!/usr/bin/env python3
                import sys

                args = " ".join(sys.argv[1:])
                if "%{http_code}" in args:
                    sys.stdout.write("401")
                raise SystemExit(0)
                """,
            )
            write_executable(
                bin_dir / "nc",
                """\
                #!/usr/bin/env bash
                exit 0
                """,
            )

            credentials_file.write_text(
                textwrap.dedent(
                    """\
                    SPLUNK_CLOUD_STACK="example-stack"
                    SPLUNK_CLOUD_SEARCH_HEAD="shc1"
                    ACS_SERVER="https://staging.admin.splunk.com"
                    STACK_TOKEN="token"
                    SPLUNK_USER="user"
                    SPLUNK_PASS="pass"
                    """
                ),
                encoding="utf-8",
            )

            env = os.environ.copy()
            env["PATH"] = f"{bin_dir}:{env['PATH']}"
            env["ACS_LOG"] = str(acs_log)
            env["UNINSTALL_STATE"] = str(uninstall_state)
            env["INSTALL_STATE"] = str(install_state)
            env["SPLUNK_CREDENTIALS_FILE"] = str(credentials_file)

            install_result = self.run_script(
                "skills/shared/scripts/cloud_batch_install.sh",
                "--no-restart",
                "1234",
                env=env,
            )
            install_output = install_result.stdout + install_result.stderr
            self.assertEqual(install_result.returncode, 1, msg=install_output)
            self.assertIn("outside the provenance-bound registry", install_output)
            self.assertFalse(acs_log.exists())

            release_only = self.run_script(
                "skills/shared/scripts/cloud_batch_install.sh",
                "--no-restart",
                "--accept-unverified-release",
                "1234",
                env=env,
            )
            release_output = release_only.stdout + release_only.stderr
            self.assertEqual(release_only.returncode, 1, msg=release_output)
            self.assertIn("has no registry platform evidence", release_output)
            self.assertFalse(acs_log.exists())

            approved_install = self.run_script(
                "skills/shared/scripts/cloud_batch_install.sh",
                "--no-restart",
                "--accept-unverified-release",
                "--accept-unsupported-platform",
                "--version",
                "1.2.3",
                "1234",
                env=env,
            )
            self.assertEqual(
                approved_install.returncode,
                0,
                msg=approved_install.stdout + approved_install.stderr,
            )

            uninstall_result = self.run_script(
                "skills/shared/scripts/cloud_batch_uninstall.sh",
                "--no-restart",
                "--yes",
                "example_app",
                env=env,
            )
            self.assertEqual(uninstall_result.returncode, 0, msg=uninstall_result.stdout + uninstall_result.stderr)

            acs_output = acs_log.read_text(encoding="utf-8")
            self.assertIn("apps install splunkbase --splunkbase-id 1234 --version 1.2.3 --scope local", acs_output)
            self.assertIn("apps uninstall example_app --scope local", acs_output)


    def test_gitignore_excludes_pytest_cache(self):
        gitignore_text = (REPO_ROOT / ".gitignore").read_text(encoding="utf-8")
        self.assertIn(".pytest_cache/", gitignore_text)


    def test_cloud_batch_install_expands_enterprise_networking_dependency(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_path = Path(tmpdir)
            env, acs_log = self.build_selected_release_cloud_env(tmp_path)

            # Both Catalyst pins are package-verified and advertise Splunk 10.5, so the
            # default verified-pin path installs without any override flag and still
            # expands the 7538 dependency ahead of 7539.
            result = self.run_script(
                "skills/shared/scripts/cloud_batch_install.sh",
                "--no-restart",
                "7539",
                env=env,
            )

            output = result.stdout + result.stderr
            self.assertEqual(result.returncode, 0, msg=output)
            self.assertIn(
                "cisco-catalyst-app version 3.2.20 (repo-verified) advertises Splunk 10.5",
                output,
            )
            self.assertNotIn("--accept-unverified-release", output)

            install_lines = [
                line
                for line in acs_log.read_text(encoding="utf-8").splitlines()
                if "apps install splunkbase" in line
            ]
            install_ids = [
                re.search(r"--splunkbase-id (\d+)", line).group(1)
                for line in install_lines
                if re.search(r"--splunkbase-id (\d+)", line)
            ]
            self.assertEqual(install_ids, ["7538", "7539"])
            self.assertIn("--version 3.2.44", install_lines[0])
            self.assertIn("--version 3.2.20", install_lines[1])

    def test_cloud_batch_applies_explicit_version_only_to_one_root(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_path = Path(tmpdir)
            env, acs_log = self.build_selected_release_cloud_env(tmp_path)

            result = self.run_script(
                "skills/shared/scripts/cloud_batch_install.sh",
                "--no-restart",
                "--version",
                "3.2.0",
                "--accept-unsupported-platform",
                "7539",
                env=env,
            )
            output = result.stdout + result.stderr

            self.assertEqual(result.returncode, 0, msg=output)
            install_lines = [
                line
                for line in acs_log.read_text(encoding="utf-8").splitlines()
                if "apps install splunkbase" in line
            ]
            self.assertIn("--splunkbase-id 7538 --version 3.2.44", install_lines[0])
            self.assertIn("--splunkbase-id 7539 --version 3.2.0", install_lines[1])

    def test_cloud_batch_rejects_one_version_for_multiple_roots(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_path = Path(tmpdir)
            env, acs_log = self.build_selected_release_cloud_env(tmp_path)

            result = self.run_script(
                "skills/shared/scripts/cloud_batch_install.sh",
                "--no-restart",
                "--version",
                "3.1.0",
                "7538",
                "7539",
                env=env,
            )
            output = result.stdout + result.stderr

            self.assertEqual(result.returncode, 1, msg=output)
            self.assertIn("--version requires exactly one explicitly requested root", output)
            self.assertFalse(acs_log.exists())


    def test_cloud_batch_install_hybrid_uses_search_tier_role_and_cloud_verification(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_path = Path(tmpdir)
            bin_dir = tmp_path / "bin"
            bin_dir.mkdir()
            acs_log = tmp_path / "acs.log"
            curl_log = tmp_path / "curl.log"
            credentials_file = tmp_path / "credentials"

            write_executable(
                bin_dir / "acs",
                """\
                #!/usr/bin/env python3
                import json
                import os
                import sys
                from pathlib import Path

                log_path = Path(os.environ["ACS_LOG"])
                with log_path.open("a", encoding="utf-8") as handle:
                    handle.write(" ".join(sys.argv[1:]) + "\\n")

                cmd = " ".join(sys.argv[1:])
                apps = {
                    "7538": "TA_cisco_catalyst",
                    "7539": "cisco-catalyst-app",
                }
                if "config current-stack" in cmd:
                    print("Stack: example-stack")
                    print("Current Search Head: shc1")
                    raise SystemExit(0)
                if "apps list" in cmd:
                    prior = Path(os.environ["ACS_LOG"]).read_text(encoding="utf-8").splitlines()
                    installed = []
                    for app_id, name in apps.items():
                        marker = f"apps install splunkbase --splunkbase-id {app_id}"
                        line = next((item for item in reversed(prior) if marker in item), "")
                        if not line:
                            continue
                        version = line.split(" --version ", 1)[1].split()[0]
                        installed.append({"name": name, "splunkbaseID": app_id, "version": version, "status": "installed"})
                    print(json.dumps({"apps": installed}))
                    raise SystemExit(0)
                if "apps install splunkbase --splunkbase-id " in cmd:
                    app_id = cmd.split("apps install splunkbase --splunkbase-id ", 1)[1].split()[0]
                    version = cmd.split(" --version ", 1)[1].split()[0]
                    print(json.dumps({"name": apps[app_id], "version": version, "status": "installed"}))
                    raise SystemExit(0)
                if "apps describe " in cmd:
                    name = cmd.split("apps describe ", 1)[1].strip()
                    app_id = next(key for key, value in apps.items() if value == name)
                    prior = Path(os.environ["ACS_LOG"]).read_text(encoding="utf-8").splitlines()
                    marker = f"apps install splunkbase --splunkbase-id {app_id}"
                    line = next(item for item in reversed(prior) if marker in item)
                    version = line.split(" --version ", 1)[1].split()[0]
                    print(json.dumps({"name": name, "version": version, "status": "installed"}))
                    raise SystemExit(0)
                raise SystemExit(0)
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
                from urllib.parse import unquote, urlparse

                log_path = Path(os.environ["CURL_LOG"])
                args = sys.argv[1:]
                url = ""
                output_target = None
                write_code = False

                i = 0
                while i < len(args):
                    arg = args[i]
                    if arg == "-o" and i + 1 < len(args):
                        output_target = args[i + 1]
                        i += 2
                        continue
                    if "%{http_code}" in arg:
                        write_code = True
                    if arg.startswith("http://") or arg.startswith("https://"):
                        url = arg
                    i += 1

                with log_path.open("a", encoding="utf-8") as handle:
                    handle.write(url + "\\n")

                path = urlparse(url).path
                if path.endswith("/services/auth/login"):
                    sys.stdout.write("<response><sessionKey>test-session</sessionKey></response>")
                    raise SystemExit(0)

                if "/configs/conf-app/package" in path:
                    app = unquote(path.split("/servicesNS/nobody/", 1)[1].split("/", 1)[0])
                    sys.stdout.write(json.dumps({"entry": [{"content": {"id": app}}]}))
                    raise SystemExit(0)

                if output_target == "/dev/null" and write_code:
                    sys.stdout.write("200")
                raise SystemExit(0)
                """,
            )
            write_executable(
                bin_dir / "nc",
                """\
                #!/usr/bin/env bash
                exit 0
                """,
            )

            credentials_file.write_text(
                textwrap.dedent(
                    """\
                    SPLUNK_PROFILE="cloud"
                    SPLUNK_SEARCH_PROFILE="hf"
                    PROFILE_cloud__SPLUNK_PLATFORM="cloud"
                    PROFILE_cloud__SPLUNK_CLOUD_STACK="example-stack"
                    PROFILE_cloud__ACS_SERVER="https://staging.admin.splunk.com"
                    PROFILE_cloud__STACK_TOKEN="token"
                    PROFILE_cloud__STACK_USERNAME="stack-user"
                    PROFILE_cloud__STACK_PASSWORD="stack-pass"
                    PROFILE_cloud__SPLUNK_TARGET_ROLE="search-tier"
                    PROFILE_hf__SPLUNK_PLATFORM="enterprise"
                    PROFILE_hf__SPLUNK_SEARCH_API_URI="https://hf.example.com:8089"
                    PROFILE_hf__SPLUNK_USER="hf-user"
                    PROFILE_hf__SPLUNK_PASS="hf-pass"
                    PROFILE_hf__SPLUNK_TARGET_ROLE="heavy-forwarder"
                    SPLUNK_SEARCH_TARGET_ROLE="heavy-forwarder"
                    """
                ),
                encoding="utf-8",
            )

            env = os.environ.copy()
            env["PATH"] = f"{bin_dir}:{env['PATH']}"
            env["ACS_LOG"] = str(acs_log)
            env["CURL_LOG"] = str(curl_log)
            env["SPLUNK_CREDENTIALS_FILE"] = str(credentials_file)
            result = self.run_script(
                "skills/shared/scripts/cloud_batch_install.sh",
                "--no-restart",
                "--accept-unsupported-platform",
                "7539",
                env=env,
            )

            output = result.stdout + result.stderr
            self.assertEqual(result.returncode, 0, msg=output)
            self.assertNotIn("not modeled for role 'heavy-forwarder'", output)
            self.assertIn("apps describe TA_cisco_catalyst", acs_log.read_text(encoding="utf-8"))
            self.assertFalse(curl_log.exists(), "batch verification must remain ACS-authoritative")


    def test_cloud_batch_install_returns_nonzero_when_any_install_fails(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_path = Path(tmpdir)
            bin_dir = tmp_path / "bin"
            bin_dir.mkdir()
            credentials_file = tmp_path / "credentials"
            acs_log = tmp_path / "acs.log"

            write_executable(
                bin_dir / "acs",
                """\
                #!/usr/bin/env python3
                import json
                import os
                import sys
                from pathlib import Path

                args = sys.argv[1:]
                cmd = " ".join(args)
                with Path(os.environ["ACS_LOG"]).open("a", encoding="utf-8") as handle:
                    handle.write(cmd + "\\n")

                if "config current-stack" in cmd:
                    print("Stack: example-stack")
                    print("Current Search Head: sh-i-abc", end="")
                    raise SystemExit(0)
                if "apps list" in cmd:
                    print(json.dumps({"apps": []}))
                    raise SystemExit(0)
                if "apps install splunkbase --splunkbase-id 7538" in cmd:
                    print('{"statusCode":500}', file=sys.stderr)
                    raise SystemExit(2)
                raise SystemExit(0)
                """,
            )
            write_executable(
                bin_dir / "curl",
                """\
                #!/usr/bin/env python3
                import sys

                args = " ".join(sys.argv[1:])
                if "/services/auth/login" in args and "-d @-" in args:
                    sys.stdout.write("<response><sessionKey>test-session</sessionKey></response>")
                elif "/configs/conf-app/package" in args:
                    sys.stdout.write('{"entry":[{"content":{"id":"whatever"}}]}')
                raise SystemExit(0)
                """,
            )

            credentials_file.write_text(
                textwrap.dedent(
                    """\
                    SPLUNK_PLATFORM="cloud"
                    SPLUNK_CLOUD_STACK="example-stack"
                    ACS_SERVER="https://staging.admin.splunk.com"
                    STACK_TOKEN="token"
                    SPLUNK_SEARCH_API_URI="https://example-stack.splunkcloud.com:8089"
                    SPLUNK_USER="user"
                    SPLUNK_PASS="pass"
                    """
                ),
                encoding="utf-8",
            )

            env = os.environ.copy()
            env["PATH"] = f"{bin_dir}:{env['PATH']}"
            env["SPLUNK_CREDENTIALS_FILE"] = str(credentials_file)
            env["ACS_LOG"] = str(acs_log)
            env["SPLUNK_BATCH_RECOVERY_DIR"] = str(tmp_path)

            # The reviewed 3.1.0 pins no longer advertise 10.5, so use public latest to
            # reach the injected ACS install failure this test exercises.
            result = self.run_script(
                "skills/shared/scripts/cloud_batch_install.sh",
                "--no-restart",
                "--accept-unverified-release",
                "7538",
                "7539",
                env=env,
            )

            output = result.stdout + result.stderr
            self.assertEqual(result.returncode, 1, msg=output)
            self.assertIn("Batch stopped at app ID 7538", output)
            acs_output = acs_log.read_text(encoding="utf-8")
            self.assertNotIn("apps install splunkbase --splunkbase-id 7539", acs_output)
            recovery_files = list(tmp_path.glob("splunk-cloud-batch-recovery.*"))
            self.assertEqual(len(recovery_files), 1)
            self.assertEqual(recovery_files[0].stat().st_mode & 0o777, 0o600)


    def test_install_app_uses_verified_catalyst_pins_without_release_overrides(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_path = Path(tmpdir)
            env, acs_log = self.build_selected_release_cloud_env(tmp_path)

            # 7539 3.2.20 and its 7538 3.2.44 dependency are both package-verified and
            # advertise Splunk 10.5, so the default pin path needs no override flag.
            result = self.run_script(
                "skills/splunk-app-install/scripts/install_app.sh",
                "--source",
                "splunkbase",
                "--app-id",
                "7539",
                "--no-update",
                "--no-restart",
                env=env,
            )
            output = result.stdout + result.stderr
            self.assertEqual(result.returncode, 0, msg=output)
            self.assertIn(
                "cisco-catalyst-app version 3.2.20 (repo-verified) advertises Splunk 10.5",
                output,
            )
            self.assertNotIn("--accept-unverified-release", output)
            install_lines = [
                line
                for line in acs_log.read_text(encoding="utf-8").splitlines()
                if "apps install splunkbase" in line
            ]
            self.assertEqual(len(install_lines), 2)
            self.assertIn("--version 3.2.44", install_lines[0])
            self.assertIn("--version 3.2.20", install_lines[1])

    def test_install_app_installs_reproducible_verified_pin_without_overrides(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_path = Path(tmpdir)
            env, acs_log = self.build_selected_release_cloud_env(tmp_path)

            # 1761 1.8.0 is package-verified and reproducible from the public release
            # API, so the default pin path installs with no acknowledgement flags.
            accepted = self.run_script(
                "skills/splunk-app-install/scripts/install_app.sh",
                "--source",
                "splunkbase",
                "--app-id",
                "1761",
                "--no-update",
                "--no-restart",
                env=env,
            )
            accepted_output = accepted.stdout + accepted.stderr
            self.assertEqual(accepted.returncode, 0, msg=accepted_output)
            self.assertIn(
                "Splunk_TA_cisco-esa version 1.8.0 (repo-verified) advertises Splunk 10.5",
                accepted_output,
            )
            self.assertNotIn("historical-review-only", accepted_output)
            install_line = next(
                line
                for line in acs_log.read_text(encoding="utf-8").splitlines()
                if "apps install splunkbase --splunkbase-id 1761" in line
            )
            self.assertIn("--version 1.8.0", install_line)

    def test_cloud_batch_installs_reproducible_verified_pin_without_overrides(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_path = Path(tmpdir)
            env, acs_log = self.build_selected_release_cloud_env(tmp_path)

            accepted = self.run_script(
                "skills/shared/scripts/cloud_batch_install.sh",
                "--no-restart",
                "1761",
                env=env,
            )
            accepted_output = accepted.stdout + accepted.stderr
            self.assertEqual(accepted.returncode, 0, msg=accepted_output)
            self.assertIn(
                "Splunk_TA_cisco-esa version 1.8.0 (repo-verified) advertises Splunk 10.5",
                accepted_output,
            )
            self.assertNotIn("historical-review-only", accepted_output)
            install_line = next(
                line
                for line in acs_log.read_text(encoding="utf-8").splitlines()
                if "apps install splunkbase --splunkbase-id 1761" in line
            )
            self.assertIn("--version 1.8.0", install_line)

    def test_current_historical_pin_inventory_remains_explicit(self):
        """Pins missing from the public API retain their explicit historical gate."""
        registry = json.loads(
            (REPO_ROOT / "skills/shared/app_registry.json").read_text(encoding="utf-8")
        )

        historical = sorted(
            f"{app.get('splunkbase_id')}/{app.get('app_name')}"
            for app in registry.get("apps", [])
            if app.get("verified_release_evidence_status")
            == "historical-review-only-not-currently-reproducible"
        )

        # These packages no longer have reproducible public downloads. Keep their
        # historical status explicit so both installers require acknowledgement.
        self.assertEqual(
            historical,
            [
                "2934/Splunk_TA_infoblox",
                "3088/Splunk_TA_google-cloudplatform",
                "3449/DA-ESS-ContentUpdate",
                "5160/Splunk_TA_cyberark_epm",
                "5478/Splunk_TA_checkpoint_log_exporter",
                "5558/cisco-cloud-security",
                "6254/Splunk_TA_github",
                "7180/SplunkAssetRiskIntelligence",
                "7245/Splunk_AI_Assistant_Cloud",
                "7557/Splunk_TA_Talos_Intelligence",
                "8566/splunk-cisco-app-navigator",
                "8704/splunk-connect-for-otlp",
            ],
        )

    def test_historical_review_only_pin_gate_stays_wired_in_both_installers(self):
        """Both installers must retain the independent historical acknowledgement gate."""
        for script in (
            "skills/splunk-app-install/scripts/install_app.sh",
            "skills/shared/scripts/cloud_batch_install.sh",
        ):
            text = (REPO_ROOT / script).read_text(encoding="utf-8")
            with self.subTest(script=script):
                self.assertIn("--accept-historical-review-only-pin", text)
                self.assertIn(
                    "historical-review-only-not-currently-reproducible", text
                )
                self.assertIn(
                    "Explicit historical-review-only pin override accepted", text
                )
                self.assertIn(
                    "is historical-review-only and cannot be reproduced", text
                )

    def test_cloud_batch_refuses_blocked_apps_before_acs_even_with_overrides(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            env, acs_log = self.build_selected_release_cloud_env(Path(tmpdir))
            for args in (
                ("7931",),
                ("--accept-unsupported-platform", "--accept-unverified-release",
                 "--accept-historical-review-only-pin", "1761", "7931"),
            ):
                with self.subTest(args=args):
                    result = self.run_script(
                        "skills/shared/scripts/cloud_batch_install.sh",
                        "--no-restart", *args, env=env,
                    )
                    output = result.stdout + result.stderr
                    self.assertNotEqual(result.returncode, 0, msg=output)
                    self.assertIn("production_status=blocked", output)
                    self.assertIn("approved single-app workflow", output)
                    self.assertFalse(acs_log.exists())

    def test_cloud_installers_use_exact_release_placement_before_acs(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            env, acs_log = self.build_selected_release_cloud_env(Path(tmpdir))
            # Latest accepts Cloud, but the reviewed release rejects it.
            for app_id, methods in (
                ("2891", "single=rejected, distributed=rejected"),
                ("8365", "single=rejected, distributed=rejected"),
                # Splunkbase reports false Cloud compatibility but does not
                # publish placement methods for this package. Both installers
                # must still fail closed on cloud_compatible=false.
                ("3225", "single=unknown, distributed=unknown"),
            ):
                for script, args in (
                    ("skills/splunk-app-install/scripts/install_app.sh",
                     ("--source", "splunkbase", "--app-id", app_id, "--no-update")),
                    ("skills/shared/scripts/cloud_batch_install.sh", (app_id,)),
                ):
                    with self.subTest(script=script, app_id=app_id):
                        result = self.run_script(script, "--no-restart", *args, env=env)
                        output = result.stdout + result.stderr
                        self.assertEqual(result.returncode, 1, msg=output)
                        self.assertIn("explicitly cloud_compatible=false", output)
                        self.assertIn(methods, output)
                        self.assertFalse(acs_log.exists())

    def test_cloud_installers_block_unreproducible_platform_before_mutation(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_path = Path(tmpdir)
            bin_dir = tmp_path / "bin"
            bin_dir.mkdir()
            acs_log = tmp_path / "acs.log"
            credentials_file = tmp_path / "credentials"

            write_executable(
                bin_dir / "acs",
                """\
                #!/usr/bin/env python3
                import json
                import os
                import sys
                from pathlib import Path

                cmd = " ".join(sys.argv[1:])
                log_path = Path(os.environ["ACS_LOG"])
                with log_path.open("a", encoding="utf-8") as handle:
                    handle.write(cmd + "\\n")
                prior = log_path.read_text(encoding="utf-8")
                if "config current-stack" in cmd:
                    print("Stack: example-stack")
                    raise SystemExit(0)
                if "apps list" in cmd:
                    apps = []
                    if "apps install splunkbase --splunkbase-id 8704" in prior:
                        apps.append({"name": "splunk-connect-for-otlp", "splunkbaseID": "8704", "version": "0.4.1", "status": "installed"})
                    print(json.dumps({"apps": apps}))
                    raise SystemExit(0)
                if "apps install splunkbase --splunkbase-id 8704" in cmd:
                    print(json.dumps({"name": "splunk-connect-for-otlp", "version": "0.4.1", "status": "installed"}))
                    raise SystemExit(0)
                if "apps describe splunk-connect-for-otlp" in cmd:
                    print(json.dumps({"name": "splunk-connect-for-otlp", "version": "0.4.1", "status": "installed"}))
                    raise SystemExit(0)
                raise SystemExit(0)
                """,
            )
            write_executable(bin_dir / "curl", "#!/usr/bin/env bash\nexit 0\n")
            write_executable(bin_dir / "nc", "#!/usr/bin/env bash\nexit 0\n")
            credentials_file.write_text(
                textwrap.dedent(
                    """\
                    SPLUNK_PLATFORM="cloud"
                    SPLUNK_CLOUD_STACK="example-stack"
                    ACS_SERVER="https://staging.admin.splunk.com"
                    STACK_TOKEN="token"
                    SPLUNK_SEARCH_API_URI="https://example-stack.stg.splunkcloud.com:8089"
                    SPLUNK_USER="user"
                    SPLUNK_PASS="pass"
                    """
                ),
                encoding="utf-8",
            )

            env = os.environ.copy()
            env["PATH"] = f"{bin_dir}:{env['PATH']}"
            env["ACS_LOG"] = str(acs_log)
            env["SPLUNK_CREDENTIALS_FILE"] = str(credentials_file)
            env["SPLUNK_SKIP_ALLOWLIST"] = "true"

            generic = self.run_script(
                "skills/splunk-app-install/scripts/install_app.sh",
                "--source",
                "splunkbase",
                "--app-id",
                "8704",
                "--accept-historical-review-only-pin",
                "--no-update",
                "--no-restart",
                env=env,
            )
            generic_output = generic.stdout + generic.stderr
            self.assertEqual(generic.returncode, 1, msg=generic_output)
            self.assertIn("does not advertise Splunk 10.5 compatibility", generic_output)
            self.assertFalse(acs_log.exists())

            batch = self.run_script(
                "skills/shared/scripts/cloud_batch_install.sh",
                "--no-restart",
                "--accept-historical-review-only-pin",
                "8704",
                env=env,
            )
            batch_output = batch.stdout + batch.stderr
            self.assertEqual(batch.returncode, 1, msg=batch_output)
            self.assertIn("does not advertise Splunk 10.5 compatibility", batch_output)
            self.assertIn("Refusing the entire batch before ACS mutation", batch_output)
            self.assertFalse(acs_log.exists())

            approved = self.run_script(
                "skills/shared/scripts/cloud_batch_install.sh",
                "--no-restart",
                "--accept-historical-review-only-pin",
                "--accept-unsupported-platform",
                "8704",
                env=env,
            )
            approved_output = approved.stdout + approved.stderr
            self.assertEqual(approved.returncode, 0, msg=approved_output)
            self.assertIn("Explicit override accepted", approved_output)
            self.assertIn(
                "apps install splunkbase --splunkbase-id 8704 --version 0.4.1",
                acs_log.read_text(encoding="utf-8"),
            )

    def test_install_app_auto_installs_enterprise_networking_dependency(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_path = Path(tmpdir)
            bin_dir = tmp_path / "bin"
            bin_dir.mkdir()
            acs_log = tmp_path / "acs.log"
            credentials_file = tmp_path / "credentials"

            write_executable(
                bin_dir / "acs",
                """\
                #!/usr/bin/env python3
                import json
                import os
                import sys
                from pathlib import Path

                args = sys.argv[1:]
                cmd = " ".join(args)
                log_path = Path(os.environ["ACS_LOG"])
                with log_path.open("a", encoding="utf-8") as handle:
                    handle.write(cmd + "\\n")

                if "config current-stack" in cmd:
                    print("Stack: example-stack")
                    raise SystemExit(0)
                if "apps list" in cmd:
                    print(json.dumps({"apps": []}))
                    raise SystemExit(0)
                if "apps install splunkbase --splunkbase-id 7538" in cmd:
                    print(json.dumps({"name": "TA_cisco_catalyst", "version": "3.2.44", "status": "installed"}))
                    raise SystemExit(0)
                if "apps install splunkbase --splunkbase-id 7539" in cmd:
                    print(json.dumps({"name": "cisco-catalyst-app", "version": "3.0.0", "status": "installed"}))
                    raise SystemExit(0)
                if "apps describe TA_cisco_catalyst" in cmd:
                    print(json.dumps({"name": "TA_cisco_catalyst", "version": "3.2.44", "status": "installed"}))
                    raise SystemExit(0)
                if "apps describe cisco-catalyst-app" in cmd:
                    print(json.dumps({"name": "cisco-catalyst-app", "version": "3.0.0", "status": "installed"}))
                    raise SystemExit(0)

                raise SystemExit(0)
                """,
            )

            credentials_file.write_text(
                textwrap.dedent(
                    """\
                    SPLUNK_CLOUD_STACK="example-stack"
                    ACS_SERVER="https://staging.admin.splunk.com"
                    STACK_TOKEN="token"
                    """
                ),
                encoding="utf-8",
            )

            env = os.environ.copy()
            env["PATH"] = f"{bin_dir}:{env['PATH']}"
            env["ACS_LOG"] = str(acs_log)
            env["SPLUNK_CREDENTIALS_FILE"] = str(credentials_file)

            result = self.run_script(
                "skills/splunk-app-install/scripts/install_app.sh",
                "--source",
                "splunkbase",
                "--app-id",
                "7539",
                "--app-version",
                "3.0.0",
                "--accept-unsupported-platform",
                "--no-update",
                "--no-restart",
                env=env,
            )

            self.assertEqual(result.returncode, 0, msg=result.stdout + result.stderr)

            install_lines = [
                line
                for line in acs_log.read_text(encoding="utf-8").splitlines()
                if "apps install splunkbase" in line
            ]
            install_ids = [
                re.search(r"--splunkbase-id (\d+)", line).group(1)
                for line in install_lines
                if re.search(r"--splunkbase-id (\d+)", line)
            ]
            self.assertEqual(install_ids, ["7538", "7539"])
            self.assertNotIn("--version 3.0.0", install_lines[0])
            self.assertIn("--version 3.0.0", install_lines[1])

    def test_install_app_cloud_update_finds_existing_splunkbase_app_on_later_acs_page(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_path = Path(tmpdir)
            bin_dir = tmp_path / "bin"
            bin_dir.mkdir()
            acs_log = tmp_path / "acs.log"
            credentials_file = tmp_path / "credentials"

            write_executable(
                bin_dir / "acs",
                """\
                #!/usr/bin/env python3
                import json
                import os
                import sys
                from pathlib import Path

                args = sys.argv[1:]
                if args[:2] == ["--format", "structured"]:
                    args = args[2:]
                if args[:2] == ["--server", "https://staging.admin.splunk.com"]:
                    args = args[2:]

                cmd = " ".join(args)
                log_path = Path(os.environ["ACS_LOG"])
                with log_path.open("a", encoding="utf-8") as handle:
                    handle.write(cmd + "\\n")

                if cmd == "config current-stack":
                    print("Stack: example-stack")
                    raise SystemExit(0)
                if cmd == "apps list --splunkbase --count 100 --offset 0":
                    print(json.dumps({"apps": [{"name": f"app-{i}", "splunkbaseID": str(i)} for i in range(100)]}))
                    raise SystemExit(0)

                if cmd == "apps list --splunkbase --count 100 --offset 100":
                    print(json.dumps({"apps": [{"name": "Splunk_AI_Assistant_Cloud", "splunkbaseID": "7245"}]}))
                    raise SystemExit(0)

                if cmd == "apps update Splunk_AI_Assistant_Cloud":
                    print(json.dumps({"name": "Splunk_AI_Assistant_Cloud", "status": "updated"}))
                    raise SystemExit(0)

                if cmd == "apps describe Splunk_AI_Assistant_Cloud":
                    print(json.dumps({"name": "Splunk_AI_Assistant_Cloud", "version": os.environ["MOCK_UPDATED_VERSION"], "status": "updated"}))
                    raise SystemExit(0)

                if cmd.startswith("apps install splunkbase --splunkbase-id 7245"):
                    raise SystemExit(91)

                if cmd == "status current-stack":
                    print(json.dumps({"infrastructure": {"status": "Ready"}, "messages": {"restartRequired": False}}))
                    raise SystemExit(0)

                raise SystemExit(0)
                """,
            )

            credentials_file.write_text(
                textwrap.dedent(
                    """\
                    SPLUNK_PLATFORM="cloud"
                    SPLUNK_CLOUD_STACK="example-stack"
                    ACS_SERVER="https://staging.admin.splunk.com"
                    STACK_TOKEN="token"
                    STACK_USERNAME="stack-user"
                    STACK_PASSWORD="stack-pass"
                    """
                ),
                encoding="utf-8",
            )

            env = os.environ.copy()
            env["PATH"] = f"{bin_dir}:{env['PATH']}"
            registry = json.loads((REPO_ROOT / "skills/shared/app_registry.json").read_text())
            app = next(a for a in registry["apps"] if a["splunkbase_id"] == "7245")
            env["MOCK_UPDATED_VERSION"] = app["latest_release_version"]
            env["ACS_LOG"] = str(acs_log)
            env["SPLUNK_CREDENTIALS_FILE"] = str(credentials_file)

            # The reviewed 2.2.0 pin is no longer reproducible from the public release
            # API and has no current platform evidence, so review public latest instead.
            result = self.run_script(
                "skills/splunk-app-install/scripts/install_app.sh",
                "--source",
                "splunkbase",
                "--app-id",
                "7245",
                "--accept-unverified-release",
                "--update",
                "--no-restart",
                env=env,
            )

            output = result.stdout + result.stderr
            self.assertEqual(result.returncode, 0, msg=output)
            self.assertIn(f"public latest {app['latest_release_version']}", output)
            acs_output = acs_log.read_text(encoding="utf-8")
            self.assertIn("apps list --splunkbase --count 100 --offset 0", acs_output)
            self.assertIn("apps list --splunkbase --count 100 --offset 100", acs_output)
            self.assertIn("apps update Splunk_AI_Assistant_Cloud", acs_output)
            self.assertNotIn("apps install splunkbase --splunkbase-id 7245", acs_output)

    def test_install_app_cloud_update_refuses_mutation_when_app_inventory_is_invalid(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_path = Path(tmpdir)
            bin_dir = tmp_path / "bin"
            bin_dir.mkdir()
            acs_log = tmp_path / "acs.log"
            credentials_file = tmp_path / "credentials"

            write_executable(
                bin_dir / "acs",
                """\
                #!/usr/bin/env python3
                import os
                import sys
                from pathlib import Path

                args = sys.argv[1:]
                if args[:2] == ["--format", "structured"]:
                    args = args[2:]
                if args[:2] == ["--server", "https://staging.admin.splunk.com"]:
                    args = args[2:]
                cmd = " ".join(args)
                with Path(os.environ["ACS_LOG"]).open("a", encoding="utf-8") as handle:
                    handle.write(cmd + "\\n")
                if cmd == "config current-stack":
                    print("Stack: example-stack")
                    raise SystemExit(0)
                if cmd == "apps list --splunkbase --count 100 --offset 0":
                    print("{}")
                    raise SystemExit(0)
                if cmd.startswith(("apps update ", "apps install splunkbase ")):
                    Path(os.environ["MUTATION_MARKER"]).touch()
                raise SystemExit(0)
                """,
            )

            credentials_file.write_text(
                textwrap.dedent(
                    """\
                    SPLUNK_PLATFORM="cloud"
                    SPLUNK_CLOUD_STACK="example-stack"
                    ACS_SERVER="https://staging.admin.splunk.com"
                    STACK_TOKEN="token"
                    STACK_USERNAME="stack-user"
                    STACK_PASSWORD="stack-pass"
                    """
                ),
                encoding="utf-8",
            )
            marker = tmp_path / "mutation-ran"
            env = os.environ.copy()
            env["PATH"] = f"{bin_dir}:{env['PATH']}"
            env["ACS_LOG"] = str(acs_log)
            env["MUTATION_MARKER"] = str(marker)
            env["SPLUNK_CREDENTIALS_FILE"] = str(credentials_file)

            result = self.run_script(
                "skills/splunk-app-install/scripts/install_app.sh",
                "--source",
                "splunkbase",
                "--app-id",
                "7245",
                "--accept-unverified-release",
                "--update",
                "--no-restart",
                env=env,
            )

            output = result.stdout + result.stderr
            self.assertNotEqual(result.returncode, 0, msg=output)
            self.assertIn("Could not observe installed Splunk Cloud apps", output)
            self.assertFalse(marker.exists())

    def test_install_app_prefers_highest_versioned_cached_dependency_package(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_path = Path(tmpdir)
            bin_dir = tmp_path / "bin"
            bin_dir.mkdir()
            acs_log = tmp_path / "acs.log"
            credentials_file = tmp_path / "credentials"
            ta_cache = tmp_path / "ta-cache"
            ta_cache.mkdir()
            older_package = ta_cache / "cisco-catalyst-add-on-for-splunk_1.9.0.tgz"
            newer_package = ta_cache / "cisco-catalyst-add-on-for-splunk_2.4.1.tgz"
            older_package.write_text("older", encoding="utf-8")
            newer_package.write_text("newer", encoding="utf-8")

            write_executable(
                bin_dir / "acs",
                """\
                #!/usr/bin/env python3
                import json
                import os
                import sys
                from pathlib import Path

                args = sys.argv[1:]
                if args[:2] == ["--format", "structured"]:
                    args = args[2:]
                if args[:2] == ["--server", "https://staging.admin.splunk.com"]:
                    args = args[2:]

                cmd = " ".join(args)
                log_path = Path(os.environ["ACS_LOG"])
                with log_path.open("a", encoding="utf-8") as handle:
                    handle.write(cmd + "\\n")

                if cmd == "config current-stack":
                    print("Stack: example-stack")
                    raise SystemExit(0)
                if cmd.startswith("apps install splunkbase --splunkbase-id 7538"):
                    print(json.dumps({"name": "TA_cisco_catalyst", "version": "3.2.44", "status": "installed"}))
                    raise SystemExit(0)

                if cmd.startswith("apps install splunkbase --splunkbase-id 7539"):
                    print(json.dumps({"name": "cisco-catalyst-app", "version": "3.2.20", "status": "installed"}))
                    raise SystemExit(0)

                if cmd == "apps describe TA_cisco_catalyst":
                    print(json.dumps({"name": "TA_cisco_catalyst", "version": "3.2.44", "status": "installed"}))
                    raise SystemExit(0)

                if cmd == "apps describe cisco-catalyst-app":
                    print(json.dumps({"name": "cisco-catalyst-app", "version": "3.2.20", "status": "installed"}))
                    raise SystemExit(0)

                if cmd == "apps list --splunkbase --count 100 --offset 0":
                    print(json.dumps({"apps": []}))
                    raise SystemExit(0)

                if cmd == "status current-stack":
                    print(json.dumps({"infrastructure": {"status": "Ready"}, "messages": {"restartRequired": False}}))
                    raise SystemExit(0)

                raise SystemExit(0)
                """,
            )

            credentials_file.write_text(
                textwrap.dedent(
                    """\
                    SPLUNK_PLATFORM="cloud"
                    SPLUNK_CLOUD_STACK="example-stack"
                    ACS_SERVER="https://staging.admin.splunk.com"
                    STACK_TOKEN="token"
                    STACK_USERNAME="stack-user"
                    STACK_PASSWORD="stack-pass"
                    """
                ),
                encoding="utf-8",
            )

            env = os.environ.copy()
            env["PATH"] = f"{bin_dir}:{env['PATH']}"
            env["ACS_LOG"] = str(acs_log)
            env["SPLUNK_CREDENTIALS_FILE"] = str(credentials_file)
            env["TA_CACHE"] = str(ta_cache)

            result = self.run_script(
                "skills/splunk-app-install/scripts/install_app.sh",
                "--source",
                "splunkbase",
                "--app-id",
                "7539",
                "--accept-unsupported-platform",
                "--no-update",
                "--no-restart",
                env=env,
            )

            output = result.stdout + result.stderr
            self.assertEqual(result.returncode, 0, msg=output)
            self.assertIn(
                f"Installing required companion app Cisco Catalyst Add-on for Splunk from {newer_package.resolve()}",
                output,
            )
            self.assertNotIn(
                f"Installing required companion app Cisco Catalyst Add-on for Splunk from {older_package.resolve()}",
                output,
            )


    def test_install_app_remote_splunkbase_download_stages_package_on_enterprise_target(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_path = Path(tmpdir)
            bin_dir = tmp_path / "bin"
            bin_dir.mkdir()
            credentials_file = tmp_path / "credentials"
            ta_cache = tmp_path / "ta-cache"
            ta_cache.mkdir()
            curl_log = tmp_path / "curl.log"
            sshpass_log = tmp_path / "sshpass.log"

            write_executable(
                bin_dir / "curl",
                """\
                #!/usr/bin/env python3
                import io
                import json
                import os
                import sys
                import tarfile
                from pathlib import Path
                from urllib.parse import urlparse

                args = sys.argv[1:]
                url = ""
                method = "GET"
                output_target = None
                cookie_target = None
                write_format = ""

                i = 0
                while i < len(args):
                    arg = args[i]
                    if arg == "-X" and i + 1 < len(args):
                        method = args[i + 1]
                        i += 2
                        continue
                    if arg == "-o" and i + 1 < len(args):
                        output_target = args[i + 1]
                        i += 2
                        continue
                    if arg == "-c" and i + 1 < len(args):
                        cookie_target = args[i + 1]
                        i += 2
                        continue
                    if arg == "-w" and i + 1 < len(args):
                        write_format = args[i + 1]
                        i += 2
                        continue
                    if arg.startswith("http://") or arg.startswith("https://"):
                        url = arg
                    i += 1

                with Path(os.environ["CURL_LOG"]).open("a", encoding="utf-8") as handle:
                    handle.write(" ".join(args) + "\\n")

                def emit_text(body: str = "", code: int | None = None, effective_url: str = "") -> None:
                    if output_target and output_target != "/dev/null" and body:
                        Path(output_target).write_text(body, encoding="utf-8")
                    elif body and output_target != "/dev/null":
                        sys.stdout.write(body)

                    if write_format and code is not None:
                        rendered = bytes(write_format, "utf-8").decode("unicode_escape")
                        rendered = rendered.replace("%{http_code}", str(code)).replace(
                            "%{url_effective}", effective_url
                        )
                        sys.stdout.write(rendered)
                    raise SystemExit(0)

                path = urlparse(url).path

                if path.endswith("/services/auth/login"):
                    emit_text("<response><sessionKey>test-session</sessionKey></response>")

                if "/api/account:login" in path:
                    if cookie_target:
                        Path(cookie_target).write_text(
                            "# Netscape HTTP Cookie File\\n"
                            ".splunkbase.splunk.com\\tTRUE\\t/\\tFALSE\\t0\\tsessionid\\tdummy-session\\n",
                            encoding="utf-8",
                        )
                    emit_text("<response><id>sb-session</id></response>", code=200)

                if "/api/v1/app/99999/release" in path:
                    emit_text(json.dumps([{"name": "1.2.3", "filename": "remote-test-app_123.tgz"}]))

                if "/app/99999/release/1.2.3/download" in path:
                    buffer = io.BytesIO()
                    payload = b"[launcher]\\nversion = 1.2.3\\n"
                    with tarfile.open(fileobj=buffer, mode="w:gz") as archive:
                        info = tarfile.TarInfo("remote_test_app/default/app.conf")
                        info.size = len(payload)
                        archive.addfile(info, io.BytesIO(payload))
                    if not output_target:
                        raise SystemExit(1)
                    Path(output_target).write_bytes(buffer.getvalue())
                    emit_text(
                        "",
                        code=200,
                        effective_url=(
                            "https://cdn.splunkbase.invalid/remote-test-app_123.tgz"
                            "?X-Amz-Credential=secret-user&X-Amz-Signature=secret-signature"
                        ),
                    )

                if path.endswith("/services/apps/local") and method == "POST":
                    emit_text(json.dumps({"entry": [{"name": "remote_test_app"}]}), code=201)

                if "/services/apps/local/remote_test_app" in path:
                    emit_text(
                        json.dumps(
                            {
                                "entry": [
                                    {
                                        "name": "remote_test_app",
                                        "content": {"version": "1.2.3"},
                                    }
                                ]
                            }
                        ),
                        code=200,
                    )

                emit_text("", code=200)
                """,
            )
            write_executable(
                bin_dir / "sshpass",
                """\
                #!/usr/bin/env bash
                printf '%s\n' "$*" >> "${SSHPASS_LOG}"
                exit 0
                """,
            )
            write_executable(
                bin_dir / "nc",
                """\
                #!/usr/bin/env bash
                exit 0
                """,
            )

            credentials_file.write_text(
                textwrap.dedent(
                    """\
                    SPLUNK_PROFILE="onprem"
                    SB_USER="sb-user"
                    SB_PASS="sb-pass"
                    PROFILE_onprem__SPLUNK_PLATFORM="enterprise"
                    PROFILE_onprem__SPLUNK_TARGET_ROLE="search-tier"
                    PROFILE_onprem__SPLUNK_HOST="192.0.2.5"
                    PROFILE_onprem__SPLUNK_SEARCH_API_URI="https://${SPLUNK_HOST}:8089"
                    PROFILE_onprem__SPLUNK_URI="${SPLUNK_SEARCH_API_URI}"
                    PROFILE_onprem__SPLUNK_USER="splunk"
                    PROFILE_onprem__SPLUNK_PASS="Intersight01!"
                    PROFILE_onprem__SPLUNK_SSH_HOST="${SPLUNK_HOST}"
                    PROFILE_onprem__SPLUNK_SSH_PORT="22"
                    PROFILE_onprem__SPLUNK_SSH_USER="splunk"
                    PROFILE_onprem__SPLUNK_SSH_PASS="Intersight01!"
                    PROFILE_onprem__SPLUNK_SSH_ALLOW_TOFU="true"
                    """
                ),
                encoding="utf-8",
            )

            env = os.environ.copy()
            env["PATH"] = f"{bin_dir}:{env['PATH']}"
            env["SPLUNK_CREDENTIALS_FILE"] = str(credentials_file)
            env["TA_CACHE"] = str(ta_cache)
            env["CURL_LOG"] = str(curl_log)
            env["SSHPASS_LOG"] = str(sshpass_log)

            result = self.run_script(
                "skills/splunk-app-install/scripts/install_app.sh",
                "--source",
                "splunkbase",
                "--app-id",
                "99999",
                "--app-version",
                "1.2.3",
                "--accept-unverified-release",
                "--accept-unsupported-platform",
                "--no-update",
                "--no-restart",
                env=env,
            )

            output = result.stdout + result.stderr
            self.assertEqual(result.returncode, 0, msg=output)
            self.assertIn("Resolved version: 1.2.3", output)
            self.assertIn("Downloading app 99999 v1.2.3 from Splunkbase...", output)
            self.assertIn("Source URL: https://splunkbase.splunk.com/app/99999/release/1.2.3/download/", output)
            self.assertIn("Resolved URL: https://cdn.splunkbase.invalid/remote-test-app_123.tgz", output)
            self.assertNotIn("X-Amz-Credential", output)
            self.assertNotIn("secret-signature", output)
            self.assertIn("Copying package to splunk@192.0.2.5:/tmp/", output)
            self.assertIn("Installing staged package from /tmp/", output)
            self.assertIn("Version: 1.2.3", output)
            self.assertTrue((ta_cache / "remote-test-app_123.tgz").exists())

            curl_text = curl_log.read_text(encoding="utf-8")
            self.assertIn("https://splunkbase.splunk.com/api/account:login", curl_text)
            self.assertIn("https://splunkbase.splunk.com/api/v1/app/99999/release/", curl_text)
            self.assertIn("https://192.0.2.5:8089/services/apps/local", curl_text)
            self.assertIn("filename=true", curl_text)
            self.assertIn("name=/tmp/", curl_text)

            sshpass_text = sshpass_log.read_text(encoding="utf-8")
            self.assertIn("-d 3 scp", sshpass_text)
            self.assertNotIn("-f ", sshpass_text)
            self.assertIn("scp", sshpass_text)
            self.assertIn("splunk@192.0.2.5:/tmp/", sshpass_text)
            self.assertIn("ssh", sshpass_text)

    def test_install_app_reports_download_failure_without_unbound_cookie_trap(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_path = Path(tmpdir)
            bin_dir = tmp_path / "bin"
            bin_dir.mkdir()
            credentials_file = tmp_path / "credentials"
            ta_cache = tmp_path / "ta-cache"
            ta_cache.mkdir()

            write_executable(
                bin_dir / "curl",
                """\
                #!/usr/bin/env python3
                import json
                import sys
                from pathlib import Path
                from urllib.parse import urlparse

                args = sys.argv[1:]
                url = ""
                output_target = None
                cookie_target = None
                write_format = ""

                i = 0
                while i < len(args):
                    arg = args[i]
                    if arg == "-o" and i + 1 < len(args):
                        output_target = args[i + 1]
                        i += 2
                        continue
                    if arg == "-c" and i + 1 < len(args):
                        cookie_target = args[i + 1]
                        i += 2
                        continue
                    if arg == "-w" and i + 1 < len(args):
                        write_format = args[i + 1]
                        i += 2
                        continue
                    if arg.startswith("http://") or arg.startswith("https://"):
                        url = arg
                    i += 1

                def emit(body: str = "", code: int | None = None, effective_url: str = "") -> None:
                    if output_target and output_target != "/dev/null" and body:
                        Path(output_target).write_text(body, encoding="utf-8")
                    elif body:
                        sys.stdout.write(body)

                    if write_format and code is not None:
                        rendered = bytes(write_format, "utf-8").decode("unicode_escape")
                        rendered = rendered.replace("%{http_code}", str(code)).replace(
                            "%{url_effective}", effective_url
                        )
                        sys.stdout.write(rendered)
                    raise SystemExit(0)

                path = urlparse(url).path

                if "/api/account:login" in path:
                    if cookie_target:
                        Path(cookie_target).write_text(
                            "# Netscape HTTP Cookie File\\n"
                            ".splunkbase.splunk.com\\tTRUE\\t/\\tFALSE\\t0\\tsessionid\\tdummy-session\\n",
                            encoding="utf-8",
                        )
                    emit("<response><id>sb-session</id></response>", code=200)

                if "/api/v1/app/99997/release/" in path:
                    emit(json.dumps([{"name": "1.2.3", "filename": "broken-test-app_123.tgz"}]))

                if "/app/99997/release/1.2.3/download/" in path:
                    emit("", code=403, effective_url="https://cdn.splunkbase.invalid/broken-test-app_123.tgz")

                emit("", code=200)
                """,
            )

            credentials_file.write_text(
                textwrap.dedent(
                    """\
                    SB_USER="sb-user"
                    SB_PASS="sb-pass"
                    """
                ),
                encoding="utf-8",
            )

            env = os.environ.copy()
            env["PATH"] = f"{bin_dir}:{env['PATH']}"
            env["SPLUNK_CREDENTIALS_FILE"] = str(credentials_file)
            env["TA_CACHE"] = str(ta_cache)

            result = self.run_script(
                "skills/splunk-app-install/scripts/install_app.sh",
                "--source",
                "splunkbase",
                "--app-id",
                "99997",
                "--app-version",
                "1.2.3",
                "--accept-unverified-release",
                "--accept-unsupported-platform",
                "--no-update",
                "--no-restart",
                env=env,
            )

            output = result.stdout + result.stderr
            self.assertEqual(result.returncode, 1, msg=output)
            self.assertIn("Resolved version: 1.2.3", output)
            self.assertIn("Downloading app 99997 v1.2.3 from Splunkbase...", output)
            self.assertIn("ERROR: Failed to download Splunkbase app 99997 version 1.2.3.", output)
            self.assertIn("ERROR: Splunkbase download failed.", output)
            self.assertIn(
                "Splunkbase denied download access for this app (HTTP 403). Confirm the Splunkbase account is entitled to the requested app.",
                output,
            )
            self.assertNotIn("cookie_file: unbound variable", output)
            self.assertNotIn("response_file: unbound variable", output)


    def test_install_app_reuses_only_checksum_verified_splunkbase_cache(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_path = Path(tmpdir)
            bin_dir = tmp_path / "bin"
            bin_dir.mkdir()
            credentials_file = tmp_path / "credentials"
            ta_cache = tmp_path / "ta-cache"
            ta_cache.mkdir()
            curl_log = tmp_path / "curl.log"
            sshpass_log = tmp_path / "sshpass.log"
            cached_package = ta_cache / "remote-test-app_123.tgz"

            package_root = tmp_path / "pkg-root" / "remote_test_app" / "default"
            package_root.mkdir(parents=True)
            (package_root / "app.conf").write_text("[launcher]\nversion = 1.2.3\n", encoding="utf-8")
            with tarfile.open(cached_package, "w:gz") as archive:
                archive.add(package_root.parent.parent / "remote_test_app", arcname="remote_test_app")
            cached_sha256 = hashlib.sha256(cached_package.read_bytes()).hexdigest()

            write_executable(
                bin_dir / "curl",
                """\
                #!/usr/bin/env python3
                import json
                import os
                import sys
                from pathlib import Path
                from urllib.parse import urlparse

                args = sys.argv[1:]
                url = ""
                method = "GET"
                output_target = None
                write_format = ""

                i = 0
                while i < len(args):
                    arg = args[i]
                    if arg == "-X" and i + 1 < len(args):
                        method = args[i + 1]
                        i += 2
                        continue
                    if arg == "-o" and i + 1 < len(args):
                        output_target = args[i + 1]
                        i += 2
                        continue
                    if arg == "-w" and i + 1 < len(args):
                        write_format = args[i + 1]
                        i += 2
                        continue
                    if arg.startswith("http://") or arg.startswith("https://"):
                        url = arg
                    i += 1

                with Path(os.environ["CURL_LOG"]).open("a", encoding="utf-8") as handle:
                    handle.write(" ".join(args) + "\\n")

                def emit(body: str = "", code: int | None = None) -> None:
                    if output_target and output_target != "/dev/null" and body:
                        Path(output_target).write_text(body, encoding="utf-8")
                    elif body and output_target != "/dev/null":
                        sys.stdout.write(body)
                    if write_format and code is not None:
                        rendered = bytes(write_format, "utf-8").decode("unicode_escape")
                        rendered = rendered.replace("%{http_code}", str(code))
                        sys.stdout.write(rendered)
                    raise SystemExit(0)

                path = urlparse(url).path

                if path.endswith("/services/auth/login"):
                    emit("<response><sessionKey>test-session</sessionKey></response>")

                if "/api/v1/app/99998/release" in path:
                    emit(json.dumps([{"name": "1.2.3", "filename": "remote-test-app_123.tgz"}]))

                if path.endswith("/services/apps/local") and method == "POST":
                    emit(json.dumps({"entry": [{"name": "remote_test_app"}]}), code=201)

                if "/services/apps/local/remote_test_app" in path:
                    emit(
                        json.dumps(
                            {"entry": [{"name": "remote_test_app", "content": {"version": "1.2.3"}}]}
                        ),
                        code=200,
                    )

                emit("", code=200)
                """,
            )
            write_executable(
                bin_dir / "sshpass",
                """\
                #!/usr/bin/env bash
                printf '%s\n' "$*" >> "${SSHPASS_LOG}"
                exit 0
                """,
            )
            write_executable(
                bin_dir / "nc",
                """\
                #!/usr/bin/env bash
                exit 0
                """,
            )

            credentials_file.write_text(
                textwrap.dedent(
                    """\
                    SPLUNK_PROFILE="onprem"
                    SB_USER="sb-user"
                    SB_PASS="sb-pass"
                    PROFILE_onprem__SPLUNK_PLATFORM="enterprise"
                    PROFILE_onprem__SPLUNK_TARGET_ROLE="search-tier"
                    PROFILE_onprem__SPLUNK_HOST="192.0.2.5"
                    PROFILE_onprem__SPLUNK_SEARCH_API_URI="https://${SPLUNK_HOST}:8089"
                    PROFILE_onprem__SPLUNK_URI="${SPLUNK_SEARCH_API_URI}"
                    PROFILE_onprem__SPLUNK_USER="splunk"
                    PROFILE_onprem__SPLUNK_PASS="Intersight01!"
                    PROFILE_onprem__SPLUNK_SSH_HOST="${SPLUNK_HOST}"
                    PROFILE_onprem__SPLUNK_SSH_PORT="22"
                    PROFILE_onprem__SPLUNK_SSH_USER="splunk"
                    PROFILE_onprem__SPLUNK_SSH_PASS="Intersight01!"
                    PROFILE_onprem__SPLUNK_SSH_ALLOW_TOFU="true"
                    """
                ),
                encoding="utf-8",
            )

            env = os.environ.copy()
            env["PATH"] = f"{bin_dir}:{env['PATH']}"
            env["SPLUNK_CREDENTIALS_FILE"] = str(credentials_file)
            env["TA_CACHE"] = str(ta_cache)
            env["CURL_LOG"] = str(curl_log)
            env["SSHPASS_LOG"] = str(sshpass_log)

            unverified_cache = self.run_script(
                "skills/splunk-app-install/scripts/install_app.sh",
                "--source",
                "splunkbase",
                "--app-id",
                "99998",
                "--app-version",
                "1.2.3",
                "--accept-unverified-release",
                "--accept-unsupported-platform",
                "--no-update",
                "--no-restart",
                env=env,
            )
            unverified_output = unverified_cache.stdout + unverified_cache.stderr
            self.assertEqual(unverified_cache.returncode, 1, msg=unverified_output)
            self.assertIn("Ignoring unverified cached package and redownloading exact Splunkbase release", unverified_output)
            self.assertIn("Failed to authenticate to Splunkbase", unverified_output)
            curl_log.unlink()

            result = self.run_script(
                "skills/splunk-app-install/scripts/install_app.sh",
                "--source",
                "splunkbase",
                "--app-id",
                "99998",
                "--app-version",
                "1.2.3",
                "--expected-sha256",
                cached_sha256,
                "--accept-unverified-release",
                "--accept-unsupported-platform",
                "--no-update",
                "--no-restart",
                env=env,
            )

            output = result.stdout + result.stderr
            self.assertEqual(result.returncode, 0, msg=output)
            self.assertIn("Resolved version: 1.2.3", output)
            self.assertIn(f"Using SHA-256-verified cached package: {cached_package}", output)
            self.assertNotIn("Authenticated to Splunkbase", output)
            self.assertNotIn("Downloading app 99998 v1.2.3 from Splunkbase...", output)
            self.assertIn("Copying package to splunk@192.0.2.5:/tmp/", output)
            self.assertIn("Installing staged package from /tmp/", output)
            self.assertIn("Version: 1.2.3", output)

            curl_text = curl_log.read_text(encoding="utf-8")
            self.assertIn("https://splunkbase.splunk.com/api/v1/app/99998/release/", curl_text)
            self.assertNotIn("https://splunkbase.splunk.com/api/account:login", curl_text)
            self.assertNotIn("/app/99998/release/1.2.3/download/", curl_text)
            self.assertIn("https://192.0.2.5:8089/services/apps/local", curl_text)

            sshpass_text = sshpass_log.read_text(encoding="utf-8")
            self.assertIn("-d 3 scp", sshpass_text)
            self.assertNotIn("-f ", sshpass_text)
            self.assertIn("scp", sshpass_text)
            self.assertIn("ssh", sshpass_text)


    def test_install_app_warns_for_known_unsupported_role_but_continues(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_path = Path(tmpdir)
            package_file = tmp_path / "itsi_4.20.0.tgz"
            write_splunk_package(package_file, "SA-ITOA", "4.20.0")
            env = self._build_mock_install_env(
                tmp_path,
                app_name="SA-ITOA",
                app_version="4.20.0",
                target_role="universal-forwarder",
            )

            result = self.run_script(
                "skills/splunk-app-install/scripts/install_app.sh",
                "--source",
                "local",
                "--file",
                str(package_file),
                "--accept-unsupported-platform",
                "--no-update",
                "--no-restart",
                env=env,
            )

            output = result.stdout + result.stderr
            self.assertEqual(result.returncode, 0, msg=output)
            self.assertIn("not modeled for role 'universal-forwarder'", output)
            self.assertIn("search-time knowledge objects", output)


    def test_install_app_skips_role_warning_for_supported_role(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_path = Path(tmpdir)
            package_file = tmp_path / "cisco-catalyst-add-on-for-splunk_1.0.0.tgz"
            write_splunk_package(package_file, "TA_cisco_catalyst", "1.0.0")
            env = self._build_mock_install_env(
                tmp_path,
                app_name="TA_cisco_catalyst",
                app_version="1.0.0",
                target_role="heavy-forwarder",
            )

            result = self.run_script(
                "skills/splunk-app-install/scripts/install_app.sh",
                "--source",
                "local",
                "--file",
                str(package_file),
                "--accept-unsupported-platform",
                "--no-update",
                "--no-restart",
                env=env,
            )

            output = result.stdout + result.stderr
            self.assertEqual(result.returncode, 0, msg=output)
            self.assertNotIn("not modeled for role", output)


    def test_install_app_reports_missing_role_metadata_for_unknown_package(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_path = Path(tmpdir)
            package_file = tmp_path / "unknown-app.tgz"
            write_splunk_package(package_file, "unknown_app", "1.0.0")
            env = self._build_mock_install_env(
                tmp_path,
                app_name="unknown_app",
                app_version="1.0.0",
                target_role="heavy-forwarder",
            )

            result = self.run_script(
                "skills/splunk-app-install/scripts/install_app.sh",
                "--source",
                "local",
                "--file",
                str(package_file),
                "--no-update",
                "--no-restart",
                env=env,
            )

            output = result.stdout + result.stderr
            self.assertEqual(result.returncode, 0, msg=output)
            self.assertIn("No deployment-role metadata found for the requested package", output)


    def test_install_app_returns_nonzero_on_http_failure_without_error_payload(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_path = Path(tmpdir)
            bin_dir = tmp_path / "bin"
            bin_dir.mkdir()
            credentials_file = tmp_path / "credentials"
            package_file = tmp_path / "fake-app.tgz"
            write_splunk_package(package_file, "fake_app", "1.0.0")

            write_executable(
                bin_dir / "curl",
                """\
                #!/usr/bin/env python3
                import sys

                args = " ".join(sys.argv[1:])
                if "/services/auth/login" in args and "-d @-" in args:
                    sys.stdout.write("<response><sessionKey>test-session</sessionKey></response>")
                elif "/services/apps/local" in args and "%{http_code}" in args:
                    sys.stdout.write("\\n401")
                raise SystemExit(0)
                """,
            )

            credentials_file.write_text(
                textwrap.dedent(
                    """\
                    SPLUNK_SEARCH_API_URI="https://localhost:8089"
                    SPLUNK_USER="user"
                    SPLUNK_PASS="pass"
                    """
                ),
                encoding="utf-8",
            )

            env = os.environ.copy()
            env["PATH"] = f"{bin_dir}:{env['PATH']}"
            env["SPLUNK_CREDENTIALS_FILE"] = str(credentials_file)

            result = self.run_script(
                "skills/splunk-app-install/scripts/install_app.sh",
                "--source",
                "local",
                "--file",
                str(package_file),
                "--no-update",
                "--no-restart",
                env=env,
            )

            self.assertEqual(result.returncode, 1, msg=result.stdout + result.stderr)
            self.assertIn("Installation failed (HTTP 401)", result.stdout + result.stderr)
            self.assertNotIn("Skipping Splunk restart", result.stdout)


    def test_install_app_fails_closed_on_timeout_even_when_app_is_present(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_path = Path(tmpdir)
            bin_dir = tmp_path / "bin"
            bin_dir.mkdir()
            credentials_file = tmp_path / "credentials"
            package_file = tmp_path / "splunk-mcp-server_110.tgz"
            state_file = tmp_path / "installed.flag"
            write_splunk_package(package_file, "Splunk_MCP_Server", "1.1.0")

            write_executable(
                bin_dir / "curl",
                """\
                #!/usr/bin/env python3
                import json
                import os
                import sys
                from pathlib import Path
                from urllib.parse import urlparse

                app_name = "Splunk_MCP_Server"
                app_version = "1.1.0"
                state_file = Path(os.environ["MOCK_INSTALL_STATE"])
                args = sys.argv[1:]
                method = "GET"
                url = ""
                write_code = False
                output_target = None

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
                    if arg == "-o" and i + 1 < len(args):
                        output_target = args[i + 1]
                        i += 2
                        continue
                    if "%{http_code}" in arg:
                        write_code = True
                    if arg.startswith("http://") or arg.startswith("https://"):
                        url = arg
                    i += 1

                path = urlparse(url).path

                if "/services/auth/login" in path:
                    out("<response><sessionKey>test-session</sessionKey></response>")

                if path.endswith("/services/apps/local") and method == "POST":
                    state_file.write_text("installed", encoding="utf-8")
                    raise SystemExit(28)

                if f"/services/apps/local/{app_name}" in path:
                    if output_target == "/dev/null" and write_code:
                        out(code=200 if state_file.exists() else 404)
                    if state_file.exists():
                        out(
                            json.dumps({"entry": [{"name": app_name, "content": {"version": app_version}}]}),
                            200 if write_code else None,
                        )
                    out(json.dumps({"entry": []}), 404 if write_code else None)

                out("", 200)
                """,
            )
            write_executable(
                bin_dir / "nc",
                """\
                #!/usr/bin/env bash
                exit 0
                """,
            )

            credentials_file.write_text(
                textwrap.dedent(
                    """\
                    SPLUNK_SEARCH_API_URI="https://localhost:8089"
                    SPLUNK_USER="user"
                    SPLUNK_PASS="pass"
                    """
                ),
                encoding="utf-8",
            )

            env = os.environ.copy()
            env["PATH"] = f"{bin_dir}:{env['PATH']}"
            env["SPLUNK_CREDENTIALS_FILE"] = str(credentials_file)
            env["MOCK_INSTALL_STATE"] = str(state_file)

            result = self.run_script(
                "skills/splunk-app-install/scripts/install_app.sh",
                "--source",
                "local",
                "--file",
                str(package_file),
                "--no-update",
                "--no-restart",
                "--accept-unsupported-platform",
                "--accept-nonproduction-package",
                env=env,
            )

            output = result.stdout + result.stderr
            self.assertNotEqual(result.returncode, 0, msg=output)
            self.assertIn(
                "Install request did not finish cleanly; any observed app presence does not prove",
                output,
            )
            self.assertIn("HANDOFF: Verify the expected app ID and version", output)
            self.assertIn("Skipping Splunk restart (--no-restart)", output)


    def test_install_app_help_does_not_require_profile_selection(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_path = Path(tmpdir)
            credentials_file = tmp_path / "credentials"

            credentials_file.write_text(
                textwrap.dedent(
                    """\
                    PROFILE_cloud__SPLUNK_PLATFORM="cloud"
                    PROFILE_cloud__SPLUNK_SEARCH_API_URI="https://stack.stg.splunkcloud.com:8089"
                    PROFILE_cloud__SPLUNK_CLOUD_STACK="stack"
                    PROFILE_onprem__SPLUNK_PLATFORM="enterprise"
                    PROFILE_onprem__SPLUNK_SEARCH_API_URI="https://onprem.example.com:8089"
                    """
                ),
                encoding="utf-8",
            )

            env = os.environ.copy()
            env["SPLUNK_CREDENTIALS_FILE"] = str(credentials_file)

            result = self.run_script(
                "skills/splunk-app-install/scripts/install_app.sh",
                "--help",
                env=env,
            )

            output = result.stdout + result.stderr
            self.assertEqual(result.returncode, 0, msg=output)
            self.assertIn("Usage:", result.stdout)
            self.assertNotIn("Multiple credential profiles are defined", output)


    def test_install_app_uses_deployer_bundle_for_search_head_cluster_targets(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_path = Path(tmpdir)
            bin_dir = tmp_path / "bin"
            bin_dir.mkdir()
            credentials_file = tmp_path / "credentials"
            package_root = tmp_path / "package-root" / "TestApp" / "default"
            package_root.mkdir(parents=True)
            (package_root / "app.conf").write_text(
                "[package]\nid = TestApp\n\n"
                "[launcher]\nversion = 1.0.0\n\n"
                "[ui]\nis_visible = false\n",
                encoding="utf-8",
            )
            package_file = tmp_path / "TestApp.tgz"
            apply_log = tmp_path / "bundle-apply.log"
            splunk_home = tmp_path / "splunk"
            (splunk_home / "bin").mkdir(parents=True)

            with tarfile.open(package_file, "w:gz") as archive:
                archive.add(package_root.parent.parent / "TestApp", arcname="TestApp")

            write_executable(
                bin_dir / "curl",
                """\
                #!/usr/bin/env python3
                import json
                import sys
                from urllib.parse import urlparse

                args = sys.argv[1:]
                url = ""
                output_target = None
                write_format = ""
                i = 0
                while i < len(args):
                    arg = args[i]
                    if arg == "-o" and i + 1 < len(args):
                        output_target = args[i + 1]
                        i += 2
                        continue
                    if arg == "-w" and i + 1 < len(args):
                        write_format = args[i + 1]
                        i += 2
                        continue
                    if arg.startswith("http://") or arg.startswith("https://"):
                        url = arg
                    i += 1

                path = urlparse(url).path
                if path.endswith("/services/auth/login"):
                    sys.stdout.write("<response><sessionKey>test-session</sessionKey></response>")
                    raise SystemExit(0)
                if "/services/apps/local/TestApp" in path:
                    if output_target == "/dev/null" and "%{http_code}" in write_format:
                        sys.stdout.write("200")
                    else:
                        sys.stdout.write(
                            json.dumps({"entry": [{"name": "TestApp", "content": {"version": "1.0.0"}}]})
                        )
                        if "%{http_code}" in write_format:
                            sys.stdout.write("\\n200")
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

            credentials_file.write_text(
                textwrap.dedent(
                    """\
                    SPLUNK_PLATFORM="enterprise"
                    SPLUNK_TARGET_ROLE="search-tier"
                    SPLUNK_SEARCH_API_URI="https://localhost:8089"
                    SPLUNK_URI="${SPLUNK_SEARCH_API_URI}"
                    SPLUNK_USER="user"
                    SPLUNK_PASS="pass"
                    SPLUNK_DEPLOYER_PROFILE="deployer"
                    PROFILE_deployer__SPLUNK_PLATFORM="enterprise"
                    PROFILE_deployer__SPLUNK_SEARCH_API_URI="https://localhost:8089"
                    PROFILE_deployer__SPLUNK_URI="${PROFILE_deployer__SPLUNK_SEARCH_API_URI}"
                    PROFILE_deployer__SPLUNK_USER="user"
                    PROFILE_deployer__SPLUNK_PASS="pass"
                    """
                ),
                encoding="utf-8",
            )

            env = os.environ.copy()
            env["PATH"] = f"{bin_dir}:{env['PATH']}"
            env["SPLUNK_CREDENTIALS_FILE"] = str(credentials_file)
            env["SPLUNK_HOME"] = str(splunk_home)
            env["SPLUNK_LOCAL_SUDO"] = "false"
            env["SPLUNK_BUNDLE_OS_USER"] = getpass.getuser()
            env["BUNDLE_APPLY_LOG"] = str(apply_log)

            result = self.run_script(
                "skills/splunk-app-install/scripts/install_app.sh",
                "--source",
                "local",
                "--file",
                str(package_file),
                "--no-update",
                "--no-restart",
                env=env,
            )

            output = result.stdout + result.stderr
            self.assertEqual(result.returncode, 0, msg=output)
            self.assertIn("deployer bundle delivery", output)
            self.assertTrue(
                (splunk_home / "etc" / "shcluster" / "apps" / "TestApp" / "default" / "app.conf").exists()
            )
            self.assertIn("apply shcluster-bundle", apply_log.read_text(encoding="utf-8"))


    def test_cloud_uninstall_script_no_longer_uses_top_level_local_keyword(self):
        script_text = (REPO_ROOT / "skills/splunk-app-install/scripts/uninstall_app.sh").read_text(encoding="utf-8")
        self.assertNotIn("local delete_code", script_text)


    def test_single_app_install_and_uninstall_bind_http_200_to_exact_app_records(self):
        install_text = (
            REPO_ROOT / "skills/splunk-app-install/scripts/install_app.sh"
        ).read_text(encoding="utf-8")
        uninstall_text = (
            REPO_ROOT / "skills/splunk-app-install/scripts/uninstall_app.sh"
        ).read_text(encoding="utf-8")

        self.assertIn('rest_observe_app "${sk}" "${uri}" "${app}"', install_text)
        self.assertIn('rest_observe_app "${sk}" "${uri}" "${app}"', uninstall_text)
        self.assertIn(
            'rest_get_app_version "${SK}" "${SPLUNK_URI}" "${app_name}"',
            install_text,
        )
        self.assertNotIn('-o /dev/null -w "%{http_code}"', install_text)
        self.assertNotIn('-o /dev/null -w "%{http_code}"', uninstall_text)


    def test_install_app_defaults_known_splunkbase_apps_to_repo_verified_release(self):
        script_text = (REPO_ROOT / "skills/splunk-app-install/scripts/install_app.sh").read_text(encoding="utf-8")
        self.assertNotIn("App version (leave blank for latest):", script_text)
        self.assertNotIn("Pin a specific Splunkbase version (default: latest)", script_text)
        self.assertIn("default: repo-verified", script_text)
        self.assertIn("use the repo-verified release for known apps (default)", script_text)
        self.assertIn("--accept-unverified-release", script_text)
        self.assertIn("pin the registry-recorded public latest", script_text)
        self.assertIn("--app-version is also required", script_text)


    def test_cloud_batch_uninstall_returns_nonzero_when_failures_cannot_be_verified(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_path = Path(tmpdir)
            bin_dir = tmp_path / "bin"
            bin_dir.mkdir()
            credentials_file = tmp_path / "credentials"

            write_executable(
                bin_dir / "acs",
                """\
                #!/usr/bin/env python3
                import sys

                args = sys.argv[1:]
                cmd = " ".join(args)

                if "config current-stack" in cmd:
                    print("Stack: example-stack")
                    raise SystemExit(0)
                if "apps describe bad-app" in cmd:
                    print('{"name":"bad-app","version":"9.9.9","status":"installed"}')
                    raise SystemExit(0)
                if "apps uninstall bad-app" in cmd:
                    print("boom", file=sys.stderr)
                    raise SystemExit(2)
                raise SystemExit(0)
                """,
            )
            write_executable(
                bin_dir / "curl",
                """\
                #!/usr/bin/env python3
                raise SystemExit(0)
                """,
            )

            credentials_file.write_text(
                textwrap.dedent(
                    """\
                    SPLUNK_PLATFORM="cloud"
                    SPLUNK_CLOUD_STACK="example-stack"
                    ACS_SERVER="https://staging.admin.splunk.com"
                    STACK_TOKEN="token"
                    SPLUNK_SEARCH_API_URI="https://example-stack.splunkcloud.com:8089"
                    SPLUNK_USER="user"
                    SPLUNK_PASS="pass"
                    """
                ),
                encoding="utf-8",
            )

            env = os.environ.copy()
            env["PATH"] = f"{bin_dir}:{env['PATH']}"
            env["SPLUNK_CREDENTIALS_FILE"] = str(credentials_file)

            result = self.run_script(
                "skills/shared/scripts/cloud_batch_uninstall.sh",
                "--no-restart",
                "--yes",
                "--verify-attempts",
                "1",
                "bad-app",
                env=env,
            )

            self.assertEqual(result.returncode, 1, msg=result.stdout + result.stderr)
            self.assertIn("stopping additional mutations", (result.stdout + result.stderr).lower())


    def test_cloud_batch_uninstall_resolves_search_uri_from_cloud_only_credentials(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_path = Path(tmpdir)
            bin_dir = tmp_path / "bin"
            bin_dir.mkdir()
            credentials_file = tmp_path / "credentials"
            acs_log = tmp_path / "acs.log"
            curl_log = tmp_path / "curl.log"
            uninstall_state = tmp_path / "uninstalled.flag"

            write_executable(
                bin_dir / "acs",
                """\
                #!/usr/bin/env python3
                import json
                import os
                import sys
                from pathlib import Path

                log_path = Path(os.environ["ACS_LOG"])
                state_path = Path(os.environ["UNINSTALL_STATE"])
                cmd = " ".join(sys.argv[1:])
                with log_path.open("a", encoding="utf-8") as handle:
                    handle.write(cmd + "\\n")

                if "config current-stack" in cmd:
                    print("Stack: example-stack")
                    print("Current Search Head: shc1")
                    raise SystemExit(0)

                if "apps describe example_app" in cmd:
                    if state_path.exists():
                        print("app not found", file=sys.stderr)
                        raise SystemExit(1)
                    print(json.dumps({"name": "example_app", "version": "1.2.3", "status": "installed"}))
                    raise SystemExit(0)
                if "apps uninstall example_app" in cmd:
                    state_path.touch()
                    raise SystemExit(0)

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

                log_path = Path(os.environ["CURL_LOG"])
                state_path = Path(os.environ["UNINSTALL_STATE"])
                args = sys.argv[1:]
                url = ""
                output_target = None
                write_code = False

                i = 0
                while i < len(args):
                    arg = args[i]
                    if arg == "-o" and i + 1 < len(args):
                        output_target = args[i + 1]
                        i += 2
                        continue
                    if "%{http_code}" in arg:
                        write_code = True
                    if arg.startswith("http://") or arg.startswith("https://"):
                        url = arg
                    i += 1

                with log_path.open("a", encoding="utf-8") as handle:
                    handle.write(url + "\\n")

                path = urlparse(url).path
                if path.endswith("/services/auth/login"):
                    sys.stdout.write("<response><sessionKey>test-session</sessionKey></response>")
                    raise SystemExit(0)

                if "/services/apps/local/example_app" in path and write_code:
                    if state_path.exists():
                        sys.stdout.write("{}\\n404")
                    else:
                        sys.stdout.write('{"entry":[{"name":"example_app","content":{"version":"1.2.3"}}]}\\n200')
                    raise SystemExit(0)

                if write_code and output_target == "/dev/null":
                    sys.stdout.write("200")
                raise SystemExit(0)
                """,
            )
            write_executable(
                bin_dir / "nc",
                """\
                #!/usr/bin/env bash
                exit 0
                """,
            )

            credentials_file.write_text(
                textwrap.dedent(
                    """\
                    SPLUNK_PLATFORM="cloud"
                    SPLUNK_CLOUD_STACK="example-stack"
                    ACS_SERVER="https://staging.admin.splunk.com"
                    STACK_TOKEN="token"
                    STACK_USERNAME="stack-user"
                    STACK_PASSWORD="stack-pass"
                    """
                ),
                encoding="utf-8",
            )

            env = os.environ.copy()
            env["PATH"] = f"{bin_dir}:{env['PATH']}"
            env["ACS_LOG"] = str(acs_log)
            env["CURL_LOG"] = str(curl_log)
            env["UNINSTALL_STATE"] = str(uninstall_state)
            env["SPLUNK_CREDENTIALS_FILE"] = str(credentials_file)

            result = self.run_script(
                "skills/shared/scripts/cloud_batch_uninstall.sh",
                "--no-restart",
                "--yes",
                "example_app",
                env=env,
            )

            self.assertEqual(result.returncode, 0, msg=result.stdout + result.stderr)
            self.assertIn("example_app = VERIFIED ABSENT", result.stdout)
            self.assertNotIn("verification skipped", (result.stdout + result.stderr).lower())

            curl_output = curl_log.read_text(encoding="utf-8")
            self.assertIn(
                "https://shc1.example-stack.stg.splunkcloud.com:8089/services/auth/login",
                curl_output,
            )


    def test_cloud_batch_uninstall_uses_cloud_search_verification_in_hybrid_mode(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_path = Path(tmpdir)
            bin_dir = tmp_path / "bin"
            bin_dir.mkdir()
            credentials_file = tmp_path / "credentials"
            acs_log = tmp_path / "acs.log"
            curl_log = tmp_path / "curl.log"
            uninstall_state = tmp_path / "uninstalled.flag"

            write_executable(
                bin_dir / "acs",
                """\
                #!/usr/bin/env python3
                import json
                import os
                import sys
                from pathlib import Path

                log_path = Path(os.environ["ACS_LOG"])
                state_path = Path(os.environ["UNINSTALL_STATE"])
                cmd = " ".join(sys.argv[1:])
                with log_path.open("a", encoding="utf-8") as handle:
                    handle.write(cmd + "\\n")

                if "config current-stack" in cmd:
                    print("Stack: example-stack")
                    print("Current Search Head: shc1")
                    raise SystemExit(0)

                if "apps describe example_app" in cmd:
                    if state_path.exists():
                        print("app not found", file=sys.stderr)
                        raise SystemExit(1)
                    print(json.dumps({"name": "example_app", "version": "1.2.3", "status": "installed"}))
                    raise SystemExit(0)
                if "apps uninstall example_app" in cmd:
                    state_path.touch()
                    raise SystemExit(0)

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

                log_path = Path(os.environ["CURL_LOG"])
                state_path = Path(os.environ["UNINSTALL_STATE"])
                args = sys.argv[1:]
                url = ""
                output_target = None
                write_code = False

                i = 0
                while i < len(args):
                    arg = args[i]
                    if arg == "-o" and i + 1 < len(args):
                        output_target = args[i + 1]
                        i += 2
                        continue
                    if "%{http_code}" in arg:
                        write_code = True
                    if arg.startswith("http://") or arg.startswith("https://"):
                        url = arg
                    i += 1

                with log_path.open("a", encoding="utf-8") as handle:
                    handle.write(url + "\\n")

                path = urlparse(url).path
                if path.endswith("/services/auth/login"):
                    sys.stdout.write("<response><sessionKey>test-session</sessionKey></response>")
                    raise SystemExit(0)

                if "/services/apps/local/example_app" in path and write_code:
                    if state_path.exists():
                        sys.stdout.write("{}\\n404")
                    else:
                        sys.stdout.write('{"entry":[{"name":"example_app","content":{"version":"1.2.3"}}]}\\n200')
                    raise SystemExit(0)

                if write_code and output_target == "/dev/null":
                    sys.stdout.write("200")
                raise SystemExit(0)
                """,
            )
            write_executable(
                bin_dir / "nc",
                """\
                #!/usr/bin/env bash
                exit 0
                """,
            )

            credentials_file.write_text(
                textwrap.dedent(
                    """\
                    SPLUNK_PROFILE="cloud"
                    SPLUNK_SEARCH_PROFILE="hf"
                    PROFILE_cloud__SPLUNK_PLATFORM="cloud"
                    PROFILE_cloud__SPLUNK_CLOUD_STACK="example-stack"
                    PROFILE_cloud__ACS_SERVER="https://staging.admin.splunk.com"
                    PROFILE_cloud__STACK_TOKEN="token"
                    PROFILE_cloud__STACK_USERNAME="stack-user"
                    PROFILE_cloud__STACK_PASSWORD="stack-pass"
                    PROFILE_cloud__SPLUNK_TARGET_ROLE="search-tier"
                    PROFILE_hf__SPLUNK_PLATFORM="enterprise"
                    PROFILE_hf__SPLUNK_SEARCH_API_URI="https://hf.example.com:8089"
                    PROFILE_hf__SPLUNK_USER="hf-user"
                    PROFILE_hf__SPLUNK_PASS="hf-pass"
                    PROFILE_hf__SPLUNK_TARGET_ROLE="heavy-forwarder"
                    SPLUNK_SEARCH_TARGET_ROLE="heavy-forwarder"
                    """
                ),
                encoding="utf-8",
            )

            env = os.environ.copy()
            env["PATH"] = f"{bin_dir}:{env['PATH']}"
            env["ACS_LOG"] = str(acs_log)
            env["CURL_LOG"] = str(curl_log)
            env["UNINSTALL_STATE"] = str(uninstall_state)
            env["SPLUNK_CREDENTIALS_FILE"] = str(credentials_file)

            result = self.run_script(
                "skills/shared/scripts/cloud_batch_uninstall.sh",
                "--no-restart",
                "--yes",
                "example_app",
                env=env,
                timeout=300,
            )

            self.assertEqual(result.returncode, 0, msg=result.stdout + result.stderr)
            self.assertIn("example_app = VERIFIED ABSENT", result.stdout)
            self.assertIn(
                "https://shc1.example-stack.stg.splunkcloud.com:8089/services/auth/login",
                curl_log.read_text(encoding="utf-8"),
            )


    def test_cloud_uninstall_resolves_search_uri_from_cloud_only_credentials(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_path = Path(tmpdir)
            bin_dir = tmp_path / "bin"
            bin_dir.mkdir()
            credentials_file = tmp_path / "credentials"
            acs_log = tmp_path / "acs.log"
            curl_log = tmp_path / "curl.log"

            write_executable(
                bin_dir / "acs",
                """\
                #!/usr/bin/env python3
                import os
                import sys
                from pathlib import Path

                log_path = Path(os.environ["ACS_LOG"])
                cmd = " ".join(sys.argv[1:])
                with log_path.open("a", encoding="utf-8") as handle:
                    handle.write(cmd + "\\n")

                if "config current-stack" in cmd:
                    print("Stack: example-stack")
                    print("Current Search Head: shc1")
                    raise SystemExit(0)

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

                log_path = Path(os.environ["CURL_LOG"])
                args = sys.argv[1:]
                url = ""
                output_target = None
                write_code = False

                i = 0
                while i < len(args):
                    arg = args[i]
                    if arg == "-o" and i + 1 < len(args):
                        output_target = args[i + 1]
                        i += 2
                        continue
                    if "%{http_code}" in arg:
                        write_code = True
                    if arg.startswith("http://") or arg.startswith("https://"):
                        url = arg
                    i += 1

                with log_path.open("a", encoding="utf-8") as handle:
                    handle.write(url + "\\n")

                path = urlparse(url).path
                if path.endswith("/services/auth/login"):
                    sys.stdout.write("<response><sessionKey>test-session</sessionKey></response>")
                    raise SystemExit(0)

                if "/services/apps/local/example_app" in path and output_target == "/dev/null" and write_code:
                    sys.stdout.write("404")
                    raise SystemExit(0)

                if write_code and output_target == "/dev/null":
                    sys.stdout.write("404")
                raise SystemExit(0)
                """,
            )
            write_executable(
                bin_dir / "nc",
                """\
                #!/usr/bin/env bash
                exit 0
                """,
            )

            credentials_file.write_text(
                textwrap.dedent(
                    """\
                    SPLUNK_PLATFORM="cloud"
                    SPLUNK_CLOUD_STACK="example-stack"
                    ACS_SERVER="https://staging.admin.splunk.com"
                    STACK_TOKEN="token"
                    STACK_USERNAME="stack-user"
                    STACK_PASSWORD="stack-pass"
                    """
                ),
                encoding="utf-8",
            )

            env = os.environ.copy()
            env["PATH"] = f"{bin_dir}:{env['PATH']}"
            env["ACS_LOG"] = str(acs_log)
            env["CURL_LOG"] = str(curl_log)
            env["SPLUNK_CREDENTIALS_FILE"] = str(credentials_file)
            write_authoritative_cloud_uninstall_mocks(
                bin_dir, current_search_head="shc1"
            )

            result = self.run_script(
                "skills/splunk-app-install/scripts/uninstall_app.sh",
                "--app-name",
                "example_app",
                "--no-restart",
                "--yes",
                "--verify-attempts",
                "1",
                "--verify-interval",
                "0",
                env=env,
            )

            self.assertEqual(result.returncode, 0, msg=result.stdout + result.stderr)
            self.assertIn("verified absent", result.stdout.lower())

            curl_output = curl_log.read_text(encoding="utf-8")
            self.assertIn(
                "https://shc1.example-stack.stg.splunkcloud.com:8089/services/auth/login",
                curl_output,
            )


    def test_cloud_uninstall_uses_cloud_search_verification_in_hybrid_mode(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_path = Path(tmpdir)
            bin_dir = tmp_path / "bin"
            bin_dir.mkdir()
            credentials_file = tmp_path / "credentials"
            acs_log = tmp_path / "acs.log"
            curl_log = tmp_path / "curl.log"

            write_executable(
                bin_dir / "acs",
                """\
                #!/usr/bin/env python3
                import os
                import sys
                from pathlib import Path

                log_path = Path(os.environ["ACS_LOG"])
                cmd = " ".join(sys.argv[1:])
                with log_path.open("a", encoding="utf-8") as handle:
                    handle.write(cmd + "\\n")

                if "config current-stack" in cmd:
                    print("Stack: example-stack")
                    print("Current Search Head: shc1")
                    raise SystemExit(0)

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

                log_path = Path(os.environ["CURL_LOG"])
                args = sys.argv[1:]
                url = ""
                output_target = None
                write_code = False

                i = 0
                while i < len(args):
                    arg = args[i]
                    if arg == "-o" and i + 1 < len(args):
                        output_target = args[i + 1]
                        i += 2
                        continue
                    if "%{http_code}" in arg:
                        write_code = True
                    if arg.startswith("http://") or arg.startswith("https://"):
                        url = arg
                    i += 1

                with log_path.open("a", encoding="utf-8") as handle:
                    handle.write(url + "\\n")

                path = urlparse(url).path
                if path.endswith("/services/auth/login"):
                    sys.stdout.write("<response><sessionKey>test-session</sessionKey></response>")
                    raise SystemExit(0)

                if "/services/apps/local/example_app" in path and output_target == "/dev/null" and write_code:
                    sys.stdout.write("404")
                    raise SystemExit(0)

                if write_code and output_target == "/dev/null":
                    sys.stdout.write("404")
                raise SystemExit(0)
                """,
            )
            write_executable(
                bin_dir / "nc",
                """\
                #!/usr/bin/env bash
                exit 0
                """,
            )

            credentials_file.write_text(
                textwrap.dedent(
                    """\
                    SPLUNK_PROFILE="cloud"
                    SPLUNK_SEARCH_PROFILE="hf"
                    PROFILE_cloud__SPLUNK_PLATFORM="cloud"
                    PROFILE_cloud__SPLUNK_CLOUD_STACK="example-stack"
                    PROFILE_cloud__ACS_SERVER="https://staging.admin.splunk.com"
                    PROFILE_cloud__STACK_TOKEN="token"
                    PROFILE_cloud__STACK_USERNAME="stack-user"
                    PROFILE_cloud__STACK_PASSWORD="stack-pass"
                    PROFILE_cloud__SPLUNK_TARGET_ROLE="search-tier"
                    PROFILE_hf__SPLUNK_PLATFORM="enterprise"
                    PROFILE_hf__SPLUNK_SEARCH_API_URI="https://hf.example.com:8089"
                    PROFILE_hf__SPLUNK_USER="hf-user"
                    PROFILE_hf__SPLUNK_PASS="hf-pass"
                    PROFILE_hf__SPLUNK_TARGET_ROLE="heavy-forwarder"
                    SPLUNK_SEARCH_TARGET_ROLE="heavy-forwarder"
                    """
                ),
                encoding="utf-8",
            )

            env = os.environ.copy()
            env["PATH"] = f"{bin_dir}:{env['PATH']}"
            env["ACS_LOG"] = str(acs_log)
            env["CURL_LOG"] = str(curl_log)
            env["SPLUNK_CREDENTIALS_FILE"] = str(credentials_file)
            write_authoritative_cloud_uninstall_mocks(
                bin_dir, current_search_head="shc1"
            )

            result = self.run_script(
                "skills/splunk-app-install/scripts/uninstall_app.sh",
                "--app-name",
                "example_app",
                "--no-restart",
                "--yes",
                "--verify-attempts",
                "1",
                "--verify-interval",
                "0",
                # Hybrid profile resolution runs many short-lived subprocesses.
                # Allow parallel CI and emulated lab workloads to share the host.
                timeout=300,
                env=env,
            )

            self.assertEqual(result.returncode, 0, msg=result.stdout + result.stderr)
            self.assertIn("verified absent", result.stdout.lower())
            self.assertIn(
                "https://shc1.example-stack.stg.splunkcloud.com:8089/services/auth/login",
                curl_log.read_text(encoding="utf-8"),
            )


    def test_cloud_uninstall_fails_closed_when_current_stack_readback_fails(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_path = Path(tmpdir)
            bin_dir = tmp_path / "bin"
            bin_dir.mkdir()
            credentials_file = tmp_path / "credentials"
            acs_log = tmp_path / "acs.log"
            curl_log = tmp_path / "curl.log"

            write_executable(
                bin_dir / "acs",
                """\
                #!/usr/bin/env python3
                import os
                import sys
                from pathlib import Path

                log_path = Path(os.environ["ACS_LOG"])
                cmd = " ".join(sys.argv[1:])
                with log_path.open("a", encoding="utf-8") as handle:
                    handle.write(cmd + "\\n")

                if "config current-stack" in cmd:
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

                log_path = Path(os.environ["CURL_LOG"])
                args = sys.argv[1:]
                url = ""
                output_target = None
                write_code = False

                i = 0
                while i < len(args):
                    arg = args[i]
                    if arg == "-o" and i + 1 < len(args):
                        output_target = args[i + 1]
                        i += 2
                        continue
                    if "%{http_code}" in arg:
                        write_code = True
                    if arg.startswith("http://") or arg.startswith("https://"):
                        url = arg
                    i += 1

                with log_path.open("a", encoding="utf-8") as handle:
                    handle.write(url + "\\n")

                path = urlparse(url).path
                if path.endswith("/services/auth/login"):
                    sys.stdout.write("<response><sessionKey>test-session</sessionKey></response>")
                    raise SystemExit(0)

                if "/services/apps/local/example_app" in path and output_target == "/dev/null" and write_code:
                    sys.stdout.write("404")
                    raise SystemExit(0)

                if write_code and output_target == "/dev/null":
                    sys.stdout.write("404")
                raise SystemExit(0)
                """,
            )
            write_executable(
                bin_dir / "nc",
                """\
                #!/usr/bin/env bash
                exit 0
                """,
            )

            credentials_file.write_text(
                textwrap.dedent(
                    """\
                    SPLUNK_PROFILE="cloud"
                    SPLUNK_SEARCH_PROFILE="hf"
                    PROFILE_cloud__SPLUNK_PLATFORM="cloud"
                    PROFILE_cloud__SPLUNK_CLOUD_STACK="example-stack"
                    PROFILE_cloud__ACS_SERVER="https://staging.admin.splunk.com"
                    PROFILE_cloud__STACK_TOKEN="token"
                    PROFILE_cloud__STACK_USERNAME="stack-user"
                    PROFILE_cloud__STACK_PASSWORD="stack-pass"
                    PROFILE_cloud__SPLUNK_TARGET_ROLE="search-tier"
                    PROFILE_hf__SPLUNK_PLATFORM="enterprise"
                    PROFILE_hf__SPLUNK_SEARCH_API_URI="https://hf.example.com:8089"
                    PROFILE_hf__SPLUNK_USER="hf-user"
                    PROFILE_hf__SPLUNK_PASS="hf-pass"
                    PROFILE_hf__SPLUNK_TARGET_ROLE="heavy-forwarder"
                    SPLUNK_SEARCH_TARGET_ROLE="heavy-forwarder"
                    """
                ),
                encoding="utf-8",
            )

            env = os.environ.copy()
            env["PATH"] = f"{bin_dir}:{env['PATH']}"
            env["ACS_LOG"] = str(acs_log)
            env["CURL_LOG"] = str(curl_log)
            env["SPLUNK_CREDENTIALS_FILE"] = str(credentials_file)
            write_authoritative_cloud_uninstall_mocks(
                bin_dir, current_search_head=None
            )

            result = self.run_script(
                "skills/splunk-app-install/scripts/uninstall_app.sh",
                "--app-name",
                "example_app",
                "--no-restart",
                "--yes",
                "--verify-attempts",
                "1",
                "--verify-interval",
                "0",
                env=env,
            )

            self.assertEqual(result.returncode, 1, msg=result.stdout + result.stderr)
            self.assertIn("could not read back the selected acs stack", result.stderr.lower())
            self.assertNotIn("apps uninstall example_app", acs_log.read_text(encoding="utf-8"))
            self.assertFalse(curl_log.exists(), "failed ACS identity readback must not fall back to REST")


    def test_uninstall_app_uses_deployer_bundle_for_search_head_cluster_targets(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_path = Path(tmpdir)
            bin_dir = tmp_path / "bin"
            bin_dir.mkdir()
            credentials_file = tmp_path / "credentials"
            splunk_home = tmp_path / "splunk"
            app_dir = splunk_home / "etc" / "shcluster" / "apps" / "TestApp"
            (splunk_home / "bin").mkdir(parents=True)
            (app_dir / "default").mkdir(parents=True)
            (app_dir / "default" / "app.conf").write_text("[ui]\nis_visible = false\n", encoding="utf-8")
            apply_log = tmp_path / "bundle-apply.log"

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
                output_target = None
                write_format = ""

                i = 0
                while i < len(args):
                    arg = args[i]
                    if arg == "-o" and i + 1 < len(args):
                        output_target = args[i + 1]
                        i += 2
                        continue
                    if arg == "-w" and i + 1 < len(args):
                        write_format = args[i + 1]
                        i += 2
                        continue
                    if arg.startswith("http://") or arg.startswith("https://"):
                        url = arg
                    i += 1

                path = urlparse(url).path
                if path.endswith("/services/auth/login"):
                    sys.stdout.write("<response><sessionKey>test-session</sessionKey></response>")
                    raise SystemExit(0)
                if "/services/apps/local/TestApp" in path and "%{http_code}" in write_format:
                    if Path(os.environ["APP_DIR"]).exists():
                        sys.stdout.write(
                            '{"entry":[{"name":"TestApp","content":{"version":"1.0.0"}}]}\\n200'
                        )
                    else:
                        sys.stdout.write("{}\\n404")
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

            credentials_file.write_text(
                textwrap.dedent(
                    """\
                    SPLUNK_PLATFORM="enterprise"
                    SPLUNK_TARGET_ROLE="search-tier"
                    SPLUNK_SEARCH_API_URI="https://localhost:8089"
                    SPLUNK_URI="${SPLUNK_SEARCH_API_URI}"
                    SPLUNK_USER="user"
                    SPLUNK_PASS="pass"
                    SPLUNK_DEPLOYER_PROFILE="deployer"
                    PROFILE_deployer__SPLUNK_PLATFORM="enterprise"
                    PROFILE_deployer__SPLUNK_SEARCH_API_URI="https://localhost:8089"
                    PROFILE_deployer__SPLUNK_URI="${PROFILE_deployer__SPLUNK_SEARCH_API_URI}"
                    PROFILE_deployer__SPLUNK_USER="user"
                    PROFILE_deployer__SPLUNK_PASS="pass"
                    """
                ),
                encoding="utf-8",
            )

            env = os.environ.copy()
            env["PATH"] = f"{bin_dir}:{env['PATH']}"
            env["SPLUNK_CREDENTIALS_FILE"] = str(credentials_file)
            env["SPLUNK_HOME"] = str(splunk_home)
            env["SPLUNK_LOCAL_SUDO"] = "false"
            env["SPLUNK_BUNDLE_OS_USER"] = getpass.getuser()
            env["BUNDLE_APPLY_LOG"] = str(apply_log)
            env["APP_DIR"] = str(app_dir)

            result = self.run_script(
                "skills/splunk-app-install/scripts/uninstall_app.sh",
                "--app-name",
                "TestApp",
                "--no-restart",
                env=env,
                input_text="yes\n",
            )

            output = result.stdout + result.stderr
            self.assertEqual(result.returncode, 0, msg=output)
            self.assertIn("deployer bundle removal", output)
            self.assertFalse(app_dir.exists())
            self.assertTrue(list((splunk_home / "etc" / "shcluster" / "apps").glob("TestApp.removed.*")))
            self.assertIn("apply shcluster-bundle", apply_log.read_text(encoding="utf-8"))

            # A control-plane probe failure is not evidence that the app is
            # absent. Recreate the app, allow removal/apply to complete, and
            # fail only the subsequent `bash -lc` directory observation.
            probe_app_dir = app_dir.parent / "ProbeApp"
            (probe_app_dir / "default").mkdir(parents=True)
            (probe_app_dir / "default" / "app.conf").write_text(
                "[ui]\nis_visible = false\n",
                encoding="utf-8",
            )
            write_executable(
                bin_dir / "bash",
                """\
                #!/bin/bash
                if [[ "${1:-}" == "-lc" && "${2:-}" == *"printf '%s' present; else printf '%s' absent"* ]]; then
                    exit 73
                fi
                exec /bin/bash "$@"
                """,
            )

            failed_probe = self.run_script(
                "skills/splunk-app-install/scripts/uninstall_app.sh",
                "--app-name",
                "ProbeApp",
                "--no-restart",
                env=env,
                input_text="yes\n",
            )

            failed_output = failed_probe.stdout + failed_probe.stderr
            self.assertNotEqual(failed_probe.returncode, 0, msg=failed_output)
            self.assertIn(
                "absence is not verified",
                failed_output,
            )
            self.assertNotIn(
                "Removal request for 'ProbeApp' was accepted.",
                failed_output,
            )


    def test_enterprise_uninstall_treats_delete_timeout_after_removal_as_success(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_path = Path(tmpdir)
            bin_dir = tmp_path / "bin"
            bin_dir.mkdir()
            credentials_file = tmp_path / "credentials"
            state_file = tmp_path / "deleted.flag"

            write_executable(
                bin_dir / "curl",
                """\
                #!/usr/bin/env python3
                import os
                import sys
                from pathlib import Path
                from urllib.parse import urlparse

                state_file = Path(os.environ["DELETE_STATE_FILE"])
                args = sys.argv[1:]
                url = ""
                method = "GET"
                output_target = None
                write_format = ""

                i = 0
                while i < len(args):
                    arg = args[i]
                    if arg == "-X" and i + 1 < len(args):
                        method = args[i + 1]
                        i += 2
                        continue
                    if arg == "-o" and i + 1 < len(args):
                        output_target = args[i + 1]
                        i += 2
                        continue
                    if arg == "-w" and i + 1 < len(args):
                        write_format = args[i + 1]
                        i += 2
                        continue
                    if arg.startswith("http://") or arg.startswith("https://"):
                        url = arg
                    i += 1

                path = urlparse(url).path
                if path.endswith("/services/auth/login"):
                    sys.stdout.write("<response><sessionKey>test-session</sessionKey></response>")
                    raise SystemExit(0)

                if "/services/apps/local/example_app" in path and method == "DELETE":
                    state_file.write_text("deleted", encoding="utf-8")
                    raise SystemExit(28)

                if "/services/apps/local/example_app" in path and "%{http_code}" in write_format:
                    if state_file.exists():
                        sys.stdout.write("{}\\n404")
                    else:
                        sys.stdout.write(
                            '{"entry":[{"name":"example_app","content":{"version":"1.0.0"}}]}\\n200'
                        )
                    raise SystemExit(0)

                raise SystemExit(0)
                """,
            )
            write_executable(
                bin_dir / "nc",
                """\
                #!/usr/bin/env bash
                exit 0
                """,
            )

            credentials_file.write_text(
                textwrap.dedent(
                    """\
                    SPLUNK_PLATFORM="enterprise"
                    SPLUNK_SEARCH_API_URI="https://example-enterprise:8089"
                    SPLUNK_USER="user"
                    SPLUNK_PASS="pass"
                    SPLUNK_VERIFY_SSL="false"
                    """
                ),
                encoding="utf-8",
            )

            env = os.environ.copy()
            env["PATH"] = f"{bin_dir}:{env['PATH']}"
            env["SPLUNK_CREDENTIALS_FILE"] = str(credentials_file)
            env["DELETE_STATE_FILE"] = str(state_file)

            result = self.run_script(
                "skills/splunk-app-install/scripts/uninstall_app.sh",
                "--app-name",
                "example_app",
                "--no-restart",
                env=env,
                input_text="yes\n",
            )

            self.assertEqual(result.returncode, 0, msg=result.stdout + result.stderr)
            self.assertIn("did not finish cleanly, but the app is no longer present", result.stdout)
            self.assertIn("SUCCESS: App 'example_app' removal was verified", result.stdout)


    def test_cloud_uninstall_never_treats_fallback_delete_timeout_as_success(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_path = Path(tmpdir)
            bin_dir = tmp_path / "bin"
            bin_dir.mkdir()
            credentials_file = tmp_path / "credentials"
            state_file = tmp_path / "deleted.flag"

            write_executable(
                bin_dir / "acs",
                """\
                #!/usr/bin/env python3
                import json
                import sys

                cmd = " ".join(sys.argv[1:])
                if "config current-stack" in cmd:
                    print("Stack: example-stack")
                    print("Current Search Head: shc1")
                    raise SystemExit(0)
                if "apps describe example_app" in cmd:
                    print(json.dumps({"name": "example_app", "version": "1.0.0", "status": "installed"}))
                    raise SystemExit(0)
                if "apps uninstall example_app" in cmd:
                    raise SystemExit(0)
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

                state_file = Path(os.environ["DELETE_STATE_FILE"])
                args = sys.argv[1:]
                url = ""
                method = "GET"
                output_target = None
                write_format = ""

                i = 0
                while i < len(args):
                    arg = args[i]
                    if arg == "-X" and i + 1 < len(args):
                        method = args[i + 1]
                        i += 2
                        continue
                    if arg == "-o" and i + 1 < len(args):
                        output_target = args[i + 1]
                        i += 2
                        continue
                    if arg == "-w" and i + 1 < len(args):
                        write_format = args[i + 1]
                        i += 2
                        continue
                    if arg.startswith("http://") or arg.startswith("https://"):
                        url = arg
                    i += 1

                path = urlparse(url).path
                if path.endswith("/services/auth/login"):
                    sys.stdout.write("<response><sessionKey>test-session</sessionKey></response>")
                    raise SystemExit(0)

                if "/services/apps/local/example_app" in path and method == "DELETE":
                    state_file.write_text("deleted", encoding="utf-8")
                    raise SystemExit(28)

                if "/services/apps/local/example_app" in path and "%{http_code}" in write_format:
                    if state_file.exists():
                        sys.stdout.write("{}\\n404")
                    else:
                        sys.stdout.write('{"entry":[{"name":"example_app","content":{"version":"1.0.0"}}]}\\n200')
                    raise SystemExit(0)

                raise SystemExit(0)
                """,
            )
            write_executable(
                bin_dir / "nc",
                """\
                #!/usr/bin/env bash
                exit 0
                """,
            )

            credentials_file.write_text(
                textwrap.dedent(
                    """\
                    SPLUNK_PLATFORM="cloud"
                    SPLUNK_CLOUD_STACK="example-stack"
                    ACS_SERVER="https://staging.admin.splunk.com"
                    STACK_TOKEN="token"
                    STACK_USERNAME="stack-user"
                    STACK_PASSWORD="stack-pass"
                    """
                ),
                encoding="utf-8",
            )

            env = os.environ.copy()
            env["PATH"] = f"{bin_dir}:{env['PATH']}"
            env["SPLUNK_CREDENTIALS_FILE"] = str(credentials_file)
            env["DELETE_STATE_FILE"] = str(state_file)

            result = self.run_script(
                "skills/splunk-app-install/scripts/uninstall_app.sh",
                "--app-name",
                "example_app",
                "--no-restart",
                "--yes",
                "--accept-rest-fallback",
                "--verify-attempts",
                "1",
                "--verify-interval",
                "0",
                env=env,
            )

            output = result.stdout + result.stderr
            self.assertNotEqual(result.returncode, 0, msg=output)
            self.assertIn("REST fallback failed or was ambiguous", output)
            self.assertIn("CHANNEL DISAGREEMENT / PRESENT", output)
            self.assertNotIn("SUCCESS:", output)


    def test_list_apps_defaults_to_all_apps_in_noninteractive_mode(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_path = Path(tmpdir)
            bin_dir = tmp_path / "bin"
            bin_dir.mkdir()
            credentials_file = tmp_path / "credentials"

            write_executable(
                bin_dir / "curl",
                """\
                #!/usr/bin/env python3
                import json
                import sys
                from urllib.parse import urlparse

                args = sys.argv[1:]
                url = next((arg for arg in args if arg.startswith("http://") or arg.startswith("https://")), "")
                path = urlparse(url).path

                if path.endswith("/services/auth/login"):
                    sys.stdout.write("<response><sessionKey>test-session</sessionKey></response>")
                    raise SystemExit(0)

                if path.endswith("/services/apps/local"):
                    sys.stdout.write(json.dumps({
                        "entry": [
                            {"name": "TA_one", "content": {"version": "1.0.0", "label": "App One", "disabled": False}},
                            {"name": "TA_two", "content": {"version": "2.0.0", "label": "App Two", "disabled": True}},
                        ]
                    }))
                    raise SystemExit(0)

                raise SystemExit(0)
                """,
            )
            write_executable(
                bin_dir / "nc",
                """\
                #!/usr/bin/env bash
                exit 0
                """,
            )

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

            env = os.environ.copy()
            env["PATH"] = f"{bin_dir}:{env['PATH']}"
            env["SPLUNK_CREDENTIALS_FILE"] = str(credentials_file)
            env["SPLUNK_PLATFORM"] = "enterprise"

            result = self.run_script(
                "skills/splunk-app-install/scripts/list_apps.sh",
                env=env,
            )

            self.assertEqual(result.returncode, 0, msg=result.stdout + result.stderr)
            self.assertIn("TA_one", result.stdout)
            self.assertIn("TA_two", result.stdout)

    def test_list_apps_cloud_reads_apps_beyond_first_acs_page(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_path = Path(tmpdir)
            bin_dir = tmp_path / "bin"
            bin_dir.mkdir()
            credentials_file = tmp_path / "credentials"

            write_executable(
                bin_dir / "acs",
                """\
                #!/usr/bin/env python3
                import json
                import sys

                args = sys.argv[1:]
                if args[:2] == ["--format", "structured"]:
                    args = args[2:]
                if args[:2] == ["--server", "https://staging.admin.splunk.com"]:
                    args = args[2:]

                cmd = " ".join(args)
                if cmd == "config current-stack":
                    print("Stack: example-stack")
                    raise SystemExit(0)
                if cmd == "apps list --count 100 --offset 0":
                    print(json.dumps({"apps": [{"name": f"app-{i}", "version": "1.0.0", "label": f"App {i}", "status": "installed"} for i in range(100)]}))
                    raise SystemExit(0)
                if cmd == "apps list --count 100 --offset 100":
                    print(json.dumps({"apps": [{"name": "late-app", "version": "9.9.9", "label": "Late App", "status": "installed"}]}))
                    raise SystemExit(0)
                raise SystemExit(0)
                """,
            )

            credentials_file.write_text(
                textwrap.dedent(
                    """\
                    SPLUNK_PLATFORM="cloud"
                    SPLUNK_CLOUD_STACK="example-stack"
                    ACS_SERVER="https://staging.admin.splunk.com"
                    STACK_TOKEN="token"
                    """
                ),
                encoding="utf-8",
            )

            env = os.environ.copy()
            env["PATH"] = f"{bin_dir}:{env['PATH']}"
            env["SPLUNK_CREDENTIALS_FILE"] = str(credentials_file)

            result = self.run_script(
                "skills/splunk-app-install/scripts/list_apps.sh",
                env=env,
            )

            self.assertEqual(result.returncode, 0, msg=result.stdout + result.stderr)
            self.assertIn("late-app", result.stdout)
            self.assertIn("Total: 101 app(s)", result.stdout)

    def test_uninstall_app_cloud_interactive_list_reads_apps_beyond_first_acs_page(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_path = Path(tmpdir)
            bin_dir = tmp_path / "bin"
            bin_dir.mkdir()
            credentials_file = tmp_path / "credentials"

            write_executable(
                bin_dir / "acs",
                """\
                #!/usr/bin/env python3
                import sys

                args = sys.argv[1:]
                if args[:2] == ["--format", "structured"]:
                    args = args[2:]
                if args[:2] == ["--server", "https://staging.admin.splunk.com"]:
                    args = args[2:]

                cmd = " ".join(args)
                if cmd == "config current-stack":
                    print("Stack: example-stack")
                    raise SystemExit(0)
                if cmd == "apps list --count 100 --offset 0":
                    import json
                    print(json.dumps({"apps": [{"name": f"app-{i}"} for i in range(100)]}))
                    raise SystemExit(0)
                if cmd == "apps list --count 100 --offset 100":
                    print('{"apps": [{"name": "late-app"}]}')
                    raise SystemExit(0)
                if cmd == "apps describe late-app":
                    import json
                    print(json.dumps({"name": "late-app", "version": "1.0.0", "status": "installed"}))
                    raise SystemExit(0)
                if cmd == "apps uninstall late-app":
                    raise SystemExit(0)
                raise SystemExit(0)
                """,
            )

            credentials_file.write_text(
                textwrap.dedent(
                    """\
                    SPLUNK_PLATFORM="cloud"
                    SPLUNK_CLOUD_STACK="example-stack"
                    ACS_SERVER="https://staging.admin.splunk.com"
                    STACK_TOKEN="token"
                    """
                ),
                encoding="utf-8",
            )

            env = os.environ.copy()
            env["PATH"] = f"{bin_dir}:{env['PATH']}"
            env["SPLUNK_CREDENTIALS_FILE"] = str(credentials_file)

            result = self.run_script(
                "skills/splunk-app-install/scripts/uninstall_app.sh",
                "--no-restart",
                env=env,
                input_text="late-app\n",
            )

            output = result.stdout + result.stderr
            self.assertNotEqual(result.returncode, 0, msg=output)
            self.assertIn("late-app", output)
            self.assertIn("=== Exact Removal Plan ===", output)
            self.assertIn("requires --yes", output)
            self.assertNotIn("apps uninstall late-app", output)
