# Splunk Attack Analyzer Reference

`last_verified: 2026-07-02`

## Splunkbase

| Component | App name | App ID | Package pattern |
|---|---|---:|---|
| Splunk Add-on for Splunk Attack Analyzer | `Splunk_TA_SAA` | `6999` | `splunk-add-on-for-splunk-attack-analyzer_*` |
| Splunk App for Splunk Attack Analyzer | `Splunk_App_SAA` | `7000` | `splunk-app-for-splunk-attack-analyzer_*` |

The reviewed registry pin is `1.3.0`; the inspected public package was `1.3.2`.
Both are unrestricted and Cloud compatible for
Splunk platform versions `9.4` through `10.5`.

The `10.5` entry is used here for the repository's current Splunk Cloud target.
Self-managed Splunk Enterprise remains on the `10.4.1` default, so this
cross-product listing must not be presented as Enterprise `10.5` validation.

## Configuration

- Default events index: `saa`
- Dashboard macro: `saa_indexes`
- Minimum documented polling interval: 300 seconds
- Account fields: encrypted `base_url` and `api_key`; the package defaults the
  base URL to `https://api.twinwave.io` when omitted.
- Completed-jobs input fields include `account`, `index`, `interval`, optional
  `since`/`since_options`, `api_key_id`, `source`, `username`, and forensic
  selection (`forensic_components`, `ingest_forensics`).
- Add-on source types after completed-jobs input creation include
  `splunk:aa:job`, `splunk:aa:job:resource`, and `splunk:aa:job:task`.
- Normalized forensic output uses `splunk:aa:forensic:<component>` source
  types, one per requested forensic component.
- The add-on ships `saa_alert_submit_url`, an optional adaptive-response action
  that submits a URL using the configured account; it is not a substitute for
  the completed-jobs input.
- Shipped views: `dashboard` (Monitoring Dashboard), `operations`, `inputs`,
  and `configuration`. Operations/health searches read `_internal` and the
  `Splunk_TA_SAA_checkpointer` lookup; validate their visibility and returned
  data after ingest.
- Enterprise Security adaptive response is optional and requires licensed ES
  plus the target correlation search decision.

## Sources

- https://splunkbase.splunk.com/app/6999
- https://splunkbase.splunk.com/app/7000
- https://help.splunk.com/en/security-offerings/splunk-attack-analyzer/splunk-add-on-for-splunk-attack-analyzer/1.2/install-and-configure-the-splunk-add-on-for-splunk-attack-analyzer/configure-the-splunk-add-on-for-splunk-attack-analyzer
- https://help.splunk.com/en/security-offerings/splunk-attack-analyzer/splunk-app-for-splunk-attack-analyzer/1.2/install-and-configure-the-splunk-app-for-splunk-attack-analyzer/configure-macros-in-the-splunk-app-for-splunk-attack-analyzer

## Add-on package checks · December 2026

Use the reviewed pin for planning. The [December 18 archive inventory](../../docs/splunkbase-addon-archive-inventory-2026-12-18.json) describes the listing release. Confirm the installed build before using its inputs or views. Follow the [TA completion gate](../shared/ta_completion_gate.md) for ingest, dashboard visibility, macros and search results. Record the consuming workflow when no operational dashboard ships.

Check the [release differences](../../docs/addon-version-drift-review-2026-12-19.md) before migration. A static comparison does not qualify a new release.

### Splunk Add-On for Splunk Attack Analyzer (6999)

Reviewed pin `1.3.0` · Inspected listing `1.3.2` · `Splunk_TA_SAA`

Input stanzas observed in defaults or specs, including internal tasks: `jobs_input`.

Shipped views and panels, including setup screens: `configuration`, `dashboard`, `inputs`, `operations`.

Reconcile a completed job with its verdict and selected forensic records. Verify dashboard searches separately from alert action configuration.
