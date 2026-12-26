---
name: splunk-agent-observability-platform-setup
description: "Use when configuring an already-running Galileo instance for Splunk Platform or Splunk
  Observability Cloud, including multimodal traces and multi-model experiment comparison evidence. Render,
  validate, and optionally apply Galileo readiness, object lifecycle, Observe, Evaluate, Luna, Controls,
  and Splunk wiring for SaaS or Enterprise deployments. Covers projects, log streams, datasets, prompts,
  experiments, metrics, annotations, feedback, RBAC, trace maintenance/metrics APIs, Luna Studio,
  metadata-only media export, AI Assistant, dashboards, alert webhooks, SDK experiment groups,
  Annotation Queues, AI-assisted/Decision Model metrics (TypeSafe Jev), Evaluate Selected Spans,
  project/role metric access, Unsafe Output, multimodal metrics, cost/billing review, Trace Count alerts,
  and Splunk HEC/OTLP/OTel/dashboard/detector handoffs; delegate On-Prem Kubernetes deployment."
compatibility: "Splunk Cloud Platform 10.5.2605: conditional. Follow documented package, entitlement, topology, and customer-managed runtime guardrails; self-managed paths use the separate Enterprise 10.9 compatibility contract."
metadata:
  splunk_enterprise_10_9: "conditional"
  enterprise_10_9_compatibility_verified: "2026-12-25"
  splunk_enterprise_10_6: "conditional"
  enterprise_compatibility_verified: "2026-10-05"
  splunk_cloud_10_5: "conditional"
  compatibility_verified: "2026-08-20"
---

# Galileo Platform Setup

## Prerequisites

| Tool or access | Purpose | Verify |
|---|---|---|
| Bash and Python 3 | Run bundled setup and validation helpers | `bash --version && python3 --version` |
| Required product/platform access | Inspect or configure the selected target | Complete the documented preflight |
| Credential files for live modes | Keep secrets out of chat | Verify paths only |

## Workflow Overview

```text
┌───────────┐   ┌───────────────┐   ┌───────────────┐   ┌─────────────────┐
│ Preflight │ → │ Render/review │ → │ Apply/handoff │ → │ Validate evidence │
└───────────┘   └───────────────┘   └───────────────┘   └─────────────────┘
```

## When to Activate

- Configuring Galileo-to-Splunk Platform or Splunk Observability Cloud setup, including multimodal traces and multi-
  model experiment comparison evidence.
- Preview and review the galileo platform setup workflow before any live apply phase.
- Diagnose failed prerequisites, generated assets, configuration, or validation evidence.

## Scope

Follow the documented read-only or render-first path whenever it is available.
This skill does not imply permission to mutate live systems. Require explicit
apply flags, protected credentials, an exact tenant onboarding date, and
operator review for state changes. This repository's guarded helper currently
permits legacy Galileo apply only for tenants with a verified onboarding date
before August 7, 2026. That is a repository implementation gate tied to its
reviewed documentation epoch, not an authoritative Splunk tenant migration or
contract cutoff. For a later, boundary, or unknown date, keep this helper
render-only and verify the actual tenant product/API contract with the customer
or Splunk before choosing a workflow. Use `splunk-agent-observability-setup`
for confirmed new-product tenants.

## Examples

Inspect the supported setup modes before selecting one:

```bash
bash skills/splunk-agent-observability-platform-setup/scripts/setup.sh --help
```

Expected output: usage, supported modes, and required arguments are displayed
without changing the target environment.

Inspect validation modes before running completion checks:

```bash
bash skills/splunk-agent-observability-platform-setup/scripts/validate.sh --help
```

Expected output: offline, live, and completion options are displayed when the
skill supports them; help exits without mutation.

## Troubleshooting

| Issue | Cause | Resolution |
|---|---|---|
| Preflight fails | A required tool or access path is missing | Resolve it before rendering or applying |
| Rendered assets are incomplete | Required non-secret inputs are absent | Complete intake and render again |
| Apply is blocked | Review, credentials, or explicit acceptance is missing | Use the documented handoff |
| Validation is incomplete | Live evidence is unavailable | Record the gap and keep completion open |

This skill is the repo-owned automation home for application and Splunk
workflows on an already-running Galileo instance. It does not install or
upgrade Galileo On-Prem, its data services, packaged Agent Control, or Luna
Studio. Route those requests through `splunk-agent-observability-on-prem-kubernetes-setup`.

## Required Intake

Before rendering, validating, doctoring, probing, or applying this skill, ask
the user for the Galileo instance console URL and record the exact value they
provide, for example `https://console.demo-v2.galileocloud.io/`. Do not assume
`https://app.galileo.ai` or `https://api.galileo.ai` unless the user explicitly
confirms the default Galileo Cloud instance.

Pass the URL as `--galileo-console-url "$GALILEO_CONSOLE_URL"` or set
`galileo.console_url` in the spec. Derive API and OTLP endpoints from that
console URL unless the user provides explicit endpoint overrides.

Before any apply, also ask for the tenant's exact onboarding date. Pass it as
`--tenant-onboarding-date YYYY-MM-DD` or set `galileo.onboarding_date` in the
spec. A missing date does not block rendering, validation, or doctor output,
but it records an `unconfirmed` epoch and blocks every operational apply. Only
a date before `2026-08-07` passes this repository's conservative apply gate.
The date is not a vendor-established migration cutoff. For the exact boundary,
later dates, or missing date, this legacy skill's helpers remain disabled;
confirm the actual tenant product and contract before routing. Use
`splunk-agent-observability-setup` when the tenant is confirmed to run the new
product.

## Supported Paths

Read the tracked [product feature matrix](references/product-feature-matrix.json)
before claiming full application coverage. It is the semantic source consumed
by both the renderer and repository coverage audit.

1. **Platform readiness**: render endpoint derivation, `/v2/healthcheck`,
   auth mode inventory, RBAC/group/project-sharing checklist, Luna Enterprise
   readiness, metric sampling/filtering coverage, Protect invoke readiness, and
   Signals/Trends/annotation coverage. The current release gate reviews the
   July 21 through August 7, 2026 changes: Splunk Agent Observability naming
   and documentation epoch, Annotation Queues GA, expanded AI Assistant beta,
   AI-assisted custom code metrics, pricing/billing surfaces, Trace Count
   alerts, multimodal out-of-the-box metric variants, hosted models, and theme
   selection. The July 7 readiness contract remains as historical evidence for
   global dashboards, generic webhooks, experiment groups, and large-dataset
   batched processing.
2. **Galileo object lifecycle**: create or validate projects, log streams,
   datasets, prompts, experiments and experiment-group assignment, log stream metrics, Protect stages, and
   Agent Control targets using `scripts/galileo_object_lifecycle.py`. The
   rendered coverage matrix also tracks auth/RBAC, integrations, costs,
   dataset query/preview/content maintenance, prompt rendering, custom scorers,
   scorer governance, Evaluate experiments and agentic workflow runs, experiment metrics APIs, trace
   maintenance and trace metrics APIs, annotation and feedback templates,
   Trends dashboards, run insights, multimodal logging,
   distributed tracing, tags/metadata, enterprise retention/TTL/privacy,
   Agent Graph and console debugging views, alerts, framework wrappers, Python
   and TypeScript SDK parity, REST API/custom deployment healthchecks,
   SSO/OIDC/SAML, Luna-2 fine-tuning/evaluation handoffs, Luna Studio training
   lifecycle, Galileo MCP tooling,
   MCP tool-call logging, Agent Observability Controls inventory and control-span
   export validation, async job progress, playground/sample/CI workflows,
   official cookbook/use-case starter examples, troubleshooting, release/version
   checks, search/SDK utilities, and enterprise admin handoffs.
   If the request says "multimodel", distinguish Galileo multimodal
   observability from multi-model experiment comparison: this skill supports
   both, with first-class multimodal assets under `multimodal/` and
   multi-model comparison guidance under `evaluate/experiment-handoff.md`.
3. **Luna scorer settings**: inventory available Luna/SLM preset scorers,
   replace mapped OpenAI/LLM-backed log-stream metric settings with Luna/SLM
   preset or custom scorer IDs using `scripts/galileo_luna_scorers.py`, preserve
   unmapped scorers, and optionally request metric recomputation.
4. **Observe export to Splunk HEC**: render and run
   `scripts/galileo_to_splunk_hec.py` against
   `/v2/projects/{project_id}/export_records` using JSONL by default.
5. **Observe runtime**: render Python and Kubernetes Galileo
   OpenTelemetry/OpenInference snippets.
   For Codex itself, use the rendered `runtime/codex-notify-galileo-handoff.md`
   guidance: Galileo MCP connectivity does not automatically populate Observe
   log streams, so interactive Codex turn logging requires a separate
   `notify`-based bridge that writes `codex.turn` traces through Galileo direct
   trace ingest.
6. **Protect runtime**: render a file-secret-backed legacy Python helper for
   `/v2/protect/invoke` where an existing deployment still uses Protect.
7. **Evaluate assets**: render handoffs for experiments, datasets, metrics
   testing (including `Full Trace (selected spans)` Evaluate Selected Spans,
   Decision Model Metrics via TypeSafe Jev, project/role metric access control,
   and the `Unsafe Output` safety metric), Annotation Queues GA, feedback,
   Signals, Trends, AI Assistant investigations, reviewed AI-generated custom
   code metrics, experiment-group ranking, and large-dataset progress-validation
   handoff.
8. **Multimodal observability**: render GalileoLogger, file/upload,
   LangChain/LangGraph, multimodal quality metric, Splunk metadata-only export,
   and validation-search handoffs for image, audio, and PDF/document traces,
   including the eight out-of-the-box metrics available in text, image/PDF,
   and audio variants.
9. **Agent Observability Controls**: render console inventory, Log stream
   attachment, control-span export, and Splunk search evidence handoffs without
   claiming undocumented control CRUD API support.
10. **Latest console and push workflows**: select the tenant-appropriate
    pre/post-August 7 documentation set, render guarded handoffs for
    cross-project global dashboards, AI Assistant beta, billing/cost review,
    and Trace Count alerts. Render a v1.0 generic-alert payload, Splunk searches, and
    `galileo_alert_webhook_relay.py` because Galileo's Bearer webhook auth is
    not directly compatible with Splunk HEC's `Authorization: Splunk` scheme.
11. **Splunk handoffs**:
   - HEC token/service: `splunk-hec-service-setup`
   - Splunk Platform OTLP input: `splunk-connect-for-otlp-setup`
   - Splunk OTel Collector: `splunk-observability-otel-collector-setup`
   - Dashboards: `splunk-observability-dashboard-builder`
   - Detectors/native ops: `splunk-observability-native-ops`

## Safe First Command

```bash
bash skills/splunk-agent-observability-platform-setup/scripts/setup.sh --help
```

## Primary Workflow

Render default artifacts first:

```bash
bash skills/splunk-agent-observability-platform-setup/scripts/setup.sh \
  --render \
  --galileo-console-url "$GALILEO_CONSOLE_URL" \
  --output-dir galileo-platform-rendered
```

Render from the intake template:

```bash
bash skills/splunk-agent-observability-platform-setup/scripts/setup.sh \
  --render \
  --validate \
  --spec skills/splunk-agent-observability-platform-setup/template.example \
  --output-dir galileo-platform-rendered
```

Apply only explicit sections:

```bash
bash skills/splunk-agent-observability-platform-setup/scripts/setup.sh \
  --apply object-lifecycle \
  --tenant-onboarding-date "$GALILEO_TENANT_ONBOARDING_DATE" \
  --project-name "$GALILEO_PROJECT" \
  --log-stream "$GALILEO_LOG_STREAM" \
  --galileo-console-url "$GALILEO_CONSOLE_URL" \
  --lifecycle-manifest ./galileo-lifecycle.json \
  --galileo-api-key-file /tmp/galileo_api_key
```

Export records after object provisioning:

```bash
bash skills/splunk-agent-observability-platform-setup/scripts/setup.sh \
  --apply splunk-hec,observe-export \
  --tenant-onboarding-date "$GALILEO_TENANT_ONBOARDING_DATE" \
  --project-id "$GALILEO_PROJECT_ID" \
  --log-stream-id "$GALILEO_LOG_STREAM_ID" \
  --splunk-hec-url "$SPLUNK_HEC_URL" \
  --galileo-api-key-file /tmp/galileo_api_key \
  --splunk-hec-token-file /tmp/splunk_hec_token
```

Render and apply only Splunk Observability Cloud sections:

```bash
bash skills/splunk-agent-observability-platform-setup/scripts/setup.sh \
  --apply \
  --tenant-onboarding-date "$GALILEO_TENANT_ONBOARDING_DATE" \
  --o11y-only \
  --realm "$SPLUNK_O11Y_REALM" \
  --o11y-token-file /tmp/splunk_o11y_token
```

## CLI Contract

`setup.sh` supports `--render`, `--validate`, `--doctor`, `--apply SECTIONS`,
`--dry-run`, `--json`, `--o11y-only`, and `--tenant-onboarding-date YYYY-MM-DD`.
Dry-run apply reports the derived gate without writing. A blocked real apply
renders the complete evidence packet and exits before executing any section.
Every generated `apply-*.sh` wrapper repeats that fail-closed gate; only the
exact-ID cleanup wrapper remains available for recovery.

Apply sections:

- `readiness`
- `object-lifecycle`
- `luna-scorers`
- `observe-export`
- `observe-runtime`
- `protect-runtime`
- `evaluate-assets`
- `multimodal-assets`
- `observability-controls`
- `splunk-hec`
- `splunk-otlp`
- `otel-collector`
- `dashboards`
- `detectors`

With `--o11y-only`, the default selected sections are the fully actionable
`readiness`, `object-lifecycle`, `luna-scorers`, `otel-collector`, `dashboards`,
and `detectors` sections. Runtime snippets and console-only asset handoffs are
rendered for review but must be selected explicitly with their required inputs.
Explicit Splunk Platform sections (`observe-export`, `splunk-hec`,
`splunk-otlp`) are rejected in that mode.

Use `--lifecycle-manifest`, `--dataset-dir`, `--prompt-manifest`,
`--experiment-manifest`, `--protect-stage-manifest`, and `--metrics` when the
tenant needs Galileo objects provisioned before export or runtime handoff.
Experiment-group assignment requires `galileo>=2.2.0`; set
`experiment_group` or `experiment_group_id` on an experiment manifest item.
The helper passes only configured group fields to create/run operations.
Dataset get/create operations are associated with the resolved project. If a
manifest sets `update_existing: true`, Galileo appends rows as a new dataset
version; the lifecycle helper records that this mutation has no automatic
rollback. When `--log-stream-id` is supplied, also supply the Log stream name:
Galileo SDK 2.4.0 resolves it by project-scoped name and the helper then verifies
the returned ID exactly. Metric enablement is allowed only on a Log stream
created by the same lifecycle operation because Galileo can replace existing
scorer settings and the helper does not claim restore state it did not capture.

Every non-dry lifecycle apply writes a mode-`0600` created-object ownership
ledger (use `--ownership-ledger` to choose its path). For disposable validation,
clean only those recorded exact IDs:

```bash
python3 skills/splunk-agent-observability-platform-setup/scripts/galileo_object_lifecycle.py \
  --cleanup-created \
  --galileo-api-key-file /tmp/galileo_api_key \
  --api-base "$GALILEO_API_BASE" \
  --ownership-ledger ./galileo-lifecycle-ownership.json \
  --output ./galileo-lifecycle-cleanup-result.json
```

Cleanup deletes project-associated datasets by exact dataset ID first, then an
owned prompt by exact prompt ID, then an owned project by exact project ID and
verifies its absence. It fails closed before creating Log streams, experiments,
or Protect stages in a pre-existing project because those SDK surfaces expose no
documented exact-ID delete operation. The SDK 2.4.0 project permission-enum
readback incompatibility has a narrowly matched documented REST fallback;
authentication, authorization, network, and unrelated SDK errors still fail.

Use `--luna-list-only true` to inventory current and available scorers without
patching metric settings. Use `--luna-scorer-map`, `--luna-recompute true`, and
`--luna-strict true` when replacing preset LLM judge scorers with Luna/SLM
preset or custom scorer IDs.

## Codex Turn Logging Note

When instrumenting Codex as a coding agent, expect three separate surfaces:

- Galileo MCP server: tool access only.
- Codex native `[otel]` profile: Codex-managed OTel export.
- Codex `notify` bridge: post-turn session JSONL parsing and direct Galileo
  trace ingest.

Use the `notify` bridge when the requirement is "every completed Codex turn
appears in a Galileo log stream." The bridge should read the Galileo API key
from `--galileo-api-key-file`, send `POST /v2/projects/{project_id}/traces`
with `reliable=true` and `include_trace_ids=true`, and verify storage through
`traces/count` plus `export_records`.

## Secret Handling

Use file-based flags only:

- `--galileo-api-key-file`
- `--galileo-webhook-token-file` (webhook relay runtime only)
- `--splunk-hec-token-file`
- `--o11y-token-file`

Never pass token values on the command line or in chat. Direct token/password
flags such as `--galileo-api-key`, `--splunk-hec-token`, `--o11y-token`,
`--galileo-webhook-token`, `--token`, `--api-key`, `--password`, and
`--authorization` are rejected.

Rendered output must not contain token values. Apply wrappers read token files
at runtime and keep secret material out of argv.

For Codex notify turn logging, the same rule applies: the notifier reads
`GALILEO_API_KEY_FILE` at runtime, logs only non-secret local failure evidence,
and exits `0` if Galileo is temporarily unavailable.

## Validation

```bash
bash skills/splunk-agent-observability-platform-setup/scripts/validate.sh \
  --output-dir galileo-platform-rendered
```

For code validation:

```bash
python3 -m py_compile \
  skills/splunk-agent-observability-platform-setup/scripts/render_assets.py \
  skills/splunk-agent-observability-platform-setup/scripts/galileo_to_splunk_hec.py \
  skills/splunk-agent-observability-platform-setup/scripts/galileo_object_lifecycle.py \
  skills/splunk-agent-observability-platform-setup/scripts/galileo_alert_webhook_relay.py
```

See `reference.md` for endpoint notes, field mapping, apply sections, and
troubleshooting.
