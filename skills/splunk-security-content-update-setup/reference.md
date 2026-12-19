# Security Content Update Reference

Primary app: `DA-ESS-ContentUpdate` (Splunkbase `3449`).

## Readiness Scope

- Confirm Enterprise Security is installed and current enough for the target
  ESCU release.
- Install ESCU on the ES search tier or through the managed ES Cloud workflow.
- Review Analytic Story Detail and content inventory before enabling searches.
- Treat correlation-search activation as an ES configuration decision, not as
  an automatic install side effect.

## Handoffs

- App install package: `splunk-app-install`
- ES correlation-search, risk, notable, and content readiness:
  `splunk-enterprise-security-config`
- CIM/data-model coverage for content prerequisites:
  `splunk-cim-data-model-setup`

## Add-on package checks · December 2026

Use the reviewed pin for planning. The [December 18 archive inventory](../../docs/splunkbase-addon-archive-inventory-2026-12-18.json) describes the listing release. Confirm the installed build before using its inputs or views. Follow the [TA completion gate](../shared/ta_completion_gate.md) for ingest, dashboard visibility, macros and search results. Record the consuming workflow when no operational dashboard ships.

Check the [release differences](../../docs/addon-version-drift-review-2026-12-19.md) before migration. A static comparison does not qualify a new release.

### Splunk ES Content Update (3449)

Reviewed pin `6.4.0` · Inspected listing `6.13.0` · `DA-ESS-ContentUpdate`

The held archive was unavailable for comparison. Verify its identity and obtain approval before use.

No input stanza types were identified in the scanned defaults or specs.

Shipped views and panels, including setup screens: `escu__applocker`, `escu__cisco_ai_defense_threat_operations`, `escu__es_content_update_deprecation_assistant`, `escu__nist_ai_rmf_control_coverage`, `escu__rmm_software_tracking`, `escu_summary`, `feedback`.

Review dependencies and required data models for each selected detection. Test its search on representative indexed data before scheduling it.
