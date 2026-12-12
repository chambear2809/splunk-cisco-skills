#!/usr/bin/env bash
set -euo pipefail
usage() { echo "Usage: smoke_offline.sh --project DIR --package FILE --image LOCAL_SPLUNK_IMAGE"; }
project="" package="" image=""
while (($#)); do
    case "$1" in
        -h|--help) usage; exit 0 ;;
        --project) project="${2:?missing project directory}"; shift 2 ;;
        --package) package="${2:?missing package}"; shift 2 ;;
        --image) image="${2:?missing local image}"; shift 2 ;;
        *) usage >&2; exit 2 ;;
    esac
done
[[ -n "$project" && -f "$package" && -n "$image" && "$image" != -* ]] || { usage >&2; exit 2; }
script_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
work="$(mktemp -d)"
trap 'rm -rf -- "$work"' EXIT
cp -- "$package" "$work/release.tgz"
# Verify the bytes we actually send. The image receives only the archive via stdin.
python3 "$script_dir/validation.py" verify --project "$project" --package "$work/release.tgz" > "$work/identity.json"
app="$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["app_id"])' "$work/identity.json")"
starter="$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["starter"])' "$project/project.json")"
case "$starter" in
    parsing|dashboard) ;;
    *) echo "This offline check covers the parsing and Dashboard Studio fixtures. Use the qualification guide for $starter." >&2; exit 2 ;;
esac
arch="$(docker image inspect --format '{{.Architecture}}' "$image")"
docker run -i --rm --pull never --network none --platform "linux/$arch" --user splunk \
    --entrypoint /bin/bash "$image" -c '
    set -euo pipefail
    cd /opt/splunk
    cp -a /opt/splunk-etc/. etc/
    tar -xzf - -C etc/apps
    app="$1"
    if [[ "$2" == parsing ]]; then
        bin/splunk btool props list sample:events --app="$app" --debug > /tmp/props
        bin/splunk btool transforms list sample_fields --app="$app" --debug > /tmp/transforms
        grep -F "/etc/apps/$app/" /tmp/props | grep -F "REPORT-sample = sample_fields"
        grep -F "/etc/apps/$app/" /tmp/transforms | grep -F "FORMAT = level::\$1 message::\$2"
    else
        query=$(python3 -c "import json,sys,xml.etree.ElementTree as E; root=E.parse(sys.argv[1]).getroot(); assert root.get(\"version\")==\"2\"; print(json.loads(root.findtext(\"definition\"))[\"dataSources\"][\"ds_events\"][\"options\"][\"query\"])" "etc/apps/$app/default/data/ui/views/dashboard.xml")
        expected="| makeresults | eval status=\"starter\" | table status"
        [[ "$query" == "$expected" ]] || { echo "Use runtime qualification for a customized dashboard." >&2; exit 1; }
        bin/splunk cmd splunkd search --id=studio --search="$query | where status=\"starter\""
        python3 -c "import csv; row=next(csv.DictReader(open(\"var/run/splunk/dispatch/studio/status.csv\"))); assert row[\"done\"]==\"1\" and row[\"resultcount\"]==\"1\" and not row[\"error\"], \"Expected one matching row\""
        echo "Dashboard panel search returned one row with status=starter."
    fi
    head -2 etc/splunk.version
    ' smoke "$app" "$starter" < "$work/release.tgz"
echo "Offline $starter fixture passed. Deployment qualification is recorded separately."
