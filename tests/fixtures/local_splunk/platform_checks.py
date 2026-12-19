"""Bounded platform checks for the disposable local Splunk lab.

The caller runs this file inside the isolated container after ``lab.py
configure`` and Splunk startup.  Credentials are read only from the private
lab file created by ``lab.py``.  Every object created here has a random name
and is removed before the process exits.
"""

from __future__ import annotations

import base64
import json
import secrets
import ssl
import time
import urllib.error
import urllib.parse
import urllib.request
from xml.etree import ElementTree
from pathlib import Path


LAB = Path("/tmp/ta-lab")
CREDENTIALS = LAB / "credentials"
BASE = "https://127.0.0.1:8089"
INDEX = "platform_lab"


def credentials() -> tuple[str, str]:
    values = {}
    for line in CREDENTIALS.read_text(encoding="utf-8").splitlines():
        key, separator, value = line.partition("=")
        if separator:
            values[key] = value
    return values["SPLUNK_USER"], values["SPLUNK_PASS"]


USER, PASSWORD = credentials()
AUTH = base64.b64encode(f"{USER}:{PASSWORD}".encode()).decode()
TLS = ssl._create_unverified_context()


def request(method: str, endpoint: str, fields: dict[str, str] | None = None) -> bytes:
    query = ""
    body = None
    if fields:
        encoded = urllib.parse.urlencode(fields).encode()
        if method == "GET":
            query = "?" + encoded.decode()
        else:
            body = encoded
    url = BASE + endpoint + query
    req = urllib.request.Request(
        url,
        data=body,
        method=method,
        headers={
            "Authorization": "Basic " + AUTH,
            "Content-Type": "application/x-www-form-urlencoded",
        },
    )
    with urllib.request.urlopen(req, context=TLS, timeout=30) as response:
        return response.read()


def json_request(
    method: str, endpoint: str, fields: dict[str, str] | None = None
) -> dict:
    return json.loads(request(method, endpoint, fields).decode())


def wait_kvstore() -> bool:
    deadline = time.monotonic() + 300
    while time.monotonic() < deadline:
        try:
            body = json_request(
                "GET", "/services/kvstore/status", {"output_mode": "json"}
            )
            entry = (body.get("entry") or [{}])[0].get("content", {})
            if all(
                entry.get(section, {}).get("status") == "ready"
                for section in ("current", "cohosted")
            ):
                return True
        except (OSError, ValueError, KeyError):
            pass
        time.sleep(3)
    return False


def main() -> int:
    marker = "codex-platform-" + secrets.token_hex(10)
    suffix = secrets.token_hex(6)
    token_name = "codex_platform_token_" + suffix
    saved_name = "codex_platform_saved_" + suffix
    view_name = "codex_platform_view_" + suffix
    results: dict[str, str] = {}
    failures: list[str] = []

    try:
        server = json_request("GET", "/services/server/info", {"output_mode": "json"})
        version = (server.get("entry") or [{}])[0].get("content", {}).get("version")
        if not version:
            raise RuntimeError("server info did not contain a version")
        results["splunk-admin-doctor"] = (
            f"REST server info reachable, version {version}"
        )

        request(
            "POST", "/services/data/indexes", {"name": INDEX, "output_mode": "json"}
        )
        index = json_request(
            "GET", "/services/data/indexes/" + INDEX, {"output_mode": "json"}
        )
        if index["entry"][0]["name"] != INDEX:
            raise RuntimeError("index readback failed")
        results["splunk-index-lifecycle-smartstore-setup"] = (
            "Local event index created and read back"
        )

        created = json_request(
            "POST",
            "/services/data/inputs/http",
            {
                "name": token_name,
                "index": INDEX,
                "output_mode": "json",
                "indexes": INDEX,
                "sourcetype": "codex:platform",
            },
        )
        hec_token = created["entry"][0]["content"]["token"]
        results["splunk-hec-service-setup"] = "HTTP input token created"

        event = json.dumps(
            {
                "event": {"marker": marker, "source": "codex-platform"},
                "index": INDEX,
                "sourcetype": "codex:platform",
            }
        ).encode()
        hec_request = urllib.request.Request(
            "https://127.0.0.1:8088/services/collector/event",
            data=event,
            method="POST",
            headers={
                "Authorization": "Splunk " + hec_token,
                "Content-Type": "application/json",
            },
        )
        with urllib.request.urlopen(hec_request, context=TLS, timeout=30) as response:
            hec_result = json.loads(response.read().decode())
        if hec_result.get("code") != 0:
            raise RuntimeError("HEC did not accept the synthetic event")

        search = f'search index={INDEX} "{marker}" | stats count'
        for _ in range(30):
            response = json_request(
                "POST",
                "/services/search/jobs",
                {"search": search, "exec_mode": "oneshot", "output_mode": "json"},
            )
            if response.get("results") == [{"count": "1"}]:
                break
            time.sleep(2)
        else:
            raise RuntimeError("synthetic HEC event was not searchable")
        results["splunk-data-source-readiness-doctor"] = (
            "HEC event indexed and searchable"
        )

        request(
            "POST",
            "/servicesNS/nobody/search/saved/searches",
            {
                "name": saved_name,
                "search": search,
                "disabled": "1",
                "output_mode": "json",
            },
        )
        saved = json_request(
            "GET",
            "/servicesNS/nobody/search/saved/searches/"
            + urllib.parse.quote(saved_name, safe=""),
            {"output_mode": "json"},
        )
        record = saved["entry"][0]
        if record["name"] != saved_name or record["content"]["search"] != search:
            raise RuntimeError("saved search readback failed")
        results["splunk-knowledge-objects-setup"] = "saved search created and read back"

        studio_json = json.dumps(
            {
                "visualizations": {
                    "viz": {
                        "type": "splunk.singlevalue",
                        "dataSources": {"primary": "ds"},
                    }
                },
                "dataSources": {
                    "ds": {"type": "ds.search", "options": {"query": search}}
                },
                "layout": {
                    "type": "absolute",
                    "structure": [
                        {
                            "item": "viz",
                            "type": "block",
                            "position": {"x": 0, "y": 0, "w": 300, "h": 200},
                        }
                    ],
                },
            }
        )
        dashboard = (
            '<dashboard version="2.0"><label>Codex platform lab</label><definition><![CDATA['
            + studio_json
            + "]]></definition></dashboard>"
        )
        request(
            "POST",
            "/servicesNS/nobody/search/data/ui/views",
            {"name": view_name, "eai:data": dashboard, "output_mode": "json"},
        )
        view = json_request(
            "GET",
            "/servicesNS/nobody/search/data/ui/views/"
            + urllib.parse.quote(view_name, safe=""),
            {"output_mode": "json"},
        )
        record = view["entry"][0]
        definition = ElementTree.fromstring(record["content"]["eai:data"]).findtext(
            "definition"
        )
        if record["name"] != view_name or json.loads(definition) != json.loads(
            studio_json
        ):
            raise RuntimeError("dashboard readback failed")
        results["splunk-dashboard-studio-setup"] = (
            "Dashboard Studio view created and read back"
        )

        if not wait_kvstore():
            raise RuntimeError("KV Store did not report ready")
        results["splunk-kvstore-admin-setup"] = (
            "Member and cohosted KV Store both ready"
        )
    except (
        OSError,
        ValueError,
        KeyError,
        RuntimeError,
        urllib.error.HTTPError,
    ) as error:
        if isinstance(error, urllib.error.HTTPError):
            results["endpoint"] = urllib.parse.urlparse(error.url).path
        failures.append(type(error).__name__ + ": " + str(error).splitlines()[0][:180])
    finally:
        for endpoint in (
            f"/servicesNS/nobody/search/saved/searches/{urllib.parse.quote(saved_name, safe='')}",
            f"/servicesNS/nobody/search/data/ui/views/{urllib.parse.quote(view_name, safe='')}",
            f"/services/data/inputs/http/{urllib.parse.quote(token_name, safe='')}",
            f"/services/data/indexes/{urllib.parse.quote(INDEX, safe='')}",
        ):
            try:
                request("DELETE", endpoint)
            except (OSError, urllib.error.HTTPError):
                pass
    if failures:
        results["error"] = failures[0]
    print(json.dumps(results, sort_keys=True))
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
