"""Inject representative events and read back TA extractions in the lab."""

import json
from pathlib import Path
import time
import urllib.parse

from lab import post


EVENTS = {
    "asa": (
        "cisco:asa",
        "<166>Jan 10 12:00:00 fw %ASA-6-302013: Built inbound TCP connection 123 for outside:192.0.2.10/443 to inside:198.51.100.20/8443",
        ["message_id", "log_level"],
        {"message_id": "302013", "log_level": "6"},
    ),
    "apache": (
        "apache:access:combined",
        '192.0.2.10 - - [10/Jan/2026:12:00:00 +0000] "GET /index.html?x=1 HTTP/1.1" 200 123 "-" "CodexLab/1.0"',
        ["client", "status", "http_method", "request"],
        {
            "client": "192.0.2.10",
            "status": "200",
            "http_method": "GET",
            "request": "GET /index.html?x=1 HTTP/1.1",
        },
    ),
    "nginx": (
        "nginx:plus:access",
        '192.0.2.11 - - [10/Jan/2026:12:00:00 +0000] "GET /health HTTP/1.1" 200 42 "-" "CodexLab/1.0" "-" 443 88 "-" api.example.com "on" "-"',
        ["src_ip", "response_code", "request_method", "access_request"],
        {
            "src_ip": "192.0.2.11",
            "response_code": "200",
            "request_method": "GET",
            "access_request": "/health",
        },
    ),
    "squid": (
        "squid:access",
        "1700000000 1 192.0.2.12 TCP_MISS/200 123 GET http://example.com/ - HIER_DIRECT/198.51.100.30 text/html",
        ["src_ip", "status", "http_method", "url"],
        {
            "src_ip": "192.0.2.12",
            "status": "200",
            "http_method": "GET",
            "url": "http://example.com/",
        },
    ),
}


def search(query):
    body = urllib.parse.urlencode(
        {"search": query, "exec_mode": "oneshot", "output_mode": "json"}
    )
    payload = json.loads(post("search/jobs", body))
    if any(m.get("type") in {"ERROR", "FATAL"} for m in payload.get("messages", [])):
        raise RuntimeError(payload.get("messages"))
    return payload.get("results", [])


def check_bfd_search():
    paths = {"/dataservice/device/bfd/" + suffix for suffix in ("summary", "synced/sessions", "history")}
    # Include unrelated traffic from the same generic API source. Counting all
    # custom events or grouping solely by device must fail this check.
    for path in sorted(paths | {"/dataservice/device/other"}):
        event = {"endpoint_path": path, "target_device_id": "192.0.2.15"}
        post(
            "receivers/simple?index=main&sourcetype=cisco%3Asdwan%3Acustom&host=ta-bfd-lab",
            json.dumps(event) + "\n",
        )
    deadline = time.monotonic() + 90
    while time.monotonic() < deadline:
        if search("search index=main host=ta-bfd-lab | stats count") == [{"count": "4"}]:
            break
        time.sleep(2)
    else:
        raise RuntimeError("BFD fixture was not fully indexed")
    rows = search("search " + Path(__file__).with_name("bfd.spl").read_text())
    if len(rows) != 3 or {r.get("endpoint_path") for r in rows} != paths or any(
        r.get("count") != "1" or r.get("target_device_id") != "192.0.2.15" for r in rows
    ):
        raise RuntimeError(f"BFD endpoint search mismatch: {rows}")
    return sorted(paths)


def main():
    for name, (sourcetype, event, _, _) in EVENTS.items():
        params = urllib.parse.urlencode(
            {
                "index": "main",
                "sourcetype": sourcetype,
                "source": f"extraction-{name}",
                "host": "ta-extraction-lab",
            }
        )
        post("receivers/simple?" + params, event + "\n")
    deadline = time.monotonic() + 90
    while time.monotonic() < deadline:
        rows = search(
            "search index=main host=ta-extraction-lab | stats count by source"
        )
        if len(rows) == len(EVENTS) and all(row.get("count") == "1" for row in rows):
            break
        time.sleep(2)
    else:
        raise RuntimeError("TA extraction events were not indexed")
    evidence = {}
    for name, (sourcetype, _, fields, expected) in EVENTS.items():
        rows = search(
            f'search index=main host=ta-extraction-lab source="extraction-{name}" sourcetype="{sourcetype}" | fields {" ".join(fields)}'
        )
        if len(rows) != 1 or any(
            rows[0].get(field) != value for field, value in expected.items()
        ):
            compact = {field: rows[0].get(field) for field in fields} if rows else rows
            raise RuntimeError(f"{name} extraction mismatch: {compact}")
        evidence[name] = {field: rows[0].get(field) for field in fields}
    evidence["bfd"] = check_bfd_search()
    print(json.dumps(evidence, sort_keys=True))


if __name__ == "__main__":
    main()
