#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "${SCRIPT_DIR}/../../shared/lib/credential_helpers.sh"

PRODUCT="both"
ESA_INDEX="email"
WSA_INDEX="netproxy"
STRICT=false

usage() {
    cat >&2 <<EOF
Usage: $(basename "$0") [--product esa|wsa|both] [--esa-index INDEX] [--wsa-index INDEX] [--strict|--completion]

Diagnostic mode reports incomplete onboarding as warnings. --strict and its
alias --completion make completion-critical findings exit nonzero. These parser
TAs require accessible troubleshooting dashboards and recent matching events.
EOF
    exit "${1:-0}"
}

while [[ $# -gt 0 ]]; do
    case "$1" in
        --product) require_arg "$1" $# || exit 1; PRODUCT="$2"; shift 2 ;;
        --esa-index) require_arg "$1" $# || exit 1; ESA_INDEX="$2"; shift 2 ;;
        --wsa-index) require_arg "$1" $# || exit 1; WSA_INDEX="$2"; shift 2 ;;
        --strict|--completion) STRICT=true; shift ;;
        --help|-h) usage ;;
        *) echo "ERROR: Unknown option: $1" >&2; usage 1 ;;
    esac
done

case "${PRODUCT}" in esa|wsa|both) ;; *) echo "ERROR: --product must be esa, wsa, or both." >&2; exit 1 ;; esac
want_esa() { [[ "${PRODUCT}" == "esa" || "${PRODUCT}" == "both" ]]; }
want_wsa() { [[ "${PRODUCT}" == "wsa" || "${PRODUCT}" == "both" ]]; }

if want_esa; then validate_splunk_index_name "${ESA_INDEX}" || exit 1; fi
if want_wsa; then validate_splunk_index_name "${WSA_INDEX}" || exit 1; fi

PASS=0; WARN=0; FAIL=0
pass() { log "  PASS: $*"; PASS=$((PASS + 1)); }
warn() { log "  WARN: $*"; WARN=$((WARN + 1)); }
fail() { log "  FAIL: $*"; FAIL=$((FAIL + 1)); }
completion_issue() { if ${STRICT}; then fail "$@"; else warn "$@"; fi; }

log "=== Cisco Secure Email/Web Gateway Validation ==="
warn_if_current_skill_role_unsupported
if ! load_splunk_credentials; then
    fail "Could not load Splunk credentials"
    SK=""
else
    SK=$(get_session_key "${SPLUNK_URI}" 2>/dev/null || true)
    [[ -n "${SK}" ]] || fail "Could not authenticate to Splunk REST API"
fi

check_dashboard() {
    local app="$1" macro="$2" index="$3" product="$4" view body count
    view="cisco_${product}_dashboard"
    # ShellCheck sees the literal Splunk macro delimiters in the Python string.
    # shellcheck disable=SC2016
    if ! splunk_curl "${SK}" --fail --max-time 20 \
        "${SPLUNK_URI%/}/servicesNS/nobody/${app}/data/ui/views/${view}?output_mode=json" 2>/dev/null |
        python3 -c '
import json, sys
from xml.etree import ElementTree
view, macro, app = sys.argv[1:]
entries = json.load(sys.stdin)["entry"]
if len(entries) != 1 or entries[0].get("name") != view:
    sys.exit(1)
content = entries[0]["content"]
if any(str(content.get(key, "0")).lower() not in ("0", "false") for key in ("disabled", "isHidden")):
    sys.exit(1)
if any(str(content.get(key, "1")).lower() not in ("1", "true") for key in ("isVisible", "isDashboard")):
    sys.exit(1)
if str(content.get("displayFor", "")).lower() in ("none", "hidden"):
    sys.exit(1)
acl = entries[0].get("acl") or content.get("eai:acl") or {}
if acl.get("app") != app:
    sys.exit(1)
xml = ElementTree.fromstring(content.get("eai:data") or content["data"])
sys.exit(not any("`" + macro + "`" in (q.text or "") for q in xml.iter("query")))
' "${view}" "${macro}" "${app}" 2>/dev/null; then
        completion_issue "Dashboard ${view} missing, hidden, disabled, or missing its index macro"
        return
    fi
    # Use a fixed count search in the app namespace. Scope it to the selected
    # index so data from a different macro member cannot satisfy completion.
    body=$(form_urlencode_pairs search \
        "search index IN \`${macro}\` index=${index} sourcetype=\"cisco:${product}:*\" | stats count" \
        earliest_time "-4h" latest_time "now" exec_mode oneshot output_mode json) || return 1
    count=$(splunk_curl_post "${SK}" "${body}" \
        "${SPLUNK_URI%/}/servicesNS/nobody/${app}/search/jobs" 2>/dev/null |
        python3 -c '
import json, sys
data = json.load(sys.stdin)
if any(m.get("type") in ("ERROR", "FATAL") for m in data.get("messages", [])):
    sys.exit(1)
print(data["results"][0]["count"])
' 2>/dev/null || echo 0)
    if [[ "${count}" =~ ^[0-9]+$ && "${count}" -gt 0 ]]; then
        pass "Dashboard ${view} macro resolves to recent data in ${index}"
    else
        completion_issue "Dashboard ${view} count failed or returned no recent events in ${index}"
    fi
}

check_product() {
    local app="$1" macro="$2" index="$3" product="$4" app_present=false def version
    if rest_check_app "${SK}" "${SPLUNK_URI}" "${app}"; then
        version=$(rest_get_app_version "${SK}" "${SPLUNK_URI}" "${app}" 2>/dev/null || echo "unknown")
        pass "Installed app present: ${app} (${version})"
        app_present=true
    else
        fail "App missing: ${app}"
    fi
    if platform_check_index "${SK}" "${SPLUNK_URI}" "${index}"; then
        pass "Index ${index} exists"
    else
        completion_issue "Index ${index} not found"
    fi
    if ! ${app_present}; then
        warn "Skipping macro and data checks because ${app} is missing"
        return 0
    fi
    def=$(rest_get_conf_value "${SK}" "${SPLUNK_URI}" "${app}" "macros" "${macro}" "definition")
    if [[ "${def}" =~ (^|[,(])[[:space:]]*\"?${index}\"?[[:space:]]*([,)]|$) ]]; then
        pass "Macro ${macro} includes ${index} (${def})"
    elif [[ -n "${def}" ]]; then
        completion_issue "Macro ${macro} does not include selected index ${index} (${def})"
    else
        completion_issue "Macro ${macro} not found"
    fi
    check_dashboard "${app}" "${macro}" "${index}" "${product}"
}

if [[ -n "${SK}" ]]; then
    want_esa && check_product "Splunk_TA_cisco-esa" "Cisco_ESA_Index" "${ESA_INDEX}" esa
    want_wsa && check_product "Splunk_TA_cisco-wsa" "Cisco_WSA_Index" "${WSA_INDEX}" wsa
fi

log ""
log "=== Validation Summary ==="
log "  PASS: ${PASS} | WARN: ${WARN} | FAIL: ${FAIL}"
[[ "${FAIL}" -eq 0 ]]
