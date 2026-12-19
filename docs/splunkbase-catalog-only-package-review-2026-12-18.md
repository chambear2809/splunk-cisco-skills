# Catalog-only Splunk Supported Add-on package evidence

Date: 2026-12-18

Websense DLP was identified and inspected on 2026-12-19 (UTC).

Archives were resolved through `get_splunkbase_release_metadata` and downloaded
with `skills/shared/scripts/download_splunkbase_package.sh`. Extraction used
`safe_extract_tar.py`; no package was installed or executed.

| Splunkbase ID | Package/version | SHA-256 | Inputs observed | Shipped views/dashboards |
| --- | --- | --- | --- | --- |
| 3087 | Splunk_TA_remedy 5.7.2 | `6b189eb91a1afadea1f857982d6061ee088bdc7f01b1dfe219fd8f557b415b40` | `remedy_input` modular input; account, form type/name, include/exclude properties, timefield, qualification, checkpoint, index | `inputs.xml`, `configuration.xml`; no dashboard view |
| 2789 | Splunk_TA_ibm-was 6.0.0 | `97ef81ca3c3de2bf8a153141df7d6ae2e14ce09497d0b76cdde9d1e95ba60c6f` | `ibm_was`/`ibm_was://was_data_input`; 50 monitor stanzas covering 24 `ibm:was:*` log sourcetypes (including SystemOut/SystemErr, HTTP, FFDC, GC, profile/server lifecycle logs) | No `default/data/ui/views` directory |
| 2647 | Splunk_TA_jmx 6.0.5 | `ffaef8b31c17f61e6d9ffccc93c4e2c0caa19544699786a5bfb6f22a6dcef2b6` | `jmx` and `ibm_was_jmx`; config file, optional config dir, polling frequency; sourcetype `jmx` | `inputs.xml`, `configuration.xml`; no dashboard view |
| 2954 | Splunk_TA_jboss 4.0.3 | `164a64515e6dcde0418b964471e58ea9a6d7a1c3c4ff350a421dcc04c4d72cf3` | `jboss` and `jboss://dumpAllThreads`; JMX MBean operation, params/signature, split_array, duration, required account; sourcetype `jboss:jmx` | `inputs.xml`, `configuration.xml`; no dashboard view |
| 6211 | Splunk_TA_Jira_Cloud 2.6.0 | `c135c6647e9db044e9edcc246f7b15f9d1fafdbded994283390932f2db4bd197` | `jira_cloud_input` (60s), `jira_cloud_issues_input` (300s, updated), `jira_cloud_users_input` (86400s); API-token account, project/include/exclude/filter/checkpoint controls | `dashboard.xml`, `inputs.xml`, `configuration.xml` |
| 6371 | Splunk_TA_Jira_Data_Center 1.1.0 | `ad1873e567bdafae92e703f92475041fb7fb74e926be27b223703e3944f77564` | 6 local monitor stanzas under `/opt/atlassian/jira/logs` and `/var/atlassian/application-data/jira/log`; exact sourcetypes `jira:datacenter:log`, `jira:datacenter:security:log`, `jira:datacenter:audit:log` | `overview.xml` |
| 2808 | Splunk_TA_ossec 4.1.0 | `1a95ecdd7191ac8943e8be96e301c534bd9e0fb5780371d74d342dab17207cef` | No default input; `ossec` props. Listing describes syslog alerts, excluding daemon, agent and active response logs. | No shipped views |
| 1854 | Splunk_TA_sophos 3.4.0 | `9c8777526369c89661f936867b43b0aabd8d7a3773065f8ccff89a7b458c6fa7` | Disabled Windows Event Log and selected Sophos Endpoint Security file monitor stanzas | No shipped views |
| 1836 | Splunk_TA_emc-vnx 1.2.0 | `f3d239cf421dda66658d7351898d1d6943bb82e69fcf70d82112ee48a91e680d` | Splunkbase marks this historical package archived and unsupported. Its vnx_data_loader modular input covers VNX performance and inventory; review source credentials and collection placement. | Nine shipped panels; no dashboard view in the inspected archive. |
| 2874 | Splunk_TA_imperva-waf 1.1.0 | `6f9c0838de5ce79eb537121e7d8a8b98c350166c874e6f6f9539e4a345526461` | Splunkbase marks this historical package archived and unsupported. Configure syslog separately and review imperva:waf and CEF sourcetypes. | No shipped views or panels in the inspected archive. |
| 2876 | Splunk_TA_isc-bind 2.0.0 | `2eaa5b5e8052f23037a77bba821b310a9f367072225864d8b85641972de0a91a` | Splunkbase marks this historical package archived and unsupported. Configure BIND log collection separately; props include isc:bind:query, queryerror, lameserver, network and transfer. | No shipped views or panels in the inspected archive. |
| 3010 | Splunk_TA_isc-dhcp 2.0.0Rb0fefae | `64abd3949775bf66673ba69e12e62d8ede223fd7a15ebf83070b65d0e0485aea` | Splunkbase marks this historical package archived and unsupported. Configure DHCP log collection separately using the inspected isc:dhcp sourcetype. | No shipped views or panels in the inspected archive. |
| 5085 | Splunk_TA_mcafee_epo_syslog 1.1.0 | `14422af9c4fa718d9945bbd56ddb8ba71b9c2183f7d3b35bdd5399bd900b91b6` | Splunkbase marks this historical package archived and unsupported. Configure syslog separately and review the mcafee:epo:syslog sourcetype. | No shipped views or panels in the inspected archive. |
| 1819 | Splunk_TA_mcafee 2.2.1 | `9b63cccb2d44222cb36db41f776852263486a2647d8a914d726fda4fd5c87922` | Splunkbase marks this legacy McAfee package do_not_reinstate and unsupported. It contains mcafee:ids parsing for NSP, but must not be treated as a current supported installation choice. | Eight shipped panels; no dashboard view in the inspected archive. |
| 3009 | Splunk_TA_mcafee-wg 2.1.0 | `3b1cc574f54ccd34f39b92d6f323abc5906b88881cee8941bd46a7b5282df8fc` | Splunkbase marks this historical package archived and unsupported. Configure source collection separately and review the mcafee:wg:kv sourcetype. | No shipped views or panels in the inspected archive. |
| 2703 | Splunk_TA_nagios-core 1.2.1 | `73bf67bf492f98433707c156aea1e4467ff072f5b607e44c6d847f0546343e01` | Splunkbase marks this historical package archived and unsupported. It ships database input templates and Nagios Core sourcetypes; review DB Connect and NDOUtils prerequisites. | No shipped views or panels in the inspected archive. |
| 6652 | Splunk_TA_sysmon-for-linux 1.0.0 | `a81835314004837a45bfc800a03cf38d290089ab4169ddd29ec31d4725161b47` | Splunkbase marks this historical package archived and unsupported. It ships journald://sysmon input and sysmon:linux props; verify the journal source and prerequisites before any deployment. | No shipped views or panels in the inspected archive. |
| 9913 | network_intelligence 26.11.0 | `a3de3df3c62764b64dc6640e3f3ac44263deb9b05b7b6c953bc148e23e6cede3` | This application processes indexed events from configured Meraki, Catalyst Center, ThousandEyes and Splunk Connect for SNMP sources; it does not replace their collection inputs. Configure observation and source indexes in the application. | The inspected app ships home, sites, configuration, alerts and unified inventory views. |
| 3029 | Splunk_TA_symantec-dlp 1.1.0 | `996296f4b1c1b8c08df7122930d72d0ae891949f0218e8e6e5c38d22c8c166dd` | Splunkbase marks this historical package archived and unsupported. Configure syslog collection separately and review the symantec:dlp:syslog sourcetype. | No shipped views or panels in the inspected archive. |
| 2956 | Splunk_TA_rsa-dlp 1.0.0 | `b6eb7d3d99b0c50a6293ad5ee383a668ac96c1235366870017c9feb6bddf89d7` | Splunkbase marks this historical package archived and unsupported. The listing describes UDP collection; the inspected archive includes rsa:dlp props. Review source collection and transport before deployment. | Four shipped panels; no dashboard view in the inspected archive. |
| 2955 | Splunk_TA_websense-dlp 1.0.0 | `ae49a74b58054baba55c7e4b86a2115657948459400786b2e4b3fa9faab74e9a` | Splunkbase marks this historical package archived and unsupported. No `inputs.conf` ships; configure Websense DLP syslog separately and use `websense:dlp:system:cef`. | Four shipped panels; no dashboard view in the inspected archive. |

Splunkbase marks both [OSSEC](https://splunkbase.splunk.com/app/2808/) and
[Sophos](https://splunkbase.splunk.com/app/1854/) archived and unsupported.
The Websense DLP, RSA DLP, Symantec DLP and Sysmon for Linux listings and the
eight additional historical listings above are also unsupported; the legacy
McAfee listing is marked `do_not_reinstate`, and the others are archived. These
historical package observations are not recommendations or reviewed pins.
Network Intelligence is a supported application, rather than an add-on; its
collection sources and settings are described in the [official configuration guide](https://help.splunk.com/en/supported-add-ons/splunk-supported-add-ons/network-intelligence-application/configure-splunk-network-intelligence).

## Extraction failures and resolution

The first extraction attempt used guessed app roots for IDs 3087, 2789, 6211,
and 6371 and was correctly rejected by the safe extractor. Archive roots were
then inspected without extraction and retried with the exact roots:

`Splunk_TA_remedy`, `Splunk_TA_ibm-was`, `Splunk_TA_Jira_Cloud`, and
`Splunk_TA_Jira_Data_Center`. All six final extractions passed containment and
package validation. No credentials or tracked files were changed.
