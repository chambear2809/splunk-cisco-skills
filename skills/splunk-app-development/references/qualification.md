# Qualify and release a Splunk app

Reviewed against Splunk documentation on 2026-12-11. Record the selected platform build, Cloud experience, entitlement and tool versions alongside each release. The repository compatibility metadata describes the skill workflow. Each generated app earns its own compatibility claims.

## Build once and inspect those bytes

1. Check the app namespace, owner, versions and dependency constraints. For public distribution verify the unique title and package ID, supported product releases, icon, description and file standards. [Splunkbase packaging and naming](https://dev.splunk.com/enterprise/docs/releaseapps/splunkbase/) Include README, license, support contact, release notes and third-party notices. Retain a dependency inventory and license review. Keep sample data sanitized and release fixtures small.
2. Build the archive, inventory its single top-level app directory and record SHA-256. The packager sets owner-only file and directory permissions and marks the release archive read-only. Keep execute permission on scripts that the target must invoke. Review reload triggers for each custom configuration file and test the reload before release. [Cloud-ready package and config standards](https://dev.splunk.com/enterprise/docs/planapps/cloudready/) Inspect defaults, object sharing, executable modes, binaries, nested libraries and generated UI assets. Confirm admin overrides and secrets stay out of the package. For a multi-tier suite, review each archive's role and the Splunk Packaging Toolkit's manifest, dependency and partitioning guidance. [Package an app](https://dev.splunk.com/enterprise/docs/releaseapps/) · [Packaging Toolkit](https://dev.splunk.com/enterprise/docs/releaseapps/packagingtoolkit/)
   For a manifest-aware release use `slim generate-manifest`, review the root `app.manifest`, run `slim validate "$package"` and inspect tier outputs from `slim partition` where applicable. Validate each artifact selected for delivery. The toolkit and AppInspect have separate version and interpreter requirements. [Packaging Toolkit CLI](https://dev.splunk.com/enterprise/reference/packagingtoolkit/packagingtoolkitcli/)
3. Run the bundled local inspection command. It calls the installed AppInspect CLI and records its report and the artifact digest in the project. Review warnings, future failures and manual checks with an owner and disposition. For an Enterprise-only package, supply a reviewed JSON map of genuinely Cloud-only failing checks with `--enterprise-exceptions`; generic failures still block release. For the Enterprise-only general hosted route the same dispositions cover matching Cloud-only findings. A new hosted failure requires investigation. Review the selected service's additional checks and current criteria. [AppInspect CLI](https://dev.splunk.com/enterprise/reference/appinspect/appinspectcliref/) · [Security best practices](https://dev.splunk.com/enterprise/docs/developapps/testvalidate/securitybestpractices/)
4. Retain the exact package used for hosted inspection, installation and release. Changing source, generated assets, dependencies or repacking requires a new inspection and qualification.

### Prepare the starter for its first release

Replace the fixture identifiers with names owned by the project. The examples use `sample:events`, `sample_fields`, `sample_input` and `starter_double`. Keep stanza names, UCC service and helper names, macros, dashboard queries and regression fixtures aligned. Document any migration for names already installed by users. Replace the author placeholder and supply the license and support owner. The starters disable Splunkbase update checks for private distribution. For a public listing review `[package] check_for_updates` in app.conf or `meta.checkForUpdates` in UCC globalConfig.json.

The parsing fixture keeps its search-time fields app-scoped. For a TA consumed from Search, ES, ITSI or a companion app, export the required field definitions and transforms in `metadata/default.meta`. Search the fixture from the consumer's namespace as a reader. Keep setup endpoints and private KV collections scoped to the owning app. [Knowledge object permissions](https://dev.splunk.com/enterprise/docs/developapps/manageknowledge/)

For an internal Enterprise app, the app.conf specification permits omitting `[package] id`. New Splunkbase listings require it. Preserve the identity of an existing app, inspect the intended distribution archive, and resolve any AppInspect identity finding before release. [Splunk Enterprise app.conf reference](https://help.splunk.com/en/splunk-enterprise/administer/admin-manual/10.6/configuration-file-reference/10.6.0-configuration-file-reference/app.conf)

For modular inputs with platform-specific executables, Splunk documents architecture-specific bin directories and a platform-neutral entry point. The skill's dual-target archive check expects Linux x86-64 or portable dependencies. If collection requires native Windows or macOS libraries, build a separate collector artifact for the customer-managed tier and qualify the Cloud search artifact independently. Record the component and host for each runtime claim. [Modular input layout](https://dev.splunk.com/enterprise/docs/developapps/manageknowledge/custominputs/modinputsoverview) · [Cloud-ready app requirements](https://dev.splunk.com/enterprise/docs/planapps/cloudready/)

The documented toolchain builds the UCC starter for Python 3.13 (Splunk Enterprise 10.9 removes Python 3.9; Python 3.13 is the default interpreter and Python 3.14 is opt-in via `python.required = 3.14`). The builder reads the major and minor version of `SPLUNK_UCC_PYTHON` (defaulting to the interpreter running setup), uses it for wheel resolution, and fills missing `python.required` settings in generated interpreter stanzas. Review any existing overrides. Dual-target builds default to `manylinux_2_17_x86_64`. For an Enterprise-only collector, `SPLUNK_UCC_PLATFORM` can select the wheel tag for its actual host. Verify dependency availability, the embedded interpreter and the generated handlers on the input and search tiers. [Splunk Python compatibility](https://dev.splunk.com/enterprise/docs/developapps/python-compatibility/specify-python-compatibility/)

## Runtime evidence

Use an isolated deployment with representative topology. A single-instance Docker smoke test can establish single-instance Enterprise behavior. A Cloud pass requires observations from the intended Cloud experience. Splunk Cloud Developer Edition access and features are subject to the preview terms. [Enterprise Docker app installation](https://splunk.github.io/docker-splunk/advanced/APP_INSTALL.html) · [Splunk Cloud Developer Edition](https://dev.splunk.com/enterprise/docs/testappsscde/)

| Test | Required observation for a relevant app |
|---|---|
| Fresh install and permissions | Exact app ID/version available in the intended namespace on every required tier. Consumer can read the intended objects. Unauthorized role cannot change setup. |
| Ingest and normalization | Compare fixture count, boundaries, timestamps, sourcetype, extracted fields and CIM dataset membership to expected values. Check dropped, duplicated and malformed events. |
| UCC collection | Configuration is empty or disabled initially. Configure an instance in the lab, observe an emitted event, restart and verify checkpoint continuation. Exercise two independent instances and a transient source failure. |
| Search and visualization | Dispatch the saved search or SPL2 module under the consumer role. Open the navigation target and each shipped dashboard. Confirm panel data, time and macro alignment. For a no-dashboard TA retain the inventory. |
| Availability and performance | Record input lag, run duration, skipped searches, per-input memory and throughput on representative data. Check cluster placement, failover, duplicate scheduling and checkpoint ownership. |
| Upgrade and recovery | Start from a supported prior version with local overrides and data. Install the new bytes, validate migration and restart implications, and rehearse recovery of app code plus persistent state. Document any non-reversible schema change. |
| Operations | Observe sanitized structured logs, health and actionable errors. Document alert owner, how to disable collection, back up KV/checkpoints, revoke credentials and uninstall. |

For the UCC fixture, unpack the verified archive in a fresh directory. Run `python -I -S "$project/tests/check_ucc_fixture.py" "$unpacked/$app_id"` using the selected Python version. This exercises the shipped helper, SDK input parser and event writer using the packaged libraries and an in-memory checkpoint service. For a source test, install `$project/$app_id/package/lib/requirements.txt` in a test environment and omit the unpacked-app argument. Test KV Store connectivity, ACLs and persistence on the deployed runtime.

For larger add-ons use Splunk's pytest-splunk-addon for data quality and CIM cases, the UCC test framework for generated setup/input behavior, and the SmartX UI library for browser-level checks. Keep the test configuration, expected fixture outcomes and failure logs outside the distributed app. [pytest-splunk-addon](https://splunk.github.io/pytest-splunk-addon/) · [UCC test](https://splunk.github.io/addonfactory-ucc-test/) · [SmartX UI](https://splunk.github.io/addon-factory-smartx-ui-test-library/)

Start the smoke report with the JSON identity emitted by `validate.sh verify`. Add `platform` (`enterprise` or `cloud`), `environment` (`nonproduction` or `production`), `platform_build`, `topology`, `status` and `checks`. Include `cloud_experience` (`classic` or `victoria`) for Cloud. Use the observed release and build, for example `10.6.0.5 build 86587d4e3b27`. When the build identifier is opaque, add the numeric `product_version` from the same deployment. Each check records its name, passed or failed status and a sanitized observation. For a passing report, include exactly one `installed-version` check with the app ID and version read from the deployment in separate fields. For example, an installed dashboard might report:

```json
{"name": "installed-version", "app_id": "example_dashboard", "app_version": "1.0.0", "status": "passed", "observed": "Read from apps/local on the test search head"}
```

Use the same topology description when retesting the same deployment configuration. Record a failed check if deployment verification stops before the remaining checks can run. Requalify older passes that only contain free-text version observations.

Run `record-runtime` against the tested archive. It retains results by archive, tested platform version, deployment topology and Cloud experience in `evidence/runtime/<archive-sha256>/receipts.json`. A failed recheck updates the relevant qualification and returns an error. Earlier per-platform receipts remain usable for claims supported by their recorded version. Production installation requires passing nonproduction evidence for the selected Cloud experience. The installer records the qualified report digest and hosted inspection request alongside its upload decision.

## Distribution channels

| Operation | Operator decision | Completion evidence |
|---|---|---|
| Hosted AppInspect | Choose the exact artifact and appropriate private Classic, private Victoria or public distribution route. Authorize the upload separately. | Save request ID and final report. Successful request processing still requires review of the checks. Local inspection, hosted Cloud vetting and public listing approval have distinct outcomes. [AppInspect API](https://dev.splunk.com/enterprise/docs/developapps/testvalidate/appinspect/useappinspectapi/) · [Cloud vetting](https://dev.splunk.com/enterprise/docs/releaseapps/cloudvetting/) |
| Private Cloud install | Select stack, experience, install/update, environment, full or targeted scope where supported and explicit ACS legal acknowledgement. Confirm eligibility including regulated environments and scope with the administrator. | Reconcile asynchronous status until the selected deployment shows the expected app and version. Then validate actual data, views or commands. Use nonproduction Cloud smoke evidence before production. [ACS private apps](https://help.splunk.com/en/splunk-cloud-platform/administer/admin-config-service-manual/10.6/administer-splunk-cloud-platform-using-the-admin-config-service-acs-api/manage-private-apps-in-splunk-cloud-platform) |
| Splunkbase | Select publisher, app identifier, new listing or existing release, distribution/support settings, platform compatibility, CIM versions, notices and release notes. Confirm public distribution intent and any publisher or legal steps in the publisher portal. Explicitly select Enterprise-only listing information when applicable. | Retain the listing, package and release identifiers separately. Record submission, review, approval and visibility as observed. Check the portal for required metadata, terms, review issues or publication steps. [Splunkbase API](https://dev.splunk.com/enterprise/docs/releaseapps/splunkbase/use-splunkbase-api/) · [Approval criteria](https://dev.splunk.com/enterprise/docs/releaseapps/splunkbase/approvalcriteria/) · [Splunkbase release notes](https://dev.splunk.com/enterprise/docs/relnotes/relnotes-splunkbase/whatsnew/) |

Plan upgrades and rollback per channel. For Cloud review the supported uninstall, update and reinstall paths on that stack before installation. Preserve local settings and any mutable state separately. For Splunkbase review how to retire a release and notify consumers. Record outstanding human review items and platform-specific restrictions in the release handoff.

### Smoke report check names

Each report includes `installed-version` with the version and target readback. Record these additional named checks for the starter. Add further checks for extensions, topology, upgrade and failover as appropriate.

| Starter | Check names and how to obtain the observations |
|---|---|
| Parsing | `ingest`: send the generated sample through the chosen test input with sourcetype `sample:events`. `fields`: in the app namespace, search the test index over the fixture's event time and verify `level=info` and `message=starter`. `dashboard-inventory`: report the views present and their results, or provide no-dashboard inventory. |
| UCC | `ingest`: enable a fixture instance and observe its first event. `checkpoint`: restart and verify the next cursor on the same instance. `dashboard-inventory`: distinguish setup/input management views from any shipped data dashboards. |
| Dashboard | `dashboard-visible`: open the app's default dashboard as a reader. `panel-results`: the shipped table displays a single row with status `starter`. Test with the actual dashboard, including its data source. |
| SPL2 | `module-export`: confirm the installed module is present in the app's namespace. `module-result`: evaluate `starter_double(7)` in the SPL2 editor in that namespace and observe 14. |

### Command examples

Set `release_sha` to the SHA-256 reviewed for this exact operation. Passing it prevents a different inspected build at the same path from being selected. The paths below are operator-selected. Set `skill`, `project` and `package` as in the main guide. Place token values in owner-only files. For installation supply `SPLUNK_CLOUD_JWT_FILE` and `SPLUNK_APPINSPECT_TOKEN_FILE` as paths. Use the published ACS and publisher legal terms to obtain authorization for the selected action.

```bash
bash "$skill/validate.sh" inspect-hosted --project "$project" --package "$package" --expected-sha256 "$release_sha" \
  --route private-victoria --token-file "$inspect_token_file" --opt-in

bash "$skill/validate.sh" install-cloud --project "$project" --package "$package" --expected-sha256 "$release_sha" \
  --stack "$stack" --experience victoria --environment nonproduction \
  --scope local --target-search-head shc1 --dry-run

# After reviewing the exact destination and scope, authorize this private installation.
bash "$skill/validate.sh" install-cloud --project "$project" --package "$package" --expected-sha256 "$release_sha" \
  --stack "$stack" --experience victoria --environment nonproduction \
  --scope local --target-search-head shc1 --opt-in --accept-acs-legal

# Independently authorize uploading a draft release to an existing numeric listing.
bash "$skill/validate.sh" submit-splunkbase --project "$project" --package "$package" --expected-sha256 "$release_sha" \
  --app-id "$listing_id" --product-version "$qualified_version" \
  --release-notes "$notes" --token-file "$publisher_token_file" --opt-in
```

To create a new draft listing, replace the numeric listing ID with `--name`, `--description` and `--short-description`. To submit a draft for review, add `--submit-review --accept-agreement` after the owner has reviewed the Developer Agreement. For a published listing, pass its ID and update the release without `--submit-review`. Add `--public` to request release visibility after approval. Splunkbase requires the publisher to accept its API terms. Complete outstanding listing fields in the publisher portal. For an Enterprise-only public listing, select that target in the portal and pass `--enterprise-listing-confirmed`. [Publisher workflow](https://dev.splunk.com/enterprise/docs/releaseapps/splunkbase/use-splunkbase-api/)

For each `--product-version`, record passing nonproduction evidence on every advertised deployment platform. A test on 10.6.0.5 supports a 10.6 family claim. Each `--cim-version` needs a passed check named for the claim, such as `cim-5.x`, with the tested CIM version, dataset and observed mappings. For `--platform linux`, include an Enterprise check named `os-linux` documenting the tested OS and entry points. Public and review operations default to `independent` when the OS is omitted. That choice requires an `os-independent` check describing the portability review and runtime evidence across the supported operating systems. Select a specific operating system when qualification is narrower. Public and review actions also require a current hosted receipt for the `public` route on dual-target apps or the `general` route for Enterprise-only apps. [Splunkbase release metadata](https://dev.splunk.com/enterprise/reference/splunkbase/api/releases/)

### Recovering a release operation

- **Hosted AppInspect.** Use `status --service appinspect --request-id ID --route ROUTE` with the original project, archive and token file (or `SPLUNK_APPINSPECT_TOKEN_FILE` from environment/`credentials`). Status can resume the ID returned for the verified upload. Release qualification requires the saved receipt and current journal entry to identify the same successful request. If the upload response was lost, the journal is missing, or an older entry lacks an upload binding, reconcile the previous run and explicitly authorize `inspect-hosted --new-inspection --opt-in` for the same bytes and route. This archives prior evidence and starts a new run. Local Enterprise-only exceptions recorded by older skill versions need a fresh local inspection to establish a successful CLI exit. [AppInspect API](https://dev.splunk.com/enterprise/reference/appinspect/appinspectapiepref/)
- **Private Cloud installation.** Repeat the original install command or run `validate.sh cloud-status` (read-only, no `--opt-in` or `--accept-acs-legal` required) to read back progress. Exit 3 means pending. A short ACS `Retry-After` on an idempotent status readback is retried once; long or invalid values print a retry-time hint without blocking. POST rate limits are never replayed automatically: the journal preserves ambiguous submissions, while explicit rejected requests are cleared and print the validated retry interval. If ACS reports an installation without a version, verify the version on the target and reconcile the operation with the stack administrator. The automated gate requires a matching app and version. For a Classic response with an empty name, keep the package filename from the upload. For a stack-level 404, check the destination and the JWT issued for that stack or search head. [ACS app endpoints](https://help.splunk.com/en/splunk-cloud-platform/administer/admin-config-service-manual/10.5.2605/admin-config-service-acs-api-endpoint-reference/admin-config-service-acs-api-endpoint-reference)
- **Splunkbase.** Use `--hide` to explicitly hide a release or `--clear-cim-versions` to clear CIM metadata without altering other fields. Immutable build copies are preserved by SHA-256 under `dist/artifacts/` for rollback or re-submission.
- **Splunkbase.** Use `status --service splunkbase --request-id PACKAGE_ID` with the original project, archive and token file to check package validation. After a write with an unknown outcome, compare the stage and IDs in `release-evidence/journal.json` with the publisher portal before taking further action.

### Offline Enterprise fixture check

With a locally available official Splunk Enterprise Docker image, run the following after local inspection. For the parsing starter the helper checks effective field extraction settings. For Dashboard Studio it runs the packaged panel search. For UCC and SPL2 it checks packaged fixture files and configuration. Each run reports the Enterprise build. Docker runs without network access and removes the disposable container after the check.

```bash
bash "$skill/smoke_offline.sh" --project "$project" --package "$package" --image "$local_splunk_image"
```

Use a running deployment for browser rendering, live ingestion, KV Store persistence and Cloud placement. Record those observations with the tested archive.
