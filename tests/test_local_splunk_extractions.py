"""Exercise reviewed parser configuration and assert extracted fields."""

import hashlib
import json
import os
import tarfile

import pytest

from tests.local_splunk import LAB, ROOT, enterprise


APPS = {
    "7538": ("TA_cisco_catalyst", "cisco:sdwan:custom"),
    "1620": ("Splunk_TA_cisco-asa", "cisco:asa"),
    "3186": ("Splunk_TA_apache", "apache:access:combined"),
    "3258": ("Splunk_TA_nginx", "nginx:plus:access"),
    "2965": ("Splunk_TA_squid", "squid:access"),
}
CACHE = ROOT / "splunk-ta/_unpacked/addon-review-2026-12-18"
INVENTORY = ROOT / "docs/splunkbase-addon-archive-inventory-2026-12-18.json"


def parser_files():
    inventory = {
        item["splunkbase_id"]: item
        for item in json.loads(INVENTORY.read_text(encoding="utf-8"))["packages"]
    }
    for app_id, (app_name, _) in APPS.items():
        [archive] = (CACHE / app_id / "cache").iterdir()
        digest = hashlib.sha256(archive.read_bytes()).hexdigest()
        assert (
            digest
            == inventory[app_id]["sha256"]
            == inventory[app_id]["publisher_sha256"]
        )
        version = inventory[app_id]["listing_version"]
        with tarfile.open(archive) as package:
            root = next(
                member.name.split("/", 1)[0]
                for member in package.getmembers()
                if member.name.endswith("/default/props.conf")
            )
            assert root == app_name
            for filename in ("props.conf", "transforms.conf"):
                if app_id == "7538" and filename == "transforms.conf":
                    continue
                member = package.getmember(f"{root}/default/{filename}")
                with package.extractfile(member) as stream:
                    content = stream.read()
                if app_id == "7538":
                    # Stage only the current API parser, without unrelated inputs.
                    stanza = b"[cisco:sdwan:custom]"
                    content = stanza + content.split(stanza, 1)[1].split(b"\n[", 1)[0]
                    assert b"KV_MODE = json" in content
                if filename == "props.conf":
                    # Keep parser and field-alias rules while omitting optional
                    # lookup stanzas whose CSV companions are not part of this
                    # focused extraction fixture.
                    content = (
                        b"\n".join(
                            line
                            for line in content.splitlines()
                            if not line.lstrip().startswith(b"LOOKUP-")
                        )
                        + b"\n"
                    )
                yield f"{app_name}/default/{filename}", content
        yield f"{app_name}/default/app.conf", f"[launcher]\nversion = {version}\n".encode()
        yield f"{app_name}/metadata/default.meta", b"[]\nexport = system\n"


def test_extraction_fixture_contract():
    if os.getenv("SPLUNK_LOCAL_ARCHIVE_TEST") != "1":
        pytest.skip("Requires reviewed local package archives")
    assert len(list(parser_files())) == 19


def test_live_ta_extractions():
    if os.getenv("SPLUNK_LOCAL_ARCHIVE_TEST") != "1":
        pytest.skip("Requires reviewed local package archives")
    helper = (ROOT / "tests/fixtures/local_splunk/extractions.py").read_bytes()
    catalog = json.loads((ROOT / "skills/cisco-catalyst-ta-setup/mcp_tools.json").read_text())
    bfd = next(t["spl"] for t in catalog["tools"] if t["_key"] == "cisco_catalyst:sdwan_bfd")
    assert bfd.startswith("index=sdwan ")
    query = bfd.replace("index=sdwan ", "index=main host=ta-bfd-lab ", 1)
    files = [("extractions.py", helper), ("bfd.spl", query.encode())]
    with enterprise(parser_files(), files) as execute:
        result = execute("python3", f"{LAB}/extractions.py", timeout=300, check=False)
        assert result.returncode == 0, result.stdout + result.stderr
        assert set(json.loads(result.stdout)) == {"asa", "apache", "nginx", "squid", "bfd"}
