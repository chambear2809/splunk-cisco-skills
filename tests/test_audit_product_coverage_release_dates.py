"""Regression tests for public release-note date formats."""

import importlib.util
from pathlib import Path


SCRIPT = (
    Path(__file__).parents[1]
    / "skills/splunk-agent-observability-mcp-server-setup/scripts/audit_product_coverage.py"
)
SPEC = importlib.util.spec_from_file_location("audit_product_coverage", SCRIPT)
assert SPEC and SPEC.loader
AUDIT = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(AUDIT)


def test_extract_release_dates_reads_current_markdown_and_legacy_markup() -> None:
    docs = """
# Unrelated examples
Date: **2099-01-01**

# Release Notes

**2026-11-11**
Evaluate selected spans

# Release Notes (SaaS)

**2026-11-24**
Alert history

# Billing and Usage
**2099-01-02**
"""

    assert AUDIT.extract_release_dates(docs) == ["2026-11-11", "2026-11-24"]
    assert AUDIT.extract_release_dates(
        '<Update label="2026-11-11">\n# Other content'
    ) == ["2026-11-11"]


def test_newer_markdown_release_is_reported_as_unreviewed() -> None:
    docs = """
# Release Notes (SaaS)

**2026-11-25**
Alert history
"""

    failures = AUDIT.missing_coverage(docs, "", check_release=True)

    assert {
        "id": "unreviewed_release",
        "reason": "newer_release_note_detected",
        "latest_documented_release": "2026-11-25",
        "latest_reviewed_release": AUDIT.LATEST_REVIEWED_RELEASE,
    } in failures
    assert not any(item["id"] == "release_label_not_found" for item in failures)
