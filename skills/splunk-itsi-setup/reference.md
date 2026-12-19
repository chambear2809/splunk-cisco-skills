# Splunk ITSI Setup — Reference

Operational reference for the install-and-validate workflow exposed by
[`SKILL.md`](SKILL.md). The skill prepares the **Splunk IT Service
Intelligence** (ITSI) bundle handoff and verifies the post-install state. Live ITSI
content management (entities, services, KPIs, NEAPs, content packs, service
trees) lives in the separate `splunk-itsi-config` skill.

## Product Identity

| Property | Value |
|---|---|
| Product name | Splunk IT Service Intelligence |
| Premium license | Required (separate from Splunk Enterprise license) |
| Splunkbase listing | [App ID 1841](https://splunkbase.splunk.com/app/1841) |
| Repository-verified package | `5.0.3`, build 121206 (`SA-ITOA`), SHA-256 `87d55ae8eb854893b18fbd2c863641054238eebd456c9a6c87299653b772b219` |
| Current public release | `5.0.3` (Splunkbase lists Enterprise 10.4 through 10.9) |
| Primary internal app | `SA-ITOA` (the engine; UI ships in `itsi`) |
| Bundled apps | `SA-ITOA`, `itsi`, `SA-UserAccess`, `SA-ITSI-Licensechecker`, plus optional `DA-ITSI-*` content packs |
| Deployment placement | Search-tier role (search head, SHC member via deployer) |

Refer to Splunk Docs for canonical version compatibility:

- [Splunk ITSI install / upgrade overview](https://help.splunk.com/en/splunk-it-service-intelligence/splunk-it-service-intelligence/install-and-upgrade)
- [Splunk products version compatibility matrix](https://help.splunk.com/en/splunk-enterprise/release-notes-and-updates/compatibility-matrix/splunk-products-version-compatibility/splunk-products-version-compatibility-matrix)
- [Plan your ITSI deployment, including Splunk Cloud requirements](https://help.splunk.com/en/splunk-it-service-intelligence/splunk-it-service-intelligence/install-and-upgrade/5.0/planning/plan-your-itsi-deployment)

The shared installer defaults to verified `5.0.3`. Generic bundle and REST
upload of the multi-app archive are rejected because they omit packaged apps.
Use the reviewed multi-app extraction handoff. Package identity and
checksum verification do not validate every native-object or content-pack
workflow; review ITSI 5.0 contracts before using `splunk-itsi-config`. Although
ITSI 5.0.x is supported on Enterprise 10.6, postpone the cohosted PostgreSQL
KV Store migration using `postgresMigrateOnStartup = false` until the installed
apps permit migration. See the host and KV Store admin skills for the gated
upgrade procedure.

## Topology Placement

| Role | Place ITSI here? |
|---|---|
| Standalone search head | Yes — ITSI installs and runs end-to-end |
| Search Head Cluster (SHC) member | Yes — install via the SHC deployer, never directly on members |
| SHC deployer | Stage the bundle here; do not enable ITSI scheduler activity |
| Indexer cluster peer | No — ITSI does not run on indexers; only the relevant TAs (CIM, OS, etc.) belong on indexers |
| Cluster manager / license manager | No |
| Heavy forwarder | No |
| Splunk Cloud Victoria | Self-service install for eligible stacks; otherwise file a Splunk Cloud Support ticket |
| Splunk Cloud Classic | Splunk Cloud Support managed install |

## Splunk Cloud vs Enterprise Differences

| Aspect | Splunk Enterprise | Splunk Cloud |
|---|---|---|
| Install path | Splunkbase → REST `/services/apps/local` (or Deployer bundle for SHC) | Coordinate the multi-app install with Splunk Cloud Support |
| Restart | Always required after install | ACS reports `restartRequired=true`; only call `acs restart current-stack` when set |
| KV Store sizing | Operator-managed | Stack-managed; review with Splunk Cloud Support before enabling many KPIs |
| Backup / restore | Local `splunk backup` workflow | Stack-managed; no operator-side backup steps |
| License application | Operator applies the ITSI license slice | Pre-applied at the stack level |

## Installed Apps After Bootstrap

| App | Purpose |
|---|---|
| `SA-ITOA` | Service definitions, KPIs, base searches, event management engine |
| `itsi` | UI: glass tables, service analyzer, deep dives |
| `SA-UserAccess` | Role-based access control for ITSI |
| `SA-ITSI-Licensechecker` | Validates the ITSI license slice |
| `DA-ITSI-CONTENT-*` | Optional content packs (separate Splunkbase listings) |

## REST / KV Surface Validated by `validate.sh`

The validator confirms presence of these signals:

| Endpoint | Purpose |
|---|---|
| `GET /services/apps/local/SA-ITOA` | App installed and enabled |
| `GET /services/apps/local/itsi` | UI app installed and enabled |
| `GET /servicesNS/nobody/SA-ITOA/storage/collections/config` | KV Store reachable for ITSI namespace |
| `GET /servicesNS/nobody/SA-ITOA/configs/conf-itsi/itoa` | Engine settings reachable |

## Key Operational Caveats

1. **License gate.** Install succeeds without a license, but core scheduler
   functionality is gated. Apply the ITSI license slice before declaring the
   deployment "ready."
2. **KV Store hygiene.** ITSI is KV-Store-heavy. Run
   `| rest /services/server/info splunk_server=local | fields kvStoreStatus`
   before bulk content load.
3. **Deployer push order on SHC.** Stage `SA-ITOA`, then dependent apps
   (`SA-UserAccess`, content packs). Apply the bundle, then validate from any
   member.
4. **ThousandEyes integration.** When `ta_cisco_thousandeyes` is also present,
   the alert action `thousandeyes_forward_splunk_events` becomes available and
   the `itsi_episodes` KV collection is shared with the integration. The
   ThousandEyes validator surfaces this as integration-readiness.
5. **Restart semantics.** Enterprise: `splunk restart` on the search head
   (members via SHC deployer push). Cloud: `acs status current-stack` first,
   only restart when ACS asks.
6. **ITSI 5.0 boundary.** ITSI `5.0.3` package identity is checksum-verified
   and Splunkbase lists Enterprise 10.4 through 10.9 support. Native-object and content-pack
   workflows still require review; do not promote 4.21.2 configuration
   assumptions to 5.0 without validation. Defer 10.6's cohosted KV Store
   migration while ITSI 5.0.x requires it.

## Troubleshooting

| Symptom | Likely cause | Action |
|---|---|---|
| `SA-ITOA` missing after install | The multi-app handoff did not unpack into `etc/apps` (permissions, low disk) | Restore the reviewed 19-app bundle into `etc/apps`, start Splunk as its service owner, and run `validate.sh` |
| `validate.sh` reports KV Store down | KV Store didn't restart after upgrade | `splunk start kvstore` (Enterprise) or open a ticket (Cloud) |
| ITSI UI 500s on first open | License not applied or KV Store not seeded | Apply ITSI license; then `validate.sh` again |
| ACS install rejects ITSI | Stack is Classic or non-Victoria | File a Splunk Cloud Support case; do not attempt private upload |

## Related Skills

- [`splunk-itsi-config`](../splunk-itsi-config/SKILL.md) — declarative
  management of ITSI entities, services, KPIs, NEAPs, content packs.
- [`splunk-app-install`](../splunk-app-install/SKILL.md) — generic installer
  used internally by this skill.
- [`cisco-thousandeyes-setup`](../cisco-thousandeyes-setup/SKILL.md) —
  bidirectional alert-action integration with ITSI.
