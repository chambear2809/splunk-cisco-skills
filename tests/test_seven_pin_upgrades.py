"""Keep candidate tests distinct from validation of the selected historical pins."""

import json
from pathlib import Path

from tests.test_local_splunk_packages import verify_metadata

DOCS = Path(__file__).resolve().parents[1] / "docs"
PINS = {
    "2934": ("2.2.0", "2.2.1"),
    "3088": ("5.1.1", "5.2.0"),
    "3449": ("6.4.0", "6.13.0"),
    "5160": ("5.0.0", "5.0.1"),
    "5478": ("1.2.0", "1.2.1"),
    "6254": ("4.0.0", "4.0.2"),
    "8704": ("0.4.1", "0.167.0"),
}


def candidates():
    inventory = json.loads(
        (DOCS / "splunkbase-addon-archive-inventory-2026-12-18.json").read_text()
    )
    for item in inventory["packages"]:
        if item["splunkbase_id"] in PINS:
            assert item["sha256"] == item["publisher_sha256"]
            yield item, "cache", item["sha256"]


def test_unavailable_releases_stay_distinct_from_listing_candidates():
    report = json.loads(
        (DOCS / "splunkbase-addon-version-differences-2026-12-19.json").read_text()
    )
    missing = {
        item["splunkbase_id"]: (item["reviewed_pin"], item["listing_version"])
        for item in report["packages"]
        if item["status"] == "not_compared"
    }
    assert missing == PINS
    evidence = (DOCS / "seven-pin-upgrade-review-2026-12-19.md").read_text()
    packages = list(candidates())
    assert len(packages) == len(PINS)
    for record, _, digest in packages:
        key = record["splunkbase_id"]
        old, new = PINS[key]
        assert (record["reviewed_pin"], record["listing_version"]) == (old, new)
        assert (
            f"| {key} | `{record['skill']}` | {old} | {new} | `{digest}` |" in evidence
        )


def test_live_candidate_metadata_and_views():
    verify_metadata(candidates=candidates())
