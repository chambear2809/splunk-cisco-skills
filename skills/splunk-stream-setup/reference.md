# Splunk Stream — Reference

Reference for the Splunk Stream stack: management app, forwarder add-on, and
wire-data knowledge objects.

## Package Identity

| App | Package Name | Splunkbase ID | Local Fallback Archive |
|-----|-------------|--------------|----------------------|
| Splunk App for Stream | `splunk_app_stream` | `1809` | `splunk-app-for-stream_816.tgz` |
| Splunk Add-on for Stream Forwarders | `Splunk_TA_stream` | `5238` | `splunk-add-on-for-stream-forwarders_816.tgz` |
| Splunk Add-on for Stream Wire Data | `Splunk_TA_stream_wire_data` | `5234` | `splunk-add-on-for-stream-wire-data_816.tgz` |

## Deployment Roles

| Role | Apps Installed | Notes |
|------|---------------|-------|
| `search-tier` | `splunk_app_stream`, `Splunk_TA_stream_wire_data` | Stream UI, REST API, CIM knowledge objects |
| `heavy-forwarder` | `Splunk_TA_stream` | Runs `streamfwd` binary, captures/receives traffic |
| `indexer` | `Splunk_TA_stream_wire_data` | Transforms and field extractions at index time |
| `universal-forwarder` | `Splunk_TA_stream` | Lightweight capture; limited protocol support |

In Splunk Cloud hybrid deployments, the search-tier apps go through ACS; the
forwarder add-on is installed on a customer-controlled HF/UF.

## Indexes

| Index | Purpose | Default Max Size |
|-------|---------|------------------|
| `netflow` | NetFlow/IPFIX and sFlow data | 512 GB |
| `stream` | Captured protocol stream events | 512 GB |

## Ports

| Port | Protocol | Purpose |
|------|----------|---------|
| 8889 | TCP | `streamfwd` API port (management) |
| 9995 | UDP | Default NetFlow/IPFIX receiver |

## Configuration Files

### streamfwd.conf (Splunk_TA_stream)

| Stanza/Key | Purpose |
|-----------|---------|
| `[streamfwd]` | Main forwarder configuration |
| `ipAddr` | IP address `streamfwd` listens on |
| `port` | API port (default `8889`) |
| `httpEventCollectorToken` | HEC token for HEC-based forwarding |
| `netflowReceiver.0.port` | NetFlow/IPFIX receiver port |
| `netflowReceiver.0.decoder` | Decoder type (e.g., `netflow`) |

### Stream Definitions (splunk_app_stream)

Protocol streams are defined and managed through the Stream app REST API at
`/servicesNS/nobody/splunk_app_stream/streams`.

## Templates

| Directory | Purpose |
|-----------|---------|
| `templates/splunk-cloud-hf-netflow-any/` | HF overlay for Cloud hybrid NetFlow |

## Validation Checklist

- `splunk_app_stream` installed on search tier (or standalone)
- `Splunk_TA_stream` installed on forwarder-side host
- `Splunk_TA_stream_wire_data` installed on search tier and/or indexers
- `stream` and `netflow` indexes exist
- `streamfwd` process running and listening on configured port
- NetFlow receiver port open if NetFlow ingestion is expected
- Protocol streams enabled for desired protocols

## Add-on package checks · December 2026

Use the reviewed pin for planning. The [December 18 archive inventory](../../docs/splunkbase-addon-archive-inventory-2026-12-18.json) describes the listing release. Confirm the installed build before using its inputs or views. Follow the [TA completion gate](../shared/ta_completion_gate.md) for ingest, dashboard visibility, macros and search results. Record the consuming workflow when no operational dashboard ships.

Check the [release differences](../../docs/addon-version-drift-review-2026-12-19.md) before migration. A static comparison does not qualify a new release.

### Splunk Add-on for Stream Wire Data (5234)

Reviewed pin `8.1.7` · Inspected listing `8.1.7` · `Splunk_TA_stream_wire_data`

Related workflow: [splunk-stream-windows-setup](../splunk-stream-windows-setup/SKILL.md).

No input stanza types were identified in the scanned defaults or specs.

No view or panel files were found in the inspected archive.

Verify wire-data parsing on the receiving tier with a known protocol event and confirm its fields in the Stream app.

### Splunk Add-on for Stream Forwarders (5238)

Reviewed pin `8.1.8` · Inspected listing `8.1.8` · `Splunk_TA_stream`

Related workflow: [splunk-stream-windows-setup](../splunk-stream-windows-setup/SKILL.md).

Input stanzas observed in defaults or specs, including internal tasks: `streamfwd`.

No view or panel files were found in the inspected archive.

Confirm the intended capture interface and enabled stream definitions. Verify protocol events reach the target index without duplicate capture.
