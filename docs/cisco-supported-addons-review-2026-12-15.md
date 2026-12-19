# Cisco-supported Splunkbase add-on review

> **December 19 update.** The [current registry](../skills/shared/app_registry.json)
> now selects the inspected listing releases for all 90 registered add-ons.
> Pin decisions below describe the earlier review. See the
> [10.6.2.5 results](enterprise-10.6.2.5-local-validation.md) for validation scope.

Reviewed December 15, 2026. The Cisco Splunkbase publisher search and the
[previous discovery inventory](cisco-splunkbase-audit-2026-11-16/README.md)
identify 11 Cisco-supported listings. Seven are classified as add-ons and four
as apps. All have registry entries. The publisher search does not prove that
unlisted packages or packages under other publisher accounts do not exist.

The live registry audit returned zero findings across 120 tracked apps. This
checks listing and release metadata. It does not qualify package contents or
prove ingestion, dashboards, or live platform compatibility. Versions in this
table are the repository's selected pin and Splunkbase listing default on the
review date. Existing pins remain unchanged pending package and workflow review.

| Splunkbase | Cisco-supported add-on | Selected | Listing default | Feature coverage and remaining work |
| --- | --- | --- | --- | --- |
| [5580](https://splunkbase.splunk.com/app/5580) | Meraki | 3.5.0 | 3.5.10 | Existing API setup covers the reviewed 3.5.0 contract. Confirm 3.5.10 input and dashboard changes. Device syslog requires a separate receiver and event validation. |
| [6872](https://splunkbase.splunk.com/app/6872) | Enterprise Networking NetFlow | 2.1.0 | 4.0.0 | Optional NetFlow/IPFIX companion. Qualify the 4.x package and Stream collector management and authentication before adoption. |
| [7404](https://splunkbase.splunk.com/app/7404) | Security Cloud | 3.6.10 | 4.2.0 | Existing setup targets the 3.x collector. Review 4.x input and FTD sourcetype changes and dependent dashboards and searches. |
| [7538](https://splunkbase.splunk.com/app/7538) | Enterprise Networking | 3.2.44 | 4.0.80 | Catalyst Center, ISE, SD-WAN and Cyber Vision have reviewed workflows. The 4.x report, health, interface and runtime contract is not fully modeled. Inspect the selected inputs and validate onboarding and dashboards before upgrading. |
| [7569](https://splunkbase.splunk.com/app/7569) | Secure Access Add-on | 1.0.57 | 1.0.57 | The selected add-on matches the listing. Event-log input and index readiness must be validated alongside its separate app. |
| [7828](https://splunkbase.splunk.com/app/7828) | Intersight | 3.1.1 | 3.3.1 | 3.3.1 was inspected. Qualify its added disk metrics and account/input behavior, migration, and dashboards before advancing the pin. |
| [8485](https://splunkbase.splunk.com/app/8485) | Spaces | 2.0.20 | 2.0.20 | The selected package matches the listing and has an inspected firehose input and views. Confirm recent events and dashboard searches on the actual deployment. |

The four related Cisco-supported apps are [Secure Access](https://splunkbase.splunk.com/app/5558), [Enterprise Networking](https://splunkbase.splunk.com/app/7539), [ThousandEyes](https://splunkbase.splunk.com/app/7719), and [DC Networking](https://splunkbase.splunk.com/app/7777). Secure Access's selected 1.0.60 app pin is absent from the current public release API. DC Networking's selected 1.2.2 workflow supports ACI, Nexus Dashboard and Nexus 9K, while MDS/SAN and Hyperfabric remain operator handoffs for the 2.x package.

Splunk's separately supported [Cisco ISE add-on 1915](https://splunkbase.splunk.com/app/1915) is a distinct package. The repository routes ISE through the Cisco Enterprise Networking add-on and does not provide an equivalent dedicated workflow for 1915. The earlier [security package review](cisco-package-review-security-2026-11-16.md) records this boundary. Cisco-developed packages with developer support and unsupported packages are also distinct from Cisco-supported listings.

The source comparison identifies where further work is required. Full feature coverage requires exact-version package inspection, input and configuration mapping, regression tests, and the [TA completion gate](../skills/shared/ta_completion_gate.md) for real event delivery and dashboard data. This review did not run live installation or ingestion tests.
