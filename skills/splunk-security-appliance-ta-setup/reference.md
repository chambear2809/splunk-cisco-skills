# Security Appliance Supported Add-ons Reference

Package source of truth:

| Selector | App | Splunkbase | Verified |
| --- | --- | --- | --- |
| `carbon_black` | `Splunk_TA_bit9-carbonblack` | `2790` | `3.0.1` |
| `symantec_endpoint_protection` | `Splunk_TA_symantec-ep` | `2772` | `4.1.0` |

## Package-Derived Source Types

Carbon Black source type: `bit9:carbonblack:json`.

Symantec Endpoint Protection file source types include
`symantec:ep:admin:file`, `symantec:ep:risk:file`,
`symantec:ep:security:file`, and `symantec:ep:traffic:file`. Syslog source
types include `symantec:ep:syslog`, `symantec:ep:admin:syslog`,
`symantec:ep:risk:syslog`, `symantec:ep:security:syslog`, and
`symantec:ep:traffic:syslog`.

## Guardrails

- Carbon Black package input is a JSON file monitor; the upstream export/script
  or pub/sub process owns delivery to the monitored directory.
- Symantec Endpoint Protection may be file monitor or syslog/SC4S. Do not leave
  the data stamped as generic `syslog`.
- Imperva, McAfee, Sophos, RSA DLP, Symantec DLP, Websense DLP and OSSEC have historical package
  evidence in `docs/splunkbase-catalog-only-package-review-2026-12-18.md`, but
  remain install-only and are unsupported.

## Add-on package checks · December 2026

Use the reviewed pin for planning. The [December 18 archive inventory](../../docs/splunkbase-addon-archive-inventory-2026-12-18.json) describes the listing release. Confirm the installed build before using its inputs or views. Follow the [TA completion gate](../shared/ta_completion_gate.md) for ingest, dashboard visibility, macros and search results. Record the consuming workflow when no operational dashboard ships.

Check the [release differences](../../docs/addon-version-drift-review-2026-12-19.md) before migration. A static comparison does not qualify a new release.

### Splunk Add-on for Symantec Endpoint Protection (2772)

Reviewed pin `4.1.0` · Inspected listing `4.1.0` · `Splunk_TA_symantec-ep`

No input stanza types were identified in the scanned defaults or specs.

Shipped views and panels, including setup screens: `symantec_ep_dashboard`.

Compare a known endpoint protection event with the manager record, including host, threat and action.

### Splunk Add-on for Carbon Black (2790)

Reviewed pin `3.0.1` · Inspected listing `3.0.1` · `Splunk_TA_bit9-carbonblack`

No input stanza types were identified in the scanned defaults or specs.

Shipped views and panels, including setup screens: `carbon_black_dashboard`.

Match the selected Carbon Black event format to the source product and verify sensor identity and process fields.
