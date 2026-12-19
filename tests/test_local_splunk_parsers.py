"""Run parser TA completion scripts against real REST, tstats and dashboard SPL."""

from concurrent.futures import ThreadPoolExecutor
import os

import pytest

from tests.local_splunk import LAB, enterprise
from tests.test_local_splunk_entrypoints import repository_files
from tests.test_local_splunk_packages import app_files

# Products use the latest listing archives selected by ``app_files``.
PRODUCTS = {
    "3186": ("apache", "apache:access"),
    "3258": ("nginx", "nginx:plus:access"),
    "3185": ("iis", "ms:iis:default"),
    "2911": ("tomcat", "tomcat:access:log"),
    "3135": ("haproxy", "haproxy:http"),
    "2965": ("squid", "squid:access"),
    "2758": ("bluecoat", "bluecoat"),
    "2966": ("forcepoint", "websense"),
    "2680": ("f5", "f5:bigip:syslog"),
    "2770": ("citrix", "citrix:netscaler"),
    "5478": ("checkpoint", "cp_log"),
    "2934": ("infoblox", "infoblox:dns"),
}


def parser_files():
    expected = {}
    selection = set(PRODUCTS) | {"1620", "1621"}
    yield from app_files(expected, selection, include_cim=True)
    assert {item["id"] for item in expected.values()} == selection
    yield "Splunk_TA_cisco-asa/local/app.conf", b"[ui]\nis_visible = true\n"
    yield from cim_config()


def cim_config():
    yield "Splunk_SA_CIM/metadata/local.meta", b"[]\nexport = system\n"
    models = PIVOTS
    yield (
        "Splunk_SA_CIM/local/macros.conf",
        "".join(
            f"[cim_{model}_indexes]\ndefinition = index=main\niseval = 0\n"
            for model in models
        ).encode(),
    )
    yield (
        "Splunk_SA_CIM/local/datamodels.conf",
        "".join(f"[{model}]\nacceleration = false\n" for model in models).encode(),
    )


def test_live_parser_validators():
    if os.getenv("SPLUNK_LOCAL_ARCHIVE_TEST") != "1":
        pytest.skip("Requires reviewed local package archives")
    with enterprise(parser_files(), repository_files()) as execute:
        execute(
            "python3",
            f"{LAB}/skills/cisco-asa-ta-setup/scripts/render_assets.py",
            "--phase",
            "render",
            "--index",
            "main",
        )
        types = ["cisco:asa", *(s for _, s in PRODUCTS.values())]
        execute(
            "python3",
            "-",
            *types,
            data=b"""
import sys, urllib.parse
sys.path.insert(0, '/tmp/ta-lab')
from lab import post
for typ in sys.argv[1:]:
    params = urllib.parse.urlencode(dict(index='main', sourcetype=typ, source='parser-test', host='lab'))
    post('receivers/simple?' + params, 'message_id=302013 action=allowed src=192.0.2.1 dest=192.0.2.2\\n')
""",
        )

        def run(skill, *flags):
            return execute(
                "env",
                "-i",
                "PATH=/usr/bin:/bin",
                f"HOME={LAB}",
                "bash",
                f"{LAB}/skills/{skill}/scripts/validate.sh",
                "--index",
                "main",
                "--completion",
                *flags,
                timeout=900,
                check=False,
            )

        with ThreadPoolExecutor(max_workers=2) as pool:
            asa = pool.submit(run, "cisco-asa-ta-setup", "--live")
            web = pool.submit(
                run,
                "splunk-syslog-web-proxy-ta-setup",
                "--syslog-index",
                "main",
                "--windows-index",
                "main",
                "--products",
                ",".join(k for k, _ in PRODUCTS.values()),
            )
            for result in (web.result(), asa.result()):
                print(result.stdout.decode(), result.stderr.decode())
                assert result.returncode == 0
            for product, _ in PRODUCTS.values():
                assert (
                    f"{product} events found in main: 1".encode() in web.result().stdout
                )


# Each tag set corresponds to one ASA dashboard pivot root. Keep this separate
# from the validator run so synthetic tagging cannot mask a missing parser.
PIVOTS = {
    "Alerts": ("Alerts", "alert"),
    "Authentication": ("Authentication", "authentication"),
    "Certificates": ("All_Certificates", "certificate"),
    "Change": ("All_Changes", "change"),
    "Intrusion_Detection": ("IDS_Attacks", "ids attack"),
    "Network_Sessions": ("All_Sessions", "network session"),
    "Network_Traffic": ("All_Traffic", "network communicate"),
}


def cim_files():
    yield from app_files({}, {"1621"}, include_cim=True)
    yield from cim_config()
    events = []
    tags = []
    for name, (_, names) in PIVOTS.items():
        events.append(f"[lab_{name}]\nsearch = sourcetype=cisco:asa source={name}\n")
        tags.append(f"[eventtype=lab_{name}]\n")
        tags.extend(f"{tag} = enabled\n" for tag in names.split())
    yield "Splunk_SA_CIM/local/eventtypes.conf", "".join(events).encode()
    yield "Splunk_SA_CIM/local/tags.conf", "".join(tags).encode()


def test_live_cim_pivots():
    if os.getenv("SPLUNK_LOCAL_ARCHIVE_TEST") != "1":
        pytest.skip("Requires reviewed CIM archive")
    from tests.local_splunk import ROOT

    helper = (ROOT / "tests/fixtures/local_splunk/sources.py").read_bytes()
    with enterprise(cim_files(), [("sources.py", helper)]) as execute:
        result = execute(
            "python3",
            "-",
            *(f"{name}:{dataset}" for name, (dataset, _) in PIVOTS.items()),
            data=b"""
import sys, time
sys.path.insert(0, '/tmp/ta-lab')
from sources import send, search
models = [pair.split(':') for pair in sys.argv[1:]]
for model, _ in models:
    send(('cim-lab', model, 'cisco:asa'))
for _ in range(30):
    if int(search('search index=main host=cim-lab | stats count')[0]['count']) == len(models):
        break
    time.sleep(2)
else:
    raise RuntimeError('CIM events missing')
for model, dataset in models:
    rows = search(f'| pivot {model} {dataset} count({dataset}) AS total FILTER sourcetype in ("cisco:asa", "cisco:ftd") ROWSUMMARY 0 COLSUMMARY 0 SHOWOTHER 1')
    assert len(rows)==1 and int(rows[0]['total'])==1, (model,rows)
""",
            check=False,
        )
        assert result.returncode == 0, result.stderr
