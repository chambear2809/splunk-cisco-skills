# Microsoft SCOM Supported Add-on Reference

Package source of truth: `Splunk_TA_microsoft-scom` `4.5.1`, Splunkbase
`2729`.

## Package-Derived Inputs And Source Types

PowerShell input stanzas include `powershell://scom_Events`,
`powershell://scom_Internal`, `powershell://scom_Management_Network`,
`powershell://scom_alert`, `powershell://scom_commands`,
`powershell://scom_diagnostic`, `powershell://scom_discovery`,
`powershell://scom_event`, `powershell://scom_mgmt`,
`powershell://scom_network`, `powershell://scom_perf_command`, and
`powershell://scom_task`.

Representative source types include `microsoft:scom`,
`microsoft:scom:alert`, `microsoft:scom:events`,
`microsoft:scom:performance`, and `microsoft:scom:cmd`.

## Guardrails

- Configure SCOM connection details through the add-on account/configuration
  flow; do not pass credentials to setup scripts.
- Run collection on one approved search-tier or heavy-forwarder owner per SCOM
  environment.
- Validate package eventtypes and lookups before using SCOM data in ITSI or ES.

## Add-on package checks · December 2026

Use the reviewed pin for planning. The [December 18 archive inventory](../../docs/splunkbase-addon-archive-inventory-2026-12-18.json) describes the listing release. Confirm the installed build before using its inputs or views. Follow the [TA completion gate](../shared/ta_completion_gate.md) for ingest, dashboard visibility, macros and search results. Record the consuming workflow when no operational dashboard ships.

Check the [release differences](../../docs/addon-version-drift-review-2026-12-19.md) before migration. A static comparison does not qualify a new release.

### Splunk Add-on for Microsoft System Center Operations Manager (2729)

Reviewed pin `4.5.1` · Inspected listing `4.5.2` · `Splunk_TA_microsoft-scom`

Input stanzas observed in defaults or specs, including internal tasks: `powershell`.

Shipped views and panels, including setup screens: `configuration`, `inputs`.

Match an SCOM alert to its management group and verify PowerShell collection on the assigned Windows host.
