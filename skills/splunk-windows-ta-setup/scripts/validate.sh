#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
if [[ "${1:-}" == "-h" || "${1:-}" == "--help" ]]; then
    cat <<'EOF'
Usage: bash skills/splunk-windows-ta-setup/scripts/validate.sh [--event-index IDX] [--perfmon-index IDX]
       [--event-channels CSV] [--perfmon-objects CSV]

Validates Splunk_TA_windows installation, indexes, and WinEventLog/Perfmon data
using configured Splunk credentials.
Pass --completion to treat every readiness warning as a failure.
By default only Security is required. Select the channels and Perfmon objects
that were enabled in the forwarder overlay to avoid requiring unselected inputs.
Channels: Security,System,Application,Defender,PowerShell,TaskScheduler,DNS.
Perfmon objects: CPU,Memory,LogicalDisk,PhysicalDisk,Network,System.
EOF
    exit 0
fi
source "${SCRIPT_DIR}/../../shared/lib/credential_helpers.sh"

APP_NAME="Splunk_TA_windows"
EVENT_INDEX="wineventlog"
PERFMON_INDEX="perfmon"
COMPLETION=false
EVENT_CHANNELS="Security"
PERFMON_OBJECTS=""
while [[ $# -gt 0 ]]; do
    case "$1" in
        --event-index) require_arg "$1" $# || exit 1; EVENT_INDEX="$2"; shift 2 ;;
        --perfmon-index) require_arg "$1" $# || exit 1; PERFMON_INDEX="$2"; shift 2 ;;
        --completion|--strict) COMPLETION=true; shift ;;
        --event-channels) require_arg "$1" $# || exit 1; EVENT_CHANNELS="$2"; shift 2 ;;
        --perfmon-objects) require_arg "$1" $# || exit 1; PERFMON_OBJECTS="$2"; shift 2 ;;
        *) echo "ERROR: Unknown option: $1" >&2; exit 1 ;;
    esac
done
validate_splunk_index_name "${EVENT_INDEX}" || exit 1
validate_splunk_index_name "${PERFMON_INDEX}" || exit 1

# Normalize CSV selections before any REST checks. Empty/whitespace selections
# are intentional for Perfmon-only validation and must not trigger an unset
# array expansion under `set -u`.
selected_channels=()
if [[ -n "${EVENT_CHANNELS//[[:space:]]/}" ]]; then
    IFS=',' read -r -a raw_channels <<< "${EVENT_CHANNELS}"
    for channel in "${raw_channels[@]}"; do
        channel="${channel//[[:space:]]/}"
        [[ -n "${channel}" ]] && selected_channels+=("${channel}")
    done
fi
selected_perfmon=()
if [[ -n "${PERFMON_OBJECTS//[[:space:]]/}" ]]; then
    IFS=',' read -r -a raw_perfmon <<< "${PERFMON_OBJECTS}"
    for object in "${raw_perfmon[@]}"; do
        object="${object//[[:space:]]/}"
        [[ -n "${object}" ]] && selected_perfmon+=("${object}")
    done
fi

PASS=0
WARN=0
FAIL=0
pass() { log "  PASS: $*"; PASS=$((PASS + 1)); }
warn() { if [[ "${COMPLETION}" == "true" ]]; then fail "$*"; else log "  WARN: $*"; WARN=$((WARN + 1)); fi; }
fail() { log "  FAIL: $*"; FAIL=$((FAIL + 1)); }

log "=== Splunk Add-on for Microsoft Windows Validation ==="
if [[ "${COMPLETION}" == "true" && ${#selected_channels[@]} -eq 0 && ${#selected_perfmon[@]} -eq 0 ]]; then
    fail "No event channels or Perfmon objects selected for strict validation"
fi
check_current_skill_role_for_validation "${COMPLETION}" || fail "Deployment role is unsupported for this skill"

if ! load_splunk_credentials; then
    fail "Could not load Splunk credentials"
else
    SK=$(get_session_key "${SPLUNK_URI}") || { fail "Could not authenticate to Splunk REST API"; SK=""; }
fi

if [[ -n "${SK:-}" ]]; then
    index_present=false
    app_present=false
    if rest_check_app "${SK}" "${SPLUNK_URI}" "${APP_NAME}"; then
        version=$(rest_get_app_version "${SK}" "${SPLUNK_URI}" "${APP_NAME}" 2>/dev/null || echo "unknown")
        pass "Add-on installed: ${APP_NAME} (${version})"
        app_present=true
    else
        fail "Add-on missing: ${APP_NAME}"
    fi

    if [[ "${COMPLETION}" == "true" && "${app_present}" == "true" ]]; then
        enabled_inputs=$(rest_count_live_inputs "${SK}" "${SPLUNK_URI}" "${APP_NAME}" "0" 2>/dev/null || echo 0)
        if [[ "${enabled_inputs}" =~ ^[0-9]+$ && "${enabled_inputs}" -gt 0 ]]; then
            pass "Enabled app inputs: ${enabled_inputs}"
        else
            fail "No enabled inputs owned by ${APP_NAME}"
        fi
    fi

    if ((${#selected_channels[@]} > 0)); then
        if platform_check_index "${SK}" "${SPLUNK_URI}" "${EVENT_INDEX}"; then
            pass "Index ${EVENT_INDEX} exists"
            index_present=true
        else
            warn "Index ${EVENT_INDEX} not found"
        fi
    fi
    if ${index_present}; then
        view_ok=$(splunk_curl "${SK}" \
            "${SPLUNK_URI}/servicesNS/nobody/${APP_NAME}/data/ui/views/microsoft_windows_dashboard?output_mode=json" 2>/dev/null \
            | python3 -c 'import json,sys; d=json.load(sys.stdin); ok=False
for e in d.get("entry",[]):
    c=e.get("content",{}); disabled=c.get("disabled","0") if isinstance(c,dict) else "0"
    if e.get("name")=="microsoft_windows_dashboard" and str(disabled).lower() not in ("1","true"): ok=True
print("true" if ok else "false")' 2>/dev/null || echo false)
        if [[ "${view_ok}" == "true" ]]; then
            pass "Microsoft Windows Monitoring Dashboard is accessible"
        else
            warn "Microsoft Windows Monitoring Dashboard is missing, disabled, or inaccessible"
        fi
        dashboard_sourcetypes=''
        for channel in "${selected_channels[@]}"; do
            case "${channel}" in
                Security) channel_sourcetypes='"WinEventLog:Security","XmlWinEventLog:Security"' ;;
                System) channel_sourcetypes='"WinEventLog:System","XmlWinEventLog:System"' ;;
                Application) channel_sourcetypes='"WinEventLog:Application","XmlWinEventLog:Application"' ;;
                Defender) channel_sourcetypes='"WinEventLog:Microsoft-Windows-Windows Defender/Operational","XmlWinEventLog:Microsoft-Windows-Windows Defender/Operational"' ;;
                PowerShell) channel_sourcetypes='"WinEventLog:Microsoft-Windows-PowerShell/Operational","XmlWinEventLog:Microsoft-Windows-PowerShell/Operational"' ;;
                TaskScheduler) channel_sourcetypes='"WinEventLog:Microsoft-Windows-TaskScheduler/Operational","XmlWinEventLog:Microsoft-Windows-TaskScheduler/Operational"' ;;
                DNS) channel_sourcetypes='"MSAD:NT6:DNS"' ;;
                *) channel_sourcetypes='' ;;
            esac
            [[ -n "${channel_sourcetypes}" ]] && dashboard_sourcetypes+="${dashboard_sourcetypes:+,}${channel_sourcetypes}"
        done
        dashboard_count=$(rest_oneshot_search "${SK}" "${SPLUNK_URI}" \
            "| tstats count where index=${EVENT_INDEX} earliest=-4h sourcetype IN (${dashboard_sourcetypes})" "count")
        if [[ "${dashboard_count}" =~ ^[0-9]+$ && "${dashboard_count}" -gt 0 ]]; then
            pass "Dashboard's event-count search has recent data in ${EVENT_INDEX}: ${dashboard_count}"
        else
            warn "Dashboard's event-count search returned no recent data in ${EVENT_INDEX}"
        fi
        check_event_channel() {
            local channel="$1" sourcetypes event_count
            case "${channel}" in
                Security) sourcetypes='"WinEventLog:Security","XmlWinEventLog:Security"' ;;
                System) sourcetypes='"WinEventLog:System","XmlWinEventLog:System"' ;;
                Application) sourcetypes='"WinEventLog:Application","XmlWinEventLog:Application"' ;;
                Defender) sourcetypes='"WinEventLog:Microsoft-Windows-Windows Defender/Operational","XmlWinEventLog:Microsoft-Windows-Windows Defender/Operational"' ;;
                PowerShell) sourcetypes='"WinEventLog:Microsoft-Windows-PowerShell/Operational","XmlWinEventLog:Microsoft-Windows-PowerShell/Operational"' ;;
                TaskScheduler) sourcetypes='"WinEventLog:Microsoft-Windows-TaskScheduler/Operational","XmlWinEventLog:Microsoft-Windows-TaskScheduler/Operational"' ;;
                DNS) sourcetypes='"MSAD:NT6:DNS"' ;;
                *) fail "Unsupported event channel '${channel}'"; return ;;
            esac
            event_count=$(rest_oneshot_search "${SK}" "${SPLUNK_URI}" \
                "| tstats count where index=${EVENT_INDEX} earliest=-24h sourcetype IN (${sourcetypes})" "count")
            if [[ "${event_count}" =~ ^[0-9]+$ && "${event_count}" -gt 0 ]]; then
                pass "WinEventLog:${channel} events in ${EVENT_INDEX}: ${event_count}"
            else
                warn "No WinEventLog:${channel} events found in ${EVENT_INDEX}"
            fi
        }

        for channel in "${selected_channels[@]}"; do
            check_event_channel "${channel}"
        done
    fi

    if ((${#selected_perfmon[@]} > 0)); then
        perfmon_index_present=false
        if platform_check_index "${SK}" "${SPLUNK_URI}" "${PERFMON_INDEX}"; then
            pass "Index ${PERFMON_INDEX} exists"
            perfmon_index_present=true
        else
            warn "Index ${PERFMON_INDEX} not found"
        fi
        if ${perfmon_index_present}; then
            for object in "${selected_perfmon[@]}"; do
                case "${object}" in
                    CPU|Memory|LogicalDisk|PhysicalDisk|Network|System)
                        perfmon_count=$(rest_oneshot_search "${SK}" "${SPLUNK_URI}" \
                            "| tstats count where index=${PERFMON_INDEX} earliest=-24h sourcetype=\"Perfmon:${object}\"" "count")
                        if [[ "${perfmon_count}" =~ ^[0-9]+$ && "${perfmon_count}" -gt 0 ]]; then
                            pass "Perfmon:${object} events in ${PERFMON_INDEX}: ${perfmon_count}"
                        else
                            warn "No Perfmon:${object} events found in ${PERFMON_INDEX}"
                        fi ;;
                    *) fail "Unsupported Perfmon object '${object}'" ;;
                esac
            done
        fi
    fi
fi

log ""
log "=== Validation Summary ==="
log "  PASS: ${PASS} | WARN: ${WARN} | FAIL: ${FAIL}"
[[ "${FAIL}" -eq 0 ]]
