# CyberArk Splunk Add-ons Reference

## Package Identity

| Product | App directory | Splunkbase | Verified | Support note |
| --- | --- | --- | --- | --- |
| CyberArk EPM | `Splunk_TA_cyberark_epm` | `5160` | `5.0.1` | Supported API collection path |
| CyberArk EPV/PTA | `Splunk_TA_cyberark` | `2891` | `2.0.0` | Splunk-supported parser-only path |

## EPM Inputs And Source Types

Inputs verified from the `5.0.1` package are `inbox_events`,
`policy_audit_events`, `policies_and_computers`, `admin_audit_logs`, and
`account_admin_audit_logs`.

Package source types are `cyberark:epm:raw:events`,
`cyberark:epm:aggregated:events`, `cyberark:epm:raw:policy:audit`,
`cyberark:epm:aggregated:policy:audit`, `cyberark:epm:policies`,
`cyberark:epm:computers`, `cyberark:epm:computer:groups`,
`cyberark:epm:admin:audit`, and `cyberark:epm:account:admin:audit`.

### 4.0.0 To 5.0.0 Migration

`5.0.0` is a breaking major release. It removes the `application_events`,
`policy_audit`, and `threat_detection` modular inputs together with their
`splunk_ta_cyberark_epm_application_events`,
`splunk_ta_cyberark_epm_policy_audit`, and
`splunk_ta_cyberark_epm_threat_detection` REST handlers, drops the
`cyberark:epm:application:events`, `cyberark:epm:policy:audit`, and
`cyberark:epm:threat:detection` source types, and renames
`cyberark:epm:raw:policy:events` to `cyberark:epm:raw:policy:audit`. Retune any
saved search, dashboard, or CIM mapping that still references the removed or
renamed names before upgrading. `5.0.0` adds the
`splunk_ta_cyberark_epm_settings` and `splunk_ta_cyberark_epm_fetch_set_ids`
handlers.

## EPV/PTA Parser Source Types

- `cyberark:epv:cef`
- `cyberark:pta:cef`

The EPV/PTA package has no modular inputs. Own transport through SC4S, syslog,
or a reviewed file/HEC pipeline and stamp the exact package source type.

## Guardrails

- For EPV/PTA 2.0.0, review the changed syslog translator and compare session,
  failure, user, object and network field mappings against existing CIM searches.
- EPM 5.0.1 negotiates the API version except for Computer Groups (v2). Check
  account admin audit events for duplicates across the five-minute overlap.
- Store EPM API credentials only through the add-on account handler.
- Avoid generic `cef`/`syslog` readiness matching; require the exact CyberArk
  package source type or a constrained source/source-type pair.

## Add-on package checks · December 2026

Use the reviewed pin for planning. The [December 18 archive inventory](../../docs/splunkbase-addon-archive-inventory-2026-12-18.json) describes the listing release. Confirm the installed build before using its inputs or views. Follow the [TA completion gate](../shared/ta_completion_gate.md) for ingest, dashboard visibility, macros and search results. Record the consuming workflow when no operational dashboard ships.

Check the [release differences](../../docs/addon-version-drift-review-2026-12-19.md) before migration. A static comparison does not qualify a new release.

### Splunk Add-on for CyberArk (2891)

Reviewed pin `2.0.0` · Inspected listing `2.0.0` · `Splunk_TA_cyberark`

No input stanza types were identified in the scanned defaults or specs.

No view or panel files were found in the inspected archive.

Match a Vault audit record to its forwarded copy, including user, action and target. Keep EPM collection separate.

### Splunk Add-on for CyberArk EPM (5160)

Reviewed pin `5.0.1` · Inspected listing `5.0.1` · `Splunk_TA_cyberark_epm`

Verify the installed release and any deployment-specific prerequisites before enabling inputs.

Input stanzas observed in defaults or specs, including internal tasks: `account_admin_audit_logs`, `admin_audit_logs`, `inbox_events`, `policies_and_computers`, `policy_audit_events`.

Shipped views and panels, including setup screens: `configuration`, `dashboard`, `inputs`.

Check selected EPM audit, event and policy feeds independently against the tenant. Verify pagination on the next poll.
