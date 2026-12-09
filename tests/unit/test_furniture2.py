"""v2 가구 카탈로그(apps/web/models/furniture2/catalog.json)를 서버 판정에 넣는다 (docs/furniture-v2.md).

편집기는 같은 catalog.json으로 목록·3D·문 열기를 만들고, 서버는 치수로 벽·겹침 판정을 한다. sku = "decor:<v2 id>".
"""
import json

import pytest
from core import config, furniture2
from core.decor import DECOR, PREFIX, decor_items, decor_product

CATALOG = config.ROOT / "apps" / "web" / "models" / "furniture2" / "catalog.json"


@pytest.fixture(scope="module")
def assets():
    return json.loads(CATALOG.read_text(encoding="utf-8"))["assets"]


def test_every_floor_asset_is_placeable_with_catalog_size(assets):
    floor = [a for a in assets if a["mounting"] == "floor"]
    assert len(floor) >= 171
    for a in floor:
        d = DECOR[a["id"]]
        mm = a["dimensionsMm"]
        assert d["size_mm"] == (round(mm["width"], 1), round(mm["height"], 1), round(mm["depth"], 1)), a["id"]
        assert d["label"] == a["label"] and d["line"] == "v2" and d["v2_category"] == a["category"]


def test_groups_follow_editor_tabs(assets):
    for a in assets:
        if a["mounting"] != "floor":
            continue
        want = "storage" if a["category"] in {"storage", "cupboard", "tv_console", "island"} else "furniture"
        assert DECOR[a["id"]]["group"] == want, a["id"]


def test_wall_mounted_assets_wait_for_hang_rules(assets):
    """벽에 거는 상부장·플로팅 TV장은 벽걸이 높이 판정(pose.py)이 붙을 때까지 놓지 못한다."""
    wall = [a["id"] for a in assets if a["mounting"] != "floor"]
    assert wall and not any(i in DECOR for i in wall)


def test_v2_ids_do_not_shadow_built_in_furniture(assets):
    built_in = {k for k, d in DECOR.items() if d.get("line") != "v2"}
    assert {"sofa", "storage", "island", "chair"} <= built_in
    assert not built_in & {a["id"] for a in assets}


def test_decor_list_endpoint_leaves_v2_to_the_web_catalog():
    assert not [i for i in decor_items() if i["sku"][len(PREFIX):] in furniture2.entries()]


def test_decor_product_uses_v2_dimensions(assets):
    a = next(x for x in assets if x["id"] == "storage_metal_modular_white_m")
    p = decor_product(PREFIX + a["id"])
    assert p.product_dims_mm.w == pytest.approx(a["dimensionsMm"]["width"], abs=0.1)
    assert p.product_dims_mm.d == pytest.approx(a["dimensionsMm"]["depth"], abs=0.1)
    assert p.door_swing_mm is None and p.clearance_mm.side == 0


def test_missing_catalog_means_no_v2_entries(tmp_path):
    assert furniture2.load_entries(tmp_path / "none.json") == {}


def test_other_schema_is_ignored(tmp_path):
    f = tmp_path / "catalog.json"
    f.write_text(json.dumps({"schemaVersion": 2, "assets": [{"id": "x_s"}]}), encoding="utf-8")
    assert furniture2.load_entries(f) == {}
