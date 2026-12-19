# Meraki AAM + ThousandEyes Reference

Use this reference when planning or validating Cisco Meraki Active Application
Monitoring (AAM) with ThousandEyes. It summarizes current public documentation
as of 2026-06-22 and gives links to primary sources.

## Product Boundary

Meraki AAM uses the Meraki Dashboard UI to link a Meraki organization to
ThousandEyes, activate MX-hosted ThousandEyes Enterprise Agents, select
applications/templates, select eligible networks, and start monitoring.

Important public API boundary: Meraki's MX ThousandEyes configuration guide FAQ
says agent provisioning is not available via Dashboard API at this time. Do not
claim a supported public Meraki API for the AAM agent deployment wizard. If a
browser HAR reveals internal Dashboard endpoints, treat them as private,
version-sensitive implementation details.

Sources:
- https://documentation.meraki.com/SASE_and_SD-WAN/MX/Integrations/MI_-_Meraki_Insight/Product_Information_and_Configuration/Meraki_MX_ThousandEyes_Configuration_Guide
- https://documentation.meraki.com/SASE_and_SD-WAN/MX/Integrations/MI_-_Meraki_Insight/Troubleshooting/Meraki_and_ThousandEyes_Integration_Troubleshooting
- https://docs.thousandeyes.com/product-documentation/global-vantage-points/enterprise-agents/installing/cisco-devices/meraki

## Supported MX Agent Preconditions

Meraki and ThousandEyes public docs describe these key constraints:

- Supported MX families include MX67/MX68 variants, MX75, MX85, MX95, MX105,
  MX250, MX450, and supported C8xxx-G2 appliances listed in Meraki docs.
- Minimum MX firmware is 18.104; Meraki recommends 18.107.2 or later.
- MX must be in NAT mode. Concentrator mode and vMX are not supported.
- HA is supported, but the ThousandEyes agent runs on the primary MX; failover
  makes the old agent appear down until the spare becomes active.
- The MX must reach ThousandEyes cloud infrastructure and
  `registry.meraki-applications.com` over HTTPS.
- Transaction and page load tests are not supported on Meraki MX agents.
- A Meraki organization can be associated with only one ThousandEyes account.

## Licensing And Account Preconditions

- SD-WAN+ supports agent installation and test deployment from the Meraki flow.
- Advanced Security supports agent installation only unless ThousandEyes units
  are purchased separately.
- Meraki SD-WAN+ customers can claim free 5-minute Web Server HTTP tests, with
  the count based on supported licensed device count and capped at 50.
- Free tests are not available in every cloud/geography; Meraki and
  ThousandEyes account regions must be compatible.
- The Meraki organization needs at least two full organization admins.
- ThousandEyes Account Admin users with local auth can link accounts.

Region guidance from public docs:

| Meraki region | ThousandEyes region |
| --- | --- |
| North America | North America |
| Europe, Middle East and Africa | Europe, Middle East and Africa |
| Asia Pacific and Japan | North America |

## Meraki UI Flow

The public troubleshooting guide outlines the UI sequence:

1. Go to `Insight > Active Monitoring` or `Insight > Active Application Monitoring`.
2. If the organization is not linked, continue from the marketing or get-started page.
3. Log in with ThousandEyes or start a trial.
4. Select the application to monitor. The flow uses ThousandEyes Verified Test
   Templates; some templates require a tenant or subdomain.
5. Select eligible networks. Networks appear only when they meet hardware and
   firmware requirements.
6. Start monitoring. The flow finishes at an Agent List or Monitored Networks
   page where agents can be maintained.

## Topology Notes

- Direct Internet Access is the simplest path; default route points to WAN.
- AutoVPN split tunnel can monitor custom applications reached over overlay,
  but DNS can be tricky because the agent uses DNS servers from MX WAN
  interfaces.
- Full-tunnel AutoVPN or Secure Connect/Umbrella paths require upstream
  firewall and HTTPS inspection exclusions for Meraki and ThousandEyes traffic.
- For AutoVPN destinations, test traffic follows the MX routing table.

## ThousandEyes Public API Validation

Once Meraki has provisioned the agents, public ThousandEyes API v7 can validate
and manage ThousandEyes-side assets:

- List Cloud and Enterprise Agents: `GET /v7/agents`
- Create HTTP Server tests: `POST /v7/tests/http-server`
- Create Agent to Server tests: `POST /v7/tests/agent-to-server`
- Deploy templates: `POST /v7/tests/templates/{id}/deploy`
- Retrieve tests: `GET /v7/tests`

The Tests API requires Account Admin permissions for create/update/delete
operations. The Agents API returns Enterprise Agent details such as agent ID,
agent name, state, private/public IP details, serial number when available,
utilization, and assigned tests.

Sources:
- https://developer.cisco.com/docs/thousandeyes/list-cloud-and-enterprise-agents/
- https://developer.cisco.com/docs/thousandeyes/create-http-server-test/
- https://developer.cisco.com/docs/thousandeyes/create-agent-to-server-test/
- https://developer.cisco.com/docs/thousandeyes/deploy-template/
- https://docs.thousandeyes.com/product-documentation/tests/http-server-tests
- https://docs.thousandeyes.com/product-documentation/tests/templates

## Meraki Public API Preflight

Use only documented read-only Meraki Dashboard API v1 endpoints for preflight:

- List accessible organizations: `GET /api/v1/organizations`
- List networks in an organization:
  `GET /api/v1/organizations/{organizationId}/networks`
- List devices assigned to networks in an organization:
  `GET /api/v1/organizations/{organizationId}/devices`

These endpoints can confirm that the key has access to the expected
organization, that target networks exist, and that assigned MX/C8 devices are
in the public supported model families. They do not deploy the ThousandEyes
agent.

Sources:
- https://developer.cisco.com/meraki/api-v1/get-organizations/
- https://developer.cisco.com/meraki/api-v1/get-organization-networks/
- https://developer.cisco.com/meraki/api-v1/get-organization-devices/

## Validation Evidence

Collect these after a deployment:

- Meraki AAM Monitored Networks or Agent List page showing selected networks.
- ThousandEyes agents from `GET /v7/agents` with `agentState=online` and names
  matching the Meraki networks or MX devices.
- ThousandEyes tests from `GET /v7/tests` assigned to the expected agent IDs.
- First test result or UI result screenshot after the documented propagation
  window, which can be up to 15 minutes after agent configuration.
- If Splunk visibility is in scope, hand off to `cisco-thousandeyes-setup` for
  HEC/API ingestion and dashboard validation.

## Add-on package checks · December 2026

Use the reviewed pin for planning. The [December 18 archive inventory](../../docs/splunkbase-addon-archive-inventory-2026-12-18.json) describes the listing release. Confirm the installed build before using its inputs or views. Follow the [TA completion gate](../shared/ta_completion_gate.md) for ingest, dashboard visibility, macros and search results. Record the consuming workflow when no operational dashboard ships.

Check the [release differences](../../docs/addon-version-drift-review-2026-12-19.md) before migration. A static comparison does not qualify a new release.

### Cisco Meraki Add-on for Splunk (5580)

Reviewed pin `3.5.0` · Inspected listing `3.5.10` · `Splunk_TA_cisco_meraki`

Related workflow: [cisco-meraki-ta-setup](../cisco-meraki-ta-setup/SKILL.md).

Input stanzas observed in defaults or specs, including internal tasks: `cisco_meraki_accesspoints`, `cisco_meraki_airmarshal`, `cisco_meraki_api_request_history`, `cisco_meraki_api_request_overview`, `cisco_meraki_api_request_response_code`, `cisco_meraki_appliance_vpn_stats`, `cisco_meraki_appliance_vpn_statuses`, `cisco_meraki_assurance_alerts`, `cisco_meraki_audit`, `cisco_meraki_cameras`, `cisco_meraki_custom_api`, `cisco_meraki_device_availabilities_change_history`, `cisco_meraki_device_uplink_addresses_by_device`, `cisco_meraki_devices`, `cisco_meraki_devices_availabilities`, `cisco_meraki_devices_uplinks_loss_and_latency`, `cisco_meraki_firmware_upgrades`, `cisco_meraki_licenses_coterm_licenses`, `cisco_meraki_licenses_overview`, `cisco_meraki_licenses_subscription_entitlements`, `cisco_meraki_licenses_subscriptions`, `cisco_meraki_organization_networks`, `cisco_meraki_organizations`, `cisco_meraki_organizationsecurity`, `cisco_meraki_power_modules_statuses_by_device`, `cisco_meraki_securityappliances`, `cisco_meraki_sensor_readings_history`, `cisco_meraki_summary_appliances_top_by_utilization`, `cisco_meraki_summary_switch_power_history`, `cisco_meraki_summary_top_clients_by_usage`, `cisco_meraki_summary_top_devices_by_usage`, `cisco_meraki_summary_top_switches_by_energy_usage`, `cisco_meraki_switch_port_overview`, `cisco_meraki_switch_ports_by_switch`, `cisco_meraki_switch_ports_transceivers_readings_history_by_switch`, `cisco_meraki_switch_xcvr_readings_history`, `cisco_meraki_switches`, `cisco_meraki_webhook`, `cisco_meraki_webhook_logs`, `cisco_meraki_wireless_controller_availabilities_change_history`, `cisco_meraki_wireless_controller_devices_interfaces_packets_overview_by_device`, `cisco_meraki_wireless_controller_devices_interfaces_usage_history_by_interval`, `cisco_meraki_wireless_devices_by_wlc`, `cisco_meraki_wireless_devices_ethernet_statuses`, `cisco_meraki_wireless_devices_wireless_controllers_by_device`, `cisco_meraki_wireless_packet_loss_by_device`, `cisco_meraki_wlc_avail_change_history`, `cisco_meraki_wlc_iface_pkts_overview`, `cisco_meraki_wlc_iface_usage_history`.

Shipped views and panels, including setup screens: `access_points`, `air_marshal`, `api_data`, `api_request_history`, `appliance_data`, `appliance_vpn_stats`, `appliance_vpn_statuses`, `assurance_alerts`, `assurance_data`, `audit`, `camera_data`, `cameras`, `configuration`, `data_collection_health`, `data_collection_health_v1`, `device_availabilities_change_history`, `device_data`, `device_uplink_addresses_by_device`, `firmware_upgrades`, `home`, `home_v1`, `inputs`, `licenses_coterm_licenses`, `licenses_subscription_entitlements`, `licenses_subscriptions`, `licensing_data`, `organization_data`, `organization_networks`, `organizations`, `organizations_security`, `request_overview`, `request_response_code`, `security_appliances`, `sensor_data`, `sensor_reading_history`, `splunk_ta_cisco_meraki_redirect`, `summary_appliances_top_by_utilization`, `summary_data`, `summary_top_clients_by_usage`, `summary_top_devices_by_usage`, `summary_top_switches_by_energy_usage`, `switch_data`, `switch_port_overview`, `switches`, `user_guide`, `wireless_data`, `wireless_devices_ethernet_statuses`, `wireless_packet_loss_by_device`.

Reconcile selected organizations, networks and device serials. Check API throttling and confirm the matching product dashboards return records.
