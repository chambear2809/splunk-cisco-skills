#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "${SCRIPT_DIR}/../.." && pwd)"
source "${PROJECT_ROOT}/shared/lib/credential_helpers.sh"

MODE="audit"
REALM=""
TOKEN_FILE=""
TOKENS=""
DAYS="30"
MAX_MTS_PAGES="10"
OUTPUT_DIR="${PROJECT_ROOT}/../splunk-observability-mts-audit-rendered"
FORMAT="both"
INPUT_JSON=""
JSON_OUTPUT=false

usage() {
    cat <<'EOF'
Splunk Observability MTS Audit (Strictly Read-Only)

Usage:
  bash skills/splunk-observability-mts-audit/scripts/setup.sh [--preflight | --audit | --render] [options]

Modes:
  --preflight            Verify local prerequisites, realm, token-file permissions, and python-docx
  --audit, --render      Run read-only MTS audit and generate optimization reports (default)

Options:
  --realm REALM          Observability realm (us0, us1, eu0, ...) or 'auto' (default: SPLUNK_O11Y_REALM or us0)
  --token-file PATH      Path to chmod 600 Observability API token file (default: SPLUNK_O11Y_TOKEN_FILE)
  --tokens LIST          Optional comma-separated ingest token names/IDs to scope the audit
  --days N               Lookback window in days for SignalFlow MTS growth queries (default: 30)
  --max-mts-pages N      Max /v2/metrictimeseries pages (1,000 MTS/page) to sample (default: 10)
  --output-dir DIR       Output directory (default: ./splunk-observability-mts-audit-rendered)
  --format FORMAT        Report format: md, docx, or both (default: both)
  --input-json FILE      Offline JSON snapshot file (renders reports without live API calls)
  --json                 Emit machine-readable summary JSON to stdout
  --help, -h             Show this help

Security:
  Strictly read-only. Inline token flags (--token, --api-token, --sf-token, --access-token, --o11y-token)
  are rejected. Store the API token in a mode-600 file created via:
    bash skills/shared/scripts/write_secret_file.sh /tmp/o11y_token
EOF
}

while [[ $# -gt 0 ]]; do
    case "$1" in
        --preflight) MODE="preflight"; shift ;;
        --audit|--render) MODE="audit"; shift ;;
        --realm) require_arg "$1" "$#" || exit 1; REALM="$2"; shift 2 ;;
        --token-file) require_arg "$1" "$#" || exit 1; TOKEN_FILE="$2"; shift 2 ;;
        --tokens) require_arg "$1" "$#" || exit 1; TOKENS="$2"; shift 2 ;;
        --days) require_arg "$1" "$#" || exit 1; DAYS="$2"; shift 2 ;;
        --max-mts-pages) require_arg "$1" "$#" || exit 1; MAX_MTS_PAGES="$2"; shift 2 ;;
        --output-dir) require_arg "$1" "$#" || exit 1; OUTPUT_DIR="$2"; shift 2 ;;
        --format) require_arg "$1" "$#" || exit 1; FORMAT="$2"; shift 2 ;;
        --input-json) require_arg "$1" "$#" || exit 1; INPUT_JSON="$2"; shift 2 ;;
        --json) JSON_OUTPUT=true; shift ;;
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

args=("--${MODE}" --realm "${REALM}" --days "${DAYS}" --max-mts-pages "${MAX_MTS_PAGES}" --output-dir "${OUTPUT_DIR}" --format "${FORMAT}")
[[ -n "${TOKEN_FILE}" ]] && args+=(--token-file "${TOKEN_FILE}")
[[ -n "${TOKENS}" ]] && args+=(--tokens "${TOKENS}")
[[ -n "${INPUT_JSON}" ]] && args+=(--input-json "${INPUT_JSON}")
[[ "${JSON_OUTPUT}" == "true" ]] && args+=(--json)

python3 "${SCRIPT_DIR}/audit_mts.py" "${args[@]}"
