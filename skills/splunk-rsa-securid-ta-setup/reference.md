# RSA SecurID Splunk Add-ons Reference

## Package Identity

| Product | App directory | Splunkbase | Verified | Path |
| --- | --- | --- | --- | --- |
| RSA SecurID AM | `Splunk_TA_rsa-securid` | `2958` | `1.5.0` | Syslog/parser |
| RSA SecurID CAS | `Splunk_TA_rsa_securid_cas` | `5210` | `1.2.3` | API modular input |

## CAS Inputs And Source Types

The CAS package defines `cloud_administration_api://<name>` inputs for
administration, user event, and high-risk user collection. Package source types:

- `rsa:securid:cas:adminlog:json`
- `rsa:securid:cas:usereventlog:json`
- `rsa:securid:cas:riskuser:json`

## AM Parser Source Types

- `rsa:securid:syslog`
- `rsa:securid:admin:syslog`
- `rsa:securid:runtime:syslog`
- `rsa:securid:system:syslog`

## Guardrails

- Store CAS API credentials only through the add-on account handler.
- Own AM transport through syslog/SC4S and stamp exact package source types.
- Do not use generic `syslog` as readiness evidence without a constrained RSA
  AM source and normalized package source type.

## Add-on package checks · December 2026

Use the reviewed pin for planning. The [December 18 archive inventory](../../docs/splunkbase-addon-archive-inventory-2026-12-18.json) describes the listing release. Confirm the installed build before using its inputs or views. Follow the [TA completion gate](../shared/ta_completion_gate.md) for ingest, dashboard visibility, macros and search results. Record the consuming workflow when no operational dashboard ships.

### Splunk Add-on for RSA SecurID (2958)

Reviewed pin `1.5.0` · Inspected listing `1.5.0` · `Splunk_TA_rsa-securid`

No input stanza types were identified in the scanned defaults or specs.

No view or panel files were found in the inspected archive.

Compare a SecurID authentication result with its source user and agent. Keep cloud API events separate.

### Splunk Add-on for RSA SecurID CAS (5210)

Reviewed pin `1.2.3` · Inspected listing `1.2.3` · `Splunk_TA_rsa_securid_cas`

Input stanzas observed in defaults or specs, including internal tasks: `cloud_administration_api`.

Shipped views and panels, including setup screens: `configuration`, `inputs`.

Match a cloud administration audit event to its tenant and check the API checkpoint independently of on-premises authentication logs.
