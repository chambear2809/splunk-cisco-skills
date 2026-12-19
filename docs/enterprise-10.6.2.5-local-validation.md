# Splunk Enterprise 10.6.2.5 local validation

This December 19, 2026 UTC run used fresh, network-isolated Linux amd64
containers. Authenticated server info confirmed 10.6.2.5. The
[reproduction instructions](../CONTRIBUTING.md#local-ta-validation) pin
the image by digest. Tests use temporary local credentials and synthetic
events. They expose no ports and mount no host directories.

## What the checks establish

| Check | Observed result | Limit |
| --- | --- | --- |
| Validator interfaces | All 113 Enterprise-applicable skills accepted `validate.sh --help` inside the image | This verifies the command interface only |
| Offline smoke suites | All 11 self-contained suites passed inside the image | Local render and configuration checks do not exercise a cluster or an external service |
| App development | Built, inspected and verified the parsing, Dashboard Studio, SPL2 and UCC starters, then ran their image smoke tests | Local AppInspect 4.4.1 and UCC 6.6.1, with no hosted inspection or publication |
| Reviewed app archives | The local app endpoint returned the expected version for 90 primary app roots across 48 registry owners | Only metadata and views were loaded. Foreign-platform dependencies were not executed |
| View registration | 245 Enterprise XML views across 50 primary roots were present in the expected app namespace | Includes configuration and troubleshooting views. Registration alone does not prove visibility or populated panels |
| Readiness doctor | All 65 generated searches across 59 packs returned the expected counts for 274 events and 269 distinct sourcetypes | Lab JSON extraction supplies grouping fields, including a source override for WinEventLog. It does not establish vendor parsing or CIM compliance |
| Platform | Created and read back a local index, sent a synthetic HEC event, found it exactly once, verified a saved search and Dashboard Studio definition, and observed both KV Store statuses ready | No browser rendering, remote storage, migration, cluster or restore test |
| Web and proxy | The completion validator found each of twelve selected apps and one event per product in the selected index | Metadata and tagged synthetic events exercise the checks independently of real collectors and parsers |
| Cisco ASA | Rendered the skill and ran its strict validator against the 6.1.2 dashboard and synthetic data with seven CIM models and lab index macros | The ASA event supplied a message ID. No firewall or SC4S receiver was connected |
| CIM data models | All seven ASA pivot roots returned exactly one match each in a second, isolated test | Lab event types and tags supplied the model constraints. The test does not assess vendor field extraction |
| Cisco email and web gateways | Strict completion rejected an email-only dataset and passed after web data arrived using the reviewed ESA and WSA macros and views | This checks the two macro-scoped counts and visibility through REST |

For readiness searches, the test compares the indexed host, source and
sourcetype tuple counts before running the searches. Each query is scoped to
its own fixture host. The GitHub alert search intentionally selects three
alert types from the wider GitHub pack. The web and proxy test covers Apache,
NGINX, IIS, Tomcat, HAProxy, Squid, Blue Coat, Forcepoint, F5, Citrix, Check Point and Infoblox.

The Unix and Linux package ships a Cloud override named
`ta_nix_configuration.env_cloud.xml`. Enterprise registered the base
`ta_nix_configuration` view. Only the base view counts toward the 245.

The initial ASA run reported success despite HTTP 400 responses from
dashboard pivot searches. The validator now treats a failed POST, a fatal
Splunk message or a malformed result set as a failure. The final run used
the CIM 8.9.0 model definitions with acceleration disabled and the corresponding
index macros scoped to `main`. Optional pivots may legitimately have zero
matches when the source lacks the relevant category of traffic.
The separate positive test exercised Alerts, Authentication, Certificates,
Change, Intrusion Detection, Network Sessions and Network Traffic.

## Package scope

The table lists the primary roots read back through Splunk REST using the
[90 publisher-matched archives](splunkbase-addon-archive-inventory-2026-12-18.json).
All 90 selected versions match the listing defaults checked on December 19.
The dated inventory records the earlier selection in `reviewed_pin` and
the tested archive in `listing_version`. No historical download is needed.
A zero count applies only to XML views in the primary root. Check bundled
dependencies and companion dashboards separately.

Three selected releases do not list Enterprise 10.6 in their publisher
metadata. They are Python for Scientific Computing for Linux 32-bit
(2884, 1.3), Microsoft Cloud Services (3110, 6.3.5) and Synthetic Monitoring
(5608, 1.1.0). Reading their metadata in this lab does not approve deployment
on 10.6. Keep target-version and Cloud placement checks in force.

| Splunkbase ID | Primary root | Version | Views | Registry owner |
| --- | --- | --- | --- | --- |
| 742 | `Splunk_TA_windows` | 12.0.0 | 1 | `splunk-windows-ta-setup` |
| 833 | `Splunk_TA_nix` | 10.4.0 | 1 | `splunk-supported-addons-setup` |
| 1620 | `Splunk_TA_cisco-asa` | 6.1.2 | 1 | `cisco-asa-ta-setup` |
| 1621 | `Splunk_SA_CIM` | 8.9.0 | 5 | `splunk-cim-data-model-setup` |
| 1747 | `Splunk_TA_cisco-wsa` | 5.0.0 | 1 | `cisco-secure-email-web-gateway-setup` |
| 1761 | `Splunk_TA_cisco-esa` | 1.8.0 | 1 | `cisco-secure-email-web-gateway-setup` |
| 1876 | `Splunk_TA_aws` | 8.3.1 | 8 | `splunk-aws-ta-setup` |
| 1910 | `Splunk_TA_oracle` | 5.0.0 | 0 | `splunk-database-ta-setup` |
| 1928 | `Splunk_TA_snow` | 11.3.0 | 4 | `splunk-servicenow-ta-setup` |
| 2648 | `Splunk_TA_microsoft-sqlserver` | 3.1.0 | 0 | `splunk-database-ta-setup` |
| 2679 | `Splunk_TA_box` | 5.0.1 | 3 | `splunk-box-ta-setup` |
| 2680 | `Splunk_TA_f5-bigip` | 7.0.1 | 3 | `splunk-syslog-web-proxy-ta-setup` |
| 2686 | `splunk_app_db_connect` | 4.4.0 | 6 | `splunk-db-connect-setup` |
| 2729 | `Splunk_TA_microsoft-scom` | 4.5.2 | 2 | `splunk-microsoft-scom-ta-setup` |
| 2731 | `Splunk_TA_cisco-ucs` | 5.0.0 | 3 | `cisco-ucs-ta-setup` |
| 2758 | `Splunk_TA_bluecoat-proxysg` | 3.9.0 | 1 | `splunk-syslog-web-proxy-ta-setup` |
| 2770 | `Splunk_TA_citrix-netscaler` | 8.2.5 | 2 | `splunk-syslog-web-proxy-ta-setup` |
| 2772 | `Splunk_TA_symantec-ep` | 4.1.0 | 1 | `splunk-security-appliance-ta-setup` |
| 2790 | `Splunk_TA_bit9-carbonblack` | 3.0.1 | 1 | `splunk-security-appliance-ta-setup` |
| 2848 | `Splunk_TA_mysql` | 3.2.0 | 0 | `splunk-database-ta-setup` |
| 2881 | `Splunk_SA_Scientific_Python_darwin_x86_64` | 4.3.6 | 0 | `splunk-ai-ml-toolkit-setup` |
| 2882 | `Splunk_SA_Scientific_Python_linux_x86_64` | 4.3.6 | 0 | `splunk-ai-ml-toolkit-setup` |
| 2883 | `Splunk_SA_Scientific_Python_windows_x86_64` | 4.3.6 | 0 | `splunk-ai-ml-toolkit-setup` |
| 2884 | `Splunk_SA_Scientific_Python_linux_x86` | 1.3 | 0 | `splunk-ai-ml-toolkit-setup` |
| 2891 | `Splunk_TA_cyberark` | 2.0.0 | 0 | `splunk-cyberark-ta-setup` |
| 2911 | `Splunk_TA_tomcat` | 4.0.4 | 2 | `splunk-syslog-web-proxy-ta-setup` |
| 2934 | `Splunk_TA_infoblox` | 2.2.1 | 0 | `splunk-syslog-web-proxy-ta-setup` |
| 2958 | `Splunk_TA_rsa-securid` | 1.5.0 | 0 | `splunk-rsa-securid-ta-setup` |
| 2965 | `Splunk_TA_squid` | 2.1.0 | 0 | `splunk-syslog-web-proxy-ta-setup` |
| 2966 | `Splunk_TA_websense-cg` | 1.1.0 | 0 | `splunk-syslog-web-proxy-ta-setup` |
| 3088 | `Splunk_TA_google-cloudplatform` | 5.2.0 | 2 | `splunk-observability-gcp-integration` |
| 3110 | `Splunk_TA_microsoft-cloudservices` | 6.3.5 | 6 | `splunk-observability-azure-integration` |
| 3135 | `Splunk_TA_haproxy` | 2.0.0 | 0 | `splunk-syslog-web-proxy-ta-setup` |
| 3172 | `ssl_checker` | 4.3.0 | 1 | `splunk-platform-pki-setup` |
| 3185 | `Splunk_TA_microsoft-iis` | 2.0.0 | 1 | `splunk-syslog-web-proxy-ta-setup` |
| 3186 | `Splunk_TA_apache` | 3.0.0 | 0 | `splunk-syslog-web-proxy-ta-setup` |
| 3215 | `Splunk_TA_vmware` | 4.2.2 | 1 | `splunk-vmware-ta-setup` |
| 3225 | `TA-Exchange-ClientAccess` | 4.1.1 | 0 | `splunk-microsoft-exchange-ta-setup` |
| 3258 | `Splunk_TA_nginx` | 3.3.2 | 1 | `splunk-syslog-web-proxy-ta-setup` |
| 3412 | `Splunk_TA_linux` | 2.1.1 | 0 | `splunk-supported-addons-setup` |
| 3418 | `Splunk_TA_ontap` | 3.2.1 | 1 | `splunk-netapp-ontap-ta-setup` |
| 3449 | `DA-ESS-ContentUpdate` | 6.13.0 | 7 | `splunk-security-content-update-setup` |
| 3471 | `Splunk_TA_AppDynamics` | 3.3.1 | 10 | `cisco-appdynamics-setup` |
| 3549 | `Splunk_TA_salesforce` | 7.0.2 | 4 | `splunk-salesforce-ta-setup` |
| 4055 | `splunk_ta_o365` | 6.1.2 | 2 | `splunk-microsoft-cloud-setup` |
| 4603 | `splunk_health_assistant_addon` | 2026.11.2 | 0 | `splunk-platform-pki-setup` |
| 4886 | `TA-splunk-add-on-for-victorops` | 2.1.0 | 12 | `splunk-oncall-setup` |
| 5089 | `Splunk_TA_vmware_inframon` | 5.0.2 | 1 | `splunk-vmware-ta-setup` |
| 5160 | `Splunk_TA_cyberark_epm` | 5.0.1 | 3 | `splunk-cyberark-ta-setup` |
| 5210 | `Splunk_TA_rsa_securid_cas` | 1.2.3 | 2 | `splunk-rsa-securid-ta-setup` |
| 5234 | `Splunk_TA_stream_wire_data` | 8.1.7 | 0 | `splunk-stream-setup` |
| 5238 | `Splunk_TA_stream` | 8.1.8 | 0 | `splunk-stream-setup` |
| 5247 | `splunk_ta_sim` | 1.3.2 | 4 | `splunk-observability-cloud-integration-setup` |
| 5478 | `Splunk_TA_checkpoint_log_exporter` | 1.2.1 | 0 | `splunk-syslog-web-proxy-ta-setup` |
| 5556 | `Splunk_TA_Google_Workspace` | 5.1.0 | 3 | `splunk-google-workspace-ta-setup` |
| 5580 | `Splunk_TA_cisco_meraki` | 3.5.10 | 48 | `cisco-meraki-ta-setup` |
| 5608 | `sa_ssm` | 1.1.0 | 13 | `splunk-observability-cloud-integration-setup` |
| 5615 | `TA-ONTAP-FieldExtractions` | 3.0.3 | 2 | `splunk-netapp-ontap-ta-setup` |
| 5616 | `SA-ONTAPIndex` | 3.0.3 | 0 | `splunk-netapp-ontap-ta-setup` |
| 5663 | `SA-ExchangeIndex` | 4.0.4 | 0 | `splunk-microsoft-exchange-ta-setup` |
| 5709 | `Splunk_TA_microsoft_sysmon` | 5.0.2 | 0 | `splunk-sysmon-ta-setup` |
| 6149 | `Splunk_JDBC_redshift` | 1.2.3 | 0 | `splunk-db-connect-setup` |
| 6150 | `Splunk_JDBC_mssql` | 1.3.2 | 0 | `splunk-db-connect-setup` |
| 6151 | `Splunk_JDBC_oracle` | 2.2.2 | 0 | `splunk-db-connect-setup` |
| 6152 | `Splunk_JDBC_postgress` | 1.2.2 | 0 | `splunk-db-connect-setup` |
| 6153 | `Splunk_JDBC_snowflake` | 1.2.4 | 0 | `splunk-db-connect-setup` |
| 6154 | `Splunk_JDBC_mysql` | 1.1.3 | 0 | `splunk-db-connect-setup` |
| 6207 | `Splunk_TA_MS_Security` | 5.1.0 | 3 | `splunk-microsoft-security-ta-setup` |
| 6254 | `Splunk_TA_github` | 4.0.2 | 3 | `splunk-github-ta-setup` |
| 6332 | `Splunk_JDBC_db2` | 1.1.1 | 0 | `splunk-db-connect-setup` |
| 6553 | `Splunk_TA_okta_identity_cloud` | 5.1.1 | 5 | `splunk-okta-ta-setup` |
| 6785 | `Splunk_SA_Scientific_Python_darwin_arm64` | 4.3.6 | 0 | `splunk-ai-ml-toolkit-setup` |
| 6841 | `ocsf_cim_addon_for_splunk` | 1.1.0 | 1 | `splunk-data-source-readiness-doctor` |
| 6872 | `splunk_app_stream_ipfix_cisco_hsl` | 4.0.0 | 1 | `cisco-catalyst-enhanced-netflow-setup` |
| 6999 | `Splunk_TA_SAA` | 1.3.2 | 4 | `splunk-attack-analyzer-setup` |
| 7095 | `Splunk_JDBC_mongodb` | 1.3.0 | 0 | `splunk-db-connect-setup` |
| 7125 | `Splunk_TA_otel` | 0.167.0 | 0 | `splunk-observability-otel-collector-setup` |
| 7214 | `Splunk_TA_ari_win` | 1.2.0 | 0 | `splunk-asset-risk-intelligence-setup` |
| 7404 | `CiscoSecurityCloud` | 4.2.0 | 26 | `cisco-security-cloud-setup` |
| 7416 | `Splunk_TA_ari_linux` | 1.2.0 | 0 | `splunk-asset-risk-intelligence-setup` |
| 7417 | `Splunk_TA_ari_mac` | 1.2.0 | 0 | `splunk-asset-risk-intelligence-setup` |
| 7538 | `TA_cisco_catalyst` | 4.0.80 | 4 | `cisco-catalyst-ta-setup` |
| 7569 | `TA-cisco-cloud-security-addon` | 1.0.57 | 4 | `cisco-secure-access-setup` |
| 7828 | `Splunk_TA_Cisco_Intersight` | 3.3.1 | 17 | `cisco-intersight-setup` |
| 8133 | `Splunk_JDBC_athena` | 1.0.2 | 0 | `splunk-db-connect-setup` |
| 8365 | `ta_cisco_webex_add_on_for_splunk` | 1.6.1 | 3 | `cisco-webex-setup` |
| 8485 | `ta_cisco_spaces` | 2.0.20 | 4 | `cisco-spaces-setup` |
| 8698 | `Splunk_TA_otel_linux_x86_64` | 0.167.0 | 0 | `splunk-observability-otel-collector-setup` |
| 8699 | `Splunk_TA_otel_windows_x86_64` | 0.167.0 | 0 | `splunk-observability-otel-collector-setup` |
| 8704 | `splunk-connect-for-otlp` | 0.167.0 | 0 | `splunk-connect-for-otlp-setup` |

## Additional isolated runs

A [separate extraction test](../tests/test_local_splunk_extractions.py)
loaded reviewed `props.conf` and `transforms.conf` rules without optional
CSV lookups. A raw ASA connection event produced message ID 302013 and
log level 6. Apache, NGINX and Squid each produced the expected client
address, HTTP status, method and request or URL. This covers one input
format per package. The pivot and dashboard tests used separate fixtures.

For Cisco Enterprise Networking 4.0.80 the extraction test staged the
`cisco:sdwan:custom` JSON parser. The skill's BFD search returned one row
each for summary, synchronized sessions and history from the same device.
It excluded a fourth, unrelated API event. The test substitutes the lab
index and host. It does not contact a controller or verify historical events.

The GitHub 4.0.2 collector sent the expected bearer header to a mock API,
followed a next-page cursor and resumed after an injected failure. Two
synthetic events were emitted across both runs. The harness retained
checkpoint state in memory between collector instances. It did not exercise
persistent Splunk storage, live GitHub authentication or migration from
4.0.0. Separate loopback tests cover the Observability trace client’s
response to HTTP 404 and 429 and rejection of a mismatched trace ID.
Other vendors’ collectors still need their own tests.

The distributed tests used separate internal Docker networks with no
published ports or host gateway. Each topology used fresh credentials
and rendered configuration. These tests did not simulate failover.

| Topology | Evidence |
| --- | --- |
| Indexer manager and two peers | One synthetic event was searchable. After a hot bucket roll, both peers held a complete, searchable copy of the test bucket. |
| Deployer and three search heads | The elected captain reported initialized and ready. All three members reported Up. The test supplied member management URIs and replication ports during initialization. |
| Deployment server and client | The client enrolled, received the test app and reported version 1.0.0. The live deployment server validator passed. |

## Premium package validation

The user supplied current archives after earlier Splunkbase downloads
returned HTTP 403. Both packages matched their publisher SHA-256 values.
The [separate lab test](../tests/test_local_splunk_premium.py) checked the
installer's archive inspection and read back all 20 app identities and 178
XML views through Splunk REST with zero mismatches. These counts are outside
the 90 add-ons and 245 views reported above.

| Package | Build | App roots | XML views | Archive SHA-256 |
| --- | ---: | ---: | ---: | --- |
| Enterprise Security 8.9.0 (263) | 316325 | 1 | 82 | `d1e28c26c3088d4570bb1c0d63118a97d4f0994d48b7f32c662cce1084229d2a` |
| ITSI 5.0.3 (1841) | 121206 | 19 | 96 | `87d55ae8eb854893b18fbd2c863641054238eebd456c9a6c87299653b772b219` |

Offline tests extracted `Splunk_TA_ForIndexers-8.9.0-316325.spl` through
both generator paths, checked Exposure Analytics indexes, and classified
the ES configuration families. ITSI checks confirmed that the archive
includes REST, event management and content-pack handlers.

Only the ES outer app and the 19 ITSI roots were staged. Each ITSI member
was checked against its own launcher version. The lab did not execute
vendor scripts or install ES nested components. See the
[reproduction steps](../CONTRIBUTING.md#premium-package-validation).

## Remaining deployment evidence

Licensed installation, post-install operations, live configuration, data
collection and populated dashboards still require suitable test deployments.
No isolated SOAR instance was available.

The [workflow ledger](../SPLUNK_ENTERPRISE_10_6_VALIDATION_LEDGER.md)
records 10.6.2.5 separately from the
[10.6.0.5 observations](../skills/shared/references/splunk_enterprise_10_6_validation_evidence.json).
A help check alone leaves the workflow pending. A partial result applies
only to the checks described here. External credentials, operating systems,
collectors and licensed environments are still needed where applicable.
Follow the [TA completion gate](../skills/shared/ta_completion_gate.md)
before declaring any deployment complete.
