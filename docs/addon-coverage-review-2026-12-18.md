# Repository add-on coverage review

> **December 19 update.** The [current registry](../skills/shared/app_registry.json)
> now selects the inspected listing releases for all 90 registered add-ons.
> Pin decisions below describe the earlier review. See the
> [10.6.2.5 results](enterprise-10.6.2.5-local-validation.md) for validation scope.

The December 18, 2026 review classified all 120 registered Splunkbase packages
using each listing's v2 `app_type`. Ninety are add-ons. All 90 listing-default
archives were downloaded and safely extracted for static inspection. Their
computed SHA-256 values matched the corresponding publisher release metadata.
Fifty listing versions differ from the repository's reviewed pins. This review
does not advance those pins.

The 111 package directories, including the 21 catalog-only packages below,
are retained in the gitignored `splunk-ta/_unpacked/addon-review-2026-12-18/`
directory. Each numeric directory contains its cached archive and extracted
files. Those files are inspection material and must not be treated as installed
or qualified packages.

The [archive inventory](splunkbase-addon-archive-inventory-2026-12-18.csv)
lists versions, hashes, input types, and view counts by package. Its
[JSON evidence](splunkbase-addon-archive-inventory-2026-12-18.json) retains
archive roots and file paths. The [package type snapshot](splunkbase-package-types-2026-12-18.json)
records the classification of all 120 registry IDs. Run
`python3 skills/shared/scripts/audit_addon_archive_inventory.py` to check the
snapshots against the registered package IDs, versions, owners and digests.
The audit checks recorded evidence. It does not contact Splunkbase or prove
that the packages support every configuration.

The inventory compares exact input stanza names with text in the owning skill.
Eleven packages have at least one stanza type not named there. The comparison
is a triage signal. A delegated skill can cover an input even when the primary
skill does not name it, and a name match does not establish working ingestion.
Each flag has now been assessed in the [stanza triage](addon-input-stanza-triage-2026-12-19.md).
Fifty inspected add-on archives contain view or panel files. A configuration
view is not necessarily a data dashboard.

## Coverage improvements

- Windows validation checks the selected event channels and Perfmon objects
  individually. An unselected input is not required for completion. It also
  checks access to the packaged Windows dashboard and recent selected events
  when event channels are requested. The optional DNS debug-log monitor renders disabled.
  Other dashboard panels still require review.
- The syslog/web-proxy workflow renders disabled, reviewable NGINX Plus and F5
  API input stubs alongside its existing file and syslog paths.
- Microsoft Cloud renders disabled stubs for the inspected Azure input
  families, including Event Hub checkpoint configuration. The GCP handoff
  lists the inspected input families and its configuration-only views.
- Exchange renders disabled package-derived Perfmon stubs and includes the
  inspected Exchange source types. Microsoft Security documents additional
  package-observed ATP and stash types. Stash records do not satisfy its
  completion event check.
- AppDynamics can explicitly configure the topology input on inspected 3.3.0
  and 3.3.1 releases. The reviewed 3.3.0 `all` workflow retains its previous input set. The
  Attack Analyzer reference records its observed forensic inputs, alert action
  and shipped views.
- The Supported Add-ons router now includes package-specific guidance for 21
  catalog entries that previously had only a generic install handoff. The
  [separate evidence](splunkbase-catalog-only-package-review-2026-12-18.md)
  covers BMC Remedy, WebSphere, JMX, JBoss, Jira Cloud, Jira Data Center,
  OSSEC, Sophos, EMC VNX, Imperva WAF, ISC BIND, ISC DHCP, McAfee ePO,
  McAfee NSP, McAfee Web Gateway, Nagios Core, RSA DLP, Symantec DLP, Sysmon for Linux,
  Websense DLP and the Network Intelligence application. The fourteen historical packages are unsupported;
  the legacy McAfee package is marked `do_not_reinstate`.
  These packages are not added as reviewed installer pins.
- The Cisco add-on changes and remaining package-specific holds are in the
  [Cisco package review](cisco-addon-package-review-2026-12-18.md).

## December 19 follow-up

All 90 registered add-ons resolve by ID and have package checks in their 48
owning skill references. Six additional references cover related workflows.
The checks distinguish the listing archive from the reviewed pin and identify
observed input stanzas, shipped views and source-specific validation steps.
A regression test compares the references and CSV with the archive inventory.

The [supplemental review](splunkbase-supplemental-package-review-2026-12-19.md)
covers five VMware components, six Cisco collaboration packages, the archived
InfluxDB JDBC driver and a visualization dependency. No standalone Hyper-V
archive was located. The Hyper-V handoff now requires evidence from the
hypervisor and no longer suggests Windows Security events as a readiness test.
The [alternate handoff review](splunkbase-alternate-handoffs-2026-12-19.md)
covers ISE, FireSIGHT, CrowdStrike FDR and Kinesis Firehose.

Two Cisco apps with TA-style names and the Stream companion app were also
extracted and checked separately.

| Splunkbase ID | Inspected release | SHA-256 | Validation |
| --- | --- | --- | --- |
| 1809 | 8.1.8 | `6e3bea77aa33cad1187e6d781db924e3607cbb98a39841f035c98b6e7fa8a8e8` | Review four scripted inputs and 19 views. Check forwarder status and a protocol dashboard against recent captures. |
| 7557 | 1.0.4 | `3a2c0b68ff18baff136bf3bd0f4a95d51220e3a1aef6a2513d2f53e18a7cb706` | Check Talos action history in `talos_logs` against `cim_modactions`. Keep the historical 1.0.3 pin separate. |
| 7719 | 0.9.0 | `2206fe9a288060a0a8d4e780cbba8c56ecd1c18cf53c965b60b505c3524cf6af` | Check ThousandEyes streams, alerts and token refresh separately. Verify the account group lookup and ten packaged views. |

The review covers 131 distinct package IDs including apps and dependencies.
The 43 retained older versions are additional archives for IDs already counted.
The comparison tool reads archive members directly, checks the listing digest
and verifies the expected app root and release in both archives.

## Remaining work

The Supported Add-ons glossary has 21 catalog-only routes. All include
package details and validation instructions. Fourteen historical routes
block installation. The other seven still require operator-approved setup
and source-specific live validation.

For Websense, a [Cisco support article](https://www.cisco.com/c/en/us/support/docs/observability/splunk-platform/splunk-cloud/2/SPLK047306-splunk-add-on-for-websense-not-parsing-dlp-data.html)
describes a parsing change for a particular Forcepoint log format. Verify the
source format before selecting that route. The historical Websense DLP archive
is Splunkbase 2955; the Forcepoint Web Security package is a different add-on.

The latest packages still require source-by-source configuration and migration
review where the selected pin differs. Rendering disabled stubs and listing
source types do not establish complete feature support. Each deployment must
prove the selected input's events and shipped dashboard searches, or document
the absence of an operational dashboard, under the
[TA completion gate](../skills/shared/ta_completion_gate.md). The static
review did not configure or validate a live target.

## December 19 local validation

The [opt-in tests](../CONTRIBUTING.md#local-ta-validation) verified cached
archives for 131 distinct Splunkbase IDs and reproduced the recorded
configuration, input and view differences for 43 historical releases.
The other seven historical comparisons remain unavailable.

On an isolated Splunk Enterprise 10.6.2.5 instance, the gateway validator
rejected completion with only synthetic email data and passed after a web
proxy event arrived. The test used the reviewed ESA 1.8.0 and WSA 5.0.0
app metadata, macros and dashboard XML with local visibility enabled.
It verified searchability, dashboard visibility and macro-scoped event
counts. Full package installation, source collection, parsing and individual
panel results remain outside this test. No production system was used.
