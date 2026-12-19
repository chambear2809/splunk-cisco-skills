# Database Supported Add-ons Reference

Package source of truth:

| Product | App | Splunkbase | Verified |
| --- | --- | --- | --- |
| Microsoft SQL Server | `Splunk_TA_microsoft-sqlserver` | `2648` | `3.1.0` |
| MySQL | `Splunk_TA_mysql` | `2848` | `3.2.0` |
| Oracle Database | `Splunk_TA_oracle` | `1910` | `5.0.0` |

## Package-Derived Source Types

SQL Server source types include `mssql:errorlog`, `mssql:agentlog`,
`mssql:audit`, `mssql:instance`, `mssql:os:dm_os_sys_info`,
`mssql:execution:dm_exec_sessions`,
`mssql:execution:dm_exec_query_stats`, and
`mssql:transaction:dm_tran_locks`.

MySQL source types include `mysql:errorLog`, `mysql:generalQueryLog`,
`mysql:slowQueryLog`, `mysql:audit`, `mysql:status`, `mysql:variables`,
`mysql:instance:stats`, and `mysql:connection:stats`.

Oracle source types include `oracle:audit:unified`, `oracle:audit:text`,
`oracle:audit:xml`, `oracle:listener:text`, `oracle:alert:text`,
`oracle:database`, `oracle:instance`, `oracle:session`, `oracle:sysPerf`,
and `oracle:query`.

## Guardrails

- Use `splunk-db-connect-setup` for JDBC identities, connection validation,
  inputs, and output ownership.
- SQL Server package host inputs include ERRORLOG, SQLAGENT.OUT, and Perfmon
  stanzas. Deploy those only to reviewed Windows collection owners.
- Do not pass database usernames, passwords, wallet passwords, private keys, or
  tokens as command-line arguments.
- Use the readiness doctor source packs `mssql_database`, `mysql_database`, and
  `oracle_database` after ingestion starts.

## Add-on package checks · December 2026

Use the reviewed pin for planning. The [December 18 archive inventory](../../docs/splunkbase-addon-archive-inventory-2026-12-18.json) describes the listing release. Confirm the installed build before using its inputs or views. Follow the [TA completion gate](../shared/ta_completion_gate.md) for ingest, dashboard visibility, macros and search results. Record the consuming workflow when no operational dashboard ships.

Check the [release differences](../../docs/addon-version-drift-review-2026-12-19.md) before migration. A static comparison does not qualify a new release.

### Splunk Add-on for Oracle Database (1910)

Reviewed pin `5.0.0` · Inspected listing `5.0.0` · `Splunk_TA_oracle`

No input stanza types were identified in the scanned defaults or specs.

No view or panel files were found in the inspected archive.

Verify the selected Oracle audit or database feed at its collection tier and confirm database identity and time parsing downstream.

### Splunk Add-on for Microsoft SQL Server (2648)

Reviewed pin `3.1.0` · Inspected listing `3.1.0` · `Splunk_TA_microsoft-sqlserver`

Input stanzas observed in defaults or specs, including internal tasks: `monitor`, `perfmon`.

No view or panel files were found in the inspected archive.

Check each SQL Server instance for its selected log and counter families. Verify instance names survive forwarding.

### Splunk Add-on for MySQL (2848)

Reviewed pin `3.2.0` · Inspected listing `3.2.0` · `Splunk_TA_mysql`

No input stanza types were identified in the scanned defaults or specs.

No view or panel files were found in the inspected archive.

Check selected MySQL log paths and multiline boundaries. Verify server identity, timestamps and query duration where supplied.
