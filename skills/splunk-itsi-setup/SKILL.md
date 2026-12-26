---
name: splunk-itsi-setup
description: "Use when the outcome is ITSI product/package installation, upgrade, license readiness, restart, core-app
  health, or installation validation; route post-install entities, services, KPIs, dependencies, Event
  Analytics configuration, and content-pack import to splunk-itsi-config. Install and validate Splunk IT
  Service Intelligence (ITSI) on Splunk Cloud or Splunk Enterprise."
compatibility: "Splunk Cloud Platform 10.5.2605: conditional. Follow documented package, entitlement, topology, and customer-managed runtime guardrails; self-managed paths use the separate Enterprise 10.9 compatibility contract."
metadata:
  splunk_enterprise_10_9: "supported"
  enterprise_10_9_compatibility_verified: "2026-12-25"
  splunk_enterprise_10_6: "supported"
  enterprise_compatibility_verified: "2026-10-05"
  splunk_cloud_10_5: "conditional"
  compatibility_verified: "2026-08-20"
---

# Splunk ITSI Setup Automation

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

- The outcome is ITSI product/package installation, upgrade, license readiness, restart, core-app health, or
  installation validation; route post-install entities, services, KPIs, dependencies, Event Analytics configuration,
  and content-pack.
- Preview and review the splunk itsi setup workflow before any live apply phase.
- Diagnose failed prerequisites, generated assets, configuration, or validation evidence.

## Scope

Follow the documented read-only or render-first path whenever it is available.
This skill does not imply permission to mutate live systems. Require explicit
apply flags, protected credentials, and operator review for state changes.

## Examples

Inspect the supported setup modes before selecting one:

```bash
bash skills/splunk-itsi-setup/scripts/setup.sh --help
```

Expected output: usage, supported modes, and required arguments are displayed
without changing the target environment.

Inspect validation modes before running completion checks:

```bash
bash skills/splunk-itsi-setup/scripts/validate.sh --help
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

Whenever this workflow installs, configures, or hands off ITSI or a companion
content pack, follow the
[shared completion gate](../shared/ta_completion_gate.md). Package delivery
alone is not success; validate applicable ingest, ITSI objects, and shipped
views against data.

Automates installation and validation of **Splunk IT Service Intelligence**
(`SA-ITOA`).

## About ITSI

ITSI is a premium Splunk product for AI-powered IT operations monitoring. It
provides service-level visibility, ML-based anomaly detection, event
correlation, and glass table dashboards. ITSI is also a dependency for
bidirectional integrations in apps like Cisco ThousandEyes.

ITSI requires a valid Splunk ITSI license. The install skill handles package
delivery but does not manage licensing.

## Routing boundary

Use this skill when the requested outcome is to install, upgrade, restart, or
validate the **ITSI product and its core app bundle**. After ITSI is installed,
licensed, enabled, and healthy, stop this workflow and hand configuration to
[`splunk-itsi-config`](../splunk-itsi-config/SKILL.md).

Examples owned by `splunk-itsi-config` include entities, services, KPIs,
thresholds, dependencies, service trees, service-template links, custom NEAPs,
maintenance and other reviewed native objects, and content-pack catalog/import
work. The configuration skill must never call this installation workflow
automatically; a missing-product finding is an explicit user-visible handoff.

## Package Model

Obtain the entitled archive from Splunkbase or use a verified local copy.
The setup wrapper supplies the selected version and expected SHA-256 to the
shared installer. Generic bundle and REST upload stop at the 19-app handoff
because they would stage only `SA-ITOA`. This is not a successful install.

The shared package registry pins ITSI `5.0.3`. Splunkbase and the official
Splunk product compatibility matrix list Enterprise 10.4 through 10.9 (including
`10.9.0`) for ITSI `5.0.x` — on Enterprise 10.6 and 10.9, ITSI `5.0.x` still
requires postponing the cohosted PostgreSQL KV Store migration via
`[kvstore] postgresMigrateOnStartup = false`. The locally obtained package
was identified as `SA-ITOA` 5.0.3 build 121206 and checksum-verified
(`87d55ae8eb854893b18fbd2c863641054238eebd456c9a6c87299653b772b219`). This
supports package identity and platform selection; it does not automatically
validate every ITSI native-object or content-pack workflow. Review ITSI 5.0
object contracts before using `splunk-itsi-config`.

ITSI 5.0.x is compatible with Enterprise 10.6, but requires postponing the
Enterprise 10.6 cohosted PostgreSQL KV Store migration. Follow the documented
`postgresMigrateOnStartup = false` procedure in the Enterprise host and KV
Store admin skills, retaining all ordinary backup, restore-test, topology,
health, and capacity gates. This is a migration sequencing constraint, not an
Enterprise compatibility block.

After installation, use this skill to validate the deployment and check
integration readiness for dependent apps (e.g., ThousandEyes).

## Agent Behavior — Credentials

**The agent must NEVER ask for passwords or secrets in chat.**

Splunk and Splunkbase credentials are read automatically from the project-root
`credentials` file (falls back to `~/.splunk/credentials`). If neither exists,
guide the user to create it:

```bash
bash skills/shared/scripts/setup_credentials.sh
```

ITSI does not require additional device credentials or API keys beyond the
standard Splunk authentication.

## Environment

| Item | Value |
|------|-------|
| Search-tier API | `SPLUNK_SEARCH_API_URI` env var (legacy alias: `SPLUNK_URI`) |
| Cloud stack | `SPLUNK_CLOUD_STACK` for Cloud installs |
| App name | `SA-ITOA` (also installs `itsi` and supporting apps) |
| Splunkbase ID | 1841 |
| Credentials | Project-root `credentials` file (falls back to `~/.splunk/credentials`) |
| Skill scripts | `skills/splunk-itsi-setup/scripts/` (relative to repo root) |

### Remote Splunk Connection

```bash
export SPLUNK_SEARCH_API_URI="https://splunk-host:8089"
```

## Setup Workflow

### Step 1: Verify the bundle and plan the installation

```bash
bash skills/splunk-itsi-setup/scripts/setup.sh --dry-run --json \
  --source local --file splunk-ta/splunk-it-service-intelligence_503.spl
```

A dry run shows the expected digest and command. It does not read the archive.
Verify the digest and member identities before staging. Follow the supported
ITSI installation procedure for the target. For an approved standalone
installation, stop Splunk, back up existing ITSI apps, extract the verified
archive into `SPLUNK_HOME/etc/apps`, restore reviewed local configuration,
and start Splunk as its service owner. Validate
all 19 app identities and versions before configuration. Use the SHC deployer
workflow for clustered search heads and coordinate Cloud installs with Splunk
Support.

ITSI installs multiple apps including `SA-ITOA`, `itsi`, `SA-UserAccess`, and
supporting components. The Splunkbase package bundles all of them.

### Step 2: Restart If Required

On Splunk Enterprise, restart Splunk after installation.
On Splunk Cloud, check `acs status current-stack` and only run
`acs restart current-stack` when ACS reports `restartRequired=true`.

### Step 3: Validate

```bash
bash skills/splunk-itsi-setup/scripts/validate.sh
```

Checks: core ITSI apps installed, KVStore collections available, ITSI
navigation accessible, and integration readiness for dependent apps.

## ITSI Core Apps

| App | Purpose |
|-----|---------|
| `SA-ITOA` | ITSI core engine — service definitions, KPIs, event management |
| `itsi` | ITSI UI — glass tables, service analyzer, deep dives |
| `SA-UserAccess` | Role-based access control for ITSI |
| `SA-ITSI-Licensechecker` | ITSI license validation |

## Integration Points

### Cisco ThousandEyes

When ITSI is installed alongside the ThousandEyes app (`ta_cisco_thousandeyes`),
the following integrations become available:

- **Alert action**: `thousandeyes_forward_splunk_events` forwards ITSI notable
  events to ThousandEyes
- **Event sampling**: Controlled event forwarding rate to ThousandEyes
- **KVStore**: `itsi_episodes` tracks episode state for ThousandEyes correlation

The ThousandEyes validate script automatically detects ITSI presence and
reports integration readiness.

## Key Learnings / Known Issues

1. **License required**: ITSI is a premium product. Installation will succeed
   but full functionality requires a valid ITSI license applied to the Splunk
   instance.
2. **Multiple apps**: ITSI installs as a bundle of several apps. `SA-ITOA` is
   the primary app to check for when verifying installation.
3. **Cloud considerations**: On Splunk Cloud, ITSI installation may require
   coordination with Splunk Cloud support depending on your stack type.
4. **KVStore dependency**: ITSI relies heavily on KVStore. Ensure KVStore is
   healthy before and after installation.
5. **Restart required**: ITSI always requires a Splunk restart after
   installation.
