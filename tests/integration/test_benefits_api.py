"""FastAPI /api/projects/{pid}/benefits/estimate 통합 테스트."""
from __future__ import annotations

import json
import urllib.error

import pytest
from fastapi.testclient import TestClient

from api import main
from core.service import Service
from recommender.benefits import LgbClient, NOTICE_TEXT

SAMPLE = main.config.ROOT / "data" / "samples" / "synthetic_room.usdz"


def _make_project(client: TestClient) -> tuple[str, str]:
    with open(SAMPLE, "rb") as f:
        r = client.post("/api/projects", files={"file": ("room.usdz", f, "model/vnd.usdz+zip")})
    assert r.status_code == 201, r.text
    pid = r.json()["project_id"]
    z = client.post(
        f"/api/projects/{pid}/zones",
        json={"purpose": "kitchen", "polygon_m": [[0, 0], [3.0, 0], [3.0, 1.6], [0, 1.6]], "name": "주방"},
    ).json()
    return pid, z["zone_id"]


def _client_with_benefit_fetcher(tmp_path, monkeypatch, fetcher):
    monkeypatch.setenv("USE_BLENDER", "0")
    bc = LgbClient(base_url="http://127.0.0.1:5678", api_key="test-secret-xyz", fetcher=fetcher)
    svc = Service(storage=tmp_path, benefit_client=bc)
    main.app.dependency_overrides[main.get_service] = lambda: svc
    return TestClient(main.app)


def test_estimate_benefits_for_placed_and_explicit_models(tmp_path, monkeypatch):
    snap = {
        "schema_version": 2,
        "generated_at": "2026-11-30T11:55:00+09:00",
        "health": {"status": "ok"},
        "products": [{"model_code": "DEMO-RF-01", "display_name": "데모 냉장고", "selling_price": 3000000}],
        "bundle_pairs": [],
        "benefits": [
            {
                "id": "card_7",
                "title": "카드 결제일 할인 7%",
                "category": "카드·결제",
                "channels": ["LGE.COM"],
                "max_rate_pct": 7,
                "cards": [{"issuers": ["신한"], "kind": "결제일 할인", "rate_pct": 7, "cap": 1000000, "channel": "LGE.COM"}],
                "stacking": "중복 불가",
                "sources": [{"url": "https://www.lge.co.kr/b/1", "models": ["DEMO-RF-01"]}],
            }
        ],
    }

    def ok_fetcher(url, headers, timeout):
        return json.dumps(snap)

    c = _client_with_benefit_fetcher(tmp_path, monkeypatch, ok_fetcher)
    try:
        pid, zid = _make_project(c)
        rp = c.post(f"/api/projects/{pid}/placements", json={"zone_id": zid, "sku": "DEMO-RF-01"})
        assert rp.status_code == 200, rp.text

        res = c.post(f"/api/projects/{pid}/benefits/estimate", json={})
        assert res.status_code == 200
        d = res.json()
        assert d["available"] is True
        assert d["base_total_price"] == 3000000
        assert d["max_discount_amount"] == 210000
        assert d["estimated_min_price"] == 2790000
        assert d["notice"] == NOTICE_TEXT

        res_get = c.get(f"/api/projects/{pid}/benefits/estimate")
        assert res_get.status_code == 200
        assert res_get.json()["estimated_min_price"] == 2790000

        res_override = c.post(f"/api/projects/{pid}/benefits/estimate", json={"models": ["UNKNOWN-MODEL"]})
        assert res_override.status_code == 200
        assert res_override.json()["max_discount_amount"] == 0

        res_bad = c.post(f"/api/projects/{pid}/benefits/estimate", json={"models": ["bad sku!"]})
        assert res_bad.status_code == 422
    finally:
        main.app.dependency_overrides.clear()


def test_estimate_benefits_warn_and_outage_fallback(tmp_path, monkeypatch):
    snap_warn = {
        "schema_version": 2,
        "health": {"status": "warn"},
        "products": [{"model_code": "DEMO-RF-01", "selling_price": 2000000}],
        "bundle_pairs": [],
        "benefits": [],
    }
    c1 = _client_with_benefit_fetcher(tmp_path / "w", monkeypatch, lambda u, h, t: json.dumps(snap_warn))
    try:
        pid, zid = _make_project(c1)
        c1.post(f"/api/projects/{pid}/placements", json={"zone_id": zid, "sku": "DEMO-RF-01"})
        d = c1.post(f"/api/projects/{pid}/benefits/estimate", json={}).json()
        assert d["health_status"] == "warn"
        assert d["health_notice"] == "혜택 정보 확인 중"
    finally:
        main.app.dependency_overrides.clear()

    def fail_fetcher(url, headers, timeout):
        raise urllib.error.URLError("down")

    c2 = _client_with_benefit_fetcher(tmp_path / "f", monkeypatch, fail_fetcher)
    try:
        pid, zid = _make_project(c2)
        c2.post(f"/api/projects/{pid}/placements", json={"zone_id": zid, "sku": "DEMO-RF-01"})
        r = c2.post(f"/api/projects/{pid}/benefits/estimate", json={})
        assert r.status_code == 200
        d = r.json()
        assert d["available"] is False
        assert d["fallback_used"] is True
        assert "test-secret-xyz" not in json.dumps(d)
    finally:
        main.app.dependency_overrides.clear()


def test_service_passes_catalog_categories_for_common_benefits(tmp_path, monkeypatch):
    monkeypatch.setenv("USE_BLENDER", "0")
    snap = {
        "schema_version": 2,
        "generated_at": "2026-12-02T10:00:00+09:00",
        "health": {"status": "ok"},
        "products": [],
        "bundle_pairs": [],
        "benefits": [
            {
                "id": "wp_common",
                "title": "정수기 공통 3% 연계 할인",
                "category": "구독",
                "channels": ["LGE.COM"],
                "max_rate_pct": 3,
                "sources": [{"url": "https://www.lge.co.kr/wp", "products": ["정수기"]}],
            },
            {
                "id": "tv_common",
                "title": "TV 공통 혜택",
                "category": "단품",
                "channels": ["LGE.COM"],
                "max_amount": 50000,
                "sources": [{"url": "https://www.lge.co.kr/tv", "products": ["TV"]}],
            },
        ],
    }
    bc = LgbClient(base_url="http://127.0.0.1:5678", api_key="test-key", fetcher=lambda u, h, t: json.dumps(snap))
    svc = Service(storage=tmp_path, benefit_client=bc)
    wp_prod = next(p for p in svc.catalog.products if p.category == "water_purifier")
    with open(SAMPLE, "rb") as f:
        pid = svc.create_project_from_usdz(f.read(), "room.usdz")["project_id"]
    res = svc.estimate_benefits(pid, models=[wp_prod.sku])
    ids = {n["id"] for n in res["needs_check_benefits"]}
    assert "wp_common" in ids
    assert "tv_common" not in ids


def test_estimate_benefits_api_forwards_affiliate_toggle_and_no_card_mode(tmp_path, monkeypatch):
    snap = {
        "schema_version": 2,
        "generated_at": "2026-12-03T09:00:00+09:00",
        "health": {"status": "ok"},
        "products": [
            {
                "model_code": "DEMO-RF-01",
                "display_name": "데모 냉장고",
                "selling_price": 2000000,
                "coupon_amount": 100000,
                "card_discount_amount": 133000,
                "payment_benefits": {
                    "url": "https://www.lge.co.kr/rf/demo",
                    "rows": [
                        {"kind": "결제일 할인", "card": "현대카드", "rate": 7, "cap": 1000000, "min_spend": 500000},
                        {"kind": "제휴카드", "card": "LGE.COM 신한카드", "rate": 10, "cap": 1000000, "min_spend": 500000},
                    ],
                },
            }
        ],
        "bundle_pairs": [],
        "benefits": [],
    }
    c = _client_with_benefit_fetcher(tmp_path, monkeypatch, lambda u, h, t: json.dumps(snap))
    try:
        pid, zid = _make_project(c)
        c.post(f"/api/projects/{pid}/placements", json={"zone_id": zid, "sku": "DEMO-RF-01"})

        r_no_aff = c.post(
            f"/api/projects/{pid}/benefits/estimate",
            json={"include_affiliate_cards": False},
        )
        assert r_no_aff.status_code == 200
        d_no_aff = r_no_aff.json()
        assert d_no_aff["max_discount_amount"] == 233000
        assert d_no_aff["selected_card_summary"]["is_affiliate_card"] is False

        r_aff = c.post(
            f"/api/projects/{pid}/benefits/estimate",
            json={"include_affiliate_cards": True},
        )
        assert r_aff.status_code == 200
        assert r_aff.json()["max_discount_amount"] == 290000

        r_none = c.get(f"/api/projects/{pid}/benefits/estimate?card_issuer=NONE&include_affiliate_cards=false")
        assert r_none.status_code == 200
        assert r_none.json()["max_discount_amount"] == 100000
        assert r_none.json()["selected_card_summary"]["mode"] == "none"
    finally:
        main.app.dependency_overrides.clear()


def test_estimate_benefits_api_with_sheets_source(tmp_path, monkeypatch):
    from tests.unit.test_benefits import _make_test_xlsx

    xlsx_bytes = _make_test_xlsx(
        {
            "요약_현황": [
                ["항목", "값", "설명"],
                ["기준시각(KST)", "2026-12-03 10:00:00 KST", ""],
                ["수집상태", "ok", ""],
            ],
            "혜택_마스터": [
                ["benefit_id", "제목", "분류", "채널", "대상_범위", "대상_가전", "대상_모델수", "최대_금액", "최대_할인율(%)", "시작일", "종료일", "중복_규칙", "요약", "받는_조건", "주의사항", "자체검증", "출처_수", "출처_페이지", "대표_URL", "최종_확인시각"],
            ],
            "카드_결제조건": [],
            "혜택_대상모델": [],
            "상품_카탈로그": [
                ["모델코드", "제품명", "가전분류", "세부분류", "판매가", "쿠폰할인", "카드사", "카드할인율(%)", "카드할인액", "번들할인", "최대혜택가", "상태", "출처_URL"],
                ["DEMO-RF-01", "데모 냉장고", "냉장고", "", 2000000, 100000, "신한", 7, 133000, 0, 1767000, "ACTIVE", "https://www.lge.co.kr/rf/demo"],
            ],
            "번들_짝제품": [],
            "모델_결제혜택": [
                ["모델코드", "제품명", "종류", "카드·결제수단", "혜택", "조건", "할인율(%)", "최대한도", "최소결제", "무이자개월", "확인시각", "출처_URL"],
                ["DEMO-RF-01", "데모 냉장고", "결제일 할인", "현대카드", "7% 결제일 할인", "50만 원 이상", 7, 1000000, 500000, None, "2026-12-03 10:00:00 KST", "https://www.lge.co.kr/rf/demo"],
            ],
        }
    )
    monkeypatch.setenv("USE_BLENDER", "0")
    bc = LgbClient(
        source="sheets",
        sheets_id="1TestSheetId12345",
        sheets_fetcher=lambda url, timeout: xlsx_bytes,
    )
    svc = Service(storage=tmp_path, benefit_client=bc)
    main.app.dependency_overrides[main.get_service] = lambda: svc
    c = TestClient(main.app)
    try:
        pid, zid = _make_project(c)
        c.post(f"/api/projects/{pid}/placements", json={"zone_id": zid, "sku": "DEMO-RF-01"})
        res = c.post(
            f"/api/projects/{pid}/benefits/estimate",
            json={"preferred_card_issuer": "현대", "include_affiliate_cards": False},
        )
        assert res.status_code == 200
        d = res.json()
        assert d["available"] is True
        assert d["max_discount_amount"] == 233000
        assert d["estimated_min_price"] == 1767000
    finally:
        main.app.dependency_overrides.clear()
