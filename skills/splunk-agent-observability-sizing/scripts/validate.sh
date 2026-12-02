#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SKILL_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"

usage() {
    local exit_code="${1:-0}"
    cat <<EOF
Splunk Agent Observability Sizing — Offline Validation

Usage: $(basename "$0") [--help]

Runs bash syntax checks, verifies assets/calculator.html exists, and runs
offline dry-run sizing checks across min, prod, and scaled presets.
EOF
    exit "${exit_code}"
}

while [[ $# -gt 0 ]]; do
    case "$1" in
        --help|-h) usage 0 ;;
        *) echo "Unknown option: $1" >&2; usage 1 ;;
    esac
done

bash -n "${SCRIPT_DIR}/setup.sh"
bash -n "${SCRIPT_DIR}/size.sh"
bash -n "${SCRIPT_DIR}/validate.sh"
python3 -m py_compile "${SCRIPT_DIR}/size_engine.py"

if [[ ! -f "${SKILL_DIR}/assets/calculator.html" ]]; then
    echo "ERROR: Missing ${SKILL_DIR}/assets/calculator.html" >&2
    exit 1
fi

for preset in min prod scaled; do
    bash "${SCRIPT_DIR}/setup.sh" --preset "${preset}" --dry-run --json >/dev/null
done

echo "splunk-agent-observability-sizing offline validation passed."
