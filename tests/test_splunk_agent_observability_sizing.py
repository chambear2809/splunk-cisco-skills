"""Unit and JS-parity tests for skills/splunk-agent-observability-sizing."""

from __future__ import annotations

from html.parser import HTMLParser
import importlib.util
import json
import math
import shutil
import subprocess
from pathlib import Path
from typing import Any

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
SKILL_DIR = REPO_ROOT / "skills" / "splunk-agent-observability-sizing"
ENGINE_PATH = SKILL_DIR / "scripts" / "size_engine.py"
CALC_HTML_PATH = SKILL_DIR / "assets" / "calculator.html"


def _load_engine():
    spec = importlib.util.spec_from_file_location("sao_size_engine", ENGINE_PATH)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


ENGINE = _load_engine()


def _assert_close_dict(actual: Any, expected: Any, path: str = "") -> None:
    if isinstance(expected, dict):
        assert isinstance(actual, dict), f"{path}: expected dict, got {type(actual)}"
        for k, v in expected.items():
            assert k in actual, f"{path}.{k} missing"
            _assert_close_dict(actual[k], v, f"{path}.{k}")
    elif isinstance(expected, list):
        assert isinstance(actual, list), f"{path}: expected list, got {type(actual)}"
        assert len(actual) == len(expected), f"{path}: len {len(actual)} != {len(expected)}"
        for idx, (a, e) in enumerate(zip(actual, expected)):
            _assert_close_dict(a, e, f"{path}[{idx}]")
    elif isinstance(expected, bool):
        assert actual is expected, f"{path}: {actual!r} != {expected!r}"
    elif isinstance(expected, (int, float)):
        assert math.isclose(float(actual), float(expected), rel_tol=1e-9, abs_tol=1e-9), (
            f"{path}: {actual} != {expected}"
        )
    else:
        assert actual == expected, f"{path}: {actual!r} != {expected!r}"


def test_component_catalog_count():
    assert len(ENGINE.COMPONENTS) == 23


def test_preset_min_matches_documented_baseline():
    res = ENGINE.calc(ENGINE.apply_preset("min"))
    raw = res["raw"]
    tot = res["total"]

    # Core: 17 pods, ~6.3 vCPU, ~23 GiB (with monitoring overhead 1.53 / 6.75)
    assert raw["core"]["pods"] == 17
    assert math.isclose(raw["core"]["cpu"], 6.298, rel_tol=1e-6)
    assert math.isclose(raw["core"]["mem"], 23.0, rel_tol=1e-6)

    # Data: 2 ClickHouse pods x (2+0.5 vCPU, 8+1 GiB) = 5 vCPU, 18 GiB
    assert raw["data"]["pods"] == 2
    assert math.isclose(raw["data"]["cpu"], 5.0)
    assert math.isclose(raw["data"]["mem"], 18.0)
    assert math.isclose(raw["data"]["lcpu"], 12.0)  # 2 * (max(4, 2*4/3) + 2)
    assert math.isclose(raw["data"]["lmem"], 40.0)  # 2 * (max(16, 8*4/3) + 4)

    # Runner: 6 pods, 5.75 vCPU, 15 GiB
    assert raw["runner"]["pods"] == 6
    assert math.isclose(raw["runner"]["cpu"], 5.75)
    assert math.isclose(raw["runner"]["mem"], 15.0)

    # ML: disabled
    assert raw["ml"]["pods"] == 0
    assert tot["gpus"] == 0
    assert tot["pods"] == 25

    # PVCs: keeper 3x5=15, rabbit 3x50=150, ch 2x50=100 => 265 GiB
    assert res["pvcTotal"] == 265
    assert res["warnings"] == []

    # Node floors: core 4, data 2, runner 1, ml 0
    assert res["nodes"]["core"]["nodes"] == 4
    assert res["nodes"]["data"]["nodes"] == 2
    assert res["nodes"]["runner"]["nodes"] == 1
    assert res["nodes"]["ml"]["nodes"] == 0
    assert res["nodes"]["core"]["fits"] is True
    assert res["nodes"]["data"]["fits"] is True
    assert res["nodes"]["runner"]["fits"] is True


def test_preset_prod_clickhouse_and_wizard():
    res = ENGINE.calc(ENGINE.apply_preset("prod"))
    raw = res["raw"]

    # ClickHouse at 6/24 + sidecar 0.5/1 => 6.5/25 per pod; 2 pods => 13/50
    assert raw["data"]["pods"] == 2
    assert math.isclose(raw["data"]["cpu"], 13.0)
    assert math.isclose(raw["data"]["mem"], 50.0)
    # Limit: max(4, 6*4/3)=8 + 2=10; max(16, 24*4/3)=32 + 4=36 => 20 / 72
    assert math.isclose(raw["data"]["lcpu"], 20.0)
    assert math.isclose(raw["data"]["lmem"], 72.0)

    # Wizard: 2 pods, 10 vCPU, 52 GiB, 2 GPUs, limit 52 vCPU / 648 GiB
    assert raw["ml"]["pods"] == 2
    assert raw["ml"]["gpus"] == 2
    assert math.isclose(raw["ml"]["cpu"], 10.0)
    assert math.isclose(raw["ml"]["mem"], 52.0)
    assert math.isclose(raw["ml"]["lmem"], 648.0)
    assert res["nodes"]["ml"]["nodes"] == 2
    assert res["warnings"] == []


def test_preset_scaled():
    res = ENGINE.calc(ENGINE.apply_preset("scaled"))
    assert res["raw"]["ml"]["pods"] == 6
    assert res["total"]["gpus"] == 6
    assert res["nodes"]["ml"]["nodes"] == 6
    assert res["total"]["pods"] > ENGINE.calc(ENGINE.apply_preset("prod"))["total"]["pods"]


def test_toggles_and_warnings():
    st = ENGINE.apply_preset("min")
    st["on"]["monitoring"] = False
    st["on"]["chLocal"] = False
    st["on"]["wizard"] = True  # default 1 pod -> HA warning
    st["on"]["agentControl"] = True
    st["on"]["luna"] = True
    st["on"]["forecast"] = True
    st["on"]["pgLocal"] = True
    st["on"]["redisLocal"] = True
    st["on"]["minio"] = True

    res = ENGINE.calc(st)
    # ClickHouse Cloud removes data pool & keeper
    assert res["raw"]["data"]["pods"] == 0
    assert res["nodes"]["data"]["nodes"] == 0
    assert "keeper" not in res["perWorkload"]
    assert "ch" not in res["perWorkload"]

    # Optional workloads present
    for cid in ("wizard", "agentCtl", "lunaUi", "lunaBe", "forecast", "pgLocal", "redisLoc", "minio"):
        assert cid in res["perWorkload"]

    # PVCs: rabbit 150 + pgLocal (3*10 + 50 = 80) + redisLoc (6*1 = 6) + minio (4*200 = 800) = 1036
    assert res["pvcTotal"] == 1036

    # Monitoring overhead excluded
    st_mon = ENGINE.apply_preset("min")
    st_nomon = ENGINE.apply_preset("min")
    st_nomon["on"]["monitoring"] = False
    diff_cpu = ENGINE.calc(st_mon)["raw"]["core"]["cpu"] - ENGINE.calc(st_nomon)["raw"]["core"]["cpu"]
    diff_mem = ENGINE.calc(st_mon)["raw"]["core"]["mem"] - ENGINE.calc(st_nomon)["raw"]["core"]["mem"]
    assert math.isclose(diff_cpu, 1.53, abs_tol=1e-9)
    assert math.isclose(diff_mem, 6.75, abs_tol=1e-9)

    # Warnings: Wizard 1 pod, Luna Studio dedicated PG/bucket/GPU, in-cluster Redis unsupported
    joined = "\n".join(res["warnings"])
    assert "Wizard has 1 pod" in joined
    assert "Luna Studio requires a separate dedicated PostgreSQL" in joined
    assert "In-cluster Redis is unsupported" in joined


def test_clickhouse_single_replica_warning_and_count():
    st = ENGINE.apply_preset("min")
    st["rep"]["ch"] = 1
    res = ENGINE.calc(st)
    assert res["raw"]["data"]["pods"] == 1
    assert res["pvcTotal"] == 215  # 15 + 150 + 50
    assert any("ClickHouse has 1 replica" in w for w in res["warnings"])


def test_data_pool_enforces_one_clickhouse_pod_per_failure_zone_node():
    # Even on large s16 nodes (16 vCPU / 64 GiB) where 4 small CH pods would fit on 1 node by CPU/mem,
    # 4 ClickHouse pods MUST require 4 data nodes (1 per failure zone).
    st = ENGINE.apply_preset("min")
    st["shapes"]["data"] = "s16"
    st["rep"]["ch"] = 4
    res = ENGINE.calc(st)
    assert res["raw"]["data"]["pods"] == 4
    assert res["nodes"]["data"]["nodes"] == 4
    assert res["nodes"]["data"]["peak"] == 4
    assert res["nodes"]["data"]["fits"] is True


def test_undersized_data_shape_flags_fits_false_and_warns():
    st = ENGINE.apply_preset("prod")
    st["shapes"]["data"] = "s4"  # 4 vCPU / 16 GiB cannot fit 6.5 vCPU / 25 GiB CH pod
    res = ENGINE.calc(st)
    assert res["nodes"]["data"]["fits"] is False
    assert any("Data node shape" in w and "too small" in w for w in res["warnings"])


def test_edge_case_clamping_prevents_nan_infinity_or_negatives():
    st = ENGINE.apply_preset("min")
    st["usable"] = 0  # must clamp to 50, never divide by zero
    st["headroom"] = -50  # must clamp to 0
    st["gpn"] = 0  # must clamp to 1
    st["chCpu"] = -10  # must clamp to 1
    st["chMem"] = 999  # must clamp to 64
    st["rep"]["api"] = 2.6  # must round to 3
    st["rep"]["ch"] = -5  # must clamp to 1
    st["rep"]["runners"] = float("nan")  # fallback to 1

    res = ENGINE.calc(st)
    assert res["state"]["usable"] == 50.0
    assert res["state"]["headroom"] == 0.0
    assert res["state"]["gpn"] == 1
    assert res["state"]["chCpu"] == 1.0
    assert res["state"]["chMem"] == 64.0
    assert res["state"]["rep"]["api"] == 3
    assert res["state"]["rep"]["ch"] == 1
    assert res["state"]["rep"]["runners"] == 1

    for pool_vals in res["raw"].values():
        for v in pool_vals.values():
            assert math.isfinite(float(v))
            assert float(v) >= 0


def test_cli_render_writes_all_three_artifacts(tmp_path: Path):
    out_dir = tmp_path / "rendered"
    rc = ENGINE.main([
        "--preset", "prod",
        "--agent-control",
        "--replicas", "runners=4",
        "--output-dir", str(out_dir),
    ])
    assert rc == 0
    report = out_dir / "sizing-report.md"
    data = out_dir / "sizing.json"
    html = out_dir / "sizing-calculator.html"
    assert report.is_file()
    assert data.is_file()
    assert html.is_file()

    parsed = json.loads(data.read_text(encoding="utf-8"))
    assert parsed["preset"] == "prod"
    assert parsed["customized"] is True
    assert parsed["state"]["on"]["agentControl"] is True
    assert parsed["state"]["rep"]["runners"] == 4

    html_text = html.read_text(encoding="utf-8")
    assert "window.__SAO_INITIAL_STATE__" in html_text
    assert '"agentControl": true' in html_text


def test_cli_dry_run_and_no_html(tmp_path: Path, capsys):
    dry_dir = tmp_path / "dry"
    rc = ENGINE.main(["--preset", "min", "--output-dir", str(dry_dir), "--dry-run", "--json"])
    assert rc == 0
    assert not dry_dir.exists()
    out = json.loads(capsys.readouterr().out)
    assert out["total"]["pods"] == 25

    no_html_dir = tmp_path / "nohtml"
    rc2 = ENGINE.main(["--preset", "min", "--output-dir", str(no_html_dir), "--no-html"])
    assert rc2 == 0
    assert (no_html_dir / "sizing-report.md").is_file()
    assert (no_html_dir / "sizing.json").is_file()
    assert not (no_html_dir / "sizing-calculator.html").exists()


def test_cli_rejects_unknown_component_replica(capsys):
    rc = ENGINE.main(["--replicas", "bogus=3", "--dry-run"])
    assert rc == 1
    assert "Unknown component ID" in capsys.readouterr().err


class _ScriptExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self._in_script = False
        self.scripts: list[str] = []
        self._buf: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag.lower() == "script":
            self._in_script = True
            self._buf = []

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() == "script" and self._in_script:
            self.scripts.append("".join(self._buf))
            self._in_script = False

    def handle_data(self, data: str) -> None:
        if self._in_script:
            self._buf.append(data)


@pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")
def test_js_html_calculator_parity_with_python_engine():
    html = CALC_HTML_PATH.read_text(encoding="utf-8")
    parser = _ScriptExtractor()
    parser.feed(html)
    assert parser.scripts, "Could not locate <script> block in assets/calculator.html"
    js_code = parser.scripts[0]

    scenarios: list[tuple[str, dict[str, Any]]] = [
        ("min", ENGINE.apply_preset("min")),
        ("prod", ENGINE.apply_preset("prod")),
        ("scaled", ENGINE.apply_preset("scaled")),
    ]

    ch1 = ENGINE.apply_preset("min")
    ch1["rep"]["ch"] = 1
    scenarios.append(("ch1_ha_warn", ch1))

    ch4_s16 = ENGINE.apply_preset("min")
    ch4_s16["shapes"]["data"] = "s16"
    ch4_s16["rep"]["ch"] = 4
    ch4_s16["headroom"] = 20
    ch4_s16["usable"] = 80
    scenarios.append(("ch4_s16_headroom", ch4_s16))

    all_on = ENGINE.apply_preset("prod")
    all_on["on"]["monitoring"] = False
    all_on["on"]["agentControl"] = True
    all_on["on"]["luna"] = True
    all_on["on"]["forecast"] = True
    all_on["on"]["pgLocal"] = True
    all_on["on"]["redisLocal"] = True
    all_on["on"]["minio"] = True
    all_on["shapes"]["data"] = "s4"
    all_on["gpn"] = 2
    scenarios.append(("all_toggles_and_warnings", all_on))

    clamped = ENGINE.apply_preset("min")
    clamped["usable"] = 10
    clamped["headroom"] = -5
    clamped["gpn"] = 99
    clamped["chCpu"] = 3.5
    clamped["chMem"] = 12
    clamped["rep"]["api"] = 4.6
    scenarios.append(("clamped_inputs", clamped))

    indivisible_scorers = ENGINE.apply_preset("min")
    indivisible_scorers["shapes"]["runner"] = "s4"
    indivisible_scorers["rep"]["scorers"] = 30
    scenarios.append(("indivisible_scorers_s4", indivisible_scorers))

    harness = (
        "const vm = require('vm');\n"
        "const mod = { exports: {} };\n"
        "vm.runInNewContext("
        + json.dumps(js_code)
        + ", { module: mod, exports: mod.exports, Math, Number, Object, Array, isFinite, isNaN, parseFloat });\n"
        "const { calc, applyPreset } = mod.exports;\n"
        "const scenarios = "
        + json.dumps(scenarios)
        + ";\n"
        "const out = {};\n"
        "for (const [name, st] of scenarios) { out[name] = calc(st); }\n"
        "out.__presets__ = { min: calc(applyPreset('min')), prod: calc(applyPreset('prod')), scaled: calc(applyPreset('scaled')) };\n"
        "process.stdout.write(JSON.stringify(out));\n"
    )

    proc = subprocess.run(["node", "-e", harness], capture_output=True, text=True, check=True)
    js_results = json.loads(proc.stdout)

    compare_keys = ("state", "raw", "total", "pvcTotal", "pvcRows", "perWorkload", "nodes", "warnings")
    for name, st in scenarios:
        py_res = ENGINE.calc(st)
        js_res = js_results[name]
        for k in compare_keys:
            _assert_close_dict(js_res[k], py_res[k], path=f"{name}.{k}")

    for preset_name in ("min", "prod", "scaled"):
        py_res = ENGINE.calc(ENGINE.apply_preset(preset_name))
        js_res = js_results["__presets__"][preset_name]
        for k in compare_keys:
            _assert_close_dict(js_res[k], py_res[k], path=f"preset.{preset_name}.{k}")


def test_indivisible_pod_bin_packing_prevents_underestimation():
    st = ENGINE.apply_preset("min")
    st["shapes"]["runner"] = "s4"
    st["rep"]["scorers"] = 30
    res = ENGINE.calc(st)
    # s4 at 85% usable has 3.4 vCPU; each scorer requests 2 vCPU, so at most 1 scorer fits per node.
    assert res["nodes"]["runner"]["fits"] is True
    assert res["nodes"]["runner"]["nodes"] >= 30
    assert res["nodes"]["runner"]["nodes"] == 30
