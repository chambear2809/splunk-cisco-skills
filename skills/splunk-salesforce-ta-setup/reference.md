# Splunk_TA_salesforce Reference

Package source of truth: `splunk-ta/_unpacked/Splunk_TA_salesforce-7.0.0/Splunk_TA_salesforce`.

## Package Identity

| Field | Value |
| --- | --- |
| Splunkbase | `3549` |
| App directory | `Splunk_TA_salesforce` |
| Verified version | `7.0.0` |

## Inputs And Source Types

| Input | Source type |
| --- | --- |
| `sfdc_object://<object>` | `sfdc:object` plus object-specific `sfdc:<object>` knowledge |
| `sfdc_event_log://<name>` | `sfdc:logfile` |

Package props and lookups cover `sfdc:user`, `sfdc:loginhistory`,
`sfdc:account`, `sfdc:opportunity`, `sfdc:dashboard`, `sfdc:report`,
`sfdc:contentversion`, and add-on log source types.

## REST Handlers

- `Splunk_TA_salesforce_account`
- `Splunk_TA_salesforce_oauth`
- `Splunk_TA_salesforce_sfdc_object`
- `Splunk_TA_salesforce_sfdc_event_log`
- `Splunk_TA_salesforce_settings`

## Guardrails

- Store connected-app credentials only through the add-on account setup flow;
  do not put credentials in rendered files or command-line arguments.
- Run a given Salesforce org collection path on one search head or heavy
  forwarder to avoid checkpoint contention.
- Keep generic HEC or JSON data out of the Salesforce readiness pack unless it
  has package-backed `sfdc:*` source types.

## Add-on package checks · December 2026

Use the reviewed pin for planning. The [December 18 archive inventory](../../docs/splunkbase-addon-archive-inventory-2026-12-18.json) describes the listing release. Confirm the installed build before using its inputs or views. Follow the [TA completion gate](../shared/ta_completion_gate.md) for ingest, dashboard visibility, macros and search results. Record the consuming workflow when no operational dashboard ships.

Check the [release differences](../../docs/addon-version-drift-review-2026-12-19.md) before migration. A static comparison does not qualify a new release.

### Splunk Add-on for Salesforce (3549)

Reviewed pin `7.0.0` · Inspected listing `7.0.2` · `Splunk_TA_salesforce`

Input stanzas observed in defaults or specs, including internal tasks: `script`, `sfdc_event_log`, `sfdc_object`.

Shipped views and panels, including setup screens: `configuration`, `dashboard`, `inputs`, `splunk_ta_salesforce_redirect`.

Reconcile a selected object update or event log file with Salesforce. Check API limits and the next collection checkpoint.
