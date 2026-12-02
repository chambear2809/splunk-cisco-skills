"""Offline unit and smoke tests for splunk-observability-mts-audit."""

from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path
from unittest import mock

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
SKILL_DIR = REPO_ROOT / "skills" / "splunk-observability-mts-audit"
SETUP_SH = SKILL_DIR / "scripts" / "setup.sh"
VALIDATE_SH = SKILL_DIR / "scripts" / "validate.sh"
AUDIT_PY = SKILL_DIR / "scripts" / "audit_mts.py"


def _load_audit_module():
    spec = importlib.util.spec_from_file_location("audit_mts", AUDIT_PY)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _sample_snapshot() -> dict:
    return {
        "organization": {"id": "org-test-123", "organizationName": "Acme Observability"},
        "realm": "us1",
        "days": 30,
        "token_filter": [],
        "generated_at": "2026-12-01T12:00:00Z",
        "charts": [
            {
                "id": "chart-1",
                "name": "CPU Overview",
                "programText": "A = data('cpu.utilization').mean(by=['host']).publish()",
            },
            {
                "id": "chart-2",
                "name": "K8s Pod Memory",
                "programText": "data('k8s.pod.memory.*').publish()",
            },
            {
                "id": "chart-wildcard",
                "name": "Ad-Hoc Explorer",
                "programText": "data('*').publish()",
            },
        ],
        "detectors": [
            {
                "id": "det-1",
                "name": "High Error Rate",
                "programText": "data(\"service.errors.count\").sum().publish()",
            },
            {
                "id": "det-wildcard",
                "name": "Catch-All Detector",
                "programText": "data('**').publish()",
            },
        ],
        "metric_rulesets": [
            {
                "metricName": "billing.audit.events",
                "routingRule": {"destination": "Archived"},
            }
        ],
        "mts_sample": [
            # Utilized via explicit chart
            {
                "metric": "cpu.utilization",
                "tokenName": "prod-k8s-ingest",  # gitleaks:allow
                "dimensions": {"host": "node-1", "cluster": "prod-a"},
            },
            # Utilized via scoped glob chart
            {
                "metric": "k8s.pod.memory.usage",
                "tokenName": "prod-k8s-ingest",  # gitleaks:allow
                "dimensions": {"cluster": "prod-a", "namespace": "checkout"},
            },
            # Utilized via detector
            {
                "metric": "service.errors.count",
                "tokenName": "prod-apm-ingest",
                "dimensions": {"service.name": "checkout"},
            },
            # Unutilized high-cardinality metric (ephemeral pod_uid) -> Aggregate
            *[
                {
                    "metric": "custom.worker.queue.depth",
                    "tokenName": "prod-k8s-ingest",  # gitleaks:allow
                    "dimensions": {"service.name": "worker", "pod_uid": f"uid-{i}"},
                }
                for i in range(6)
            ],
            # Unutilized golden-signal metric -> Keep Real-Time
            {
                "metric": "http.server.duration",
                "tokenName": "prod-apm-ingest",
                "dimensions": {"service.name": "payments"},
            },
            # Unutilized compliance/audit metric with existing MPM rule -> Archive
            {
                "metric": "billing.audit.events",
                "tokenName": "prod-apm-ingest",
                "dimensions": {"env": "prod"},
            },
            # Unutilized debug metric -> On-Demand / Collector Filter
            {
                "metric": "app.debug.cache.misses",
                "tokenName": "staging-ingest",
                "dimensions": {"env": "staging"},
            },
            # Unutilized deprecated metric -> Drop
            {
                "metric": "legacy.v1.deprecated.counter",
                "tokenName": "staging-ingest",
                "dimensions": {"env": "staging"},
            },
            # Internal system metric -> excluded from customer counts
            {
                "metric": "sf.org.numActiveTimeSeries",
                "tokenName": "prod-k8s-ingest",  # gitleaks:allow
                "dimensions": {},
            },
        ],
        "mts_total_count": 14,
        "mts_truncated": False,
        "signalflow": {
            "active_mts": {
                "start": 100000,
                "end": 125000,
                "min": 98000,
                "max": 128000,
                "delta": 25000,
                "growth_pct": 25.0,
                "sample_count": 30,
            },
            "custom_mts": {
                "start": 40000,
                "end": 55000,
                "min": 39000,
                "max": 56000,
                "delta": 15000,
                "growth_pct": 37.5,
                "sample_count": 30,
            },
            "mts_created": {
                "start": 500,
                "end": 900,
                "min": 400,
                "max": 1200,
                "delta": 400,
                "growth_pct": 80.0,
                "sample_count": 30,
            },
            "active_mts_by_token": {
                "prod-k8s-ingest": {"start": 60000, "end": 80000, "growth_pct": 33.3},
                "prod-apm-ingest": {"start": 30000, "end": 35000, "growth_pct": 16.7},
                "staging-ingest": {"start": 10000, "end": 10000, "growth_pct": 0.0},
            },
        },
        "warnings": [],
    }


def test_help_and_offline_validate():
    for script in (SETUP_SH, VALIDATE_SH):
        res = subprocess.run(
            ["bash", str(script), "--help"],
            capture_output=True,
            text=True,
            check=False,
        )
        assert res.returncode == 0, res.stderr

    val = subprocess.run(
        ["bash", str(VALIDATE_SH), "--offline"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert val.returncode == 0, val.stderr
    assert "PASS:" in val.stdout


@pytest.mark.parametrize(
    "flag",
    ["--token", "--api-token", "--sf-token", "--access-token", "--o11y-token"],
)
def test_secret_flags_rejected(flag: str):
    for cmd in (
        ["bash", str(SETUP_SH), flag, "dummy-value"],
        ["bash", str(SETUP_SH), f"{flag}=dummy-value"],
        ["bash", str(VALIDATE_SH), flag, "dummy-value"],
        [sys.executable, str(AUDIT_PY), "--preflight", flag, "dummy-value"],
    ):
        res = subprocess.run(cmd, capture_output=True, text=True, check=False)
        assert res.returncode != 0, f"Expected failure for {cmd}"


def test_preflight_token_file_permissions(tmp_path: Path):
    token_file = tmp_path / "o11y_token"
    sentinel_secret = "UNITTEST_NEVER_LOG_THIS_TOKEN_VALUE"
    token_file.write_text(f"{sentinel_secret}\n", encoding="utf-8")

    # Loose permissions (0644) must be rejected
    os.chmod(token_file, 0o644)
    bad = subprocess.run(
        [
            "bash",
            str(SETUP_SH),
            "--preflight",
            "--realm",
            "us1",
            "--token-file",
            str(token_file),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert bad.returncode != 0
    assert sentinel_secret not in bad.stdout
    assert sentinel_secret not in bad.stderr

    # Strict permissions (0600) must pass and never print the secret
    os.chmod(token_file, 0o600)
    good = subprocess.run(
        [
            "bash",
            str(SETUP_SH),
            "--preflight",
            "--realm",
            "us1",
            "--token-file",
            str(token_file),
            "--json",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert good.returncode == 0, good.stderr
    assert sentinel_secret not in good.stdout
    assert sentinel_secret not in good.stderr
    payload = json.loads(good.stdout)
    assert payload["token_file_status"] == "valid_private_file"
    assert payload["read_only"] is True


def test_signalflow_wildcard_exclusion():
    mod = _load_audit_module()
    effective, catch_all = mod.extract_signalflow_metrics(
        "data('*').publish(); data('**').publish(); data('k8s.pod.*').publish(); data(\"cpu.utilization\").publish()"
    )
    assert effective == {"k8s.pod.*", "cpu.utilization"}
    assert catch_all == {"*", "**"}


def test_offline_audit_org_wide_and_token_filtered(tmp_path: Path):
    fixture = tmp_path / "snapshot.json"
    fixture.write_text(json.dumps(_sample_snapshot()), encoding="utf-8")

    # 1. Org-wide audit
    out_org = tmp_path / "org-report"
    res = subprocess.run(
        [
            "bash",
            str(SETUP_SH),
            "--audit",
            "--input-json",
            str(fixture),
            "--output-dir",
            str(out_org),
            "--format",
            "both",
            "--json",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert res.returncode == 0, res.stderr
    summary_out = json.loads(res.stdout)
    assert summary_out["status"] == "ok"
    assert summary_out["read_only"] is True

    data = json.loads((out_org / "mts-audit-data.json").read_text(encoding="utf-8"))
    assert data["summary"]["utilized_metrics_count"] == 3
    assert data["summary"]["unutilized_metrics_count"] == 5
    assert data["summary"]["catch_all_wildcard_exclusions"] == 2
    assert data["summary"]["system_mts_excluded"] == 1
    assert data["summary"]["mpm_gap_metrics_count"] == 4

    by_metric = {m["metric"]: m for m in data["top_unutilized_metrics"]}
    assert by_metric["custom.worker.queue.depth"]["recommended_disposition"] == "Aggregate"
    assert by_metric["http.server.duration"]["recommended_disposition"] == "Keep Real-Time"
    assert by_metric["billing.audit.events"]["recommended_disposition"] == "Archive"
    assert by_metric["billing.audit.events"]["mpm_gap"] is False
    assert by_metric["app.debug.cache.misses"]["recommended_disposition"] == "On-Demand / Collector Filter"
    assert by_metric["legacy.v1.deprecated.counter"]["recommended_disposition"] == "Drop"

    md_text = (out_org / "mts-audit-report.md").read_text(encoding="utf-8")
    assert "Decision Framework: Why & When to Keep an Unutilized Metric" in md_text
    assert "Catch-All Wildcard Exclusions" in md_text
    assert "splunk-observability-metrics-pipeline-setup" in md_text

    # Offline validate.sh with --rendered-dir
    val = subprocess.run(
        ["bash", str(VALIDATE_SH), "--offline", "--rendered-dir", str(out_org)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert val.returncode == 0, val.stderr

    # 2. Token-scoped audit (--tokens staging-ingest)
    out_tok = tmp_path / "tok-report"
    res_tok = subprocess.run(
        [
            "bash",
            str(SETUP_SH),
            "--audit",
            "--input-json",
            str(fixture),
            "--tokens",
            "staging-ingest",
            "--output-dir",
            str(out_tok),
            "--format",
            "md",
            "--json",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert res_tok.returncode == 0, res_tok.stderr
    tok_data = json.loads((out_tok / "mts-audit-data.json").read_text(encoding="utf-8"))
    assert tok_data["metadata"]["token_filter"] == ["staging-ingest"]
    assert tok_data["summary"]["customer_metrics_total"] == 2
    assert len(tok_data["token_attribution"]) == 1
    assert tok_data["token_attribution"][0]["token"] == "staging-ingest"


def test_detect_realm_auto():
    mod = _load_audit_module()

    def fake_get_json(self, path, params=None):
        if self.realm == "eu0":
            return {"id": "org-eu", "organizationName": "EU Org"}
        raise mod.AuditError("HTTP 401")

    with mock.patch.object(mod.ReadOnlyO11yClient, "get_json", fake_get_json):
        realm, org = mod.detect_realm("dummy-token", candidates=("us0", "us1", "eu0"))
    assert realm == "eu0"
    assert org["id"] == "org-eu"
    assert "eu1" in mod.VALID_REALMS
    assert "eu2" in mod.VALID_REALMS


def test_paginate_results_continues_when_mts_count_matches_page_size():
    mod = _load_audit_module()
    client = mod.ReadOnlyO11yClient(realm="us0", token="dummy")
    calls = []

    def fake_get_json(path, params=None):
        calls.append(params["offset"])
        if params["offset"] == 0:
            return {"count": 2, "results": [{"id": "1"}, {"id": "2"}]}
        return {"count": 2, "results": [{"id": "3"}, {"id": "4"}]}

    with mock.patch.object(client, "get_json", side_effect=fake_get_json):
        items, total, truncated = client.paginate_results("/v2/metrictimeseries", page_size=2, max_pages=2)
    assert calls == [0, 2]
    assert len(items) == 4
    assert total == 4
    assert truncated is True


def test_signalflow_rejects_error_and_channel_abort_events():
    mod = _load_audit_module()
    with pytest.raises(mod.AuditError, match="error event"):
        mod._process_signalflow_event("error", json.dumps({"message": "bad query"}), {}, {})
    with pytest.raises(mod.AuditError, match="CHANNEL_ABORT"):
        mod._process_signalflow_event("control-message", json.dumps({"event": "CHANNEL_ABORT"}), {}, {})


def test_token_id_filter_and_unavailable_mpm_rulesets():
    mod = _load_audit_module()
    snap = _sample_snapshot()
    snap["token_filter"] = ["TOK_ID_1"]
    snap["token_id_to_name"] = {"TOK_ID_1": "prod-k8s-ingest"}
    snap["mpm_rulesets_available"] = False
    snap["metric_rulesets"] = []

    report = mod.analyze_audit_snapshot(snap)
    assert [r["token"] for r in report["token_attribution"]] == ["prod-k8s-ingest"]
    assert report["summary"]["mpm_rulesets_available"] is False
    assert report["summary"]["mpm_rulesets_found"] is None
    assert report["summary"]["mpm_gap_metrics_count"] is None
    assert all(m["mpm_gap"] is None for m in report["top_unutilized_metrics"])
    md = mod.render_markdown_report(report)
    assert "Unknown (API unavailable)" in md
