# Splunk VMware TA Setup Reference

This skill consolidates the VMware entries from the Splunk Supported Add-ons
glossary into one operator workflow. The implementation is conservative: it
renders reviewable Splunk-side and collector-side assets, but it does not invent
private VMware add-on REST endpoints or force a package ID where the operator
must choose the approved VMware package set for their Splunk release.

## Covered Surfaces

- VMware app/add-on search-tier package placement.
- vCenter collection account and data collection node ownership.
- ESXi syslog collection handoff through SC4S, syslog-ng, or a managed receiver.
- Event, inventory, task/event, ESXi log, and metrics index planning.
- Metrics index template with `datatype = metric`.
- Dashboard, Monitoring Console, ITSI, and data-source-readiness validation,
  including a starter `vmware-readiness-evidence.template.json`.

Use `validate.sh --packages` with a comma-separated list of the approved app
folders on the target tier. The default checks the original VMware, ESXi and
VMware Metrics add-ons. Split packages are selectable independently. The
live data checks still require search access to the configured indexes.

## Role Placement

| Role | Placement |
| --- | --- |
| Search tier | VMware app UI, search-time knowledge, dashboards, macros, lookups |
| Indexers | Index definitions and any index-time parsing package required by the selected VMware add-on |
| Heavy forwarder / DCN | vCenter API collection and forwarding |
| Universal forwarder | Only for explicitly supported file/syslog relay scenarios |
| External collector | ESXi syslog receiver such as SC4S or a managed syslog path |

## Index Model

The renderer defaults to:

- `vmware` for vCenter inventory, task, event, and log data.
- `vmware_esxi` for ESXi syslog when a separate log index is desired.
- `vmware_metrics` for metrics data with `datatype = metric`.

Change these to match the organization's retention, RBAC, and ITSI/entity
strategy. Keep macros, dashboards, and readiness searches aligned with the final
names.

## Data Collection Guardrails

- One vCenter collection owner per scope. Duplicate DCNs usually create duplicate
  task, event, inventory, and performance data.
- Use a dedicated least-privilege vCenter account. Store its password in a local
  file and configure it through the add-on account workflow.
- Keep ESXi syslog transport and sourcetype decisions explicit. If SC4S owns
  syslog normalization, render SC4S assets there and use this skill for
  Splunk-side index/readiness planning.
- Validate sample events before enabling ITSI content packs or dashboard
  readiness claims.

## Handoffs

- Package install: `splunk-app-install`.
- ESXi syslog collector: `splunk-connect-for-syslog-setup`.
- Forwarder/DCN rollout: `splunk-agent-management-setup` or a customer change
  process.
- ITSI object modeling: `splunk-itsi-config`.
- Post-ingest scoring: `splunk-data-source-readiness-doctor`.

## Source Anchors

- https://help.splunk.com/en/splunk-cloud-platform/get-data-in/splunk-supported-add-ons/vmware
- https://help.splunk.com/en/splunk-cloud-platform/get-data-in/splunk-supported-add-ons

## Add-on package checks · December 2026

Use the reviewed pin for planning. The [December 18 archive inventory](../../docs/splunkbase-addon-archive-inventory-2026-12-18.json) describes the listing release. Confirm the installed build before using its inputs or views. Follow the [TA completion gate](../shared/ta_completion_gate.md) for ingest, dashboard visibility, macros and search results. Record the consuming workflow when no operational dashboard ships.

Check the [release differences](../../docs/addon-version-drift-review-2026-12-19.md) before migration. A static comparison does not qualify a new release.

### Splunk Add-on for VMware (3215)

Reviewed pin `4.2.1` · Inspected listing `4.2.2` · `SA-Hydra`, `Splunk_TA_vmware`

Input stanzas observed in defaults or specs, including internal tasks: `script`, `ta_vmware_collection_scheduler`, `ta_vmware_collection_worker`.

Shipped views and panels, including setup screens: `hydra_framework_status`, `hydra_scheduler_status`, `collection_config`.

Verify the assigned scheduler and workers for each vCenter. Compare inventory or metric timestamps with the source and check for duplicate collection.

### Splunk Add-on for vCenter Logs (5601)

Inspected release `4.2.2` · package `Splunk_TA_vcenter` · Splunk Supported,
live, Enterprise/Cloud compatible. The package ships two disabled monitor
stanzas for `/var/log/vmware/vpxd` and `/var/log/vmware/perfcharts`, no views,
and search/index-time mappings for `vmware:vclog`, `vmware:vclog:vpxd`,
`vmware:vclog:stats`, `vmware:vclog:vpxd-profiler`, and `vmware:vclog:sms`.
Treat vCenter log collection as a file/log handoff separate from API collection.

### Splunk Add-on for VMware Metrics Indexes (5602)

Inspected release `4.2.2` · package `SA-VMWIndex-inframon` · Splunk Supported,
live, Enterprise/Cloud compatible. It ships no inputs or views and defines
`vmware-perf-metrics` (`datatype = metric`), `vmware-inv`,
`vmware-taskevent`, `vmware-vclog`, and `vmware-esxilog`. Use it as an index
definition dependency; do not treat index creation as evidence of metric ingest.

### Splunk Add-on for VMware ESXi Logs (5603)

Inspected release `4.2.2` · package `Splunk_TA_esxilogs` · Splunk Supported,
live, Enterprise/Cloud compatible. No default inputs or views ship. Parsing
covers `vmw-syslog`, `vmware:esxlog:*`, `vmware:esxlog:vmkernel`, and
`vmware:esxlog:vmkwarning`. ESXi syslog transport remains an explicit UF,
SC4S, or managed-receiver handoff and must not be inferred from package install.

### Splunk Add-on for VMware Indexes (5640)

Inspected release `4.0.4` · package `SA-VMWIndex` · Splunk Supported, live,
Enterprise/Cloud compatible. It ships no inputs or views and defines
`vmware-perf`, `vmware-inv`, `vmware-taskevent`, `vmware-vclog`, and
`vmware-esxilog` for the event-oriented VMware package family.

### Splunk Add-on for VMware Extractions (5641)

Inspected release `4.0.4` · package `TA-VMW-FieldExtractions` · Splunk Supported,
live, Enterprise/Cloud compatible. It ships no inputs and two views, with
search-time extractions for VMware performance, events, tasks, inventory, and
Hydra/VMPerf operational logs. The views do not replace data-source or macro
validation.

For all five split packages, confirm the installed app/version and use the
package-specific sourcetypes in `validation-searches.spl`; a successful REST
app check or index definition alone is not ingest evidence.

### Splunk Add-on for VMware Metrics (5089)

Reviewed pin `5.0.1` · Inspected listing `5.0.2` · `SA-Hydra-inframon`, `Splunk_TA_vmware_inframon`

Input stanzas observed in defaults or specs, including internal tasks: `script`, `ta_vmware_collection_scheduler_inframon`, `ta_vmware_collection_worker_inframon`.

Shipped views and panels, including setup screens: `collection_config_inframon`.

Verify the assigned scheduler and workers for each vCenter. Compare inventory or metric timestamps with the source and check for duplicate collection.
