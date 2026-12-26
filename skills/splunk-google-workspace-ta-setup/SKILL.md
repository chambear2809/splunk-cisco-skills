---
name: splunk-google-workspace-ta-setup
description: "Use when the user asks to onboard, configure, render, or validate Google Workspace data in Splunk.
  Install, render, configure, and validate the Splunk Add-on for Google Workspace
  (Splunk_TA_Google_Workspace, Splunkbase 5556). Renders package-backed activity_report, gws_gmail_logs,
  gws_gmail_logs_migrated, gws_user_identity, gws_alert_center, and gws_usage_report inputs; emits a
  service-account certificate runbook, proxy/logging settings, the google_workspace readiness handoff, and
  validation SPL. Use for Google Workspace, G Suite, Gmail logs, Google Admin reports, Workspace Alert
  Center, or Splunk_TA_Google_Workspace onboarding."
compatibility: "Splunk Cloud Platform 10.5.2605: conditional. Follow documented package, entitlement, topology, and customer-managed runtime guardrails; self-managed paths use the separate Enterprise 10.9 compatibility contract."
metadata:
  splunk_enterprise_10_9: "conditional"
  enterprise_10_9_compatibility_verified: "2026-12-25"
  splunk_enterprise_10_6: "supported"
  enterprise_compatibility_verified: "2026-10-05"
  splunk_cloud_10_5: "conditional"
  compatibility_verified: "2026-08-20"
---

# Splunk Add-on for Google Workspace Setup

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

- Onboard, configure, render, or validate Google Workspace data in Splunk.
- Preview and review the splunk google workspace ta setup workflow before any live apply phase.
- Diagnose failed prerequisites, generated assets, configuration, or validation evidence.

## Scope

Follow the documented read-only or render-first path whenever it is available.
This skill does not imply permission to mutate live systems. Require explicit
apply flags, protected credentials, and operator review for state changes.

## Examples

Inspect the supported setup modes before selecting one:

```bash
bash skills/splunk-google-workspace-ta-setup/scripts/setup.sh --help
```

Expected output: usage, supported modes, and required arguments are displayed
without changing the target environment.

Inspect validation modes before running completion checks:

```bash
bash skills/splunk-google-workspace-ta-setup/scripts/validate.sh --help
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

## TA Completion Gate

For every TA/add-on or dashboard companion run, satisfy the shared
[TA completion gate](../shared/ta_completion_gate.md): configure and enable the
data ingest path owned by this skill or its required companion, validate events
or metrics in the target indexes/source types, and verify any
pre-built/package-shipped dashboards are visible, macro-aligned, and returning
data. If the package ships no dashboards, record that evidence explicitly and
hand off dashboard use to the consuming app, ES/ITSI/ARI content, or readiness
doctor.

Render-first automation for `Splunk_TA_Google_Workspace` (Splunkbase `5556`,
selected release `5.1.0`). The December 18, 2026 Splunkbase inventory confirms this current listing. The renderer emits reviewable `inputs.conf` and settings
overlays for the six package input families and a service-account/certificate
runbook. It never handles certificate material.

## Workflow

1. Render offline assets:

```bash
bash skills/splunk-google-workspace-ta-setup/scripts/setup.sh --render \
  --index google_workspace --account-name gws_prod
```

2. Install the add-on and create the index:

```bash
bash skills/splunk-google-workspace-ta-setup/scripts/setup.sh --install --create-index --index google_workspace
```

3. Configure the Google Workspace account from the rendered
   `account-setup.md`, review `inputs.local.conf.template`, and enable only the
   desired input stanzas.

4. Validate:

```bash
bash skills/splunk-google-workspace-ta-setup/scripts/validate.sh --index google_workspace
```

5. Score data readiness:

```bash
bash skills/splunk-data-source-readiness-doctor/scripts/setup.sh \
  --phase collect --source-pack google_workspace
```

See `reference.md` for source types, package handlers, and guardrails.
