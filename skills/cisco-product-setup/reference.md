# Cisco Product Router Reference

This skill is a router over the existing Cisco setup skills in this repo.

## Automated Route Families

| Route Type | Backing skill(s) | Typical products |
|---|---|---|
| `security_cloud_product` | `cisco-security-cloud-setup` | Duo, XDR, ETD, Secure Endpoint |
| `security_cloud_variant` | `cisco-security-cloud-setup` | Secure Firewall API/eStreamer, Identity Intelligence |
| `asa_ta` | `cisco-asa-ta-setup` | Cisco ASA / FTD syslog and `Splunk_TA_cisco-asa` |
| `secure_access` | `cisco-secure-access-setup` | Secure Access, Umbrella, Cloudlock |
| `dc_networking` | `cisco-dc-networking-setup` | ACI, Nexus Dashboard, Nexus 9K |
| `catalyst_stack` | `cisco-catalyst-ta-setup` + `cisco-enterprise-networking-setup` | Catalyst Center, ISE, SD-WAN, Cyber Vision |
| `meraki` | `cisco-meraki-ta-setup` (+ optional `cisco-enterprise-networking-setup`) | Meraki |
| `intersight` | `cisco-intersight-setup` | Intersight |
| `thousandeyes` | `cisco-thousandeyes-setup` | ThousandEyes |
| `appdynamics` | `cisco-appdynamics-setup` | AppDynamics |
| `spaces` | `cisco-spaces-setup` | Cisco Spaces (meta stream / firehose) |
| `webex` | `cisco-webex-setup` | Webex, Webex Control Hub, Webex Contact Center |
| `ucs_ta` | `cisco-ucs-ta-setup` | Cisco UCS Manager |
| `secure_email_web_gateway` | `cisco-secure-email-web-gateway-setup` | Cisco ESA, Cisco WSA |
| `talos_intelligence` | `cisco-talos-intelligence-setup` | Cisco Talos Intelligence for Enterprise Security Cloud |
| `app_install_only` | `splunk-app-install` | EVM/SCA app validation and remaining app-only routes |

## Partial Handoff Routes

| Route Type | Backing skill(s) | Typical products |
|---|---|---|
| `collaboration` | `cisco-collaboration-setup` | CUCM, Expressway, Meeting Management, Meeting Server (partial render/validate handoff only) |
| `gap_handoff` | `cisco-collaboration-setup` | BroadWorks and RoomOS collaboration hardware (state remains `unsupported_roadmap`; no executable workflow) |
| `workflow_handoff` | `splunk-connect-for-syslog-setup`, `splunk-connect-for-snmp-setup` | IMC and other collector handoffs |
| `workflow_handoff` | `splunk-hec-service-setup` | Crosswork Assurance alert export to Splunk Enterprise |
| `workflow_handoff` | `cisco-dc-networking-setup` | MDS and Nexus Hyperfabric package review and dashboard checks |

### Crosswork Assurance alert export

Crosswork Assurance (Provider Connectivity Assurance) sends alerts to Splunk
Enterprise over HEC. The [Cisco integration guide](https://docs.crossworkassurance.cisco.com/latest/docs/splunk-alert-and-metric-integration)
documents a direct outbound connectivity limit for Splunk Cloud. Stop for a
topology review on Cloud. This route covers alerts only. SCAN lists no
required add-on or dashboard and does not supply ITSI content for this route.

1. Confirm the approved event index, trusted TLS endpoint and alert policy.
   Preview the handoff, then render a dedicated Enterprise input. Replace the
   example index in both flags if necessary. Rendering does not enable HEC.

   ```bash
   bash skills/cisco-product-setup/scripts/setup.sh --product "Crosswork Assurance" --dry-run --json
   bash skills/splunk-hec-service-setup/scripts/setup.sh --phase render \
     --platform enterprise --token-name crosswork_alerts \
     --default-index crosswork --allowed-indexes crosswork \
     --sourcetype cisco:crossworkassurance --enable-ssl true --use-ack false
   ```

2. Review the global HEC settings and index permissions with the tier owner.
   Follow the [HEC workflow](../splunk-hec-service-setup/SKILL.md) for any
   approved apply and status checks. Keep the token in an owner-only file.
3. In Crosswork, configure the `splunk-hec` alert export for only the selected
   policies using `https://<hec-host>:<port>/services/collector/event`.
   The protected export credential needs the literal prefix `Splunk ` including
   the space. Never put its value in the plan, command line or logs.
4. Match a known policy alert and timestamp to a recent event in Splunk.
   Check the actual indexed sourcetype because the sender can override HEC
   defaults. Record a redacted event ID and the time window. A healthy HEC
   endpoint alone does not prove delivery.

   ```spl
   index=crosswork sourcetype="cisco:crossworkassurance" earliest=-30m
   | stats count latest(_time) AS last_seen by host source sourcetype
   ```

### MDS and Nexus Hyperfabric

SCAN lists both products as active under Splunkbase 7777. The selected
DC Networking 1.2.2 workflow has no matching account types. Use the
[staging and dashboard checks](../cisco-dc-networking-setup/reference.md#2026-12-15-scan-drift-and-2x-staging-handoff)
before any migration. The router offers neither an install nor an apply for
these two products.

## Output States

| State | Meaning |
|---|---|
| `automated` | This repo can install and configure the product flow directly |
| `partial` | This repo can point to a concrete collector or install/validation workflow, but live product-specific configuration is outside this router |
| `manual_gap` | The SCAN catalog entry exists, but no local automation route is defined yet |
| `no_plans_available` | The SCAN catalog entry is not safely actionable from current local repo automation |
| `unsupported_legacy` | The product is retired or deprecated |
| `unsupported_roadmap` | The product is a roadmap / coverage-gap item |

## Notes

- Some SCAN products are visualization views over a shared collector. For those
  products, this skill routes to the shared collector path instead of inventing
  a product-specific collector that does not exist.
- Meraki is a local override: SCAN maps it to the Catalyst visualization stack,
  while this repo also has a dedicated Meraki TA setup flow.
- Secure Firewall is collection-aware. API and eStreamer requests use
  `CiscoSecurityCloud`; ASA/FTD syslog and `Splunk_TA_cisco-asa` requests use
  the dedicated ASA TA workflow. Bare ASA or FTD names deliberately resolve as
  an explicit two-choice ambiguity.
- Optional companions not routed here:
  - `cisco-catalyst-enhanced-netflow-setup` adds the optional NetFlow / IPFIX
    stream mapping app for richer Catalyst NetFlow dashboards. It is a
    forwarder-side install with no per-product router stanza; reach it directly
    or through `cisco-enterprise-networking-setup` when NetFlow dashboards are
    requested.

## Completion Validation Contract

Automated product routes call child validators with `--completion` (alias
`--strict` in each child). Missing account/input, data-flow, or shipped
dashboard evidence therefore exits nonzero. Direct child validation without
the flag remains diagnostic for staged onboarding.

## SCAN Source Reconciliation Gate

`scan_sourcetype_reconciliation.json` is the machine-readable review record for
the pinned SCAN source version. For each changed product it records the added
and removed sourcetypes, SHA-256 snapshots of the reconstructed previous and
complete current sourcetype sets, canonical owner skills, an explicit
resolution, and downstream files/tokens that prove the change reached the
applicable setup or validation surface. A separate hash covers the complete
product-to-sourcetype map outside those entries, so omitting a changed product
also fails validation.

`build_catalog.py --check` validates that record. A future SCAN source refresh
with a different catalog version therefore cannot silently regenerate
`catalog.json`; the reconciliation record and downstream assets must be
reviewed first.

For the retired Cisco Secure IPS entry, SCAN `2026_11_08_0352` retains only
`cisco:ips:syslog`. The legacy `cisco:ips:input` and `sdee_connection` labels
remain absent. This does not reactivate the retired add-on or create
a collection route. Existing SDEE deployments require a migration handoff to
Cisco Secure Firewall; new router requests remain `unsupported_legacy`.
