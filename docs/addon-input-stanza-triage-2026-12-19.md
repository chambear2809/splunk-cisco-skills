# Add-on input-stanza triage

> **December 19 update.** The [current registry](../skills/shared/app_registry.json)
> now selects the inspected listing releases for all 90 registered add-ons.
> Pin decisions below describe the earlier review. See the
> [10.6.2.5 results](enterprise-10.6.2.5-local-validation.md) for validation scope.

This reviews every package with a nonempty
`input_types_not_named_in_owning_skill` in the December 18 static archive
inventory. The names came from package defaults and specs, and are not by
themselves proof of a user-configurable collection workflow. These findings
apply to the inspected listing versions, not automatically to held pins.

| ID | Flag | Disposition and evidence |
| --- | --- | --- |
| 1621 | `batch`, `relaymodaction` | Package CIM spool/action stanzas in `Splunk_SA_CIM/default/inputs.conf`; no new external source collector inferred. |
| 2686 | `dbx_db_input`, `dbx_db_output` | DB Connect package-native names for database input/output work already described by `splunk-db-connect-setup`; lexical difference does not prove the workflow works. |
| 3088 | `google_cloud_*` | The registry owner is an Observability handoff; the individual input families are documented in `splunk-gcp-ta-setup/reference.md`. The held 5.1.1 archive was absent from the public v1 release list during this review. |
| 3110 | `mscs_azure_*`, `mscs_storage_*` | The registry owner is an Observability handoff; the input families are documented in `splunk-microsoft-cloud-setup/reference.md`. |
| 3215 | `ta_vmware_collection_scheduler`, `ta_vmware_collection_worker` | SA-Hydra scheduler/worker stanzas in the VMware bundle. The VMware skill describes vCenter collection and worker placement; it does not establish runtime health. |
| 3225 | `WinHostMon` | Windows host monitoring is covered by `splunk-windows-ta-setup`, a companion rather than the Exchange owning skill. Validate it only when selected. |
| 5089 | `ta_vmware_collection_scheduler_inframon`, `ta_vmware_collection_worker_inframon` | SA-Hydra infrastructure-monitoring scheduler/worker stanzas; verify VMware collector and worker placement separately. |
| 5247 | `sim_modular_input` | The Observability Cloud Integration skill describes the SIM modular input; a text comparison against its owning directory missed the context. |
| 6207 | `batch` | Package `inputs.conf` identifies these as local stash ingestion for updated incidents and associated alerts. Stash alone must not satisfy the source-event completion check. |
| 7404 | `sbg_sfw_json_syslog_input` | Added a version-scoped note to `cisco-security-cloud-setup/reference.md`. Present in inspected 4.2.0, absent from extracted reviewed 3.6.10. The existing wrapper does not configure it. |
| 7569 | `cisco_cloud_security_addon`, `granular_event_processing`, `s3_auto_cronjob` | Added package-specific notes to `cisco-secure-access-setup/reference.md`: the add-on has normal S3 collection and a bounded historical processing input, plus maintenance stanzas. The app-settings wrapper does not configure these add-on inputs. |

Extracted files are in the ignored `splunk-ta/_unpacked/addon-review-2026-12-18/<ID>/extracted/`
directory. The triage closes the inventory's lexical-review task; it does not
claim complete input, migration, dashboard, or live-ingest coverage. Apply the
[completion gate](../skills/shared/ta_completion_gate.md) for each selected
deployment.
