# Supplemental Splunkbase Package Review (2026-12-19)

This is a read-only, package-evidence review of add-on/app candidates that are
outside the main supported-add-on registry or were called out as possible
coverage gaps. Packages were downloaded through
`skills/shared/scripts/download_splunkbase_package.sh` and extracted with the
repository safe extractor. No package was installed and no reviewed pin was
changed. The archives and extraction trees are ignored under
`splunk-ta/_unpacked/supplemental-review-2026-12-19/`.

## Findings

| Splunkbase ID | Package / release reviewed | What it is | Repo routing | Evidence and decision |
| --- | --- | --- | --- | --- |
| 6759 | `Splunk_JDBC_influxDB` 1.0.3 | Splunk DB Connect JDBC driver add-on, not DB Connect itself | `splunk-db-connect-setup` | 20 archive members; no `inputs.conf`, `props.conf`, views, or saved searches. Treat as a DBX driver handoff, not a standalone TA onboarding skill. Public release is Cloud-compatible and passed Splunkbase validation; driver installation remains topology/entitlement gated. |
| 7257 | `tree_graph_app` 1.0.0 | Archived custom visualization app, not a TA/readiness package | No dedicated skill; optional visualization dependency only | 34 archive members; one visualization, one saved search, one view, no inputs or props. Splunkbase marks it archived, unsupported, Enterprise-only, and rejects both install methods. Do not add to the TA catalog or claim product readiness. |
| 669 | `cisco_cdr` 9.2.0 | Sideview Cisco CDR Reporting and Analytics app | `cisco-collaboration-setup` | 927 members; 50 views, app setup script, `cucm_cdr`, `cucm_cmr`, `cucm_kiwi_syslog`, `cucm_audit`, and `cisco_cdr_log` evidence. Depends on `canary >=2.3.5`; commercial/partner app, not Splunk-owned. Existing collaboration route is appropriate. |
| 4434 | `TA_cisco_cdr` 8.5.0 | Sideview index-time TA for CDR/CMR | `cisco-collaboration-setup` | 16 members; no views or inputs; props for `cucm_cdr`, `cucm_cmr`, and `cucm_audit`. Keep as forwarder/index-time companion to app 669, not a standalone collection workflow. |
| 4640 | `SA_cisco_cdr_axl` 1.2.13 | Sideview AXL supporting app | `cisco-collaboration-setup` | 129 members; five views, REST endpoints and scripts, `SA_cisco_cdr_axl_log`; depends on app 669 and Canary. Configuration enrichment only; it is not CDR collection. |
| 8413 | `SA_cisco_meeting_server` 0.7.0 | Sideview Cisco Meeting Server supporting app | `cisco-collaboration-setup` | 42 members; four views, `cms_cdr` props, REST endpoint; depends on app 669 and Canary. It supplies CMS CDR interpretation/enrichment; it does not prove a CMS XML receiver or transport listener. |
| 8592 | `TA_expressway_cdr` 0.5.0 | Sideview Expressway CDR index-time add-on | `cisco-collaboration-setup` | 22 members; no views; props for `cisco_expressway_syslog`, `cisco_expressway_cdr_csv`, and `cisco_expressway_cdr_json`. Use on the indexer/heavy forwarder for cooked-data parsing; keep source transport and active CDR generation as separate evidence gates. |
| 8593 | `SA_expressway_cdr` 0.5.4 | Sideview Expressway CDR search-side app | `cisco-collaboration-setup` | 45 members; five views and the same three Expressway source types; depends on app 669 and Canary. Requires app 8592 on the indexing tier. Existing skill should retain explicit CSV/JSON and syslog readiness boundaries. |

## Archive evidence

| ID | Download archive | SHA-256 |
| --- | --- | --- |
| 6759 | `splunk-dbx-add-on-for-influxdb-jdbc_103.spl` | `112a3a9ae49c0c6feb73107d2cd2e70f11ec5a93ae28b3d5715b8fbb218765e8` |
| 7257 | `tree-layout-custom-visualization_100.tgz` | `25f8a92429253e2068c74bcf8c9e58247b1567239360b11c7782515ee92cb0f8` |
| 669 | `cisco-cdr-reporting-and-analytics_920.tar.gz` | `832de685292811fadcdb09dcf1001f68c44c4252088559575ba57123b7a3093b` |
| 4434 | `ta-for-cisco-cdr-reporting-and-analytics_850.tar.gz` | `bed58f8073f6749a7c2961b5df3ea283fb7504be1a2e179eecf9438d7e29af25` |
| 4640 | `supporting-app-for-axl_1213.tar.gz` | `b71ae999517fa554dd440cd27fdaf4f84dbea0bc8a0eebac6e79e3a14cea713e` |
| 8413 | `supporting-app-for-cisco-meeting-server_070.tar.gz` | `01fc46eb24d797c7df9b324e59acf5e3d76a564dd83fb9668cf0e5dfa7cb4893` |
| 8592 | `supporting-add-on-for-expressway-cdr_050.tar.gz` | `3f0066ff7f7bcad6de12aca131e4d0c025001735160f8a2fd195ab91a7edd48c` |
| 8593 | `supporting-app-for-expressway-cdr_054.tar.gz` | `7cecd53c78b3bf18e16d6c773469f499c08d9b8c2b1038a9c821ea436708b3c3` |

## Package selection

Keep the existing collaboration planning pins and transport, receiver,
licensing and readiness checks. The additional listings are candidates for
separate qualification. The InfluxDB driver remains an archived manual
handoff. Exclude the tree visualization from TA counts.

## VMware and Hyper-V glossary handoffs

The following glossary entries are real Splunkbase add-ons split out of the
VMware bundles for SSAI/self-service installation. They are all Splunk
Supported, live, Enterprise/Cloud-compatible listings. Package archives were
downloaded and safely extracted into the same ignored supplemental cache.

| Glossary entry | ID / reviewed release | Package root | Inputs | Views | Package evidence and routing |
| --- | --- | --- | ---: | ---: | --- |
| vCenter Logs | 5601 / 4.2.2 | `Splunk_TA_vcenter` | 2 monitor stanzas (both disabled by default) | 0 | `vmware:vclog`, `vmware:vclog:vpxd`, `vmware:vclog:stats`, `vmware:vclog:vpxd-profiler`, and `vmware:vclog:sms` parsing. Route to `splunk-vmware-ta-setup`; collection is file/log based and separate from API collection. |
| VMware Metrics Indexes | 5602 / 4.2.2 | `SA-VMWIndex-inframon` | 0 | 0 | Defines `vmware-perf-metrics` (`datatype = metric`), `vmware-inv`, `vmware-taskevent`, `vmware-vclog`, and `vmware-esxilog`. Route as an index-definition dependency for VMware Metrics and related log packages. |
| VMware ESXi Logs | 5603 / 4.2.2 | `Splunk_TA_esxilogs` | 0 in package defaults | 0 | Search/index-time parsing for `vmw-syslog`, `vmware:esxlog:*`, `vmware:esxlog:vmkernel`, and `vmware:esxlog:vmkwarning`. Actual syslog transport remains an operator-owned UF/SC4S handoff. |
| VMware Indexes | 5640 / 4.0.4 | `SA-VMWIndex` | 0 | 0 | Defines `vmware-perf`, `vmware-inv`, `vmware-taskevent`, `vmware-vclog`, and `vmware-esxilog`. Route as the event/index companion to the VMware package family. |
| VMware Extractions | 5641 / 4.0.4 | `TA-VMW-FieldExtractions` | 0 | 2 | Search-time field extraction for VMware performance, events, tasks, and inventory sourcetypes, plus Hydra/VMPerf log sourcetypes. Route to `splunk-vmware-ta-setup`; dashboards are limited to two package views and do not replace data validation. |

### Microsoft Hyper-V

Splunk’s current supported-add-on documentation still describes an Add-on for
Microsoft Hyper-V (inventory, performance, and alert collection), but the
current public Splunkbase v2 app inventory contains no matching Hyper-V listing
or downloadable release. No ID, version, archive, or package evidence can be
verified for this review. The current repository route to
`splunk-windows-ta-setup` is therefore appropriate: treat Hyper-V as a Windows
PowerShell, Perfmon, and Windows Event Log collection handoff, and do not claim
a separately installable Splunkbase TA until a live supported listing is
restored. A 2025 Splunk Community handoff likewise points users toward the
Microsoft Windows add-on rather than a replacement Hyper-V package.

### VMware archive hashes

| ID | Download archive | SHA-256 |
| --- | --- | --- |
| 5601 | `splunk-add-on-for-vcenter-logs_422.tgz` | `4fbe5a3ceb00a4d376b25565838c7368559b565370ab0c00ec800b666ce2cbae` |
| 5602 | `splunk-add-on-for-vmware-metrics-indexes_422.tgz` | `f3e67dee7120eeca55ef8f87813cb52af2ccf0140f1afd6370b77ee5fd523938` |
| 5603 | `splunk-add-on-for-vmware-esxi-logs_422.tgz` | `6512931ca4b71e7a12cda463c227e2856a16827da72c2436b0f55dde05586880` |
| 5640 | `splunk-add-on-for-vmware-indexes_404.tgz` | `d802dc60af0fcb85277765803bc75c548c64c0ec0ebfd62a8e0ba99e698feeeb` |
| 5641 | `splunk-add-on-for-vmware-extractions_404.tgz` | `a7c0b49717d26e8c156d749713a693bfec1dea23b4e92c3302ea9eec69569446` |
