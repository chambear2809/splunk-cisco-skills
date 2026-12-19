"""Standalone Enterprise REST checks using a network-isolated ephemeral server."""

import json

from tests.local_splunk import LAB, ROOT, VERSION, enterprise


def test_live_platform():
    apps = [
        (
            "splunk_httpinput/local/inputs.conf",
            b"[http]\ndisabled = 0\nenableSSL = 1\nport = 8088\n",
        )
    ]
    files = [
        (
            "platform_checks.py",
            (ROOT / "tests/fixtures/local_splunk/platform_checks.py").read_bytes(),
        )
    ]
    with enterprise(apps, files) as execute:
        result = execute(
            "python3", f"{LAB}/platform_checks.py", timeout=450, check=False
        )
        print(result.stdout.decode())
        assert result.returncode == 0, result.stderr
        report = json.loads(result.stdout)
        assert report["splunk-admin-doctor"].endswith("version " + VERSION)
        assert set(report) == {
            "splunk-admin-doctor",
            "splunk-index-lifecycle-smartstore-setup",
            "splunk-hec-service-setup",
            "splunk-data-source-readiness-doctor",
            "splunk-knowledge-objects-setup",
            "splunk-dashboard-studio-setup",
            "splunk-kvstore-admin-setup",
        }
