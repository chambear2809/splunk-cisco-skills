#!/usr/bin/env python3
"""Read-only Splunk Observability Cloud MTS growth and utilization auditor.

Connects strictly read-only to Splunk Observability Cloud REST and SignalFlow
APIs using a mode-600 token file (never CLI token flags), cross-references
active MTS against charts and detectors (excluding catch-all '*' wildcards),
detects high-cardinality dimensions and MPM ruleset gaps, and generates
concise Markdown (.md), JSON (.json), and Word (.docx) optimization reports.
"""

from __future__ import annotations

import argparse
import datetime as dt
import fnmatch
import json
import os
import random
import re
import sys
import time
from collections import defaultdict
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

SHARED_LIB_DIR = Path(__file__).resolve().parents[2] / "shared" / "lib"
if str(SHARED_LIB_DIR) not in sys.path:
    sys.path.insert(0, str(SHARED_LIB_DIR))

from secure_secret_file import (  # noqa: E402
    SecureSecretFileError,
    read_private_text_file,
)

VALID_REALMS: tuple[str, ...] = (
    "us0",
    "us1",
    "us2",
    "eu0",
    "eu1",
    "eu2",
    "jp0",
    "au0",
    "ch0",
    "uk0",
    "de0",
    "fr0",
    "in0",
    "sg0",
    "ca0",
)

FORBIDDEN_SECRET_FLAGS: tuple[str, ...] = (
    "--token",
    "--api-token",
    "--access-token",
    "--o11y-token",
    "--sf-token",
)

# SignalFlow data('metric.name', ...) or data("metric.name", ...)
DATA_CALL_RE = re.compile(
    r"""\bdata\s*\(\s*(?P<quote>['"])(?P<metric>[^'"]+)(?P=quote)""",
    re.MULTILINE,
)

CATCH_ALL_PATTERNS: frozenset[str] = frozenset({"*", "**", ".*", "*.*", "?"})

SYSTEM_METRIC_PREFIXES: tuple[str, ...] = ("sf.org.", "sf.internal.")

EPHEMERAL_DIMENSION_KEYS: frozenset[str] = frozenset(
    {
        "pod_uid",
        "k8s.pod.uid",
        "container_id",
        "container.id",
        "trace_id",
        "span_id",
        "request_id",
        "aws_request_id",
        "correlation_id",
        "session_id",
        "transaction_id",
        "user_id",
        "uuid",
        "http.url",
        "http_url",
        "url.full",
        "db.statement",
        "client_port",
        "source_port",
        "net.peer.port",
        "client.address",
        "ip",
    }
)

HIGH_VALUE_METRIC_HINTS: tuple[str, ...] = (
    "error",
    "errors",
    "latency",
    "duration",
    "availability",
    "uptime",
    "slo",
    "sli",
    "cpu.utilization",
    "memory.utilization",
    "disk.utilization",
    "http.server",
    "rpc.server",
    "service.request",
)

ARCHIVE_METRIC_HINTS: tuple[str, ...] = (
    "audit",
    "billing",
    "capacity",
    "compliance",
    "cost",
    "license",
    "quota",
    "usage",
)

ON_DEMAND_METRIC_HINTS: tuple[str, ...] = (
    "debug",
    "trace",
    "staging",
    "dev",
    "test",
    "canary",
    "experimental",
    "go.gc",
    "jvm.gc",
    "process.runtime",
)

DROP_METRIC_HINTS: tuple[str, ...] = (
    "deprecated",
    "legacy",
    "tmp",
    "scratch",
    "unused",
    "scrape_samples",
)

_RETRYABLE_STATUSES = {429, 502, 503, 504}


class AuditError(Exception):
    """Raised when an audit preflight, API call, or report step fails."""


def reject_forbidden_cli_flags(argv: list[str]) -> None:
    """Fail closed if any inline secret flag is passed on the command line."""
    for arg in argv:
        flag = arg.split("=", 1)[0]
        if flag in FORBIDDEN_SECRET_FLAGS:
            raise AuditError(
                f"Refusing {flag}: never pass Observability API tokens on the "
                "command line. Store the token in a chmod 600 file and pass "
                "--token-file /path/to/token (or set SPLUNK_O11Y_TOKEN_FILE)."
            )


def load_token_from_file(token_file: Path) -> str:
    """Read the Observability API token from a private mode-600 file."""
    try:
        token = read_private_text_file(token_file, label="Observability API token file")
    except SecureSecretFileError as exc:
        raise AuditError(str(exc)) from exc
    if not token:
        raise AuditError(f"Observability API token file is empty: {token_file}")
    return token


def is_catch_all_pattern(pattern: str) -> bool:
    """Return True if a SignalFlow data() metric pattern is a catch-all wildcard."""
    stripped = pattern.strip()
    if not stripped:
        return True
    if stripped in CATCH_ALL_PATTERNS:
        return True
    # Pure wildcard characters with optional dots/slashes/underscores (e.g. "*.*")
    if set(stripped) <= {"*", "?", ".", "_", "/"}:
        return True
    return False


def extract_signalflow_metrics(program_text: str) -> tuple[set[str], set[str]]:
    """Extract (effective_metric_patterns, catch_all_patterns) from SignalFlow."""
    effective: set[str] = set()
    catch_all: set[str] = set()
    if not program_text:
        return effective, catch_all
    for match in DATA_CALL_RE.finditer(program_text):
        metric = match.group("metric").strip()
        if not metric:
            continue
        if is_catch_all_pattern(metric):
            catch_all.add(metric)
        else:
            effective.add(metric)
    return effective, catch_all


def _retry_after_seconds(exc: HTTPError, attempt: int) -> float:
    retry_after = exc.headers.get("Retry-After") if exc.headers else None
    if retry_after:
        try:
            return max(0.0, float(retry_after))
        except (TypeError, ValueError):
            pass
    return min(20.0, (2.0**attempt) + random.random())


class ReadOnlyO11yClient:
    """Strictly read-only HTTP client for Splunk Observability Cloud APIs."""

    def __init__(self, realm: str, token: str, timeout: int = 30, max_retries: int = 3) -> None:
        self.realm = realm
        self._token = token
        self.timeout = timeout
        self.max_retries = max(1, max_retries)
        self.api_base = f"https://api.{realm}.signalfx.com"
        self.stream_base = f"https://stream.{realm}.signalfx.com"

    def _headers(self, accept: str = "application/json", content_type: str | None = None) -> dict[str, str]:
        headers = {
            "X-SF-Token": self._token,
            "Accept": accept,
            "User-Agent": "splunk-observability-mts-audit/1 (+splunk-cisco-skills)",
        }
        if content_type:
            headers["Content-Type"] = content_type
        return headers

    def get_json(self, path: str, params: dict[str, Any] | None = None) -> Any:
        """Perform a read-only HTTP GET and parse JSON response."""
        url = f"{self.api_base}{path}"
        if params:
            url = f"{url}?{urlencode(params)}"
        last_err: Exception | None = None
        for attempt in range(self.max_retries):
            req = Request(url, headers=self._headers(), method="GET")
            try:
                with urlopen(req, timeout=self.timeout) as resp:
                    raw = resp.read().decode("utf-8", errors="replace")
                    return json.loads(raw) if raw.strip() else {}
            except HTTPError as exc:
                if exc.code in _RETRYABLE_STATUSES and attempt + 1 < self.max_retries:
                    time.sleep(_retry_after_seconds(exc, attempt))
                    last_err = exc
                    continue
                raise AuditError(f"GET {path} failed with HTTP {exc.code} (realm={self.realm})") from exc
            except URLError as exc:
                if attempt + 1 < self.max_retries:
                    time.sleep(min(10.0, 2.0**attempt))
                    last_err = exc
                    continue
                raise AuditError(f"GET {path} failed: {exc.reason} (realm={self.realm})") from exc
        raise AuditError(f"GET {path} failed after retries: {last_err}")

    def paginate_results(
        self,
        path: str,
        *,
        params: dict[str, Any] | None = None,
        page_size: int = 1000,
        max_pages: int = 25,
    ) -> tuple[list[dict[str, Any]], int, bool]:
        """Paginate standard SignalFx {count, results} endpoints.

        Note: Some metadata endpoints (such as /v2/metrictimeseries) report
        partial or per-page counts (or cap count at 200,000), so a full page
        (len(batch) == page_size) must continue paginating until a short page
        is returned or max_pages is exhausted.
        """
        results: list[dict[str, Any]] = []
        total_count = 0
        truncated = False
        last_batch_len = 0
        partial_count = False
        base_params = dict(params or {})
        for page in range(max_pages):
            req_params = {**base_params, "limit": page_size, "offset": page * page_size}
            payload = self.get_json(path, params=req_params)
            if isinstance(payload, list):
                results.extend(item for item in payload if isinstance(item, dict))
                total_count = len(results)
                last_batch_len = len(payload)
                break
            if not isinstance(payload, dict):
                break
            batch = payload.get("results") or []
            if not isinstance(batch, list):
                break
            last_batch_len = len(batch)
            results.extend(item for item in batch if isinstance(item, dict))
            raw_count = payload.get("count")
            if isinstance(raw_count, int):
                total_count = max(total_count, raw_count, len(results))
            else:
                total_count = max(total_count, len(results))
            partial_count = bool(payload.get("partialCount")) or partial_count
            if last_batch_len < page_size:
                break
            if (
                not partial_count
                and isinstance(raw_count, int)
                and raw_count > page_size
                and len(results) >= raw_count
                and path != "/v2/metrictimeseries"
            ):
                break
        else:
            if last_batch_len >= page_size or len(results) < total_count or partial_count:
                truncated = True
        return results, total_count, truncated

    def execute_signalflow(
        self,
        program: str,
        *,
        start_ms: int,
        stop_ms: int,
        resolution_ms: int = 3600_000,
    ) -> dict[str, Any]:
        """Run a read-only SignalFlow query via POST /v2/signalflow/execute."""
        query = urlencode(
            {
                "start": start_ms,
                "stop": stop_ms,
                "resolution": resolution_ms,
                "immediate": "true",
            }
        )
        url = f"{self.stream_base}/v2/signalflow/execute?{query}"
        req = Request(
            url,
            data=program.encode("utf-8"),
            headers=self._headers(accept="text/event-stream", content_type="text/plain"),
            method="POST",
        )
        metadata: dict[str, dict[str, Any]] = {}
        series_points: dict[str, list[tuple[int, float]]] = defaultdict(list)

        try:
            with urlopen(req, timeout=max(self.timeout, 60)) as resp:
                event_type = ""
                data_lines: list[str] = []
                for raw_line in resp:
                    line = raw_line.decode("utf-8", errors="replace").rstrip("\r\n")
                    if line.startswith("event:"):
                        event_type = line.split(":", 1)[1].strip()
                    elif line.startswith("data:"):
                        data_lines.append(line.split(":", 1)[1].lstrip())
                    elif line == "":
                        if data_lines:
                            payload_str = "\n".join(data_lines)
                            _process_signalflow_event(event_type, payload_str, metadata, series_points)
                        event_type = ""
                        data_lines = []
                if data_lines:
                    _process_signalflow_event(event_type, "\n".join(data_lines), metadata, series_points)
        except HTTPError as exc:
            raise AuditError(f"SignalFlow execute failed with HTTP {exc.code} (realm={self.realm})") from exc
        except URLError as exc:
            raise AuditError(f"SignalFlow execute failed: {exc.reason} (realm={self.realm})") from exc

        return {"metadata": metadata, "series": dict(series_points)}


def _process_signalflow_event(
    event_type: str,
    payload_str: str,
    metadata: dict[str, dict[str, Any]],
    series_points: dict[str, list[tuple[int, float]]],
) -> None:
    try:
        payload = json.loads(payload_str)
    except json.JSONDecodeError:
        return
    if not isinstance(payload, dict):
        return
    if event_type == "error":
        message = payload.get("message") or payload.get("error") or str(payload)
        raise AuditError(f"SignalFlow returned error event: {message}")
    if event_type == "control-message":
        ctrl_event = str(payload.get("event") or "").upper()
        if ctrl_event in {"CHANNEL_ABORT", "JOB_ABORT", "ABORT"}:
            reason = payload.get("abortInfo") or payload.get("message") or ctrl_event
            raise AuditError(f"SignalFlow computation aborted ({ctrl_event}): {reason}")
        return
    if event_type == "metadata":
        tsid = str(payload.get("tsId", ""))
        props = payload.get("properties")
        if tsid and isinstance(props, dict):
            metadata[tsid] = props
    elif event_type == "data":
        ts_ms = int(payload.get("logicalTimestampMs", 0) or 0)
        for item in payload.get("data") or []:
            if not isinstance(item, dict):
                continue
            tsid = str(item.get("tsId", ""))
            val = item.get("value")
            if tsid and isinstance(val, (int, float)):
                series_points[tsid].append((ts_ms, float(val)))


def detect_realm(token: str, candidates: tuple[str, ...] = VALID_REALMS) -> tuple[str, dict[str, Any]]:
    """Auto-detect Observability realm by probing read-only GET /v2/organization."""
    for realm in candidates:
        client = ReadOnlyO11yClient(realm=realm, token=token, timeout=10, max_retries=1)
        try:
            org = client.get_json("/v2/organization")
            if isinstance(org, dict) and (org.get("id") or org.get("organizationName")):
                return realm, org
        except AuditError:
            continue
    raise AuditError(
        "Unable to auto-detect Splunk Observability Cloud realm across "
        f"{', '.join(candidates)}. Verify the token in --token-file has read "
        "permissions or pass --realm explicitly."
    )


def summarize_growth_series(points: list[tuple[int, float]]) -> dict[str, Any]:
    """Compute start, end, min, max, delta, and pct growth for a time series."""
    if not points:
        return {
            "start": None,
            "end": None,
            "min": None,
            "max": None,
            "delta": None,
            "growth_pct": None,
            "sample_count": 0,
        }
    ordered = sorted(points, key=lambda item: item[0])
    values = [v for _, v in ordered]
    start_val = values[0]
    end_val = values[-1]
    delta = end_val - start_val
    growth_pct = (delta / start_val * 100.0) if start_val > 0 else None
    return {
        "start": round(start_val, 2),
        "end": round(end_val, 2),
        "min": round(min(values), 2),
        "max": round(max(values), 2),
        "delta": round(delta, 2),
        "growth_pct": round(growth_pct, 2) if growth_pct is not None else None,
        "sample_count": len(values),
    }


def _extract_mpm_covered_metrics(rulesets: list[dict[str, Any]]) -> dict[str, list[str]]:
    """Map metric names to existing MPM ruleset types/actions."""
    covered: dict[str, list[str]] = defaultdict(list)
    for ruleset in rulesets:
        if not isinstance(ruleset, dict):
            continue
        metric_name = str(ruleset.get("metricName") or ruleset.get("metric") or "").strip()
        if not metric_name:
            continue
        actions: list[str] = []
        routing = ruleset.get("routingRule")
        if isinstance(routing, dict) and routing.get("destination"):
            actions.append(f"route:{routing['destination']}")
        if ruleset.get("aggregationRules"):
            actions.append("aggregate")
        if ruleset.get("exceptionRules"):
            actions.append("exception")
        if not actions:
            actions.append("ruleset")
        covered[metric_name].extend(actions)
    return dict(covered)


def classify_unutilized_metric(
    metric_name: str,
    mts_count: int,
    high_card_dims: list[str],
    has_mpm_rule: bool,
) -> tuple[str, str, int]:
    """Recommend disposition (Archive/Aggregate/On-Demand/Drop/Keep Real-Time).

    Returns (disposition, rationale, estimated_mts_savings).
    """
    lower = metric_name.lower()

    if any(hint in lower for hint in DROP_METRIC_HINTS):
        return (
            "Drop",
            "Deprecated or low-value noise pattern with zero chart/detector usage.",
            mts_count,
        )

    if high_card_dims:
        est_savings = int(mts_count * 0.75)
        dim_preview = ", ".join(high_card_dims[:3])
        return (
            "Aggregate",
            f"High-cardinality dimensions ({dim_preview}) inflate MTS; roll up to coarse service/cluster dimensions via MPM Aggregation.",
            est_savings,
        )

    if any(hint in lower for hint in HIGH_VALUE_METRIC_HINTS):
        return (
            "Keep Real-Time",
            "Golden-signal or incident-triage metric likely queried ad-hoc in Metric Finder/APM during outages; verify before archiving.",
            0,
        )

    if any(hint in lower for hint in ARCHIVE_METRIC_HINTS):
        return (
            "Archive",
            "Compliance, capacity, or audit-oriented metric with no real-time charts/detectors; route to MPM Archived Metrics.",
            mts_count,
        )

    if any(hint in lower for hint in ON_DEMAND_METRIC_HINTS):
        return (
            "On-Demand / Collector Filter",
            "Debug, runtime, or non-production telemetry; filter at OTel Collector and re-enable on demand when troubleshooting.",
            mts_count,
        )

    if has_mpm_rule:
        return (
            "Archive",
            "Existing MPM ruleset present; review routing rule and consider archiving unutilized dimensions.",
            int(mts_count * 0.5),
        )

    return (
        "Archive",
        "Zero chart/detector references over the audit window; route to MPM Archived Metrics first to retain forensic history before dropping.",
        mts_count,
    )


def analyze_audit_snapshot(snapshot: dict[str, Any]) -> dict[str, Any]:
    """Pure-Python analysis of collected (or offline fixture) observability data."""
    org = snapshot.get("organization") or {}
    realm = str(snapshot.get("realm") or "unknown")
    days = int(snapshot.get("days") or 30)
    token_filter = [str(t).strip() for t in (snapshot.get("token_filter") or []) if str(t).strip()]
    generated_at = str(
        snapshot.get("generated_at")
        or dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    )

    charts = snapshot.get("charts") or []
    detectors = snapshot.get("detectors") or []
    rulesets = snapshot.get("metric_rulesets") or []
    mts_records = snapshot.get("mts_sample") or []
    mts_total_count = int(snapshot.get("mts_total_count") or len(mts_records))
    mts_truncated = bool(snapshot.get("mts_truncated", False))
    signalflow_summary = snapshot.get("signalflow") or {}
    warnings = list(snapshot.get("warnings") or [])

    # 1. Cross-reference chart & detector SignalFlow references
    exact_chart_refs: dict[str, set[str]] = defaultdict(set)
    glob_chart_refs: list[tuple[str, str]] = []
    exact_detector_refs: dict[str, set[str]] = defaultdict(set)
    glob_detector_refs: list[tuple[str, str]] = []
    wildcard_exclusions: list[dict[str, str]] = []

    for chart in charts:
        if not isinstance(chart, dict):
            continue
        cid = str(chart.get("id") or "")
        cname = str(chart.get("name") or cid or "unnamed-chart")
        effective, catch_all = extract_signalflow_metrics(str(chart.get("programText") or ""))
        for pat in sorted(catch_all):
            wildcard_exclusions.append({"type": "chart", "id": cid, "name": cname, "pattern": pat})
        for pat in effective:
            if any(ch in pat for ch in ("*", "?", "[")):
                glob_chart_refs.append((pat, cid or cname))
            else:
                exact_chart_refs[pat].add(cid or cname)

    for det in detectors:
        if not isinstance(det, dict):
            continue
        did = str(det.get("id") or "")
        dname = str(det.get("name") or did or "unnamed-detector")
        effective, catch_all = extract_signalflow_metrics(str(det.get("programText") or ""))
        for pat in sorted(catch_all):
            wildcard_exclusions.append({"type": "detector", "id": did, "name": dname, "pattern": pat})
        for pat in effective:
            if any(ch in pat for ch in ("*", "?", "[")):
                glob_detector_refs.append((pat, did or dname))
            else:
                exact_detector_refs[pat].add(did or dname)

    # 2. Aggregate active MTS per metric, token attribution, and dimension cardinality
    metric_mts_counts: dict[str, int] = defaultdict(int)
    metric_tokens: dict[str, set[str]] = defaultdict(set)
    metric_dim_values: dict[str, dict[str, set[str]]] = defaultdict(lambda: defaultdict(set))
    global_dim_values: dict[str, set[str]] = defaultdict(set)
    global_dim_metrics: dict[str, set[str]] = defaultdict(set)
    token_mts_counts: dict[str, int] = defaultdict(int)
    system_mts_count = 0

    token_id_to_name = snapshot.get("token_id_to_name") if isinstance(snapshot.get("token_id_to_name"), dict) else {}
    token_filter_lower = {t.lower() for t in token_filter}
    for tid, tname in token_id_to_name.items():
        if str(tid).lower() in token_filter_lower:
            token_filter_lower.add(str(tname).lower())

    has_explicit_tokens_on_mts = any(
        isinstance(r, dict)
        and (
            r.get("tokenName")
            or (isinstance(r.get("dimensions"), dict) and (r["dimensions"].get("tokenName") or r["dimensions"].get("sf_token")))
            or r.get("sf_token")
        )
        for r in mts_records
    )

    for rec in mts_records:
        if not isinstance(rec, dict):
            continue
        metric_name = str(rec.get("metric") or rec.get("sf_metric") or "").strip()
        if not metric_name:
            continue
        dims = rec.get("dimensions") if isinstance(rec.get("dimensions"), dict) else {}
        token_name = str(
            rec.get("tokenName")
            or dims.get("tokenName")
            or dims.get("sf_token")
            or rec.get("sf_token")
            or "unattributed"
        )
        if token_filter_lower and has_explicit_tokens_on_mts and token_name.lower() not in token_filter_lower:
            continue

        if metric_name.startswith(SYSTEM_METRIC_PREFIXES):
            system_mts_count += 1
            continue

        metric_mts_counts[metric_name] += 1
        metric_tokens[metric_name].add(token_name)
        token_mts_counts[token_name] += 1

        for dkey, dval in dims.items():
            if not isinstance(dkey, str) or dkey.startswith("sf_") or dkey == "tokenName":
                continue
            sval = str(dval)
            metric_dim_values[metric_name][dkey].add(sval)
            global_dim_values[dkey].add(sval)
            global_dim_metrics[dkey].add(metric_name)

    # 3. Existing MPM rulesets
    mpm_rulesets_available = bool(snapshot.get("mpm_rulesets_available", True))
    mpm_covered = _extract_mpm_covered_metrics(rulesets) if mpm_rulesets_available else {}

    # 4. Evaluate utilization and cardinality per metric
    utilized_metrics: list[dict[str, Any]] = []
    unutilized_metrics: list[dict[str, Any]] = []
    total_customer_mts = sum(metric_mts_counts.values())

    for metric_name, mts_count in sorted(
        metric_mts_counts.items(), key=lambda item: (-item[1], item[0])
    ):
        chart_hits = set(exact_chart_refs.get(metric_name, set()))
        for pat, ref_id in glob_chart_refs:
            if fnmatch.fnmatchcase(metric_name, pat):
                chart_hits.add(ref_id)

        detector_hits = set(exact_detector_refs.get(metric_name, set()))
        for pat, ref_id in glob_detector_refs:
            if fnmatch.fnmatchcase(metric_name, pat):
                detector_hits.add(ref_id)

        high_card_dims: list[str] = []
        for dkey, dvals in metric_dim_values[metric_name].items():
            if dkey.lower() in EPHEMERAL_DIMENSION_KEYS or (
                len(dvals) >= 20 and len(dvals) >= max(5, int(mts_count * 0.5))
            ):
                high_card_dims.append(f"{dkey} ({len(dvals)} vals)")

        mpm_actions = mpm_covered.get(metric_name, []) if mpm_rulesets_available else []
        has_mpm = bool(mpm_actions) if mpm_rulesets_available else False

        entry: dict[str, Any] = {
            "metric": metric_name,
            "active_mts": mts_count,
            "share_pct": round((mts_count / total_customer_mts * 100.0), 2)
            if total_customer_mts
            else 0.0,
            "chart_count": len(chart_hits),
            "detector_count": len(detector_hits),
            "tokens": sorted(metric_tokens[metric_name]),
            "high_cardinality_dimensions": sorted(high_card_dims),
            "mpm_rules": mpm_actions,
            "mpm_gap": (not has_mpm) if mpm_rulesets_available else None,
        }

        if chart_hits or detector_hits:
            utilized_metrics.append(entry)
        else:
            disposition, rationale, est_savings = classify_unutilized_metric(
                metric_name, mts_count, high_card_dims, has_mpm
            )
            entry["recommended_disposition"] = disposition
            entry["rationale"] = rationale
            entry["estimated_mts_savings"] = est_savings
            unutilized_metrics.append(entry)

    # 5. Global high-cardinality dimension ranking
    high_cardinality_dimensions: list[dict[str, Any]] = []
    for dkey, dvals in global_dim_values.items():
        is_ephemeral = dkey.lower() in EPHEMERAL_DIMENSION_KEYS
        if is_ephemeral or len(dvals) >= 10:
            high_cardinality_dimensions.append(
                {
                    "dimension": dkey,
                    "unique_values_sampled": len(dvals),
                    "affected_metrics": len(global_dim_metrics[dkey]),
                    "ephemeral_pattern": is_ephemeral,
                    "recommendation": (
                        "Drop or aggregate away in OTel Collector / MPM Aggregation"
                        if is_ephemeral
                        else "Review fan-out; keep only if required for alerting/filtering"
                    ),
                }
            )
    high_cardinality_dimensions.sort(
        key=lambda item: (not item["ephemeral_pattern"], -item["unique_values_sampled"], item["dimension"])
    )

    # 6. Token attribution (merge SignalFlow token stats + sampled active MTS)
    token_id_to_name = snapshot.get("token_id_to_name") if isinstance(snapshot.get("token_id_to_name"), dict) else {}
    resolved_token_filter_lower = set(token_filter_lower)
    for tid, tname in token_id_to_name.items():
        if str(tid).lower() in token_filter_lower:
            resolved_token_filter_lower.add(str(tname).lower())

    sf_tokens = signalflow_summary.get("active_mts_by_token") or {}
    token_rows: list[dict[str, Any]] = []
    all_token_names = sorted(set(token_mts_counts.keys()) | set(sf_tokens.keys()))
    for tname in all_token_names:
        if resolved_token_filter_lower and tname.lower() not in resolved_token_filter_lower:
            continue
        sf_stat = sf_tokens.get(tname) or {}
        token_rows.append(
            {
                "token": tname,
                "sampled_active_mts": token_mts_counts.get(tname, 0),
                "signalflow_latest_mts": sf_stat.get("end"),
                "signalflow_growth_pct": sf_stat.get("growth_pct"),
            }
        )
    token_rows.sort(
        key=lambda r: (
            -(r["signalflow_latest_mts"] or 0),
            -r["sampled_active_mts"],
            r["token"],
        )
    )

    unutilized_mts_total = sum(m["active_mts"] for m in unutilized_metrics)
    reclaimable_mts_total = sum(m.get("estimated_mts_savings", 0) for m in unutilized_metrics)
    mpm_gap_count: int | None = (
        sum(1 for m in unutilized_metrics if m["mpm_gap"]) if mpm_rulesets_available else None
    )

    disposition_summary: dict[str, dict[str, int]] = defaultdict(lambda: {"metrics": 0, "mts": 0, "savings": 0})
    for m in unutilized_metrics:
        disp = m["recommended_disposition"]
        disposition_summary[disp]["metrics"] += 1
        disposition_summary[disp]["mts"] += m["active_mts"]
        disposition_summary[disp]["savings"] += m["estimated_mts_savings"]

    return {
        "metadata": {
            "generated_at": generated_at,
            "realm": realm,
            "organization_name": org.get("organizationName") or org.get("name") or "Unknown",
            "organization_id": org.get("id") or "Unknown",
            "lookback_days": days,
            "scope": f"Tokens: {', '.join(token_filter)}" if token_filter else "Organization-wide",
            "token_filter": token_filter,
            "read_only": True,
        },
        "summary": {
            "charts_scanned": len(charts),
            "detectors_scanned": len(detectors),
            "mpm_rulesets_available": mpm_rulesets_available,
            "mpm_rulesets_found": len(rulesets) if mpm_rulesets_available else None,
            "mts_total_reported": mts_total_count,
            "mts_sampled": len(mts_records),
            "mts_sample_truncated": mts_truncated,
            "system_mts_excluded": system_mts_count,
            "customer_metrics_total": len(metric_mts_counts),
            "customer_mts_total": total_customer_mts,
            "utilized_metrics_count": len(utilized_metrics),
            "unutilized_metrics_count": len(unutilized_metrics),
            "unutilized_mts_total": unutilized_mts_total,
            "unutilized_mts_pct": round(
                (unutilized_mts_total / total_customer_mts * 100.0), 2
            )
            if total_customer_mts
            else 0.0,
            "mpm_gap_metrics_count": mpm_gap_count,
            "estimated_reclaimable_mts": reclaimable_mts_total,
            "catch_all_wildcard_exclusions": len(wildcard_exclusions),
        },
        "growth": {
            "active_mts": signalflow_summary.get("active_mts") or summarize_growth_series([]),
            "custom_mts": signalflow_summary.get("custom_mts") or summarize_growth_series([]),
            "mts_created": signalflow_summary.get("mts_created") or summarize_growth_series([]),
        },
        "token_attribution": token_rows,
        "disposition_summary": dict(disposition_summary),
        "top_unutilized_metrics": unutilized_metrics[:50],
        "top_utilized_metrics": utilized_metrics[:25],
        "high_cardinality_dimensions": high_cardinality_dimensions[:30],
        "wildcard_exclusions": wildcard_exclusions[:30],
        "warnings": warnings,
    }


def collect_live_snapshot(
    *,
    realm: str,
    token: str,
    days: int,
    token_filter: list[str],
    max_mts_pages: int = 10,
) -> dict[str, Any]:
    """Collect read-only audit data from Splunk Observability Cloud APIs."""
    warnings: list[str] = []

    if realm == "auto":
        resolved_realm, org = detect_realm(token)
    else:
        resolved_realm = realm
        client_probe = ReadOnlyO11yClient(realm=resolved_realm, token=token)
        org = client_probe.get_json("/v2/organization")

    client = ReadOnlyO11yClient(realm=resolved_realm, token=token)

    # Paginate charts & detectors
    charts, _, charts_trunc = client.paginate_results("/v2/chart", max_pages=25)
    if charts_trunc:
        warnings.append("Chart inventory exceeded pagination cap (25,000 charts); utilization map may be partial.")

    detectors, _, det_trunc = client.paginate_results("/v2/detector", max_pages=25)
    if det_trunc:
        warnings.append("Detector inventory exceeded pagination cap (25,000 detectors); utilization map may be partial.")

    # Existing MPM rulesets
    mpm_rulesets_available = True
    try:
        rulesets, _, _ = client.paginate_results("/v2/metricruleset", max_pages=10)
    except AuditError as exc:
        rulesets = []
        mpm_rulesets_available = False
        warnings.append(f"Could not read /v2/metricruleset (MPM coverage marked unknown): {exc}")

    # Active MTS sample (Splunk /v2/metrictimeseries does not expose ingest tokenId on customer MTS)
    mts_query = "sf_metric:* AND sf_isActive:true"
    if token_filter:
        warnings.append(
            "Splunk /v2/metrictimeseries does not index ingest tokenId on customer MTS; "
            "SignalFlow token attribution is filtered to --tokens while the active MTS sample is org-wide."
        )

    mts_sample, mts_total_count, mts_truncated = client.paginate_results(
        "/v2/metrictimeseries",
        params={"query": mts_query},
        page_size=1000,
        max_pages=max_mts_pages,
    )
    if mts_truncated:
        warnings.append(
            f"Active MTS sample capped at {len(mts_sample)} of {mts_total_count} active MTS "
            f"(--max-mts-pages={max_mts_pages})."
        )

    # Resolve tokenId -> tokenName mapping via /v2/dimension (key:tokenId)
    token_id_to_name: dict[str, str] = {}
    try:
        dim_rows, _, _ = client.paginate_results(
            "/v2/dimension", params={"query": "key:tokenId"}, page_size=100, max_pages=10
        )
        for row in dim_rows:
            if not isinstance(row, dict):
                continue
            tid = str(row.get("value") or "").strip()
            props = row.get("customProperties") if isinstance(row.get("customProperties"), dict) else {}
            tname = str(props.get("tokenName") or tid).strip()
            if tid:
                token_id_to_name[tid] = tname
    except AuditError:
        pass

    # SignalFlow MTS growth & token attribution over --days
    now_ms = int(time.time() * 1000)
    start_ms = now_ms - (days * 86400 * 1000)
    resolution_ms = 3600_000 if days <= 30 else 86400_000

    signalflow_data: dict[str, Any] = {
        "active_mts": summarize_growth_series([]),
        "custom_mts": summarize_growth_series([]),
        "mts_created": summarize_growth_series([]),
        "active_mts_by_token": {},
    }

    sf_queries = [
        ("active_mts", "data('sf.org.numActiveTimeSeries').sum().publish()"),
        ("custom_mts", "data('sf.org.numCustomMetrics').sum().publish()"),
        ("mts_created", "data('sf.org.numMetricTimeSeriesCreated').sum().publish()"),
    ]
    for key, prog in sf_queries:
        try:
            res = client.execute_signalflow(
                prog, start_ms=start_ms, stop_ms=now_ms, resolution_ms=resolution_ms
            )
            combined: list[tuple[int, float]] = []
            for pts in res["series"].values():
                combined.extend(pts)
            signalflow_data[key] = summarize_growth_series(combined)
        except AuditError as exc:
            warnings.append(f"SignalFlow query for {key} unavailable: {exc}")

    try:
        tok_res = client.execute_signalflow(
            "data('sf.org.numCustomMetricsByToken').publish()",
            start_ms=start_ms,
            stop_ms=now_ms,
            resolution_ms=resolution_ms,
        )
        by_token: dict[str, Any] = {}
        for tsid, pts in tok_res["series"].items():
            props = tok_res["metadata"].get(tsid) or {}
            tid = str(props.get("tokenId") or "").strip()
            tname = str(
                props.get("tokenName")
                or token_id_to_name.get(tid)
                or props.get("sf_token")
                or tid
                or tsid
            )
            by_token[tname] = summarize_growth_series(pts)
        signalflow_data["active_mts_by_token"] = by_token
    except AuditError as exc:
        warnings.append(f"SignalFlow per-token attribution unavailable: {exc}")

    return {
        "organization": org if isinstance(org, dict) else {},
        "realm": resolved_realm,
        "days": days,
        "token_filter": token_filter,
        "generated_at": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "charts": charts,
        "detectors": detectors,
        "metric_rulesets": rulesets,
        "mpm_rulesets_available": mpm_rulesets_available,
        "token_id_to_name": token_id_to_name,
        "mts_sample": mts_sample,
        "mts_total_count": mts_total_count,
        "mts_truncated": mts_truncated,
        "signalflow": signalflow_data,
        "warnings": warnings,
    }


def _fmt_num(val: Any) -> str:
    if val is None:
        return "N/A"
    if isinstance(val, float):
        return f"{val:,.0f}" if val.is_integer() else f"{val:,.2f}"
    if isinstance(val, int):
        return f"{val:,}"
    return str(val)


def _fmt_pct(val: Any) -> str:
    if val is None:
        return "N/A"
    sign = "+" if isinstance(val, (int, float)) and val > 0 else ""
    return f"{sign}{val:.1f}%"


def render_markdown_report(report: dict[str, Any]) -> str:
    """Render a concise, executive-friendly Markdown optimization report."""
    meta = report["metadata"]
    summary = report["summary"]
    growth = report["growth"]
    lines: list[str] = [
        "# Splunk Observability Cloud — MTS Growth & Utilization Audit",
        "",
        f"- **Organization:** `{meta['organization_name']}` (`{meta['organization_id']}`)",
        f"- **Realm:** `{meta['realm']}` | **Window:** Last {meta['lookback_days']} days | **Scope:** {meta['scope']}",
        f"- **Generated (UTC):** `{meta['generated_at']}` | **Mode:** Strictly Read-Only",
        "",
        "## 1. Executive Summary",
        "",
        "| Metric | Value |",
        "|---|---|",
        f"| Active MTS (Sampled / Reported) | {_fmt_num(summary['customer_mts_total'])} / {_fmt_num(summary['mts_total_reported'])} |",
        f"| Customer Metric Names Analyzed | {_fmt_num(summary['customer_metrics_total'])} |",
        f"| Charts / Detectors Scanned | {_fmt_num(summary['charts_scanned'])} / {_fmt_num(summary['detectors_scanned'])} |",
        f"| Unutilized Metrics (0 Chart & 0 Detector Refs) | {_fmt_num(summary['unutilized_metrics_count'])} ({_fmt_num(summary['unutilized_mts_total'])} MTS, {summary['unutilized_mts_pct']:.1f}%) |",
        f"| Existing MPM Rulesets / Uncovered Gaps | {_fmt_num(summary['mpm_rulesets_found'])} / {_fmt_num(summary['mpm_gap_metrics_count'])} |",
        f"| Estimated Reclaimable MTS (Sampled) | {_fmt_num(summary['estimated_reclaimable_mts'])} |",
        f"| Catch-All `*` Wildcards Excluded | {_fmt_num(summary['catch_all_wildcard_exclusions'])} |",
        "",
    ]

    if report["warnings"]:
        lines.append("> **Audit Notices:**")
        for w in report["warnings"]:
            lines.append(f"> - {w}")
        lines.append("")

    # Section 2: MTS Growth Trend
    lines.extend(
        [
            f"## 2. MTS Growth Trend ({meta['lookback_days']}-Day Window)",
            "",
            "| SignalFlow Series | Start | End | Peak | Delta | Growth % |",
            "|---|---|---|---|---|---|",
        ]
    )
    for label, key in (
        ("Total Active MTS (`sf.org.numActiveTimeSeries`)", "active_mts"),
        ("Custom Active MTS (`sf.org.numCustomMetrics`)", "custom_mts"),
        ("New MTS Created (`sf.org.numMetricTimeSeriesCreated`)", "mts_created"),
    ):
        g = growth.get(key) or {}
        lines.append(
            f"| {label} | {_fmt_num(g.get('start'))} | {_fmt_num(g.get('end'))} | "
            f"{_fmt_num(g.get('max'))} | {_fmt_num(g.get('delta'))} | {_fmt_pct(g.get('growth_pct'))} |"
        )
    lines.append("")

    # Section 3: Ingest Token Attribution
    lines.extend(
        [
            "## 3. Ingest Token Attribution",
            "",
            "| Ingest Token | SignalFlow Latest MTS | Growth % | Sampled Active MTS |",
            "|---|---|---|---|",
        ]
    )
    if report["token_attribution"]:
        for row in report["token_attribution"][:20]:
            lines.append(
                f"| `{row['token']}` | {_fmt_num(row['signalflow_latest_mts'])} | "
                f"{_fmt_pct(row['signalflow_growth_pct'])} | {_fmt_num(row['sampled_active_mts'])} |"
            )
    else:
        lines.append("| _No token attribution data observed_ | N/A | N/A | 0 |")
    lines.append("")

    # Section 4: Top Unutilized Metrics & MPM Ruleset Gaps
    lines.extend(
        [
            "## 4. Top Unutilized Metrics & MPM Ruleset Gaps",
            "",
            "Metrics below have **zero explicit or scoped-glob references** in charts or detectors (catch-all `*` wildcards excluded).",
            "",
            "| Metric | Active MTS | Share | MPM Rule | Recommended Action | Est. Savings | Rationale |",
            "|---|---|---|---|---|---|---|",
        ]
    )
    if report["top_unutilized_metrics"]:
        for m in report["top_unutilized_metrics"][:25]:
            if m["mpm_gap"] is None:
                mpm_str = "Unknown (API unavailable)"
            elif m["mpm_rules"]:
                mpm_str = ", ".join(m["mpm_rules"])
            else:
                mpm_str = "Gap (None)"
            lines.append(
                f"| `{m['metric']}` | {_fmt_num(m['active_mts'])} | {m['share_pct']:.1f}% | "
                f"{mpm_str} | **{m['recommended_disposition']}** | "
                f"{_fmt_num(m['estimated_mts_savings'])} | {m['rationale']} |"
            )
    else:
        lines.append("| _No unutilized metrics found in sample_ | 0 | 0.0% | - | - | 0 | - |")
    lines.append("")

    # Section 5: High-Cardinality Dimensions
    lines.extend(
        [
            "## 5. High-Cardinality Dimensions",
            "",
            "| Dimension Key | Unique Values (Sampled) | Affected Metrics | Ephemeral Pattern | Recommendation |",
            "|---|---|---|---|---|",
        ]
    )
    if report["high_cardinality_dimensions"]:
        for d in report["high_cardinality_dimensions"][:15]:
            ephemeral_flag = "Yes" if d["ephemeral_pattern"] else "No"
            lines.append(
                f"| `{d['dimension']}` | {_fmt_num(d['unique_values_sampled'])} | "
                f"{_fmt_num(d['affected_metrics'])} | {ephemeral_flag} | {d['recommendation']} |"
            )
    else:
        lines.append("| _No high-cardinality dimensions flagged in sample_ | 0 | 0 | No | - |")
    lines.append("")

    # Section 6: Wildcard Exclusions
    if report["wildcard_exclusions"]:
        lines.extend(
            [
                "## 6. Catch-All Wildcard Exclusions (`*`)",
                "",
                "The following charts/detectors use catch-all `data('*')` patterns and were **excluded** from marking metrics as utilized:",
                "",
                "| Type | Name | ID | Excluded Pattern |",
                "|---|---|---|---|",
            ]
        )
        for item in report["wildcard_exclusions"][:15]:
            lines.append(
                f"| {item['type']} | {item['name']} | `{item['id']}` | `{item['pattern']}` |"
            )
        lines.append("")

    # Section 7: Decision Framework — Why & When to Keep an Unutilized Metric
    lines.extend(
        [
            "## 7. Decision Framework: Why & When to Keep an Unutilized Metric",
            "",
            "Zero chart or detector references does **not** automatically mean a metric should be dropped. "
            "Use this rubric with service owners before applying MPM rules:",
            "",
            "| Disposition | When to Choose It | Why You Might Still Need It | Next Step |",
            "|---|---|---|---|",
            "| **Keep Real-Time** | Golden-signal, SLO, or incident-triage metrics queried ad-hoc in Metric Finder or built-in APM/IM views | SREs need real-time drill-down during P1 outages even without static charts | Leave real-time; document owner or pin to a service dashboard |",
            "| **Aggregate (MPM)** | High-cardinality metrics driven by `pod_uid`, `container_id`, `instance`, or `url` dimensions | Preserves real-time dashboards/alerts at 5–20% of the MTS cost | Plan an MPM Aggregation Rule (`splunk-observability-metrics-pipeline-setup`) |",
            "| **Archive (MPM)** | Compliance, audit, capacity planning, seasonal/quarterly, or post-mortem forensics metrics | Retains historical data at lower cost with on-demand restore when needed | Route to MPM Archived Metrics (`splunk-observability-metrics-pipeline-setup`) |",
            "| **On-Demand / Collector Filter** | Verbose debug, runtime, or non-prod metrics only needed during active troubleshooting | Keeps app instrumentation intact so collection can be toggled on without deploys | Filter in OTel Collector (`splunk-observability-otel-collector-setup`) |",
            "| **Drop** | Broken/duplicate metrics, accidental UUID/URL leaks, deprecated services, or unwanted exporter noise | Zero operational, compliance, or forensic value — pure MTS waste | Drop at OTel Collector (preferred) or via MPM Drop rule |",
            "",
            "## 8. Recommended Next Steps",
            "",
            "1. **Review top unutilized metrics with service owners** using the disposition table above (start with **Archive** before **Drop** when unsure).",
            "2. **Plan MPM Aggregation / Archive / Drop rules** (render-first, non-mutating):",
            "   ```bash",
            f"   bash skills/splunk-observability-metrics-pipeline-setup/scripts/setup.sh --render --realm {meta['realm']} --action aggregate --metric <metric-name>",
            "   ```",
            "3. **Eliminate ephemeral dimensions at the source** using `splunk-observability-otel-collector-setup` to reduce both MTS and network egress.",
            "4. **Re-run this read-only audit after 14–30 days** to verify MTS reduction and catch new cardinality spikes.",
            "",
        ]
    )

    return "\n".join(lines)


def write_docx_report(report: dict[str, Any], output_path: Path) -> tuple[bool, str]:
    """Generate a formatted Word (.docx) report if python-docx is installed."""
    try:
        from docx import Document
        from docx.oxml import OxmlElement
        from docx.oxml.ns import qn
        from docx.shared import Inches, Pt, RGBColor
    except ImportError:
        return (
            False,
            "python-docx is not installed; skipping .docx generation. "
            "Install with `pip install python-docx` to enable Word export.",
        )

    def _shade_cell(cell: Any, fill_hex: str) -> None:
        tc_pr = cell._tc.get_or_add_tcPr()
        shd = OxmlElement("w:shd")
        shd.set(qn("w:fill"), fill_hex)
        tc_pr.append(shd)

    def _add_styled_table(headers: list[str], rows: list[list[str]]) -> None:
        table = doc.add_table(rows=1, cols=len(headers))
        table.style = "Table Grid"
        hdr_cells = table.rows[0].cells
        for idx, text in enumerate(headers):
            hdr_cells[idx].text = text
            _shade_cell(hdr_cells[idx], "1B365D")
            for p in hdr_cells[idx].paragraphs:
                for run in p.runs:
                    run.bold = True
                    run.font.size = Pt(9)
                    run.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
        for r_idx, row_vals in enumerate(rows):
            row_cells = table.add_row().cells
            fill = "F4F7FA" if r_idx % 2 == 1 else "FFFFFF"
            for c_idx, val in enumerate(row_vals):
                row_cells[c_idx].text = str(val)
                _shade_cell(row_cells[c_idx], fill)
                for p in row_cells[c_idx].paragraphs:
                    for run in p.runs:
                        run.font.size = Pt(8.5)

    meta = report["metadata"]
    summary = report["summary"]
    growth = report["growth"]

    doc = Document()
    for section in doc.sections:
        section.top_margin = Inches(0.75)
        section.bottom_margin = Inches(0.75)
        section.left_margin = Inches(0.75)
        section.right_margin = Inches(0.75)

    title = doc.add_heading("Splunk Observability Cloud — MTS Optimization Audit", level=0)
    if title.runs:
        title.runs[0].font.color.rgb = RGBColor(0x1B, 0x36, 0x5D)

    subtitle = doc.add_paragraph(
        f"Organization: {meta['organization_name']} ({meta['organization_id']})  |  "
        f"Realm: {meta['realm']}  |  Window: {meta['lookback_days']} days  |  Scope: {meta['scope']}"
    )
    subtitle.runs[0].font.size = Pt(9.5)
    subtitle.runs[0].font.color.rgb = RGBColor(0x4A, 0x55, 0x68)

    doc.add_paragraph(
        f"Generated (UTC): {meta['generated_at']}  |  Audit Mode: Strictly Read-Only"
    ).runs[0].font.size = Pt(8.5)

    # 1. Executive Summary
    doc.add_heading("1. Executive Summary", level=1)
    _add_styled_table(
        ["Key Metric", "Observed Value"],
        [
            ["Active MTS (Sampled / Reported)", f"{_fmt_num(summary['customer_mts_total'])} / {_fmt_num(summary['mts_total_reported'])}"],
            ["Customer Metric Names Analyzed", _fmt_num(summary["customer_metrics_total"])],
            ["Charts / Detectors Scanned", f"{_fmt_num(summary['charts_scanned'])} / {_fmt_num(summary['detectors_scanned'])}"],
            [
                "Unutilized Metrics (0 Chart & 0 Detector Refs)",
                f"{_fmt_num(summary['unutilized_metrics_count'])} ({_fmt_num(summary['unutilized_mts_total'])} MTS, {summary['unutilized_mts_pct']:.1f}%)",
            ],
            ["Existing MPM Rulesets / Uncovered Gaps", f"{_fmt_num(summary['mpm_rulesets_found'])} / {_fmt_num(summary['mpm_gap_metrics_count'])}"],
            ["Estimated Reclaimable MTS (Sampled)", _fmt_num(summary["estimated_reclaimable_mts"])],
            ["Catch-All '*' Wildcards Excluded", _fmt_num(summary["catch_all_wildcard_exclusions"])],
        ],
    )

    if report["warnings"]:
        doc.add_heading("Audit Notices", level=2)
        for warning in report["warnings"]:
            doc.add_paragraph(warning, style="List Bullet")

    # 2. MTS Growth Trend
    doc.add_heading(f"2. MTS Growth Trend ({meta['lookback_days']}-Day Window)", level=1)
    growth_rows = []
    for label, key in (
        ("Total Active MTS", "active_mts"),
        ("Custom Active MTS", "custom_mts"),
        ("New MTS Created", "mts_created"),
    ):
        g = growth.get(key) or {}
        growth_rows.append(
            [
                label,
                _fmt_num(g.get("start")),
                _fmt_num(g.get("end")),
                _fmt_num(g.get("max")),
                _fmt_num(g.get("delta")),
                _fmt_pct(g.get("growth_pct")),
            ]
        )
    _add_styled_table(["SignalFlow Series", "Start", "End", "Peak", "Delta", "Growth %"], growth_rows)

    # 3. Ingest Token Attribution
    doc.add_heading("3. Ingest Token Attribution", level=1)
    token_rows = [
        [
            r["token"],
            _fmt_num(r["signalflow_latest_mts"]),
            _fmt_pct(r["signalflow_growth_pct"]),
            _fmt_num(r["sampled_active_mts"]),
        ]
        for r in report["token_attribution"][:20]
    ] or [["No token attribution data observed", "N/A", "N/A", "0"]]
    _add_styled_table(
        ["Ingest Token", "SignalFlow Latest MTS", "Growth %", "Sampled Active MTS"],
        token_rows,
    )

    # 4. Top Unutilized Metrics & MPM Ruleset Gaps
    doc.add_heading("4. Top Unutilized Metrics & MPM Ruleset Gaps", level=1)
    doc.add_paragraph(
        "Metrics below have zero explicit or scoped-glob references in charts or detectors "
        "(catch-all '*' wildcards excluded)."
    )
    unutil_rows = [
        [
            m["metric"],
            _fmt_num(m["active_mts"]),
            f"{m['share_pct']:.1f}%",
            "Unknown" if m["mpm_gap"] is None else (", ".join(m["mpm_rules"]) if m["mpm_rules"] else "Gap"),
            m["recommended_disposition"],
            _fmt_num(m["estimated_mts_savings"]),
        ]
        for m in report["top_unutilized_metrics"][:25]
    ] or [["No unutilized metrics found", "0", "0.0%", "-", "-", "0"]]
    _add_styled_table(
        ["Metric", "Active MTS", "Share", "MPM Rule", "Disposition", "Est. Savings"],
        unutil_rows,
    )

    # 5. High-Cardinality Dimensions
    doc.add_heading("5. High-Cardinality Dimensions", level=1)
    dim_rows = [
        [
            d["dimension"],
            _fmt_num(d["unique_values_sampled"]),
            _fmt_num(d["affected_metrics"]),
            "Yes" if d["ephemeral_pattern"] else "No",
            d["recommendation"],
        ]
        for d in report["high_cardinality_dimensions"][:15]
    ] or [["No high-cardinality dimensions flagged", "0", "0", "No", "-"]]
    _add_styled_table(
        ["Dimension", "Unique Values", "Metrics", "Ephemeral", "Recommendation"],
        dim_rows,
    )

    # 6. Decision Framework
    doc.add_heading("6. Decision Framework: Why & When to Keep an Unutilized Metric", level=1)
    doc.add_paragraph(
        "An unutilized metric is not automatically safe to drop. Review each candidate "
        "with service owners using the rubric below before creating MPM rules:"
    )
    _add_styled_table(
        ["Disposition", "When to Choose It", "Why You Might Still Need It", "Implementation"],
        [
            [
                "Keep Real-Time",
                "Golden-signal, SLO, or incident-triage metrics queried ad-hoc in Metric Finder or APM/IM views",
                "Needed for live P1 outage drill-down even without static dashboards",
                "No change; document owner",
            ],
            [
                "Aggregate (MPM)",
                "High-cardinality metrics inflated by pod_uid, container_id, instance, or URL dimensions",
                "Preserves real-time visibility at 5-20% of the MTS cost",
                "MPM Aggregation Rule",
            ],
            [
                "Archive (MPM)",
                "Compliance, audit, capacity planning, seasonal, or forensic metrics",
                "Retains history at lower cost with on-demand restore",
                "MPM Archived Metrics",
            ],
            [
                "On-Demand / Collector Filter",
                "Verbose debug, runtime, or non-prod metrics needed only during active debugging",
                "Keeps app instrumentation intact; toggle on without deploys",
                "OTel Collector filter",
            ],
            [
                "Drop",
                "Duplicate/broken metrics, UUID/URL leaks, deprecated services, or unwanted exporter noise",
                "Zero operational or compliance value — pure MTS waste",
                "Drop at Collector or MPM",
            ],
        ],
    )

    # 7. Next Steps
    doc.add_heading("7. Recommended Next Steps", level=1)
    for step in (
        "Review top unutilized metrics with service owners; prefer Archive over Drop when uncertain.",
        "Use splunk-observability-metrics-pipeline-setup to render MPM Archive, Aggregation, or Drop plans.",
        "Use splunk-observability-otel-collector-setup to strip ephemeral dimensions at the collector.",
        "Re-run this read-only audit after 14-30 days to confirm MTS reduction.",
    ):
        doc.add_paragraph(step, style="List Number")

    output_path.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(output_path))
    return True, f"Wrote {output_path}"


def parse_args(argv: list[str]) -> argparse.Namespace:
    reject_forbidden_cli_flags(argv)
    parser = argparse.ArgumentParser(
        description="Read-only Splunk Observability Cloud MTS growth & utilization auditor."
    )
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--preflight", action="store_true", help="Verify local prerequisites and token file permissions.")
    mode.add_argument("--live-check", action="store_true", help="Verify read-only connectivity via GET /v2/organization.")
    mode.add_argument("--audit", action="store_true", help="Run full read-only MTS audit and generate reports.")

    parser.add_argument(
        "--realm",
        default=os.environ.get("SPLUNK_O11Y_REALM") or "us0",
        help="Splunk Observability realm (e.g. us0, us1, eu0) or 'auto' to detect.",
    )
    parser.add_argument(
        "--token-file",
        default=os.environ.get("SPLUNK_O11Y_TOKEN_FILE") or "",
        help="Path to mode-600 Observability API token file (defaults to SPLUNK_O11Y_TOKEN_FILE).",
    )
    parser.add_argument(
        "--tokens",
        default="",
        help="Optional comma-separated ingest token names/IDs to scope the audit.",
    )
    parser.add_argument(
        "--days",
        type=int,
        default=30,
        help="Lookback window in days for SignalFlow MTS growth queries (default: 30).",
    )
    parser.add_argument(
        "--max-mts-pages",
        type=int,
        default=10,
        help="Maximum /v2/metrictimeseries pages (1,000 MTS/page) to sample (default: 10).",
    )
    parser.add_argument(
        "--output-dir",
        default=str(Path(__file__).resolve().parents[3] / "splunk-observability-mts-audit-rendered"),
        help="Output directory for generated reports.",
    )
    parser.add_argument(
        "--format",
        choices=("md", "docx", "both"),
        default="both",
        help="Report format(s) to generate: md, docx, or both (default: both).",
    )
    parser.add_argument(
        "--input-json",
        default="",
        help="Optional offline JSON snapshot file to analyze and render without live API calls.",
    )
    parser.add_argument("--json", action="store_true", help="Emit machine-readable summary JSON to stdout.")
    return parser.parse_args(argv)


def _validate_realm_arg(realm: str) -> str:
    cleaned = realm.strip().lower()
    if cleaned != "auto" and cleaned not in VALID_REALMS:
        raise AuditError(
            f"Unsupported realm '{realm}'. Valid realms: {', '.join(VALID_REALMS)}, or 'auto'."
        )
    return cleaned


def run_preflight(args: argparse.Namespace) -> dict[str, Any]:
    realm = _validate_realm_arg(args.realm)
    token_status = "not_configured"
    token_path = args.token_file.strip()
    if token_path:
        load_token_from_file(Path(token_path))
        token_status = "valid_private_file"

    try:
        import docx  # noqa: F401

        docx_available = True
    except ImportError:
        docx_available = False

    return {
        "status": "ok",
        "mode": "preflight",
        "realm": realm,
        "token_file_status": token_status,
        "python_docx_available": docx_available,
        "output_dir": str(Path(args.output_dir).resolve()),
        "format": args.format,
        "read_only": True,
    }


def run_live_check(args: argparse.Namespace) -> dict[str, Any]:
    realm = _validate_realm_arg(args.realm)
    if not args.token_file.strip():
        raise AuditError(
            "No token file specified. Pass --token-file /path/to/token or set "
            "SPLUNK_O11Y_TOKEN_FILE in your credentials file."
        )
    token = load_token_from_file(Path(args.token_file))
    if realm == "auto":
        resolved_realm, org = detect_realm(token)
    else:
        resolved_realm = realm
        client = ReadOnlyO11yClient(realm=resolved_realm, token=token)
        org = client.get_json("/v2/organization")
    return {
        "status": "ok",
        "mode": "live-check",
        "realm": resolved_realm,
        "organization_name": org.get("organizationName") if isinstance(org, dict) else "Unknown",
        "organization_id": org.get("id") if isinstance(org, dict) else "Unknown",
        "read_only": True,
    }


def run_audit(args: argparse.Namespace) -> dict[str, Any]:
    if not 1 <= args.days <= 365:
        raise AuditError("--days must be between 1 and 365.")
    if not 1 <= args.max_mts_pages <= 100:
        raise AuditError("--max-mts-pages must be between 1 and 100.")

    token_filter = [t.strip() for t in args.tokens.split(",") if t.strip()]

    if args.input_json:
        snapshot = json.loads(Path(args.input_json).read_text(encoding="utf-8"))
        if not isinstance(snapshot, dict):
            raise AuditError("--input-json must contain a JSON object.")
        if token_filter:
            snapshot["token_filter"] = token_filter
        if args.days:
            snapshot.setdefault("days", args.days)
    else:
        realm = _validate_realm_arg(args.realm)
        if not args.token_file.strip():
            raise AuditError(
                "No token file specified. Pass --token-file /path/to/token or set "
                "SPLUNK_O11Y_TOKEN_FILE in your credentials file (or use --input-json for offline mode)."
            )
        token = load_token_from_file(Path(args.token_file))
        snapshot = collect_live_snapshot(
            realm=realm,
            token=token,
            days=args.days,
            token_filter=token_filter,
            max_mts_pages=args.max_mts_pages,
        )

    report = analyze_audit_snapshot(snapshot)
    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    written_files: list[str] = []
    notices: list[str] = []

    json_path = out_dir / "mts-audit-data.json"
    json_path.write_text(json.dumps(report, indent=2, sort_keys=False) + "\n", encoding="utf-8")
    written_files.append(str(json_path))

    if args.format in ("md", "both"):
        md_path = out_dir / "mts-audit-report.md"
        md_path.write_text(render_markdown_report(report) + "\n", encoding="utf-8")
        written_files.append(str(md_path))

    if args.format in ("docx", "both"):
        docx_path = out_dir / "mts-audit-report.docx"
        ok, msg = write_docx_report(report, docx_path)
        if ok:
            written_files.append(str(docx_path))
        elif args.format == "docx":
            raise AuditError(msg)
        else:
            notices.append(msg)

    return {
        "status": "ok",
        "mode": "audit",
        "realm": report["metadata"]["realm"],
        "organization_name": report["metadata"]["organization_name"],
        "scope": report["metadata"]["scope"],
        "summary": report["summary"],
        "written_files": written_files,
        "notices": notices,
        "read_only": True,
    }


def main(argv: list[str] | None = None) -> int:
    try:
        args = parse_args(sys.argv[1:] if argv is None else argv)
        if args.preflight:
            result = run_preflight(args)
        elif args.live_check:
            result = run_live_check(args)
        else:
            result = run_audit(args)
    except AuditError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    if args.json:
        print(json.dumps(result, indent=2))
    else:
        if result["mode"] == "preflight":
            print(
                f"PASS: Preflight OK (realm={result['realm']}, "
                f"token_file={result['token_file_status']}, "
                f"python-docx={'available' if result['python_docx_available'] else 'not installed'})"
            )
        elif result["mode"] == "live-check":
            print(
                f"PASS: Read-only Observability API connectivity OK "
                f"(org={result['organization_name']}, realm={result['realm']})"
            )
        else:
            s = result["summary"]
            print(
                f"PASS: Read-only MTS audit complete for {result['organization_name']} "
                f"(realm={result['realm']}, scope={result['scope']})"
            )
            print(
                f"  Customer metrics: {s['customer_metrics_total']} | "
                f"Unutilized: {s['unutilized_metrics_count']} ({s['unutilized_mts_pct']:.1f}% of sampled MTS) | "
                f"MPM gaps: {s['mpm_gap_metrics_count']} | "
                f"Est. reclaimable MTS: {s['estimated_reclaimable_mts']}"
            )
            for path in result["written_files"]:
                print(f"  Wrote: {path}")
            for notice in result["notices"]:
                print(f"  Notice: {notice}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
