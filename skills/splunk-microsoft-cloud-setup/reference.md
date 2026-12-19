# Microsoft Cloud Add-ons Reference

Grounded in two real packages:

- `splunk_ta_o365` (Splunkbase `4055`, verified `6.1.0`)
- `Splunk_TA_microsoft-cloudservices` (Splunkbase `3110`, reviewed pin `6.3.1`;
  public release `6.3.5` inspected but not promoted to the reviewed pin)

Note the exact app folder names: the Office 365 add-on installs as the
lowercase `splunk_ta_o365`, and the Microsoft Cloud Services add-on installs as
`Splunk_TA_microsoft-cloudservices` (with a hyphen).

## Office 365 add-on (`splunk_ta_o365`)

Modular inputs: `splunk_ta_o365_management_activity`,
`splunk_ta_o365_service_status`, `splunk_ta_o365_service_message`,
`splunk_ta_o365_cloud_app_security`, `splunk_ta_o365_graph_api`,
`splunk_ta_o365_message_trace`, `splunk_ta_o365_microsoft_entra_id_metadata`.

Management Activity `content_type` values: `Audit.AzureActiveDirectory`,
`Audit.Exchange`, `Audit.SharePoint`, `Audit.General`, `DLP.All`.

Tenant config endpoint: `/servicesNS/nobody/splunk_ta_o365/splunk_ta_o365_tenants`
(`tenant_id`, `client_id`, `client_secret`, `endpoint` WorldWide/USGovGCCHigh,
or certificate auth via `cert_thumbprint` / `cert_private_key`).

Source types: `o365:management:activity`, `o365:metadata` (Entra ID metadata
input), `o365:graph:api`, `o365:graph:messagetrace`, `o365:service:status`,
`o365:service:message`, `o365:cas:api`.

## Microsoft Cloud Services add-on (`Splunk_TA_microsoft-cloudservices`)

Modular inputs: `mscs_storage_table`, `mscs_storage_blob`, `mscs_azure_resource`,
`mscs_azure_audit`, `mscs_azure_event_hub`, `mscs_azure_kql`, `mscs_azure_metrics`,
`mscs_azure_consumption`.

`mscs_azure_audit` fields: `account`, `subscription_id`, `start_time`,
`interval`, `index`. Source type `mscs:azure:audit`.

The inspected 6.3.5 package additionally exposes storage table/blob, Azure
resource, Event Hub, KQL, metrics, and consumption inputs. The renderer emits
disabled starter stanzas for each; enable only after reviewing the required
account, source, index, and cloud-resource values.

Input-specific sourcetypes are intentionally placeholders unless the package
defines a stable value: storage/blob/table, KQL, metrics, and consumption
outputs vary by selected data and use the add-on's props mappings (for example
`mscs:storage:blob:json`, `mscs:kql`, `mscs:metrics`, and the consumption
reservation/billing types). Event Hub uses the shipped `mscs:azure:eventhub`
value, and its checkpointing requires a separately configured storage account,
container, and the checkpoint-enabled flag.

Azure app account endpoint:
`/servicesNS/nobody/Splunk_TA_microsoft-cloudservices/splunk_ta_mscs_azureaccount`
(`tenant_id`, `client_id`, `client_secret`, `account_name`). Storage account
endpoint: `splunk_ta_mscs_storageaccount`.

## Index Model

| Index | Purpose | Default |
| --- | --- | --- |
| O365 index | Office 365 audit, Graph, service status | `o365` |
| Azure index | MSCS Azure/Entra audit | `azure` |

## CIM Coverage

| Source type | CIM data models |
| --- | --- |
| `o365:management:activity` (Audit.AzureActiveDirectory) | Authentication, Change |
| `o365:management:activity` (Audit.Exchange/SharePoint) | Change |
| `o365:metadata` (Entra metadata) | Identity / Inventory |
| `mscs:azure:audit` | Change |

## Entra / Azure AD Path Selection

- Modern audit + sign-in: prefer the Office 365 add-on Management Activity
  `Audit.AzureActiveDirectory` content type plus the Entra ID metadata Graph
  input.
- Azure subscription management events: use the MSCS `mscs_azure_audit` input.
- Pick one path per data set to avoid duplicate ingestion.

## Account Model (shared)

Both add-ons authenticate with an Entra ID app registration (service principal):

1. Azure portal > Entra ID > App registrations > New registration; record the
   tenant ID and application (client) ID.
2. Add a client secret (or certificate).
3. Grant API permissions:
   - Office 365 Management APIs: `ActivityFeed.Read`, `ActivityFeed.ReadDlp`.
   - Microsoft Graph (Entra metadata): `Directory.Read.All`, `AuditLog.Read.All`
     (application permissions, admin-consented).
4. Register the tenant/account in each add-on Configuration tab; secrets are
   stored encrypted in `storage/passwords`.

## Placement Guardrails

- Run on the search tier or a dedicated heavy forwarder; both add-ons need the
  full Splunk Python runtime and are not Universal-Forwarder safe.
- Store the client secret only via the add-on account, never in conf or argv.
- The package ships `health_overview`, `error_details`, `warning_details`, and
  `resource_utilization` views. These search `_internal` MSCS logs and must be
  checked for visibility and data after install; they are not equivalent to
  source-event ingest validation.

## Handoffs

- `splunk-app-install` installs each package from Splunkbase (`4055`, `3110`).
- `splunk-data-source-readiness-doctor` scores readiness with the
  `microsoft_o365_management_activity` and `microsoft_entra_id` source packs.
- `splunk-observability-azure-integration` covers Azure Monitor **metrics** into
  Splunk Observability Cloud (a different product surface).

## Sources

- https://splunkbase.splunk.com/app/4055
- https://splunkbase.splunk.com/app/3110
- https://help.splunk.com/en/splunk-cloud-platform/get-data-in/splunk-supported-add-ons/microsoft-office-365
- https://help.splunk.com/en/splunk-cloud-platform/get-data-in/splunk-supported-add-ons/microsoft-cloud-services

## Add-on package checks · December 2026

Use the reviewed pin for planning. The [December 18 archive inventory](../../docs/splunkbase-addon-archive-inventory-2026-12-18.json) describes the listing release. Confirm the installed build before using its inputs or views. Follow the [TA completion gate](../shared/ta_completion_gate.md) for ingest, dashboard visibility, macros and search results. Record the consuming workflow when no operational dashboard ships.

Check the [release differences](../../docs/addon-version-drift-review-2026-12-19.md) before migration. A static comparison does not qualify a new release.

### Splunk Add-on for Microsoft Cloud Services (3110)

Reviewed pin `6.3.1` · Inspected listing `6.3.5` · `Splunk_TA_microsoft-cloudservices`

Related workflow: [splunk-observability-azure-integration](../splunk-observability-azure-integration/SKILL.md).

Input stanzas observed in defaults or specs, including internal tasks: `mscs_azure_audit`, `mscs_azure_consumption`, `mscs_azure_event_hub`, `mscs_azure_kql`, `mscs_azure_metrics`, `mscs_azure_resource`, `mscs_storage_blob`, `mscs_storage_table`.

Shipped views and panels, including setup screens: `configuration`, `error_details`, `health_overview`, `inputs`, `resource_utilization`, `warning_details`.

Check each selected tenant and subscription. Confirm Event Hub consumer group ownership and checkpoint progress independently of storage and API feeds.

### Splunk Add-on for Microsoft Office 365 (4055)

Reviewed pin `6.1.0` · Inspected listing `6.1.2` · `splunk_ta_o365`

Input stanzas observed in defaults or specs, including internal tasks: `script`, `splunk_ta_o365_cloud_app_security`, `splunk_ta_o365_graph_api`, `splunk_ta_o365_management_activity`, `splunk_ta_o365_message_trace`, `splunk_ta_o365_microsoft_entra_id_metadata`, `splunk_ta_o365_service_message`, `splunk_ta_o365_service_status`.

Shipped views and panels, including setup screens: `configuration`, `inputs`.

Check each selected Microsoft 365 workload and tenant independently. Confirm consent and compare event IDs against the upstream feed.
