# Microsoft Exchange Supported Add-on Reference

Package source of truth:

| Package | App directory | Splunkbase | Verified |
| --- | --- | --- | --- |
| Exchange bundle | `TA-Exchange-ClientAccess` | `3225` | `4.1.1` |
| Exchange bundle | `TA-Exchange-Mailbox` | `3225` | `4.1.1` |
| Exchange bundle | `TA-SMTP-Reputation` | `3225` | `4.1.1` |
| Exchange bundle | `TA-Windows-Exchange-IIS` | `3225` | `4.1.1` |
| Exchange Indexes | `SA-ExchangeIndex` | `5663` | `4.0.4` |

`SA-ExchangeIndex` defines `msexchange`, `perfmon`, `windows`,
`wineventlog`, and `msad`.

## Package-Derived Source Types

Representative source types include:

- `MSExchange:2013:MessageTracking`
- `MSExchange:2013:MailboxAudit`
- `MSExchange:2013:AdminAudit`
- `MSExchange:2013:RPCClientAccess`
- `MSExchange:2013:Topology`
- `MSExchange:Reputation`
- `WinEventLog:Exchange`
- `MSWindows:2013EWS:IIS`

## Guardrails

- Deploy Exchange collection stanzas only to reviewed Windows collection owners.
- Keep the Exchange bundle components and `SA-ExchangeIndex` version pinned until
  package extraction is refreshed.
- Use the Windows TA readiness path for general Windows Event Log and Perfmon
  prerequisites.
- Validate with source type and index coverage before handing data to ES or ITSI.

## Add-on package checks · December 2026

Use the reviewed pin for planning. The [December 18 archive inventory](../../docs/splunkbase-addon-archive-inventory-2026-12-18.json) describes the listing release. Confirm the installed build before using its inputs or views. Follow the [TA completion gate](../shared/ta_completion_gate.md) for ingest, dashboard visibility, macros and search results. Record the consuming workflow when no operational dashboard ships.

### Splunk Add-on for Microsoft Exchange (3225)

Reviewed pin `4.1.1` · Inspected listing `4.1.1` · `TA-Exchange-ClientAccess`, `TA-Exchange-Mailbox`, `TA-SMTP-Reputation`, `TA-Windows-Exchange-IIS`

Input stanzas observed in defaults or specs, including internal tasks: `monitor`, `perfmon`, `script`, `WinEventLog`, `WinHostMon`.

No view or panel files were found in the inspected archive.

Validate each deployed Exchange role separately. Match message tracking, IIS logs and selected counters to the correct server.

### Splunk Add-on for Microsoft Exchange Indexes (5663)

Reviewed pin `4.0.4` · Inspected listing `4.0.4` · `SA-ExchangeIndex`

No input stanza types were identified in the scanned defaults or specs.

No view or panel files were found in the inspected archive.

Verify Exchange indexes on the receiving tier and confirm forwarded events from each selected Exchange role.
