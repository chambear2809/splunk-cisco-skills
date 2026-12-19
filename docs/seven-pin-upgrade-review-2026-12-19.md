# Seven held-pin follow-up

Date: 2026-12-19

The seven historical releases missing from the public Splunkbase v1 release
history were checked against the repository's local archive cache. The cache
contains the current listing archive for each ID, with the digest and package
metadata already recorded in the dated archive inventory. It does not contain
the reviewed historical archive for any of these IDs. The repository therefore
retains every reviewed pin and does not claim a historical-to-current package
diff for these rows.

| ID | Skill | Held pin | Cached listing | Candidate digest | Disposition |
| --- | --- | --- | --- | --- | --- |
| 2934 | `splunk-syslog-web-proxy-ta-setup` | 2.2.0 | 2.2.1 | `cef4c3e3001bde1045c50616fbd289f1f11a7ca35045384e3dcc7ca5daf907dd` | Current archive cached, historical archive unavailable |
| 3088 | `splunk-observability-gcp-integration` | 5.1.1 | 5.2.0 | `9950029e45f44c7bcfcbc479ad702a8e55efd897a4ab7b2342f59e77de880223` | Current archive cached, historical archive unavailable |
| 3449 | `splunk-security-content-update-setup` | 6.4.0 | 6.13.0 | `4d73e8aff2a4ffe9a2f94dd23ee76da19de36b72736bd1bad2a57223b80c4b93` | Current archive cached, historical archive unavailable |
| 5160 | `splunk-cyberark-ta-setup` | 5.0.0 | 5.0.1 | `a88c8e3d4c1f1364aa8b51ce6c21f74772a7d3866598945fa2311561e19a8540` | Current archive cached, historical archive unavailable |
| 5478 | `splunk-syslog-web-proxy-ta-setup` | 1.2.0 | 1.2.1 | `bd04f75387b47cef3703fdde896f044cbec327be3a9ec1ee3c3db1a85f35d1ca` | Current archive cached, historical archive unavailable |
| 6254 | `splunk-github-ta-setup` | 4.0.0 | 4.0.2 | `a90d0f081dce87c1b486ff49861434ba4f77a7ce2469aee743e384160abdc9a7` | Current archive cached, historical archive unavailable |
| 8704 | `splunk-connect-for-otlp-setup` | 0.4.1 | 0.167.0 | `b8d41de639847f19312d1ee04c4e078cdae504b412dee96a3d99bcc2c4a80d8e` | Current archive cached, historical archive unavailable |

The current archives are suitable for static candidate review and the owning
skills' render and interface tests. They are not permission to advance a pin.
Recovering each held archive from an authenticated Splunkbase release source,
then comparing inputs, permissions, runtime dependencies and shipped views,
remains the next step before any registry change.

## Local qualification

The authenticated release helper could not resolve release metadata for any
of the seven historical versions. A separate run on Enterprise 10.6.2.5
read back the seven candidate versions and 15 XML views across six owners
without a mismatch. The [candidate test](../tests/test_seven_pin_upgrades.py)
keeps these results separate from the reviewed package set.

Before advancing a pin, replay representative Infoblox and Check Point logs
through both parsers. Compare GCP Pub/Sub inputs and CyberArk EPM input
schemas, test GitHub checkpoint continuity across versions, verify OTLP
transport and configuration migration, and exercise ESCU detections on a
licensed ES instance. The GitHub 4.0.2 mock replay covers restart behavior
within the candidate version only.
