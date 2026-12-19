# NetApp ONTAP Supported Add-ons Reference

Package source of truth:

| Selector | App | Splunkbase | Verified |
| --- | --- | --- | --- |
| `ontap` | `Splunk_TA_ontap` | `3418` | `3.2.1` |
| `extractions` | `TA-ONTAP-FieldExtractions` | `5615` | `3.0.3` |
| `indexes` | `SA-ONTAPIndex` | `5616` | `3.0.3` |

`SA-ONTAPIndex` defines the `ontap` index.

## Package-Derived Source Types

Representative ONTAP source types include `ontap:perf`, `ontap:volume`,
`ontap:aggr`, `ontap:disk`, `ontap:system`, `ontap:lun`, `ontap:ems`, and
`ontap:syslog`.

The field-extractions package also includes Hydra troubleshooting source types:
`hydra_access`, `hydra_gatekeeper`, `hydra_gateway`, `hydra_scheduler`, and
`hydra_worker`.

## Guardrails

- Treat ONTAP collection as a scheduler/worker topology, not as a Universal
  Forwarder rollout.
- Keep `Splunk_TA_ontap`, `TA-ONTAP-FieldExtractions`, and `SA-ONTAPIndex`
  package versions aligned.
- Validate `ta_ontap_collection_scheduler` and `ta_ontap_collection_worker`
  stanzas plus Hydra internal logs before escalating data-readiness issues.

## Add-on package checks · December 2026

Use the reviewed pin for planning. The [December 18 archive inventory](../../docs/splunkbase-addon-archive-inventory-2026-12-18.json) describes the listing release. Confirm the installed build before using its inputs or views. Follow the [TA completion gate](../shared/ta_completion_gate.md) for ingest, dashboard visibility, macros and search results. Record the consuming workflow when no operational dashboard ships.

### Splunk Add-on for NetApp Data ONTAP (3418)

Reviewed pin `3.2.1` · Inspected listing `3.2.1` · `SA-Hydra`, `Splunk_TA_ontap`

Input stanzas observed in defaults or specs, including internal tasks: `script`, `ta_ontap_collection_scheduler`, `ta_ontap_collection_worker`.

Shipped views and panels, including setup screens: `hydra_framework_status`, `hydra_scheduler_status`, `ta_ontap_collection_config`.

Check scheduler and worker health, then compare controller inventory and selected performance measurements with ONTAP.

### Splunk Add-on for NetApp Data ONTAP Extractions (5615)

Reviewed pin `3.0.3` · Inspected listing `3.0.3` · `TA-ONTAP-FieldExtractions`

No input stanza types were identified in the scanned defaults or specs.

Shipped views and panels, including setup screens: `hydra_framework_status`, `hydra_scheduler_status`.

Confirm search-time extractions on representative ONTAP events and test the scheduler and worker status views.

### Splunk Add-on for NetApp Data ONTAP Indexes (5616)

Reviewed pin `3.0.3` · Inspected listing `3.0.3` · `SA-ONTAPIndex`

No input stanza types were identified in the scanned defaults or specs.

No view or panel files were found in the inspected archive.

Verify index definitions and placement on the receiving tier. Confirm actual ONTAP events arrive from the collector.
