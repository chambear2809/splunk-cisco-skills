# Splunk and Cisco repository review

December 15, 2026 · Base commit `4b6e089b` · Local working tree

**The repository does not have full product or live workflow coverage.** The registry and installer blockers below were corrected locally. All 120 reviewed version pins are unchanged. The Cisco router now matches the November 8 SCAN catalog. Three newly active routes require operator handoffs.

This review covered routing and catalog consistency, release provenance, Cloud installation decisions, validation evidence and the Python regression suite. It used public metadata, static inspection and isolated tests with mock services. It did not deploy packages or operate a live tenant. The starting checkout matched origin/main and included uncommitted Catalyst documentation and listing changes. Those changes were retained.

## Findings and fixes

| Priority | Finding and operator impact | Disposition |
| --- | --- | --- |
| High | The [Cloud batch installer](../skills/shared/scripts/cloud_batch_install.sh) omitted the production restriction enforced by the [single-app installer](../skills/splunk-app-install/scripts/install_app.sh). The reviewed Splunk MCP Server package is blocked for production. | Fixed. Check every expanded app before ACS preparation. Bind the policy to the registry evidence. Mixed batches and generic release or compatibility overrides cannot waive it. |
| High | Both installers used the listing default's Cloud eligibility for a different reviewed version. The public APIs reject [CyberArk 1.2.0](https://splunkbase.splunk.com/api/v1/app/2891/release/) and [Webex 1.4.3](https://splunkbase.splunk.com/api/v1/app/8365/release/) for Cloud installation, while their listing defaults permit it. | Fixed. Preserve the selected version's Cloud fields separately, verify them against the public API and check them in both preflights. All 108 reproducible pins have release-specific evidence. Eighteen are explicitly rejected for Cloud placement. |
| High | The pre-existing Catalyst listing update conflicted with the November evidence file. Seven provenance errors stopped both installers, including unrelated apps. The committed registry alone passed its offline check. | Fixed by refreshing the [evidence](../skills/shared/references/splunkbase_registry_evidence.json) from both public sources for every app. The live audit now has zero findings. |
| Medium | Before refresh, 109 apps differed across 225 fields, including 39 changed listing defaults. Five additional reviewed pins disappeared from the public release API. | Preserved all selected versions. Check Point, Secure Access, AI Assistant, Talos and SCAN joined the [historical pin inventory](../skills/shared/references/splunkbase_registry_evidence.md). Twelve pins now need independent package and platform approval. Four Enterprise 10.6 skills moved to conditional. Check Point's owning skill was already conditional. |
| Medium | The Agent Observability release check could no longer read either public documentation index. | Restored detection of legacy labels and Markdown dates. Reviewed November 24 [SaaS](https://agent-observability-docs.splunk.com/release-notes-saas) and [on-premises](https://agent-observability-docs.splunk.com/release-notes) changes. Alert history, dashboard sharing and distributed tracing are documented and rendered handoffs. All 40 audit rules pass. |
| Medium | The [validation matrix](../SKILL_VALIDATION_MATRIX.md) counts links to the TA completion policy. It cannot establish successful ingestion or dashboard behavior. | Clarified the generated label. The 72 references still require workflow evidence. |

## Cisco catalog follow-up

The [public SCAN source](https://is4s.s3.amazonaws.com/scan/products.conf) and
[reviewed fixture](../skills/cisco-product-setup/scan_source.json) now match
`2026_11_08_0352`. The [baseline delta](catalog-drift-2026-12-15.json) compares
that source with `2026_08_01_2130`. The [review record](../skills/cisco-product-setup/scan_sourcetype_reconciliation.json)
accounts for 69 added product and sourcetype pairs across 17 products. There
were no removals. SCAN reports a minimum app version of `1.0.26`. This field
does not select a release for installation.

| Product group | Products | Added pairs | What the router can do |
| --- | ---: | ---: | --- |
| [Crosswork Assurance](../skills/cisco-product-setup/reference.md#crosswork-assurance-alert-export) | 1 | 1 | Preview Enterprise HEC alert export. Render a restricted input through the HEC skill. The operator configures Crosswork and verifies a matching policy alert. [Cisco documents a direct Cloud connectivity limit](https://docs.crossworkassurance.cisco.com/latest/docs/splunk-alert-and-metric-integration). |
| [MDS and Nexus Hyperfabric](../skills/cisco-dc-networking-setup/reference.md#2026-12-15-scan-drift-and-2x-staging-handoff) | 2 | 12 | Preview staged input and dashboard checks for app 7777. The reviewed 1.2.2 workflow has no matching account types. |
| ACI, Nexus 9K and Nexus Dashboard | 3 | 6 | Keep the existing collectors. Verify custom and operational sources separately and confirm fabrics and switches on the installed version. |
| [Catalyst, ISE, SD-WAN, Cyber Vision and related devices](../skills/cisco-catalyst-ta-setup/reference.md#2026-12-15-scan-sourcetype-reconciliation) | 10 | 42 | Keep reviewed inputs. Distinguish shared device syslog, legacy aliases and normalized output. |
| [Meraki](../skills/cisco-meraki-ta-setup/reference.md#2026-12-15-scan-sourcetype-reconciliation) | 1 | 8 | Keep Dashboard API polling separate from device syslog delivery. Investigate unknown subtypes before acceptance. |

The 84 vendor rows and three local rows give 87 routes. All 55 active
products have an owner. Of those, 44 have an automated workflow and 11
require handoff. The full table below also counts local workflows available
for four vendor roadmap entries. A dry-run lists discovery terms in
`scan_sourcetypes`. Each deployed source still requires scoped event evidence
and dashboard or no-dashboard evidence.

## Issues found during the Python run

- The [restart validator](../skills/splunk-platform-restart-orchestrator/scripts/validate.sh)
  ran the full audit for `--help` and wrote to a fixed temporary path. This
  timed out in both entrypoint and deprecated-alias checks. Help now returns
  before any audit work. Default validation uses a private temporary directory
  and removes it at exit. Both the help-only test and the full offline audit
  passed.
- The Catalyst guide exceeded the 500-line limit. The
  [sourcetype table](../skills/cisco-catalyst-ta-setup/reference.md#sourcetypes)
  now lives in the reference. Regression checks separate reviewed 3.2.44
  from the inspected 4.x candidates and keep IOS-XE CLI capability checks.
- The [AI Assistant plan](../skills/splunk-ai-assistant-setup/scripts/cloud_onboarding_plan.py)
  still advertised 2.2.0 as a current public release. Cloud and Enterprise
  plans now read the registry and withhold the default install command for
  this historical pin. The [listing](https://splunkbase.splunk.com/app/7245)
  shows 2.4.1. Selecting it explicitly requires independent review. Mock ACS
  responses track the selected listing release. Tests verify that the default
  fails before network access and that an explicit install and update verify
  the selected version.

## Product gaps that remain

1. **Unverified source integrations remain blocked.** AppOmni and Radware are under development in SCAN. Neither entry supplies an add-on ID or a sourcetype. Twelve roadmap and fourteen retired or deprecated products also lack supported routes. The other two explicit gaps are a future coding-agent placeholder and on-premises disaster recovery automation.
2. **Documented routes have different levels of support.** All 81 identifiers in the [Splunk Supported Add-ons list](https://help.splunk.com/en/splunk-cloud-platform/get-data-in/splunk-supported-add-ons/splunk-supported-add-ons/amazon-kinesis-firehose) matched the local glossary. Of those, 21 are handoffs. The [feature inventory](feature-coverage-2026-12-15.csv) lists the owner and source for every row. It covers the repository's 11 inventories, which do not constitute a census of every vendor feature.
3. **Evidence is incomplete.** The [Enterprise ledger](../SPLUNK_ENTERPRISE_10_6_VALIDATION_LEDGER.md) records 21 passes, 12 partial results, 8 blocked, 72 pending and 68 inapplicable. The [October Cloud assessment](../SPLUNK_CLOUD_VALIDATION.md) covered 169 entries and lacked source inputs. The separate skill registry has 12 live apply or end-to-end passes, 7 partial results, one blocker and 161 unrecorded results. These populations overlap and must not be added. Neither a valid evidence link nor a working help command proves that a workflow passed.
4. **WideField validates markers only.** The [shared validator](../skills/shared/lib/widefield_setup_helpers.sh#L171) returned success for a Google SecOps log-type record with an invisible parser and no sample events, and for a Saviynt revocation with a failed outcome. This matches its documented marker checks. Treat the status as a file check only. Require a real event and parser result or a successful remediation outcome before claiming completion. A stricter schema would change the current evidence contract.

## Coverage by route

The 181 catalog entries comprise 172 canonical skills and nine deprecated aliases. The table counts each feature row once. Apply includes any direct or delegated apply path. Render includes runbooks and delegated rendering. Handoff includes mixed handoff and validation rows without apply. Gaps comprise 27 unsupported rows and three explicit manual gaps. The CSV preserves mixed statuses. Counts describe advertised capabilities and do not imply a successful deployment.

| Product area | Apply | Render | Validate only | Handoff | Gap | Total |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Cisco product catalog and SCAN routes | 46 | 0 | 0 | 13 | 28 | 87 |
| Cisco Data Fabric and Cisco/Splunk experience layers | 0 | 47 | 0 | 0 | 0 | 47 |
| AppDynamics suite feature families | 19 | 98 | 17 | 0 | 0 | 134 |
| Splunk security portfolio | 27 | 0 | 0 | 3 | 0 | 30 |
| Splunk Observability native surfaces | 3 | 0 | 1 | 19 | 0 | 23 |
| WideField Security adoption and delegated integrations | 0 | 11 | 0 | 0 | 0 | 11 |
| Coding-agent telemetry routing | 0 | 7 | 0 | 0 | 1 | 8 |
| Splunk Supported Add-ons and package families | 60 | 0 | 0 | 21 | 0 | 81 |
| Galileo application and integration surfaces for an already-running instance | 15 | 43 | 1 | 0 | 0 | 59 |
| Splunk Agent Observability SaaS and on-premises product workflows | 29 | 6 | 12 | 4 | 0 | 51 |
| Galileo On-Prem Kubernetes deployment surfaces | 0 | 3 | 22 | 84 | 1 | 110 |
| **Total** | **199** | **215** | **53** | **144** | **30** | **641** |

## Verification

- The offline and live registry audits passed. The package version map exactly matched the starting working tree. The refresh checked public listing and release metadata only. It did not inspect or qualify new binaries.
- Repository readiness, generated catalogs, deployment matrices, compatibility audits, validation ledger, local product coverage, shell syntax, ShellCheck and Ruff passed. The validation matrix was regenerated after adding test coverage, then its equality test passed.
- The [Python test results by file](python-suite-2026-12-15.csv) cover all 5,349 tests in the final collection across 189 files. After fixes and targeted reruns, 5,342 passed and seven skipped. No failures remain. Counts use the final result for each test ID and exclude duplicate attempts and nested subtests.
- The suite ran in isolated copies. Of the final results, 5,300 came from macOS with Python 3.14 and 49 from a local Linux container with Python 3.13 and networking disabled during tests. The slow syslog and SNMP group was split across those environments. Cases that timed out under parallel load were rerun with the original limits. The AI Assistant default-install test now checks the historical release block. Its separate explicit-version install test still verifies ACS delivery without a pre-install REST login.
- Two live tests require a deployment server or search head cluster. Five package checks require the Cisco Security Cloud 4.1.3 archive, the Splunk MCP Server 1.3.1 archive or the Enterprise Security 8.5.1 package. Those endpoints and archives were unavailable for this run.
- The earlier Bats run had 385 passes and two package-dependent skips. Seven relevant Bats cases were rerun after the installer changes.
- The repository's redacted Gitleaks scan passed for the starting tracked tree and 397 commits. The isolated dependency audit found no known advisories among 71 installed packages. Neither check proves the absence of defects.
- The offline catalog check and `python3 skills/cisco-product-setup/scripts/build_catalog.py --check-live-source` passed. The Crosswork HEC example rendered and passed offline validation. The template restricts both the default and allowed indexes to `crosswork` and enables TLS. These checks do not establish live alert delivery.

## Security Report

### Production approval in batch installation

- **Issue** Missing enforcement of the registry's production restriction (CWE-862).
- **Location** [Cloud batch preflight](../skills/shared/scripts/cloud_batch_install.sh#L341) and [package evidence projection](../skills/shared/scripts/audit_splunkbase_registry.py#L75).
- **Severity** High.
- **Status** Remediated locally.
- **Action** Block the entire expanded batch before ACS and bind production status in the evidence. A mock ACS log remained empty on direct requests and mixed batches with overrides.
- **Residual risk** Existing deployments were outside the review. The reviewed MCP Server pin remains blocked for production.

### Cloud placement taken from a different release

- **Issue** Incorrect release-specific validation (CWE-20).
- **Location** [Single-app selector](../skills/splunk-app-install/scripts/install_app.sh#L314) and [batch selector](../skills/shared/scripts/cloud_batch_install.sh#L268).
- **Severity** Medium.
- **Status** Remediated locally.
- **Action** Store and compare separate Cloud placement fields for verified and listing releases. Test both installers against two pins rejected for Cloud use.
- **Residual risk** Explicit manual approvals still require an operator to verify the exact package and platform. Historical pins have no current public compatibility evidence.

### Evidence markers can accompany an unsuccessful outcome

- **Issue** Limited evidence validation in the WideField handoff.
- **Location** [Google SecOps and Saviynt evidence checks](../skills/shared/lib/widefield_setup_helpers.sh#L195).
- **Severity** Informational.
- **Status** Identified.
- **Action** No changes made. Keep evidence file validation distinct from operational acceptance and review the outcome before sign-off.
- **Residual risk** Automation that interprets marker presence as successful ingestion or remediation can report a false positive.

CodeGuard guidance used for this review included authorization and access control, supply chain security, MCP security, API security, input validation, file handling, logging, hardcoded credentials and CI/CD. The review used mock credentials, preserved the installation gates and omitted secret values from the evidence.
