# Splunk and Cisco Skills

Production-oriented agent skills and shell automation for Splunk Platform,
Splunk Cloud, Splunk Observability Cloud, Cisco integrations, AppDynamics,
ThousandEyes, Galileo, external collectors, and adjacent operational workflows.

This repo is built for two use cases:

- Agent-driven work in Cursor, Codex, or Claude Code, where the agent reads the
  relevant `SKILL.md`, gathers non-secret inputs, renders a plan, applies only
  the requested change, and validates the result.
- Direct shell use, where an operator runs the same skill scripts from the repo
  root and reviews dry-run, render, preflight, apply, and validation output.

Most workflows are render-first and validation-heavy. Mutating phases are
explicit, secrets stay in local files, and generated plans or manifests are
review artifacts rather than source files.

Current Cloud documentation train: Splunk Cloud Platform `10.5.2605`, with
`10.4.2604` retained as the previous Cloud train. The self-managed Enterprise
baseline is Splunk Enterprise `10.9.0.3` (train `10.9`, released December 18,
2026). Cloud compatibility and self-managed Enterprise compatibility are
separate contracts. Splunkbase package compatibility is evaluated per exact
release; a selected release with no explicit Enterprise 10.9 evidence remains
conditional or blocked and cannot inherit support from Cloud 10.5, Enterprise
10.6, or another package release.
The [Enterprise 10.9 validation ledger](SPLUNK_ENTERPRISE_10_9_VALIDATION_LEDGER.md)
records [local 10.9.0.3 tests](docs/enterprise-10.9.0.3-local-validation.md)
separately from the historical
[Enterprise 10.6 validation ledger](SPLUNK_ENTERPRISE_10_6_VALIDATION_LEDGER.md)
and [local 10.6.2.5 tests](docs/enterprise-10.6.2.5-local-validation.md).

The numeric app registry is also bound to a tracked public-listing/release-API
[metadata provenance snapshot](skills/shared/references/splunkbase_registry_evidence.md).
That evidence covers release metadata, not downloadable package binaries or
package checksums; older pins absent from the current API require an additional
explicit installer acknowledgement.

All 90 registered add-ons use the publisher-designated releases checked on
December 19, 2026. The [add-on archive inventory](docs/splunkbase-addon-archive-inventory-2026-12-18.json)
records the inspected version in `listing_version` and the earlier baseline in
`reviewed_pin`. The [current registry](skills/shared/app_registry.json)
selects the inspected version. Historical archives are optional for migration studies.

Every skill declares separate machine-readable Cloud 10.5, Enterprise 10.6, and
Enterprise 10.9 statuses in its `SKILL.md` frontmatter. See the generated
[`SPLUNK_10_5_COMPATIBILITY.md`](SPLUNK_10_5_COMPATIBILITY.md),
[`SPLUNK_ENTERPRISE_10_9_COMPATIBILITY.md`](SPLUNK_ENTERPRISE_10_9_COMPATIBILITY.md),
and historical [`SPLUNK_ENTERPRISE_10_6_COMPATIBILITY.md`](SPLUNK_ENTERPRISE_10_6_COMPATIBILITY.md)
matrices for each platform's classifications and package evidence. Enterprise
10.9 status remains conditional or blocked until explicit evidence is recorded.

## Start Here

Run commands from the repository root.

1. Configure local credentials:

   ```bash
   bash skills/shared/scripts/setup_credentials.sh
   ```

   The generated `credentials` file is gitignored. Put passwords, API tokens,
   API keys, and client secrets in `credentials` or separate secret files, not
   in chat and not directly in command-line arguments.

2. Find the right skill:

   ```bash
   rg "Duo|ACI|HEC|OTel|Enterprise Security|Data Manager" \
     SKILL_UX_CATALOG.md skills/*/SKILL.md
   ```

   The main chooser is [`SKILL_UX_CATALOG.md`](SKILL_UX_CATALOG.md). It groups
   every skill by its primary product or cross-product family and capability,
   then shows its purpose, Splunk 10.5 status, first file to open, safe `--help`
   command, validation, and deeper docs. Skill directories intentionally remain
   at the stable `skills/<skill-name>/` paths used by scripts and editor
   integrations.

3. Open the skill entry point:

   ```bash
   sed -n '1,180p' skills/<skill-name>/SKILL.md
   ```

4. Inspect the safe first command before changing anything:

   ```bash
   bash skills/<skill-name>/scripts/setup.sh --help
   ```

   Some skills use a different entry point. Use the exact safe first command in
   [`SKILL_UX_CATALOG.md`](SKILL_UX_CATALOG.md) when it differs.

5. Prefer dry-run, render, doctor, or preflight before apply:

   ```bash
   bash skills/cisco-product-setup/scripts/setup.sh \
     --product "Cisco ACI" \
     --dry-run
   ```

6. Validate after setup:

   ```bash
   bash skills/<skill-name>/scripts/validate.sh
   ```

   The catalog shows the validation command when a skill uses a Python
   validator, status command, or documented manual validation path instead.

## Choose A Workflow

| Goal | Start with | First useful command |
|------|------------|----------------------|
| I know a Cisco product but not the Splunk app or TA | [`cisco-product-setup`](skills/cisco-product-setup/) | `bash skills/cisco-product-setup/scripts/setup.sh --product "Cisco ACI" --dry-run` |
| I need a render-only CUCM, Expressway, CMS, or Meeting Management plan | [`cisco-collaboration-setup`](skills/cisco-collaboration-setup/) | `bash skills/cisco-collaboration-setup/scripts/setup.sh --dry-run --json` |
| I need Cisco Cloud Control, AgenticOps, AI Canvas, or Cloud Control Studio readiness | [`cisco-cloud-control-setup`](skills/cisco-cloud-control-setup/) | `bash skills/cisco-cloud-control-setup/scripts/setup.sh --render --validate --spec skills/cisco-cloud-control-setup/template.example` |
| I need to build or release a new Splunk app or TA | [`splunk-app-development`](skills/splunk-app-development/SKILL.md) | `bash skills/splunk-app-development/scripts/setup.sh --help` |
| I already know the Splunkbase app or local package | [`splunk-app-install`](skills/splunk-app-install/) | `bash skills/splunk-app-install/scripts/setup.sh --help` |
| I need Enterprise Security, ES native SOAR, Security AI Assistant, Federated Analytics, SOAR, ARI, Attack Analyzer, UBA, or security routing | [`splunk-security-portfolio-setup`](skills/splunk-security-portfolio-setup/) | `bash skills/splunk-security-portfolio-setup/scripts/setup.sh --help` |
| I need Splunk Cloud ACS admin, app installs, indexes, HEC tokens, restarts, or allowlists | [`splunk-app-install`](skills/splunk-app-install/), [`splunk-hec-service-setup`](skills/splunk-hec-service-setup/), [`splunk-cloud-acs-admin-setup`](skills/splunk-cloud-acs-admin-setup/) | `bash skills/splunk-cloud-acs-admin-setup/scripts/setup.sh --help` |
| I need Splunk Enterprise hosts, forwarders, clusters, or deployment server work | [`splunk-enterprise-host-setup`](skills/splunk-enterprise-host-setup/), [`splunk-universal-forwarder-setup`](skills/splunk-universal-forwarder-setup/), [`splunk-indexer-cluster-setup`](skills/splunk-indexer-cluster-setup/), [`splunk-search-head-cluster-setup`](skills/splunk-search-head-cluster-setup/) | `rg "host|forwarder|indexer|search head|deployment server" SKILL_UX_CATALOG.md` |
| I need Splunk Enterprise on Kubernetes | [`splunk-enterprise-kubernetes-setup`](skills/splunk-enterprise-kubernetes-setup/) | `bash skills/splunk-enterprise-kubernetes-setup/scripts/setup.sh --help` |
| I need SC4S, SC4SNMP, Stream, OTLP, Edge Processor, or external collection | [`splunk-connect-for-syslog-setup`](skills/splunk-connect-for-syslog-setup/), [`splunk-connect-for-snmp-setup`](skills/splunk-connect-for-snmp-setup/), [`splunk-connect-for-otlp-setup`](skills/splunk-connect-for-otlp-setup/), [`splunk-edge-processor-setup`](skills/splunk-edge-processor-setup/) | `rg "SC4S|SC4SNMP|Stream|OTLP|Edge Processor" SKILL_UX_CATALOG.md` |
| I need Splunk Observability Cloud, OTel, APM, RUM, DXA, MPM, DBMon, AWS, Azure, or GCP | Search the `splunk-observability-*` skills | `rg "Observability|OTel|AWS|Azure|GCP|RUM|Digital Experience Analytics|DXA|Metrics Pipeline Management|MPM|DBMon" SKILL_UX_CATALOG.md` |
| I need current Splunk Agent Observability for agent instrumentation, evaluations, experiments, Agent Control, Signals, or Tokenomics | [`splunk-agent-observability-setup`](skills/splunk-agent-observability-setup/) | `bash skills/splunk-agent-observability-setup/scripts/setup.sh --plan` |
| I need Splunk Platform paired with Splunk Observability Cloud | [`splunk-observability-cloud-integration-setup`](skills/splunk-observability-cloud-integration-setup/) | `bash skills/splunk-observability-cloud-integration-setup/scripts/setup.sh --help` |
| I need to install, upgrade, or validate the ITSI product | [`splunk-itsi-setup`](skills/splunk-itsi-setup/) | `bash skills/splunk-itsi-setup/scripts/setup.sh --help` |
| I need to configure services, KPIs, entities, dependencies, Event Analytics, or content packs in an existing ITSI deployment | [`splunk-itsi-config`](skills/splunk-itsi-config/) | `bash skills/splunk-itsi-config/scripts/setup.sh --help` |
| I need Cisco Data Fabric architecture, readiness, or full feature/product coverage | [`cisco-data-fabric-setup`](skills/cisco-data-fabric-setup/) | `bash skills/cisco-data-fabric-setup/scripts/setup.sh --render --validate --spec skills/cisco-data-fabric-setup/template.example` |
| I need AppDynamics product coverage | [`splunk-appdynamics-setup`](skills/splunk-appdynamics-setup/) | `bash skills/splunk-appdynamics-setup/scripts/setup.sh --help` |
| I need Splunk Agent Observability / Galileo MCP in Cursor, VS Code, Codex, Claude Code, or Kiro | [`splunk-agent-observability-mcp-server-setup`](skills/splunk-agent-observability-mcp-server-setup/) | `bash skills/splunk-agent-observability-mcp-server-setup/scripts/setup.sh --help` |
| I need AppDynamics Java Dual Signal or Machine Agent bundled OTel Collector production host changes | [`splunk-appdynamics-dual-agent-setup`](skills/splunk-appdynamics-dual-agent-setup/), [`splunk-appdynamics-machine-agent-otel-collector-setup`](skills/splunk-appdynamics-machine-agent-otel-collector-setup/) | `bash skills/splunk-appdynamics-dual-agent-setup/scripts/setup.sh --help` |
| I need Splunk Agent Observability / Galileo platform readiness, AI Assistant, global dashboards, alert webhooks, experiment groups, or records wired to Splunk | [`splunk-agent-observability-platform-setup`](skills/splunk-agent-observability-platform-setup/) | `bash skills/splunk-agent-observability-platform-setup/scripts/setup.sh --help` |
| I need standalone Agent Control runtime/server events wired to Splunk | [`splunk-agent-observability-agent-control-setup`](skills/splunk-agent-observability-agent-control-setup/) | `bash skills/splunk-agent-observability-agent-control-setup/scripts/setup.sh --help` |
| I need a broad admin health check | [`splunk-admin-doctor`](skills/splunk-admin-doctor/) | `bash skills/splunk-admin-doctor/scripts/setup.sh --help` |

For the exhaustive operator catalog, use
[`SKILL_UX_CATALOG.md`](SKILL_UX_CATALOG.md). For local tooling and live-access
requirements by skill, use [`SKILL_REQUIREMENTS.md`](SKILL_REQUIREMENTS.md).
For checked-in test surfaces, offline smoke coverage, advertised live/strict
modes, TA completion gates, and sanitized target-backed results, use the
generated [`SKILL_VALIDATION_MATRIX.md`](SKILL_VALIDATION_MATRIX.md).
The dated [`Splunk Cloud validation run`](SPLUNK_CLOUD_VALIDATION.md) records
Cloud assessment results, repository corrections, and input-dependent blockers.
Before claiming full product or feature coverage, run the offline contract audit
documented in
[`product_feature_coverage_contract.md`](skills/shared/references/product_feature_coverage_contract.md).

## How The Repo Operates

The normal path is:

1. Choose the skill.
2. Collect non-secret inputs from `template.example` when the skill has one.
3. Keep secrets in `credentials` or chmod-600 secret files.
4. Run `--help`, dry-run, render, doctor, or preflight.
5. Review generated artifacts.
6. Apply only when the plan and target are correct.
7. Validate the deployment.

Agents should ask only for non-secret values in conversation, such as hostnames,
IP addresses, account names, organization IDs, index names, regions, and
feature choices. Secrets should come from `credentials` or flags such as
`--password-file`, `--api-token-file`, `--secret-file`, or equivalent
skill-specific options.

Generated plans, manifests, package caches, live-validation checkpoints, and
local intake files are intentionally gitignored under paths such as
`splunk-*-rendered/`, `sc4s-rendered/`, `sc4snmp-rendered/`, `splunk-ta/`, and
`template.local`.

## Credentials And Targets

All scripts load deployment settings from a project-root `credentials` file
first, fall back to `~/.splunk/credentials`, and honor
`SPLUNK_CREDENTIALS_FILE` when you need an alternate file.

For a single target, run the setup helper:

```bash
bash skills/shared/scripts/setup_credentials.sh
```

For multiple targets, define profile-prefixed keys and select one with
`SPLUNK_PROFILE`:

```bash
SPLUNK_PROFILE="cloud"

PROFILE_cloud__SPLUNK_PLATFORM="cloud"
PROFILE_cloud__SPLUNK_TARGET_ROLE="search-tier"
PROFILE_cloud__SPLUNK_SEARCH_API_URI="https://my-stack.stg.splunkcloud.com:8089"
PROFILE_cloud__SPLUNK_CLOUD_STACK="my-stack"
PROFILE_cloud__ACS_SERVER="https://staging.admin.splunk.com"

PROFILE_hf__SPLUNK_PLATFORM="enterprise"
PROFILE_hf__SPLUNK_TARGET_ROLE="heavy-forwarder"
PROFILE_hf__SPLUNK_SEARCH_API_URI="https://hf.example.com:8089"
```

If one workflow needs a primary Cloud target plus a paired heavy forwarder or
search tier, keep `SPLUNK_PROFILE` on the primary target and set
`SPLUNK_SEARCH_PROFILE` for the paired REST target:

```bash
SPLUNK_PROFILE="cloud"
SPLUNK_SEARCH_PROFILE="hf"
SPLUNK_TARGET_ROLE="search-tier"
SPLUNK_SEARCH_TARGET_ROLE="heavy-forwarder"
```

For Splunk Cloud, set search-tier REST only when the workflow needs app-specific
configuration or validation:

```bash
SPLUNK_SEARCH_API_URI="https://your-stack.splunkcloud.com:8089"
SPLUNK_CLOUD_STACK="your-stack-name"
ACS_SERVER="https://admin.splunk.com"
```

Splunk management credentials and session keys require an `https://` URI.
`SPLUNK_VERIFY_SSL=false` only disables certificate verification for HTTPS; it
does not permit plaintext HTTP. For an isolated, short-lived lab only, set
`SPLUNK_ALLOW_INSECURE_HTTP=true`; each process emits a prominent warning when
it authorizes plaintext HTTP.

For Splunk Observability Cloud, keep the token value in a separate file:

```bash
SPLUNK_O11Y_REALM="us0"
SPLUNK_O11Y_TOKEN_FILE="/tmp/splunk_o11y_api_token"
```

Create secret files without putting secret values in shell history:

```bash
bash skills/shared/scripts/write_secret_file.sh /tmp/splunk_o11y_api_token
```

## Splunk Cloud And Enterprise

The automation separates platform target from deployment role:

- Splunk Enterprise uses direct management REST on port `8089`; remote local
  package installs stage local packages over SSH before installing the
  server-local path. Password SSH fails closed until the target host key is
  pinned with `SPLUNK_SSH_KNOWN_HOSTS_FILE` or
  `SPLUNK_SSH_HOST_KEY_FINGERPRINT`; first-use trust is restricted to the
  warned, lab-only `SPLUNK_SSH_ALLOW_TOFU=true` gate.
- Splunk Cloud uses ACS for app installs, app uninstalls, index creation, and
  restarts.
- Splunk Cloud search-tier REST is used for TA-specific account setup, input
  enablement, macros, saved searches, KV Store access, and validation after the
  search API allowlist permits the source IP.
- External collectors, forwarders, OTel collectors, Edge Processor instances,
  Stream forwarders, SC4S, and SC4SNMP run on customer-managed infrastructure,
  even when their destination is Splunk Cloud.

Use [`DEPLOYMENT_ROLE_MATRIX.md`](DEPLOYMENT_ROLE_MATRIX.md) to decide where a
package or workflow belongs. Use
[`CLOUD_DEPLOYMENT_MATRIX.md`](CLOUD_DEPLOYMENT_MATRIX.md) for Cloud-specific
install and configuration behavior.

## Package Policy

`splunk-ta/` is the local package and review cache.

- For public apps, prefer Splunkbase installs. In Splunk Cloud, ACS should fetch
  the compatible Splunkbase release when the app is published there.
- For Enterprise, install from Splunkbase, a URL, or a local `.tgz`, `.tar.gz`,
  `.spl`, `.rpm`, or `.deb` package.
- Splunkbase registry evidence covers release metadata, not package bytes. The
  generic installer redownloads exact Enterprise releases unless a supplied
  SHA-256 proves a cache entry, and validates archive app identity/version before
  upload. Remote URLs require HTTPS plus an operator/publisher SHA-256.
- Use private package uploads only for private or pre-vetted apps that do not
  have a public Splunkbase path.
- Unpacked copies under `splunk-ta/_unpacked/` are review-only artifacts.
- If a package is not Splunk Cloud-compatible as shipped, treat that as a
  package limitation instead of silently repacking it.

## Requirements

Minimum local environment:

- `bash`, `curl`, and Python 3.10 or newer
- `pip install -r requirements-agent.txt` for the local MCP agent server
- Cursor, Codex, or Claude Code for agent-driven use
- Splunk Enterprise REST access on `8089`, or Splunk Cloud ACS plus optional
  search-tier REST access on `8089`, for live app and TA workflows
- a `splunk.com` account for Splunkbase downloads when installing public apps

Common workflow-specific tools include `acs`, `kubectl`, `helm`, `yq`, Docker
or Podman, Terraform, `aws`, `az`, `gcloud`, `node`, `mcp-remote`, and
`splunk-rum`. See [`SKILL_REQUIREMENTS.md`](SKILL_REQUIREMENTS.md) for the
per-skill matrix.

For Splunk Cloud workflows, install the ACS CLI:

```bash
brew install acs
```

For development and CI:

```bash
pip install -r requirements-dev.txt -r requirements-agent.txt
pre-commit run --all-files
```

## Local MCP Agent Server

The repo includes a local MCP server named `splunk-cisco-skills`. It exposes
skill discovery, skill instructions, templates, Cisco product resolution,
dry-run planning, and explicitly gated script execution to MCP-capable clients.
Discovery pagination traverses canonical skills only. Exact deprecated names
remain resolvable as compatibility records with `status` and `replaced_by`, so
the paginated canonical result count is intentionally smaller than the full
manifest identity count.
The code-level execution default is off. The committed Claude Code/Cursor
registrations and the Codex registration helper explicitly enable typed
subprocess planning with `SPLUNK_SKILLS_MCP_ENABLE_EXECUTION=1`, while keeping
generic script execution and mutation disabled.

Set up its Python environment:

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements-agent.txt
```

Claude Code and Cursor use the committed `.mcp.json` and `.cursor/mcp.json`.
Codex stores MCP servers in user config, so register this repo once:

```bash
bash agent/register-codex-splunk-cisco-skills-mcp.sh
```

Direct server starts remain execution-off unless the gate is supplied:

```bash
SPLUNK_SKILLS_MCP_ENABLE_EXECUTION=1 \
  python3 -I agent/run-splunk-cisco-skills-mcp.py
```

Generic skill-script execution is always treated as mutating and requires both
additional server-side gates (all three gates total):

```bash
SPLUNK_SKILLS_MCP_ENABLE_EXECUTION=1 \
SPLUNK_SKILLS_MCP_ALLOW_GENERIC_EXECUTION=1 \
SPLUNK_SKILLS_MCP_ALLOW_MUTATION=1 \
  python3 -I agent/run-splunk-cisco-skills-mcp.py
```

Product resolution and product/capability/file discovery are pure read-only
operations and do not need the subprocess gate. Tool and prompt inputs use
strict, value-safe validation. Every execution also requires a random,
single-use `plan_hash`, `confirm=true`, and an unchanged executable SHA-256
digest plus an unchanged snapshot of the complete `skills/` dependency tree.
Inbound stdio frames, resource inventories, file reads, subprocess queues,
runtimes, and returned output are bounded. Python starts in isolated mode, and
child processes receive a sanitized environment with absolute, attested
interpreters.
See [`SECURITY.md`](SECURITY.md) for the complete trust model.

### Official Splunk MCP Server App And Client Bridge

The separate `splunk-mcp-server-setup` skill targets the official
[Splunk MCP Server 1.2.1 package (Splunkbase app 7931)](https://splunkbase.splunk.com/app/7931).
Place the official archive at `splunk-ta/splunk-mcp-server_121.tgz`; the setup
script checks package version `1.2.1` and SHA-256
`f325418ddd8617eaef26e60b11b67183b62a5641e61654335b13d67a9a0d89db`
before installing from any path.

Repository security review has blocked 1.2.1 from production approval pending
vendor fixes. Local package mutation/activation and completion fail closed by default;
`--accept-nonproduction-package` is for isolated evaluation only and does not
make the release production-safe.

Client bundles use a preinstalled, pinned `mcp-remote@0.1.38` with no `npx`
fallback. Remote targets must use HTTPS; explicit HTTP or insecure TLS is
allowed only for loopback development targets. Completion validation performs
an authenticated MCP `initialize`, `notifications/initialized`, `tools/list`,
and safe `splunk_get_info` call, and checks the shipped `dashboard`,
`monitoring`, `tools`, and `tool_settings` views:

```bash
bash skills/splunk-mcp-server-setup/scripts/validate.sh \
  --completion \
  --mcp-bearer-token-file /tmp/splunk_mcp.token
```

## Repository Map

```text
README.md                         # operator-facing entry point
SKILL_UX_CATALOG.md                # generated product-first skill chooser
SKILL_REQUIREMENTS.md              # generated local-tool and live-access matrix
DEPLOYMENT_ROLE_MATRIX.md          # where apps and workflows belong
CLOUD_DEPLOYMENT_MATRIX.md         # Splunk Cloud install/config behavior
ARCHITECTURE.md                    # internal design and helper boundaries
credentials.example                # documented credential keys and profiles
agent/                             # repo-local MCP server
skills/<skill>/SKILL.md            # skill trigger, instructions, and workflow
skills/<skill>/reference.md        # longer skill-specific reference when present
skills/<skill>/template.example    # non-secret intake worksheet when present
skills/<skill>/scripts/            # shell and Python automation
skills/catalog.yaml                # canonical skill identity, taxonomy, purpose, and alias manifest
skills/shared/deprecated_skill_aliases.md # generated alias migration/omission boundaries
skills/shared/skill_product_registry.json # generated product/capability projection
skills/shared/                     # shared registries, helpers, and generators
splunk-ta/                         # local package cache; binaries ignored
tests/                             # Python and Bats regression coverage
rules/credential-handling.mdc      # secret-handling rule
```

Maintain skill identity only in `skills/catalog.yaml`. Run
`python3 skills/shared/scripts/generate_skill_catalog.py --write` to render the
AGENTS/CLAUDE catalogs, Claude commands, Cursor links, product registry, and
validation identity list; never edit those generated surfaces by hand.
The generated
[`skills/shared/deprecated_skill_aliases.md`](skills/shared/deprecated_skill_aliases.md)
maps every help-only legacy name to its supported replacement and records
capabilities that are intentionally not forwarded.

## What To Read Next

| Question | Read |
|----------|------|
| Which product and skill should I use first? | [`SKILL_UX_CATALOG.md`](SKILL_UX_CATALOG.md) |
| What tools and access does a skill need? | [`SKILL_REQUIREMENTS.md`](SKILL_REQUIREMENTS.md) |
| Where should this app or workflow run? | [`DEPLOYMENT_ROLE_MATRIX.md`](DEPLOYMENT_ROLE_MATRIX.md) |
| How does Splunk Cloud differ from Enterprise? | [`CLOUD_DEPLOYMENT_MATRIX.md`](CLOUD_DEPLOYMENT_MATRIX.md) |
| How is the repo organized internally? | [`ARCHITECTURE.md`](ARCHITECTURE.md) |
| What changed for a deprecated skill name? | [`skills/shared/deprecated_skill_aliases.md`](skills/shared/deprecated_skill_aliases.md) |
| How do I demo the workflows? | [`DEMO_SCRIPTS.md`](DEMO_SCRIPTS.md) |
| How do I contribute safely? | [`CONTRIBUTING.md`](CONTRIBUTING.md) and [`SECURITY.md`](SECURITY.md) |

For a specific skill, read:

1. `skills/<skill>/SKILL.md`
2. `skills/<skill>/reference.md` when present
3. `skills/<skill>/scripts/*`

## Scope

This repo focuses on repeatable skills for Splunk apps and TAs, Splunk
administration, customer-managed collectors, Observability Cloud integrations,
Splunk Agent Observability, Cisco product onboarding, AppDynamics, ThousandEyes,
Salesforce, Box, CyberArk, RSA SecurID, shared web/proxy/parser add-ons, Galileo MCP
tooling, and legacy Galileo workflows.

It does not try to replace vendor-managed control planes or UI-only product
surfaces. When a workflow cannot safely apply a change through supported REST,
shell, IaC, or generated assets, the skill renders a reviewed operator handoff
instead.

## Agent Skills Compliance

This repository follows the public
[Agent Skills specification](https://agentskills.io/specification), including
the published guidance for
[best practices](https://agentskills.io/skill-creation/best-practices) and
[evaluating skills](https://agentskills.io/skill-creation/evaluating-skills).

Compliance is enforced through `tests/check_skill_frontmatter.py` for the
`SKILL.md` contract and canonical `agents/openai.yaml` interface metadata, and
through `tests/check_repo_readiness.py` for catalog links, agent command links,
local artifact guardrails, and this specification callout.

Before opening a pull request, read [`CONTRIBUTING.md`](CONTRIBUTING.md), run
the documented checks, and report security issues through the process in
[`SECURITY.md`](SECURITY.md), not public issues.
