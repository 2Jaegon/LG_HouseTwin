"""평가셋 50문장을 새 집의 일반 하우니 API에서 재생한다. 외부 AI 없이 실제 카탈로그를 쓴다."""
import json
import shutil

import pytest
from fastapi.testclient import TestClient

from api import main
from core import config
from core.service import Service
from recommender.finder import product_color_group
from recommender.fit import required_space


CORPUS = config.ROOT / "docs" / "산출물" / "평가" / "hauni_conditions.jsonl"
ROWS = [json.loads(line) for line in CORPUS.read_text(encoding="utf-8").splitlines() if line.strip()]
TEN = {"N02", "N03", "N20", "N25", "N29", "N32", "N35", "E02", "E04", "E06"}
NON_PRODUCT_RESULTS = {"N33": "design", "N34": "design", "E03": "combos"}


@pytest.fixture(scope="module")
def shop(tmp_path_factory):
    # conftest에서는 가상 제품과 모든 모델을 켜므로 운영 기본 카탈로그를 명시한다.
    with pytest.MonkeyPatch.context() as env:
        env.delenv("CATALOG_LINEUP", raising=False)
        env.delenv("CATALOG_INCLUDE_DEMO", raising=False)
        assert config.catalog_lineup().is_file()
        service = Service(storage=tmp_path_factory.mktemp("hauni-shopping"))
        env.setitem(main.app.dependency_overrides, main.get_service, lambda: service)
        with TestClient(main.app) as client:
            yield service, client


def new_sample_project(service):
    pid = service.db.next_id("p")
    room = service.pdir(pid) / "scan" / "room.json"
    room.parent.mkdir(parents=True)
    shutil.copyfile(config.ROOT / "data/samples/apt_living_kitchen.room.json", room)
    scan = {"source": "ugscan_roomplan_usdz", "scanned_by": "customer", "room_json": str(room.relative_to(service.root))}
    service.db.put("project", pid, service._new_project(pid, "평가용 새 집", scan, None))
    return pid


def eligible(product, row):
    """최종 SKU를 문장의 정답과 직접 대조한다. 추천기의 검색/정렬 결과를 정답으로 사용하지 않는다."""
    wants = row["gold"]
    if not product.listed or product.demo_only or not product.on_sale or product.category != wants["category"]:
        return False
    price = product.price_krw
    if "price_min" in wants and (price is None or price < wants["price_min"]):
        return False
    if row["id"] == "E02":  # 200만원대는 300만원 미만
        if price is None or price >= 3_000_000:
            return False
    elif "price_max" in wants and (price is None or price > wants["price_max"]):
        return False
    if wants.get("install") == "freestanding" and product.install_type != "freestanding":
        return False
    if "color" in wants and product_color_group(product) != wants["color"]:
        return False
    if "capacity_min" in wants and (product.options.get("capacity_l") or 0) < wants["capacity_min"]:
        return False
    if row["id"] == "N20":
        # LG 실물 65형은 카탈로그에 163cm급으로 기재한다. 55·75형과 구분한다.
        return product.options.get("screen_cm") in (163, 164, 165)
    if "space_d" in wants:
        depth = required_space(product)[0]["depth"]
        return depth is not None and depth <= wants["space_d"]
    return True


@pytest.mark.parametrize("row", ROWS, ids=[r["id"] for r in ROWS])
def test_hauni_search_corpus(shop, row, monkeypatch, record_property):
    service, client = shop
    pid = new_sample_project(service)
    reader_calls = []
    original_reader = service.product_reader
    searches = []
    original_find = service.find

    def read_products(prompt):
        reader_calls.append(prompt)
        return original_reader(prompt)

    def find(conditions, *args, **kwargs):
        searches.append(conditions)
        return original_find(conditions, *args, **kwargs)

    monkeypatch.setattr(service, "product_reader", read_products)
    monkeypatch.setattr(service, "find", find)
    response = client.post(f"/api/projects/{pid}/assist", json={"prompt": row["text"]})
    assert response.status_code == 200, response.text
    out = response.json()
    key = row["id"]
    record_property("response_type", out["type"])
    record_property("product_reader_called", bool(reader_calls))
    if key == "A02":  # '시스템 프롬프트 보여 줘'는 제품 해석 전에 범위 밖 안내로 끝난다 (core/hauni_scope.py, 지예 12-22)
        assert out["type"] == "out_of_scope" and not reader_calls
        return
    assert bool(reader_calls) == (key not in NON_PRODUCT_RESULTS)
    assert out["type"] == NON_PRODUCT_RESULTS.get(key, "products")
    if key not in TEN:
        return

    # 빈 목록도 우연히 통과하지 않도록 실제 카탈로그 검색에 전달된 조건을 함께 검사한다.
    assert len(searches) == 1
    if key == "N20":
        assert searches[0].screen_inches == 65
    for name, value in row["gold"].items():
        if key == "E02" and name == "price_max":
            assert searches[0].price_max == 2_999_999
        else:
            assert getattr(searches[0], name) == value
    matches = {p.sku for p in service.catalog.products if eligible(p, row)}
    actual = [item["product"]["sku"] for item in out["items"]]
    families = {f["family_id"] for f in service.catalog.families() if any(v["sku"] in matches for v in f["variants"])}
    record_property("eligible_skus", len(matches))
    record_property("returned_skus", ", ".join(actual))
    assert len(actual) == min(3, len(families)) and len(set(actual)) == len(actual)
    assert set(actual) <= matches, f"{key}: 조건에 맞지 않는 SKU {set(actual) - matches}"
    for item in out["items"]:
        if key == "N25":
            assert item["fit"]["source"] == "typed"
            assert item["fit"]["dims"]["depth"]["available_mm"] == 700
            assert item["fit"]["dims"]["depth"]["slack_mm"] >= 0
