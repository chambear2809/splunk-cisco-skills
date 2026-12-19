# Splunk_TA_MS_Security Reference

Package source of truth: `splunk-ta/_unpacked/Splunk_TA_MS_Security-4.0.0/Splunk_TA_MS_Security`.

## Inputs

| Input | Source type |
| --- | --- |
| `microsoft_365_defender_endpoint_incidents://<name>` | `ms365:defender:incident` |
| `microsoft_defender_endpoint_atp_alerts://<name>` | `ms:defender:atp:alerts` |
| `microsoft_defender_endpoint_machines://<name>` | `ms:defender:machines` |
| `microsoft_defender_endpoint_simulations://<name>` | `ms:defender:simulations` |
| `microsoft_defender_event_hub://<name>` | `ms:defender:eventhub` |
| `microsoft_defender_threat_intelligence_datasets://<name>` | `ms:defender:ti:articles` plus TI subtype transforms |

The package also ships incident/advanced-hunting sourcetypes such as
`m365:defender:incident:advanced_hunting` and
`ms365:defender:incident:alerts`.

## Package Alert Actions

`defender_advanced_hunting`, `defender_update_incident`,
`defender_update_incident_graph`, and `defender_dismiss_azure_alert`.

## Guardrails

- Configure Entra app client secrets only through the add-on account.
- For Splunk Cloud, use supported UI/REST configuration paths and coordinate
  Event Hub egress or ACS allowlists before enabling streaming.
- Disable duplicate legacy Defender inputs during migration.
- Configure package macros (`defender_index`, `defender_atp_index`) for shipped
  dashboards/searches; no custom dashboards are generated.

## Add-on package checks · December 2026

Use the reviewed pin for planning. The [December 18 archive inventory](../../docs/splunkbase-addon-archive-inventory-2026-12-18.json) describes the listing release. Confirm the installed build before using its inputs or views. Follow the [TA completion gate](../shared/ta_completion_gate.md) for ingest, dashboard visibility, macros and search results. Record the consuming workflow when no operational dashboard ships.

Check the [release differences](../../docs/addon-version-drift-review-2026-12-19.md) before migration. A static comparison does not qualify a new release.

### Splunk Add-on for Microsoft Security (6207)

Reviewed pin `4.0.0` · Inspected listing `5.1.0` · `Splunk_TA_MS_Security`

Input stanzas observed in defaults or specs, including internal tasks: `batch`, `microsoft_365_defender_endpoint_incidents`, `microsoft_defender_endpoint_atp_alerts`, `microsoft_defender_endpoint_machines`, `microsoft_defender_endpoint_simulations`, `microsoft_defender_event_hub`, `microsoft_defender_threat_intelligence_datasets`, `script`.

Shipped views and panels, including setup screens: `configuration`, `dashboard`, `inputs`.

Match an upstream incident or alert ID to the selected tenant. Local batch and stash events alone cannot establish collection.
