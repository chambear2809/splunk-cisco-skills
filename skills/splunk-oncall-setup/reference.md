# Splunk On-Call Setup References

Detailed reference material is split by workflow:

- `references/coverage.md` - overall product and automation coverage.
- `references/email-endpoint.md` - email endpoint integration behavior.
- `references/integrations.md` - integration lifecycle planning.
- `references/rate-limits.md` - API limits and retry guidance.
- `references/recovery-polling.md` - recovery-state polling behavior.
- `references/reports.md` - reporting workflows.
- `references/rest-endpoint.md` - REST Endpoint Integration alert path.
- `references/search-commands.md` - Splunk search command coverage.
- `references/splunk-side-apps.md` - Splunk-side companion app setup.
- `references/sso.md` - SSO setup and validation.

Start with `SKILL.md`, then open the reference file that matches the requested On-Call operation.

## Add-on package checks · December 2026

Use the reviewed pin for planning. The [December 18 archive inventory](../../docs/splunkbase-addon-archive-inventory-2026-12-18.json) describes the listing release. Confirm the installed build before using its inputs or views. Follow the [TA completion gate](../shared/ta_completion_gate.md) for ingest, dashboard visibility, macros and search results. Record the consuming workflow when no operational dashboard ships.

### Splunk Add-on for On-Call (VictorOps) (4886)

Reviewed pin `2.1.0` · Inspected listing `2.1.0` · `TA-splunk-add-on-for-victorops`

Input stanzas observed in defaults or specs, including internal tasks: `victorops_incidents`, `victorops_oncall`, `victorops_teams`, `victorops_user`.

Shipped views and panels, including setup screens: `configuration`, `inputs`, `vo_incidents`, `vo_incidents_analysis`, `vo_noc`, `vo_oncall`, `vo_proxy`, `vo_sla`, `vo_sla_config`, `vo_team_oncall_calendar`, `vo_teams`, `vo_user_oncall_calendar`.

Reconcile a team, rotation and incident with the selected On-Call account and check the relevant dashboard time window.
