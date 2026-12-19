# Cisco Catalyst Enhanced Netflow Add-on — Reference

Reference for the optional Cisco HSL/IPFIX mapping add-on used with Cisco
Enterprise Networking NetFlow dashboards.

## Package Identity

| Property | Value |
|---|---|
| App name | `splunk_app_stream_ipfix_cisco_hsl` |
| Splunkbase ID | `6872` |
| Latest packaged version in repo | `4.0.0` |
| Local package patterns | `cisco-catalyst-enhanced-netflow-add-on-for-splunk_*` or `cisco-enterprise-networking-netflow-add-on-for-splunk_*` |
| Reviewed vendor package | `cisco-enterprise-networking-netflow-add-on-for-splunk_400.tgz` (4.0.0; SHA-256 `94722579e0f120e0b5c93c9eac2873fb94f4749134b08652f578bb398803fc52`) |

The 4.0.0 archive was downloaded and inspected. The alternate
`cisco-enterprise-networking-*` filename is accepted because Splunkbase's
current release uses that vendor naming, while older repository caches use the
`cisco-catalyst-*` name. A fresh download requires Splunkbase authentication
(the public release endpoint is not an unauthenticated package source); do not
substitute an unverified archive or change the `4.0.0` pin.

## Deployment Model

The bundled `app.manifest` declares:

| Field | Value |
|---|---|
| `supportedDeployments` | `_standalone`, `_distributed`, `_search_head_clustering` |
| `targetWorkloads` | `_forwarders`, `_search_heads` |
| `dependencies` | none declared |

Practical meaning:

- Install on a standalone Splunk instance if that same host receives and parses NetFlow/IPFIX.
- In distributed deployments, install on the heavy forwarder or forwarder-side Splunk instance that owns the NetFlow/IPFIX receiver path. Install on a search head when the packaged Stream definition or guidance view must be visible there.
- Do not treat this as a normal Splunk Cloud search-tier app; the search-head target supports knowledge/UI placement, not flow collection.

## Packaged Files

| File | Purpose |
|---|---|
| `README.md` | Vendor overview and topology notes |
| `default/app.conf` | App metadata and package identity |
| `default/ipfixmap.conf` | Static IPFIX element-to-term mappings |
| `default/cisco.hsl.json` | Cisco HSL field catalog for Stream integration |
| `default/cisco.hsl.xml` | XML representation of the HSL field metadata |
| `default/server.conf` | Includes `ipfixmap` in SHC replication |
| `default/data/ui/nav/default.xml` | Navigation for the packaged guidance view |
| `default/data/ui/views/home.xml` | Setup, topology, mapping, and field-reference guidance; it does not collect data |
| `lookups/cisco_sdwan_netflow_field_reference.csv` | Packaged 251-field evidence and CIM reference |

## What It Configures

This add-on contributes static knowledge and parsing metadata only:

- IPFIX element mappings in `ipfixmap.conf`
- Cisco HSL field definitions in `cisco.hsl.json` and `cisco.hsl.xml`

It does **not** provide:

- account configuration
- credential storage
- custom REST handlers
- data inputs
- index creation

## Related Apps

| App | Role |
|---|---|
| `TA_cisco_catalyst` | Base Cisco Catalyst data collection |
| `Splunk_TA_stream` | Typical forwarder-side NetFlow/IPFIX receiver path |
| `splunk_app_stream` | Search-tier Stream management/UI in standalone or hybrid Stream deployments |
| `cisco-catalyst-app` | Optional dashboard consumer for the extra NetFlow mappings |

## Validation Checklist

- `splunk_app_stream_ipfix_cisco_hsl` is installed on the parsing target
- if the target uses `Splunk_TA_stream`, `streamfwd.conf` exists
- if the target should receive NetFlow/IPFIX, `netflowReceiver.0.port` is set
- optional consumer apps (`TA_cisco_catalyst`, `cisco-catalyst-app`) are installed where expected

## Restart Behavior

The inspected 4.0.0 package does not declare `state_change_requires_restart`
in `default/app.conf`. A Stream definition or IPFIX map reload may still
require the target's normal Stream reload/restart procedure; follow the shared
installer result and the target's change policy.

## Completion Validation

The validator is diagnostic by default. `--completion`/`--strict` fails when
the parsing-tier Stream receiver is absent or incomplete or when the default
`netflow`/`stream:netflow` data evidence is absent. Use `--index` and
`--sourcetype` for custom routing. Search-tier Cisco TA and dashboard placement
remains a separately validated topology handoff.

## Add-on package checks · December 2026

Use the reviewed pin for planning. The [December 18 archive inventory](../../docs/splunkbase-addon-archive-inventory-2026-12-18.json) describes the listing release. Confirm the installed build before using its inputs or views. Follow the [TA completion gate](../shared/ta_completion_gate.md) for ingest, dashboard visibility, macros and search results. Record the consuming workflow when no operational dashboard ships.

Check the [release differences](../../docs/addon-version-drift-review-2026-12-19.md) before migration. A static comparison does not qualify a new release.

### Cisco Enterprise Networking NetFlow Add-on for Splunk (6872)

Reviewed pin `4.0.0` · Inspected listing `4.0.0` · `splunk_app_stream_ipfix_cisco_hsl`

No input stanza types were identified in the scanned defaults or specs.

Shipped views and panels, including setup screens: `home`.

Verify exporter and template identity at the collector, then check flow addresses, ports and byte counts against the receiving index.
