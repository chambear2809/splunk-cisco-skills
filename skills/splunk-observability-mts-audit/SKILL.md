---
name: splunk-observability-mts-audit
description: "Use when the user asks to audit Splunk Observability Cloud MTS growth, custom metric usage, ingest token metric attribution, unutilized metrics, high-cardinality dimensions, or MPM ruleset gaps, and generate Markdown or Word (.docx) optimization reports. Strictly read-only."
compatibility: "No direct Splunk Platform runtime dependency. This workflow can be used alongside Splunk Cloud Platform 10.5.2605 through its documented external APIs or handoffs."
metadata:
  splunk_enterprise_10_9: "not-applicable"
  enterprise_10_9_compatibility_verified: "2026-12-25"
  splunk_enterprise_10_6: "not-applicable"
  enterprise_compatibility_verified: "2026-10-05"
  splunk_cloud_10_5: "not-applicable"
  compatibility_verified: "2026-08-20"
---

# Splunk Observability MTS Audit

Read-only audit of Splunk Observability Cloud Metric Time Series (MTS) growth,
ingest-token attribution, metric utilization against charts and detectors
(excluding catch-all `*` wildcards), high-cardinality dimension detection, and
existing Metrics Pipeline Management (MPM) ruleset gaps. Generates concise
Markdown (`.md`), structured JSON (`.json`), and formatted Word (`.docx`)
optimization reports with an explicit decision framework for when to keep,
archive, aggregate, filter on-demand, or drop unutilized metrics.

## Prerequisites

| Tool or access | Purpose | Verify |
|---|---|---|
| Bash and Python 3.10+ | Run audit, preflight, and validation scripts | `bash --version && python3 --version` |
| Splunk Observability Cloud API token file (chmod 600) | Read-only REST and SignalFlow queries (never passed on CLI) | `test -r "$SPLUNK_O11Y_TOKEN_FILE"` |
| `SPLUNK_O11Y_REALM` or `--realm auto` | Target Observability realm (e.g., `us0`, `us1`, `eu0`) | `bash skills/splunk-observability-mts-audit/scripts/setup.sh --preflight` |
| Optional `python-docx` | Generate formatted Word (`.docx`) reports (`--format both` gracefully falls back to Markdown if absent) | `python3 -c "import docx"` |

## Workflow Overview

```text
┌───────────┐   ┌────────────────────┐   ┌──────────────────────┐   ┌───────────────────────┐
│ Preflight │ → │ Read-Only API Scan │ → │ Utilization & Gap Map│ → │ Report (.md / .docx)  │
└───────────┘   └────────────────────┘   └──────────────────────┘   └───────────────────────┘
```

## When to Activate

- Auditing Splunk Observability Cloud MTS growth, active custom metrics, or billing-driver spikes.
- Attributing active MTS volume to specific ingest tokens (`--tokens`) or org-wide.
- Finding unutilized metrics by cross-referencing active MTS against charts and detectors (excluding catch-all `*` wildcards).
- Identifying high-cardinality dimensions and gaps in existing MPM rulesets.
- Producing executive-ready Markdown or Word (`.docx`) optimization reports before planning MPM changes with `splunk-observability-metrics-pipeline-setup`.

## Scope

- **Strictly read-only:** Never creates, modifies, or deletes metrics, rulesets, charts, detectors, or tokens.
- **Secret-file guardrail:** Rejects `--token`, `--api-token`, `--access-token`, `--o11y-token`, and `--sf-token` on the CLI. Reads the API token exclusively from `--token-file` (defaulting to `SPLUNK_O11Y_TOKEN_FILE` from `credentials` / `~/.splunk/credentials`) with mode-600 enforcement and never logs token contents.
- **Downstream handoff:** After reviewing the report, use `splunk-observability-metrics-pipeline-setup` to plan MPM Archive, Aggregation, or Drop rules, or `splunk-observability-otel-collector-setup` to filter noisy dimensions at the collector.

See `skills/splunk-observability-mts-audit/reference.md` for API endpoints, SignalFlow queries, wildcard-exclusion rules, and the full Archive vs. Aggregate vs. On-Demand vs. Drop decision rubric.

## Examples

Inspect supported options and modes:

```bash
bash skills/splunk-observability-mts-audit/scripts/setup.sh --help
```

Run offline preflight checks (verifies token-file permissions, realm setting, and `python-docx` availability without making network calls):

```bash
bash skills/splunk-observability-mts-audit/scripts/setup.sh --preflight
```

Run an org-wide 30-day audit generating both Markdown and Word reports:

```bash
bash skills/splunk-observability-mts-audit/scripts/setup.sh --audit \
  --realm us1 \
  --days 30 \
  --format both
```

Run a token-scoped audit with automatic realm detection:

```bash
bash skills/splunk-observability-mts-audit/scripts/setup.sh --audit \
  --realm auto \
  --tokens "prod-k8s-ingest,eks-otel-prod" \
  --days 30 \
  --format both \
  --output-dir ./splunk-observability-mts-audit-rendered
```

Validate scripts offline or verify live read-only connectivity:

```bash
bash skills/splunk-observability-mts-audit/scripts/validate.sh --offline
bash skills/splunk-observability-mts-audit/scripts/validate.sh --live
```

## Troubleshooting

| Issue | Cause | Resolution |
|---|---|---|
| Preflight rejects token file | File permissions are looser than `0600` or file is a symlink | Run `chmod 600 <token-file>` or recreate with `bash skills/shared/scripts/write_secret_file.sh` |
| HTTP 401/403 from Observability API | Token lacks read permissions or realm is incorrect | Confirm token scope (read org/charts/detectors/metrics) or retry with `--realm auto` |
| `.docx` report skipped with `--format both` | `python-docx` is not installed in the active Python environment | Install with `pip install python-docx` or use `--format md` |
| High count of "unutilized" metrics despite active dashboards | Dashboards use catch-all `data('*')` wildcards or ad-hoc Metric Finder queries | Review the Wildcard Exclusions table and apply the Archive/Keep decision rubric before dropping |
| Partial MTS sample in very large orgs | API pagination cap reached on `/v2/metrictimeseries` | Narrow scope with `--tokens` or raise `--max-mts-pages` |
