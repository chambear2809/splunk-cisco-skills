# Splunk Enterprise 10.9.0.3 local validation

This December 25, 2026 UTC run used fresh, network-isolated Linux amd64
containers running Splunk Enterprise `10.9.0.3` (build `ea9017c935fa`, released
December 18, 2026). Authenticated `/services/server/info` confirmed `10.9.0.3`.
The [reproduction instructions](../CONTRIBUTING.md#local-ta-validation) pin the
image by digest
(`splunk/splunk@sha256:7a74b769f3c2c740bc2ab9a712612770cf96df3288598cae514e9497420d498c`).
Tests use temporary local credentials and synthetic events, expose no ports,
and mount no host directories.

## What the checks establish

| Check | Observed result | Limit |
| --- | --- | --- |
| Validator interfaces | All 113 Enterprise-applicable skills accepted `validate.sh --help` inside the `10.9.0.3` image | Verifies the command interface only |
| Offline smoke suites | All 11 self-contained suites passed inside the `10.9.0.3` image (after fixing `noexec` `/tmp` executable-bit checks in `splunk-enterprise-public-exposure-hardening` and `splunk-platform-pki-setup` and updating the SVD-floor smoke fixture from EOS `9.4.5` to `10.2.1`) | Local render and configuration checks do not exercise an external service |
| Live download resolvers | `hbs_resolve_latest_enterprise_download_metadata` (`tgz`, `deb`, `rpm`) and `hbs_resolve_latest_universal_forwarder_download_metadata` (`linux/amd64`, `linux/arm64`, `macos/arm64`, `macos/universal2`, `macos/auto`, `windows/x64`) all resolved `10.9.0.3` against live `splunk.com` pages | Resolved metadata and official SHA-512 checksums; did not perform a live host OS install |
| Reviewed app archives | Local REST returned the expected version for 90 primary app roots across 48 registry owners | Only metadata and views were loaded; foreign-platform dependencies were not executed |
| View registration | 245 Enterprise XML views across 50 primary roots were present in the expected app namespace | Registration alone does not prove visibility or populated panels |
| Readiness doctor | All 65 generated searches across 59 packs returned the expected counts for 274 events and 269 distinct sourcetypes | Lab JSON extraction supplies grouping fields; does not establish vendor parsing or CIM compliance |
| Platform | Created and read back a local index, sent a synthetic HEC event, found it exactly once, verified a saved search and Dashboard Studio definition, and observed both `current` and `cohosted` KV Store statuses `ready` on `10.9.0.3` | No browser rendering, remote storage, migration, or restore test |
| Web and proxy | Completion validator found all 12 selected apps and one event per product in `main` (`PASS: 25 | WARN: 0 | FAIL: 0`) | Metadata and tagged synthetic events exercise the checks independently of real collectors |
| Cisco ASA | Rendered the skill and ran its strict validator against the `6.1.2` dashboard and synthetic data (`PASS: 14 | WARN: 0 | FAIL: 0`) | No firewall or SC4S receiver was connected |
| CIM data models | All seven ASA pivot roots (Alerts, Authentication, Certificates, Change, Intrusion Detection, Network Sessions, Network Traffic) returned one match each on `10.9.0.3` | Lab event types and tags supplied the model constraints |
| Cisco email and web gateways | Strict completion rejected an email-only dataset and passed after web data arrived using the reviewed ESA and WSA macros and views | Checks the two macro-scoped counts and visibility through REST |
| Field extractions | Loaded reviewed `props.conf` / `transforms.conf` rules and verified ASA, Apache, NGINX, Squid, and Cisco Enterprise Networking `4.0.80` SD-WAN BFD search results | Covers one input format per package |
| GitHub collector | Executed reviewed GitHub `4.0.2` collector pagination and checkpoint resume against a mock API in an isolated `10.9.0.3` container | In-memory checkpoint store; no live GitHub authentication |
| Distributed topologies | Indexer cluster manager + 2 peers (replication + hot bucket roll), Deployer + 3 SHC members (captain elected & all 3 `Up`), and Deployment Server + client (enrolled, app `1.0.0` delivered, live validator passed) all passed on `10.9.0.3` | Separate internal Docker networks without failover simulation |
| Premium package metadata | Verified publisher digests and read back all 20 app identities and 178 XML views across Enterprise Security `8.9.0` (build `316325`) and ITSI `5.0.3` (build `121206`) with zero mismatches on `10.9.0.3` | Staged metadata and views only; did not run licensed installers or post-install steps |

## Real 10.9 findings discovered and fixed during validation

1. **Splunk Enterprise download page parser (`host_bootstrap_helpers.sh`)**: Live `splunk-enterprise.html` carried a stale `10.4.2` heading alongside `10.9.0.3` download links, causing the strict single-heading check to fail for `tgz`, `deb`, and `rpm`. Fixed to derive the unambiguous Linux release version from the verified download links while still failing closed on conflicting download versions.
2. **Universal Forwarder macOS ARM64 naming (`host_bootstrap_helpers.sh`, `splunk-universal-forwarder-setup`)**: UF `10.9.0.3` renamed Apple Silicon packages from `-darwin-universal2.` to `-darwin-arm64.` (`data-arch="ARM"`). Added `arm64` support and `arm64`/`universal2` compatibility fallback across macOS resolvers and setup validation.
3. **Linux root execution removal (`splunk-enterprise-host-setup`)**: Enterprise `10.9` removes running as `root` on Linux and ignores `--run-as-root`. Added fail-closed rejection of `--service-user root` in `setup.sh`.
4. **Enterprise `9.4` End of Support (`2026-12-16`)**: Recorded official support end dates through `10.9` (`2028-12-18`) and marked `10.7` and `10.8` as Cloud-only trains (`Not Released` on Enterprise) in `splunk_platform_versions.json`.
5. **Hardened `noexec` `/tmp` smoke checks (`splunk-enterprise-public-exposure-hardening`, `splunk-platform-pki-setup`)**: Running the offline smoke suites inside the `10.9.0.3` container exposed `[[ -x ]]` failures on `noexec` `/tmp` mounts even when generated scripts had mode `0755`. Updated both smoke suites to check the `S_IXUSR` permission mode bit directly.
6. **Splunk Operator for Kubernetes (`splunk-enterprise-kubernetes-setup`)**: Live verification confirmed SOK `3.3.0` docs (`10.6–10.9`, K8s `1.35–1.37`, `KVService` beta) and Helm charts are published on `splunk.github.io/splunk-operator`, but `docker.io/splunk/splunk-operator:3.3.0` and the GitHub `3.3.0` CRD release manifest are not yet published as of `2026-12-25`. SOK remains fail-closed (`blocked`) for Enterprise `10.9` until those official artifacts publish.

## Remaining deployment evidence

- Optional local AppInspect/UCC starter builds (`test_live_app_starters`) were skipped because `splunk-appinspect` and `ucc-gen` are not installed on this test host.
- Licensed ES/ITSI installation, post-install configuration, real product collectors/devices, and isolated SOAR validation remain separate environment-gated checks.
- See the [Enterprise 10.9 Compatibility Matrix](../SPLUNK_ENTERPRISE_10_9_COMPATIBILITY.md) and [Enterprise 10.9 Validation Ledger](../SPLUNK_ENTERPRISE_10_9_VALIDATION_LEDGER.md) for per-skill status and package evidence.
