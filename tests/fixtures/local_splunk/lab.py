"""Runs inside the disposable test container. Uses only its local Splunk server."""

import base64
import datetime
import json
import os
import secrets
import ssl
import subprocess
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

LAB = Path("/tmp/ta-lab")
CREDENTIALS = LAB / "credentials"
LOCAL = Path("/opt/splunk/etc/system/local")
EVENTS = {
    "esa": ("email", "cisco:esa:authentication"),
    "wsa": ("netproxy", "cisco:wsa:squid"),
}


def private_tmpfs_file(name, content):
    # Refuse to put temporary authentication material on the writable layer.
    mounts = [
        line.split() for line in Path("/proc/self/mounts").read_text().splitlines()
    ]
    if (
        not any(row[1:3] == ["/tmp", "tmpfs"] for row in mounts)
        or LAB.is_mount()
        or LAB.is_symlink()
    ):
        raise RuntimeError("Lab credentials require a private tmpfs")
    fd = os.open(
        LAB / name, os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW, 0o600
    )
    try:
        data = content.encode()
        if os.write(fd, data) != len(data):
            raise OSError("Incomplete temporary credential file")
    finally:
        os.close(fd)


def configure(*, topology=False):
    os.umask(0o077)
    password = secrets.token_hex(24) + "Aa1!"
    digest = subprocess.run(
        ["/opt/splunk/bin/openssl", "passwd", "-6", "-stdin"],
        input=password + "\n",
        text=True,
        capture_output=True,
        check=True,
        env={"LD_LIBRARY_PATH": "/opt/splunk/lib"},
        timeout=15,
    ).stdout.strip()
    if not digest.startswith("$6$") or "\n" in digest:
        raise RuntimeError("Invalid local password hash")
    (LOCAL / "user-seed.conf").write_text(
        f"[user_info]\nUSERNAME = admin\nHASHED_PASSWORD = {digest}\n"
    )
    if topology:
        private_tmpfs_file("admin.secret", password)
    private_tmpfs_file(
        "credentials",
        "SPLUNK_HOST=127.0.0.1\nSPLUNK_URI=https://127.0.0.1:8089\n"
        f"SPLUNK_USER=admin\nSPLUNK_PASS={password}\n"
        "SPLUNK_VERIFY_SSL=false\nSPLUNK_PLATFORM=enterprise\n",
    )
    (LOCAL / "web.conf").write_text("[settings]\nstartwebserver = 0\n")
    (LOCAL / "indexes.conf").write_text(
        "".join(
            f"[{index}]\nhomePath = $SPLUNK_DB/{index}/db\n"
            f"coldPath = $SPLUNK_DB/{index}/colddb\n"
            f"thawedPath = $SPLUNK_DB/{index}/thaweddb\n"
            for index, _ in EVENTS.values()
        )
    )


def post(endpoint, payload):
    password = next(
        line.split("=", 1)[1]
        for line in CREDENTIALS.read_text().splitlines()
        if line.startswith("SPLUNK_PASS=")
    )
    authorization = base64.b64encode(f"admin:{password}".encode()).decode()
    request = urllib.request.Request(
        "https://127.0.0.1:8089/services/" + endpoint,
        data=payload.encode(),
        headers={"Authorization": "Basic " + authorization},
    )
    # The new server uses a self-signed certificate on an isolated loopback.
    with urllib.request.urlopen(
        request, context=ssl._create_unverified_context(), timeout=60
    ) as response:
        return response.read()


def ingest(product):
    index, sourcetype = EVENTS[product]
    params = urllib.parse.urlencode(
        dict(index=index, sourcetype=sourcetype, host="ta-lab", source="ta-local-test")
    )
    marker = secrets.token_hex(12)
    stamp = datetime.datetime.now(datetime.timezone.utc).isoformat()
    post("receivers/simple?" + params, f"{stamp} product={product} marker={marker}\n")
    query = (
        f'search index={index} sourcetype="{sourcetype}" host=ta-lab '
        f'source="ta-local-test" earliest=-10m "{marker}" | stats count'
    )
    body = urllib.parse.urlencode(
        dict(exec_mode="oneshot", output_mode="json", search=query)
    )
    deadline = time.monotonic() + 120
    while time.monotonic() < deadline:
        result = json.loads(post("search/jobs", body))
        if any(m["type"] in ("ERROR", "FATAL") for m in result.get("messages", [])):
            raise RuntimeError("Synthetic event search failed")
        if result.get("results") and result["results"][0]["count"] == "1":
            return
        time.sleep(2)
    raise RuntimeError(f"Did not recover exactly one {product} test event")


if __name__ == "__main__":
    if sys.argv[1] == "configure":
        configure()
    else:
        ingest(sys.argv[1])
