import json
import struct
import sys
from pathlib import Path

SRC_DIR = Path(__file__).resolve().parents[1] / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from cad_engine.clash import _analytical_pair_metrics  # noqa: E402
from cad_engine.engine import CadEngine  # noqa: E402
from cad_engine.models import (  # noqa: E402
    AxisBox,
    PART_SPECS,
    SCRIPTED_CLASH_SCENARIOS,
    build_assembly,
)


def test_all_6_parts_valid_and_baseline_zero_clash():
    engine = CadEngine()
    parts = engine.list_parts()
    assert len(parts) == 6
    assert {p.part_name for p in parts} == {
        "Air Intake Duct",
        "Rear Spoiler",
        "Front Splitter",
        "Splash Shield",
        "Front Grille",
        "Side Skirt",
    }

    assembly = build_assembly(use_occt=False)
    for pid, built in assembly.items():
        assert built.box.is_valid(), pid
        assert built.box.volume_mm3 > 0

    for spec in PART_SPECS:
        res, glb, hm = engine.analyze(spec.part_id)
        assert res.overall_status == "PASS", f"{spec.part_id}: {res.overall_status}"
        assert res.clash_count == 0
        assert res.max_clash_volume_mm3 == 0.0
        assert len(glb) < 10 * 1024 * 1024
        assert hm["modified_part_id"] == spec.part_id


def test_analytical_overlap_and_gap_accuracy():
    a = AxisBox(0, 10, 0, 10, 0, 10)
    b_overlap = AxisBox(6, 16, 0, 10, 0, 10)
    vol, dist, _p1, _p2, bbox = _analytical_pair_metrics(a, b_overlap)
    assert abs(vol - 400.0) < 1e-4
    assert dist == 0.0
    assert bbox is not None

    b_gap = AxisBox(13.5, 23.5, 0, 10, 0, 10)
    vol2, dist2, p1, p2, bbox2 = _analytical_pair_metrics(a, b_gap)
    assert vol2 == 0.0
    assert abs(dist2 - 3.5) < 1e-4
    assert p1[0] == 10.0 and p2[0] == 13.5
    assert bbox2 is None


def test_scripted_clash_scenarios_and_verified_fix_suggestions():
    engine = CadEngine()
    for name, scenario in SCRIPTED_CLASH_SCENARIOS.items():
        res, _glb, hm = engine.analyze(
            part_id=scenario["part_id"],
            parameters=scenario["parameters"],
            include_fix_suggestions=True,
        )
        assert res.overall_status == "CRITICAL", name
        assert res.max_clash_volume_mm3 > 0, name
        assert len(res.fix_suggestions) >= 1, name
        assert hm["min_distance_mm"] <= 0.0

        # Re-verify top fix achieves PASS and 0 clash volume
        best = res.fix_suggestions[0]
        patched = dict(scenario["parameters"])
        for pname, change in best.parameter_changes.items():
            patched[pname] = float(change["after"])
        recheck, _g2, _h2 = engine.analyze(
            part_id=scenario["part_id"],
            parameters=patched,
            include_fix_suggestions=False,
        )
        assert recheck.overall_status == "PASS", name
        assert recheck.max_clash_volume_mm3 == 0.0, name


def test_glb_header_and_heatmap_vertex_count_match():
    engine = CadEngine()
    res, glb, hm = engine.analyze("PART-FSP-003")
    magic, version, total_len = struct.unpack("<III", glb[:12])
    assert magic == 0x46546C67  # 'glTF'
    assert version == 2
    assert total_len == len(glb)

    json_len, chunk_type = struct.unpack("<II", glb[12:20])
    assert chunk_type == 0x4E4F534A  # 'JSON'
    gltf = json.loads(glb[20 : 20 + json_len].decode("utf-8"))
    assert len(gltf["meshes"]) == 6

    fsp_mesh = next(m for m in gltf["meshes"] if m["name"] == "PART-FSP-003")
    pos_acc_idx = fsp_mesh["primitives"][0]["attributes"]["POSITION"]
    pos_count = gltf["accessors"][pos_acc_idx]["count"]
    assert pos_count == len(hm["parts"]["PART-FSP-003"])
    assert res.engine_backend in {"opencascade", "analytical_dev_fallback"}
