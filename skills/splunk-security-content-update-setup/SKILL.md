---
name: splunk-security-content-update-setup
description: "Use when the user asks to install, upgrade, review, or validate ESCU or Splunk security content. Render,
  install, and validate Splunk Enterprise Security Content Update readiness for DA-ESS-ContentUpdate, ES
  search-head placement, package delivery, Analytic Story Detail navigation, content inventory checks,
  correlation-search activation review, and ES configuration handoff."
compatibility: "Splunk Cloud Platform 10.5.2605: conditional. Follow documented package, entitlement, topology, and customer-managed runtime guardrails; self-managed paths use the separate Enterprise 10.6 compatibility contract."
metadata:
  splunk_enterprise_10_6: "conditional"
  enterprise_compatibility_verified: "2026-11-16"
  splunk_cloud_10_5: "conditional"
  compatibility_verified: "2026-08-20"
---

# Splunk Security Content Update Setup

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

- Install, upgrade, review, or validate ESCU or Splunk security content.
- Preview and review the splunk security content update setup workflow before any live apply phase.
- Diagnose failed prerequisites, generated assets, configuration, or validation evidence.

## Scope

Follow the documented read-only or render-first path whenever it is available.
This skill does not imply permission to mutate live systems. Require explicit
apply flags, protected credentials, and operator review for state changes.

## Examples

Inspect the supported setup modes before selecting one:

```bash
bash skills/splunk-security-content-update-setup/scripts/setup.sh --help
```

Expected output: usage, supported modes, and required arguments are displayed
without changing the target environment.

Inspect validation modes before running completion checks:

```bash
bash skills/splunk-security-content-update-setup/scripts/validate.sh --help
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

## Shared add-on completion gate

Whenever this workflow installs, configures, or hands off ESCU, follow the
[shared completion gate](../shared/ta_completion_gate.md). Package delivery
alone is not success; validate content prerequisites, enabled searches, and
shipped views against data.

Render-first workflow for `DA-ESS-ContentUpdate` (ESCU). It produces a
reviewable install/upgrade plan, ES placement checks, analytic-story inventory
SPL, correlation-search activation review, and handoffs to ES configuration.
Its explicit `--install` and `--all` modes install the ESCU package; search
enablement and content mutation remain outside this skill.

## Package Verification Boundary

The reviewed ESCU baseline and pin are `6.4.0`, which advertises Splunk 10.5.
The December 18, 2026 Splunkbase inventory lists `6.13.0`; that newer listing
is not promoted to the reviewed pin. The reviewed package was downloaded,
unpacked, and inspected here. ESCU
ships new detections on every release, so always inventory the shipped
analytic stories and repeat the correlation-search activation review after an
upgrade — nothing here enables content for you.

## Workflow

```bash
bash skills/splunk-security-content-update-setup/scripts/setup.sh --render \
  --platform auto --es-app SplunkEnterpriseSecuritySuite
```

## Execute

Preview the package-install plan:

```bash
bash skills/splunk-security-content-update-setup/scripts/setup.sh --all \
  --dry-run --json
```

Install ESCU and run validation:

```bash
bash skills/splunk-security-content-update-setup/scripts/setup.sh --all --live
```

This installs the app package only. Correlation-search enablement and ES content
changes remain delegated to `splunk-enterprise-security-config`.

```bash
bash skills/splunk-security-content-update-setup/scripts/validate.sh \
  --rendered-dir splunk-security-content-update-rendered --live
```

See `reference.md` for ESCU placement and activation-review guardrails.

## Historical package evidence boundary

The 2026-11-16 shared Splunkbase metadata refresh found that a selected package
for this workflow is no longer returned by the public release API. Its pin is
retained with historical-only provenance; current Enterprise 10.6 compatibility
is conditional on independent exact-package and platform approval. Public
latest compatibility does not prove support for that selected historical pin.
See the [registry evidence policy](../shared/references/splunkbase_registry_evidence.md).
