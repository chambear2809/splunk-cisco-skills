"""Execute the readiness doctor's own source-pack searches on isolated Enterprise."""

import json
import re
import runpy

from tests.local_splunk import LAB, ROOT, enterprise

DOCTOR = ROOT / "skills/splunk-data-source-readiness-doctor"
FIXTURES = ROOT / "tests/fixtures/local_splunk"


def source_plan():
    doctor = runpy.run_path(str(DOCTOR / "scripts/doctor.py"))
    packs = doctor["load_source_packs"](DOCTOR / "source_packs.json")["packs"]
    plan = {}
    for pack in packs:
        name = pack["id"]
        source = {"name": name, "expected_indexes": ["main"]}
        doctor["apply_source_pack_defaults"](source, pack)
        # Isolate packs sharing a sourcetype (e.g. CloudTrail and Firehose).
        base = doctor["source_base_search"](source) + f' host="{name}"'
        searches = doctor["pack_searches_for_source"](source, base)
        types = doctor["source_sourcetypes"](source)
        sources = doctor["source_sources"](source) or [name]
        declared = pack["match"].get("source_sourcetype_pairs", [])
        paired_types = {p["sourcetype"] for p in declared}
        pairs = declared + [
            {"sourcetype": typ, "source": sources[0]}
            for typ in types
            if typ not in paired_types
        ]
        assert set(types) == {pair["sourcetype"] for pair in pairs}
        assert set(sources) == {pair["source"] for pair in pairs}
        assert searches and all(
            s["spl"].startswith('search index="main" ') for s in searches
        )
        plan[name] = {"pairs": pairs, "searches": searches}
    return plan


def source_config(plan):
    types = sorted({p["sourcetype"] for pack in plan.values() for p in pack["pairs"]})
    assert all(re.fullmatch(r"[A-Za-z0-9_:/-]+", t) for t in types)
    # Synthetic JSON field extraction only, with no installed vendor parser.
    props = "".join(
        f"[{t}]\nKV_MODE = json\nDATETIME_CONFIG = CURRENT\nSHOULD_LINEMERGE = false\n"
        for t in types
    )
    # The built-in source::WinEventLog... stanza sets KV_MODE=none and
    # outranks sourcetype defaults. This lab sends JSON, not Windows wire data.
    props += "[source::WinEventLog:Security]\nKV_MODE = json\n"
    yield "source_lab/default/props.conf", props.encode()
    yield "source_lab/default/app.conf", b"[launcher]\nversion = 1.0.0\n"
    yield "source_lab/metadata/default.meta", b"[]\nexport = system\n"


def test_source_plan_covers_catalog():
    plan = source_plan()
    assert len(plan) >= 59
    assert sum(len(p["searches"]) for p in plan.values()) >= 65
    assert len(dict(source_config(plan))) == 3


def test_live_source_pack_searches():
    plan = source_plan()
    files = [
        ("sources.json", json.dumps(plan).encode()),
        ("sources.py", (FIXTURES / "sources.py").read_bytes()),
    ]
    with enterprise(source_config(plan), files) as execute:
        result = execute("python3", f"{LAB}/sources.py", timeout=1200, check=False)
        assert result.returncode == 0, (result.stdout, result.stderr)
        evidence = json.loads(result.stdout)
        expected = {s["id"] for p in plan.values() for s in p["searches"]}
        assert set(evidence) == expected
        for name, pack in plan.items():
            for spec in pack["searches"]:
                # The GitHub alerts query deliberately limits itself to three types.
                expected_count = (
                    3
                    if spec["id"] == "pack-github_audit-github-alert-coverage"
                    else len(pack["pairs"])
                )
                assert evidence[spec["id"]] == expected_count, (
                    name,
                    spec["id"],
                    evidence[spec["id"]],
                )
        print(
            f"{len(plan)} packs, {len(evidence)} searches, {sum(len(p['pairs']) for p in plan.values())} events"
        )
