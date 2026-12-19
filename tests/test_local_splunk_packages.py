"""Check reviewed app identities and view discovery without executing package code."""

import hashlib
import json
import os
import re
import tarfile

import pytest

from tests.local_splunk import LAB, ROOT, enterprise

DOCS = ROOT / "docs"
CACHE = ROOT / "splunk-ta/_unpacked/addon-review-2026-12-18"


def reviewed_packages():
    inventory = json.loads(
        (DOCS / "splunkbase-addon-archive-inventory-2026-12-18.json").read_text()
    )
    for item in inventory["packages"]:
        # The supported set follows the latest publisher listing. Historical
        # pins remain available as migration evidence, but are not installed.
        assert item["sha256"] == item["publisher_sha256"]
        yield item, "cache", item["sha256"]


def test_local_pin_selection():
    pins = list(reviewed_packages())
    assert len({item["splunkbase_id"] for item, _, _ in pins}) == len(pins) == 90
    assert all(re.fullmatch("[a-f0-9]{64}", digest) for _, _, digest in pins)


def test_latest_listing_versions_are_explicit_for_every_registry_id():
    inventory = json.loads(
        (DOCS / "splunkbase-addon-archive-inventory-2026-12-18.json").read_text()
    )
    registry = json.loads((ROOT / "skills/shared/app_registry.json").read_text())
    by_id = {row.get("splunkbase_id"): row for row in registry["apps"]}
    assert len(inventory["packages"]) == 90
    for item in inventory["packages"]:
        app = by_id[item["splunkbase_id"]]
        assert (
            app["latest_verified_version"]
            == app["latest_release_version"]
            == item["listing_version"]
        )
        assert app["verified_platform_versions"] == app["platform_versions"]
        assert "verified_release_evidence_status" not in app
        assert item["sha256"] == item["publisher_sha256"]


def app_files(expected, selected=None, include_cim=False):
    for item, directory, digest in reviewed_packages():
        key = item["splunkbase_id"]
        if selected is not None and key not in selected:
            continue
        [archive] = (CACHE / key / directory).iterdir()
        assert archive.is_file() and not archive.is_symlink()
        roots = [
            r["root"]
            for r in item["roots"]
            if r["app_conf_version"] == item["listing_version"]
        ]
        root = item["app_name"] if item["app_name"] in roots else roots[0]
        assert re.fullmatch("[A-Za-z0-9_-]+", root) and root not in expected
        with archive.open("rb") as stream:
            sha = hashlib.sha256()
            for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                sha.update(chunk)
            assert sha.hexdigest() == digest
            stream.seek(0)
            files = {}
            with tarfile.open(fileobj=stream) as package:
                for member in package:
                    name = member.name.removeprefix("./")
                    cim_model = (
                        include_cim
                        and root == "Splunk_SA_CIM"
                        and re.fullmatch(
                            r"Splunk_SA_CIM/default/data/models/(Alerts|Authentication|Certificates|Change|Intrusion_Detection|Network_Sessions|Network_Traffic)\.json",
                            name,
                        )
                    )
                    if not cim_model and not re.fullmatch(
                        re.escape(root)
                        + r"/default/(?:app\.conf|data/ui/views/[A-Za-z0-9_.-]+\.xml)",
                        name,
                    ):
                        continue
                    assert (
                        member.isfile()
                        and member.size <= 8_000_000
                        and name not in files
                    )
                    with package.extractfile(member) as data:
                        files[name] = data.read()
        assert f"{root}/default/app.conf" in files, key
        views = sorted(
            path.split("/")[-1][:-4] for path in files if path.endswith(".xml")
        )
        # Enterprise registers the base view, not its Cloud-specific override.
        if root == "Splunk_TA_nix" and "ta_nix_configuration.env_cloud" in views:
            assert "ta_nix_configuration" in views
            views.remove("ta_nix_configuration.env_cloud")
        expected[root] = {
            "id": key,
            "version": item["listing_version"],
            "views": views,
            "skill": item["skill"],
        }
        yield from files.items()


def test_live_reviewed_app_metadata_and_views():
    if os.getenv("SPLUNK_LOCAL_ARCHIVE_TEST") != "1":
        pytest.skip("Requires reviewed local package archives")
    expected = {}

    def helpers():
        yield "apps.json", json.dumps(expected).encode()
        yield "apps.py", (ROOT / "tests/fixtures/local_splunk/apps.py").read_bytes()

    with enterprise(app_files(expected), helpers()) as execute:
        result = execute("python3", f"{LAB}/apps.py", check=False, timeout=900)
        print(result.stdout.decode())
        assert result.returncode == 0, result.stderr
