---
name: galileo-lemonade-instrumentation-setup
description: "Use when an existing handoff or slash command still references galileo-lemonade-instrumentation-setup. Deprecated compatibility alias for splunk-agent-observability-lemonade-instrumentation-setup; use splunk-agent-observability-lemonade-instrumentation-setup for all new work."
compatibility: "Splunk Cloud Platform 10.5.2605: delegated. Compatibility is determined by the canonical replacement or selected child skill; this compatibility alias or router does not own a runtime or package."
metadata:
  deprecated: "true"
  replaced_by: "splunk-agent-observability-lemonade-instrumentation-setup"
  splunk_enterprise_10_9: "delegated"
  enterprise_10_9_compatibility_verified: "2026-12-25"
  splunk_enterprise_10_6: "delegated"
  enterprise_compatibility_verified: "2026-10-05"
  splunk_cloud_10_5: "delegated"
  compatibility_verified: "2026-08-20"
---

# SAO Lemonade Instrumentation Setup (Deprecated Alias)

> [!WARNING]
> `galileo-lemonade-instrumentation-setup` is **deprecated** and replaced by [`splunk-agent-observability-lemonade-instrumentation-setup`](../splunk-agent-observability-lemonade-instrumentation-setup/SKILL.md).
> Use `/splunk-agent-observability-lemonade-instrumentation-setup` for all new work. Renamed to `splunk-agent-observability-lemonade-instrumentation-setup` under Splunk Agent Observability branding.

## Prerequisites

| Tool or access | Purpose | Verify |
|---|---|---|
| Canonical skill `splunk-agent-observability-lemonade-instrumentation-setup` | Run all active setup, render, and validation workflows | Read `skills/splunk-agent-observability-lemonade-instrumentation-setup/SKILL.md` |

## Workflow Overview

```text
┌───────────────────┐   ┌──────────────────────────────────────────┐
│ Deprecated alias  │ → │ Redirect to canonical replacement skill  │
└───────────────────┘   └──────────────────────────────────────────┘
```

## When to Activate

- Only when an existing handoff, runbook, or slash command still references `galileo-lemonade-instrumentation-setup`.
- Immediately switch to `splunk-agent-observability-lemonade-instrumentation-setup` for all planning, rendering, validation, and operational tasks.

## Scope

This compatibility alias is help-only and fails closed on execution. It does not render, validate, or mutate any environment.

## Examples

Inspect the deprecation notice from the setup entrypoint:

```bash
bash skills/galileo-lemonade-instrumentation-setup/scripts/setup.sh --help
```

Expected output: prints the deprecation notice naming `splunk-agent-observability-lemonade-instrumentation-setup` and exits 0 without mutating anything.

Inspect the deprecation notice from the validation entrypoint:

```bash
bash skills/galileo-lemonade-instrumentation-setup/scripts/validate.sh --help
```

Expected output: prints the deprecation notice naming `splunk-agent-observability-lemonade-instrumentation-setup` and exits 0 without mutating anything.

## Troubleshooting

| Issue | Cause | Resolution |
|---|---|---|
| Script exits non-zero | `galileo-lemonade-instrumentation-setup` is a help-only deprecated alias | Run `skills/splunk-agent-observability-lemonade-instrumentation-setup/scripts/setup.sh` or `skills/splunk-agent-observability-lemonade-instrumentation-setup/scripts/validate.sh` instead |
