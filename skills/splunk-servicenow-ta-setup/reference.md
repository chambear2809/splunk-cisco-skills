# Splunk Add-on for ServiceNow Reference

Grounded in the `Splunk_TA_snow` package (Splunkbase app `1928`, verified
version `11.0.2`).

## Package Model

- App / package id: `Splunk_TA_snow`
- Splunkbase ID: `1928`
- Modular input: `snow://<table>` (one stanza per ServiceNow table). The package
  ships defaults for `incident`, `problem`, `em_event`, `change_request`,
  `change_task`, `sys_user`, `sys_user_group`, `cmn_location`, `cmdb`,
  `cmdb_ci`, `cmdb_ci_server`, `cmdb_ci_vm`, `cmdb_ci_app_server`, `sys_choice`,
  `sysevent`, and more.
- Input fields (`inputs.conf.spec`): `account`, `table`, `interval`,
  `timefield` (default `sys_updated_on`), `id_field` (default `sys_id`),
  `since_when`, `include`, `exclude`, `filter_data`, `delay`, `reuse_checkpoint`.
- Account endpoints (`restmap.conf`): `splunk_ta_snow_account` and
  `splunk_ta_snow_oauth`.

## Source Types

Each `snow://<table>` input emits `snow:<table>` (for example `snow:incident`,
`snow:change_request`, `snow:problem`, `snow:em_event`, `snow:sys_user`,
`snow:cmdb_ci`).

## Account Model

Account fields (`splunk_ta_snow_account.conf.spec`): `url`
(`https://yourinstance.service-now.com`), `username`, `password` (basic), and
for OAuth `auth_type`, `client_id`, `client_secret`, `access_token`,
`refresh_token`, `record_count`.

- **Basic auth:** dedicated read-only integration user; password stored encrypted.
- **OAuth:** register an OAuth app in ServiceNow (Application Registry); the
  add-on manages access/refresh tokens.

## Checkpointing

The add-on checkpoints on `timefield` (default `sys_updated_on`) and dedups on
`id_field` (default `sys_id`). Use `since_when` for an initial backfill window
and `filter_data` / `include` / `exclude` to scope columns and rows.

## Index Model

| Index | Purpose | Default |
| --- | --- | --- |
| Event index | ServiceNow table records | `snow` |

## Placement Guardrails

- Install on all search heads where ServiceNow knowledge management is required.
- Run each `snow://<table>` input on a single node (search tier or one heavy
  forwarder) to avoid duplicate ingestion.
- Not Universal-Forwarder or indexer scoped.
- Use a read-only ServiceNow integration user scoped to the collected tables.
- Store the password / OAuth secret only via the add-on account (encrypted);
  never in conf files or argv.

## Handoffs

- `splunk-app-install` installs the package from Splunkbase (`1928`).
- `splunk-itsi-config` consumes incident/change data for service and KPI
  modeling.

## Sources

- https://splunkbase.splunk.com/app/1928
- https://help.splunk.com/en/splunk-cloud-platform/get-data-in/splunk-supported-add-ons/servicenow

## Add-on package checks · December 2026

Use the reviewed pin for planning. The [December 18 archive inventory](../../docs/splunkbase-addon-archive-inventory-2026-12-18.json) describes the listing release. Confirm the installed build before using its inputs or views. Follow the [TA completion gate](../shared/ta_completion_gate.md) for ingest, dashboard visibility, macros and search results. Record the consuming workflow when no operational dashboard ships.

Check the [release differences](../../docs/addon-version-drift-review-2026-12-19.md) before migration. A static comparison does not qualify a new release.

### Splunk Add-on for ServiceNow (1928)

Reviewed pin `11.0.2` · Inspected listing `11.3.0` · `Splunk_TA_snow`

Input stanzas observed in defaults or specs, including internal tasks: `script`, `snow`.

Shipped views and panels, including setup screens: `configuration`, `dashboard`, `inputs`, `splunk_ta_snow_redirect`.

Compare a changed record by table and sys_id, then confirm the next poll advances the watermark without replaying unchanged rows.
