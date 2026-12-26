"""Run the Enterprise ledger's validator interfaces in the pinned image."""

import json
import os
from pathlib import Path
import subprocess

import pytest

from tests.local_splunk import IMAGE, LAB, ROOT, enterprise, local_docker

LEDGER = ROOT / "skills/shared/references/splunk_enterprise_10_9_validation_ledger.json"


def validators():
    commands = {}
    for workflow in json.loads(LEDGER.read_text())["workflows"]:
        if workflow["enterprise_compatibility"] == "not-applicable":
            continue
        skill = workflow["skill"]
        script = f"skills/{skill}/scripts/validate.sh"
        assert workflow["validation_entrypoint"] == f"bash {script}"
        assert (ROOT / script).is_file()
        commands[skill] = script
    return commands


def test_all_enterprise_entrypoints():
    assert len(validators()) >= 113


def repository_files():
    # Exclude ignored credentials, downloads, rendered outputs and bytecode.
    tracked = subprocess.check_output(["git", "ls-files", "-z", "skills"], cwd=ROOT)
    for name in tracked.decode().split("\0"):
        path = ROOT / name
        if (
            path.suffix in {".sh", ".py", ".json", ".yaml", ".md", ".example"}
            and path.is_file()
            and not path.is_symlink()
        ):
            yield name, path.read_bytes()
    yield "validators.json", json.dumps(validators()).encode()
    yield (
        "interfaces.py",
        (Path(__file__).parent / "fixtures/local_splunk/interfaces.py").read_bytes(),
    )


def test_live_image_validator_interfaces():
    with enterprise(extra_files=repository_files()) as execute:
        result = execute("python3", f"{LAB}/interfaces.py", timeout=1000, check=False)
        print(result.stdout.decode())
        assert result.returncode == 0, result.stderr


@pytest.mark.parametrize("starter", ["parsing", "dashboard", "spl2", "ucc"])
def test_live_app_starters(tmp_path, starter):
    # This smoke script starts its own isolated container from the host.
    if os.getenv("SPLUNK_LOCAL_AUTHOR_TEST") != "1":
        pytest.skip("Requires local Splunk AppInspect and UCC authoring tools")
    docker = local_docker()
    env = os.environ.copy()
    env.pop("DOCKER_CONTEXT", None)
    env["DOCKER_HOST"] = docker[-1]
    scripts = ROOT / "skills/splunk-app-development/scripts"
    project = tmp_path / starter
    app = "TA_lab_" + starter

    def run(script, *args):
        subprocess.run(
            ["bash", str(scripts / script), "--project", str(project), *args],
            env=env,
            check=True,
            timeout=240,
        )

    run("setup.sh", "--phase", "init", "--starter", starter, "--app-id", app)
    run("setup.sh", "--phase", "build")
    package = project / "dist" / f"{app}-0.1.0.tgz"
    subprocess.run(
        [
            "bash",
            str(scripts / "validate.sh"),
            "inspect",
            "--project",
            str(project),
            "--package",
            str(package),
        ],
        env=env,
        check=True,
        timeout=420,
    )
    run("smoke_offline.sh", "--package", str(package), "--image", IMAGE)
