"""Real distributed checks against independently started Enterprise instances."""

import subprocess
import sys

from tests.local_splunk import ROOT
from tests.local_splunk_topology import topology, eventually


def indexer_nodes(output):
    subprocess.run(
        [
            sys.executable,
            str(ROOT / "skills/splunk-indexer-cluster-setup/scripts/render_assets.py"),
            "--output-dir",
            str(output),
            "--cluster-label",
            "lab",
            "--cluster-manager-uri",
            "https://manager:8089",
            "--manager-hosts",
            "manager",
            "--peer-hosts",
            "idx1,idx2",
            "--replication-factor",
            "2",
            "--search-factor",
            "2",
        ],
        capture_output=True,
        check=True,
    )
    nodes = {}
    for name, role in (
        ("manager", "manager/manager"),
        ("idx1", "peer-idx1"),
        ("idx2", "peer-idx2"),
    ):
        conf = (output / "cluster" / role / "server.conf").read_text()
        assert "pass4SymmKey = $IDXC_SECRET" in conf
        nodes[name] = {
            "system/local/server.conf": conf.replace(
                "[general]", f"[general]\nserverName = {name}"
            )
        }
        if name == "manager":
            nodes[name]["manager-apps/qa_index/local/indexes.conf"] = """[lab_repl]
homePath = $SPLUNK_DB/lab_repl/db
coldPath = $SPLUNK_DB/lab_repl/colddb
thawedPath = $SPLUNK_DB/lab_repl/thaweddb
repFactor = auto
"""
    return nodes


def test_live_indexer_replication(tmp_path):
    with topology(indexer_nodes(tmp_path)) as (probe, _):
        eventually(lambda: probe("manager", "peers") == ["idx1", "idx2"])
        marker = "qa_replication_10265"
        assert probe("idx1", "ingest", marker)
        eventually(lambda: probe("idx1", "count", marker) == 1)
        assert probe("idx1", "roll")
        eventually(lambda: probe("manager", "copies") == [["idx1", "idx2"]])


def shc_nodes(output):
    members = ["sh1", "sh2", "sh3"]
    subprocess.run(
        [
            sys.executable,
            str(
                ROOT
                / "skills/splunk-search-head-cluster-setup/scripts/render_assets.py"
            ),
            "--output-dir",
            str(output),
            "--deployer-host",
            "deployer",
            "--member-hosts",
            ",".join(members),
            "--shc-label",
            "lab",
        ],
        capture_output=True,
        check=True,
    )
    nodes = {}
    for name in ["deployer", *members]:
        role = "deployer" if name == "deployer" else "member-" + name
        conf = (output / "shc" / role / "server.conf").read_text()
        if name in members:
            # Node-specific settings normally supplied by interactive init.
            conf = conf.replace(
                "[shclustering]", f"[shclustering]\nmgmt_uri = https://{name}:8089"
            )
            conf += "\n[replication_port://9887]\ndisabled = false\n"
        nodes[name] = {
            "system/local/server.conf": f"[general]\nserverName = {name}\n" + conf
        }
    return nodes


def test_live_search_head_cluster(tmp_path):
    with topology(shc_nodes(tmp_path)) as (probe, execute):
        assert (
            probe(
                "sh1", "bootstrap", "https://sh1:8089,https://sh2:8089,https://sh3:8089"
            )
            == 0
        )
        captain = eventually(
            lambda: next(
                (
                    node
                    for node in ("sh1", "sh2", "sh3")
                    if probe(node, "members") == ["sh1", "sh2", "sh3"]
                ),
                None,
            ),
            timeout=420,
        )
        validate_live(
            execute, captain, "splunk-search-head-cluster-setup", "--shc-uri", tmp_path
        )


def deployment_nodes(output):
    subprocess.run(
        [
            sys.executable,
            str(
                ROOT / "skills/splunk-deployment-server-setup/scripts/render_assets.py"
            ),
            "--output-dir",
            str(output),
            "--ds-host",
            "deploy",
            "--ds-uri",
            "https://deploy:8089",
            "--phone-home-interval",
            "10",
        ],
        capture_output=True,
        check=True,
    )
    agents = output.parent / "agents"
    subprocess.run(
        [
            sys.executable,
            str(ROOT / "skills/splunk-agent-management-setup/scripts/render_assets.py"),
            "--output-dir",
            str(agents),
            "--agent-manager-uri",
            "deploy:8089",
            "--client-name",
            "qa-client",
            "--deployment-app-name",
            "qa_payload",
            "--phone-home-interval",
            "10",
        ],
        capture_output=True,
        check=True,
    )
    files = agents / "agent-management"
    app = "deployment-apps/qa_payload/local/app.conf"
    return {
        "deploy": {
            "system/local/serverclass.conf": (files / "serverclass.conf").read_text(),
            app: (files / app).read_text() + "\n[launcher]\nversion = 1.0.0\n",
        },
        "client": {
            "system/local/deploymentclient.conf": (
                files / "deploymentclient.conf"
            ).read_text()
        },
    }


def validate_live(execute, node, skill, flag, output):
    from tests.local_splunk import bundle, LAB

    validator = f"skills/{skill}/scripts/validate.sh"
    files = [(validator, (ROOT / validator).read_bytes())]
    for path in (ROOT / "skills/shared/lib").iterdir():
        if path.suffix in (".sh", ".py") and path.is_file() and not path.is_symlink():
            files.append((path.relative_to(ROOT).as_posix(), path.read_bytes()))
    for path in output.rglob("*"):
        if path.is_file():
            files.append(
                ("rendered/" + path.relative_to(output).as_posix(), path.read_bytes())
            )
    execute(node, "tar", "-xf", "-", "-C", LAB, data=bundle(files))
    result = execute(
        node,
        "env",
        "-i",
        "PATH=/usr/bin:/bin",
        f"HOME={LAB}",
        "SPLUNK_VERIFY_SSL=false",
        "bash",
        f"{LAB}/{validator}",
        "--live",
        "--output-dir",
        f"{LAB}/rendered",
        flag,
        "https://127.0.0.1:8089",
        "--admin-password-file",
        f"{LAB}/admin.secret",
        "--summary",
        check=False,
    )
    assert (
        result.returncode == 0
        and b"errors=0" in result.stdout
        and b"endpoint reachable" in result.stdout
    ), (result.stdout, result.stderr)


def test_live_deployment_client(tmp_path):
    output = tmp_path / "deploy-render"
    with topology(deployment_nodes(output)) as (probe, execute):
        eventually(lambda: probe("deploy", "clients") == ["qa-client"])
        eventually(lambda: probe("client", "delivered"))
        validate_live(
            execute, "deploy", "splunk-deployment-server-setup", "--ds-uri", output
        )


def test_failed_live_requests_do_not_report_success(tmp_path):
    for name, render in (
        ("deployment-server", deployment_nodes),
        ("search-head-cluster", shc_nodes),
    ):
        output = tmp_path / name
        render(output)
        for flag in ("--summary", "--json"):
            result = subprocess.run(
                [
                    "bash",
                    str(ROOT / f"skills/splunk-{name}-setup/scripts/validate.sh"),
                    "--output-dir",
                    str(output),
                    "--live",
                    flag,
                ],
                capture_output=True,
            )
            assert result.returncode != 0
            assert b"FAIL: --live requires" in result.stderr
