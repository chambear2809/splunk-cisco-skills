#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "${SCRIPT_DIR}/../../shared/lib/credential_helpers.sh"

ENGINE="${SCRIPT_DIR}/size_engine.py"
DEFAULT_RENDER_DIR_NAME="splunk-agent-observability-sizing-rendered"

PRESET="min"
NO_MONITORING=false
CLICKHOUSE_CLOUD=false
WIZARD=false
AGENT_CONTROL=false
LUNA_STUDIO=false
FORECAST=false
IN_CLUSTER_POSTGRES=false
IN_CLUSTER_REDIS=false
IN_CLUSTER_MINIO=false
CLICKHOUSE_CPU=""
CLICKHOUSE_MEM_GIB=""
REPLICAS_ARGS=()
CORE_SHAPE="s4"
DATA_SHAPE="s8"
RUNNER_SHAPE="s8"
USABLE_PCT="85"
HEADROOM_PCT="0"
GPUS_PER_NODE="1"
OUTPUT_DIR=""
JSON_OUTPUT=false
DRY_RUN=false
NO_HTML=false

usage() {
    local exit_code="${1:-0}"
    cat <<EOF
Splunk Agent Observability Sizing (galileo-stack on-premises)

Usage: $(basename "$0") [OPTIONS]

Presets:
  --preset PRESET                min|prod|scaled (default: min)

Component toggles:
  --no-monitoring                Exclude monitoring/operators/cert-manager overhead (1.53 vCPU, 6.75 GiB)
  --clickhouse-cloud             Use ClickHouse Cloud (omit in-cluster ClickHouse & Keeper)
  --wizard                       Enable Wizard GPU inference (1 GPU/pod)
  --agent-control                Enable Agent Control
  --luna-studio                  Enable Luna Studio UI and backend
  --forecast                     Enable Forecast runner
  --in-cluster-postgres          Run PostgreSQL in cluster (off = external)
  --in-cluster-redis             Run Redis in cluster (unsupported for production)
  --in-cluster-minio             Run MinIO in cluster (off = external S3)

Workload overrides:
  --clickhouse-cpu N             ClickHouse server CPU req per pod (1..16)
  --clickhouse-mem-gib N         ClickHouse server memory req per pod in GiB (2..64)
  --replicas COMPONENT=N         Override replica count for component ID (repeatable)

Node packing (optional, new clusters):
  --core-shape SHAPE             s4|s8|s16 (default: s4)
  --data-shape SHAPE             s4|s8|s16 (default: s8)
  --runner-shape SHAPE           s4|s8|s16 (default: s8)
  --usable-pct N                 Usable node share % (50..100, default: 85)
  --headroom-pct N               Extra request headroom % (0..200, default: 0)
  --gpus-per-node N              GPUs per GPU node (1..8, default: 1)

Output:
  --output-dir PATH              Render dir (default: ./${DEFAULT_RENDER_DIR_NAME})
  --json                         Print sizing JSON to stdout
  --dry-run                      Compute and print, write no files
  --no-html                      Skip writing sizing-calculator.html
  --help                         Show this help

Examples:
  $(basename "$0") --preset min
  $(basename "$0") --preset prod --agent-control --replicas runners=4
  $(basename "$0") --preset scaled --dry-run --json

EOF
    exit "${exit_code}"
}

while [[ $# -gt 0 ]]; do
    case "$1" in
        --preset) require_arg "$1" $# || exit 1; PRESET="$2"; shift 2 ;;
        --no-monitoring) NO_MONITORING=true; shift ;;
        --clickhouse-cloud) CLICKHOUSE_CLOUD=true; shift ;;
        --wizard) WIZARD=true; shift ;;
        --agent-control) AGENT_CONTROL=true; shift ;;
        --luna-studio) LUNA_STUDIO=true; shift ;;
        --forecast) FORECAST=true; shift ;;
        --in-cluster-postgres) IN_CLUSTER_POSTGRES=true; shift ;;
        --in-cluster-redis) IN_CLUSTER_REDIS=true; shift ;;
        --in-cluster-minio) IN_CLUSTER_MINIO=true; shift ;;
        --clickhouse-cpu) require_arg "$1" $# || exit 1; CLICKHOUSE_CPU="$2"; shift 2 ;;
        --clickhouse-mem-gib) require_arg "$1" $# || exit 1; CLICKHOUSE_MEM_GIB="$2"; shift 2 ;;
        --replicas) require_arg "$1" $# || exit 1; REPLICAS_ARGS+=(--replicas "$2"); shift 2 ;;
        --core-shape) require_arg "$1" $# || exit 1; CORE_SHAPE="$2"; shift 2 ;;
        --data-shape) require_arg "$1" $# || exit 1; DATA_SHAPE="$2"; shift 2 ;;
        --runner-shape) require_arg "$1" $# || exit 1; RUNNER_SHAPE="$2"; shift 2 ;;
        --usable-pct) require_arg "$1" $# || exit 1; USABLE_PCT="$2"; shift 2 ;;
        --headroom-pct) require_arg "$1" $# || exit 1; HEADROOM_PCT="$2"; shift 2 ;;
        --gpus-per-node) require_arg "$1" $# || exit 1; GPUS_PER_NODE="$2"; shift 2 ;;
        --output-dir) require_arg "$1" $# || exit 1; OUTPUT_DIR="$2"; shift 2 ;;
        --json) JSON_OUTPUT=true; shift ;;
        --dry-run) DRY_RUN=true; shift ;;
        --no-html) NO_HTML=true; shift ;;
        --help) usage 0 ;;
        *) echo "Unknown option: $1" >&2; usage 1 ;;
    esac
done

resolve_abs_path() {
    python3 - "$1" <<'PY'
from pathlib import Path
import sys
print(Path(sys.argv[1]).expanduser().resolve(), end="")
PY
}

if [[ -z "${OUTPUT_DIR}" ]]; then
    OUTPUT_DIR="$(resolve_abs_path "${_PROJECT_ROOT}/${DEFAULT_RENDER_DIR_NAME}")"
else
    OUTPUT_DIR="$(resolve_abs_path "${OUTPUT_DIR}")"
fi

ENGINE_ARGS=(
    --preset "${PRESET}"
    --core-shape "${CORE_SHAPE}"
    --data-shape "${DATA_SHAPE}"
    --runner-shape "${RUNNER_SHAPE}"
    --usable-pct "${USABLE_PCT}"
    --headroom-pct "${HEADROOM_PCT}"
    --gpus-per-node "${GPUS_PER_NODE}"
)

[[ "${NO_MONITORING}" == "true" ]] && ENGINE_ARGS+=(--no-monitoring)
[[ "${CLICKHOUSE_CLOUD}" == "true" ]] && ENGINE_ARGS+=(--clickhouse-cloud)
[[ "${WIZARD}" == "true" ]] && ENGINE_ARGS+=(--wizard)
[[ "${AGENT_CONTROL}" == "true" ]] && ENGINE_ARGS+=(--agent-control)
[[ "${LUNA_STUDIO}" == "true" ]] && ENGINE_ARGS+=(--luna-studio)
[[ "${FORECAST}" == "true" ]] && ENGINE_ARGS+=(--forecast)
[[ "${IN_CLUSTER_POSTGRES}" == "true" ]] && ENGINE_ARGS+=(--in-cluster-postgres)
[[ "${IN_CLUSTER_REDIS}" == "true" ]] && ENGINE_ARGS+=(--in-cluster-redis)
[[ "${IN_CLUSTER_MINIO}" == "true" ]] && ENGINE_ARGS+=(--in-cluster-minio)
[[ -n "${CLICKHOUSE_CPU}" ]] && ENGINE_ARGS+=(--clickhouse-cpu "${CLICKHOUSE_CPU}")
[[ -n "${CLICKHOUSE_MEM_GIB}" ]] && ENGINE_ARGS+=(--clickhouse-mem-gib "${CLICKHOUSE_MEM_GIB}")
if [[ ${#REPLICAS_ARGS[@]} -gt 0 ]]; then
    ENGINE_ARGS+=("${REPLICAS_ARGS[@]}")
fi
[[ "${JSON_OUTPUT}" == "true" ]] && ENGINE_ARGS+=(--json)
[[ "${NO_HTML}" == "true" ]] && ENGINE_ARGS+=(--no-html)

if [[ "${DRY_RUN}" == "true" ]]; then
    ENGINE_ARGS+=(--dry-run)
else
    ENGINE_ARGS+=(--output-dir "${OUTPUT_DIR}")
fi

exec python3 "${ENGINE}" "${ENGINE_ARGS[@]}"
