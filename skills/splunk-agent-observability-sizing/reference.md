# Splunk Agent Observability On-Premises Sizing Reference

This reference documents the exact pod-level sizing model implemented in
`scripts/size_engine.py` and `assets/calculator.html` for the Splunk Agent
Observability on-premises Helm deployment (`galileo-stack` umbrella chart).

> **Important:** The model sums documented chart defaults for the presets and
> replica counts you select. Vendor documentation does not publish a formula
> turning traces/second into pod counts. Share expected traffic and retention
> requirements with your Customer Success Engineer (CSE) for authoritative
> production sizing.

## Node Pool Architecture and Prerequisites

Pods are scheduled onto four node groups using the required node label
`galileo-node-type`:

| Pool ID | Label | Purpose | Vendor Node Floor |
|---|---|---|---|
| `core` | `galileo-node-type=galileo-core` | API, data-service, ingest-service, UI, authz, comet, ClickHouse Keeper, RabbitMQ, optional Agent Control / Luna Studio / in-cluster stateful services, monitoring/operators/ingress | `4` |
| `data` | `galileo-node-type=galileo-data` | ClickHouse pods (1 shard, 2+ replicas), 1 pod per failure-zone node | `2` |
| `runner` | `galileo-node-type=galileo-runner` | Runners, large runners, registered scorers, metrics controller, audit log runner, runners API, optional forecast runner | `1` |
| `ml` | `galileo-node-type=galileo-ml` | Optional Wizard GPU inference pods (1 GPU per pod, needed for Luna models) | `0` |

### Platform Requirements

- **Kubernetes**: 1.32 or higher.
- **Storage class**: SSD with dynamic provisioning and at least **200 MiB/s sustained write** per volume. HDD is not supported.
- **ClickHouse CPU architecture**: x86 nodes with **AVX2** support.
- **ClickHouse topology**: Each ClickHouse pod must run on a separate failure-zone node (1 ClickHouse pod per data node).
- **GPU / ML nodes**: NVIDIA driver **R580 or newer**. Note that the Wizard chart sets a **324 GiB** memory limit per pod — verify host server memory fits it.

## Complete 23-Workload Model

All CPU values are in vCPU and all memory/PVC values are in GiB.

| ID | Workload | Pool | Req CPU | Req GiB | Lim CPU | Lim GiB | Default Rep | Min | Max | Fixed | PVC (GiB/pod) | Toggle (`when`) |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---|---:|---|
| `api` | API | `core` | 0.5 | 4.0 | 1.0 | 6.0 | 2 | 2 | 40 | No | — | Always |
| `authz` | Authz | `core` | 0.2 | 0.25 | 1.0 | 0.5 | 2 | 2 | 10 | No | — | Always |
| `comet` | Comet scheduler | `core` | 0.25 | 1.0 | 2.0 | 8.0 | 1 | 1 | 1 | Yes | — | Always |
| `dataSvc` | Data service | `core` | 0.25 | 1.0 | 1.0 | 4.0 | 2 | 2 | 40 | No | — | Always |
| `ingest` | Ingest service | `core` | 0.25 | 0.25 | 1.0 | 6.0 | 2 | 2 | 40 | No | — | Always |
| `ui` | UI (with NGINX sidecar) | `core` | 0.3 | 0.625 | 0.7 | 1.25 | 2 | 2 | 10 | No | — | Always |
| `keeper` | ClickHouse Keeper | `core` | 0.25 | 0.5 | 2.0 | 4.0 | 3 | 3 | 3 | Yes | 5 | `chLocal` |
| `rabbit` | RabbitMQ | `core` | 0.256 | 0.5 | 1.0 | 2.0 | 3 | 3 | 3 | Yes | 50 | Always |
| `agentCtl` | Agent Control | `core` | 0.5 | 1.0 | 1.0 | 2.0 | 2 | 2 | 30 | No | — | `agentControl` |
| `lunaUi` | Luna Studio UI | `core` | 0.5 | 0.5 | 1.0 | 1.0 | 1 | 1 | 1 | Yes | — | `luna` |
| `lunaBe` | Luna Studio backend | `core` | 1.0 | 2.0 | 4.0 | 6.0 | 1 | 1 | 1 | Yes | — | `luna` |
| `pgLocal` | PostgreSQL (in cluster) | `core` | 0.25 | 1.0 | 1.0 | 5.0 | 3 | 3 | 3 | Yes | 10 (+50 backup) | `pgLocal` |
| `redisLoc` | Redis (in cluster, unsupported) | `core` | 0.1 | 0.25 | 1.0 | 0.5 | 6 | 6 | 6 | Yes | 1 | `redisLocal` |
| `minio` | MinIO (in cluster) | `core` | 0.5 | 1.0 | 2.0 | 6.0 | 4 | 4 | 4 | Yes | 200 | `minio` |
| `runners` | Runners | `runner` | 1.0 | 3.0 | 4.0 | 8.0 | 1 | 1 | 30 | No | — | Always |
| `runnersL` | Runners large | `runner` | 1.0 | 3.0 | 7.0 | 16.0 | 1 | 1 | 30 | No | — | Always |
| `scorers` | Registered scorers | `runner` | 2.0 | 3.0 | 7.0 | 16.0 | 1 | 1 | 30 | No | — | Always |
| `metrics` | Metrics controller | `runner` | 1.0 | 1.0 | 8.0 | 12.0 | 1 | 1 | 20 | No | — | Always |
| `audit` | Audit log runner | `runner` | 0.25 | 1.0 | 0.5 | 4.0 | 1 | 1 | 20 | No | — | Always |
| `runApi` | Runners API | `runner` | 0.5 | 4.0 | 2.0 | 4.0 | 1 | 1 | 30 | No | — | Always |
| `forecast` | Forecast runner | `runner` | 1.0 | 2.0 | 4.0 | 6.0 | 1 | 1 | 30 | No | — | `forecast` |
| `ch` | ClickHouse (server + backup sidecar) | `data` | `chCpu + 0.5` | `chMem + 1` | `max(4, chCpu*4/3) + 2` | `max(16, chMem*4/3) + 4` | 2 | 1 | 6 | Yes | 50 | `chLocal` |
| `wizard` | Wizard (1 GPU per pod) | `ml` | 5.0 | 26.0 | 26.0 | 324.0 | 1 | 1 | 30 | No | — | `wizard` |

## ClickHouse Scaling and Backup Sidecar Rules

- Editable server requests: `chCpu` in `1..16` vCPU (default `2` for `min`, `6` for `prod`/`scaled`), `chMem` in `2..64` GiB (default `8` for `min`, `24` for `prod`/`scaled`).
- Server limit scaling: `max(4, chCpu * 4 / 3)` vCPU and `max(16, chMem * 4 / 3)` GiB — matching the guide's `4 vCPU / 16 GiB` default and `8 vCPU / 32 GiB` at `6 vCPU / 24 GiB` request.
- Backup sidecar overhead added to every ClickHouse pod:
  - Requests: `+0.5 vCPU`, `+1 GiB`
  - Limits: `+2.0 vCPU`, `+4 GiB`
- Replicas: `1` to `6` (default `2`). Setting `1` triggers a high-availability warning. Fixed workload (no HPA, so HPA peak equals chosen replica count).

## Monitoring, Operators, and Cert-Manager Overhead

When `monitoring` is enabled (default), the `core` pool request totals (both current and HPA peak) include:

- **+1.53 vCPU** and **+6.75 GiB**

This matches the documented core baseline (`~6.3 vCPU, ~23 GiB` at minimum defaults). Pod counts and limits for monitoring, operators, and cert-manager are not published in the Deployment Guide and are therefore excluded from pod counts and limit totals.

## Presets

| Preset | ClickHouse Req (server) | Wizard | Key Replica Overrides | Purpose |
|---|---|---|---|---|
| `min` | 2 vCPU / 8 GiB | Off | All chart defaults (2 ClickHouse pods) | Lowest documented footprint |
| `prod` | 6 vCPU / 24 GiB | On (2 pods) | Defaults + 2 Wizard pods | Production starting point with ClickHouse prod sizing and Wizard HA |
| `scaled` | 6 vCPU / 24 GiB | On (6 pods) | `api=6, dataSvc=6, ingest=6, ui=3, runners=6, runnersL=4, scorers=6, metrics=3, audit=2, runApi=4, wizard=6` | Illustrative scaled example (not a vendor sizing) |

## Optional Node Packing Model

Node shapes available for `core`, `data`, and `runner`:

| Shape ID | vCPU | Memory (GiB) |
|---|---:|---:|
| `s4` | 4 | 16 |
| `s8` | 8 | 32 |
| `s16` | 16 | 64 |

Default shapes: `core=s4`, `data=s8`, `runner=s8`. Default `usable=85%`, `headroom=0%`, `gpus-per-node=1`.

For each CPU pool (`core`, `data`, `runner`) with `pods > 0`:
- Effective allocatable capacity per node: `uc = shape.cpu * (usable / 100)`, `um = shape.mem * (usable / 100)`.
- Multiplier: `h = 1 + headroom / 100`.
- Base node count: `max(POOL_MIN_NODES[pool], ceil(cpu * h / uc - 1e-9), ceil(mem * h / um - 1e-9))`.
- Data pool anti-affinity rule: ClickHouse requires 1 pod per failure-zone node, so `nodes = max(base_nodes, data_pods)` and `peak_nodes = max(base_peak_nodes, data_peak_pods)`.
- Fit check: `fits = (maxPodCpu * h <= uc + 1e-9) and (maxPodMem * h <= um + 1e-9)`.
- ML pool: `nodes = ceil(ml_gpus / gpn)`, `peak = ceil(ml_peak_gpus / gpn)`.

## External Services and Luna Studio Notes

When running with external managed/self-run services (recommended for production):

- **PostgreSQL 16**: minimum `2 vCPU`, `4 GB` RAM, `50–100 GB` SSD, HA recommended, daily backups.
- **Redis 6+**: minimum `1 GB` RAM, HA with 1 replica (**non-cluster mode**), RDB or AOF persistence. In-cluster Redis is unsupported for production.
- **S3-compatible object storage**: **4 buckets** (`500 GB` to `5 TB` depending on usage) for core `galileo-stack`, or **5 buckets** when Luna Studio is enabled.
- **ClickHouse Cloud**: when `--clickhouse-cloud` is enabled, in-cluster ClickHouse and ClickHouse Keeper are omitted.
- **Luna Studio**: enabling Luna Studio adds only its `core` UI and backend pods to the cluster estimate; Luna Studio also requires a **separate dedicated PostgreSQL database**, a **dedicated object storage bucket** (bringing total buckets to 5), and **GPU or remote training capacity** (see `splunk-agent-observability-on-prem-luna-studio-setup`).

## Source Links

- Splunk Agent Observability On-Prem Deployment Docs (sign-in required for `/docs/...`): <https://helm.sao.splunkcloud.com/>
- Galileo On-Prem Helm & Deployment Docs (sign-in required for `/docs/...`): <https://helm.galileo.ai/>
