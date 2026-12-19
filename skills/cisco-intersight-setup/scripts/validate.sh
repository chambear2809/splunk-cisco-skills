#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
STRICT=false
INDEX=intersight
DISK=false
if [[ "${1:-}" == "-h" || "${1:-}" == "--help" ]]; then
    cat <<'EOF'
Usage: bash skills/cisco-intersight-setup/scripts/validate.sh [--strict|--completion] [--index INDEX] [--physical-disk-metrics] [--help]

Validates the deployed Cisco Intersight TA using configured Splunk credentials.
Use --physical-disk-metrics for the inspected 3.3.1 disk input and dashboard checks.
Diagnostic mode reports incomplete onboarding as warnings. --strict and its
alias --completion make completion-critical findings exit nonzero.
EOF
    exit 0
fi
while [[ $# -gt 0 ]]; do
    case "$1" in
        --index) [[ $# -ge 2 ]] || { echo "Missing index" >&2; exit 1; }; INDEX="$2"; shift 2 ;;
        --physical-disk-metrics) DISK=true; shift ;;
        --strict|--completion) STRICT=true; shift ;;
        *) echo "ERROR: Unknown option: $1" >&2; exit 1 ;;
    esac
done
source "${SCRIPT_DIR}/../../shared/lib/credential_helpers.sh"

validate_splunk_index_name "${INDEX}" || exit 1
APP_NAME="Splunk_TA_Cisco_Intersight"

PASS=0
FAIL=0
WARN=0

pass() { log "  PASS: $*"; PASS=$((PASS + 1)); }
fail() { log "  FAIL: $*"; FAIL=$((FAIL + 1)); }
warn() { log "  WARN: $*"; WARN=$((WARN + 1)); }
completion_issue() { if ${STRICT}; then fail "$@"; else warn "$@"; fi; }

log "=== Cisco Intersight TA Validation ==="
log ""

warn_if_current_skill_role_unsupported

if ! load_splunk_credentials; then
    fail "Could not load Splunk credentials — check credentials file"
    log ""
    log "=== Validation Summary ==="
    log "  PASS: ${PASS} | WARN: ${WARN} | FAIL: ${FAIL}"
    exit 1
fi

if ! SK=$(get_session_key "${SPLUNK_URI}"); then
    fail "Could not authenticate to Splunk REST API — check credentials"
    log ""
    log "=== Validation Summary ==="
    log "  PASS: ${PASS} | WARN: ${WARN} | FAIL: ${FAIL}"
    exit 1
fi

log "--- App Installation ---"
if rest_check_app "$SK" "$SPLUNK_URI" "$APP_NAME"; then
    version=$(rest_get_app_version "$SK" "$SPLUNK_URI" "$APP_NAME")
    pass "TA installed: ${APP_NAME} (version ${version})"
else
    fail "TA not found: ${APP_NAME}"
fi

log ""
log "--- Index ---"
if platform_check_index "$SK" "$SPLUNK_URI" "${INDEX}" 2>/dev/null; then
    pass "Index '${INDEX}' exists"
else
    completion_issue "Index '${INDEX}' not found (may need setup)"
fi

log ""
log "--- Macro ---"
macro_def=$(rest_get_conf_value "$SK" "$SPLUNK_URI" "$APP_NAME" "macros" "cisco_intersight_index" "definition")
if [[ -n "${macro_def}" ]]; then
    if [[ "${macro_def}" =~ (^|[,(=])[[:space:]]*\"?${INDEX}\"?[[:space:]]*([,)]|$) ]]; then
        pass "Macro 'cisco_intersight_index' includes ${INDEX}"
    else
        completion_issue "Macro 'cisco_intersight_index' does not reference ${INDEX}: ${macro_def}"
    fi
else
    completion_issue "Macro 'cisco_intersight_index' not found"
fi

if splunk_curl "$SK" --fail "${SPLUNK_URI}/servicesNS/nobody/${APP_NAME}/data/ui/views?output_mode=json&count=0" 2>/dev/null |
    python3 -c '
import json,sys
views = set()
for entry in json.load(sys.stdin)["entry"]:
    content = entry.get("content") or {}
    if str(content.get("disabled", 0)).lower() not in ("0","false"):
        continue
    if str(content.get("isVisible", 1)).lower() not in ("1","true"):
        continue
    if str(content.get("isHidden", 0)).lower() not in ("0","false"):
        continue
    if entry["name"] not in ("configuration", "inputs", "selection_view"):
        views.add(entry["name"])
required = {"disk_health_overview", "server_disk_troubleshooting"} if sys.argv[1] == "true" else set()
sys.exit(not views or not required.issubset(views))
' "${DISK}" 2>/dev/null; then
    pass "Shipped dashboard views are visible"
else
    completion_issue "Required operational dashboard views missing or disabled for ${APP_NAME}"
fi

log ""
log "--- Account Configuration ---"
acct_json=$(rest_list_ta_stanzas "$SK" "$SPLUNK_URI" "$APP_NAME" "Splunk_TA_Cisco_Intersight_account")
acct_count=$(echo "${acct_json}" 2>/dev/null | python3 -c "
import json, sys
try:
    d = json.load(sys.stdin)
    entries = d.get('entry', [])
    print(len(entries))
except Exception:
    print(0)
" 2>/dev/null || echo "0")
if [[ "${acct_count}" -gt 0 ]]; then
    pass "Intersight account(s) configured: ${acct_count}"
    echo "${acct_json}" 2>/dev/null | python3 -c "
import json, sys
try:
    d = json.load(sys.stdin)
    for e in d.get('entry', []):
        name = e.get('name', '?')
        c = e.get('content', {})
        hostname = c.get('intersight_hostname', '?')
        acct_name = c.get('intersight_account_name', '?')
        print(f'    Account: {name} (hostname={hostname}, intersight_account={acct_name})')
except Exception:
    pass
" 2>/dev/null || true
else
    completion_issue "No Intersight accounts configured"
fi

log ""
log "--- Data Inputs ---"
total_inputs=$(rest_count_live_inputs "$SK" "$SPLUNK_URI" "$APP_NAME")
enabled_inputs=$(rest_count_live_inputs "$SK" "$SPLUNK_URI" "$APP_NAME" "0")
disabled_inputs=$(rest_count_live_inputs "$SK" "$SPLUNK_URI" "$APP_NAME" "1")
audit_inputs=$(rest_count_conf_stanzas "$SK" "$SPLUNK_URI" "$APP_NAME" "inputs" "audit_alarms://")
inv_inputs=$(rest_count_conf_stanzas "$SK" "$SPLUNK_URI" "$APP_NAME" "inputs" "inventory://")
metrics_inputs=$(rest_count_conf_stanzas "$SK" "$SPLUNK_URI" "$APP_NAME" "inputs" "metrics://")
custom_inputs=$(rest_count_conf_stanzas "$SK" "$SPLUNK_URI" "$APP_NAME" "inputs" "custom_input://")

log "  Live inputs: total=${total_inputs}, enabled=${enabled_inputs}, disabled=${disabled_inputs}"
log "  Audit/Alarms: ${audit_inputs} | Inventory: ${inv_inputs} | Metrics: ${metrics_inputs} | Custom: ${custom_inputs}"

if [[ "${total_inputs}" -gt 0 ]]; then
    if [[ "${enabled_inputs}" -eq "${total_inputs}" ]]; then
        pass "${enabled_inputs} input(s) enabled"
    elif [[ "${enabled_inputs}" -gt 0 ]]; then
        warn "${enabled_inputs} input(s) enabled, ${disabled_inputs} disabled"
    else
        completion_issue "${total_inputs} input stanza(s) exist but all are disabled"
    fi
else
    completion_issue "No inputs configured"
fi

log ""
log "--- Data Flow Check ---"
scope="index=${INDEX} earliest=-24h sourcetype=cisco:intersight:*"
if ${DISK}; then
    scope="index=${INDEX} earliest=-24h sourcetype=cisco:intersight:metrics source=physical_disk"
    # Exercise the same data model node as the two disk dashboards.
    body=$(form_urlencode_pairs search \
        "| tstats count from datamodel=Cisco_Intersight where nodename=cisco_intersight.cisco_intersight_physical_disk index=${INDEX}" \
        earliest_time "-24h" latest_time "now" exec_mode oneshot output_mode json)
    disk_count=$(splunk_curl_post "${SK}" "${body}" "${SPLUNK_URI%/}/servicesNS/nobody/${APP_NAME}/search/jobs" 2>/dev/null |
        python3 -c 'import json,sys
data=json.load(sys.stdin)
if any(m.get("type") in ("ERROR","FATAL") for m in data.get("messages", [])):
    sys.exit(1)
print(data["results"][0]["count"])' 2>/dev/null || echo 0)
    if [[ "${disk_count}" =~ ^[0-9]+$ && "${disk_count}" -gt 0 ]]; then
        pass "Physical disk dashboard data model returned ${disk_count} events"
    else
        completion_issue "Physical disk dashboard data model returned no usable data"
    fi
fi
event_count=$(rest_oneshot_search "$SK" "$SPLUNK_URI" "| tstats count where ${scope}" "count")
if [[ "${event_count}" =~ ^[0-9]+$ && "${event_count}" -gt 0 ]]; then
    pass "Index '${INDEX}' has ${event_count} recent matching events"
else
    completion_issue "Index '${INDEX}' has no recent matching events"
fi

sourcetype_breakdown_body=$(form_urlencode_pairs \
    search "| tstats count where index=${INDEX} earliest=-24h sourcetype=cisco:intersight:* by sourcetype | sort -count" \
    exec_mode "oneshot" \
    output_mode "json")
sourcetype_breakdown=$(splunk_curl_post "${SK}" \
    "${sourcetype_breakdown_body}" \
    "${SPLUNK_URI}/services/search/jobs" 2>/dev/null \
    | python3 -c "
import json, sys
d = json.load(sys.stdin)
for r in d.get('results', []):
    print(f\"    {r.get('sourcetype','?')}: {r.get('count','0')} events\")
" 2>/dev/null || true)

if [[ -n "${sourcetype_breakdown}" ]]; then
    log "  Sourcetype breakdown:"
    echo "${sourcetype_breakdown}"
fi

acct_check=$(splunk_curl "${SK}" \
    "${SPLUNK_URI}/servicesNS/nobody/${APP_NAME}/Splunk_TA_Cisco_Intersight_account?output_mode=json" \
    2>/dev/null | python3 -c "
import json, sys
d = json.load(sys.stdin)
entries = d.get('entry', [])
for e in entries:
    name = e.get('name', '?')
    content = e.get('content', {})
    hostname = content.get('intersight_hostname', '?')
    acct_name = content.get('intersight_account_name', '?')
    print(f'    {name}: hostname={hostname}, intersight_account={acct_name}')
print(f'  Total: {len(entries)} account(s) via REST API')
" 2>/dev/null || true)

if [[ -n "${acct_check}" ]]; then
    log "  Accounts via REST API:"
    echo "${acct_check}"
fi

log ""
log "--- Settings ---"
ssl_val=$(rest_get_conf_value "$SK" "$SPLUNK_URI" "$APP_NAME" "Splunk_TA_Cisco_Intersight_settings" "verify_ssl" "ssl_validation")
if [[ -n "${ssl_val}" ]]; then
    if [[ "${ssl_val}" == "true" || "${ssl_val}" == "True" ]]; then
        pass "SSL validation is enabled"
    else
        warn "SSL validation is disabled (ssl_validation = ${ssl_val})"
    fi
else
    pass "SSL validation uses default (true) or not overridden"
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
