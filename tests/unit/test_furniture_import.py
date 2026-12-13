"""v2 가구 웹 패키지(catalog.json 스키마 3)와 추가분을 편집기 폴더(apps/web/models/furniture2)로 옮기는 도구.

tools/furniture/import_v2.py: 카탈로그를 합치고(같은 id면 멈춤), 썸네일 경로를 작은 webp로 바꾸고, 벽에 거는 가구도 그대로 둔다
(편집기 목록에서 빼는 건 웹·서버가 mounting으로 정한다).
"""
import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location("import_v2", ROOT / "tools/furniture/import_v2.py")
imp = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(imp)


def _asset(i, **kw):
    a = {"id": i, "category": "storage", "label": "수납장", "variant": i.rsplit("_", 1)[0], "size": i.rsplit("_", 1)[1],
         "dimensionsMm": {"width": 1000.0, "depth": 400.0, "height": 900.0}, "glb": f"models/{i}/{i}.glb",
         "thumbnail": f"previews/{i.rsplit('_', 1)[0]}.png", "motions": [], "mounting": "floor", "defaultMountHeightMm": 0}
    a.update(kw)
    return a


def _cat(*assets, **kw):
    return {"schemaVersion": 3, "collection": "v2", "units": "mm", "assetUnits": "m", "assets": list(assets), **kw}


def test_merge_appends_additions_after_base_in_order():
    out = imp.merge_catalogs(_cat(_asset("a_s"), _asset("a_m")), [_cat(_asset("b_s"))])
    assert [a["id"] for a in out["assets"]] == ["a_s", "a_m", "b_s"]
    assert out["schemaVersion"] == 3 and out["assetUnits"] == "m"


def test_merge_stops_on_duplicate_id():
    with pytest.raises(ValueError, match="a_s"):
        imp.merge_catalogs(_cat(_asset("a_s")), [_cat(_asset("a_s"))])


def test_merge_rejects_other_schema():
    with pytest.raises(ValueError, match="schemaVersion"):
        imp.merge_catalogs(_cat(_asset("a_s"), schemaVersion=2), [])


def test_thumbnail_becomes_small_webp_path():
    out = imp.merge_catalogs(_cat(_asset("a_s")), [])
    assert out["assets"][0]["thumbnail"] == "previews/a.webp"


def test_merge_requires_fields_the_editor_uses():
    bad = _asset("a_s")
    del bad["dimensionsMm"]
    with pytest.raises(ValueError, match="dimensionsMm"):
        imp.merge_catalogs(_cat(bad), [])


def test_merge_does_not_change_the_inputs():
    base = _cat(_asset("a_s"))
    imp.merge_catalogs(base, [])
    assert base["assets"][0]["thumbnail"] == "previews/a.png"
