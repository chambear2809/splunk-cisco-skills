# Seven add-ons with unavailable previous releases

Date: 2026-12-19

All seven add-ons now select the publisher-matched listing versions below.
The previous archives were unavailable via the public release API. This
limits historical comparisons only. The current installation and test
workflows require no historical archive.

| ID | Skill | Previous version | Selected version | Selected digest | Disposition |
| --- | --- | --- | --- | --- | --- |
| 2934 | `splunk-syslog-web-proxy-ta-setup` | 2.2.0 | 2.2.1 | `cef4c3e3001bde1045c50616fbd289f1f11a7ca35045384e3dcc7ca5daf907dd` | Current archive cached, historical archive unavailable |
| 3088 | `splunk-observability-gcp-integration` | 5.1.1 | 5.2.0 | `9950029e45f44c7bcfcbc479ad702a8e55efd897a4ab7b2342f59e77de880223` | Current archive cached, historical archive unavailable |
| 3449 | `splunk-security-content-update-setup` | 6.4.0 | 6.13.0 | `4d73e8aff2a4ffe9a2f94dd23ee76da19de36b72736bd1bad2a57223b80c4b93` | Current archive cached, historical archive unavailable |
| 5160 | `splunk-cyberark-ta-setup` | 5.0.0 | 5.0.1 | `a88c8e3d4c1f1364aa8b51ce6c21f74772a7d3866598945fa2311561e19a8540` | Current archive cached, historical archive unavailable |
| 5478 | `splunk-syslog-web-proxy-ta-setup` | 1.2.0 | 1.2.1 | `bd04f75387b47cef3703fdde896f044cbec327be3a9ec1ee3c3db1a85f35d1ca` | Current archive cached, historical archive unavailable |
| 6254 | `splunk-github-ta-setup` | 4.0.0 | 4.0.2 | `a90d0f081dce87c1b486ff49861434ba4f77a7ce2469aee743e384160abdc9a7` | Current archive cached, historical archive unavailable |
| 8704 | `splunk-connect-for-otlp-setup` | 0.4.1 | 0.167.0 | `b8d41de639847f19312d1ee04c4e078cdae504b412dee96a3d99bcc2c4a80d8e` | Current archive cached, historical archive unavailable |

## Local qualification

The seven releases are included in the [90-package test](../tests/test_local_splunk_packages.py).
See [the local results](enterprise-10.6.2.5-local-validation.md) for the exact
scope of version, view, extraction and collector checks.

For installations migrating existing data, compare relevant Infoblox and
Check Point parser outputs, GCP Pub/Sub input settings, CyberArk EPM schemas,
GitHub checkpoints and OTLP transport settings with the deployed system.
Validate ESCU detections in a licensed ES instance. These migration checks
do not require downloading retired releases.
