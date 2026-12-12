#!/usr/bin/env bash
set -euo pipefail
script_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
case "${1:-}" in
    inspect|verify|record-runtime) exec python3 "$script_dir/validation.py" "$@" ;;
    inspect-hosted|submit-splunkbase|status) exec python3 "$script_dir/remote.py" "$@" ;;
    install-cloud) shift; exec python3 "$script_dir/cloud.py" "$@" ;;
    --help|-h|"")
        cat <<'EOF'
Usage: validate.sh ACTION --help
Local actions: inspect, verify, record-runtime
External actions: inspect-hosted, install-cloud, submit-splunkbase
Resume or observe a hosted operation: status
EOF
        ;;
    *) echo "Unknown validation action: $1" >&2; exit 2 ;;
esac
