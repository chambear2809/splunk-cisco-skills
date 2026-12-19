# Cisco DC Networking TA — Input Reference

Complete catalog of all data inputs, their default arguments, and recommended index mapping.

## ACI (APIC) Inputs

Input type prefix: `cisco_nexus_aci://`

| Input Stanza | Type | Default Arguments | Interval | Index |
|---|---|---|---|---|
| `authentication` | authentication | `aaaSessionLR` | 300s | `cisco_aci` |
| `classInfo_faultInst` | classInfo | `faultInst topSystem compVm compHv fvCEp fvRsCons fvRsProv fvRsVm fvRsHyper fvnsRtVlanNs fvnsEncapBlk fvRsPathAtt vmmCtrlrP compHostStats1h compRcvdErrPkts1h compTrnsmtdErrPkts1h` | 300s | `cisco_aci` |
| `classInfo_aaaModLR` | classInfo | `aaaModLR faultRecord eventRecord` | 300s | `cisco_aci` |
| `classInfo_fvRsCEpToPathEp` | classInfo | `fvRsCEpToPathEp dbgEpgToEpgRslt dbgEpToEpRslt dbgAcTrail aaaUser aaaRemoteUser l1PhysIf eqptStorage procEntry procContainer acllogPermitL2Pkt acllogPermitL3Pkt acllogDropL2Pkt acllogDropL3Pkt` | 300s | `cisco_aci` |
| `fex` | fex | `eqptExtCh eqptSensor eqptExtChHP eqptExtChFP eqptExtChCard` | 300s | `cisco_aci` |
| `health_fabricHealthTotal` | health | `fabricHealthTotal eqptFabP eqptLeafP eqptCh eqptLC eqptFt eqptPsu eqptSupC ethpmPhysIf eqptcapacityPolEntry5min infraWiNode` | 300s | `cisco_aci` |
| `health_fvTenant` | health | `fvTenant fvAp fvEPg fvAEPg fvBD vzFilter vzEntry vzBrCP fvCtx l3extOut fabricNode` | 300s | `cisco_aci` |
| `microsegment` | microsegment | `fvRsDomAtt fvVmAttr fvIpAttr fvMacAttr` | 300s | `cisco_aci` |
| `stats` | stats | `eqptEgrTotal15min eqptIngrTotal15min fvCEp l2IngrBytesAg15min l2EgrBytesAg15min procCPU15min procMem15min` | 300s | `cisco_aci` |

### Custom classInfo inputs

`setup.sh --classinfo-input NAME --classinfo-classes "..."` (or a preset)
creates or updates one `cisco_nexus_aci://NAME` stanza through
`servicesNS/nobody/cisco_dc_networking_app_for_splunk/data/inputs/cisco_nexus_aci`
and enables it. `--dry-run` prints the stanza and makes no REST call:

```ini
[cisco_nexus_aci://classInfo_adm]
apic_account = MY_FABRIC
apic_input_type = classInfo
apic_arguments = fabricLink lldpAdjEp vzBrCP vzSubj vzRsSubjFiltAtt vzEntry l3extInstP l3extSubnet
interval = 300
index = cisco_dc
disabled = 0
```

Field names come from the TA's `README/inputs.conf.spec` `[cisco_nexus_aci://<name>]`
stanza and the shipped `classInfo_*` defaults in `default/inputs.conf`. The
script enforces the TA's UI validators from `globalConfig.json`: input name
`^[a-zA-Z]\w*$` (1–100), `apic_arguments` `^[\w\s-]+$`, positive integer
interval, index `^[a-zA-Z0-9][a-zA-Z0-9_-]*$` (1–80), and ACI account names
`^[a-zA-Z]\w*$` (1–50; comma-separated for several accounts). It deduplicates
classes and refuses the shipped input names so their defaults are not
overwritten.

The TA writes every class object as one tab-separated `k="v"` event with
`sourcetype=cisco:dc:aci:class` and `component=<class>`; the source is the
input stanza. `validate.sh --classinfo-input NAME --index INDEX` reads the
stanza back (type, enabled state, class list) and searches the last 24 hours by
`component`. A class with no objects in the fabric produces no events, so a
missing class is a warning; no events at all is a completion failure.

| Preset | Input | Classes | Use |
|---|---|---|---|
| `application-atlas` (alias `adm`) | `classInfo_adm` | `fabricLink lldpAdjEp vzBrCP vzSubj vzRsSubjFiltAtt vzEntry l3extInstP l3extSubnet` | Leaf–spine links, host LLDP attachment, and contract subjects, filters, entries and L3Out external EPGs for network-perspective dependency mapping. `vzBrCP` and `vzEntry` are repeated here because `health_fvTenant` merges them with health records. |
| `adm-policy` (optional) | `classInfo_adm_policy` | `fvCtx fvAEPg fvEPg fvESg vzAny vzRsAnyToCons vzRsAnyToProv vzRsAnyToConsIf vzInTerm vzOutTerm vzTaboo fvRsProtBy vzRsSubjGraphAtt` | VRF enforcement, uSeg EPGs, ESGs, vzAny relations, contract direction terms, taboo contracts and service-graph attachment. With both presets collected, Application Atlas can evaluate ACI policy completely; the Splunk admin then sets the app macro `adm_aci_policy_complete` to `1`. |

### ACI Account Configuration Fields

| Field | Description |
|---|---|
| `apic_hostname` | Comma-separated APIC controller IPs/hostnames |
| `apic_port` | HTTPS port (default: 443) |
| `apic_authentication_type` | `password_authentication` or `certificate_authentication` |
| `apic_login_domain` | APIC login domain (optional) |
| `apic_username` | APIC username |
| `apic_password` | APIC password (stored encrypted by Splunk) |
| `apic_certificate_name` | Certificate name (for cert auth) |
| `apic_certificate_path` | Certificate file path (for cert auth) |
| `apic_proxy_enabled` | `0` or `1` |
| `apic_proxy_type` | Proxy protocol type |
| `apic_proxy_url` | Proxy URL |
| `apic_proxy_port` | Proxy port |
| `apic_proxy_username` | Proxy username |
| `apic_proxy_password` | Proxy password |

## Nexus Dashboard Inputs

Input type prefix: `cisco_nexus_dashboard://`

| Input Stanza | Alert Type | Default Arguments | Interval | Index |
|---|---|---|---|---|
| `advisories` | advisories | `nd_advisories_category=* nd_severity=* nd_time_range=4` | 300s | `cisco_nd` |
| `anomalies` | anomalies | `nd_anomalies_category=* nd_severity=* nd_time_range=4` | 300s | `cisco_nd` |
| `congestion` | congestion | — | 300s | `cisco_nd` |
| `endpoints` | endpoints | `nd_start_date=1h` | 300s | `cisco_nd` |
| `flows` | flows | `nd_flow_start_date=1m nd_time_slice=5` | 300s | `cisco_nd` |
| `protocols` | protocols | `nd_start_date=1h` | 300s | `cisco_nd` |
| `fabrics` | fabrics | — | 300s | `cisco_nd` |
| `switches` | switches | — | 300s | `cisco_nd` |
| `mso_tenant_site_schema` | Orchestrator | `orchestrator_arguments=tenant site schema` | 300s | `cisco_nd` |
| `mso_fabric_policy` | Orchestrator | `orchestrator_arguments=fabric policy` | 300s | `cisco_nd` |
| `mso_audit_user` | Orchestrator | `orchestrator_arguments=audit user` | 300s | `cisco_nd` |

The inspected `1.2.0` package ships `fabrics` and `switches` inputs and parser
stanzas. SCAN `2026_11_08_0352` lists both again. Check these inputs against the
deployed package and verify their events and dashboards. Existing families
include `cisco:dc:nd:advisories`, `cisco:dc:nd:anomalies`,
`cisco:dc:nd:congestion`, `cisco:dc:nd:endpoints`, `cisco:dc:nd:flows`,
`cisco:dc:nd:mso`, `cisco:dc:nd:protocols`, `cisco:dc:nd:syslog` and
`cisco:dc:mso:syslog`.

### Nexus Dashboard Account Configuration Fields

| Field | Description |
|---|---|
| `nd_hostname` | Nexus Dashboard hostname/IP |
| `nd_port` | HTTPS port (default: 443) |
| `nd_authentication_type` | `password_authentication` |
| `nd_username` | Dashboard username |
| `nd_password` | Dashboard password |
| `nd_login_domain` | Login domain (optional) |
| `nd_enable_proxy` | `0` or `1` |

## Nexus 9K Inputs

Input type prefix: `cisco_nexus_9k://`

| Input Stanza | CLI Command | Component | Interval | Index |
|---|---|---|---|---|
| `nxhostname` | `show hostname` | nxhostname | 300s | `cisco_nexus_9k` |
| `nxversion` | `show version` | nxversion | 300s | `cisco_nexus_9k` |
| `nxmodule` | `show module` | nxinventory | 300s | `cisco_nexus_9k` |
| `nxinventory` | `show inventory` | nxinventory | 300s | `cisco_nexus_9k` |
| `nxtemperature` | `show environment temperature` | nxtemperature | 300s | `cisco_nexus_9k` |
| `nxinterface` | `show interface` | nxinterface | 300s | `cisco_nexus_9k` |
| `nxneighbor` | `show cdp neighbors detail` | nxneighbor | 300s | `cisco_nexus_9k` |
| `nxtransceiver` | `show interface transceiver details` | nxtransceiver | 300s | `cisco_nexus_9k` |
| `nxpower` | `show environment power` | nxpower | 300s | `cisco_nexus_9k` |
| `nxresource` | `show system resource` | nxresource | 300s | `cisco_nexus_9k` |

### Nexus 9K Account Configuration Fields

| Field | Description |
|---|---|
| `nexus_9k_device_ip` | Switch management IP |
| `nexus_9k_port` | NX-API HTTPS port (default: 443) |
| `nexus_9k_username` | Switch username |
| `nexus_9k_password` | Switch password |
| `nexus_9k_enable_proxy` | `0` or `1` |

## Index Sizing Guidelines

| Index | Recommended Max Size | Retention | Notes |
|---|---|---|---|
| `cisco_aci` | 512 GB | 90 days | Heaviest volume — faults, health, endpoints, stats |
| `cisco_nd` | 512 GB | 90 days | Anomalies, advisories, flows |
| `cisco_nexus_9k` | 512 GB | 90 days | CLI output from switches |

Adjust `maxTotalDataSizeMB` and `frozenTimePeriodInSecs` based on your fabric size,
number of switches, and compliance requirements.

## Search Macros

| Macro | Definition | Purpose |
|---|---|---|
| `cisco_dc_aci_index` | `index IN ("cisco_aci")` | Filter searches to ACI data |
| `cisco_dc_nd_index` | `index IN ("cisco_nd")` | Filter searches to Nexus Dashboard data |
| `cisco_dc_n9k_index` | `index IN ("cisco_nexus_9k")` | Filter searches to Nexus 9K data |

## Global Settings

Configured in `local/cisco_dc_networking_app_for_splunk_settings.conf`:

| Setting | Default | Description |
|---|---|---|
| `loglevel` | `INFO` | Logging level (DEBUG, INFO, WARNING, ERROR) |
| `verify_ssl` | `False` | SSL certificate verification for API calls |
| `ca_certs_path` | (empty) | Custom CA bundle path |

## Completion Validation

`validate.sh --completion` (alias `--strict`) makes absent accounts, enabled
inputs, recent events, required indexes, dashboard macros, or dashboard views a
nonzero completion failure. The no-flag form preserves warning-only diagnosis.

## 2026-12-15 SCAN drift and 2.x staging handoff

The [source comparison](../../docs/catalog-drift-2026-12-15.json) reports newly
advertised coverage for five DC families. The `addon_uid` observed for both
new product families is `7777`; the reviewed/default package pin remains
`1.2.2`. Do not advance the pin or enable any of these additions in a live
environment from this reference alone. The [package audit](../../docs/cisco-package-review-network-dc-2026-11-16.md) found Cisco DC
Networking 2.0.0 (Splunkbase app `7777`) to be a Beta major migration; stage it
on a test search tier, preserve existing indexes/accounts, and collect direct
event and dashboard evidence before cutover. The current wrappers configure
only the 1.x ACI, Nexus Dashboard, and Nexus 9K contract.

### Drift inventory (tokens and dashboard IDs are verbatim)

| SCAN product | Added sourcetypes (verbatim) | Observed dashboard ID | Automation status |
|---|---|---|---|
| `cisco_aci` (ACI) | `cisco:dc:aci:custom` | — | Partial: existing ACI account/input automation remains available; the new custom family requires a staged 2.x input review. |
| `cisco_nexus` (Nexus 9K) | `cisco:dc:nexus9k:custom` | — | Partial: existing Nexus 9K account/input automation remains available; the new custom family requires a staged 2.x input review. |
| `cisco_nexus_dashboard` (Nexus Dashboard) | `cisco:dc:nd:custom`, `cisco:dc:nd:fabrics`, `cisco:dc:nd:operational`, `cisco:dc:nd:switches` | — | Partial: use the reviewed ND workflow; treat the added families as version-bound until observed events and dashboard searches are proven. |
| `cisco_mds_switches` (MDS) | `cisco:dc:mds:alarm`, `cisco:dc:mds:congestion`, `cisco:dc:mds:custom`, `cisco:dc:mds:inventory`, `cisco:dc:mds:performance`, `cisco:dc:mds:san_analytics`, `cisco:dc:mds:syslog` | `mds_san_command_center` | Partial handoff only: MDS/SAN account/input fields are not accepted by `configure_account.sh`; no live enablement is claimed. |
| `cisco_nexus_hyperfabric` (Hyperfabric) | `cisco:dc:hyperfabric:audit`, `cisco:dc:hyperfabric:custom`, `cisco:dc:hyperfabric:inventory`, `cisco:dc:hyperfabric:notification`, `cisco:dc:hyperfabric:performance` | `nexus_hyperfabric_command_center` | Partial handoff only: 2.x requires bearer-token authentication (`hyperfabric_bearer_token`), which current automation does not accept; no live enablement is claimed. |

### Operator procedure for the added families

1. **Freeze and inventory.** Keep `1.2.2` as the selected pin. Record the
   target Splunk version, deployment topology, existing `cisco_aci`,
   `cisco_nd`, and `cisco_nexus_9k` indexes/macros, and the package SHA from
   the package-audit record. Do not replace an existing package in place.
2. **Render a test plan.** On a test search tier, inspect the candidate 2.x
   `README/inputs.conf.spec`, `default/inputs.conf`, parser/sourcetype
   definitions, and shipped views. Map each verbatim token above to its exact
   input stanza, account fields, index, interval, and dashboard base search.
   The existing scripts may be used for read-only help/dry-run inspection;
   they must not be reported as configuring a new family.
3. **Use existing automation only where its contract matches.** For ACI,
   Nexus 9K, and the pre-existing ND inputs, use the documented account,
   index, macro, enable, and validation workflow. For `cisco:dc:aci:custom`,
   `cisco:dc:nexus9k:custom`, and ND custom or operational data,
   inspect the candidate input definitions before mapping them. Check fabrics
   and switches against the existing package first.
4. **Hand off MDS and Hyperfabric.** An operator with the vendor package and
   target access must supply the MDS/SAN account details and map the MDS
   tokens, or supply a Hyperfabric bearer token through the approved secret
   file mechanism and map the Hyperfabric tokens. Do not put credentials in
   chat, command arguments, or this file. Until those mappings are reviewed,
   leave the inputs disabled and record the handoff as incomplete.
5. **Validate before any cutover.** For every enabled test input, prove recent
   events by exact sourcetype, correct index, and expected fields. Open the
   shipped dashboard by its exact ID where present (`mds_san_command_center`
   or `nexus_hyperfabric_command_center`) and prove its searches return data;
   a visible view without data is not completion. Capture the evidence and
   obtain explicit migration approval before considering a 2.x pin advance.

This section is a planning and handoff contract, not authorization to install,
enable, restart, or otherwise mutate Splunk or Cisco systems.
