# Splunk add-on version drift review

> **December 19 update.** The [current registry](../skills/shared/app_registry.json)
> now selects the inspected listing releases for all 90 registered add-ons.
> Pin decisions below describe the earlier review. See the
> [10.6.2.5 results](enterprise-10.6.2.5-local-validation.md) for validation scope.

Date: 2026-12-19

This review covers the 50 registered add-ons whose current public Splunkbase
listing version differs from the repository's reviewed pin. The comparison is
from `docs/splunkbase-addon-archive-inventory-2026-12-18.json`; current release
metadata and release notes were checked against both the public Splunkbase v2
records captured in the same audit and the public v1 release endpoint
`/api/v1/app/<id>/release/`. The review does not advance pins. A listing version
is evidence for review, not permission to replace a package contract.

## Findings

The current listing metadata often reports Splunk 10.5 compatibility, but that
fact applies to the public listing release and does not establish compatibility
of the repository's held pin, nor does it authorize a pin change. The largest
risks are major-version jumps, packages with runtime or dependency changes,
and Cisco packages whose wrappers intentionally fail closed around their
reviewed pins. The following releases deserve first review because the v1/v2
release notes describe a security, runtime, dependency, or material feature
change:

- F5 BIG-IP 7.0.1 (2680): vulnerability remediation and future-version
  compatibility.
- Python for Scientific Computing 4.3.6 (2881, 2882, 2883, 6785): LiteLLM and
  brotli updates explicitly described as vulnerability fixes.
- SCOM 4.5.2 (2729): removes the bundled Requests library and uses Splunk's
  library.
- DB Connect 4.4.0 (2686): Java 25 runtime support and performance changes.
- Redshift JDBC 1.2.3 (6149) and Athena JDBC 1.0.2 (8133): JDBC driver and
  dependency updates.
- ServiceNow 11.3.0 (1928): Brazil support and certifi remediation.
- AppDynamics 3.3.1 (3471): optional controller account-name behavior; the
  topology input remains present in both the held 3.3.0 and current 3.3.1
  package, so it is not treated as a new 3.3.1 feature here.
- Intersight 3.3.1 (7828): physical disk, SSD I/O, SMART health and drive
  status metrics.
- Cisco Security Cloud 4.2.0 (7404): AI Agents dashboard coverage.
- Cisco Enterprise Networking 4.0.80 (7538) and NetFlow 4.0.0 (6872): major
  product-family and feature changes.
- Google Workspace 5.1.0 (5556), Microsoft Security 5.1.0 (6207), and Windows
  12.0.0 (742): major-version changes that require input, permission, and
  dashboard migration checks.

These should be tested against the corresponding skill's rendered inputs,
validation, and completion gate before any pin changes. A minor-version
increment alone does not establish low risk. For current
listing releases 742, 833, 1876, 1910, 2772, 2934, 3088, 3110, 3549, 4055,
4603, 5234, 5709, 6207, 6254 and 6553, the public v1 `release_notes` field is
empty; this review makes no semantic claim about those releases beyond their
version, hash and compatibility metadata. The other rows have a release-note
claim recorded in the public v1/v2 metadata and still require package-level
verification.

## Release-history limitations

The public v1 release endpoint did not contain seven held pins at the time of
review: 2934 `2.2.0`, 3088 `5.1.1`, 3449 `6.4.0`, 5160 `5.0.0`, 5478 `1.2.0`,
6254 `4.0.0`, and 8704 `0.4.1`. Their current listing releases are present, but
the endpoint cannot prove the transition from those exact held pins. Treat
these as missing-history cases: locate a trustworthy copy of each reviewed
archive before comparing it with the current archive, and do not infer
intermediate changes from the version number. For all other drift rows, both the held pin and current listing
version were present in the v1 release list, although an empty release-notes
field still limits semantic conclusions.

## Concrete current-release notes

The following are the concrete claims present in the v1/v2 `release_notes`
field. They are recorded here so a blank or marketing-only note is not treated
as an inferred feature delta:

- 1621 8.9.0 links to the CIM 8.9 release notes; the API record does not repeat the changes inline.
- 1928 11.3.0 adds ServiceNow Brazil and remediates a certifi vulnerability.
- 2680 7.0.1 addresses vulnerabilities and future Splunk compatibility.
- 2686 4.4.0 adds Java 25 runtime support, DBX performance/retry changes and MCP database tools.
- 2729 4.5.2 removes the bundled Requests library.
- 2790 3.0.1 fixes Carbon Black CIM Change and inbound-network mappings.
- 2881, 2882, 2883 and 6785 4.3.6 update LiteLLM and brotli-python for vulnerabilities.
- 2891 2.0.0 improves CIM compatibility, event parsing and CyberArk EPV/PTA mappings.
- 3172 4.3.0 modernizes Python 3.9/10.x behavior, certificate handling and path discovery.
- 3215 4.2.2 improves VMware TLS hostname/certificate verification and includes upgrade prerequisites.
- 3449 6.13.0 links to Security Content GitHub and release notes; the API record does not enumerate content changes inline.
- 3471 3.3.1 adds an optional AppDynamics controller Account Name override.
  The topology input is present in both the held 3.3.0 and current 3.3.1
  package, so this review does not attribute topology to 3.3.1 alone.
- 5089 5.0.2 improves VMware Metrics TLS verification and rejects plaintext HTTP management URLs.
- 5160 5.0.1 removes the hardcoded CyberArk EPM REST API version and improves account validation messages.
- 5238 8.1.8 explicitly says the add-on had no changes; changes apply to the Stream app.
- 5247 1.3.2 links to Infrastructure Monitoring release notes; no inline change list is present.
- 5478 1.2.1 fixes Check Point URL filtering/CIM action mapping and anti-malware source mapping.
- 5556 5.1.0 adds Google Meet and Secure LDAP audit collection through the Activity input.
- 5580 3.5.10 adds Meraki collection-health, diagnostics and API-catalog metadata improvements.
- 6149 1.2.3 upgrades the Redshift JDBC driver to 2.2.8.
- 6872 4.0.0 aligns the NetFlow package with the Cisco Enterprise Networking family and renames the package.
- 6999 1.3.2 reports dependency updates without naming the dependency.
- 7125, 8698 and 8699 0.167.0 point to the Splunk OpenTelemetry Collector 0.167.0 release notes rather than listing changes inline.
- 7404 4.2.0 adds the Cisco Security Cloud AI Agents dashboard tab and faster input setup.
- 7538 4.0.80 adds Cisco SD-WAN IPS rule descriptions in NetFlow and related UTD mapping behavior.
- 7828 3.3.1 adds physical-disk metrics, insights and dashboards.
- 8133 1.0.2 upgrades the Athena JDBC driver to 3.8.1 with BOM dependencies.
- 8365 1.6.1 updates `httplib2` to a safer version.
- 8704 0.167.0 points to the Splunk Connect for OTLP 0.167.0 release notes.

Current listing notes are empty for IDs 742, 833, 1876, 1910, 2772, 2934,
3088, 3110, 3549, 4055, 4603, 5234, 5709, 6207, 6254 and 6553. Their
dispositions therefore remain evidence-gathering holds or low-priority review
candidates, not claims about specific product changes.

## Static comparison of retained packages

Forty-three held releases were downloaded and safely extracted alongside the
current listing archives. The [machine-readable comparison](splunkbase-addon-version-differences-2026-12-19.json)
records configuration-file changes, input-stanza additions/removals, view and
panel changes, and the locally calculated held-archive digests. Reproduce it
while the ignored review cache is available with
`python3 skills/shared/scripts/compare_addon_reviewed_releases.py`.

The listing archives' SHA-256 values were checked against publisher metadata in
the earlier inventory. Only the Windows 11.0.2 held archive's digest was also
matched to publisher metadata; the other 42 historical digests are local
fingerprints, not independently verified publisher digests. Seven held
releases were absent from the public v1 list and could not be compared.

The comparison found added or removed input stanza names in three packages and
added or removed view/panel files in six. For example, Cisco Security Cloud
4.2.0 adds the JSON syslog stanza; Cisco Enterprise Networking 4.0.80 adds
multiple ISE, Catalyst and SD-WAN stanzas and removes a health view file; and
Intersight 3.3.1 adds two disk views. AppDynamics 3.3.0 already ships topology:
its topology specification and collector match 3.3.1, while the 3.3.0 REST
handler applies a narrower index-name rule. The wrapper now supports explicit
topology setup for either inspected release and preserves the existing 3.3.0
`all` behavior.

File-name and stanza comparisons do not inspect every handler, dependency,
saved-search semantic change or deployment topology. A missing stanza-name
delta does not mean an input is unchanged, and none of these comparisons
qualifies a new pin or proves live ingestion and dashboard behavior.

## Package disposition

`Review candidate` means the version is a reasonable next review target after
package extraction and focused regression. `Hold` means the package requires a
compatibility or migration decision before its pin can move. `Security/runtime
priority` means it should be reviewed first, but is not automatically approved.

| ID | Package | Reviewed pin → listing | Owning skill | Disposition |
| --- | --- | --- | --- | --- |
| [742](https://splunkbase.splunk.com/app/742/) | Splunk Add-on for Microsoft Windows | `11.0.2` → `12.0.0` | splunk-windows-ta-setup | Hold: major version; migration and dashboard review |
| [833](https://splunkbase.splunk.com/app/833/) | Splunk Add-on for Unix and Linux | `10.3.3` → `10.4.0` | splunk-supported-addons-setup | Review candidate |
| [1621](https://splunkbase.splunk.com/app/1621/) | Splunk Common Information Model (CIM) | `8.5.0` → `8.9.0` | splunk-cim-data-model-setup | Hold: CIM compatibility and dependent content review |
| [1876](https://splunkbase.splunk.com/app/1876/) | Splunk Add-on for Amazon Web Services (AWS) | `8.2.2` → `8.3.1` | splunk-aws-ta-setup | Review candidate |
| [1910](https://splunkbase.splunk.com/app/1910/) | Splunk Add-on for Oracle Database | `4.2.0` → `5.0.0` | splunk-database-ta-setup | Hold: major version and DB Connect compatibility |
| [1928](https://splunkbase.splunk.com/app/1928/) | Splunk Add-on for ServiceNow | `11.0.2` → `11.3.0` | splunk-servicenow-ta-setup | Security/runtime priority: certifi and Brazil changes |
| [2680](https://splunkbase.splunk.com/app/2680/) | Splunk Add-on for F5 BIG-IP | `7.0.0` → `7.0.1` | splunk-syslog-web-proxy-ta-setup | Security/runtime priority |
| [2686](https://splunkbase.splunk.com/app/2686/) | Splunk DB Connect | `4.3.0` → `4.4.0` | splunk-db-connect-setup | Security/runtime priority: Java 25/runtime changes |
| [2729](https://splunkbase.splunk.com/app/2729/) | Splunk Add-on for Microsoft SCOM | `4.5.1` → `4.5.2` | splunk-microsoft-scom-ta-setup | Security/runtime priority: Requests dependency change |
| [2772](https://splunkbase.splunk.com/app/2772/) | Splunk Add-on for Symantec Endpoint Protection | `4.0.1` → `4.1.0` | splunk-security-appliance-ta-setup | Review candidate |
| [2790](https://splunkbase.splunk.com/app/2790/) | Splunk Add-on for Carbon Black | `3.0.0` → `3.0.1` | splunk-security-appliance-ta-setup | Review candidate |
| [2881](https://splunkbase.splunk.com/app/2881/), [2882](https://splunkbase.splunk.com/app/2882/), [2883](https://splunkbase.splunk.com/app/2883/), [6785](https://splunkbase.splunk.com/app/6785/) | Python for Scientific Computing, four platforms | `4.3.4` → `4.3.6` | splunk-ai-ml-toolkit-setup | Security/runtime priority: dependency vulnerability fixes |
| [2891](https://splunkbase.splunk.com/app/2891/) | Splunk Add-on for CyberArk | `1.2.0` → `2.0.0` | splunk-cyberark-ta-setup | Hold: major version and CIM/parser migration |
| [2934](https://splunkbase.splunk.com/app/2934/) | Splunk Add-on for Infoblox | `2.2.0` → `2.2.1` | splunk-syslog-web-proxy-ta-setup | Hold: held pin absent from public v1 history |
| [3088](https://splunkbase.splunk.com/app/3088/) | Splunk Add-on for Google Cloud Platform | `5.1.1` → `5.2.0` | splunk-observability-gcp-integration | Hold: held pin absent from public v1 history |
| [3110](https://splunkbase.splunk.com/app/3110/) | Splunk Add-on for Microsoft Cloud Services | `6.3.1` → `6.3.5` | splunk-observability-azure-integration | Review candidate |
| [3172](https://splunkbase.splunk.com/app/3172/) | SSL Certificate Checker | `4.2.0` → `4.3.0` | splunk-platform-pki-setup | Review candidate: Python/runtime modernization |
| [3215](https://splunkbase.splunk.com/app/3215/) | Splunk Add-on for VMware | `4.2.1` → `4.2.2` | splunk-vmware-ta-setup | Security/runtime priority: TLS verification changes |
| [3449](https://splunkbase.splunk.com/app/3449/) | Splunk ES Content Update | `6.4.0` → `6.13.0` | splunk-security-content-update-setup | Hold: held pin absent from public v1 history; content migration and ES regression |
| [3471](https://splunkbase.splunk.com/app/3471/) | Cisco Splunk Add-on for AppDynamics | `3.3.0` → `3.3.1` | cisco-appdynamics-setup | Security/runtime priority: topology/account behavior |
| [3549](https://splunkbase.splunk.com/app/3549/) | Splunk Add-on for Salesforce | `7.0.0` → `7.0.2` | splunk-salesforce-ta-setup | Review candidate |
| [4055](https://splunkbase.splunk.com/app/4055/) | Splunk Add-on for Microsoft Office 365 | `6.1.0` → `6.1.2` | splunk-microsoft-cloud-setup | Review candidate |
| [4603](https://splunkbase.splunk.com/app/4603/) | Splunk Health Assistant Add-on | `2026.5.23` → `2026.11.2` | splunk-platform-pki-setup | Hold: date-versioned release and platform contract |
| [5089](https://splunkbase.splunk.com/app/5089/) | Splunk Add-on for VMware Metrics | `5.0.1` → `5.0.2` | splunk-vmware-ta-setup | Security/runtime priority: TLS verification changes |
| [5160](https://splunkbase.splunk.com/app/5160/) | Splunk Add-on for CyberArk EPM | `5.0.0` → `5.0.1` | splunk-cyberark-ta-setup | Hold: held pin absent from public v1 history; API compatibility fix |
| [5234](https://splunkbase.splunk.com/app/5234/) | Splunk Add-on for Stream Wire Data | `8.1.6` → `8.1.7` | splunk-stream-setup | Review candidate |
| [5238](https://splunkbase.splunk.com/app/5238/) | Splunk Add-on for Stream Forwarders | `8.1.6` → `8.1.8` | splunk-stream-setup | Review candidate; release notes say no forwarder changes |
| [5247](https://splunkbase.splunk.com/app/5247/) | Splunk Infrastructure Monitoring Add-on | `1.3.1` → `1.3.2` | splunk-observability-cloud-integration-setup | Review candidate |
| [5478](https://splunkbase.splunk.com/app/5478/) | Splunk Add-on for Check Point Log Exporter | `1.2.0` → `1.2.1` | splunk-syslog-web-proxy-ta-setup | Hold: held pin absent from public v1 history; CIM mapping fixes |
| [5556](https://splunkbase.splunk.com/app/5556/) | Splunk Add-on for Google Workspace | `4.0.0` → `5.1.0` | splunk-google-workspace-ta-setup | Hold: major version and new Meet input |
| [5580](https://splunkbase.splunk.com/app/5580/) | Cisco Meraki Add-on for Splunk | `3.5.0` → `3.5.10` | cisco-meraki-ta-setup | Review candidate: collection health changes |
| [5709](https://splunkbase.splunk.com/app/5709/) | Splunk Add-on for Sysmon | `5.0.1` → `5.0.2` | splunk-sysmon-ta-setup | Review candidate |
| [6149](https://splunkbase.splunk.com/app/6149/) | Splunk DBX Add-on for RedShift JDBC | `1.2.2` → `1.2.3` | splunk-db-connect-setup | Security/runtime priority: JDBC driver update |
| [6207](https://splunkbase.splunk.com/app/6207/) | Splunk Add-on for Microsoft Security | `4.0.0` → `5.1.0` | splunk-microsoft-security-ta-setup | Hold: major version and input migration |
| [6254](https://splunkbase.splunk.com/app/6254/) | Splunk Add-on for Github | `4.0.0` → `4.0.2` | splunk-github-ta-setup | Hold: held pin absent from public v1 history |
| [6553](https://splunkbase.splunk.com/app/6553/) | Splunk Add-on for Okta Identity Cloud | `5.1.0` → `5.1.1` | splunk-okta-ta-setup | Review candidate |
| [6872](https://splunkbase.splunk.com/app/6872/) | Cisco Enterprise Networking NetFlow Add-on | `2.1.0` → `4.0.0` | cisco-catalyst-enhanced-netflow-setup | Hold: major product-family change |
| [6999](https://splunkbase.splunk.com/app/6999/) | Splunk Add-on for Splunk Attack Analyzer | `1.3.0` → `1.3.2` | splunk-attack-analyzer-setup | Review candidate: dependency updates |
| [7125](https://splunkbase.splunk.com/app/7125/) | Splunk Add-on for OpenTelemetry Collector | `0.158.0` → `0.167.0` | splunk-observability-otel-collector-setup | Review candidate: collector dependency drift |
| [7404](https://splunkbase.splunk.com/app/7404/) | Cisco Security Cloud | `3.6.10` → `4.2.0` | cisco-security-cloud-setup | Hold: major version and AI Agents dashboard |
| [7538](https://splunkbase.splunk.com/app/7538/) | Cisco Enterprise Networking Add-on | `3.2.44` → `4.0.80` | cisco-catalyst-ta-setup | Hold: major version and controller/input migration |
| [7828](https://splunkbase.splunk.com/app/7828/) | Cisco Intersight Add-on | `3.1.1` → `3.3.1` | cisco-intersight-setup | Hold: reviewed pin; disk metrics require full regression |
| [8133](https://splunkbase.splunk.com/app/8133/) | Splunk DBX Add-on for Athena JDBC | `1.0.1` → `1.0.2` | splunk-db-connect-setup | Security/runtime priority: JDBC driver update |
| [8365](https://splunkbase.splunk.com/app/8365/) | Webex Add-on for Splunk | `1.4.3` → `1.6.1` | cisco-webex-setup | Hold: dependency and compatibility review |
| [8698](https://splunkbase.splunk.com/app/8698/), [8699](https://splunkbase.splunk.com/app/8699/) | OpenTelemetry Collector platform packages | `0.158.0` → `0.167.0` | splunk-observability-otel-collector-setup | Review candidate: platform-specific collector regression |
| [8704](https://splunkbase.splunk.com/app/8704/) | Splunk Connect for OTLP | `0.4.1` → `0.167.0` | splunk-connect-for-otlp-setup | Hold: held pin absent from public v1 history; very large version jump and topology/config migration |

## Required evidence before changing a pin

For each candidate, extract the candidate archive, compare `app.conf`, input
stanzas, permissions, Python/runtime dependencies, and shipped views with the
reviewed pin, then run the owning skill's tests and validation matrix. For
security/runtime candidates, record the release-note change and dependency
reason. For major Cisco and platform packages, test rendered configuration,
version gates, and backwards compatibility before changing the registry pin.

The existing registry and archive audit continue to enforce the reviewed pins;
this document is a disposition ledger, not an automatic upgrade request.
