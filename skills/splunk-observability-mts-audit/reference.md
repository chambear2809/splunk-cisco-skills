# Splunk Observability MTS Audit — Reference

This document details the read-only Splunk Observability Cloud APIs, utilization
cross-reference methodology, high-cardinality heuristics, and the optimization
decision framework implemented by `skills/splunk-observability-mts-audit`.

## 1. Read-Only API Endpoints

All requests authenticate with `X-SF-Token` loaded from `--token-file` (or
`SPLUNK_O11Y_TOKEN_FILE` via `credentials` / `~/.splunk/credentials`). No
mutating HTTP methods (`PUT`, `PATCH`, `DELETE`, or resource-creating `POST`)
are used.

| Purpose | Method & Endpoint | Notes |
|---|---|---|
| Organization metadata & realm check | `GET https://api.<realm>.signalfx.com/v2/organization` | Verifies connectivity and captures org name and ID |
| Dimension & token metadata | `GET https://api.<realm>.signalfx.com/v2/dimension?query=<q>&limit=1000` | Discovers ingest token names/IDs (`sf_token`, `tokenName`) and high-fan-out dimension values |
| Chart inventory | `GET https://api.<realm>.signalfx.com/v2/chart?limit=1000&offset=<n>` | Extracts SignalFlow `programText` to map metric references |
| Detector inventory | `GET https://api.<realm>.signalfx.com/v2/detector?limit=1000&offset=<n>` | Extracts SignalFlow `programText` from alert rules |
| Existing MPM rulesets | `GET https://api.<realm>.signalfx.com/v2/metricruleset` | Lists existing Metrics Pipeline Management rules for gap analysis |
| Active MTS sampling | `GET https://api.<realm>.signalfx.com/v2/metrictimeseries?query=<q>&limit=1000&offset=<n>` | Samples active MTS (`sf_isActive:true`), metric names, dimension keys, and token attribution |
| MTS growth & token time-series | `POST https://stream.<realm>.signalfx.com/v2/signalflow/execute` | Read-only SignalFlow execution over `--days` for org usage metrics |

### Supported Realms and `--realm auto`

Valid Splunk Observability Cloud realms probed when `--realm auto` is requested:
`us0`, `us1`, `us2`, `eu0`, `jp0`, `au0`, `ch0`, `uk0`, `de0`, `fr0`, `in0`,
`sg0`, `ca0`. Auto-detection sends `GET /v2/organization` to each realm until
one returns HTTP `200`.

### SignalFlow Queries Used for MTS Growth & Attribution

- **Total Active MTS trend:** `data('sf.org.numActiveTimeSeries').publish()`
- **Custom Active MTS trend:** `data('sf.org.numCustomMetrics').publish()`
- **Active MTS by Ingest Token:** `data('sf.org.numActiveTimeSeriesByToken').publish()`
- **New MTS Creation Rate (churn indicator):** `data('sf.org.numMetricTimeSeriesCreated').publish()`

## 2. Utilization Cross-Reference Methodology

1. Parse every chart and detector `programText` for SignalFlow `data(...)` calls
   (handling single/double quotes and optional filter/rollup arguments).
2. **Catch-all wildcard exclusion:** Patterns that match everything — such as
   `*`, `**`, `.*`, or bare wildcards — are **excluded** from marking metrics as
   utilized. Otherwise, a single generic exploration chart with `data('*')`
   would falsely mark 100% of metrics as utilized. Catch-all charts/detectors
   are still listed in a dedicated report callout so reviewers know they exist.
3. **Scoped glob patterns:** Targeted patterns (e.g., `k8s.pod.*`,
   `jvm.memory.*`) are matched via `fnmatch` against active metric names and
   counted as chart/detector references.
4. **System metrics:** Internal Observability usage metrics (`sf.org.*`,
   `sf.internal.*`) are separated from customer/custom metrics so they do not
   distort optimization recommendations.

## 3. High-Cardinality Dimension Detection

For each active metric sampled from `/v2/metrictimeseries`, the auditor inspects
its custom dimension keys and counts unique values observed per dimension:

- **High fan-out dimensions:** Dimensions with a high unique-value count or high
  MTS-per-metric multiplier.
- **Known ephemeral / unbounded key patterns:** `pod_uid`, `container_id`,
  `trace_id`, `span_id`, `request_id`, `correlation_id`, `session_id`,
  `aws_request_id`, `http.url`, `http_url`, `url.full`, `db.statement`,
  `client_port`, `source_port`, `ip`, `user_id`, `transaction_id`, `uuid`.

## 4. Decision Framework: Why & When to Keep an Unutilized Metric

A metric with zero chart or detector references is **not automatically safe to
drop**. Before applying MPM Drop rules, evaluate every candidate against these
five dispositions:

| Disposition | When to Choose It | Why You Still Might Need the Metric | Implementation Path |
|---|---|---|---|
| **Keep Real-Time** | Critical golden-signal, SLO, or incident-triage metrics queried ad-hoc in Metric Finder, SignalFlow, or APM/IM built-in views (which may not appear in custom `/v2/chart` objects). | SREs rely on real-time drill-down during P1 outages even if no static dashboard pins the metric. | No change; optionally document owner or add to a service dashboard. |
| **Aggregate (MPM Aggregation Rule)** | High-cardinality metric where only coarse rollups (e.g., by `service.name`, `cluster`, `region`) are needed, while `pod_uid` / `container_id` / `instance` dimensions cause MTS explosion. | Preserves real-time alerting and dashboards at 5–20% of the MTS cost while discarding noisy dimensions. | Create an MPM Aggregation Rule via `splunk-observability-metrics-pipeline-setup` or aggregate in the OTel Collector. |
| **Archive (MPM Archived Metrics)** | Compliance, audit, capacity planning, seasonal/quarterly business reviews, or post-mortem forensics metrics that do not need real-time alerting. | Retains historical data at lower cost and supports on-demand restore/query when an audit or incident requires it. | Route to Archived Metrics in MPM via `splunk-observability-metrics-pipeline-setup`. |
| **On-Demand / Collector Filter** | Verbose debug, staging/dev, or third-party exporter metrics only needed during active troubleshooting or specific releases. | Keeps instrumentation intact so teams can toggle collection on in the OTel Collector when debugging without code deploys. | Filter or gate at the OTel Collector (`splunk-observability-otel-collector-setup`). |
| **Drop** | Broken/duplicate metrics, accidental high-cardinality leaks (e.g., raw URLs or UUIDs as metric names/dimensions), deprecated services, or unwanted default exporter noise. | Zero operational, compliance, or forensic value; dropping eliminates pure waste immediately. | Drop at the OTel Collector (preferred, saves egress) or via MPM Drop rule. |

## 5. Handoff to Action Skills

This skill is strictly read-only. To act on its findings:

- **MPM rules (Archive / Aggregate / Drop):** Hand off to `splunk-observability-metrics-pipeline-setup`.
- **Collector-side filtering / dimension dropping:** Hand off to `splunk-observability-otel-collector-setup`.
- **Dashboard or detector cleanup:** Hand off to `splunk-observability-native-ops` or `splunk-observability-dashboard-builder`.
