---
name: splunk-agent-observability-sizing
description: "Use when the user asks to size Splunk Agent Observability on-premises, size the galileo-stack Helm deployment, estimate Kubernetes pods, vCPU, memory, GPUs, PVCs, or node pools (Core, Data/ClickHouse, Runner, ML/Wizard) for Splunk Agent Observability, or generate an offline pod-level sizing report and interactive calculator."
compatibility: "No direct Splunk Platform runtime dependency. This workflow can be used alongside Splunk Cloud Platform 10.5.2605 through its documented external APIs or handoffs."
metadata:
  splunk_enterprise_10_9: "not-applicable"
  enterprise_10_9_compatibility_verified: "2026-12-25"
  splunk_enterprise_10_6: "not-applicable"
  enterprise_compatibility_verified: "2026-10-05"
  splunk_cloud_10_5: "not-applicable"
  compatibility_verified: "2026-08-20"
---

# Splunk Agent Observability Sizing

## Prerequisites

| Tool or access | Purpose | Verify |
|---|---|---|
| Bash and Python 3 | Run bundled sizing and validation helpers | `bash --version && python3 --version` |
| Non-secret sizing inputs | Choose preset, component toggles, replica counts, and optional node shapes | Review `template.example` |
| No live cluster or credentials required | Offline advisory calculation only | Runs without `kubectl` or secrets |

## Workflow Overview

```text
┌───────────┐   ┌───────────────┐   ┌───────────────┐   ┌─────────────────┐
│ Preflight │ → │ Render/review │ → │ Apply/handoff │ → │ Validate evidence │
└───────────┘   └───────────────┘   └───────────────┘   └─────────────────┘
```

## When to Activate

- Size an on-premises Splunk Agent Observability (`galileo-stack`) Kubernetes deployment from presets or custom component toggles and replica counts.
- Estimate per-pool and total pod counts, vCPU/GiB requests and limits, HPA maximum upper bounds, GPU counts, persistent volume claims (PVCs), external service requirements, and optional Kubernetes node pool counts (`galileo-core`, `galileo-data`, `galileo-runner`, `galileo-ml`).
- Generate a Markdown sizing report (`sizing-report.md`), machine-readable JSON (`sizing.json`), and a pre-populated standalone interactive HTML calculator (`sizing-calculator.html`).
- Review sizing guardrails before handing off to deployment skills or engaging a Customer Success Engineer (CSE).

## Scope

This skill is **strictly offline and advisory**. It never contacts Kubernetes, Helm, ClickHouse, or Splunk APIs, and it never requires secrets or credentials. It renders planning artifacts to a local output directory (default `./splunk-agent-observability-sizing-rendered`) or prints to stdout with `--dry-run`.

## Guardrails and CSE Disclaimer

> **Footprint estimate, not a capacity model.** Vendor documentation provides chart default pod requests and limits, default replica counts, and HPA ranges, but does **not** publish a formula converting traces/second or evaluation volume into pod counts. This skill sums documented chart defaults for the presets and replica counts you choose. Send your expected traffic profile, retention targets, and evaluation workload to your Customer Success Engineer (CSE) for authoritative production sizing before procurement or production rollout.

## Examples

Inspect the supported setup options before selecting a preset or custom flags:

```bash
bash skills/splunk-agent-observability-sizing/scripts/setup.sh --help
```

Expected output: usage, presets, component toggles, replica/ClickHouse overrides, node-packing options, and output flags are displayed without writing files.

Inspect offline validation options:

```bash
bash skills/splunk-agent-observability-sizing/scripts/validate.sh --help
```

Expected output: offline validation usage is displayed without mutating the environment.

Render the documented minimum footprint (writes `sizing-report.md`, `sizing.json`, and `sizing-calculator.html`):

```bash
bash skills/splunk-agent-observability-sizing/scripts/setup.sh --preset min
```

Render the production starting point (ClickHouse at 6 vCPU / 24 GiB per pod + 2 Wizard GPU pods):

```bash
bash skills/splunk-agent-observability-sizing/scripts/setup.sh --preset prod
```

Render a custom topology with Agent Control, Luna Studio, ClickHouse Cloud, and custom runner replicas:

```bash
bash skills/splunk-agent-observability-sizing/scripts/setup.sh \
  --preset prod \
  --clickhouse-cloud \
  --agent-control \
  --luna-studio \
  --replicas runners=4 \
  --replicas scorers=4 \
  --core-shape s8 \
  --runner-shape s16 \
  --headroom-pct 15
```

Print machine-readable JSON without writing files:

```bash
bash skills/splunk-agent-observability-sizing/scripts/setup.sh \
  --preset scaled \
  --dry-run \
  --json
```

## Inputs

| Flag | Meaning |
|---|---|
| `--preset PRESET` | Starting preset: `min` (default), `prod`, or `scaled`. |
| `--no-monitoring` | Exclude monitoring stack, operators, and cert-manager overhead (`1.53 vCPU, 6.75 GiB`). |
| `--clickhouse-cloud` | Use ClickHouse Cloud instead of in-cluster ClickHouse and ClickHouse Keeper. |
| `--wizard` | Enable Wizard GPU inference (`galileo-ml`, 1 GPU per pod). |
| `--agent-control` | Enable Agent Control (`galileo-core`). |
| `--luna-studio` | Enable Luna Studio UI and backend (`galileo-core`). |
| `--forecast` | Enable Forecast runner (`galileo-runner`). |
| `--in-cluster-postgres` | Run PostgreSQL in cluster instead of external PostgreSQL 16. |
| `--in-cluster-redis` | Run Redis in cluster (unsupported for production) instead of external Redis 6+ HA. |
| `--in-cluster-minio` | Run MinIO in cluster instead of external S3-compatible object storage. |
| `--clickhouse-cpu N` | ClickHouse server CPU request per pod (`1`–`16`, default `2` for `min`, `6` for `prod`/`scaled`). |
| `--clickhouse-mem-gib N` | ClickHouse server memory request per pod in GiB (`2`–`64`, default `8` for `min`, `24` for `prod`/`scaled`). |
| `--replicas COMPONENT=N` | Override replica count for a workload ID (repeatable, e.g. `--replicas api=4 --replicas ch=3`). |
| `--core-shape SHAPE` | Core pool node shape: `s4` (4/16), `s8` (8/32), or `s16` (16/64). Default: `s4`. |
| `--data-shape SHAPE` | Data pool node shape: `s4`, `s8`, or `s16`. Default: `s8`. |
| `--runner-shape SHAPE` | Runner pool node shape: `s4`, `s8`, or `s16`. Default: `s8`. |
| `--usable-pct N` | Usable allocatable share per node (`50`–`100`, default `85`). |
| `--headroom-pct N` | Extra headroom on pod requests for node packing (`0`–`200`, default `0`). |
| `--gpus-per-node N` | GPUs per GPU node for the ML pool (`1`–`8`, default `1`). |
| `--output-dir PATH` | Directory for rendered outputs (default: `./splunk-agent-observability-sizing-rendered`). |
| `--json` | Print machine-readable `sizing.json` payload to stdout. |
| `--dry-run` | Compute and print output without writing files. |
| `--no-html` | Skip rendering `sizing-calculator.html` when writing files. |

## What It Computes

- **Current pod footprint by node pool** (`core`, `data`, `runner`, `ml`): pod counts, vCPU and GiB requests, vCPU and GiB limits, and GPU counts, including the ClickHouse backup sidecar (`+0.5 vCPU, +1 GiB` req; `+2 vCPU, +4 GiB` limit) and optional monitoring/operator/cert-manager overhead (`1.53 vCPU, 6.75 GiB` on `core`).
- **HPA maximum upper bound**: pod counts, vCPU/GiB requests, and GPUs if every HPA-managed workload scales to its chart maximum (fixed workloads stay at their chosen replica count). Useful for namespace `ResourceQuota` planning and cluster headroom checks.
- **Persistent volumes (PVCs)**: per-workload and total GiB on SSD storage (`200 MiB/s` sustained write per volume).
- **External service checklist**: PostgreSQL 16, Redis 6+ HA (non-cluster), S3-compatible object storage (4 buckets, or 5 with Luna Studio), and ClickHouse Cloud when in-cluster toggles are off.
- **Optional node-pool estimate**: packs requests onto `s4`/`s8`/`s16` shapes with vendor node floors (`core: 4`, `data: 2`, `runner: 1`, `ml: 0`), enforces 1 ClickHouse pod per failure-zone data node, flags undersized node shapes (`fits: false`), and computes GPU node counts.
- **Guardrail warnings**: flags single-replica Wizard, single-replica ClickHouse (loss of HA), in-cluster Redis (unsupported for production), Luna Studio's separate dedicated PostgreSQL/bucket/GPU training requirements, and any node shape too small for a single pod.

## Hand-off Contracts

After reviewing the sizing report with stakeholders and your CSE, hand off to the owning implementation skills:

- Overall Splunk Agent Observability onboarding & governance ->
  [`splunk-agent-observability-setup`](../splunk-agent-observability-setup/SKILL.md)
- Full Galileo On-Prem Kubernetes orchestration packet ->
  [`splunk-agent-observability-on-prem-kubernetes-setup`](../splunk-agent-observability-on-prem-kubernetes-setup/SKILL.md)
- Pinned `galileo-stack` Helm deployment & preflight ->
  [`splunk-agent-observability-on-prem-stack-setup`](../splunk-agent-observability-on-prem-stack-setup/SKILL.md)
- Packaged Agent Control Kubernetes lifecycle ->
  [`splunk-agent-observability-on-prem-agent-control-setup`](../splunk-agent-observability-on-prem-agent-control-setup/SKILL.md)
- Luna Studio dedicated PostgreSQL, storage, and GPU/training setup ->
  [`splunk-agent-observability-on-prem-luna-studio-setup`](../splunk-agent-observability-on-prem-luna-studio-setup/SKILL.md)
- Air-gapped image/chart/model bundle preparation ->
  [`splunk-agent-observability-on-prem-air-gap-setup`](../splunk-agent-observability-on-prem-air-gap-setup/SKILL.md)

## Out of Scope

- Converting traces/second, spans/day, or LLM evaluation throughput into pod counts (engage CSE for capacity modeling).
- Live Kubernetes cluster inspection, `helm` installs/upgrades, or node provisioning (use the `galileo-on-prem-*` skills).
- Cloud infrastructure cost estimation or Splunk Observability Cloud / Splunk Platform sizing (use `splunk-platform-sizing` for Splunk Enterprise / Splunk Cloud).

## Troubleshooting

| Issue | Cause | Resolution |
|---|---|---|
| Unknown component ID in `--replicas` | Component ID does not match the 23 documented IDs | Check `reference.md` or `--help` for valid component IDs |
| Warning: node shape too small (`one pod does not fit`) | Selected shape's usable vCPU or GiB is smaller than a single pod (e.g. `s4` with 6 vCPU / 24 GiB ClickHouse) | Choose a larger node shape (`--data-shape s16` or `s8`) or adjust `--headroom-pct` |
| ClickHouse HA warning | `--replicas ch=1` was set with in-cluster ClickHouse | Set `--replicas ch=2` (or higher) across separate failure zones, or use `--clickhouse-cloud` |
| Wizard HA warning | Wizard enabled with 1 replica | Set `--replicas wizard=2` or higher so one pod can fail |
| `sizing-calculator.html` missing | `--dry-run` or `--no-html` was passed | Re-run without `--dry-run` and without `--no-html` |

## References

- [reference.md](reference.md) — Complete 23-workload model, ClickHouse scaling rules, node floors/shapes, PVCs, external services, and platform prerequisites.
- [template.example](template.example) — Non-secret sizing intake worksheet.
- [assets/calculator.html](assets/calculator.html) — Standalone interactive browser calculator (parity-verified with `scripts/size_engine.py`).
- Splunk Agent Observability On-Prem Deployment Docs (sign-in required for `/docs/...`): <https://helm.sao.splunkcloud.com/>
- Galileo On-Prem Helm & Deployment Docs (sign-in required for `/docs/...`): <https://helm.galileo.ai/>
