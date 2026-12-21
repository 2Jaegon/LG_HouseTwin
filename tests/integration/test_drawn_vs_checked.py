"""화면에 그린 크기와 설치·간섭 검사에 쓰는 크기가 같은 배치 데이터에서 나오는지 (PROGRESS.md 2026-12-04 ⑥).

- 제품 모델(apps/web/models/products)은 늘이거나 줄이지 않고 원래 크기로 그린다. 높이 기준은 전달본(handoff.json y0_mm)이다.
- 빌트인 인덕션은 상판에 닿는 면이 원점이라 몸통이 상판 아래로 들어간다. 검사 상자도 같은 만큼(drop_m) 내려야 한다.
  예전에는 검사 상자가 상판 위(910~969 mm)에 떠 있고 화면 모델은 855~914 mm였다.
"""
import json

import pytest
from api import main
from core.service import Service
from fastapi.testclient import TestClient
from recommender.collide import body
from recommender import cooktop_install as ci

ROOT = main.config.ROOT
APT = ROOT / "data" / "samples" / "apt_living_kitchen.usdz"
SKUS = ["G646GBB341", "DUB61TBE", "BEI3HRBLE"]  # 냉장고 · 식기세척기 · 인덕션
MODELS = ROOT / "apps/web/models/products"
INDEX = json.loads((MODELS / "index.json").read_text(encoding="utf-8"))["models"]
HANDOFF = json.loads((MODELS / "handoff.json").read_text(encoding="utf-8"))["models"]
MM = 0.001


@pytest.fixture(scope="module")
def applied(tmp_path_factory):
    svc = Service(storage=tmp_path_factory.mktemp("dims") / "st")
    main.app.dependency_overrides[main.get_service] = lambda: svc
    c = TestClient(main.app)
    with open(APT, "rb") as f:
        pid = c.post("/api/projects", files={"file": ("home.usdz", f)}, data={"scanned_by": "customer"}).json()["project_id"]
    r = c.post(f"/api/projects/{pid}/assembly/plans", json={"scope": "kitchen", "wall_id": "w1", "skus": SKUS}).json()
    candidates = r["candidates"] or r["clear_plans"]
    assert candidates, r.get("note")
    cand = candidates[0]
    applied = c.post(f"/api/projects/{pid}/assembly/candidates/apply", json={"spec": cand["spec"], "apps": cand["apps"]})
    assert applied.status_code == 200 and applied.json()["assembly_result"]["ok"], applied.text
    yield svc, svc.get_project(pid)
    main.app.dependency_overrides.clear()


def drawn(x: dict) -> tuple[float, float, float, float, float]:
    """화면이 그리는 제품 모델 외곽: 폭·높이·깊이와 바닥에서 잰 밑·윗면 (모델 원점은 base_m)"""
    b, y0 = INDEX[x["sku"]]["bbox_mm"], HANDOFF[x["sku"]]["y0_mm"]
    bottom = (x.get("base_m") or 0) + y0 * MM
    return b["w"] * MM, b["h"] * MM, b["d"] * MM, bottom, bottom + b["h"] * MM


def test_every_product_is_checked_with_the_box_it_is_drawn_with(applied):
    _, p = applied
    seen = set()
    for x in p["scene_state"]["placements"]:
        if x["sku"] not in INDEX:
            continue
        seen.add(x["sku"])
        w, h, d, y0, y1 = drawn(x)
        b = body(x)
        assert (b["w"], b["d"]) == pytest.approx((w, d), abs=0.003), x["sku"]
        assert (b["y0"], b["y1"]) == pytest.approx((y0, y1), abs=0.001), x["sku"]
    assert seen == set(SKUS)


def test_cooktop_sinks_into_the_counter_by_its_model_depth(applied):
    svc, p = applied
    ck = next(x for x in p["scene_state"]["placements"] if x["sku"] == "BEI3HRBLE")
    assert ck["drop_m"] == pytest.approx(0.055)
    # 규칙 파일이 없는 모델은 화면 모델의 윗면을 유리 윗면으로 쓴다: 상판 + 4 mm (예전 +59 mm)
    assert svc._glass_top(ck) == pytest.approx(ck["base_m"] + 0.004, abs=1e-6)


def test_other_placements_have_no_drop(applied):
    _, p = applied
    assert [x["sku"] for x in p["scene_state"]["placements"] if x.get("drop_m")] == ["BEI3HRBLE"]


def test_model_datum_agrees_with_official_embed_depth():
    """공식 규칙 파일이 있는 인덕션은 설명서의 매립 깊이와 모델 기준점이 같다 (화면과 판정이 같은 깊이)"""
    checked = 0
    for sku, info in HANDOFF.items():
        rules = ci.rules_for(sku)
        if not rules:
            continue
        embed = rules["product_envelope"]["embedded_body"]["height"]["value"]
        assert -info["y0_mm"] == embed, sku
        checked += 1
    assert checked >= 3


# ---- 겹침·통로 검사는 화면에 그린 외곽으로 (지예 2026-12-04 Q1). 설치 규격(장 칸·요구 공간)은 본체 그대로 ----
def test_cabinets_carry_their_handles_fill_and_faucet(applied):
    _, p = applied
    by = {}
    for x in p["scene_state"]["placements"]:
        if x.get("cab"):
            by.setdefault(x["cab"]["kind"], x.get("env_m"))
    assert by["wall"] == {"front": 0.03}                       # 상부장 손잡이 30 mm
    assert by["base"] == {"front": 0.01}                       # 하부장 손잡이: 문이 20 mm 들어가 있어 10 mm
    assert by["sink"] == {"front": 0.01, "top": 0.3}           # 수전 300 mm
    assert by["fridge"]["front"] == 0.03 and by["fridge"]["top"] == pytest.approx(0.131, abs=0.002)  # 천장 마감판 2,269 → 2,400
    assert by["dishwasher"] is None                            # 식기세척기 자리는 손잡이 없음
    for x in p["scene_state"]["placements"]:
        if x.get("cab"):  # 본체는 그대로: 장 칸 크기·설치 규격은 outer_mm
            assert x["size_m"] == pytest.approx([v / 1000 for v in (x["cab"]["outer_mm"][k] for k in "whd")], abs=1e-6)


def test_model_bigger_than_spec_is_checked_with_the_model(tmp_path):
    """X321GB3S: 모델 깊이 707 / 공식 670 mm. 설치 규격은 670으로, 겹침은 앞으로 37 mm 더 본다"""
    svc = Service(storage=tmp_path / "st")
    main.app.dependency_overrides[main.get_service] = lambda: svc
    try:
        c = TestClient(main.app)
        with open(APT, "rb") as f:
            pid = c.post("/api/projects", files={"file": ("home.usdz", f)}, data={"scanned_by": "customer"}).json()["project_id"]
        r = c.post(f"/api/projects/{pid}/placements", json={"sku": "X321GB3S", "center_xz": [2.6, 1.8], "yaw_rad": 1.5708, "snap": False})
        assert r.status_code == 200, r.text
        x = next(q for q in svc.get_project(pid)["scene_state"]["placements"] if q["sku"] == "X321GB3S")
        assert x["size_m"][2] == pytest.approx(0.670)
        assert x["env_m"] == {"front": 0.037}
        b = body(x)
        assert b["d"] == pytest.approx(0.707)
    finally:
        main.app.dependency_overrides.clear()
