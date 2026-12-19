# Cisco ESA/WSA Package Reference

Sources: Splunk Add-on for Cisco ESA `1.8.0` (inspected 2026-11-16), Splunk Add-on for Cisco WSA
`5.0.0`, and SC4S Cisco ESA/WSA source documentation.

## Apps

| Splunkbase ID | App | Workloads |
|---|---|---|
| `1761` | `Splunk_TA_cisco-esa` | `_search_heads`, `_indexers`, `_forwarders` |
| `1747` | `Splunk_TA_cisco-wsa` | `_search_heads`, `_indexers`, `_forwarders` |

## ESA

Default macro: `Cisco_ESA_Index = ("default","email")`

Default index: `email`

Sourcetypes:

- `cisco:esa:textmail`
- `cisco:esa:http`
- `cisco:esa:cef`
- `cisco:esa:amp`
- `cisco:esa:authentication`
- `cisco:esa:antispam`
- `cisco:esa:content_scanner`
- `cisco:esa:system_logs`
- `cisco:esa:error_logs`
- `cisco:esa:bounce`
- `cisco:esa:delivery`
- `cisco:esa:legacy`

SC4S product key: `cisco_esa`

## WSA

Default macro: `Cisco_WSA_Index = ("default","netproxy")`

Default index: `netproxy`

Sourcetypes:

- `cisco:wsa:l4tm`
- `cisco:wsa:squid`
- `cisco:wsa:squid:new`
- `cisco:wsa:w3c`
- `cisco:wsa:w3c:recommended`
- `cisco:wsa:syslog`

SC4S product key: `cisco_wsa`

## Collection Notes

- Do not configure ESA/WSA API credentials for these TAs; the packages do not
  define API inputs.
- If SC4S is the only parsing tier, SC4S docs allow the add-on to be installed
  on search heads for users of the data source.
- If Splunk indexers or heavy forwarders parse raw logs directly, install the TA
  on that parsing tier as well as the search tier.

## Completion Validation

`validate.sh --completion`/`--strict` exits nonzero when a selected ESA/WSA app,
index, macro, or event stream is missing. Direct no-flag validation remains
diagnostic. Check the `cisco_esa_dashboard` and `cisco_wsa_dashboard`
troubleshooting views for the selected products. The validator checks view
identity, access and macro use, then runs a four-hour count in the app
namespace constrained to the selected index. Confirm the event trends and
source distributions in Splunk Web after ingest.

## Add-on package checks · December 2026

Use the reviewed pin for planning. The [December 18 archive inventory](../../docs/splunkbase-addon-archive-inventory-2026-12-18.json) describes the listing release. Confirm the installed build before using its inputs or views. Follow the [TA completion gate](../shared/ta_completion_gate.md) for ingest, dashboard visibility, macros and search results. Record the consuming workflow when no operational dashboard ships.

### Splunk Add-on for Cisco WSA (1747)

Reviewed pin `5.0.0` · Inspected listing `5.0.0` · `Splunk_TA_cisco-wsa`

No input stanza types were identified in the scanned defaults or specs.

Shipped views and panels, including setup screens: `cisco_wsa_dashboard`.

Reconcile a WSA request, URL category and disposition with the source access log.

### Splunk Add-on for Cisco ESA (1761)

Reviewed pin `1.8.0` · Inspected listing `1.8.0` · `Splunk_TA_cisco-esa`

No input stanza types were identified in the scanned defaults or specs.

Shipped views and panels, including setup screens: `cisco_esa_dashboard`.

Trace a message ID through ESA mail logs and verify sender, recipient and disposition extraction.
