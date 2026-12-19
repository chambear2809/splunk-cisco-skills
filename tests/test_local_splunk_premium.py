"""Verify licensed package metadata without executing vendor code or installing suites."""

import configparser
import hashlib
import json
import os
import re
import subprocess
import tarfile

import pytest

from tests.local_splunk import LAB, ROOT, enterprise
from tests.test_splunk_app_install_itsi_bundle import MEMBERS, SHA, inspector_source

RELEASES = {
    "263": (
        "splunk-enterprise-security_890.spl",
        "SplunkEnterpriseSecuritySuite",
        "8.9.0",
        "d1e28c26c3088d4570bb1c0d63118a97d4f0994d48b7f32c662cce1084229d2a",
    ),
    "1841": ("splunk-it-service-intelligence_503.spl", "SA-ITOA", "5.0.3", SHA),
}


def test_premium_registry_selections():
    apps = json.loads((ROOT / "skills/shared/app_registry.json").read_text())["apps"]
    by_id = {app["splunkbase_id"]: app for app in apps}
    for key, (_, primary, version, _) in RELEASES.items():
        app = by_id[key]
        assert app["app_name"] == primary
        assert (
            app["latest_verified_version"] == app["latest_release_version"] == version
        )
        assert "10.6" in app["verified_platform_versions"]


def metadata_files(expected):
    for key, (filename, primary, version, digest) in RELEASES.items():
        archive = ROOT / "splunk-ta" / filename
        assert archive.is_file() and not archive.is_symlink()
        roots = MEMBERS if key == "1841" else {primary}
        files = {}
        required_handlers = (
            {
                "SA-ITOA/bin/itoa_rest_interface_splunkd.py",
                "SA-ITOA/bin/event_management_interface_splunkd.py",
                "SA-ITOA/bin/content_pack_authorship_interface_splunkd.py",
            }
            if key == "1841"
            else set()
        )
        with archive.open("rb") as stream:
            sha = hashlib.sha256()
            for block in iter(lambda: stream.read(1024 * 1024), b""):
                sha.update(block)
            assert sha.hexdigest() == digest
            stream.seek(0)
            with tarfile.open(fileobj=stream, mode="r|gz") as package:
                for member in package:
                    name = member.name.removeprefix("./")
                    if name in required_handlers and member.isfile():
                        required_handlers.remove(name)
                    if not re.fullmatch(
                        r"[A-Za-z0-9_-]+/default/(?:app\.conf|data/ui/views/[A-Za-z0-9_.-]+\.xml)",
                        name,
                    ):
                        continue
                    assert name.split("/", 1)[0] in roots
                    assert (
                        member.isfile()
                        and member.size < 8_000_000
                        and name not in files
                    )
                    with package.extractfile(member) as data:
                        files[name] = data.read()
        assert not required_handlers, required_handlers
        for root in sorted(roots):
            parser = configparser.RawConfigParser(strict=False)
            parser.read_string(files[f"{root}/default/app.conf"].decode())
            assert parser["package"]["id"] == root
            actual = parser["launcher"]["version"]
            if root in {primary, "itsi"}:
                assert actual == version
            views = sorted(
                name.rsplit("/", 1)[1][:-4]
                for name in files
                if name.startswith(f"{root}/default/data/ui/views/")
            )
            expected[root] = {"version": actual, "views": views, "skill": primary}
        count = sum(len(expected[root]["views"]) for root in roots)
        assert count == {"263": 82, "1841": 96}[key]
        yield from files.items()


@pytest.mark.skipif(
    os.getenv("SPLUNK_LOCAL_PREMIUM_TEST") != "1",
    reason="Requires the ES and ITSI archives in splunk-ta/",
)
@pytest.mark.parametrize("key", RELEASES)
def test_premium_installer_identity(key):
    filename, primary, version, digest = RELEASES[key]
    path = ROOT / "splunk-ta" / filename
    result = subprocess.run(
        ["python3", "-c", inspector_source(), str(path), primary, version, digest],
        capture_output=True,
        text=True,
        timeout=300,
    )
    assert result.returncode == 0, result.stderr
    assert result.stdout == f"{primary}\x1f{version}"


@pytest.mark.skipif(
    os.getenv("SPLUNK_LOCAL_PREMIUM_TEST") != "1",
    reason="Requires the ES and ITSI archives in splunk-ta/",
)
def test_live_premium_metadata():
    expected = {}

    def helpers():
        assert len(expected) == 20
        yield "apps.json", json.dumps(expected).encode()
        yield "apps.py", (ROOT / "tests/fixtures/local_splunk/apps.py").read_bytes()

    with enterprise(metadata_files(expected), helpers()) as execute:
        result = execute("python3", f"{LAB}/apps.py", check=False, timeout=900)
        print(result.stdout.decode())
        assert result.returncode == 0, result.stderr


def test_itsi_plan_pins_both_sources_to_the_inspected_bundle():
    setup = ROOT / "skills/splunk-itsi-setup/scripts/setup.sh"
    filename, _, version, digest = RELEASES["1841"]
    result = subprocess.run(
        ["bash", str(setup), "--dry-run", "--json", "--file", filename],
        check=True,
        capture_output=True,
        text=True,
    )
    plan = json.loads(result.stdout)
    for field, source in (
        ("install_command", "splunkbase"),
        ("fallback_install_command", "local"),
    ):
        command = plan[field]
        for flag, value in (
            ("--source", source),
            ("--app-id", "1841"),
            ("--app-version", version),
            ("--expected-sha256", digest),
        ):
            assert command[command.index(flag) + 1] == value
        if source == "local":
            assert command[command.index("--file") + 1] == filename
