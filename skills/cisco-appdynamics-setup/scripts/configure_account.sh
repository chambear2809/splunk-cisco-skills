#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "${SCRIPT_DIR}/../../shared/lib/credential_helpers.sh"

APP_NAME="Splunk_TA_AppDynamics"
SETUP_SCRIPT="${SCRIPT_DIR}/setup.sh"

ACCT_NAME=""
CONTROLLER_URL=""
CONTROLLER_ACCOUNT=""
CLIENT_NAME=""
CLIENT_SECRET=""
CREATE_INPUTS=""
INDEX="appdynamics"
SET_VERIFY_SSL=""

usage() {
    cat <<EOF
Configure an AppDynamics controller connection via Splunk REST API.

Usage: $(basename "$0") [OPTIONS]

Required:
  --name NAME                Controller connection name
  --controller-url URL       AppDynamics controller URL
  --client-name NAME         AppDynamics API client name
  --client-secret-file FILE  Read client secret from FILE

Optional:
  --controller-account NAME  Override the controller account name (3.3.1)
  --create-inputs TYPE       Immediately create inputs: recommended, all,
                             status, database, hardware, snapshots, security,
                             events, audit, licenses, custom
  --index INDEX              Target index for created inputs (default: appdynamics)
  --no-verify-ssl            Disable TLS verification on the AppDynamics
                             controller connection (sets verify_ssl=False in
                             splunk_ta_appdynamics_settings.conf [additional_parameters]).
                             Use this for self-hosted controllers with
                             self-signed certificates.
  --verify-ssl               Re-enable TLS verification on the controller
                             connection.

Splunk credentials are read from the project-root credentials file
(falls back to ~/.splunk/credentials) automatically.
Set SPLUNK_URI for remote Splunk (default: https://localhost:8089).
EOF
    exit "${1:-0}"
}

while [[ $# -gt 0 ]]; do
    case "$1" in
        --name) require_arg "$1" $# || exit 1; ACCT_NAME="$2"; shift 2 ;;
        --controller-url) require_arg "$1" $# || exit 1; CONTROLLER_URL="$2"; shift 2 ;;
        --controller-account) require_arg "$1" $# || exit 1; CONTROLLER_ACCOUNT="$2"; shift 2 ;;
        --client-name) require_arg "$1" $# || exit 1; CLIENT_NAME="$2"; shift 2 ;;
        --client-secret) require_arg "$1" $# || exit 1; reject_secret_arg "$1" "--client-secret-file" || exit 1 ;;
        --client-secret-file) require_arg "$1" $# || exit 1; CLIENT_SECRET=$(read_secret_file "$2"); shift 2 ;;
        --create-inputs) require_arg "$1" $# || exit 1; CREATE_INPUTS="$2"; shift 2 ;;
        --index) require_arg "$1" $# || exit 1; INDEX="$2"; shift 2 ;;
        --no-verify-ssl) SET_VERIFY_SSL="False"; shift ;;
        --verify-ssl) SET_VERIFY_SSL="True"; shift ;;
        --help) usage ;;
        *) echo "ERROR: Unknown option: $1" >&2; usage 1 ;;
    esac
done

if [[ -z "${ACCT_NAME}" || -z "${CONTROLLER_URL}" || -z "${CLIENT_NAME}" || -z "${CLIENT_SECRET}" ]]; then
    log "ERROR: --name, --controller-url, --client-name, and --client-secret-file are required"
    exit 1
fi

load_splunk_credentials || { log "ERROR: Splunk credentials are required."; exit 1; }

SK=$(get_session_key "${SPLUNK_URI}") || { log "ERROR: Could not authenticate to Splunk."; exit 1; }

log "Authenticated to Splunk REST API."

if [[ -n "${SET_VERIFY_SSL}" ]]; then
    if rest_set_verify_ssl "${SK}" "${SPLUNK_URI}" "${APP_NAME}" \
        "splunk_ta_appdynamics_settings" "additional_parameters" "${SET_VERIFY_SSL}" "verify_ssl"; then
        log "Set verify_ssl=${SET_VERIFY_SSL} in splunk_ta_appdynamics_settings.conf."
    else
        log "ERROR: Failed to set verify_ssl in splunk_ta_appdynamics_settings.conf."
        exit 1
    fi
fi

local_endpoint="${SPLUNK_URI}/servicesNS/nobody/${APP_NAME}/Splunk_TA_AppDynamics_account"
log "Creating AppDynamics controller connection '${ACCT_NAME}'..."

account_fields=(
    appd_controller_url "${CONTROLLER_URL}"
    appd_client_name "${CLIENT_NAME}"
    appd_client_secret "${CLIENT_SECRET}"
    authentication "oauth"
)
# Omit an unspecified override on updates to preserve the existing setting.
if [[ -n "${CONTROLLER_ACCOUNT}" ]]; then
    account_fields+=(appd_account_name "${CONTROLLER_ACCOUNT}")
fi
create_body=$(form_urlencode_pairs name "${ACCT_NAME}" "${account_fields[@]}") || exit 1
update_body=$(form_urlencode_pairs "${account_fields[@]}") || exit 1

http_code=$(rest_create_or_update_account "${SK}" "${local_endpoint}" "${ACCT_NAME}" "${create_body}" "${update_body}") || exit 1
log "  SUCCESS: AppDynamics controller connection '${ACCT_NAME}' configured (HTTP ${http_code})"

if [[ -n "${CREATE_INPUTS}" ]]; then
    log "Creating '${CREATE_INPUTS}' inputs for controller connection '${ACCT_NAME}'..."
    bash "${SETUP_SCRIPT}" --enable-inputs --account "${ACCT_NAME}" --index "${INDEX}" --input-type "${CREATE_INPUTS}"
fi

log "Controller connection configuration complete."
