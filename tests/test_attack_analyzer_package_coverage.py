"""Regression coverage for the reviewed Attack Analyzer package surface."""

from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "skills/splunk-attack-analyzer-setup/SKILL.md"
REFERENCE = ROOT / "skills/splunk-attack-analyzer-setup/reference.md"


def test_attack_analyzer_package_features_are_documented() -> None:
    text = "\n".join((SKILL.read_text(encoding="utf-8"), REFERENCE.read_text(encoding="utf-8")))
    for marker in (
        "jobs_input",
        "base_url",
        "forensic_components",
        "splunk:aa:job:task",
        "splunk:aa:forensic:<component>",
        "saa_alert_submit_url",
        "Monitoring Dashboard",
        "Splunk_TA_SAA_checkpointer",
    ):
        assert marker in text


def test_attack_analyzer_reviewed_pin_is_distinguished_from_inspected_release() -> None:
    reference = REFERENCE.read_text(encoding="utf-8")
    assert "reviewed registry pin is `1.3.0`" in reference
    assert "inspected public package was `1.3.2`" in reference
