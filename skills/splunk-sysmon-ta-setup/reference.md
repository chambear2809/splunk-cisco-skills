# Splunk_TA_microsoft_sysmon Reference

Package source of truth: `splunk-ta/_unpacked/Splunk_TA_microsoft_sysmon-5.0.1/Splunk_TA_microsoft_sysmon`.

## Package Defaults

| Mode | Stanza | Package source / source type |
| --- | --- | --- |
| endpoint | `[WinEventLog://Microsoft-Windows-Sysmon/Operational]` | `source = XmlWinEventLog:Microsoft-Windows-Sysmon/Operational` |
| WEC | `[WinEventLog://WEC-Sysmon]` | `source = XmlWinEventLog:Microsoft-Windows-Sysmon/Operational`, `sourcetype = XmlWinEventLog:WEC-Sysmon` |

The package ships props and transforms keyed to
`source::XmlWinEventLog:Microsoft-Windows-Sysmon/Operational` plus eventtypes
such as `ms-sysmon-process`, `ms-sysmon-network`, `ms-sysmon-filemod`,
`ms-sysmon-regmod`, `ms-sysmon-wmimod`, `ms-sysmon-dns`, and
`ms-sysmon-service`.

## Guardrails

- Do not deploy direct endpoint collection and WEC collection for the same host
  population.
- Keep readiness source-constrained to the Sysmon Operational source. Broad
  Windows `XmlWinEventLog` alone should not match the Sysmon source pack.
- Use UF/deployment-server skills for endpoint rollout.

## Add-on package checks · December 2026

Use the reviewed pin for planning. The [December 18 archive inventory](../../docs/splunkbase-addon-archive-inventory-2026-12-18.json) describes the listing release. Confirm the installed build before using its inputs or views. Follow the [TA completion gate](../shared/ta_completion_gate.md) for ingest, dashboard visibility, macros and search results. Record the consuming workflow when no operational dashboard ships.

Check the [release differences](../../docs/addon-version-drift-review-2026-12-19.md) before migration. A static comparison does not qualify a new release.

### Splunk Add-on for Sysmon (5709)

Reviewed pin `5.0.1` · Inspected listing `5.0.2` · `Splunk_TA_microsoft_sysmon`

Input stanzas observed in defaults or specs, including internal tasks: `WinEventLog`.

No view or panel files were found in the inspected archive.

Compare a Sysmon event ID, computer and process GUID with the operational channel. Check for overlap with the Windows collector.
