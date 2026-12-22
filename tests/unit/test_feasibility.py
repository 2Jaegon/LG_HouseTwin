from types import SimpleNamespace

import pytest

import json
from pathlib import Path

from recommender.feasibility import assess, load_conditions


PRODUCT = SimpleNamespace(sku="MODEL", install_type="built_in")
RULE = {"sku": "MODEL", "type": "top_clearance", "required": True, "value": 10, "unit": "mm",
        "method": "customer_measurement", "source_url": "https://www.lge.co.kr/guide", "source_checked_at": "2026-11-23",
        "install_types": ["built_in"], "exception": None}
CHECKLIST = {"checks": []}


@pytest.mark.parametrize(("placement", "answers", "rules", "expected"), [
    ({"verdict": "no_fit", "reasons": [{"code": "hits_wall", "label": "벽 충돌", "ref": "w1", "verdict": "no_fit"}]}, {}, [RULE], "부적격"),
    ({"verdict": "no_fit", "reasons": [{"code": "front_blocked", "label": "문 간섭", "ref": "chair", "verdict": "no_fit"}]}, {}, [RULE], "부적격"),
    ({"verdict": "unknown", "reasons": []}, {}, [RULE], "판정 불가"),
    ({"verdict": "fit", "reasons": []}, {}, [], "확인 필요"),
    ({"verdict": "fit", "reasons": []}, {"top_clearance": {"value": 9, "verified_by": "customer"}}, [RULE], "부적격"),
    ({"verdict": "fit", "reasons": []}, {"top_clearance": {"value": 11, "verified_by": "technician"}}, [RULE], "사전 적격"),
])
def test_priority_and_evidence(placement, answers, rules, expected):
    result = assess(placement, PRODUCT, CHECKLIST, answers, rules)
    assert result["verdict"] == expected
    assert result["final_approval"] is False


def test_water_stays_open_even_if_photographed():
    result = assess({"verdict": "fit", "reasons": []}, PRODUCT,
                    {"checks": [{"code": "water", "status": "site", "label": "급배수"}]},
                    {"top_clearance": {"value": 11, "verified_by": "technician"},
                     "water": {"photo": "data:image/png;base64,a", "confirmed": True, "verified_by": "customer"}}, [RULE])
    assert result["verdict"] == "확인 필요"
    assert any(c["type"] == "water" for c in result["open"])


def test_every_real_catalog_sku_has_a_safe_profile():
    root = Path(__file__).resolve().parents[2]
    products = json.loads((root / "data/catalog/products.json").read_text(encoding="utf-8"))["products"]
    data = load_conditions()
    assert set(data["sku_profiles"]) == {p["sku"] for p in products}
    assert len(data["sku_profiles"]) == len(products)
    assert set(data["sku_profiles"].values()) == set(data["profiles"])
    for checks in data["profiles"].values():
        assert all(c["required"] is None and c["value"] is None and c["source_url"] is None for c in checks)


def test_unverified_model_never_gets_automatic_approval():
    p = SimpleNamespace(sku="DUE6BGE", install_type="built_in")
    result = assess({"verdict": "fit", "reasons": []}, p, CHECKLIST)
    assert result["verdict"] == "확인 필요"
    assert any(c["type"] == "official_criteria" for c in result["checks"])
    assert any(c["type"] == "water_pressure" for c in result["checks"])


def test_every_catalog_product_reaches_a_traceable_assessment():
    root = Path(__file__).resolve().parents[2]
    products = json.loads((root / "data/catalog/products.json").read_text(encoding="utf-8"))["products"]
    for product in products:
        p = SimpleNamespace(sku=product["sku"], install_type=product["install_type"])
        result = assess({"verdict": "fit", "reasons": []}, p, CHECKLIST)
        assert result["verdict"] == "확인 필요", product["sku"]
        assert result["open"] and result["final_approval"] is False


def test_rules_without_a_label_still_read_in_korean():
    """기사 확인 화면에 top_clearance·power 같은 영어 키가 그대로 뜨지 않게"""
    rules = [RULE, {**RULE, "type": "power", "value": None, "method": "technician", "source_url": None},
             {**RULE, "type": "water", "value": None, "method": "technician", "source_url": None}]
    result = assess({"verdict": "fit", "reasons": []}, PRODUCT, CHECKLIST, {}, rules)
    notes = {c["type"]: c["note"].split(" · ")[0] for c in result["checks"] if c["type"] in ("top_clearance", "power", "water")}
    assert all(n and n.isascii() is False for n in notes.values()), notes
