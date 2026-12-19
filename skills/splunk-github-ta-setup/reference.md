# Splunk_TA_github Reference

Package source of truth: `splunk-ta/_unpacked/Splunk_TA_github-4.0.0/Splunk_TA_github`.

## Inputs

| Input | Source type |
| --- | --- |
| `github_audit_input://<name>` | `github:cloud:audit` |
| `github_user_input://<name>` | `github:cloud:user` |
| `github_alerts_input://<name>` with `alert_type=code_scanning_alerts` | `github:cloud:code:scanning:alerts` |
| `github_alerts_input://<name>` with `alert_type=dependabot_alerts` | `github:cloud:dependabot:scanning:alerts` |
| `github_alerts_input://<name>` with `alert_type=secret_scanning_alerts` | `github:cloud:secret:scanning:alerts` |

The package props also cover `github:enterprise:audit`.

## Guardrails

- Configure PAT or GitHub App token only through the add-on account
  `Splunk_TA_github_account`.
- Use `splunk-hec-service-setup` for HEC token creation and constrain generic
  `httpevent` audit streaming by `source=http:github`.
- Use SC4S/syslog handoffs for GitHub Enterprise Server audit logs where
  appropriate.
- Use package-shipped knowledge objects only; no custom dashboards are
  generated.

## Add-on package checks · December 2026

Use the reviewed pin for planning. The [December 18 archive inventory](../../docs/splunkbase-addon-archive-inventory-2026-12-18.json) describes the listing release. Confirm the installed build before using its inputs or views. Follow the [TA completion gate](../shared/ta_completion_gate.md) for ingest, dashboard visibility, macros and search results. Record the consuming workflow when no operational dashboard ships.

Check the [release differences](../../docs/addon-version-drift-review-2026-12-19.md) before migration. A static comparison does not qualify a new release.

### Splunk Add-on for Github (6254)

Reviewed pin `4.0.0` · Inspected listing `4.0.2` · `Splunk_TA_github`

The held archive was unavailable for comparison. Verify its identity and obtain approval before use.

Input stanzas observed in defaults or specs, including internal tasks: `github_alerts_input`, `github_audit_input`, `github_user_input`.

Shipped views and panels, including setup screens: `configuration`, `dashboard`, `inputs`.

Check organization scope and permissions separately for audit, alert and user feeds. Match a source event ID and verify pagination.
