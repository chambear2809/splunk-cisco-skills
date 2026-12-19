# Cisco Meraki TA — Input Reference

Complete catalog of all data inputs, account fields, and recommended index mapping.

## Organization Account Fields

Configured in `splunk_ta_cisco_meraki_organization.conf`:

| Field | Required | Encrypted | Description |
|-------|----------|-----------|-------------|
| `organization_api_key` | Yes | Yes | Meraki Dashboard API key |
| `organization_id` | Yes | No | Meraki organization ID (numeric) |
| `region` | Yes | No | `global`, `india`, `canada`, `china`, `fedramp` |
| `base_url` | Yes | No | API base URL (auto-set from region) |
| `max_api_calls_per_second` | No | No | 1–10 (default 5) |
| `auth_type` | No | No | `basic` (API key) or `oauth` |
| `automatic_input_creation` | No | No | `1` to auto-create all inputs |
| `automatic_input_creation_index` | No | No | Index for auto-created inputs |

### Region to Base URL Mapping

| Region | Base URL |
|--------|----------|
| `global` | `https://api.meraki.com` |
| `india` | `https://api.meraki.in` |
| `canada` | `https://api.meraki.ca` |
| `china` | `https://api.meraki.cn` |
| `fedramp` | `https://api.gov-meraki.com` |

### OAuth Fields (when auth_type=oauth)

| Field | Encrypted | Description |
|-------|-----------|-------------|
| `client_id` | No | OAuth client ID |
| `client_secret` | Yes | OAuth client secret |
| `domain` | No | OAuth domain |
| `endpoint` | No | OAuth endpoint (default `as.meraki.com`) |
| `scope` | No | OAuth scopes |
| `redirect_url` | No | OAuth redirect URL |
| `access_token` | Yes | OAuth access token |
| `refresh_token` | Yes | OAuth refresh token |

## Core Inputs (7)

| Input Stanza | Sourcetype | Default Interval | Description |
|---|---|---|---|
| `cisco_meraki_accesspoints://<name>` | `meraki:accesspoints` | 86400s | Access point data |
| `cisco_meraki_airmarshal://<name>` | `meraki:airmarshal` | 86400s | Air Marshal wireless IDS |
| `cisco_meraki_audit://<name>` | `meraki:audit` | 86400s | Configuration audit log |
| `cisco_meraki_cameras://<name>` | `meraki:cameras` | 86400s | Camera data |
| `cisco_meraki_organizationsecurity://<name>` | `meraki:organizationsecurity` | 360s | Organization security events |
| `cisco_meraki_securityappliances://<name>` | `meraki:securityappliances` | 360s | MX appliance data |
| `cisco_meraki_switches://<name>` | `meraki:switches` | 86400s | Switch data |

## Device Inputs (7)

| Input Stanza | Sourcetype | Default Interval | Description |
|---|---|---|---|
| `cisco_meraki_devices://<name>` | `meraki:devices` | 86400s | Device inventory |
| `cisco_meraki_devices_availabilities://<name>` | `meraki:devicesavailabilities` | 86400s | Device availability snapshot |
| `cisco_meraki_device_availabilities_change_history://<name>` | `meraki:devicesavailabilitieschangehistory` | 3600s | Availability history |
| `cisco_meraki_device_uplink_addresses_by_device://<name>` | `meraki:devicesuplinksaddressesbydevice` | 86400s | Uplink addresses |
| `cisco_meraki_devices_uplinks_loss_and_latency://<name>` | `meraki:devicesuplinkslossandlatency` | 86400s | Uplink loss and latency |
| `cisco_meraki_power_modules_statuses_by_device://<name>` | `meraki:powermodulesstatusesbydevice` | 3600s | Power module status |
| `cisco_meraki_firmware_upgrades://<name>` | `meraki:firmwareupgrades` | 86400s | Firmware upgrades |

## Wireless Inputs (6)

| Input Stanza | Sourcetype | Default Interval | Description |
|---|---|---|---|
| `cisco_meraki_wireless_devices_ethernet_statuses://<name>` | `meraki:wirelessdevicesethernetstatuses` | 86400s | Wireless ethernet status |
| `cisco_meraki_wireless_packet_loss_by_device://<name>` | `meraki:wirelessdevicespacketlossbydevice` | 86400s | Packet loss per device |
| `cisco_meraki_wireless_controller_availabilities_change_history://<name>` | `meraki:wirelesscontrolleravailabilitieschangehistory` | 86400s | Controller availability |
| `cisco_meraki_wireless_controller_devices_interfaces_usage_history_by_interval://<name>` | `meraki:wirelesscontrollerdevicesinterfacesusagehistorybyinterval` | 86400s | Interface usage |
| `cisco_meraki_wireless_controller_devices_interfaces_packets_overview_by_device://<name>` | `meraki:wirelesscontrollerdevicesinterfacespacketoverviewbydevice` | 86400s | Interface packets |
| `cisco_meraki_wireless_devices_wireless_controllers_by_device://<name>` | `meraki:wirelessdeviceswirelesscontrollersbydevice` | 86400s | Device-controller mapping |

## Summary Inputs (5)

| Input Stanza | Sourcetype | Default Interval | Description |
|---|---|---|---|
| `cisco_meraki_summary_appliances_top_by_utilization://<name>` | `meraki:summarytopappliancesbyutilization` | 86400s | Top appliances by utilization |
| `cisco_meraki_summary_switch_power_history://<name>` | `meraki:summaryswitchpowerhistory` | 86400s | Switch power history |
| `cisco_meraki_summary_top_clients_by_usage://<name>` | `meraki:summarytopclientsbyusage` | 86400s | Top clients by usage |
| `cisco_meraki_summary_top_devices_by_usage://<name>` | `meraki:summarytopdevicesbyusage` | 86400s | Top devices by usage |
| `cisco_meraki_summary_top_switches_by_energy_usage://<name>` | `meraki:summarytopswitchesbyenergyusage` | 86400s | Top switches by energy |

## API & Assurance Inputs (4)

| Input Stanza | Sourcetype | Default Interval | Description |
|---|---|---|---|
| `cisco_meraki_api_request_history://<name>` | `meraki:apirequestshistory` | 86400s | API request history |
| `cisco_meraki_api_request_response_code://<name>` | `meraki:apirequestsresponsecodes` | 86400s | API response codes |
| `cisco_meraki_api_request_overview://<name>` | `meraki:apirequestsoverview` | 86400s | API overview |
| `cisco_meraki_assurance_alerts://<name>` | `meraki:assurancealerts` | 3600s | Assurance alerts |

## VPN Inputs (2)

| Input Stanza | Sourcetype | Default Interval | Description |
|---|---|---|---|
| `cisco_meraki_appliance_vpn_stats://<name>` | `meraki:appliancesdwanstatistics` | 86400s | VPN statistics |
| `cisco_meraki_appliance_vpn_statuses://<name>` | `meraki:appliancesdwanstatuses` | 86400s | VPN statuses |

## License Inputs (4)

| Input Stanza | Sourcetype | Default Interval | Description |
|---|---|---|---|
| `cisco_meraki_licenses_overview://<name>` | `meraki:licensesoverview` | 86400s | License overview |
| `cisco_meraki_licenses_coterm_licenses://<name>` | `meraki:licensescotermlicenses` | 86400s | Coterm licenses |
| `cisco_meraki_licenses_subscription_entitlements://<name>` | `meraki:licensessubscriptionentitlements` | 86400s | Subscription entitlements |
| `cisco_meraki_licenses_subscriptions://<name>` | `meraki:licensessubscriptions` | 86400s | Subscriptions |

## Switch Inputs (3)

| Input Stanza | Sourcetype | Default Interval | Description |
|---|---|---|---|
| `cisco_meraki_switch_port_overview://<name>` | `meraki:switchportsoverview` | 86400s | Switch port overview |
| `cisco_meraki_switch_ports_transceivers_readings_history_by_switch://<name>` | `meraki:portstransceiversreadingshistorybyswitch` | 86400s | Transceiver readings |
| `cisco_meraki_switch_ports_by_switch://<name>` | `meraki:switchportsbyswitch` | 86400s | Switch ports by switch |

## Organization Inputs (2)

| Input Stanza | Sourcetype | Default Interval | Description |
|---|---|---|---|
| `cisco_meraki_organization_networks://<name>` | `meraki:organizationsnetworks` | 86400s | Organization networks |
| `cisco_meraki_organizations://<name>` | `meraki:organizations` | 86400s | Organization details |

## Sensor Input (1)

| Input Stanza | Sourcetype | Default Interval | Description |
|---|---|---|---|
| `cisco_meraki_sensor_readings_history://<name>` | `meraki:sensorreadingshistory` | 86400s | Sensor readings |

## Webhook Inputs

| Input Stanza | Sourcetype | Description |
|---|---|---|
| `cisco_meraki_webhook_logs://<name>` | `meraki:webhooklogs:api` | Webhook logs via API polling |
| `cisco_meraki_webhook://<name>` | `meraki:webhook` | Webhook events via HEC (requires HEC setup) |

`webhook_logs` is an API-polled input and is included in the scripted `all`
enablement path. The separate `webhook` input requires HEC token
configuration and is not part of the scripted setup flow. Use the TA's UI to
configure HEC webhooks.

## Current Package-Only Inputs

The authenticated `3.5.10` archive was inspected on December 18, 2026
(SHA-256
`851652e2bc6bb730e553bacb5837393317182414adaafd4cdaede4fbc498c5bf`). It
contains 49 input stanzas and 48 shipped views. The six stanzas below are
present in the package but intentionally excluded from the scripted `all`
path: four abbreviated WLC/alias inputs preserve compatibility with older
configurations, the transceiver alias preserves an alternate package name,
and `custom_api` is an operator-defined endpoint.

| Input stanza | Package output | Guidance |
|---|---|---|
| `cisco_meraki_switch_xcvr_readings_history://<name>` | `meraki:portstransceiversreadingshistorybyswitch` | Compatibility alias for the documented transceiver input; do not enable alongside it. |
| `cisco_meraki_wlc_avail_change_history://<name>` | `meraki:wirelesscontrolleravailabilitieschangehistory` | Compatibility alias; use the canonical wireless-controller stanza. |
| `cisco_meraki_wlc_iface_usage_history://<name>` | `meraki:wirelesscontrollerdevicesinterfacesusagehistorybyinterval` | Compatibility alias; use the canonical wireless-controller stanza. |
| `cisco_meraki_wlc_iface_pkts_overview://<name>` | `meraki:wirelesscontrollerdevicesinterfacespacketsoverviewbydevice` | Compatibility alias; use the canonical wireless-controller stanza. |
| `cisco_meraki_wireless_devices_by_wlc://<name>` | `meraki:wirelessdeviceswirelesscontrollersbydevice` | Compatibility alias; use the canonical wireless-controller stanza. |
| `cisco_meraki_custom_api://<name>` | `meraki:custom` | Advanced, bounded API path; validate endpoint, rate, index, fields, and dashboard compatibility before enabling. |

The reviewed `3.5.10` pin remains the default implementation contract. These
current-package findings establish upgrade coverage, not approval to change
the pin or enable duplicate aliases.

## Common Input Fields

| Field | Description |
|---|---|
| `organization_name` | Organization account name (stanza from organization.conf) |
| `index` | Target index |
| `interval` | Collection interval in seconds |
| `start_from_days_ago` | How far back to collect on first run (where applicable) |
| `top_count` | Number of top items for summary inputs (default 10) |

## Input Naming Convention

Input stanzas follow the pattern:
```
cisco_meraki_<input_type>://<input_type>_<ORGANIZATION_NAME>
```

Example: `cisco_meraki_devices://devices_CVF`

## Index Sizing Guidelines

| Index | Recommended Max Size | Retention | Notes |
|---|---|---|---|
| `meraki` | 512 GB | 90 days | All Meraki Dashboard data (35+ sourcetypes) |

## Global Settings

Configured in `local/splunk_ta_cisco_meraki_settings.conf`:

| Setting | Default | Description |
|---|---|---|
| `loglevel` | `INFO` | Logging level |
| `proxy_enabled` | `0` | Enable HTTP proxy |
| `proxy_url` | (empty) | Proxy URL |
| `proxy_port` | (empty) | Proxy port (1–65535) |
| `proxy_username` | (empty) | Proxy username |
| `proxy_password` | (encrypted) | Proxy password |

## REST API Endpoints

| Method | Endpoint | Purpose |
|--------|----------|---------|
| POST | `/servicesNS/nobody/Splunk_TA_cisco_meraki/Splunk_TA_cisco_meraki_account` | Create account |
| GET | `/servicesNS/nobody/Splunk_TA_cisco_meraki/Splunk_TA_cisco_meraki_account` | List accounts |
| POST | `/servicesNS/nobody/Splunk_TA_cisco_meraki/Splunk_TA_cisco_meraki_account/<name>` | Update account |
| DELETE | `/servicesNS/nobody/Splunk_TA_cisco_meraki/Splunk_TA_cisco_meraki_account/<name>` | Delete account |
| POST/GET | `/servicesNS/nobody/Splunk_TA_cisco_meraki/Splunk_TA_cisco_meraki_settings` | Manage settings |

## Completion Validation

`validate.sh --completion` (alias `--strict`) turns absent account, enabled
input, event/sourcetype, required index, dashboard macro, and dashboard view
evidence into failures. The no-flag validator remains diagnostic.

## 2026-12-15 SCAN Sourcetype Reconciliation

The drift report adds exact Meraki names that must be reconciled with the
reviewed `3.5.10` pin. The pin's documented API inputs above remain the setup
contract. The following additions are **discovery-only exact tokens** until the
installed archive or observed events confirms them; do not invent events or
change API input sourcetypes to match the catalog.

| Collection path | Added sourcetypes (verbatim) | Operator guidance |
|---|---|---|
| Meraki custom/API output | `meraki:custom` | Discovery-only. Search for it after enabling a bounded API input; validate JSON fields, organization, account, index, and recent `_time`. Keep the input's reviewed sourcetype unless the installed package explicitly documents this token. |
| Meraki syslog | `meraki:syslog`, `meraki:syslog:airmarshal`, `meraki:syslog:events`, `meraki:syslog:flows`, `meraki:syslog:security`, `meraki:syslog:unknown`, `meraki:syslog:urls` | Discovery-only and **syslog, not Dashboard API polling**. Configure Meraki network/syslog delivery to a customer-managed receiver/SC4S or HEC path, preserve the sender/network metadata, and validate transport plus event parsing. `meraki:syslog:unknown` is a quarantine signal to investigate, not a dashboard target. Do not enable these by adding API inputs. |

### Safe validation and dashboard gate

Replace `<target_index>` with the approved index and check recent events:

```spl
| tstats count as events max(_time) as last_event where index=<target_index> earliest=-24h sourcetype IN ("meraki:custom","meraki:syslog","meraki:syslog:airmarshal","meraki:syslog:events","meraki:syslog:flows","meraki:syslog:security","meraki:syslog:unknown","meraki:syslog:urls") by index sourcetype
| eval last_event=strftime(last_event, "%Y-%m-%d %H:%M:%S %Z")
| sort index sourcetype
```

For API evidence, also run the documented account/input validator and confirm
the organization, region, rate limit, and target `meraki` index. For syslog,
prove receiver/HEC delivery and inspect representative fields before relying
on dashboards. Finish with `validate.sh --completion`: the package view must be
visible, `meraki_index` must resolve to the target index, and dashboard searches
must return recent data. A catalog-only token is not proof of reviewed pin
support or dashboard compatibility.

## Add-on package checks · December 2026

Use the reviewed pin for planning. The [December 18 archive inventory](../../docs/splunkbase-addon-archive-inventory-2026-12-18.json) describes the listing release. Confirm the installed build before using its inputs or views. Follow the [TA completion gate](../shared/ta_completion_gate.md) for ingest, dashboard visibility, macros and search results. Record the consuming workflow when no operational dashboard ships.

Check the [release differences](../../docs/addon-version-drift-review-2026-12-19.md) before migration. A static comparison does not qualify a new release.

### Cisco Meraki Add-on for Splunk (5580)

Reviewed pin `3.5.10` · Inspected listing `3.5.10` · `Splunk_TA_cisco_meraki`

Related workflow: [cisco-meraki-aam-thousandeyes-setup](../cisco-meraki-aam-thousandeyes-setup/SKILL.md).

Input stanzas observed in defaults or specs, including internal tasks: `cisco_meraki_accesspoints`, `cisco_meraki_airmarshal`, `cisco_meraki_api_request_history`, `cisco_meraki_api_request_overview`, `cisco_meraki_api_request_response_code`, `cisco_meraki_appliance_vpn_stats`, `cisco_meraki_appliance_vpn_statuses`, `cisco_meraki_assurance_alerts`, `cisco_meraki_audit`, `cisco_meraki_cameras`, `cisco_meraki_custom_api`, `cisco_meraki_device_availabilities_change_history`, `cisco_meraki_device_uplink_addresses_by_device`, `cisco_meraki_devices`, `cisco_meraki_devices_availabilities`, `cisco_meraki_devices_uplinks_loss_and_latency`, `cisco_meraki_firmware_upgrades`, `cisco_meraki_licenses_coterm_licenses`, `cisco_meraki_licenses_overview`, `cisco_meraki_licenses_subscription_entitlements`, `cisco_meraki_licenses_subscriptions`, `cisco_meraki_organization_networks`, `cisco_meraki_organizations`, `cisco_meraki_organizationsecurity`, `cisco_meraki_power_modules_statuses_by_device`, `cisco_meraki_securityappliances`, `cisco_meraki_sensor_readings_history`, `cisco_meraki_summary_appliances_top_by_utilization`, `cisco_meraki_summary_switch_power_history`, `cisco_meraki_summary_top_clients_by_usage`, `cisco_meraki_summary_top_devices_by_usage`, `cisco_meraki_summary_top_switches_by_energy_usage`, `cisco_meraki_switch_port_overview`, `cisco_meraki_switch_ports_by_switch`, `cisco_meraki_switch_ports_transceivers_readings_history_by_switch`, `cisco_meraki_switch_xcvr_readings_history`, `cisco_meraki_switches`, `cisco_meraki_webhook`, `cisco_meraki_webhook_logs`, `cisco_meraki_wireless_controller_availabilities_change_history`, `cisco_meraki_wireless_controller_devices_interfaces_packets_overview_by_device`, `cisco_meraki_wireless_controller_devices_interfaces_usage_history_by_interval`, `cisco_meraki_wireless_devices_by_wlc`, `cisco_meraki_wireless_devices_ethernet_statuses`, `cisco_meraki_wireless_devices_wireless_controllers_by_device`, `cisco_meraki_wireless_packet_loss_by_device`, `cisco_meraki_wlc_avail_change_history`, `cisco_meraki_wlc_iface_pkts_overview`, `cisco_meraki_wlc_iface_usage_history`.

Shipped views and panels, including setup screens: `access_points`, `air_marshal`, `api_data`, `api_request_history`, `appliance_data`, `appliance_vpn_stats`, `appliance_vpn_statuses`, `assurance_alerts`, `assurance_data`, `audit`, `camera_data`, `cameras`, `configuration`, `data_collection_health`, `data_collection_health_v1`, `device_availabilities_change_history`, `device_data`, `device_uplink_addresses_by_device`, `firmware_upgrades`, `home`, `home_v1`, `inputs`, `licenses_coterm_licenses`, `licenses_subscription_entitlements`, `licenses_subscriptions`, `licensing_data`, `organization_data`, `organization_networks`, `organizations`, `organizations_security`, `request_overview`, `request_response_code`, `security_appliances`, `sensor_data`, `sensor_reading_history`, `splunk_ta_cisco_meraki_redirect`, `summary_appliances_top_by_utilization`, `summary_data`, `summary_top_clients_by_usage`, `summary_top_devices_by_usage`, `summary_top_switches_by_energy_usage`, `switch_data`, `switch_port_overview`, `switches`, `user_guide`, `wireless_data`, `wireless_devices_ethernet_statuses`, `wireless_packet_loss_by_device`.

Reconcile selected organizations, networks and device serials. Check API throttling and confirm the matching product dashboards return records.
