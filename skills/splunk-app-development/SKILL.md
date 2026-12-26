---
name: splunk-app-development
description: "Use when developing, scaffolding, updating, validating, packaging or releasing a Splunk Platform app or Technology Add-on (TA) for Splunk Cloud Platform or Splunk Enterprise. Includes UCC modular inputs, parsing and CIM, dashboards, SPL2 modules, AppInspect, private Cloud installs and Splunkbase releases."
compatibility: "Splunk Cloud Platform 10.5.2605: conditional. Follow documented package, entitlement, topology, and customer-managed runtime guardrails; self-managed paths use the separate Enterprise 10.9 compatibility contract."
metadata:
  splunk_enterprise_10_9: "conditional"
  enterprise_10_9_compatibility_verified: "2026-12-25"
  splunk_enterprise_10_6: "conditional"
  enterprise_compatibility_verified: "2026-10-05"
  splunk_cloud_10_5: "conditional"
  compatibility_verified: "2026-08-20"
---

# Splunk app and add-on development

## When to Activate

Use this workflow to create a TA, a search app, or a companion app, to extend an existing project, and to prepare a release. For installing an existing package use [Splunk App Install](../splunk-app-install/SKILL.md).

## Workflow Overview

```text
┌───────────────┐   ┌─────────────────┐   ┌──────────────────┐
│ Select target │ → │ Scaffold & build │ → │ Inspect & test   │
└───────────────┘   └─────────────────┘   └──────────────────┘
                                            │
                                            ▼
                             Authorize each release action
```

**Default target: Splunk Cloud Platform and Splunk Enterprise.** Record the exact supported releases, Cloud experience, region restrictions, collection host and search tier in the project intake. A TA that collects on a customer-managed heavy forwarder can still support Cloud searches. Identify which pieces go on each tier before proposing an Enterprise-only release.

**Enterprise-only is an explicit choice.** Present the constraint, the feature or topology affected, and an available dual-platform design if one exists. Ask the developer to choose. Record the reason using both flags below and carry the limitation into the app README, support matrix, handoff and Splunkbase listing. A failed Cloud check alone cannot authorize a change of target.

## Prerequisites

| Tool or access | Used for | Verify |
|---|---|---|
| Bash and Python 3.10+ on Linux, macOS or a Linux environment on Windows | Project creation, file locking and packaging | `python3 --version` |
| Splunk AppInspect CLI in a supported Python environment | Local inspection of release bytes | `splunk-appinspect --help` |
| Splunk UCC generator for a UCC starter | Generate and package the add-on | `ucc-gen --version` |
| Disposable Enterprise or authorized nonproduction Cloud deployment | Observe installed behavior and upgrade | Record its version/build, topology and tester |
| Service-specific protected credential files | Selected external release operation | Use the command's help and the repository credential helpers |

Install authoring tools in an isolated environment. Select mutually supported Python and tool versions, record those versions in CI and review upgrades. Use the official [AppInspect CLI reference](https://dev.splunk.com/enterprise/reference/appinspect/appinspectcliref/) and [UCC command reference](https://splunk.github.io/addonfactory-ucc-generator/commands/).

A local authoring environment can be prepared with the following commands. This workflow was exercised with Python 3.13. Keep these build tools outside the app. Recheck their supported versions before updating the pins.

```bash
python3.13 -m venv .venv-splunk-developer
source .venv-splunk-developer/bin/activate
python -m pip install 'splunk-add-on-ucc-framework==6.6.1' 'splunk-appinspect==4.4.1'
```

## Examples

Run from the repository root with a new project directory outside the release package.

```bash
skill=skills/splunk-app-development/scripts
project="$PWD/work/example-ta"
bash "$skill/setup.sh" --phase init --project "$project" --starter parsing --app-id TA_example
bash "$skill/setup.sh" --phase build --project "$project"
package="$project/dist/TA_example-0.1.0.tgz"
```

Choose `parsing` for event breaking and search-time fields, `ucc` for modular collection with a setup UI, `dashboard` for a Dashboard Studio search app, or `spl2` for a module on a supported build. For an existing app retain its ID, inspect source, dependencies and license, and work in a separate project directory using the generated project configuration and matching source layout. Never initialize over an existing project.

An explicitly selected Enterprise-only project can be initialized with:

```bash
bash "$skill/setup.sh" --phase init --project "$PWD/work/local-app" \
  --starter dashboard --app-id local_ops --target enterprise-only \
  --accept-enterprise-only --reason 'Depends on a customer-operated Enterprise management tier'
```

For other app IDs or versions, set `package` to the archive reported by the build. Run local checks after every build. Preserve each report, tool version, digest, findings and dispositions with the release.

```bash
bash "$skill/validate.sh" inspect --project "$project" --package "$package"
bash "$skill/validate.sh" verify --project "$project" --package "$package"
bash "$skill/validate.sh" smoke-template --project "$project" --package "$package" > "$project/smoke-result.json"
# Fill in the observed deployment, installed app identity and check results.
# Set each check and the overall status to passed or failed before recording.
bash "$skill/validate.sh" record-runtime --project "$project" --package "$package" \
  --smoke-report "$project/smoke-result.json"
bash "$skill/validate.sh" summary --project "$project" --package "$package"
```

Bump the release version and increment the integer build number cleanly across `project.json`, `app.conf`, `app.manifest`, and `globalConfig.json`:

```bash
bash "$skill/setup.sh" --phase bump --project "$project" --version 0.2.0
```

## Development and qualification

1. Capture non-secret requirements using [the intake](template.example). Map each requested feature, licensed product and deployment tier to a row in the [authoring matrix](references/feature-coverage.md). Discuss a separate TA and search app when collection and visualization have different owners or deployment targets.
2. Put shipped defaults in `default/` and ACLs in `metadata/default.meta`. Limit exports to objects consumers need. Store administrator overrides, live credentials, test evidence and build tools outside the archive. Document configuration, permissions, dependency licenses, data retention, logging, sample searches, troubleshooting and upgrade behavior.
3. Use [the engineering and release guide](references/qualification.md) for development tools, fixture tests, inspection routes, operational qualification and distribution. Use realistic sanitized input and least-privilege users. Test the exact archive on every claimed target.
4. Set the release version in `project.json`. Use `--build` at initialization to continue an existing app's positive integer build sequence. For later releases, keep `project.json` and build evidence with the source. The builder stamps the packaged app.conf and records the build number, SHA-256 and digest-specific `immutable_archive` path in `build-evidence.json`. Use that archive for release qualification. Review the [starter verification results](references/verification.md) for known warnings and test boundaries.
5. Report separate outcomes for built, locally inspected, hosted inspection, installed, runtime-qualified, submitted for review and published. Include the project path, artifact SHA-256, target, evidence locations, untested cells, support owner and rollback procedure.

## TA Completion Gate

For a data-producing TA, exercise the data ingest path on the intended input, parsing and search tiers. Confirm the index, sourcetype, event time and required fields. Open the pre-built/package-shipped dashboards as a consumer and verify they are visible, macro-aligned and returning data. If the package ships no dashboards, record its view inventory as evidence. [Shared TA completion gate](../shared/ta_completion_gate.md)

## External release actions

Each action requires explicit authorization for its own operation, destination, scope and artifact. Show the operator the digest and target before requesting credentials. Use protected files through the documented helper. Keep service tokens, passwords, signed upload URLs and unredacted responses out of evidence and chat. Consult each action's help for its required parameters:

```bash
bash "$skill/validate.sh" inspect-hosted --help
bash "$skill/validate.sh" install-cloud --help
bash "$skill/validate.sh" submit-splunkbase --help
bash "$skill/validate.sh" status --help
```

## Troubleshooting

| Symptom | Action |
|---|---|
| Missing UCC or AppInspect command | Activate the intended toolchain and record its Python and package versions. Rebuild using the same dependencies as CI. |
| Package or report identifies a different version or SHA | Rebuild once, inspect that exact archive, rerun its smoke tests and select it for release. |
| Local AppInspect reports failure, error or manual review | Review check IDs and affected files. Fix blocking findings. Record manual review outcomes. Obtain the required hosted route result for a Cloud installation. |
| Collection works on a forwarder but fields are missing in search | Verify parsing-tier placement, search-head knowledge, export scope, sourcetype and user permissions. |
| Private install or Splunkbase review remains pending | Reconcile recorded remote identifiers with the service before retrying a write. Preserve the last observed state. |
