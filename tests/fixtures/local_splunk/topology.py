"""Runs only inside the disposable local topology."""

import json
import os
import pty
import select
import subprocess
import time
from pathlib import Path
import sys
import urllib.error
import urllib.parse

from apps import get
from lab import configure, post, CREDENTIALS, LAB


def run(action, *args):
    if action == "configure":
        config = json.load(sys.stdin)
        configure()
        password = next(
            line.split("=", 1)[1]
            for line in CREDENTIALS.read_text().splitlines()
            if line.startswith("SPLUNK_PASS=")
        )
        (LAB / "admin.secret").write_text(password)
        for name, content in config["files"].items():
            path = Path("/opt/splunk/etc") / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(
                content.replace("$IDXC_SECRET", config["shared"]).replace(
                    "$SHC_SECRET", config["shared"]
                )
            )
        return True
    if action == "ready":
        try:
            return get("services/server/info")[0]["content"]["version"] == "10.6.2.5"
        except OSError:
            return False
    if action == "ingest":
        post(
            "receivers/simple?index=lab_repl&sourcetype=qa_replication&source=qa",
            f"fixture={args[0]}\n",
        )
        return True
    if action == "peers":
        info = get("services/cluster/manager/info")[0]["content"]
        return (
            info.get("service_ready_flag")
            and info.get("indexing_ready_flag")
            and sorted(
                e["content"]["label"]
                for e in get("services/cluster/manager/peers")
                if e["content"]["status"] == "Up"
            )
        )
    if action == "count":
        query = f'search index=lab_repl sourcetype=qa_replication source=qa "{args[0]}" | stats count'
        data = json.loads(
            post(
                "search/jobs",
                urllib.parse.urlencode(
                    dict(search=query, exec_mode="oneshot", output_mode="json")
                ),
            )
        )
        return int(data["results"][0]["count"])
    if action == "roll":
        post("data/indexes/lab_repl/roll-hot-buckets", "output_mode=json")
        return True
    if action == "copies":
        buckets = get("services/cluster/manager/buckets")
        return [
            sorted(
                p["server_name"]
                for p in e["content"]["peers"].values()
                if p["status"] == "Complete" and p["search_state"] == "Searchable"
            )
            for e in buckets
            if e["content"]["index"] == "lab_repl" and not e["content"]["standalone"]
        ]
    if action == "clients":
        return [
            e["content"].get("clientName")
            for e in get("services/deployment/server/clients")
        ]
    if action == "delivered":
        return any(
            e["name"] == "qa_payload" and e["content"].get("version") == "1.0.0"
            for e in get("services/apps/local")
        )
    if action == "bootstrap":
        cli = "/opt/splunk/bin/splunk"
        # The CLI reads its password from a controlling terminal.
        pid, fd = pty.fork()
        if pid == 0:
            os.execv(cli, [cli, "login"])
        pending = b""
        deadline = time.monotonic() + 60
        try:
            while time.monotonic() < deadline:
                if not select.select([fd], [], [], 1)[0]:
                    continue
                try:
                    chunk = os.read(fd, 4096)
                except OSError:
                    break
                if not chunk:
                    break
                pending = (pending + chunk)[-1024:]
                if pending.lower().rstrip().endswith(b"username:"):
                    os.write(fd, b"admin\n")
                    pending = b""
                elif pending.lower().rstrip().endswith(b"password:"):
                    os.write(fd, (LAB / "admin.secret").read_bytes() + b"\n")
                    pending = b""
            else:
                os.kill(pid, 9)
        finally:
            os.close(fd)
            status = os.waitpid(pid, 0)[1]
        if status:
            raise RuntimeError("Local CLI login did not complete")
        result = subprocess.run(
            [cli, "bootstrap", "shcluster-captain", "-servers_list", args[0]],
            capture_output=True,
            timeout=120,
        )
        return result.returncode
    if action == "members":
        try:
            info = get("services/shcluster/captain/info")[0]["content"]
            if not info.get("service_ready_flag") or not info.get("initialized_flag"):
                return []
            return sorted(
                e["content"]["label"]
                for e in get("services/shcluster/captain/members")
                if e["content"]["status"] == "Up"
            )
        except urllib.error.HTTPError as error:
            if error.code not in (404, 503):
                raise
            return []
    raise ValueError(action)


if __name__ == "__main__":
    print(json.dumps(run(*sys.argv[1:])))
