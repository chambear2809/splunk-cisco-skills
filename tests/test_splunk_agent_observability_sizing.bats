#!/usr/bin/env bats
# Tests for the Splunk Agent Observability sizing shell entrypoints.

setup() {
    TEST_DIR="$(cd "$(dirname "$BATS_TEST_FILENAME")" && pwd)"
    PROJECT_ROOT="$(cd "${TEST_DIR}/.." && pwd)"
    TMP_ROOT="$(mktemp -d)"
    SIZE="${PROJECT_ROOT}/skills/splunk-agent-observability-sizing/scripts/size.sh"
    SETUP="${PROJECT_ROOT}/skills/splunk-agent-observability-sizing/scripts/setup.sh"
    VALIDATE="${PROJECT_ROOT}/skills/splunk-agent-observability-sizing/scripts/validate.sh"
}

teardown() {
    rm -rf "${TMP_ROOT}"
}

@test "size.sh --help exits zero and shows usage" {
    run bash "${SIZE}" --help
    [ "$status" -eq 0 ]
    [[ "$output" =~ "Splunk Agent Observability Sizing" ]]
    [[ "$output" =~ "--preset" ]]
    [[ "$output" =~ "--clickhouse-cloud" ]]
}

@test "setup.sh with no args prints help and exits zero" {
    run bash "${SETUP}"
    [ "$status" -eq 0 ]
    [[ "$output" =~ "Splunk Agent Observability Sizing" ]]
}

@test "validate.sh --help exits zero and shows usage" {
    run bash "${VALIDATE}" --help
    [ "$status" -eq 0 ]
    [[ "$output" =~ "Offline Validation" ]]
}

@test "validate.sh passes offline checks" {
    run bash "${VALIDATE}"
    [ "$status" -eq 0 ]
    [[ "$output" =~ "offline validation passed" ]]
}

@test "size.sh rejects unknown option" {
    run bash "${SIZE}" --bogus
    [ "$status" -ne 0 ]
    [[ "$output" =~ "Unknown option: --bogus" ]]
}

@test "size.sh dry-run writes no files" {
    output_dir="${TMP_ROOT}/rendered"
    run bash "${SIZE}" --preset prod --output-dir "${output_dir}" --dry-run --json
    [ "$status" -eq 0 ]
    [ ! -e "${output_dir}" ]
    [[ "$output" =~ '"preset": "prod"' ]]
}

@test "size.sh render writes report, json, and pre-populated html" {
    output_dir="${TMP_ROOT}/rendered"
    run bash "${SIZE}" --preset prod --agent-control --replicas runners=4 \
        --output-dir "${output_dir}"
    [ "$status" -eq 0 ]
    [ -f "${output_dir}/sizing-report.md" ]
    [ -f "${output_dir}/sizing.json" ]
    [ -f "${output_dir}/sizing-calculator.html" ]
    grep -q "window.__SAO_INITIAL_STATE__" "${output_dir}/sizing-calculator.html"
}

@test "size.sh --no-html skips sizing-calculator.html" {
    output_dir="${TMP_ROOT}/nohtml"
    run bash "${SIZE}" --preset min --no-html --output-dir "${output_dir}"
    [ "$status" -eq 0 ]
    [ -f "${output_dir}/sizing-report.md" ]
    [ -f "${output_dir}/sizing.json" ]
    [ ! -e "${output_dir}/sizing-calculator.html" ]
}
