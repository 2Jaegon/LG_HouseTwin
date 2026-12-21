"""상세 가구 특징표(data/furniture_style/furniture2_traits.json)가 카탈로그·서버·GLB·규칙과 맞는지.

특징표는 tools/furniture/style_traits.py가 만든다. 규칙을 바꾸면 다시 만들어야 이 테스트가 통과한다.
"""
import json
import subprocess
import sys

import pytest
from core import config
from core.decor import DECOR
from recommender import furniture_traits as ft

TRAITS = config.ROOT / "data" / "furniture_style" / "furniture2_traits.json"
CATALOG = config.ROOT / "apps" / "web" / "models" / "furniture2" / "catalog.json"


@pytest.fixture(scope="module")
def data():
    return json.loads(TRAITS.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def assets():
    return json.loads(CATALOG.read_text(encoding="utf-8"))["assets"]


def test_every_catalog_model_is_a_candidate_or_listed_as_excluded(data, assets):
    candidates = {s["id"] for v in data["variants"].values() for s in v["sizes"]}
    excluded = {e["id"]: e["reason"] for e in data["excluded"]}
    for a in assets:
        assert (a["id"] in candidates) != (a["id"] in excluded), a["id"]
    assert all(excluded.values())


def test_candidates_are_placeable_detailed_models_with_files(data):
    for variant, v in data["variants"].items():
        for s in v["sizes"]:
            assert s["sku"] == f"decor:{s['id']}" and s["id"] in DECOR, s["id"]
            assert DECOR[s["id"]]["line"] == "v2"  # 예전 늘이는 가구(decor:sofa 등)는 후보가 아니다
            assert (config.ROOT / s["glb"]).is_file(), s["glb"]
            assert s["mm"]["w"] > 0 and s["mm"]["d"] > 0 and s["mm"]["h"] > 0
        assert v["category"] == DECOR[v["sizes"][0]["id"]]["v2_category"]


def test_wall_mounted_models_are_excluded_with_reason(data, assets):
    wall = {a["id"] for a in assets if a["mounting"] != "floor"}
    reasons = {e["id"]: e["reason"] for e in data["excluded"]}
    assert wall and all("벽걸이" in reasons[i] for i in wall)


def test_stored_style_tags_follow_the_rules(data):
    for variant, v in data["variants"].items():
        assert v["style_tags"] == ft.style_tags(v), variant
        assert v["color"]["family"] == ft.color_family(v["color"]["hex"], v["materials"][0]), variant
        assert v["color"]["tone"] == ft.tone(v["color"]["lum"]), variant
        assert v["evidence"]["materials"] and v["evidence"]["color"] and v["evidence"]["forms"]


def test_classic_and_nordic_have_different_sofas(data):
    """클래식 유럽풍과 북유럽풍이 같은 거실에서 다른 소파 모델을 고를 수 있어야 한다."""
    def sofas(style):
        return {k for k, v in data["variants"].items() if v["category"] == "sofa" and style in v["style_tags"]}
    classic, nordic = sofas("french_classic"), sofas("nordic")
    assert classic and nordic and not classic & nordic


@pytest.mark.slow
def test_traits_file_is_up_to_date_with_glb_measurements():
    r = subprocess.run([sys.executable, str(config.ROOT / "tools/furniture/style_traits.py"), "--check"],
                       capture_output=True, text=True, encoding="utf-8")
    assert r.returncode == 0, r.stdout + r.stderr
