# Splunkbase Alternate Handoff Review (2026-12-19)

This is a review-only check of four legacy or alternate glossary handoffs:
Cisco ISE, Cisco FireSIGHT, CrowdStrike FDR, and Amazon Kinesis Firehose. Public
listing metadata was checked from Splunkbase, then the selected release was
downloaded with `skills/shared/scripts/download_splunkbase_package.sh` and
extracted with the repository safe extractor. No package was installed, and no
skill or reviewed pin was changed.

The ignored review cache and extraction trees are under
`splunk-ta/_unpacked/legacy-handoffs-2026-12-19/<id>/cache` and
`splunk-ta/_unpacked/legacy-handoffs-2026-12-19/<id>/extracted`.

## Findings

| ID | Package / selected release | Public package status | Archive SHA-256 | Static input/view check | Handoff decision |
| --- | --- | --- | --- | --- | --- |
| [1915](https://splunkbase.splunk.com/app/1915) | Splunk Add-on for Cisco Identity Services, `5.0.1` | Splunk-supported; Enterprise and Cloud; simple/app-management install paths | `4ece73ae658a76d2141b562c3e30a1a9dbbfbbdd2f30091fc8ce716f5c28865b` | 29 archive members; no `inputs.conf`; one view, `cisco_ise_dashboard.xml`; parser/CIM props and macros present | Keep Cisco ISE routed through the existing Catalyst workflow for collection. Treat 1915 as a distinct parser/dashboard alternative requiring separate transport, CIM, and migration qualification before adoption. |
| [1808](https://splunkbase.splunk.com/app/1808) | Splunk Add-on for Cisco FireSIGHT, `3.3.2` | Historical Splunk package; Enterprise-only; Splunkbase rejects single and distributed installation | `0330d49cd45c9f62ae7190733f461a3577b0d8bc2e946c821441fdb0faf9d200` | 47 archive members; no `inputs.conf` or views; 10 props headers covering `sourcefire`, `snort`, `estreamer`, and Cisco sourcefire syslog variants | Retain as a parser-only legacy handoff. It does not collect eStreamer data; use the modern Cisco Secure Firewall/eStreamer route and qualify sourcetype compatibility separately. |
| [5579](https://splunkbase.splunk.com/app/5579) | Splunk Add-on for CrowdStrike FDR, `3.2.0` | Splunk-supported; Enterprise and Cloud; simple/app-management install paths | `78ab6b4e4869c4305b70a53239a395b1c4e08a9441437ba5c9b46b952d26262e` | 5,350 archive members; `default/inputs.conf` plus `README/inputs.conf.spec` (six input families); three views (`dashboard.xml`, `inputs.xml`, `configuration.xml`); one saved search | Keep CrowdStrike FDR routed through `splunk-cloud-data-manager-setup` for Cloud/Data Manager handoff. The package is a real input-owning TA, so completion still requires the selected S3/SQS or managed-consumer path, index/source-type checks, and dashboard evidence. |
| [3719](https://splunkbase.splunk.com/app/3719) | Splunk Add-on for Amazon Kinesis Firehose, `1.3.2` | Legacy Enterprise-only package; Splunkbase rejects single and distributed installation; the Firehose capability is now merged into the AWS add-on | `ac620ccd4ca7c1ea4cff650b7b2fd3de0028824c4cec1ac958c731cf2704fc1f` | 47 archive members; no `inputs.conf` or views; 13 props headers for Firehose, CloudWatch, CloudTrail, GuardDuty, Security Hub, and Access Analyzer sourcetypes | Do not add a standalone install route. Keep the existing `splunk-amazon-kinesis-firehose-setup` HEC/Firehose transport workflow and route parser knowledge to the current Splunk Add-on for AWS; do not claim 1.3.2 is a supported Cloud package. |

## Package evidence details

The helper verified extracted app roots and package-version metadata for all four
archives. Archive filenames were:

- `splunk-add-on-for-cisco-identity-services_501.spl`
- `splunk-add-on-for-cisco-firesight_332.tgz`
- `splunk-add-on-for-crowdstrike-fdr_320.spl`
- `splunk-add-on-for-amazon-kinesis-firehose_132.tgz`

The FireSIGHT and Kinesis packages have no collection inputs in the inspected
archives; their source-type knowledge must not be mistaken for an active
collector. CrowdStrike FDR is different: its six input families include
`fdr_s3bucket_monitor_service`, `simple_consumer_input`, `sqs_based_manager`,
and `managed_consumer_input`, so a selected FDR deployment needs an explicit
input-mode completion gate.

Public references: [Cisco ISE listing](https://splunkbase.splunk.com/app/1915),
[Cisco FireSIGHT listing](https://splunkbase.splunk.com/app/1808),
[CrowdStrike FDR listing](https://splunkbase.splunk.com/app/5579), and
[Kinesis Firehose listing](https://splunkbase.splunk.com/app/3719). Splunk's
current [AWS add-on documentation](https://splunk.github.io/splunk-add-on-for-amazon-web-services/)
documents Kinesis Firehose as a supported AWS ingestion path, while the legacy
1.3.2 package remains an Enterprise-only, install-rejected artifact.
