# Cisco ASA TA Reference

Primary package: `Splunk_TA_cisco-asa` (Splunkbase `1620`, verified docs
version `6.1.2`).

## Data Contract

| Item | Value |
| --- | --- |
| Default index | `cisco_asa` |
| Source type | `cisco:asa` |
| Devices | Cisco ASA and Cisco Firepower Threat Defense syslog |
| CIM targets | `Network_Traffic`, `Intrusion_Detection` |

## Guardrails

- Collect ASA/FTD logs through SC4S, syslog-ng, rsyslog, or another reviewed
  syslog receiver; the TA does not receive network syslog by itself.
- Install parser/search-time knowledge on the search tier and any parsing tier
  used by the selected receiver path.
- Do not treat generic `syslog` as readiness evidence unless receiver metadata
  proves Cisco ASA ownership and events normalize to `cisco:asa`.
- Hand off CIM acceleration and ES detection readiness to
  `splunk-cim-data-model-setup` and `splunk-enterprise-security-config`.

## Completion Validation

The verified 6.1.2 package ships the user-facing `cisco_asa_dashboard` view
(`default/data/ui/views/cisco_asa_dashboard.xml`). Dashboard completion is
therefore part of the ASA gate: `validate.sh --completion --live` (alias
`--strict`) exits nonzero unless the TA, target index, matching ASA events, and
an enabled, visible dashboard with index-bound queries returning data are
present. The ordinary live form remains diagnostic for staged receiver
onboarding.

## Add-on package checks · December 2026

Use the reviewed pin for planning. The [December 18 archive inventory](../../docs/splunkbase-addon-archive-inventory-2026-12-18.json) describes the listing release. Confirm the installed build before using its inputs or views. Follow the [TA completion gate](../shared/ta_completion_gate.md) for ingest, dashboard visibility, macros and search results. Record the consuming workflow when no operational dashboard ships.

### Splunk Add-on for Cisco ASA (1620)

Reviewed pin `6.1.2` · Inspected listing `6.1.2` · `Splunk_TA_cisco-asa`

No input stanza types were identified in the scanned defaults or specs.

Shipped views and panels, including setup screens: `cisco_asa_dashboard`.

Match an ASA message ID, action and interface to the raw syslog record and confirm the ASA dashboard uses the receiving index.
