"""스캔 가구 3D 모델(apps/web/models/furniture/*.glb) 구성 확인.

build_furniture.py(Blender)가 종류별 기준 크기로 만들고, 웹은 스캔 크기에 맞춰 부품별로 늘린다.
부품 extras.rig = 축(x 폭, y 높이, z 깊이)마다 한 글자:
  s = 크기·위치를 같이 늘림, p = 위치만 늘리고 크기 유지, e = 크기 유지하고 가까운 모서리와 거리 유지
"""
import json
import struct
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
DIR = ROOT / "apps/web/models/furniture"
NEEDED = ["chair", "table", "storage", "sofa", "bed"]
MODELS = [*NEEDED, "basin"]  # basin = 욕실 세면대 (스캔 종류는 sink, 욕실 안이면 이 모양)


def read_glb(path: Path) -> dict:
    data = path.read_bytes()
    assert data[:4] == b"glTF"
    n, kind = struct.unpack_from("<I4s", data, 12)
    assert kind == b"JSON"
    return json.loads(data[20:20 + n])


def node_bounds(g: dict) -> tuple[list[float], list[float]]:
    lo, hi = [1e9] * 3, [-1e9] * 3
    for node in g["nodes"]:
        if "mesh" not in node:
            continue
        t = node.get("translation", [0, 0, 0])
        for prim in g["meshes"][node["mesh"]]["primitives"]:
            a = g["accessors"][prim["attributes"]["POSITION"]]
            lo = [min(x, y + z) for x, y, z in zip(lo, a["min"], t)]
            hi = [max(x, y + z) for x, y, z in zip(hi, a["max"], t)]
    return lo, hi


@pytest.fixture(scope="module")
def index():
    return json.loads((DIR / "index.json").read_text(encoding="utf-8"))


def test_index_covers_roomplan_categories(index):
    assert set(NEEDED) <= set(index["models"])


@pytest.mark.parametrize("cat", NEEDED)
def test_model_bounds_match_reference_size(cat, index):
    e = index["models"][cat]
    lo, hi = node_bounds(read_glb(DIR / e["file"]))
    ref = e["ref_m"]
    for k, i in (("w", 0), ("h", 1), ("d", 2)):
        assert abs((hi[i] - lo[i]) - ref[k]) < 0.003, f"{cat} {k}"
    assert abs(lo[1]) < 0.002 and abs(hi[0] + lo[0]) < 0.003 and abs(hi[2] + lo[2]) < 0.003


@pytest.mark.parametrize("cat", MODELS)
def test_every_part_has_rig_and_no_baked_rotation(cat, index):
    g = read_glb(DIR / index["models"][cat]["file"])
    parts = [n for n in g["nodes"] if "mesh" in n]
    assert len(parts) >= 3
    for n in parts:
        rig = (n.get("extras") or {}).get("rig", "")
        assert len(rig) == 3 and set(rig) <= set("spe"), n.get("name")
        assert "scale" not in n
        assert "rotation" not in n or "s" not in rig, n.get("name")  # 기울인 막대(수전)는 늘리지 않는 부품만


def test_basin_looks_like_a_washbasin_not_a_kitchen_sink(index):
    """세면대: 하부장 위 도기 상판과 둥근 볼, 짧은 레버 수전. 주방 싱크대의 거위목 수전·스테인리스 개수대가 아니다."""
    g = read_glb(DIR / index["models"]["basin"]["file"])
    names = {n["name"] for n in g["nodes"] if "mesh" in n}
    mats = {m["name"] for m in g["materials"]}
    assert {"bowl", "faucet_spout", "faucet_lever"} <= names
    assert not any(n.startswith("faucet_neck") for n in names) and "steel" not in mats
    assert {"porcelain", "faucet", "white"} <= mats  # 도기, 수전·하부장 문은 웹에서 색을 바꾼다
    # 폭·깊이는 기준 크기 안, 높이는 상판(도기) 높이가 기준 높이. 수전만 그 위로 나온다 (주방 싱크대와 같은 약속)
    ref, (lo, hi) = index["models"]["basin"]["ref_m"], node_bounds(g)
    assert abs((hi[0] - lo[0]) - ref["w"]) < 0.003 and abs((hi[2] - lo[2]) - ref["d"]) < 0.003 and abs(lo[1]) < 0.002
    assert 0.0 < hi[1] - ref["h"] < 0.3
