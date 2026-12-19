#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
STRICT=false
if [[ "${1:-}" == "-h" || "${1:-}" == "--help" ]]; then
    cat <<'EOF'
Usage: bash skills/cisco-spaces-setup/scripts/validate.sh [--strict|--completion] [--help]

Validates the deployed Cisco Spaces TA using configured Splunk credentials.
Diagnostic mode reports incomplete onboarding as warnings. --strict and its
alias --completion make completion-critical findings exit nonzero. This TA
ships setup/troubleshooting views but no operational data dashboard; completion
is based on configuration and event evidence.
EOF
    exit 0
fi
while [[ $# -gt 0 ]]; do
    case "$1" in
        --strict|--completion) STRICT=true; shift ;;
        *) echo "ERROR: Unknown option: $1" >&2; exit 1 ;;
    esac
done
source "${SCRIPT_DIR}/../../shared/lib/credential_helpers.sh"

APP_NAME="ta_cisco_spaces"
DEFAULT_INDEX="cisco_spaces"
PRIMARY_SOURCETYPE="cisco:spaces:firehose"
HEALTH_SOURCETYPE="cisco:spaces:firehose:health"
version=""

PASS=0
FAIL=0
WARN=0

pass() { log "  PASS: $*"; PASS=$((PASS + 1)); }
fail() { log "  FAIL: $*"; FAIL=$((FAIL + 1)); }
warn() { log "  WARN: $*"; WARN=$((WARN + 1)); }
completion_issue() { if ${STRICT}; then fail "$@"; else warn "$@"; fi; }

log "=== Cisco Spaces TA Validation ==="
log ""

warn_if_current_skill_role_unsupported

log "--- App Installation ---"
if ! load_splunk_credentials; then
    fail "Could not load Splunk credentials — check credentials file"
elif ! SK=$(get_session_key "${SPLUNK_URI}"); then
    fail "Could not authenticate to Splunk REST API — check credentials"
fi

if [[ ${FAIL} -gt 0 ]]; then
    log ""
    log "=== Validation Summary ==="
    log "  PASS: ${PASS} | WARN: ${WARN} | FAIL: ${FAIL}"
    exit 1
fi

if rest_check_app "${SK}" "${SPLUNK_URI}" "${APP_NAME}"; then
    version=$(rest_get_app_version "${SK}" "${SPLUNK_URI}" "${APP_NAME}")
    pass "TA installed, version: ${version}"
else
    fail "Cisco Spaces TA not found"
fi

log ""
log "--- Index ---"
if platform_check_index "${SK}" "${SPLUNK_URI}" "${DEFAULT_INDEX}" 2>/dev/null; then
    pass "Index '${DEFAULT_INDEX}' exists"
else
    completion_issue "Index '${DEFAULT_INDEX}' not found (may need to run setup.sh)"
fi

log ""
log "--- Stream Configuration ---"
stream_json=$(rest_list_ta_stanzas "${SK}" "${SPLUNK_URI}" "${APP_NAME}" "ta_cisco_spaces_stream" 2>/dev/null || true)
if [[ -n "${stream_json}" ]]; then
    count=$(echo "${stream_json}" | python3 -c "
import json, sys
try:
    d = json.load(sys.stdin)
    entries = d.get('entry', [])
    print(len(entries))
    for e in entries:
        print(e.get('name', ''))
except Exception:
    print(0)
" 2>/dev/null | head -1)
    if [[ "${count}" -gt 0 ]]; then
        pass "Meta stream conf exists with ${count} stream(s)"
        echo "${stream_json}" | python3 -c "
import json, sys
try:
    d = json.load(sys.stdin)
    for e in d.get('entry', []):
        c = e.get('content', {})
        print('    Stream:', e.get('name', ''), '| Region:', c.get('region', 'unknown'))
except Exception:
    pass
" 2>/dev/null || true
    else
        completion_issue "Meta stream conf exists but has no stanzas"
    fi
else
    completion_issue "No meta stream conf found"
fi

log ""
log "--- Data Inputs ---"
input_count=$(rest_count_live_inputs "${SK}" "${SPLUNK_URI}" "${APP_NAME}" 2>/dev/null || echo "0")
enabled_inputs=$(rest_count_live_inputs "${SK}" "${SPLUNK_URI}" "${APP_NAME}" "0" 2>/dev/null || echo "0")
disabled_inputs=$(rest_count_live_inputs "${SK}" "${SPLUNK_URI}" "${APP_NAME}" "1" 2>/dev/null || echo "0")
if [[ "${input_count}" -gt 0 ]]; then
    if [[ "${enabled_inputs}" -eq "${input_count}" ]]; then
        pass "${enabled_inputs} input(s) enabled"
    elif [[ "${enabled_inputs}" -gt 0 ]]; then
        warn "${enabled_inputs} input(s) enabled, ${disabled_inputs} disabled"
    else
        completion_issue "${input_count} input stanza(s) exist but all are disabled"
    fi
else
    completion_issue "No inputs configured"
fi

log ""
log "--- Data Flow Check ---"
event_count=$(rest_oneshot_search "${SK}" "${SPLUNK_URI}" "| tstats count where index=${DEFAULT_INDEX}" "count" 2>/dev/null || echo "0")
if [[ "${event_count}" -gt 0 ]]; then
    pass "Index '${DEFAULT_INDEX}' has ${event_count} events"
else
    completion_issue "Index '${DEFAULT_INDEX}' has no events (may be normal if just configured)"
fi

primary_count=$(rest_oneshot_search "${SK}" "${SPLUNK_URI}" \
    "| tstats count where index=${DEFAULT_INDEX} sourcetype=\"${PRIMARY_SOURCETYPE}\"" \
    "count" 2>/dev/null || echo "0")
if [[ "${primary_count}" =~ ^[0-9]+$ ]] && [[ "${primary_count}" -gt 0 ]]; then
    pass "Primary sourcetype '${PRIMARY_SOURCETYPE}' has ${primary_count} events"
else
    completion_issue "Primary sourcetype '${PRIMARY_SOURCETYPE}' has no events in ${DEFAULT_INDEX}"
fi

health_count=$(rest_oneshot_search "${SK}" "${SPLUNK_URI}" \
    "| tstats count where index=${DEFAULT_INDEX} sourcetype=\"${HEALTH_SOURCETYPE}\"" \
    "count" 2>/dev/null || echo "0")
health_expected=false
if [[ "${version}" =~ ^[0-9]+\.[0-9]+\.[0-9]+([.-].*)?$ ]]; then
    health_expected=$(python3 - "${version}" <<'PY'
import re
import sys

match = re.match(r"^(\d+)\.(\d+)\.(\d+)", sys.argv[1])
print("true" if match and tuple(map(int, match.groups())) >= (2, 0, 1) else "false")
PY
)
fi
if [[ "${health_count}" =~ ^[0-9]+$ ]] && [[ "${health_count}" -gt 0 ]]; then
    pass "Health sourcetype '${HEALTH_SOURCETYPE}' has ${health_count} events"
elif [[ "${health_expected}" == true ]]; then
    warn "No '${HEALTH_SOURCETYPE}' events found; installed TA ${version} ships this sourcetype, so check collector health and firehose connectivity"
elif [[ -n "${version}" && "${version}" =~ ^[0-9]+\.[0-9]+\.[0-9]+([.-].*)?$ ]]; then
    log "  INFO: Installed TA ${version} predates the documented health sourcetype"
else
    warn "Installed TA version is unavailable or unrecognized; check health sourcetype support against the installed package"
fi

log ""
log "--- Settings ---"
loglevel=$(rest_get_conf_value "${SK}" "${SPLUNK_URI}" "${APP_NAME}" "ta_cisco_spaces_settings" "logging" "loglevel" 2>/dev/null || true)
if rest_check_conf "${SK}" "${SPLUNK_URI}" "${APP_NAME}" "ta_cisco_spaces_settings" "logging" 2>/dev/null; then
    log "  Logging stanza exists"
    [[ -n "${loglevel}" ]] && log "  Log level: ${loglevel}"
    pass "Settings present"
else
    warn "No local settings — using defaults"
fi

log ""
log "=== Validation Summary ==="
log "  PASS: ${PASS} | WARN: ${WARN} | FAIL: ${FAIL}"

if [[ ${FAIL} -gt 0 ]]; then
    log "  Status: ISSUES FOUND — review failures above"
    exit 1
elif [[ ${WARN} -gt 0 ]]; then
    log "  Status: OK with warnings"
    exit 0
else
    log "  Status: ALL CHECKS PASSED"
    exit 0
fi
