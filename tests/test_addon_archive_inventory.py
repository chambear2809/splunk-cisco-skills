import csv
import json
import re
from copy import deepcopy
from pathlib import Path

from skills.shared.scripts.audit_addon_archive_inventory import (
    INVENTORY,
    REGISTRY,
    ROOT,
    TYPES,
    audit,
)


def fixtures():
    registry = {
        "apps": [
            {
                "splunkbase_id": "1",
                "latest_release_version": "2",
                "latest_verified_version": "1",
                "skill": "example",
                "app_name": "Example",
            }
        ]
    }
    types = {"entries": [{"splunkbase_id": "1", "app_type": "addon"}]}
    inventory = {
        "packages": [
            {
                "splunkbase_id": "1",
                "listing_version": "2",
                "reviewed_pin": "1",
                "skill": "example",
                "app_name": "Example",
                "sha256": "a" * 64,
                "publisher_sha256": "a" * 64,
                "roots": [{"root": "Example", "app_conf_version": "2"}],
            }
        ]
    }
    return registry, types, inventory


def test_inventory_detects_missing_and_changed_addons():
    registry, types, inventory = fixtures()
    assert audit(registry, types, inventory) == []
    missing = {"packages": []}
    assert audit(registry, types, missing)
    changed = deepcopy(inventory)
    changed["packages"][0]["listing_version"] = "3"
    changed["packages"][0]["publisher_sha256"] = "b" * 64
    errors = audit(registry, types, changed)
    assert any("listing_version" in error for error in errors)
    assert any("digest" in error for error in errors)


def test_bad_registry_types_and_archive_metadata_fail_closed():
    registry, types, inventory = fixtures()
    assert audit({"apps": registry["apps"] * 2}, types, inventory)
    types["entries"][0]["app_type"] = "adonn"
    assert audit(registry, types, {"packages": []})
    types["entries"][0]["app_type"] = "addon"
    for change in (
        {"sha256": None},
        {"roots": [{}]},
        {"roots": [{"root": "Example", "app_conf_version": "1"}]},
    ):
        result = audit(
            registry, types, {"packages": [inventory["packages"][0] | change]}
        )
        assert result


def test_recorded_inventory_and_release_diffs_agree():
    inventory = json.loads(INVENTORY.read_text())
    assert (
        audit(
            json.loads(REGISTRY.read_text()), json.loads(TYPES.read_text()), inventory
        )
        == []
    )
    with INVENTORY.with_suffix(".csv").open(newline="") as handle:
        rows = csv.reader(handle)
        next(rows)
        for package, row in zip(inventory["packages"], rows, strict=True):
            assert row == [
                package["splunkbase_id"],
                package["label"],
                package["skill"],
                package["reviewed_pin"],
                package["listing_version"],
                package["sha256"],
                ", ".join(package["input_stanza_types"]),
                ", ".join(package["input_types_not_named_in_owning_skill"]),
                str(len(package["view_files"])),
            ]
    changed = {
        p["splunkbase_id"]: p
        for p in inventory["packages"]
        if p["listing_version"] != p["reviewed_pin"]
    }
    differences = json.loads(
        (ROOT / "docs/splunkbase-addon-version-differences-2026-12-19.json").read_text()
    )
    for entry in differences["packages"]:
        package = changed.pop(entry["splunkbase_id"])
        for field in ("reviewed_pin", "listing_version", "label"):
            assert entry[field] == package[field]
        assert entry["listing_sha256"] == package["sha256"]
        if entry["status"] == "compared":
            assert re.fullmatch("[0-9a-f]{64}", entry["reviewed_archive_sha256"])
        else:
            assert entry["status"] == "not_compared" and entry["reason"]
    assert not changed


def test_catalog_only_handoffs_match_evidence():
    catalog = json.loads(
        (ROOT / "skills/splunk-supported-addons-setup/catalog.json").read_text()
    )
    routes = catalog["official_glossary"]["routes"]
    evidence = "docs/splunkbase-catalog-only-package-review-2026-12-18.md"
    rows = re.findall(
        r"^\| (\d+) \| \S+ (\S+) \| `[0-9a-f]{64}`", (ROOT / evidence).read_text(), re.M
    )
    assert len(rows) == len(dict(rows)) == 21
    expected = dict(rows)
    for route in routes.values():
        if package := route.get("inspected_package"):
            assert package["evidence"] == evidence
            assert expected.pop(package["splunkbase_id"]) == package["version"]
            assert package["inputs"] and package["views"]
    assert not expected


def test_owner_references_cover_every_inspected_listing():
    for package in json.loads(INVENTORY.read_text())["packages"]:
        reference = (ROOT / "skills" / package["skill"] / "reference.md").read_text()
        section = reference.split(
            f"### {package['label']} ({package['splunkbase_id']})\n", 1
        )[1].split("\n##", 1)[0]
        assert f"Reviewed pin `{package['reviewed_pin']}`" in section
        assert f"Inspected listing `{package['listing_version']}`" in section
        for stanza in package["input_stanza_types"]:
            assert f"`{stanza}`" in section
        for view in package["view_files"]:
            assert f"`{Path(view).stem}`" in section
        if not package["view_files"]:
            assert "No view or panel files" in section


def test_all_registered_addons_resolve_by_id(monkeypatch, capsys):
    import runpy
    import sys

    renderer = ROOT / "skills/splunk-supported-addons-setup/scripts/render_assets.py"
    main = runpy.run_path(str(renderer))["main"]
    for package in json.loads(INVENTORY.read_text())["packages"]:
        app_id = package["splunkbase_id"]
        monkeypatch.setattr(
            sys,
            "argv",
            [
                str(renderer),
                "--phase",
                "render",
                "--dry-run",
                "--json",
                "--profile",
                app_id,
            ],
        )
        assert main() == 0
        response = json.loads(capsys.readouterr().out)
        if app_id in ("833", "3412"):
            assert response["profile"]["add_on"]["splunkbase_id"] == app_id
            continue
        handoff = response["coverage"]
        assert handoff["handoff_skill"] == package["skill"]
        registered = handoff["registered_package"]
        for field in ("splunkbase_id", "listing_version", "reviewed_pin"):
            assert registered[field] == package[field]
        assert (ROOT / registered["reference"]).is_file()


def test_supplemental_routes_are_review_only(tmp_path, monkeypatch, capsys):
    import runpy
    import sys

    renderer = ROOT / "skills/splunk-supported-addons-setup/scripts/render_assets.py"
    main = runpy.run_path(str(renderer))["main"]
    routes = json.loads((renderer.parents[1] / "catalog.json").read_text())[
        "official_glossary"
    ]["routes"]
    seen = set()
    for key, route in routes.items():
        if not (review := route.get("package_review")):
            continue
        app_id = review["splunkbase_id"]
        seen.add(app_id)
        monkeypatch.setattr(
            sys,
            "argv",
            [
                str(renderer),
                "--phase",
                "render",
                "--json",
                "--profile",
                app_id,
                "--output-dir",
                str(tmp_path),
            ],
        )
        assert main() == 0
        assert json.loads(capsys.readouterr().out)["coverage"]["key"] == key
        assert review["validation"] in (tmp_path / key / "handoff-plan.md").read_text()
        assert (
            "install_app.sh" not in (tmp_path / key / "install-commands.sh").read_text()
        )
    assert seen == {
        "5601",
        "5602",
        "5603",
        "5640",
        "5641",
        "5579",
        "3719",
        "1915",
        "1808",
    }
    assert "readiness_source_pack" not in routes["microsoft-hyper-v"]
