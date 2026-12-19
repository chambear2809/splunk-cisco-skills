# Cisco Catalyst TA — Input Reference

Complete catalog of all 29 modular input types, default arguments, and
recommended index mapping from the inspected TA `3.2.44` source contract.

## 4.0.80 Package Inventory (Upgrade Boundary)

The locally inspected `TA_cisco_catalyst` `4.0.80` archive (SHA-256
`06c564b7a4b0cd6dbdc191fadb19746f225b481d3ea856e3e3e7bf0a26705e41`) ships
44 disabled input stanzas. This is an inventory for upgrade qualification,
not an instruction to move the installer off its verified `3.2.44` pin.

The 4.x-only or newly surfaced handlers are:

```text
cisco_catalyst_dnac_sitehealth
cisco_catalyst_dnac_ap_positions
cisco_catalyst_dnac_interface_stats
cisco_catalyst_dnac_events
cisco_catalyst_sdwan_security_advisory
cisco_catalyst_sdwan_insecure_config
cisco_catalyst_sdwan_realtime
cisco_catalyst_sdwan_interface_mappings
cisco_catalyst_ise_endpoint_context
cisco_catalyst_ise_guest
cisco_catalyst_ise_vulnerability
cisco_catalyst_ise_threat
cisco_catalyst_ise_ers
cisco_catalyst_ise_monitoring
cisco_catalyst_ise_pxgrid
cisco_catalyst_ise_data_connect
```

The archive also packages `application_setup`, `add_input`,
`data_collection_health`, and `user_guide` views, and declares Splunk 9.4+
with Python 3.9/3.13. These 4.x handlers need account-field, sourcetype,
dashboard, and live Splunk 10.6 validation before they can be enabled by the
setup scripts. Do not infer their REST contract from the 3.2.44 forms.

> Note: The "Default Interval" columns below reflect the TA package's shipped
> per-input defaults. `setup.sh` preserves these defaults for every
> parameter-complete dedicated input it creates.

## SCAN Canonicalization Boundary

SCAN `2026_11_08_0352` again lists legacy aliases alongside the current
`cisco:dnac:*`, `cisco:ise:*` and `cisco:sdwan:*` families. See the
[reconciliation](#2026-12-15-scan-sourcetype-reconciliation) for the exact
names. Check the indexed output before choosing a completion search.

The repo-inspected Catalyst TA `3.2.44` still contains compatibility parser
stanzas for several old inputs and normalizes them to canonical outputs such as
`cisco:ise:syslog`, `cisco:sdwan:system:logs`, and
`cisco:sdwan:sgacl:logs`. Treat those old names as parser compatibility, not as
current dashboard or completion-search contracts.

The August 1 catalog adds the already package-backed
`cisco:sdwan:custom:*`, `cisco:sdwan:syslog`, and
`cisco:cybervision:custom:*` families. Treat the custom wildcards as the
families produced by their bounded REST inputs, not as literal sourcetypes to
assign to events. Text syslog completion remains source constrained and must
confirm `cisco:sdwan:syslog` or the more specific routed SD-WAN types.

## Catalyst Center (DNAC) Inputs

Input type prefix: `cisco_catalyst_dnac_`

| Input Stanza | Sourcetype | Default Interval | Index |
|---|---|---|---|
| `cisco_catalyst_center_reports://<name>` | `cisco:catalyst:center:*:report` | 3600s | `catalyst` |
| `cisco_catalyst_dnac_api://<name>` | `cisco:dnac:custom:*` | 3600s | `catalyst` |
| `cisco_catalyst_dnac_application_traffic://<name>` | `cisco:dnac:application:traffic` | 900s | `catalyst` |
| `cisco_catalyst_dnac_audit_logs://<name>` | `cisco:dnac:audit:logs` | 300s | `catalyst` |
| `cisco_catalyst_dnac_client://<name>` | `cisco:dnac:client` | 3600s | `catalyst` |
| `cisco_catalyst_dnac_clienthealth://<name>` | `cisco:dnac:clienthealth` | 300s | `catalyst` |
| `cisco_catalyst_dnac_compliance://<name>` | `cisco:dnac:compliance` | 900s | `catalyst` |
| `cisco_catalyst_dnac_devicehealth://<name>` | `cisco:dnac:devicehealth` | 300s | `catalyst` |
| `cisco_catalyst_dnac_issue://<name>` | `cisco:dnac:issue` | 300s | `catalyst` |
| `cisco_catalyst_dnac_networkhealth://<name>` | `cisco:dnac:networkhealth` | 300s | `catalyst` |
| `cisco_catalyst_dnac_securityadvisory://<name>` | `cisco:dnac:securityadvisory` | 3600s | `catalyst` |
| `cisco_catalyst_dnac_site_topology://<name>` | `cisco:dnac:site:topology` | 3600s | `catalyst` |
| `cisco_catalyst_dnac_swim://<name>` | `cisco:dnac:swim` | 3600s | `catalyst` |

### Catalyst Center Input Fields

| Field | Description |
|---|---|
| `cisco_dna_center_account` | Account name (stanza from ta_cisco_catalyst_account.conf) |
| `index` | Target index |
| `interval` | Collection interval in seconds |
| `logging_level` | INFO, DEBUG, WARNING, ERROR |

### Catalyst Center Account Fields

| Field | Description |
|---|---|
| `cisco_dna_center_host` | Catalyst Center URL (e.g., `https://10.100.0.60`) |
| `username` | Username |
| `password` | Password (encrypted by REST handler) |
| `verify_ssl` | Validate this account's remote TLS certificate (`true` by default) |
| `use_ca_cert` | Use custom CA certificate (`true`/`false`) |
| `custom_certificate` | CA certificate content |

## ISE Inputs

Input type prefix: `cisco_catalyst_ise_`

| Input Stanza | Data Types / Sourcetype | Default Interval | Index |
|---|---|---|---|
| `cisco_catalyst_ise_administrative_input://<name>` | `security_group_tags,authz_policy_hit,ise_tacacs_rule_hit` | 3600s | `ise` |
| `cisco_catalyst_ise_analytics_reports://<name>` | `cisco:ise:analytics*` | 3600s | `ise` |
| `cisco_catalyst_ise_api://<name>` | `cisco:ise:custom:*` or canonical dedicated source types | 3600s | `ise` |

### ISE Input Fields

| Field | Description |
|---|---|
| `ise_account` | Account name (stanza from ta_cisco_catalyst_ise_account.conf) |
| `data_type` | Comma-separated: `security_group_tags`, `authz_policy_hit`, `ise_tacacs_rule_hit` |
| `index` | Target index |
| `interval` | Collection interval in seconds |
| `logging_level` | INFO, DEBUG, WARNING, ERROR |

### ISE Account Fields

| Field | Description |
|---|---|
| `hostname` | ISE host URL (e.g., `https://10.100.0.10/admin/login.jsp`) |
| `username` | Username |
| `password` | Password (encrypted by REST handler) |
| `verify_ssl` | Validate this account's remote TLS certificate (`true` by default) |
| `use_ca_cert` | Use custom CA certificate |
| `custom_certificate` | CA certificate content |
| `enable_proxy` | Enable proxy (`true`/`false`) |
| `proxy_type` | Proxy protocol |
| `proxy_url` | Proxy host |
| `proxy_port` | Proxy port |
| `proxy_username` | Proxy username |
| `proxy_password` | Proxy password |

## SD-WAN Text-Syslog Contract

Text syslog, vManage API polling, and NetFlow/IPFIX are separate collection
paths. The TA does not open UDP sockets from Python; it configures supported
Splunk inputs or monitors files written by a system relay.

| Producer | Cisco-side behavior | Splunk collection |
|---|---|---|
| Ordinary IOS-XE system logger | Remote TCP, UDP, or TLS transport and port are configurable | SC4S/HEC or TA-managed relay/direct listener with ingress `cisco:firewall:logs` |
| Traditional ZBFW text logger | Emits supported `%FW-*` messages when policy logging is enabled; rate-limited under load | Same text-syslog ingress, then named `cisco:sdwan:*` outputs |
| UTD external syslog | Separate UTD producer for IPS/IDS, URL filtering, AMP/file, and TLS-decryption events; affected releases/templates expose no alternate transport or port | Receiver must accept UDP 514; matching events become `cisco:sdwan:utd:logs` |
| HSL / Unified Logging through FNF | Edge devices export NetFlow v9/IPFIX records directly to a collector | Splunk Stream plus the Cisco Catalyst Enhanced NetFlow Add-on; not the TA text-syslog listener |

For a one-socket text-syslog design that includes UTD, use UDP 514. Standard
IOS-XE and ZBFW text syslog may use another supported port, but changing that
port does not move the separate UTD feed. HSL is preferred for production
ZBFW pass/drop/inspect coverage when text-syslog rate limiting matters. HSL
does not disable ordinary system or UTD syslog, and equivalent `%FW-*`
duplicates must not be assumed for each HSL record.

`cisco:sdwan:utd:logs` is the UTD external text-event sourcetype.
`cisco:sdwan:utdhealth` is a separate vManage REST/API health snapshot; it does
not prove that IPS, URL filtering, AMP/file, or TLS-decryption events are being
exported through syslog.

The SD-WAN Syslog UI documents four collection designs:

1. External SC4S receives the edge text-syslog feed and sends HEC events with
   ingress sourcetype `cisco:firewall:logs`.
2. A local `rsyslog` or `syslog-ng` service owns UDP 514 and writes raw files
   that Splunk monitors. This is the TA-managed production default.
3. A Linux administrator redirects UDP 514 to an unprivileged Splunk UDP port.
4. Splunk listens directly only when the preflight proves UDP 514 permission
   and availability; this is intended for small deployments.

The TA never runs `sudo`, changes `/etc`, restarts a service, or modifies a
firewall. Splunk Cloud requires a customer-managed collection tier such as
SC4S or a Heavy Forwarder; it cannot host the local privileged listener.

### SD-WAN index-time sourcetype routing

The add-on must be present on the first full parsing tier. Rewrites apply only
to newly indexed events.

| Ingress or signal | Final searchable sourcetype |
|---|---|
| Dedicated SD-WAN listener/HEC metadata | `cisco:firewall:logs` (ingress contract) |
| Generic IOS-XE `%FAC-SEV-MNEM:` | `cisco:sdwan:syslog` with `event_id`, `facility`, `severity_id`, and `mnemonic` |
| Unmatched SD-WAN text | `cisco:sdwan:system:logs` |
| `%FW-6-SESS_AUDIT_TRAIL_START` | `cisco:sdwan:session:audit:trail:start` |
| `%FW-6-SESS_AUDIT_TRAIL` | `cisco:sdwan:session:audit:trail` |
| `%FW-6-PASS_PKT` / `%FW-6-DROP_PKT` | `cisco:sdwan:pass:pkt` / `cisco:sdwan:drop:pkt` |
| `%FW-6-LOG_SUMMARY` | `cisco:sdwan:log:summary` |
| UTD `[**]` sections and flow arrow | `cisco:sdwan:utd:logs` |
| SGACL / ACL signals | `cisco:sdwan:sgacl:logs` / `cisco:sdwan:acl:logs` |

`cisco:catalyst:syslog` remains a compatibility ingress for older mixed ISE
and IOS/SD-WAN deployments; do not use it for new dedicated SD-WAN receivers.
SC4S defaults such as `cisco:viptela`, `cisco:ios`, or generic `syslog` must be
overridden only for the isolated SD-WAN sender population so the events enter
the `cisco:firewall:logs` split chain.
| `pxgrid_host` | pxGrid host URL |
| `pxgrid_client_username` | pxGrid client username |
| `pxgrid_cert_auth` | pxGrid certificate auth (`true`/`false`) |
| `client_cert` | Client certificate |
| `client_key` | Client secret key |

## SD-WAN Inputs

Input type prefix: `cisco_catalyst_sdwan_`

| Input Stanza | Health Type | Default Interval | Index |
|---|---|---|---|
| `cisco_catalyst_sdwan_api://<name>` | `cisco:sdwan:custom:*` | 3600s | `sdwan` |
| `cisco_catalyst_sdwan_audit_logs://<name>` | `cisco:sdwan:audit:logs` | 300s | `sdwan` |
| `cisco_catalyst_sdwan_energy_stats://<name>` | `cisco:sdwan:energy:stats` | 300s | `sdwan` |
| `cisco_catalyst_sdwan_health://<name>` | `utd_health,link_health,sse_tunnel_health` | 900s | `sdwan` |
| `cisco_catalyst_sdwan_site_and_tunnel_health://<name>` | `site_health,tunnel_health,sse_tunnels` | 3600s | `sdwan` |

### SD-WAN Input Fields

| Field | Description |
|---|---|
| `sdwan_account` | Account name (stanza from ta_cisco_catalyst_sdwan_account.conf) |
| `health_type` | Health data type to collect |
| `index` | Target index |
| `interval` | Collection interval in seconds |
| `logging_level` | INFO, DEBUG, WARNING, ERROR |

All five SD-WAN API input forms allow `interval` changes during edit. Values
below the form's recommended interval require explicit confirmation.

The `cisco_catalyst_sdwan_api` **API Endpoint Collection** input also uses:

| Field | Description |
|---|---|
| `endpoint_path` | Cataloged read-only vManage `/dataservice/*` GET endpoint |
| `device_scope` | `single`, `selected`, or `all` for endpoints requiring `deviceId` |
| `device_ids` | Selected WAN Edge system IPs; omitted for `all` scope |
| `query_params` | Additional non-device query parameters |

Device-scoped events are enriched with `target_device_id`. A focused BFD
example uses one stanza per endpoint:

| Endpoint | Sourcetype | Purpose |
|---|---|---|
| `/dataservice/device/bfd/summary` | `cisco:sdwan:custom:device_bfd_summary` | Per-device summary |
| `/dataservice/device/bfd/synced/sessions` | `cisco:sdwan:custom:device_bfd_synced_sessions` | Current synchronized sessions |
| `/dataservice/device/bfd/history` | `cisco:sdwan:custom:device_bfd_history` | Session history |

These are structured REST snapshots, not arbitrary CLI execution. Do not add
every `/dataservice/device/bfd/*` endpoint unless a distinct data requirement
justifies the additional controller load and overlapping records.

### SD-WAN Account Fields

| Field | Description |
|---|---|
| `hostname` | SD-WAN portal URL |
| `username` | Username |
| `password` | Password (encrypted by REST handler) |
| `verify_ssl` | Validate this account's remote TLS certificate (`true` by default) |
| `use_ca_cert` | Use custom CA certificate |
| `custom_certificate` | CA certificate content |
| `enable_proxy` | Enable proxy |
| `proxy_type` | Proxy protocol |
| `proxy_url` | Proxy host |
| `proxy_port` | Proxy port |
| `proxy_username` | Proxy username |
| `proxy_password` | Proxy password |

## Cisco IOS-XE CLI Input (Beta)

Input type: `cisco_catalyst_cli_command`

This bounded direct-device collector fills validated API gaps; it is not a
generic SSH automation framework. One account represents one IOS-XE device and
one input polls one backend-allowlisted command. The collector uses a
non-interactive SSH exec session, pins the device's SHA-256 host key, and does
not issue `enable`. The login must already return the full command output.

| Command ID | Command | Default / recommended interval | Sourcetype |
|---|---|---|---|
| `dspfarm_profile` | `show dspfarm profile` | 900s | `cisco:iosxe:cli:dspfarm:profile` |
| `sdwan_bfd_sessions` | `show sdwan bfd sessions` | 300s | `cisco:iosxe:cli:sdwan:bfd:sessions` |
| `sdwan_bfd_history` | `show sdwan bfd history` | 900s | `cisco:iosxe:cli:sdwan:bfd:history` |
| `version` | `show version` | 3600s | `cisco:iosxe:cli:version` |
| `inventory` | `show inventory` | 3600s | `cisco:iosxe:cli:inventory` |

For SD-WAN BFD, prefer `cisco_catalyst_sdwan_api` structured collection unless
raw device output is explicitly required. Free-form commands, pipes,
redirects, configuration mode, shell execution, controller-wide discovery,
and interactive privilege escalation are not supported. Adding a command
requires a reviewed TA code change and a new build.

### IOS-XE CLI Account Fields

| Field | Description |
|---|---|
| `host` | Bare device hostname or IP address; no scheme or path |
| `port` | SSH port, default `22` |
| `username` | Dedicated least-privilege device user |
| `password` | Encrypted by the TA account REST handler |
| `host_key_fingerprint` | Verified SHA-256 pin in `SHA256:<base64>` format |

Each JSON event includes `device`, `command_id`, `command`, `category`,
`exit_status`, and raw multiline `output`. The execution timeout is 90 seconds
and combined output is limited to 1 MiB. Validate platform/release output shape
and privilege behavior before production use.

## Cyber Vision Inputs

Input type prefix: `cisco_catalyst_cybervision_`

| Input Stanza | Sourcetype | Default Interval | Index |
|---|---|---|---|
| `cisco_catalyst_cybervision_activities://<name>` | `cisco:cybervision:activities` | 300s | `cybervision` |
| `cisco_catalyst_cybervision_api://<name>` | `cisco:cybervision:custom:*` | 3600s | `cybervision` |
| `cisco_catalyst_cybervision_components://<name>` | `cisco:cybervision:components` | 900s | `cybervision` |
| `cisco_catalyst_cybervision_devices://<name>` | `cisco:cybervision:devices` | 900s | `cybervision` |
| `cisco_catalyst_cybervision_events://<name>` | `cisco:cybervision:events` | 300s | `cybervision` |
| `cisco_catalyst_cybervision_flows://<name>` | `cisco:cybervision:flows` | 300s | `cybervision` |
| `cisco_catalyst_cybervision_vulnerabilities://<name>` | `cisco:cybervision:vulnerabilities` | 900s | `cybervision` |

### Cyber Vision Input Fields

| Field | Description |
|---|---|
| `cyber_vision_account` | Account name |
| `start_date` | Collection start date |
| `page_size` | API page size (default: 100) |
| `index` | Target index |
| `interval` | Collection interval in seconds; editable on all seven API input forms |
| `logging_level` | INFO, DEBUG, WARNING, ERROR |

### Cyber Vision Account Fields

| Field | Description |
|---|---|
| `ip_address` | Cyber Vision portal URL (e.g., `https://192.168.1.100`) |
| `api_token` | API token (not username/password) |
| `verify_ssl` | Validate this account's remote TLS certificate (`true` by default) |
| `use_ca_cert` | Use custom CA certificate |
| `custom_certificate` | CA certificate content |
| `enable_proxy` | Enable proxy |
| `proxy_type` | Proxy protocol |
| `proxy_url` | Proxy host |
| `proxy_port` | Proxy port |
| `proxy_username` | Proxy username |
| `proxy_password` | Proxy password |

## Index Sizing Guidelines

| Index | Recommended Max Size | Retention | Notes |
|---|---|---|---|
| `catalyst` | 512 GB | 90 days | Catalyst Center health, compliance, advisories |
| `ise` | 512 GB | 90 days | Authentication, admin logs, SGT mappings |
| `sdwan` | 512 GB | 90 days | WAN API data and text syslog; size high-volume NetFlow/HSL separately |
| `cybervision` | 512 GB | 90 days | OT activities, flows, vulnerabilities (high frequency) |

## Global Settings

Configured in `local/ta_cisco_catalyst_settings.conf`:

| Setting | Default | Description |
|---|---|---|
| `loglevel` | `INFO` | Logging level |
| `verify_ssl` | `True` | SSL certificate verification |
| `ca_certs_path` | (empty) | Custom CA bundle path |
| `splunk_mgmt_env_type` | `local_instance` | Splunk management environment |
| `splunk_mgmt_host` | `localhost` | Splunk management host |
| `splunk_mgmt_port` | `8089` | Splunk management port |

## Completion Validation

`validate.sh --completion` (alias `--strict`) exits nonzero when no Catalyst
product account, enabled TA input or recent external SD-WAN syslog evidence,
recent canonical event evidence, required index, or usable TA Data Collection
Health dashboard is available. Dashboard usability requires both a visible view
and recent `poll-complete` events from its collection-health search. The check
also reports SD-WAN text-syslog receiver/event readiness and includes IOS-XE CLI
accounts, inputs, internal poll status, and `cisco:iosxe:cli:*` event evidence.
The optional Cisco Enterprise Networking companion app is macro-validated only
when installed. The no-flag form remains diagnostic.

## Sourcetypes

| Sourcetype | Product | Content |
|---|---|---|
| `cisco:dnac:issue` | Catalyst Center | Network issues and assurance |
| `cisco:dnac:clienthealth` | Catalyst Center | Client health scores |
| `cisco:dnac:devicehealth` | Catalyst Center | Device health scores |
| `cisco:dnac:compliance` | Catalyst Center | Device compliance status |
| `cisco:dnac:networkhealth` | Catalyst Center | Network health summary |
| `cisco:dnac:securityadvisory` | Catalyst Center | PSIRTs and advisories |
| `cisco:dnac:swim` | Catalyst Center | Software image inventory and compliance |
| `cisco:dnac:application:traffic` | Catalyst Center | Application visibility traffic statistics |
| `cisco:dnac:client` | Catalyst Center | Client details |
| `cisco:dnac:audit:logs` | Catalyst Center | Audit trail |
| `cisco:dnac:site:topology` | Catalyst Center | Site hierarchy |
| `cisco:dnac:custom:*` | Catalyst Center | Allow-listed generic endpoint data |
| `cisco:catalyst:center:*:report` | Catalyst Center | Scheduled report data |
| `cisco:ise:*` | ISE | Administrative, analytics-report, and generic API data |
| `cisco:sdwan:*` | SD-WAN | Health, tunnels, audit, energy, and generic API data |
| `cisco:sdwan:custom:device_bfd_summary` | SD-WAN | Per-device BFD summary from API Endpoint Collection |
| `cisco:sdwan:custom:device_bfd_synced_sessions` | SD-WAN | Current synchronized per-device BFD sessions |
| `cisco:sdwan:custom:device_bfd_history` | SD-WAN | Per-device BFD session history |
| `cisco:firewall:logs` | SD-WAN | Required ingress sourcetype for dedicated text-syslog splitting; normally rewritten at index time |
| `cisco:sdwan:utd:logs` | SD-WAN | UTD IPS/IDS, URL filtering, AMP/file, and TLS-decryption text events |
| `cisco:sdwan:syslog` | SD-WAN | Stable generic IOS-XE `%FAC-SEV-MNEM:` operational syslog |
| `cisco:sdwan:system:logs` | SD-WAN | Unmatched SD-WAN text-syslog fallback |
| `cisco:iosxe:cli:*` | IOS-XE CLI (Beta) | Cataloged direct-device command snapshots |
| `cisco:cybervision:activities` | Cyber Vision | OT activities |
| `cisco:cybervision:components` | Cyber Vision | OT components |
| `cisco:cybervision:devices` | Cyber Vision | OT devices |
| `cisco:cybervision:events` | Cyber Vision | OT events |
| `cisco:cybervision:flows` | Cyber Vision | OT network flows |
| `cisco:cybervision:vulnerabilities` | Cyber Vision | OT vulnerabilities |

ISE and SD-WAN sourcetypes vary by data type and are prefixed `cisco:ise*` and
`cisco:sdwan*` respectively. Completion and dashboard searches use those
canonical families. SCAN again lists raw aliases including
`cisco:ise`, `cisco:sdwan:sytem:logs` and `cisco:sgacl:logs`. The installed
TA can normalize them. Check the [observed output](reference.md#2026-12-15-scan-sourcetype-reconciliation)
before changing completion searches.

## 2026-12-15 SCAN Sourcetype Reconciliation

The drift report is a discovery catalog, not proof that the pinned `3.2.44`
package emits every exact string below. Treat the following exact tokens as
discovery-only unless the installed package's `props.conf`, input handler, or a
live event proves otherwise. Do not create synthetic events just to satisfy a
catalog entry.

| Product/path | Added sourcetypes (verbatim) | Operator guidance and support status |
|---|---|---|
| Access points, ASR, Catalyst switches, CRS, ISR, and WLC | `cisco:catalyst:syslog` | **Reviewed pin support as compatibility ingress.** Collect device text syslog through SC4S/HEC, a relay, or a permitted listener; preserve this ingress only for older mixed populations. Validate `index=<target> sourcetype="cisco:catalyst:syslog"` and then confirm downstream routing. Do not claim API coverage from this token. |
| Catalyst Center | `cisco:catalyst:client`, `cisco:catalyst:clienthealth`, `cisco:catalyst:compliance`, `cisco:catalyst:devicehealth`, `cisco:catalyst:issue`, `cisco:catalyst:networkhealth`, `cisco:catalyst:securityadvisory` | **Discovery-only exact aliases.** The reviewed pin's operator contract is the `cisco:dnac:*` family in the Catalyst Center table above. Search both families while inventorying an upgraded package, but configure the documented DNAC inputs and confirm the actual emitted sourcetype before dashboard wiring. |
| Catalyst Center | `cisco:dnac:ap:position`, `cisco:dnac:application:inventory`, `cisco:dnac:compliance:report`, `cisco:dnac:custom`, `cisco:dnac:event`, `cisco:dnac:inventory:report`, `cisco:dnac:report`, `cisco:dnac:sitehealth` | **Discovery-only exact tokens for this pin.** `cisco:dnac:custom` is intentionally not interchangeable with the reviewed wildcard `cisco:dnac:custom:*`. Use the catalog token only after package inspection or observed events. For API/report inputs, validate event count, `_time`, `host`, and JSON fields; then check the shipped Data Collection Health view and any companion dashboard macro. |
| Catalyst SD-WAN | `cisco:firewall:logs`, `cisco:sdwan:access:logs`, `cisco:sdwan:custom`, `cisco:sdwan:firewall:logs`, `cisco:sdwan:insecureconfig`, `cisco:sdwan:realtime`, `cisco:sdwan:securityadvisory`, `cisco:sdwan:sytem:logs`, `cisco:sgacl:logs` | `cisco:firewall:logs` is **reviewed pin support as the text-syslog/SC4S ingress contract**; validate receiver metadata before index-time routing. The remaining exact strings are **discovery-only** for the pin. Preserve the catalog spelling `cisco:sdwan:sytem:logs` when searching drift, but the reviewed canonical spelling is `cisco:sdwan:system:logs`; never silently rename an observed event. API health/audit/energy inputs are separate from syslog. |
| Cyber Vision | `cisco:cybervision:custom` | **Discovery-only exact alias.** The reviewed API input emits the bounded family `cisco:cybervision:custom:*`; configure that input, keep the API token file-backed, and validate recent events plus the Cyber Vision dashboard/readiness search. Do not assign the unqualified token to new events without package/event evidence. |
| ISE | `cisco:ise`, `cisco:ise:custom`, `cisco:ise:dataconnect`, `cisco:ise:endpoint_context`, `cisco:ise:ers`, `cisco:ise:guest`, `cisco:ise:monitoring`, `cisco:ise:policy`, `cisco:ise:pxgrid`, `cisco:ise:threat`, `cisco:ise:vulnerability` | **Discovery-only exact tokens.** The reviewed pin supports the documented ISE API/analytics paths and `cisco:ise:custom:*`; `cisco:ise` and `cisco:ise:custom` are not completion contracts. For ERS, pxGrid, Data Connect, guest, policy, threat, and vulnerability data, verify the specific enabled input, account scope, and observed sourcetype. For syslog, validate receiver transport and use `cisco:catalyst:syslog` compatibility ingress where applicable. |

### Safe validation and dashboard gate

Replace `<target_index>` with the approved index. Check recent discovery terms:

```spl
| tstats count as events max(_time) as last_event where index=<target_index> earliest=-24h sourcetype IN ("cisco:catalyst:syslog","cisco:catalyst:client","cisco:catalyst:clienthealth","cisco:catalyst:compliance","cisco:catalyst:devicehealth","cisco:catalyst:issue","cisco:catalyst:networkhealth","cisco:catalyst:securityadvisory","cisco:dnac:ap:position","cisco:dnac:application:inventory","cisco:dnac:compliance:report","cisco:dnac:custom","cisco:dnac:event","cisco:dnac:inventory:report","cisco:dnac:report","cisco:dnac:sitehealth","cisco:firewall:logs","cisco:sdwan:access:logs","cisco:sdwan:custom","cisco:sdwan:firewall:logs","cisco:sdwan:insecureconfig","cisco:sdwan:realtime","cisco:sdwan:securityadvisory","cisco:sdwan:sytem:logs","cisco:sgacl:logs","cisco:cybervision:custom","cisco:ise","cisco:ise:custom","cisco:ise:dataconnect","cisco:ise:endpoint_context","cisco:ise:ers","cisco:ise:guest","cisco:ise:monitoring","cisco:ise:policy","cisco:ise:pxgrid","cisco:ise:threat","cisco:ise:vulnerability") by index sourcetype
| eval last_event=strftime(last_event, "%Y-%m-%d %H:%M:%S %Z")
| sort index sourcetype
```

Then run `validate.sh --completion`: require recent events from the enabled
account/input, usable Data Collection Health, and visible package-shipped
dashboard results with the correct index macro. A catalog hit alone is not
ingest or dashboard evidence; record absent exact tokens as discovery-only.

## Add-on package checks · December 2026

Use the reviewed pin for planning. The [December 18 archive inventory](../../docs/splunkbase-addon-archive-inventory-2026-12-18.json) describes the listing release. Confirm the installed build before using its inputs or views. Follow the [TA completion gate](../shared/ta_completion_gate.md) for ingest, dashboard visibility, macros and search results. Record the consuming workflow when no operational dashboard ships.

Check the [release differences](../../docs/addon-version-drift-review-2026-12-19.md) before migration. A static comparison does not qualify a new release.

### Cisco Enterprise Networking Add-on for Splunk (7538)

Reviewed pin `3.2.44` · Inspected listing `4.0.80` · `TA_cisco_catalyst`

Related workflow: [cisco-enterprise-networking-setup](../cisco-enterprise-networking-setup/SKILL.md).

Input stanzas observed in defaults or specs, including internal tasks: `cisco_catalyst_center_reports`, `cisco_catalyst_cybervision_activities`, `cisco_catalyst_cybervision_api`, `cisco_catalyst_cybervision_components`, `cisco_catalyst_cybervision_devices`, `cisco_catalyst_cybervision_events`, `cisco_catalyst_cybervision_flows`, `cisco_catalyst_cybervision_vulnerabilities`, `cisco_catalyst_dnac_ap_positions`, `cisco_catalyst_dnac_api`, `cisco_catalyst_dnac_application_traffic`, `cisco_catalyst_dnac_audit_logs`, `cisco_catalyst_dnac_client`, `cisco_catalyst_dnac_clienthealth`, `cisco_catalyst_dnac_compliance`, `cisco_catalyst_dnac_devicehealth`, `cisco_catalyst_dnac_events`, `cisco_catalyst_dnac_interface_stats`, `cisco_catalyst_dnac_issue`, `cisco_catalyst_dnac_networkhealth`, `cisco_catalyst_dnac_securityadvisory`, `cisco_catalyst_dnac_site_topology`, `cisco_catalyst_dnac_sitehealth`, `cisco_catalyst_dnac_swim`, `cisco_catalyst_ise_administrative_input`, `cisco_catalyst_ise_analytics_reports`, `cisco_catalyst_ise_api`, `cisco_catalyst_ise_data_connect`, `cisco_catalyst_ise_endpoint_context`, `cisco_catalyst_ise_ers`, `cisco_catalyst_ise_guest`, `cisco_catalyst_ise_monitoring`, `cisco_catalyst_ise_pxgrid`, `cisco_catalyst_ise_threat`, `cisco_catalyst_ise_vulnerability`, `cisco_catalyst_sdwan_api`, `cisco_catalyst_sdwan_audit_logs`, `cisco_catalyst_sdwan_energy_stats`, `cisco_catalyst_sdwan_health`, `cisco_catalyst_sdwan_insecure_config`, `cisco_catalyst_sdwan_interface_mappings`, `cisco_catalyst_sdwan_realtime`, `cisco_catalyst_sdwan_security_advisory`, `cisco_catalyst_sdwan_site_and_tunnel_health`.

Shipped views and panels, including setup screens: `add_input`, `application_setup`, `data_collection_health`, `user_guide`.

Verify the selected controller and product inputs against the exact installed release. Check collection health and downstream dashboard indexes separately.

## Cisco ISE parser alternative

The [ISE add-on](../../docs/splunkbase-alternate-handoffs-2026-12-19.md)
1915 version 5.0.1 ships parsing knowledge and `cisco_ise_dashboard` without
collection inputs. Verify syslog transport separately. Check representative
authentication outcomes and identity fields, align `Cisco_ISE_Index` with the
actual index and test the dashboard. Avoid overlapping parsing rules with
the Enterprise Networking add-on.
