"""Evidence gates must never turn compatibility or missing access into a live pass."""

import importlib.util
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def module():
    spec = importlib.util.spec_from_file_location(
        "validation_ledger_10_9",
        ROOT / "skills/shared/scripts/generate_enterprise_10_9_validation_ledger.py",
    )
    value = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(value)
    return value


def test_complete_catalog_and_separate_results():
    result = module().build()
    expected = len(list((ROOT / "skills").glob("*/SKILL.md")))
    assert result["skill_count"] == expected
    assert sum(result["compatibility_counts"].values()) == expected
    assert sum(result["functional_counts"].values()) == expected
    for row in result["workflows"]:
        assert row["required_evidence"]
        assert row["cleanup"]
        if row["enterprise_compatibility"] == "supported" and row["observation"] is None:
            assert row["functional_status"] == "pending"


@pytest.mark.parametrize(
    "observation",
    [
        {"status": "pass", "notes": "installed only"},
        {"status": "blocked", "notes": "no access"},
        {
            "status": "pass",
            "notes": "invalid reference",
            "last_verified": "2026-12-25",
            "evidence": ["../secrets"],
        },
    ],
)
def test_incomplete_or_unsafe_evidence_rejected(tmp_path, observation):
    value = module()
    path = tmp_path / "evidence.json"
    path.write_text(
        json.dumps(
            {
                "schema_version": 1,
                "enterprise_version": "10.9.0.3",
                "assessment_date": "2026-12-25",
                "workflows": {"splunk-app-install": observation},
            }
        ),
        encoding="utf-8",
    )
    value.EVIDENCE = path
    with pytest.raises(ValueError):
        value.build()


def test_check_rejects_tampered_generated_ledger(tmp_path, monkeypatch):
    value = module()
    json_output = tmp_path / "ledger.json"
    markdown_output = tmp_path / "ledger.md"
    payload = value.build()
    json_output.write_text(
        json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    markdown_output.write_text(value.markdown(payload), encoding="utf-8")
    value.JSON_OUTPUT = json_output
    value.MD_OUTPUT = markdown_output
    monkeypatch.setattr(
        sys, "argv", ["generate_enterprise_10_9_validation_ledger.py", "--check"]
    )
    assert value.main() == 0

    markdown_output.write_text(
        markdown_output.read_text(encoding="utf-8") + "tampered\n", encoding="utf-8"
    )
    assert value.main() == 1


def test_10_9_lab_evidence_is_separate_from_10_6_release():
    ledger = module()
    result = ledger.build()
    assert result["enterprise_version"] == "10.9.0.3"
    assert all("10.9.0.3" in row["test_target"] for row in result["workflows"])
    assert all(
        result["functional_counts"][key] > 0 for key in ("partial", "blocked", "pending")
    )
    ledger.EVIDENCE = (
        ROOT / "skills/shared/references/splunk_enterprise_10_6_2_5_validation_evidence.json"
    )
    with pytest.raises(ValueError, match="explicitly target"):
        ledger.build()


def test_committed_10_9_ledger_is_current():
    value = module()
    payload = value.build()
    expected_json = json.dumps(payload, indent=2, sort_keys=True) + "\n"
    expected_md = value.markdown(payload)
    assert value.JSON_OUTPUT.read_text(encoding="utf-8") == expected_json
    assert value.MD_OUTPUT.read_text(encoding="utf-8") == expected_md
