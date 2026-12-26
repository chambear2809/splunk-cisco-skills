"""Isolated, opt-in Enterprise lab shared by local integration tests."""

from contextlib import contextmanager
import io
import os
from pathlib import Path
import subprocess
import tarfile
import time
import uuid

import pytest

ROOT = Path(__file__).resolve().parents[1]
IMAGE = "splunk/splunk@sha256:7a74b769f3c2c740bc2ab9a712612770cf96df3288598cae514e9497420d498c"
VERSION = "10.9.0.3"
LAB = "/tmp/ta-lab"


def bundle(files):
    output = io.BytesIO()
    with tarfile.open(fileobj=output, mode="w") as archive:
        for name, data in files:
            member = tarfile.TarInfo(name)
            member.size = len(data)
            archive.addfile(member, io.BytesIO(data))
    return output.getvalue()


def local_docker():
    if os.getenv("SPLUNK_LOCAL_DOCKER_TEST") != "1":
        pytest.skip(
            "Set SPLUNK_LOCAL_DOCKER_TEST=1 for isolated Enterprise integration"
        )
    if os.getenv("SPLUNK_LOCAL_ACCEPT_TERMS") != "1":
        pytest.fail(
            "Review the Splunk license and General Terms before setting SPLUNK_LOCAL_ACCEPT_TERMS=1"
        )
    endpoint = (
        os.getenv("DOCKER_HOST")
        or subprocess.check_output(
            ["docker", "context", "inspect", "--format", "{{.Endpoints.docker.Host}}"],
            text=True,
        ).strip()
    )
    if not endpoint.startswith("unix:///"):
        pytest.fail("This test requires a local Docker Unix socket")
    docker = ["docker", "--host", endpoint]
    image_version = subprocess.check_output(
        [*docker, "image", "inspect", IMAGE, "--format", "{{.Config.Labels.version}}"],
        text=True,
    ).strip()
    assert image_version == VERSION
    return docker


@contextmanager
def enterprise(app_files=(), extra_files=()):
    docker = local_docker()
    name = "ta-lab-" + uuid.uuid4().hex
    apps = bundle(app_files)
    files = [
        *extra_files,
        ("lab.py", (ROOT / "tests/fixtures/local_splunk/lab.py").read_bytes()),
    ]

    def execute(*args, data=None, check=True, timeout=360):
        return subprocess.run(
            [*docker, "exec", "-i", name, *args],
            input=data,
            capture_output=True,
            timeout=timeout,
            check=check,
        )

    try:
        subprocess.run(
            [
                *docker,
                "run",
                "-d",
                "--rm",
                "--name",
                name,
                "--pull=never",
                "--platform=linux/amd64",
                "--network=none",
                "--user=splunk",
                "--tmpfs",
                "/tmp:rw,nosuid,nodev,mode=1777,size=512m",
                "--no-healthcheck",
                "--memory=6g",
                "--cpus=4",
                "--env",
                "SPLUNK_GENERAL_TERMS=--accept-sgt-current-at-splunk-com",
                "--entrypoint",
                "/bin/sleep",
                IMAGE,
                "1800",
            ],
            check=True,
            capture_output=True,
            timeout=60,
        )
        execute("mkdir", "-m", "700", LAB)
        execute("tar", "-xf", "-", "-C", LAB, data=bundle(files))
        execute("cp", "-a", "/opt/splunk-etc/.", "/opt/splunk/etc/")
        execute("tar", "-xf", "-", "-C", "/opt/splunk/etc/apps", data=apps)
        execute("python3", f"{LAB}/lab.py", "configure")
        execute(
            "/opt/splunk/bin/splunk",
            "start",
            "--accept-license",
            "--answer-yes",
            "--no-prompt",
        )
        deadline = time.monotonic() + 180
        while time.monotonic() < deadline:
            status = execute(
                "curl",
                "-ks",
                "--max-time",
                "5",
                "-o",
                "/dev/null",
                "-w",
                "%{http_code}",
                "https://127.0.0.1:8089/services/server/info",
                check=False,
            )
            if status.stdout == b"401":
                break
            time.sleep(2)
        else:
            pytest.fail("Local Splunk management API did not become ready")
        yield execute
    finally:
        subprocess.run(
            [*docker, "rm", "-fv", name], capture_output=True, timeout=60, check=False
        )
