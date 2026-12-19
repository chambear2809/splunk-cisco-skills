# Splunk_TA_Google_Workspace Reference

Reviewed package [Splunkbase 5556](https://splunkbase.splunk.com/app/5556) version `5.1.0`.

## Package Version Boundary

The inspected `5.1.0` release advertises Splunk 10.5 and 10.6. Check API scopes, delegated access and input settings before migration.

## Inputs

For 5.1.0, use `--applications meet,ldap` for Google Meet and Secure LDAP
activity. Check `gws:reports:meet` and `gws:reports:ldap` separately.
The migrated Gmail input accepts `--gmail-lookback-offset` from 600 to
216000 seconds. It defaults to 600 seconds. This delays the query to account
for late BigQuery data and does not rewind the saved checkpoint.

| Input | Key fields | Source type |
| --- | --- | --- |
| `activity_report://<name>` | `account`, `application`, `lookbackOffset`, `interval`, `index` | `gws:reports:<application>` |
| `gws_gmail_logs://<name>` | `account`, `gcp_project_id`, `dataset_name`, `dataset_location` | `gws:gmail` |
| `gws_gmail_logs_migrated://<name>` | BigQuery dataset fields plus `table_name` | `gws:gmail` |
| `gws_user_identity://<name>` | `account`, `gws_customer_id`, `gws_view_type` | `gws:users:identity` |
| `gws_alert_center://<name>` | `account`, `alert_source` | `gws:alerts` |
| `gws_usage_report://<name>` | `account`, `endpoint`, `start_date` | `gws:usage_reports:<endpoint>` |

Package REST handlers include `splunk_ta_google_workspace_account`, settings,
and all six input handlers.

## Guardrails

- Configure certificate/private-key material only in the add-on account.
- Run each API input on one collection node.
- Gmail log inputs need BigQuery dataset access for the configured service
  account.
- Use package-shipped knowledge objects and documented companion apps only; this
  skill does not invent dashboards.

## Add-on package checks · December 2026

Use the reviewed pin for planning. The [December 18 archive inventory](../../docs/splunkbase-addon-archive-inventory-2026-12-18.json) describes the listing release. Confirm the installed build before using its inputs or views. Follow the [TA completion gate](../shared/ta_completion_gate.md) for ingest, dashboard visibility, macros and search results. Record the consuming workflow when no operational dashboard ships.

Check the [release differences](../../docs/addon-version-drift-review-2026-12-19.md) before migration. A static comparison does not qualify a new release.

### Splunk Add-on for Google Workspace (5556)

Reviewed pin `5.1.0` · Inspected listing `5.1.0` · `Splunk_TA_Google_Workspace`

Input stanzas observed in defaults or specs, including internal tasks: `activity_report`, `gws_alert_center`, `gws_gmail_logs`, `gws_gmail_logs_migrated`, `gws_usage_report`, `gws_user_identity`.

Shipped views and panels, including setup screens: `configuration`, `dashboard`, `inputs`.

Check each authorized Workspace service separately against an activity or alert ID. Verify delegated scopes and collection lag.
