#!/usr/bin/env bash
set -euo pipefail

LEGACY_SKILL="galileo-lemonade-instrumentation-setup"
CANONICAL_SKILL="splunk-agent-observability-lemonade-instrumentation-setup"
CANONICAL_SCRIPT="skills/${CANONICAL_SKILL}/scripts/validate.sh"

usage() {
    cat <<EOF
DEPRECATED ALIAS: ${LEGACY_SKILL} (help-only compatibility alias; replaced_by ${CANONICAL_SKILL})

This skill is deprecated and replaced by ${CANONICAL_SKILL}.
Use the canonical script instead:
  bash ${CANONICAL_SCRIPT} --help
EOF
}

case "${1:-}" in
    -h|--help)
        usage
        exit 0
        ;;
    *)
        printf "ERROR: %s is a deprecated help-only compatibility alias (replaced_by '%s'). Use %s instead.\n" \
            "${LEGACY_SKILL}" "${CANONICAL_SKILL}" "${CANONICAL_SCRIPT}" >&2
        exit 2
        ;;
esac
