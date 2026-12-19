#!/usr/bin/env bash
set -euo pipefail

if (( $# )); then
    if [[ $# -eq 1 && ( "$1" == "--help" || "$1" == "-h" ) ]]; then
        printf '%s\n' 'Usage: validate.sh [--help]' \
            'Run the offline restart orchestration syntax checks and repository audit.'
        exit 0
    fi
    printf '%s\n' 'Usage: validate.sh [--help]' >&2
    exit 2
fi

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
audit_dir="$(mktemp -d "${TMPDIR:-/tmp}/splunk-platform-restart-validate.XXXXXXXX")"
trap 'rm -rf -- "${audit_dir}"' EXIT

bash -n "${SCRIPT_DIR}/setup.sh"
python3 -c 'import py_compile, sys; py_compile.compile(sys.argv[1], sys.argv[2], doraise=True)' \
    "${SCRIPT_DIR}/repo_audit.py" "${audit_dir}/repo_audit.pyc"
bash "${SCRIPT_DIR}/setup.sh" --audit-repo --output-dir "${audit_dir}" >/dev/null

echo "splunk-platform-restart-orchestrator offline validation passed."
