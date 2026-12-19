# Cisco-supported add-on package review

> **December 19 update.** The [current registry](../skills/shared/app_registry.json)
> now selects the inspected listing releases for all 90 registered add-ons.
> Pin decisions below describe the earlier review. See the
> [10.6.2.5 results](enterprise-10.6.2.5-local-validation.md) for validation scope.

On December 18, 2026, the seven current add-on archives were downloaded from
Splunkbase with the repository credential helper and statically extracted for
inspection. SHA-256 identifies the downloaded archive. Existing selected pins
remain unchanged. The December 15 [inventory](cisco-supported-addons-review-2026-12-15.md)
provides the publisher and product scope.

| App | Inspected version | SHA-256 | Findings and remaining qualification |
| --- | --- | --- | --- |
| Meraki 5580 | 3.5.10 | `851652e2bc6bb730e553bacb5837393317182414adaafd4cdaede4fbc498c5bf` | 49 input stanzas and 48 views. Six package-only input families are recorded in the [reference](../skills/cisco-meraki-ta-setup/reference.md). Their automation and live dashboards still need qualification. |
| NetFlow 6872 | 4.0.0 | `94722579e0f120e0b5c93c9eac2873fb94f4749134b08652f578bb398803fc52` | Mapping add-on with a home view and no bundled inputs. Receiver configuration and collection remain separate. The local fallback is bound to the reviewed 2.1.0 pin. |
| Security Cloud 7404 | 4.2.0 | `cf6cb041830c232644927cc8bc1e8053ebd4610eba8f9701def78cf3b19b28c2` | 20 input stanzas and 26 views. The [reference](../skills/cisco-security-cloud-setup/reference.md) records FTD and logging changes. The 4.x migration and custom searches still require qualification. |
| Enterprise Networking 7538 | 4.0.80 | `06c564b7a4b0cd6dbdc191fadb19746f225b481d3ea856e3e3e7bf0a26705e41` | 44 input stanzas and four views. The [reference](../skills/cisco-catalyst-ta-setup/reference.md) inventories new input handlers. Account fields, event types and dashboard behavior need live qualification before advancing the 3.2.44 pin. |
| Secure Access 7569 | 1.0.57 | `1c7811dd49976f4a923321f3c02a0dfd04dca1411d66f4c846750f5dffdf13f9` | The selected version matches the listing. Verify S3 delivery, log versions, parsing, and dashboards against the deployed environment. |
| Intersight 7828 | 3.3.1 | `e09739a0aae624b8fc7563badf35f67e8dfa3de171df5c35634e9ee0228b7e12` | Adds a physical disk metrics input at a 1800-second interval and two disk views. An explicit version-gated input workflow was added. Checkpoint migration and the two dashboard searches require deployment evidence. |
| Spaces 8485 | 2.0.20 | `b98bb349568eeae3df9b27ccedbaca06374386b99dcfcb87e8a2f6456a7fd07e` | One firehose input, three sourcetypes and four views. Health-event diagnostics are version-aware. Validate data, index macros and dashboards in the target. |

Archive contents and mock tests establish package and code behavior. They do
not establish entitlement, actual event ingestion, compatibility of custom
searches, upgrade checkpoints, or shipped dashboard results. The
[TA completion gate](../skills/shared/ta_completion_gate.md) still applies to
each deployment. For Intersight physical disks, use
`--completion --physical-disk-metrics` with the selected index. This checks
both disk views, the matching metric source and the dashboard data model.
Confirm individual panel and account results separately. ESA and WSA also
ship troubleshooting dashboards. Their validators check macro alignment,
view visibility and recent counts for each selected product.
