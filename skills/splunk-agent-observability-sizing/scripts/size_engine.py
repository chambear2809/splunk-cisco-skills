#!/usr/bin/env python3
"""Offline pod-level sizing engine for Splunk Agent Observability on-premises (galileo-stack).

Implements exact parity with assets/calculator.html using Python stdlib only.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

COMPONENTS: list[dict[str, Any]] = [
    {"id": "api", "name": "API", "pool": "core", "cpu": 0.5, "mem": 4.0, "lcpu": 1.0, "lmem": 6.0, "min": 2, "max": 40},
    {"id": "authz", "name": "Authz", "pool": "core", "cpu": 0.2, "mem": 0.25, "lcpu": 1.0, "lmem": 0.5, "min": 2, "max": 10},
    {"id": "comet", "name": "Comet scheduler", "pool": "core", "cpu": 0.25, "mem": 1.0, "lcpu": 2.0, "lmem": 8.0, "min": 1, "max": 1, "fixed": True},
    {"id": "dataSvc", "name": "Data service", "pool": "core", "cpu": 0.25, "mem": 1.0, "lcpu": 1.0, "lmem": 4.0, "min": 2, "max": 40},
    {"id": "ingest", "name": "Ingest service", "pool": "core", "cpu": 0.25, "mem": 0.25, "lcpu": 1.0, "lmem": 6.0, "min": 2, "max": 40},
    {"id": "ui", "name": "UI (with NGINX sidecar)", "pool": "core", "cpu": 0.3, "mem": 0.625, "lcpu": 0.7, "lmem": 1.25, "min": 2, "max": 10},
    {"id": "keeper", "name": "ClickHouse Keeper", "pool": "core", "cpu": 0.25, "mem": 0.5, "lcpu": 2.0, "lmem": 4.0, "min": 3, "max": 3, "fixed": True, "pvc": 5, "when": "chLocal"},
    {"id": "rabbit", "name": "RabbitMQ", "pool": "core", "cpu": 0.256, "mem": 0.5, "lcpu": 1.0, "lmem": 2.0, "min": 3, "max": 3, "fixed": True, "pvc": 50},
    {"id": "agentCtl", "name": "Agent Control", "pool": "core", "cpu": 0.5, "mem": 1.0, "lcpu": 1.0, "lmem": 2.0, "min": 2, "max": 30, "when": "agentControl"},
    {"id": "lunaUi", "name": "Luna Studio UI", "pool": "core", "cpu": 0.5, "mem": 0.5, "lcpu": 1.0, "lmem": 1.0, "min": 1, "max": 1, "fixed": True, "when": "luna"},
    {"id": "lunaBe", "name": "Luna Studio backend", "pool": "core", "cpu": 1.0, "mem": 2.0, "lcpu": 4.0, "lmem": 6.0, "min": 1, "max": 1, "fixed": True, "when": "luna"},
    {"id": "pgLocal", "name": "PostgreSQL (in cluster)", "pool": "core", "cpu": 0.25, "mem": 1.0, "lcpu": 1.0, "lmem": 5.0, "min": 3, "max": 3, "fixed": True, "pvc": 10, "extraPvc": 50, "when": "pgLocal"},
    {"id": "redisLoc", "name": "Redis (in cluster, unsupported)", "pool": "core", "cpu": 0.1, "mem": 0.25, "lcpu": 1.0, "lmem": 0.5, "min": 6, "max": 6, "fixed": True, "pvc": 1, "when": "redisLocal"},
    {"id": "minio", "name": "MinIO (in cluster)", "pool": "core", "cpu": 0.5, "mem": 1.0, "lcpu": 2.0, "lmem": 6.0, "min": 4, "max": 4, "fixed": True, "pvc": 200, "when": "minio"},
    {"id": "runners", "name": "Runners", "pool": "runner", "cpu": 1.0, "mem": 3.0, "lcpu": 4.0, "lmem": 8.0, "min": 1, "max": 30},
    {"id": "runnersL", "name": "Runners large", "pool": "runner", "cpu": 1.0, "mem": 3.0, "lcpu": 7.0, "lmem": 16.0, "min": 1, "max": 30},
    {"id": "scorers", "name": "Registered scorers", "pool": "runner", "cpu": 2.0, "mem": 3.0, "lcpu": 7.0, "lmem": 16.0, "min": 1, "max": 30},
    {"id": "metrics", "name": "Metrics controller", "pool": "runner", "cpu": 1.0, "mem": 1.0, "lcpu": 8.0, "lmem": 12.0, "min": 1, "max": 20},
    {"id": "audit", "name": "Audit log runner", "pool": "runner", "cpu": 0.25, "mem": 1.0, "lcpu": 0.5, "lmem": 4.0, "min": 1, "max": 20},
    {"id": "runApi", "name": "Runners API", "pool": "runner", "cpu": 0.5, "mem": 4.0, "lcpu": 2.0, "lmem": 4.0, "min": 1, "max": 30},
    {"id": "forecast", "name": "Forecast runner", "pool": "runner", "cpu": 1.0, "mem": 2.0, "lcpu": 4.0, "lmem": 6.0, "min": 1, "max": 30, "when": "forecast"},
    {"id": "ch", "name": "ClickHouse (server + backup sidecar)", "pool": "data", "cpu": 2.0, "mem": 8.0, "lcpu": 4.0, "lmem": 16.0, "min": 1, "max": 6, "defaultRep": 2, "fixed": True, "pvc": 50, "when": "chLocal", "ch": True},
    {"id": "wizard", "name": "Wizard (1 GPU per pod)", "pool": "ml", "cpu": 5.0, "mem": 26.0, "lcpu": 26.0, "lmem": 324.0, "min": 1, "max": 30, "when": "wizard", "gpu": True},
]

COMPONENTS_BY_ID: dict[str, dict[str, Any]] = {c["id"]: c for c in COMPONENTS}

CH_SIDECAR: dict[str, float] = {"cpu": 0.5, "mem": 1.0, "lcpu": 2.0, "lmem": 4.0}
MONITOR_OVERHEAD: dict[str, float] = {"cpu": 1.53, "mem": 6.75}
POOL_MIN_NODES: dict[str, int] = {"core": 4, "data": 2, "runner": 1, "ml": 0}
POOLS: tuple[str, ...] = ("core", "data", "runner", "ml")
POOL_LABEL: dict[str, str] = {"core": "Core", "data": "Data", "runner": "Runner", "ml": "ML / GPU"}
SHAPES: dict[str, dict[str, int]] = {
    "s4": {"cpu": 4, "mem": 16},
    "s8": {"cpu": 8, "mem": 32},
    "s16": {"cpu": 16, "mem": 64},
}
BOUNDS: dict[str, dict[str, float]] = {
    "chCpu": {"min": 1.0, "max": 16.0, "def": 2.0},
    "chMem": {"min": 2.0, "max": 64.0, "def": 8.0},
    "usable": {"min": 50.0, "max": 100.0, "def": 85.0},
    "headroom": {"min": 0.0, "max": 200.0, "def": 0.0},
    "gpn": {"min": 1.0, "max": 8.0, "def": 1.0},
}

INJECTION_MARKER = "<!-- INITIAL_STATE_INJECTION_POINT -->"
SKILL_DIR = Path(__file__).resolve().parents[1]
CALCULATOR_TEMPLATE = SKILL_DIR / "assets" / "calculator.html"


def js_round(val: float) -> int:
    """Match JavaScript Math.round() (half towards +infinity)."""
    return int(math.floor(val + 0.5))


def clamp_num(val: Any, lo: float, hi: float, fallback: float) -> float:
    try:
        n = float(val)
    except (TypeError, ValueError):
        n = fallback
    if not math.isfinite(n):
        n = fallback
    return max(lo, min(hi, n))


def clamp_int(val: Any, lo: int, hi: int, fallback: int) -> int:
    try:
        n = float(val)
    except (TypeError, ValueError):
        n = float(fallback)
    if not math.isfinite(n):
        n = float(fallback)
    return max(lo, min(hi, js_round(n)))


def default_rep_of(comp: dict[str, Any]) -> int:
    return int(comp.get("defaultRep", comp["min"]))


def default_state() -> dict[str, Any]:
    return {
        "shapes": {"core": "s4", "data": "s8", "runner": "s8"},
        "usable": 85.0,
        "headroom": 0.0,
        "gpn": 1,
        "chCpu": 2.0,
        "chMem": 8.0,
        "on": {
            "monitoring": True,
            "chLocal": True,
            "wizard": False,
            "agentControl": False,
            "luna": False,
            "forecast": False,
            "pgLocal": False,
            "redisLocal": False,
            "minio": False,
        },
        "rep": {c["id"]: default_rep_of(c) for c in COMPONENTS},
    }


def apply_preset(name: str) -> dict[str, Any]:
    st = default_state()
    if name == "prod":
        st["chCpu"] = 6.0
        st["chMem"] = 24.0
        st["on"]["wizard"] = True
        st["rep"]["wizard"] = 2
    elif name == "scaled":
        st["chCpu"] = 6.0
        st["chMem"] = 24.0
        st["on"]["wizard"] = True
        overrides = {
            "api": 6,
            "dataSvc": 6,
            "ingest": 6,
            "ui": 3,
            "runners": 6,
            "runnersL": 4,
            "scorers": 6,
            "metrics": 3,
            "audit": 2,
            "runApi": 4,
            "wizard": 6,
        }
        for k, v in overrides.items():
            st["rep"][k] = v
    elif name != "min":
        raise ValueError(f"Unknown preset: {name!r} (expected min, prod, or scaled)")
    return st


def normalize_state(inp: dict[str, Any] | None) -> dict[str, Any]:
    base = default_state()
    if not isinstance(inp, dict):
        return base

    shapes = inp.get("shapes")
    if isinstance(shapes, dict):
        for p in ("core", "data", "runner"):
            if shapes.get(p) in SHAPES:
                base["shapes"][p] = shapes[p]

    base["usable"] = clamp_num(inp.get("usable"), BOUNDS["usable"]["min"], BOUNDS["usable"]["max"], BOUNDS["usable"]["def"])
    base["headroom"] = clamp_num(inp.get("headroom"), BOUNDS["headroom"]["min"], BOUNDS["headroom"]["max"], BOUNDS["headroom"]["def"])
    base["gpn"] = clamp_int(inp.get("gpn"), int(BOUNDS["gpn"]["min"]), int(BOUNDS["gpn"]["max"]), int(BOUNDS["gpn"]["def"]))
    base["chCpu"] = clamp_num(inp.get("chCpu"), BOUNDS["chCpu"]["min"], BOUNDS["chCpu"]["max"], BOUNDS["chCpu"]["def"])
    base["chMem"] = clamp_num(inp.get("chMem"), BOUNDS["chMem"]["min"], BOUNDS["chMem"]["max"], BOUNDS["chMem"]["def"])

    on = inp.get("on")
    if isinstance(on, dict):
        for k in list(base["on"].keys()):
            if k in on and on[k] is not None:
                base["on"][k] = bool(on[k])

    rep = inp.get("rep")
    if isinstance(rep, dict):
        for c in COMPONENTS:
            cid = c["id"]
            if cid in rep and rep[cid] is not None:
                base["rep"][cid] = clamp_int(rep[cid], c["min"], c["max"], default_rep_of(c))

    return base


def is_enabled(comp: dict[str, Any], st: dict[str, Any]) -> bool:
    when = comp.get("when")
    return not when or bool(st["on"].get(when, False))


def pod_req(comp: dict[str, Any], st: dict[str, Any]) -> dict[str, float]:
    if comp.get("ch"):
        ch_cpu = clamp_num(st["chCpu"], BOUNDS["chCpu"]["min"], BOUNDS["chCpu"]["max"], BOUNDS["chCpu"]["def"])
        ch_mem = clamp_num(st["chMem"], BOUNDS["chMem"]["min"], BOUNDS["chMem"]["max"], BOUNDS["chMem"]["def"])
        return {
            "cpu": ch_cpu + CH_SIDECAR["cpu"],
            "mem": ch_mem + CH_SIDECAR["mem"],
            "lcpu": max(4.0, ch_cpu * 4.0 / 3.0) + CH_SIDECAR["lcpu"],
            "lmem": max(16.0, ch_mem * 4.0 / 3.0) + CH_SIDECAR["lmem"],
        }
    return {
        "cpu": float(comp["cpu"]),
        "mem": float(comp["mem"]),
        "lcpu": float(comp["lcpu"]),
        "lmem": float(comp["lmem"]),
    }


def replicas_of(comp: dict[str, Any], st: dict[str, Any]) -> int:
    raw_val = st["rep"].get(comp["id"], default_rep_of(comp))
    return clamp_int(raw_val, comp["min"], comp["max"], default_rep_of(comp))


def _pack_pods_ffd(
    pods: list[tuple[float, float]],
    uc: float,
    um: float,
    headroom_mult: float,
) -> int:
    """First-Fit Decreasing 2D bin packing for indivisible pods."""
    if not pods:
        return 0
    ordered = sorted(
        pods,
        key=lambda pod: (
            max(pod[0] * headroom_mult / uc, pod[1] * headroom_mult / um),
            pod[0],
            pod[1],
        ),
        reverse=True,
    )
    bins: list[list[float]] = []
    for p_cpu, p_mem in ordered:
        req_cpu = p_cpu * headroom_mult
        req_mem = p_mem * headroom_mult
        if req_cpu > uc + 1e-9 or req_mem > um + 1e-9:
            bins.append([0.0, 0.0])
            continue
        placed = False
        for b in bins:
            if b[0] >= req_cpu - 1e-9 and b[1] >= req_mem - 1e-9:
                b[0] -= req_cpu
                b[1] -= req_mem
                placed = True
                break
        if not placed:
            bins.append([uc - req_cpu, um - req_mem])
    return len(bins)


def calc(raw_state: dict[str, Any]) -> dict[str, Any]:
    st = normalize_state(raw_state)
    raw: dict[str, dict[str, Any]] = {
        p: {
            "pods": 0,
            "cpu": 0.0,
            "mem": 0.0,
            "lcpu": 0.0,
            "lmem": 0.0,
            "gpus": 0,
            "pPods": 0,
            "pCpu": 0.0,
            "pMem": 0.0,
            "pGpus": 0,
            "maxPodCpu": 0.0,
            "maxPodMem": 0.0,
        }
        for p in POOLS
    }
    pool_pods: dict[str, list[tuple[float, float]]] = {p: [] for p in POOLS}
    pool_peak_pods: dict[str, list[tuple[float, float]]] = {p: [] for p in POOLS}

    pvc_total = 0
    pvc_rows: list[dict[str, Any]] = []
    per_workload: dict[str, dict[str, float]] = {}

    for c in COMPONENTS:
        if not is_enabled(c, st):
            continue
        r = pod_req(c, st)
        pool_entry = raw[c["pool"]]
        n = replicas_of(c, st)
        peak = n if c.get("fixed") else int(c["max"])

        pool_entry["pods"] += n
        pool_entry["cpu"] += n * r["cpu"]
        pool_entry["mem"] += n * r["mem"]
        pool_entry["lcpu"] += n * r["lcpu"]
        pool_entry["lmem"] += n * r["lmem"]
        pool_entry["pPods"] += peak
        pool_entry["pCpu"] += peak * r["cpu"]
        pool_entry["pMem"] += peak * r["mem"]
        pool_entry["maxPodCpu"] = max(pool_entry["maxPodCpu"], r["cpu"])
        pool_entry["maxPodMem"] = max(pool_entry["maxPodMem"], r["mem"])
        pool_pods[c["pool"]].extend([(r["cpu"], r["mem"])] * n)
        pool_peak_pods[c["pool"]].extend([(r["cpu"], r["mem"])] * peak)

        if c.get("gpu"):
            pool_entry["gpus"] += n
            pool_entry["pGpus"] += peak

        per_workload[c["id"]] = {"cpu": n * r["cpu"], "mem": n * r["mem"]}

        pvc_per_pod = c.get("pvc")
        if pvc_per_pod:
            extra = int(c.get("extraPvc", 0))
            gib = n * int(pvc_per_pod) + extra
            pvc_total += gib
            note = f"{n} pods x {pvc_per_pod} GiB" + (f" + {extra} GiB backup" if extra else "")
            pvc_rows.append({"name": c["name"], "gib": gib, "note": note})

    if st["on"]["monitoring"]:
        raw["core"]["cpu"] += MONITOR_OVERHEAD["cpu"]
        raw["core"]["mem"] += MONITOR_OVERHEAD["mem"]
        raw["core"]["pCpu"] += MONITOR_OVERHEAD["cpu"]
        raw["core"]["pMem"] += MONITOR_OVERHEAD["mem"]

    tot: dict[str, Any] = {
        "pods": 0,
        "cpu": 0.0,
        "mem": 0.0,
        "lcpu": 0.0,
        "lmem": 0.0,
        "gpus": 0,
        "pPods": 0,
        "pCpu": 0.0,
        "pMem": 0.0,
        "pGpus": 0,
    }
    for p in POOLS:
        for k in tot:
            tot[k] += raw[p][k]

    h = 1.0 + st["headroom"] / 100.0
    u = st["usable"] / 100.0
    nodes: dict[str, dict[str, Any]] = {}
    for p in ("core", "data", "runner"):
        pool_entry = raw[p]
        shape = SHAPES[st["shapes"][p]]
        uc = shape["cpu"] * u
        um = shape["mem"] * u

        def need(cpu_val: float, mem_val: float) -> int:
            if pool_entry["pods"] == 0:
                return 0
            return max(
                POOL_MIN_NODES[p],
                math.ceil(cpu_val * h / uc - 1e-9),
                math.ceil(mem_val * h / um - 1e-9),
            )

        n_nodes = max(
            need(pool_entry["cpu"], pool_entry["mem"]),
            _pack_pods_ffd(pool_pods[p], uc, um, h),
        )
        pk_nodes = max(
            need(pool_entry["pCpu"], pool_entry["pMem"]),
            _pack_pods_ffd(pool_peak_pods[p], uc, um, h),
        )
        if p == "data" and pool_entry["pods"] > 0:
            n_nodes = max(n_nodes, pool_entry["pods"])
            pk_nodes = max(pk_nodes, pool_entry["pPods"])

        fits = (
            True
            if pool_entry["pods"] == 0
            else (pool_entry["maxPodCpu"] * h <= uc + 1e-9 and pool_entry["maxPodMem"] * h <= um + 1e-9)
        )
        nodes[p] = {"nodes": n_nodes, "peak": pk_nodes, "shape": dict(shape), "fits": fits}

    gpn = st["gpn"]
    nodes["ml"] = {
        "nodes": math.ceil(raw["ml"]["gpus"] / gpn),
        "peak": math.ceil(raw["ml"]["pGpus"] / gpn),
    }

    warnings: list[str] = []
    if st["on"]["wizard"] and raw["ml"]["pods"] < 2:
        warnings.append("Wizard has 1 pod. The guide advises at least 2 replicas to tolerate a pod failure.")
    if st["on"]["chLocal"] and raw["data"]["pods"] < 2:
        warnings.append("ClickHouse has 1 replica. ClickHouse needs at least 2 replicas across separate failure zones for high availability.")
    if st["on"]["luna"]:
        warnings.append("Luna Studio requires a separate dedicated PostgreSQL instance, a dedicated object storage bucket, and GPU or remote training capacity beyond the core UI and backend pods shown here.")
    if st["on"]["redisLocal"]:
        warnings.append("In-cluster Redis is unsupported for production deployments; use an external HA Redis 6+ service (non-cluster mode).")
    for p in ("core", "data", "runner"):
        if raw[p]["pods"] > 0 and not nodes[p]["fits"]:
            sh = nodes[p]["shape"]
            warnings.append(
                f"{POOL_LABEL[p]} node shape ({sh['cpu']} vCPU / {sh['mem']} GiB) is too small for the largest pod in that group at the selected usable share and headroom."
            )

    external_services: list[dict[str, str]] = []
    if not st["on"]["pgLocal"]:
        pg_note = "2 vCPU, 4 GB RAM minimum, 50 to 100 GB SSD, HA recommended, daily backups."
        if st["on"]["luna"]:
            pg_note += " Luna Studio requires a separate dedicated PostgreSQL instance."
        external_services.append({"service": "PostgreSQL 16", "requirement": pg_note})
    if not st["on"]["redisLocal"]:
        external_services.append({"service": "Redis 6+", "requirement": "1 GB RAM minimum, HA with 1 replica (not cluster mode), RDB or AOF persistence."})
    if not st["on"]["minio"]:
        buckets = "5 buckets (4 core + 1 dedicated Luna Studio)" if st["on"]["luna"] else "4 buckets"
        external_services.append({"service": "Object storage (S3-compatible)", "requirement": f"{buckets}, 500 GB to 5 TB depending on use."})
    if not st["on"]["chLocal"]:
        external_services.append({"service": "ClickHouse Cloud", "requirement": "The ClickHouse and ClickHouse Keeper charts are not installed."})

    return {
        "state": st,
        "raw": raw,
        "total": tot,
        "pvcTotal": pvc_total,
        "pvcRows": pvc_rows,
        "perWorkload": per_workload,
        "nodes": nodes,
        "warnings": warnings,
        "externalServices": external_services,
    }


def _fmt(n: float, decimals: int = 1) -> str:
    if decimals == 0:
        return f"{int(round(n)):,}"
    s = f"{n:,.{decimals}f}"
    if "." in s:
        s = s.rstrip("0").rstrip(".")
    return s


def render_markdown(res: dict[str, Any], preset_label: str) -> str:
    st = res["state"]
    raw = res["raw"]
    tot = res["total"]
    nodes = res["nodes"]

    lines: list[str] = [
        "# Splunk Agent Observability On-Premises Sizing Report",
        "",
        "> **Advisory footprint estimate, not a capacity model.** This report sums documented `galileo-stack` chart defaults for your chosen preset and replica counts. Vendor documentation does not publish a formula turning traces/second into pods. Share expected traffic and retention requirements with your Customer Success Engineer (CSE) for authoritative production sizing.",
        "",
        "## Configuration Summary",
        "",
        f"- **Base preset**: `{preset_label}`",
        f"- **Monitoring / operators / cert-manager overhead**: `{'included (1.53 vCPU, 6.75 GiB on core)' if st['on']['monitoring'] else 'excluded'}`",
        f"- **ClickHouse**: `{'in-cluster (' + _fmt(st['chCpu'], 2) + ' vCPU / ' + _fmt(st['chMem'], 1) + ' GiB server + 0.5 vCPU / 1 GiB backup sidecar per pod)' if st['on']['chLocal'] else 'ClickHouse Cloud (in-cluster ClickHouse & Keeper omitted)'}`",
        f"- **Optional components**: Wizard=`{st['on']['wizard']}`, Agent Control=`{st['on']['agentControl']}`, Luna Studio=`{st['on']['luna']}`, Forecast runner=`{st['on']['forecast']}`",
        f"- **In-cluster backing services**: PostgreSQL=`{st['on']['pgLocal']}`, Redis=`{st['on']['redisLocal']}`, MinIO=`{st['on']['minio']}`",
        "",
        "## Current Pod Footprint by Node Pool",
        "",
        "| Pool | Node Label | Pods | CPU Req (vCPU) | Mem Req (GiB) | CPU Limit (vCPU) | Mem Limit (GiB) | GPUs |",
        "|---|---|---:|---:|---:|---:|---:|---:|",
    ]
    for p in POOLS:
        entry = raw[p]
        if entry["pods"] == 0:
            continue
        lines.append(
            f"| {POOL_LABEL[p]} | `galileo-node-type=galileo-{p}` | {entry['pods']} | {_fmt(entry['cpu'])} | {_fmt(entry['mem'])} | {_fmt(entry['lcpu'])} | {_fmt(entry['lmem'])} | {entry['gpus']} |"
        )
    lines.append(
        f"| **Total** | — | **{tot['pods']}** | **{_fmt(tot['cpu'])}** | **{_fmt(tot['mem'])}** | **{_fmt(tot['lcpu'])}** | **{_fmt(tot['lmem'])}** | **{tot['gpus']}** |"
    )

    lines.extend([
        "",
        "## HPA Maximum Upper Bound (ResourceQuota / Headroom Reference)",
        "",
        "| Pool | Max Pods | Max CPU Req (vCPU) | Max Mem Req (GiB) | Max GPUs |",
        "|---|---:|---:|---:|---:|",
    ])
    for p in POOLS:
        entry = raw[p]
        if entry["pods"] == 0:
            continue
        lines.append(
            f"| {POOL_LABEL[p]} | {entry['pPods']} | {_fmt(entry['pCpu'])} | {_fmt(entry['pMem'])} | {entry['pGpus']} |"
        )
    lines.append(
        f"| **Total** | **{tot['pPods']}** | **{_fmt(tot['pCpu'])}** | **{_fmt(tot['pMem'])}** | **{tot['pGpus']}** |"
    )

    lines.extend(["", "## Warnings and Guardrails", ""])
    if res["warnings"]:
        for w in res["warnings"]:
            lines.append(f"- **WARNING:** {w}")
    else:
        lines.append("- No warnings for these inputs.")

    lines.extend([
        "",
        "## Persistent Volumes in Cluster (SSD, 200 MiB/s Sustained Write)",
        "",
        "| Workload | Sizing | Total (GiB) |",
        "|---|---|---:|",
    ])
    for row in res["pvcRows"]:
        lines.append(f"| {row['name']} | {row['note']} | {_fmt(row['gib'], 0)} |")
    lines.append(f"| **Total** | — | **{_fmt(res['pvcTotal'], 0)}** |")

    lines.extend(["", "## Outside the Cluster (External Services)", ""])
    if res["externalServices"]:
        for svc in res["externalServices"]:
            lines.append(f"- **{svc['service']}**: {svc['requirement']}")
    else:
        lines.append("- Everything runs in the cluster.")

    lines.extend([
        "",
        f"## Optional Node Pool Estimate (Usable {_fmt(st['usable'])}%, Headroom {_fmt(st['headroom'])}%, GPUs/Node {st['gpn']})",
        "",
        "| Pool | Nodes Needed | Nodes at HPA Max | Shape | Capacity (vCPU / GiB) | Fits Single Pod |",
        "|---|---:|---:|---|---|---|",
    ])
    for p in ("core", "data", "runner"):
        if raw[p]["pods"] == 0:
            continue
        n = nodes[p]
        sh = n["shape"]
        lines.append(
            f"| {POOL_LABEL[p]} | {n['nodes']} | {n['peak']} | {sh['cpu']} vCPU / {sh['mem']} GiB | {n['nodes'] * sh['cpu']} / {n['nodes'] * sh['mem']} | {'Yes' if n['fits'] else 'NO (too small)'} |"
        )
    if raw["ml"]["pods"] > 0:
        n = nodes["ml"]
        lines.append(
            f"| ML / GPU | {n['nodes']} | {n['peak']} | GPU server (5 vCPU, 26 GiB, 1 GPU/pod; 324 GiB limit) | n/a | Check host RAM >= 324 GiB |"
        )

    lines.extend([
        "",
        "## Platform Prerequisites and Hand-offs",
        "",
        "- **Kubernetes**: 1.32+ with `galileo-node-type=galileo-{core,data,runner,ml}` node labels.",
        "- **Storage**: Dynamic SSD storage class with >= 200 MiB/s sustained write (HDD unsupported).",
        "- **CPU / GPU**: x86 AVX2 for ClickHouse nodes; NVIDIA driver R580+ for Wizard GPU nodes (check host memory for 324 GiB Wizard limit).",
        "- **Next-step skills**: `splunk-agent-observability-setup`, `splunk-agent-observability-on-prem-kubernetes-setup`, `splunk-agent-observability-on-prem-stack-setup`, `splunk-agent-observability-on-prem-agent-control-setup`, `splunk-agent-observability-on-prem-luna-studio-setup`, `splunk-agent-observability-on-prem-air-gap-setup`.",
        "",
    ])
    return "\n".join(lines)


def render_html(st: dict[str, Any], active_preset: str) -> str:
    template = CALCULATOR_TEMPLATE.read_text(encoding="utf-8")
    payload = json.dumps({"state": st, "preset": active_preset}, sort_keys=True)
    # Prevent closing script tag breakout if any string ever contained "</"
    safe_payload = payload.replace("</", "<\\/")
    snippet = f"<script>window.__SAO_INITIAL_STATE__ = {safe_payload};</script>"
    if INJECTION_MARKER not in template:
        raise RuntimeError(f"Missing injection marker in {CALCULATOR_TEMPLATE}")
    return template.replace(INJECTION_MARKER, snippet, 1)


def parse_replica_override(spec: str) -> tuple[str, float]:
    if "=" not in spec:
        raise ValueError(f"Invalid --replicas value {spec!r}: expected COMPONENT=N")
    comp_id, raw_val = spec.split("=", 1)
    comp_id = comp_id.strip()
    if comp_id not in COMPONENTS_BY_ID:
        valid = ", ".join(c["id"] for c in COMPONENTS)
        raise ValueError(f"Unknown component ID {comp_id!r}. Valid IDs: {valid}")
    try:
        num = float(raw_val.strip())
    except ValueError as exc:
        raise ValueError(f"Invalid replica count in {spec!r}: must be numeric") from exc
    return comp_id, num


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        description="Offline pod-level sizing calculator for Splunk Agent Observability on-premises (galileo-stack)."
    )
    p.add_argument("--preset", choices=("min", "prod", "scaled"), default="min")
    p.add_argument("--no-monitoring", action="store_true")
    p.add_argument("--clickhouse-cloud", action="store_true")
    p.add_argument("--wizard", action="store_true")
    p.add_argument("--agent-control", action="store_true")
    p.add_argument("--luna-studio", action="store_true")
    p.add_argument("--forecast", action="store_true")
    p.add_argument("--in-cluster-postgres", action="store_true")
    p.add_argument("--in-cluster-redis", action="store_true")
    p.add_argument("--in-cluster-minio", action="store_true")
    p.add_argument("--clickhouse-cpu", type=float, default=None)
    p.add_argument("--clickhouse-mem-gib", type=float, default=None)
    p.add_argument("--replicas", action="append", default=[], metavar="COMPONENT=N")
    p.add_argument("--core-shape", choices=("s4", "s8", "s16"), default="s4")
    p.add_argument("--data-shape", choices=("s4", "s8", "s16"), default="s8")
    p.add_argument("--runner-shape", choices=("s4", "s8", "s16"), default="s8")
    p.add_argument("--usable-pct", type=float, default=85.0)
    p.add_argument("--headroom-pct", type=float, default=0.0)
    p.add_argument("--gpus-per-node", type=int, default=1)
    p.add_argument("--output-dir", default=None)
    p.add_argument("--json", dest="json_output", action="store_true")
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--no-html", action="store_true")
    return p


def state_from_args(args: argparse.Namespace) -> tuple[dict[str, Any], str]:
    st = apply_preset(args.preset)
    customized = False

    if args.no_monitoring:
        st["on"]["monitoring"] = False
        customized = True
    if args.clickhouse_cloud:
        st["on"]["chLocal"] = False
        customized = True
    if args.wizard and not st["on"]["wizard"]:
        st["on"]["wizard"] = True
        customized = True
    if args.agent_control:
        st["on"]["agentControl"] = True
        customized = True
    if args.luna_studio:
        st["on"]["luna"] = True
        customized = True
    if args.forecast:
        st["on"]["forecast"] = True
        customized = True
    if args.in_cluster_postgres:
        st["on"]["pgLocal"] = True
        customized = True
    if args.in_cluster_redis:
        st["on"]["redisLocal"] = True
        customized = True
    if args.in_cluster_minio:
        st["on"]["minio"] = True
        customized = True

    if args.clickhouse_cpu is not None:
        st["chCpu"] = args.clickhouse_cpu
        customized = True
    if args.clickhouse_mem_gib is not None:
        st["chMem"] = args.clickhouse_mem_gib
        customized = True

    for spec in args.replicas:
        comp_id, num = parse_replica_override(spec)
        st["rep"][comp_id] = num
        customized = True

    st["shapes"] = {
        "core": args.core_shape,
        "data": args.data_shape,
        "runner": args.runner_shape,
    }
    st["usable"] = args.usable_pct
    st["headroom"] = args.headroom_pct
    st["gpn"] = args.gpus_per_node

    active_preset = "" if customized else args.preset
    return normalize_state(st), active_preset


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        st, active_preset = state_from_args(args)
    except ValueError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    res = calc(st)
    preset_label = args.preset if active_preset else f"{args.preset} (customized)"
    report_md = render_markdown(res, preset_label)
    payload = {
        "preset": args.preset,
        "customized": active_preset == "",
        **res,
    }

    if not args.dry_run:
        out_dir = Path(args.output_dir or "splunk-agent-observability-sizing-rendered").expanduser().resolve()
        out_dir.mkdir(parents=True, exist_ok=True)
        (out_dir / "sizing-report.md").write_text(report_md, encoding="utf-8")
        (out_dir / "sizing.json").write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
        written = [str(out_dir / "sizing-report.md"), str(out_dir / "sizing.json")]
        if not args.no_html:
            html_out = render_html(res["state"], active_preset)
            (out_dir / "sizing-calculator.html").write_text(html_out, encoding="utf-8")
            written.append(str(out_dir / "sizing-calculator.html"))

        if args.json_output:
            print(json.dumps(payload, indent=2))
        else:
            tot = res["total"]
            print(
                f"Splunk Agent Observability sizing ({preset_label}): "
                f"{tot['pods']} pods, {_fmt(tot['cpu'])} vCPU, {_fmt(tot['mem'])} GiB requested"
                + (f", {tot['gpus']} GPU" if tot["gpus"] else "")
                + f", {_fmt(res['pvcTotal'], 0)} GiB PVCs"
            )
            for path_str in written:
                print(f"Wrote: {path_str}")
    else:
        if args.json_output:
            print(json.dumps(payload, indent=2))
        else:
            print(report_md)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
