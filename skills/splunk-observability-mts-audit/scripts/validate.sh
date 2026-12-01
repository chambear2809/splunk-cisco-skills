#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SKILL_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"
PROJECT_ROOT="$(cd "${SCRIPT_DIR}/../.." && pwd)"
source "${PROJECT_ROOT}/shared/lib/credential_helpers.sh"

MODE="offline"
REALM=""
TOKEN_FILE=""
RENDERED_DIR=""

usage() {
    cat <<'EOF'
Splunk Observability MTS Audit Validator

Usage:
  bash skills/splunk-observability-mts-audit/scripts/validate.sh [--offline | --live] [options]

Modes:
  --offline              Validate skill assets, script syntax, and secret-flag rejection (default)
  --live                 Perform a read-only GET /v2/organization connectivity check

Options:
  --realm REALM          Observability realm or 'auto' (for --live; default: SPLUNK_O11Y_REALM or us0)
  --token-file PATH      Path to chmod 600 Observability API token file (for --live)
  --rendered-dir DIR     Optional rendered report directory to verify in --offline mode
  --help, -h             Show this help
EOF
}

while [[ $# -gt 0 ]]; do
    case "$1" in
        --offline) MODE="offline"; shift ;;
        --live) MODE="live"; shift ;;
        --realm) require_arg "$1" "$#" || exit 1; REALM="$2"; shift 2 ;;
        --token-file) require_arg "$1" "$#" || exit 1; TOKEN_FILE="$2"; shift 2 ;;
        --rendered-dir) require_arg "$1" "$#" || exit 1; RENDERED_DIR="$2"; shift 2 ;;
        --token|--access-token|--api-token|--o11y-token|--sf-token)
            reject_secret_arg "$1" "--token-file"
            exit 1
            ;;
        --token=*|--access-token=*|--api-token=*|--o11y-token=*|--sf-token=*)
            reject_secret_arg "${1%%=*}" "--token-file"
            exit 1
            ;;
        --help|-h) usage; exit 0 ;;
        *) echo "ERROR: Unknown option: $1" >&2; usage; exit 1 ;;
    esac
done

if [[ "${MODE}" == "offline" ]]; then
    test -f "${SKILL_DIR}/SKILL.md"
    test -f "${SKILL_DIR}/reference.md"
    test -f "${SKILL_DIR}/agents/openai.yaml"
    test -f "${SCRIPT_DIR}/setup.sh"
    test -f "${SCRIPT_DIR}/audit_mts.py"

    bash -n "${SCRIPT_DIR}/setup.sh"
    bash -n "${SCRIPT_DIR}/validate.sh"
    python3 -m py_compile "${SCRIPT_DIR}/audit_mts.py"

    # Verify secret flags are rejected fail-closed
    if bash "${SCRIPT_DIR}/setup.sh" --token "placeholder" >/dev/null 2>&1; then
        echo "ERROR: setup.sh did not reject --token" >&2
        exit 1
    fi
    if python3 "${SCRIPT_DIR}/audit_mts.py" --preflight --api-token "placeholder" >/dev/null 2>&1; then
        echo "ERROR: audit_mts.py did not reject --api-token" >&2
        exit 1
    fi

    if [[ -n "${RENDERED_DIR}" ]]; then
        test -f "${RENDERED_DIR}/mts-audit-data.json"
        test -f "${RENDERED_DIR}/mts-audit-report.md"
        grep -q "Decision Framework: Why & When to Keep an Unutilized Metric" "${RENDERED_DIR}/mts-audit-report.md"
    fi

    printf 'PASS: Splunk Observability MTS Audit offline validation succeeded\n'
    exit 0
fi

if ! load_observability_cloud_settings; then
    echo "ERROR: Could not load Observability Cloud settings from credentials." >&2
    exit 1
fi

if [[ -z "${REALM}" ]]; then
    REALM="${SPLUNK_O11Y_REALM:-us0}"
fi
if [[ -z "${TOKEN_FILE}" ]]; then
    TOKEN_FILE="${SPLUNK_O11Y_TOKEN_FILE:-}"
fi

args=(--live-check --realm "${REALM}")
[[ -n "${TOKEN_FILE}" ]] && args+=(--token-file "${TOKEN_FILE}")
python3 "${SCRIPT_DIR}/audit_mts.py" "${args[@]}"
