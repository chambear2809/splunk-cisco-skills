"""Execute a GitHub candidate TA collector in a network-isolated Docker container."""

from __future__ import annotations

import json
import hashlib
import os
import subprocess
import uuid

import pytest

from tests.local_splunk import IMAGE, ROOT, bundle, local_docker

ARCHIVE = (
    ROOT
    / "splunk-ta/_unpacked/addon-review-2026-12-18/6254/cache/splunk-add-on-for-github_402.spl"
)
DRIVER = ROOT / "tests/fixtures/local_splunk/collector_driver.py"


@pytest.mark.skipif(
    os.environ.get("SPLUNK_LOCAL_ARCHIVE_TEST") != "1"
    or os.environ.get("SPLUNK_LOCAL_COLLECTOR_TEST") != "1",
    reason="requires explicit collector and archive opt-in",
)
def test_github_collector_pagination_and_checkpoint_in_isolated_container() -> None:
    if not ARCHIVE.is_file():
        pytest.fail(
            "SPLUNK_LOCAL_ARCHIVE_TEST=1 but candidate GitHub archive is unavailable"
        )
    inventory = json.loads(
        (ROOT / "docs/splunkbase-addon-archive-inventory-2026-12-18.json").read_text()
    )
    record = next(
        item for item in inventory["packages"] if item["splunkbase_id"] == "6254"
    )
    assert record["listing_version"] == "4.0.2" and not ARCHIVE.is_symlink()
    content = ARCHIVE.read_bytes()
    digest = hashlib.sha256(content).hexdigest()
    assert digest == record["sha256"] == record["publisher_sha256"]
    docker = local_docker()
    name = "ta-collector-github-" + uuid.uuid4().hex
    subprocess.run(
        [
            *docker,
            "create",
            "--name",
            name,
            "--network=none",
            "--user",
            "splunk",
            "--pull=never",
            "--platform=linux/amd64",
            "--memory=1g",
            "--cpus=2",
            "--cap-drop=ALL",
            "--security-opt=no-new-privileges",
            "--no-healthcheck",
            "--entrypoint",
            "/bin/sleep",
            IMAGE,
            "300",
        ],
        check=True,
        capture_output=True,
    )
    try:
        subprocess.run([*docker, "start", name], check=True, capture_output=True)
        subprocess.run(
            [
                *docker,
                "exec",
                "-i",
                name,
                "tar",
                "-xf",
                "-",
                "-C",
                "/tmp",
            ],
            input=bundle(
                [("github.spl", content), ("collector_driver.py", DRIVER.read_bytes())]
            ),
            check=True,
            capture_output=True,
        )
        result = subprocess.run(
            [
                *docker,
                "exec",
                "--user",
                "splunk",
                name,
                "python3",
                "/tmp/collector_driver.py",
            ],
            check=False,
            capture_output=True,
            timeout=120,
        )
        assert result.returncode == 0, (result.stdout + result.stderr).decode(
            errors="replace"
        )
        report = json.loads(result.stdout)
        assert report["events"] == 2
        assert report["checkpoint"] == {"last_count": 1, "last_after": "cursor-retry"}
        assert report["resume_after"] == "cursor-retry"
        assert report["authorization"] == "Bearer synthetic"
    finally:
        subprocess.run([*docker, "rm", "-fv", name], capture_output=True, check=False)
