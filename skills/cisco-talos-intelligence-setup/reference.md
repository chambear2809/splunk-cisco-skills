# Cisco Talos Intelligence Package Reference

Source: Cisco Talos Intelligence for Enterprise Security Cloud `1.0.3` package
inspection and Splunk Enterprise Security Cloud docs. A later `1.0.4`
archive was also inspected for release-specific dashboard coverage; the
repo-reviewed/pinned package remains `1.0.3`.

## App

| Splunkbase ID | App | Workloads |
|---|---|---|
| `7557` | `Splunk_TA_Talos_Intelligence` | `_search_heads`, `_indexers` |

## Package Surfaces

| Object | Value |
|---|---|
| Talos API base URL | `https://es-api.talos.cisco.com` |
| REST endpoint | `/servicesNS/nobody/Splunk_TA_Talos_Intelligence/query_reputation` |
| Capability | `get_talos_enrichment` |
| Default account stanza | `Talos_Intelligence_Service` |
| Legacy migrated account stanza | `Talos_URS_Service` |
| Service account field | encrypted `service_account` certificate + RSA private key |

## Support Guardrails

- Supported posture is Splunk Enterprise Security Cloud `7.3.2+`.
- FedRAMP/GovCloud deployments are not supported.
- The setup script runs a support preflight before installing app `7557`.

## Alert Actions

| Action | Purpose |
|---|---|
| `intelligence_collection_from_talos` | Queries Talos reputation and writes events as `talos:<observable_type>` to the configured index |
| `intelligence_enrichment_with_talos` | Enriches notable-event investigation context through ES incident review when available |

Observable types supported by the package code are URL, IP address, and domain.
The pinned SCAN `2026_11_08_0352` catalog expresses the resulting sourcetypes
explicitly as `talos:url`, `talos:ip`, and `talos:domain`. The former aggregate
catalog label `cisco:talos` is not a current event sourcetype and must not be
used for completion searches.

## Threatlist

The packaged `threatlist://talos_intelligence_ip_blacklist` is disabled by
default. Its URL is `https://www.talosintelligence.com/documents/ip-blacklist`.
Enable only when the user explicitly wants the blacklist feed.

## Completion Validation

`validate.sh --completion`/`--strict` fails when service-account provisioning or
its fingerprint is missing. The no-flag validator keeps provisioning-latency
findings as warnings. The pinned 1.0.3 package inspection did not establish a
standalone Talos logs dashboard. The inspected 1.0.4 package adds
`default/data/ui/views/talos_logs.xml` with searches for both
`intelligence_collection_from_talos` and `intelligence_enrichment_with_talos`
in `index=cim_modactions`; for installed 1.0.4+ packages the validator checks
that the `talos_logs` view is visible. Strict validation also requires a
matching action in the last 24 hours. Review both action panels for the
enabled workflows. Do not advance the 1.0.3 pin based on
the 1.0.4 inspection alone.
