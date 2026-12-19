"""Disposable Splunk nodes with no LAN, host gateway, port publishing or volumes shared."""

from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
import json
import os
import secrets
import subprocess
import time
import uuid

import pytest

from tests.local_splunk import IMAGE, LAB, ROOT, bundle, local_docker

FIXTURES = ROOT / "tests/fixtures/local_splunk"


def eventually(probe, timeout=240):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        result = probe()
        if result:
            return result
        time.sleep(4)
    raise AssertionError(f"{probe.__name__} did not converge within {timeout}s")


@contextmanager
def topology(nodes):
    """Stage only rendered config and lab helpers. Send all secrets via stdin."""
    if os.environ.get("SPLUNK_LOCAL_TOPOLOGY_TEST") != "1":
        pytest.skip(
            "Requires a local isolated Docker bridge and multiple Enterprise nodes"
        )
    docker = local_docker()
    prefix = "splunk-qa-" + uuid.uuid4().hex[:12]
    shared = secrets.token_hex(24)

    def command(*args, data=None, timeout=300, check=True):
        return subprocess.run(
            [*docker, *args],
            input=data,
            capture_output=True,
            check=check,
            timeout=timeout,
        )

    def execute(node, *args, **kwargs):
        return command("exec", "-i", prefix + "-" + node, *args, **kwargs)

    def probe(node, action, *args):
        result = execute(
            node,
            "python3",
            LAB + "/topology.py",
            action,
            *args,
            timeout=200,
            check=False,
        )
        if result.returncode:
            raise RuntimeError(f"{node} {action}: {result.stderr.decode()[-400:]}")
        return json.loads(result.stdout)

    def start(node):
        command(
            "run",
            "--rm",
            "-d",
            "--name",
            prefix + "-" + node,
            "--hostname",
            node,
            "--pull=never",
            "--platform=linux/amd64",
            "--network",
            prefix,
            "--network-alias",
            node,
            "--user=splunk",
            "--tmpfs",
            "/tmp:rw,nosuid,nodev,mode=1777,size=512m",
            "--no-healthcheck",
            "--memory=3g",
            "--cpus=3",
            "--env",
            "SPLUNK_GENERAL_TERMS=--accept-sgt-current-at-splunk-com",
            "--entrypoint",
            "/bin/sleep",
            IMAGE,
            "1800",
        )
        execute(node, "mkdir", "-m", "700", LAB)
        execute(
            node,
            "tar",
            "-xf",
            "-",
            "-C",
            LAB,
            data=bundle(
                (name, (FIXTURES / name).read_bytes())
                for name in ("lab.py", "apps.py", "topology.py")
            ),
        )
        execute(node, "cp", "-a", "/opt/splunk-etc/.", "/opt/splunk/etc/")
        execute(
            node,
            "python3",
            LAB + "/topology.py",
            "configure",
            data=json.dumps(
                {"shared": shared, "node": node, "files": nodes[node]}
            ).encode(),
        )
        execute(
            node,
            "/opt/splunk/bin/splunk",
            "start",
            "--accept-license",
            "--answer-yes",
            "--no-prompt",
            timeout=420,
        )
        eventually(lambda: probe(node, "ready"))

    command(
        "network",
        "create",
        "--internal",
        "--driver",
        "bridge",
        "--opt",
        "com.docker.network.bridge.gateway_mode_ipv4=isolated",
        prefix,
    )
    try:
        info = json.loads(command("network", "inspect", prefix).stdout)[0]
        assert (
            info["Internal"]
            and info["Options"]["com.docker.network.bridge.gateway_mode_ipv4"]
            == "isolated"
        )
        with ThreadPoolExecutor(max_workers=len(nodes)) as pool:
            list(pool.map(start, nodes))
        yield probe, execute
    finally:
        command("rm", "-fv", *(prefix + "-" + node for node in nodes), check=False)
        command("network", "rm", prefix)
