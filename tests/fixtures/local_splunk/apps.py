"""Read back identities and XML view registrations via the local management API."""

import base64
import json
import ssl
import urllib.request
from lab import LAB, CREDENTIALS


def get(path):
    password = next(
        line.split("=", 1)[1]
        for line in CREDENTIALS.read_text().splitlines()
        if line.startswith("SPLUNK_PASS=")
    )
    auth = base64.b64encode(f"admin:{password}".encode()).decode()
    request = urllib.request.Request(
        "https://127.0.0.1:8089/" + path + "?output_mode=json&count=0",
        headers={"Authorization": "Basic " + auth},
    )
    with urllib.request.urlopen(
        request, context=ssl._create_unverified_context(), timeout=120
    ) as response:
        return json.load(response)["entry"]


def main():
    expected = json.loads((LAB / "apps.json").read_text())
    assert expected
    apps = {e["name"]: e["content"].get("version") for e in get("services/apps/local")}
    views = {
        (e["acl"]["app"], e["name"])
        for e in get("servicesNS/-/-/data/ui/views")
        if e["content"].get("eai:data")
    }
    errors = []
    for root, item in expected.items():
        if apps.get(root) != item["version"]:
            errors.append((root, "expected", item["version"], "found", apps.get(root)))
        for view in item["views"]:
            if (root, view) not in views:
                errors.append((root, view))
    print(
        len(expected),
        "app identities,",
        len({p["skill"] for p in expected.values()}),
        "owners,",
        sum(len(p["views"]) for p in expected.values()),
        "views,",
        len(errors),
        "mismatches",
    )
    if errors:
        print(json.dumps(errors))
        raise SystemExit(1)


if __name__ == "__main__":
    main()
