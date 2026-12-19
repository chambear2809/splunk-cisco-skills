"""Dispatch only the documented validator help mode, without shell interpolation."""

import json
import subprocess
from concurrent.futures import ThreadPoolExecutor

from lab import LAB


def check(item):
    skill, script = item
    try:
        result = subprocess.run(
            ["bash", script, "--help"],
            cwd=LAB,
            env={"HOME": str(LAB), "PATH": "/usr/bin:/bin"},
            capture_output=True,
            timeout=90,
        )
    except subprocess.TimeoutExpired:
        return skill, "timeout"
    if result.returncode or not (result.stdout + result.stderr).strip():
        return skill, result.returncode
    return skill, None


def smoke(script):
    result = subprocess.run(
        ["bash", str(script)],
        cwd=LAB,
        env={"HOME": str(LAB), "PATH": "/usr/bin:/bin"},
        capture_output=True,
        timeout=420,
    )
    if result.returncode:
        print(
            script.parent.parent.name,
            [
                line[:160]
                for line in result.stderr.decode(errors="replace").splitlines()
                if line.startswith("FAIL:")
            ][:8],
        )
    return result.returncode


if __name__ == "__main__":
    commands = json.loads((LAB / "validators.json").read_text())
    with ThreadPoolExecutor(max_workers=4) as pool:
        failures = {k: v for k, v in pool.map(check, commands.items()) if v is not None}
    print(len(commands), "validator interfaces, failures", json.dumps(failures))
    scripts = [
        (LAB / script).with_name("smoke_offline.sh")
        for skill, script in commands.items()
        if skill != "splunk-app-development"
    ]
    available = [script for script in scripts if script.is_file()]
    with ThreadPoolExecutor(max_workers=3) as pool:
        failed = [
            script.parent.parent.name
            for script, code in zip(available, pool.map(smoke, available))
            if code
        ]
    print(len(available), "offline smoke suites, failures", failed)
    raise SystemExit(int(bool(failures or failed)))
