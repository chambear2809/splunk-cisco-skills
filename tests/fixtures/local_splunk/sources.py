"""Run only inside the network-isolated lab. Use the actual rendered SPL."""

import json
import time
import urllib.parse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

from lab import LAB, post

# Exercise grouping fields without claiming a vendor schema or CIM normalization.
FIELDS = """
eventName aws_account_id user src action class_name class_uid category_name
category_uid activity_name activity_id AwsAccountId ResourceId ProductArn
interface_id src_port dest_port protocol dvc dest SignatureID event_simpleName
FileName reason org state severity app events.type verb objectRef.resource
user.username appDisplayName OperationName Workload Operation ClientIP status
eventType actor.alternateId rule threatid signature urlcategory threatname
src_endpoint.ip dst_endpoint.ip actor.user.name device.uid
""".split()


def send(event):
    host, source, typ = event
    params = urllib.parse.urlencode(
        dict(index="main", host=host, source=source, sourcetype=typ)
    )
    data = dict.fromkeys(FIELDS, "fixture")
    data.update(
        EventType="IntrusionEvent", EventCode=4624, EventID=4624, Channel="Security"
    )
    post("receivers/simple?" + params, json.dumps(data) + "\n")


def search(spl):
    body = urllib.parse.urlencode(
        dict(search=spl, exec_mode="oneshot", output_mode="json", count=0)
    )
    result = json.loads(post("search/jobs", body))
    if any(m["type"] in ("ERROR", "FATAL") for m in result.get("messages", [])):
        raise RuntimeError(result["messages"])
    return result["results"]


def main():
    plan = json.loads((LAB / "sources.json").read_text())
    events = [
        (name, p["source"], p["sourcetype"])
        for name, pack in plan.items()
        for p in pack["pairs"]
    ]
    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(send, events))
    deadline = time.monotonic() + 150
    while True:
        rows = search(
            "search index=main earliest=-30m | stats count by host source sourcetype"
        )
        found = Counter(
            {(r["host"], r["source"], r["sourcetype"]): int(r["count"]) for r in rows}
        )
        if found == Counter(events):
            break
        if time.monotonic() > deadline:
            raise RuntimeError(
                f"Missing {Counter(events) - found}, extra {found - Counter(events)}"
            )
        time.sleep(2)
    counts = {}
    for name, pack in plan.items():
        for spec in pack["searches"]:
            rows = search(spec["spl"])
            counts[spec["id"]] = sum(int(row.get("count", 1)) for row in rows)
    print(json.dumps(counts))
    empty = [key for key, count in counts.items() if count <= 0]
    if empty:
        raise RuntimeError(f"No matching events for {empty}")


if __name__ == "__main__":
    main()
