"""LG_benefits(n8n) 할인 혜택 수집 연동 및 규칙 기반 최대 할인 계산기 단위 테스트 (TDD)."""
from __future__ import annotations

import io
import json
import urllib.error
import zipfile
import zlib
from pathlib import Path

import pytest

from recommender.benefits import (
    LgbClient,
    NOTICE_TEXT,
    _is_allowed_sheets_url,
    build_snapshot_from_sheets,
    estimate_benefits,
    normalize_issuer,
    normalize_sku,
    parse_xlsx_sheets,
    safe_http_url,
)


def _sample_snapshot(
    *,
    health_status: str = "ok",
    products: list[dict] | None = None,
    bundle_pairs: list[dict] | None = None,
    benefits: list[dict] | None = None,
) -> dict:
    return {
        "schema_version": 2,
        "generated_at": "2026-11-30T11:55:00+09:00",
        "health": {"status": health_status, "checked_at": "2026-11-30T11:55:00+09:00"},
        "products": products if products is not None else [],
        "bundle_pairs": bundle_pairs if bundle_pairs is not None else [],
        "benefits": benefits if benefits is not None else [],
    }


def test_normalize_sku():
    assert normalize_sku("DUE6BGE.AKOR") == "DUE6BGE"
    assert normalize_sku(" d646sll091.akor ") == "D646SLL091"
    assert normalize_sku("D646SLL091") == "D646SLL091"
    assert normalize_sku("") == ""


def test_source_level_exact_model_matching_only():
    snap = _sample_snapshot(
        products=[
            {
                "model_code": "D646SLL091",
                "display_name": "LG 디오스 냉장고",
                "selling_price": 2000000,
                "card_discount_amount": 140000,
            }
        ],
        benefits=[
            {
                "id": "card_ex1",
                "title": "카드 결제일 할인 7%",
                "category": "카드·결제",
                "channels": ["LGE.COM"],
                "period": {"from": "2026-11-01", "until": "2026-11-30"},
                "max_rate_pct": 7,
                "cards": [{"issuers": ["신한", "현대"], "kind": "결제일 할인", "rate_pct": 7, "cap": 1000000, "channel": "LGE.COM"}],
                "conditions": ["대상 카드: 신한/현대카드"],
                "stacking": "결제일 할인은 카드 서비스와 중복 지급 불가합니다.",
                "sources": [
                    {"url": "https://www.lge.co.kr/benefits/exhibitions/detail-PE001", "products": ["냉장고"], "models": ["D646SLL091"]}
                ],
                "checked_at": "2026-11-30T09:00:00+09:00",
            },
            {
                "id": "card_other",
                "title": "다른 기획전 할인 10%",
                "category": "카드·결제",
                "channels": ["LGE.COM"],
                "max_rate_pct": 10,
                "cards": [{"issuers": ["신한"], "kind": "결제일 할인", "rate_pct": 10, "cap": 1000000, "channel": "LGE.COM"}],
                "sources": [
                    {"url": "https://www.lge.co.kr/benefits/exhibitions/detail-PE999", "products": ["세탁기"], "models": ["OTHERMODEL"]}
                ],
            },
        ],
    )
    res = estimate_benefits(["D646SLL091.AKOR"], snap)
    assert res["available"] is True
    assert res["base_total_price"] == 2000000
    assert res["max_discount_amount"] == 140000
    assert res["estimated_min_price"] == 1860000
    assert [b["id"] for b in res["applied_benefits"]] == ["card_ex1"]
    assert res["notice"] == NOTICE_TEXT


def test_respects_zero_card_discount_and_catalog_fallback_price():
    snap = _sample_snapshot(
        products=[
            {
                "model_code": "M_NOCARD",
                "display_name": "카드할인제외모델",
                "selling_price": None,
                "card_discount_amount": 0,
            }
        ],
        benefits=[
            {
                "id": "card_7",
                "title": "카드 결제일 할인 7%",
                "category": "카드·결제",
                "channels": ["LGE.COM"],
                "max_rate_pct": 7,
                "cards": [{"issuers": ["신한"], "kind": "결제일 할인", "rate_pct": 7, "cap": 1000000, "channel": "LGE.COM"}],
                "sources": [{"url": "https://www.lge.co.kr/b1", "models": ["M_NOCARD"]}],
            }
        ],
    )
    res = estimate_benefits(["M_NOCARD"], snap, catalog_prices={"M_NOCARD": 1500000})
    assert res["base_total_price"] == 1500000
    assert res["max_discount_amount"] == 0
    assert res["estimated_min_price"] == 1500000
    assert res["applied_benefits"] == []
    assert any("카드 할인 제외" in n["reason"] for n in res["needs_check_benefits"])


def test_card_cap_min_spend_and_preferred_issuer():
    snap = _sample_snapshot(
        products=[{"model_code": "RF01", "selling_price": 3000000}],
        benefits=[
            {
                "id": "card_shinhan",
                "title": "신한카드 10% (최대 10만)",
                "category": "카드·결제",
                "channels": ["LGE.COM"],
                "cards": [{"issuers": ["신한"], "kind": "결제일 할인", "rate_pct": 10, "cap": 100000, "channel": "LGE.COM"}],
                "sources": [{"url": "https://www.lge.co.kr/b1", "models": ["RF01"]}],
            },
            {
                "id": "card_hyundai",
                "title": "현대카드 7% (최대 30만)",
                "category": "카드·결제",
                "channels": ["LGE.COM"],
                "cards": [{"issuers": ["현대"], "kind": "결제일 할인", "rate_pct": 7, "cap": 300000, "channel": "LGE.COM"}],
                "sources": [{"url": "https://www.lge.co.kr/b2", "models": ["RF01"]}],
            },
            {
                "id": "npay_high_min",
                "title": "네이버페이 적립 (최소 500만)",
                "category": "카드·결제",
                "channels": ["LGE.COM"],
                "cards": [{"issuers": ["네이버페이"], "kind": "포인트 적립", "rate_pct": 15, "min_spend": 5000000, "channel": "LGE.COM"}],
                "sources": [{"url": "https://www.lge.co.kr/b3", "models": ["RF01"]}],
            },
        ],
    )
    res_all = estimate_benefits(["RF01"], snap)
    # 현대 7% of 3M = 210,000 (capped at 300k) > 신한 100,000; npay blocked by min_spend 5M
    assert res_all["max_discount_amount"] == 210000
    assert res_all["applied_benefits"][0]["id"] == "card_hyundai"

    res_shinhan = estimate_benefits(["RF01"], snap, preferred_card_issuer="신한")
    assert res_shinhan["max_discount_amount"] == 100000
    assert res_shinhan["applied_benefits"][0]["id"] == "card_shinhan"


def test_bundle_pairs_bidirectional_cheaper_and_no_coupon_double_count():
    snap = _sample_snapshot(
        products=[
            {"model_code": "MOD_A", "selling_price": 2000000, "coupon_amount": 100000},
            {"model_code": "MOD_B", "selling_price": 1500000, "coupon_amount": 50000},
        ],
        bundle_pairs=[
            {
                "url": "https://www.lge.co.kr/a",
                "main_model": "MOD_A",
                "main_name": "제품A",
                "main_price": 1900000,
                "main_discount": 100000,
                "partner_model": "MOD_B",
                "partner_name": "제품B",
                "partner_price": 1400000,
                "partner_discount": 100000,
            },
            {
                "url": "https://www.lge.co.kr/b",
                "main_model": "MOD_B",
                "main_name": "제품B",
                "main_price": 1350000,
                "main_discount": 150000,
                "partner_model": "MOD_A",
                "partner_name": "제품A",
                "partner_price": 1700000,
                "partner_discount": 300000,
            },
        ],
    )
    res = estimate_benefits(["MOD_A", "MOD_B"], snap)
    assert res["base_total_price"] == 3500000
    # Cheaper direction: 1,350,000 + 1,700,000 = 3,050,000 (discount 450,000)
    assert res["bundle_applied"]["bundle_total_price"] == 3050000
    assert res["bundle_applied"]["url"] == "https://www.lge.co.kr/b"
    # Must NOT add product coupon_amount (100k + 50k) on top of bundle price
    assert res["estimated_min_price"] == 3050000
    assert res["max_discount_amount"] == 450000
    assert any("쿠폰" in n["reason"] for n in res["needs_check_benefits"])


def test_stacking_never_sums_without_explicit_confirmation():
    snap = _sample_snapshot(
        products=[{"model_code": "DW01", "selling_price": 1000000}],
        benefits=[
            {
                "id": "b_missing_stack",
                "title": "기획전 할인 5만",
                "category": "단품",
                "max_amount": 50000,
                "sources": [{"url": "https://www.lge.co.kr/s1", "models": ["DW01"]}],
            },
            {
                "id": "b_restricted",
                "title": "카드 할인 7%",
                "category": "카드·결제",
                "max_rate_pct": 7,
                "cards": [{"issuers": ["신한"], "kind": "결제일 할인", "rate_pct": 7, "cap": 500000, "channel": "LGE.COM"}],
                "stacking": "다른 혜택과 중복 적용 불가",
                "sources": [{"url": "https://www.lge.co.kr/s2", "models": ["DW01"]}],
            },
        ],
    )
    res = estimate_benefits(["DW01"], snap)
    # 7% of 1,000,000 = 70,000 > 50,000; must NOT sum to 120,000
    assert res["max_discount_amount"] == 70000
    assert res["estimated_min_price"] == 930000
    assert [b["id"] for b in res["applied_benefits"]] == ["b_restricted"]
    assert any(n["id"] == "b_missing_stack" and "중복" in n["reason"] for n in res["needs_check_benefits"])

    # When both explicitly allow stacking, summing is permitted
    snap_allow = _sample_snapshot(
        products=[{"model_code": "DW01", "selling_price": 1000000}],
        benefits=[
            {
                "id": "b_allow_1",
                "title": "쿠폰 5만",
                "category": "단품",
                "max_amount": 50000,
                "stacking": "타 혜택과 중복 적용 가능",
                "sources": [{"url": "https://www.lge.co.kr/s1", "models": ["DW01"]}],
            },
            {
                "id": "b_allow_2",
                "title": "카드 할인 7%",
                "category": "카드·결제",
                "max_rate_pct": 7,
                "cards": [{"issuers": ["신한"], "kind": "결제일 할인", "rate_pct": 7, "cap": 500000, "channel": "LGE.COM"}],
                "stacking": "쿠폰과 중복 적용 가능",
                "sources": [{"url": "https://www.lge.co.kr/s2", "models": ["DW01"]}],
            },
        ],
    )
    res_allow = estimate_benefits(["DW01"], snap_allow)
    assert res_allow["max_discount_amount"] == 120000
    assert res_allow["estimated_min_price"] == 880000


def test_image_read_and_health_warn_and_notice():
    snap = _sample_snapshot(
        health_status="warn",
        products=[{"model_code": "EV01", "selling_price": 1000000}],
        benefits=[
            {
                "id": "ev_img",
                "title": "이미지 이벤트 3만",
                "category": "제휴·회원·이벤트",
                "max_amount": 30000,
                "image_read": True,
                "sources": [{"url": "https://www.lge.co.kr/ev", "models": ["EV01"]}],
            }
        ],
    )
    res = estimate_benefits(["EV01"], snap)
    assert res["health_status"] == "warn"
    assert res["health_notice"] == "혜택 정보 확인 중"
    assert res["applied_benefits"][0]["image_read"] is True
    assert res["notice"] == NOTICE_TEXT


def test_lgb_client_ttl_cache_and_fallback():
    calls = {"n": 0}
    now = {"t": 100.0}

    def ok_fetcher(url: str, headers: dict, timeout: float) -> str:
        calls["n"] += 1
        assert headers.get("X-LGB-Key") == "secret-key"
        return json.dumps(_sample_snapshot(products=[{"model_code": "A1", "selling_price": 500000}]))

    client = LgbClient(
        base_url="http://127.0.0.1:5678",
        api_key="secret-key",
        cache_ttl_s=600.0,
        fetcher=ok_fetcher,
        clock=lambda: now["t"],
    )
    s1, fb1, err1 = client.get_snapshot()
    s2, fb2, err2 = client.get_snapshot()
    assert calls["n"] == 1
    assert fb1 is False and err1 is None and s1 is not None
    assert fb2 is False and err2 is None and s2 == s1

    # Advance clock past TTL and simulate outage -> returns stale cache with fallback_used=True
    now["t"] = 800.0

    def fail_fetcher(url: str, headers: dict, timeout: float) -> str:
        raise urllib.error.URLError("connection refused")

    client.fetcher = fail_fetcher
    s3, fb3, err3 = client.get_snapshot()
    assert s3 == s1
    assert fb3 is True
    assert err3 is not None
    assert "secret-key" not in err3

    # Without any prior cache on failure -> snapshot is None, fallback_used=True
    cold = LgbClient(base_url="http://127.0.0.1:5678", api_key="secret-key", fetcher=fail_fetcher)
    s4, fb4, err4 = cold.get_snapshot()
    assert s4 is None
    assert fb4 is True
    assert err4 is not None

    # Empty API key returns clean unavailable without calling fetcher
    no_key = LgbClient(base_url="http://127.0.0.1:5678", api_key="", fetcher=ok_fetcher)
    s5, fb5, err5 = no_key.get_snapshot()
    assert s5 is None and fb5 is True and err5 is not None

    # Non-ASCII placeholder key produces a clear key-format error, not a parse error
    def unicode_fail_fetcher(url: str, headers: dict, timeout: float) -> str:
        raise UnicodeEncodeError("latin-1", headers["X-LGB-Key"], 0, 1, "ordinal not in range(256)")

    bad_key = LgbClient(base_url="http://127.0.0.1:5678", api_key="한글플레이스홀더", fetcher=unicode_fail_fetcher)
    s6, fb6, err6 = bad_key.get_snapshot()
    assert s6 is None and fb6 is True and "형식" in (err6 or "")


def test_separates_conditional_subscription_and_installment_benefits():
    snap = _sample_snapshot(
        products=[{"model_code": "D646SLL091", "selling_price": 5050000, "card_discount_amount": 353500}],
        benefits=[
            {
                "id": "card_7",
                "title": "카드 결제일 할인 7%",
                "category": "카드·결제",
                "channels": ["LGE.COM"],
                "max_rate_pct": 7,
                "cards": [{"issuers": ["신한"], "kind": "결제일 할인", "rate_pct": 7, "cap": 1000000, "channel": "LGE.COM"}],
                "stacking": "결제일 할인은 카드 서비스와 중복 지급 불가",
                "sources": [{"url": "https://www.lge.co.kr/c", "models": ["D646SLL091"]}],
            },
            {
                "id": "sub_3",
                "title": "구독 · 월 구독료 할인 쿠폰(전 회차) 3%",
                "category": "구독",
                "channels": ["LGE.COM"],
                "max_rate_pct": 3,
                "sources": [{"url": "https://www.lge.co.kr/sub", "models": ["D646SLL091"]}],
            },
            {
                "id": "sub_title_only",
                "title": "구독 · 블프 특가 최대 33%",
                "category": "제휴·회원·이벤트",
                "channels": ["LGE.COM"],
                "max_rate_pct": 33,
                "sources": [{"url": "https://www.lge.co.kr/sub2", "models": ["D646SLL091"]}],
            },
            {
                "id": "pkg_no_rules_single",
                "title": "다품목 패키지 할인",
                "category": "다품목·패키지",
                "channels": ["LGE.COM"],
                "max_amount": 399500,
                "sources": [{"url": "https://www.lge.co.kr/pkg", "models": ["D646SLL091"]}],
            },
            {
                "id": "reward_1",
                "title": "교체보상 · 드로어 냉장고 교체보상",
                "category": "제휴·회원·이벤트",
                "channels": ["LGE.COM"],
                "max_amount": 150000,
                "sources": [{"url": "https://www.lge.co.kr/rew", "models": ["D646SLL091"]}],
            },
            {
                "id": "story_1",
                "title": "사연 응모 이벤트 안내",
                "category": "사용 보상",
                "channels": ["LGE.COM"],
                "max_amount": 200000,
                "sources": [{"url": "https://www.lge.co.kr/story", "models": ["D646SLL091"]}],
            },
            {
                "id": "inst_12",
                "title": "LGE.COM · 최대 12개월 무이자 할부",
                "category": "카드·결제",
                "channels": ["LGE.COM"],
                "cards": [{"issuers": ["신한"], "kind": "무이자 할부", "installment_months": 12, "channel": "LGE.COM"}],
                "sources": [{"url": "https://www.lge.co.kr/inst", "models": ["D646SLL091"]}],
            },
        ],
    )
    res = estimate_benefits(["D646SLL091"], snap)
    assert [b["id"] for b in res["applied_benefits"]] == ["card_7"]
    assert res["max_discount_amount"] == 353500
    assert res["estimated_min_price"] == 4696500
    reasons = {n["id"]: n["reason"] for n in res["needs_check_benefits"]}
    assert "구독 전용" in reasons["sub_3"]
    assert "구독 전용" in reasons["sub_title_only"]
    assert "다품목 2개 이상" in reasons["pkg_no_rules_single"]
    assert "조건부 추가 혜택" in reasons["reward_1"]
    assert "조건부 추가 혜택" in reasons["story_1"]
    assert "무이자 할부" in reasons["inst_12"]


def test_lgecom_official_coupon_plus_card_breakdown():
    snap = _sample_snapshot(
        products=[
            {
                "model_code": "AS155GWDL",
                "display_name": "LG 퓨리케어 공기청정기",
                "selling_price": 849000,
                "coupon_amount": 50000,
                "card_name": "신한",
                "card_rate": 7,
                "card_discount_amount": 55900,
                "last_benefit_price": 743100,
                "url": "https://www.lge.co.kr/benefits/exhibitions/detail-PE01015002",
            }
        ],
        benefits=[
            {
                "id": "card_7",
                "title": "카드 결제일 할인 7%",
                "category": "카드·결제",
                "channels": ["LGE.COM"],
                "cards": [{"issuers": ["신한", "현대"], "kind": "결제일 할인", "rate_pct": 7, "cap": 1000000, "channel": "LGE.COM"}],
                "stacking": "결제일 할인은 카드 서비스와 중복 지급 불가",
                "sources": [{"url": "https://www.lge.co.kr/c", "models": ["AS155GWDL"]}],
            }
        ],
    )
    res = estimate_benefits(["AS155GWDL"], snap)
    assert res["base_total_price"] == 849000
    assert res["max_discount_amount"] == 105900
    assert res["estimated_min_price"] == 743100
    titles = [b["title"] for b in res["applied_benefits"]]
    assert any("쿠폰" in t for t in titles)
    assert any("카드" in t for t in titles)
    pm = res["per_model"][0]
    assert pm["estimated_price"] == 743100
    assert pm["discount_amount"] == 105900

    # Filtering to a different card issuer uses post-coupon price for card discount
    res_hd = estimate_benefits(["AS155GWDL"], snap, preferred_card_issuer="현대")
    # 7% of (849,000 - 50,000 = 799,000) = 55,930 -> total 105,930
    assert res_hd["max_discount_amount"] == 50000 + round(799000 * 0.07)


def test_multi_item_cart_bundle_plus_non_bundled_and_min_items():
    snap = _sample_snapshot(
        products=[
            {"model_code": "MOD_A", "selling_price": 2000000, "coupon_amount": 100000},
            {"model_code": "MOD_B", "selling_price": 1500000, "coupon_amount": 50000},
            {"model_code": "MOD_C", "selling_price": 849000, "coupon_amount": 50000},
        ],
        bundle_pairs=[
            {
                "url": "https://www.lge.co.kr/b",
                "main_model": "MOD_B",
                "main_name": "제품B",
                "main_price": 1350000,
                "main_discount": 150000,
                "partner_model": "MOD_A",
                "partner_name": "제품A",
                "partner_price": 1700000,
                "partner_discount": 300000,
            }
        ],
        benefits=[
            {
                "id": "multi_2",
                "title": "다품목 결합 2개 이상 10만",
                "category": "다품목·패키지",
                "max_amount": 100000,
                "bundle_rules": [{"min_items": 2, "flat_amount": 100000}],
                "sources": [{"url": "https://www.lge.co.kr/m", "models": ["MOD_C"]}],
            }
        ],
    )
    # 1 item cart: min_items=2 must NOT qualify
    res1 = estimate_benefits(["MOD_C"], snap)
    assert [b["id"] for b in res1["applied_benefits"]] != ["multi_2"]
    assert res1["estimated_min_price"] == 799000

    # 3 item cart: MOD_A+MOD_B bundle (3,050,000, -450,000) + MOD_C multi_2 (100,000) > MOD_C coupon (50,000)
    res3 = estimate_benefits(["MOD_A", "MOD_B", "MOD_C"], snap)
    assert res3["base_total_price"] == 4349000
    assert res3["bundle_applied"]["bundle_total_price"] == 3050000
    assert res3["max_discount_amount"] == 550000
    assert res3["estimated_min_price"] == 3799000
    assert res3["per_model"][0]["in_bundle"] is True
    assert res3["per_model"][1]["in_bundle"] is True
    assert res3["per_model"][2]["in_bundle"] is False


def test_no_double_count_card_and_variable_package_rate_prefers_exact_bundle_pair():
    snap = _sample_snapshot(
        products=[
            {
                "model_code": "D646MEE021",
                "display_name": "냉장고",
                "selling_price": 3170000,
                "coupon_amount": 270000,
                "card_name": "신한",
                "card_rate": 7,
                "card_discount_amount": 203000,
            }
        ],
        bundle_pairs=[
            {
                "url": "https://www.lge.co.kr/refrigerators/d646mee021",
                "main_model": "D646MEE021",
                "main_name": "냉장고",
                "main_price": 2853000,
                "main_discount": 317000,
                "partner_model": "Z386MEE221",
                "partner_name": "김치톡톡",
                "partner_price": 1522900,
                "partner_discount": 567100,
            }
        ],
        benefits=[
            {
                "id": "card_7",
                "title": "카드 결제일 할인 7%",
                "category": "카드·결제",
                "channels": ["LGE.COM"],
                "cards": [{"issuers": ["신한"], "kind": "결제일 할인", "rate_pct": 7, "cap": 1000000, "channel": "LGE.COM"}],
                "stacking": "결제일 할인은 카드 서비스와 중복 지급 불가",
                "sources": [{"url": "https://www.lge.co.kr/c", "models": ["D646MEE021", "Z386MEE221"]}],
            },
            {
                "id": "pkg_max20",
                "title": "가전 번들 할인 · 단짝 가전(제품별 최대 20%)",
                "category": "다품목·패키지",
                "channels": ["LGE.COM"],
                "max_rate_pct": 20,
                "bundle_rules": [{"discount_rate": 0.2, "required_products": ["REFRIGERATOR", "KIMCHI_REFRIGERATOR"]}],
                "sources": [{"url": "https://www.lge.co.kr/pkg", "models": ["D646MEE021", "Z386MEE221"]}],
            },
        ],
    )
    res = estimate_benefits(
        ["D646MEE021", "Z386MEE221"],
        snap,
        catalog_prices={"Z386MEE221": 2090000},
        catalog_names={"Z386MEE221": "김치톡톡"},
    )
    assert res["base_total_price"] == 5260000
    assert res["bundle_applied"] is not None
    assert res["bundle_applied"]["bundle_total_price"] == 4375900
    assert res["max_discount_amount"] == 884100
    assert res["estimated_min_price"] == 4375900
    assert any(n["id"] == "pkg_max20" for n in res["needs_check_benefits"])


def test_bundle_suggestions_for_single_placed_model():
    snap = _sample_snapshot(
        products=[
            {"model_code": "D646MEE021", "selling_price": 3170000},
            {"model_code": "W0082GLE", "selling_price": 450000},
        ],
        bundle_pairs=[
            {
                "url": "https://www.lge.co.kr/refrigerators/d646mee021",
                "main_model": "D646MEE021",
                "main_name": "디오스 냉장고",
                "main_price": 2853000,
                "main_discount": 317000,
                "partner_model": "W0082GLE",
                "partner_name": "와인셀러 8병",
                "partner_price": 369000,
                "partner_discount": 81000,
            }
        ],
    )
    res = estimate_benefits(
        ["D646MEE021"],
        snap,
        available_skus={"D646MEE021", "W0082GLE"},
        catalog_names={"D646MEE021": "디오스 냉장고", "W0082GLE": "와인셀러"},
    )
    assert res["per_model"][0]["display_name"] == "디오스 냉장고"
    assert len(res["bundle_suggestions"]) == 1
    s = res["bundle_suggestions"][0]
    assert s["partner_model"] == "W0082GLE"
    assert s["bundle_discount"] == 398000
    assert s["in_catalog"] is True

    # If solo discount (473,000) already exceeds bundle discount (398,000), do NOT suggest it as extra savings
    snap_solo_higher = _sample_snapshot(
        products=[
            {"model_code": "D646MEE021", "selling_price": 3170000, "coupon_amount": 270000, "card_discount_amount": 203000},
            {"model_code": "W0082GLE", "selling_price": 450000},
        ],
        bundle_pairs=snap["bundle_pairs"],
    )
    res_higher = estimate_benefits(["D646MEE021"], snap_solo_higher, available_skus={"D646MEE021", "W0082GLE"})
    assert res_higher["bundle_suggestions"] == []


def test_sanitizes_non_http_urls_in_benefits_and_bundles():
    snap = _sample_snapshot(
        products=[
            {
                "model_code": "MOD_A",
                "selling_price": 2000000,
                "coupon_amount": 100000,
                "url": "javascript:alert(1)",
            },
            {
                "model_code": "MOD_B",
                "selling_price": 1500000,
                "url": "https://www.lge.co.kr/b",
            },
        ],
        bundle_pairs=[
            {
                "url": "javascript:fetch('https://evil.example')",
                "main_model": "MOD_A",
                "main_name": "제품A",
                "main_price": 1800000,
                "partner_model": "MOD_B",
                "partner_name": "제품B",
                "partner_price": 1300000,
            }
        ],
        benefits=[
            {
                "id": "b_xss",
                "title": "악성 링크 혜택",
                "category": "구독",
                "sources": [{"url": "data:text/html,<script>alert(1)</script>", "models": ["MOD_A"]}],
            },
            {
                "id": "b_ok",
                "title": "정상 링크 혜택",
                "category": "단품",
                "max_amount": 50000,
                "sources": [{"url": "https://www.lge.co.kr/ok", "models": ["MOD_A"]}],
            },
        ],
    )
    res = estimate_benefits(["MOD_A", "MOD_B"], snap)
    assert res["bundle_applied"]["url"] is None
    assert res["per_model"][0]["source_url"] is None
    assert res["per_model"][1]["source_url"] == "https://www.lge.co.kr/b"
    assert all(n["source_url"] is None for n in res["needs_check_benefits"])

    res_single = estimate_benefits(["MOD_A"], snap, available_skus={"MOD_A"})
    assert res_single["bundle_suggestions"][0]["url"] is None


def test_multi_item_bundle_picks_highest_discount_and_compares_against_all_non_bundle():
    snap_four = _sample_snapshot(
        products=[
            {"model_code": "FRIDGE", "selling_price": 3000000},
            {"model_code": "KIMCHI", "selling_price": 2000000},
            {"model_code": "SMALL", "selling_price": 500000},
            {"model_code": "WINE", "selling_price": 400000},
        ],
        bundle_pairs=[
            {
                "url": "https://www.lge.co.kr/b_small",
                "main_model": "SMALL",
                "main_name": "소형",
                "main_price": 470000,
                "partner_model": "WINE",
                "partner_name": "와인",
                "partner_price": 380000,
            },
            {
                "url": "https://www.lge.co.kr/b_big",
                "main_model": "FRIDGE",
                "main_name": "냉장고",
                "main_price": 2500000,
                "partner_model": "KIMCHI",
                "partner_name": "김치",
                "partner_price": 1600000,
            },
        ],
    )
    res_four = estimate_benefits(["FRIDGE", "KIMCHI", "SMALL", "WINE"], snap_four)
    assert res_four["bundle_applied"]["bundle_discount"] == 900000
    assert res_four["bundle_applied"]["bundle_total_price"] == 4100000
    assert res_four["max_discount_amount"] == 900000

    snap_three = _sample_snapshot(
        products=[
            {"model_code": "A1", "selling_price": 2000000, "coupon_amount": 150000},
            {"model_code": "A2", "selling_price": 1000000, "coupon_amount": 100000},
            {"model_code": "A3", "selling_price": 1000000, "coupon_amount": 50000},
        ],
        bundle_pairs=[
            {
                "url": "https://www.lge.co.kr/weak_bundle",
                "main_model": "A1",
                "main_name": "A1",
                "main_price": 1970000,
                "partner_model": "A2",
                "partner_name": "A2",
                "partner_price": 980000,
            }
        ],
    )
    res_three = estimate_benefits(["A1", "A2", "A3"], snap_three)
    assert res_three["bundle_applied"] is None
    assert res_three["max_discount_amount"] == 300000
    assert res_three["estimated_min_price"] == 3700000


def test_official_card_discount_applied_without_coupon_and_issuer_normalization():
    snap = _sample_snapshot(
        products=[
            {
                "model_code": "NO_COUPON_1",
                "selling_price": 2000000,
                "coupon_amount": 0,
                "card_name": "신한카드",
                "card_rate": 5,
                "card_discount_amount": 100000,
            },
            {
                "model_code": "NO_COUPON_2",
                "selling_price": 1600000,
                "coupon_amount": 0,
                "card_name": "신한",
                "card_rate": 5,
                "card_discount_amount": 80000,
            },
            {
                "model_code": "KB_ONLY",
                "selling_price": 1000000,
                "coupon_amount": 0,
                "card_name": "국민",
                "card_rate": 7,
                "card_discount_amount": 70000,
            },
        ],
    )
    res1 = estimate_benefits(["NO_COUPON_1"], snap, preferred_card_issuer="신한")
    assert res1["max_discount_amount"] == 100000
    assert res1["estimated_min_price"] == 1900000

    res2 = estimate_benefits(["NO_COUPON_1", "NO_COUPON_2"], snap, preferred_card_issuer="신한")
    assert res2["max_discount_amount"] == 180000
    assert res2["estimated_min_price"] == 3420000

    res_kb = estimate_benefits(["KB_ONLY"], snap, preferred_card_issuer="KB국민")
    assert res_kb["max_discount_amount"] == 70000


def test_prevents_card_double_count_excluded_item_spend_and_expired_benefits():
    snap = _sample_snapshot(
        products=[
            {"model_code": "ITEM_A", "selling_price": 2000000, "card_discount_amount": 140000},
            {"model_code": "ITEM_B", "selling_price": 1000000, "card_discount_amount": 0},
        ],
        benefits=[
            {
                "id": "card_shinhan",
                "title": "신한카드 7%",
                "category": "카드·결제",
                "channels": ["LGE.COM"],
                "cards": [{"issuers": ["신한"], "rate_pct": 7, "cap": 1000000, "channel": "LGE.COM"}],
                "stacking": "쿠폰과 중복 적용 가능",
                "sources": [{"url": "https://www.lge.co.kr/c1", "models": ["ITEM_A", "ITEM_B"]}],
            },
            {
                "id": "card_hyundai",
                "title": "현대카드 7%",
                "category": "카드·결제",
                "channels": ["LGE.COM"],
                "cards": [{"issuers": ["현대"], "rate_pct": 7, "cap": 1000000, "channel": "LGE.COM"}],
                "stacking": "쿠폰과 중복 적용 가능",
                "sources": [{"url": "https://www.lge.co.kr/c2", "models": ["ITEM_A"]}],
            },
            {
                "id": "expired_b",
                "title": "만료된 혜택",
                "category": "단품",
                "max_amount": 500000,
                "period": {"from": "2020-01-01", "until": "2020-01-31"},
                "sources": [{"url": "https://www.lge.co.kr/old", "models": ["ITEM_A"]}],
            },
            {
                "id": "multi_distinct",
                "title": "다품목 2개 추가 할인",
                "category": "다품목·패키지",
                "max_amount": 100000,
                "bundle_rules": [{"min_items": 2}],
                "sources": [{"url": "https://www.lge.co.kr/m", "models": ["ITEM_A"]}],
            },
        ],
    )
    res = estimate_benefits(["ITEM_A", "ITEM_B"], snap)
    # ITEM_B has card_discount_amount=0 so 7% applies ONLY to ITEM_A (2,000,000 * 7% = 140,000)
    # Two cards must NEVER double-count (never 280,000); expired_b must be skipped
    assert res["max_discount_amount"] == 140000
    assert res["estimated_min_price"] == 2860000
    applied_cards = [b for b in res["applied_benefits"] if b.get("category") == "카드·결제"]
    assert len(applied_cards) == 1
    assert not any(b["id"] == "expired_b" for b in res["applied_benefits"])

    # Duplicate SKU ["ITEM_A", "ITEM_A"] must NOT qualify for min_items=2
    res_dup = estimate_benefits(["ITEM_A", "ITEM_A"], snap)
    assert not any(b["id"] == "multi_distinct" for b in res_dup["applied_benefits"])


def test_price_mismatch_metadata_and_lgb_client_negative_cache():
    snap = _sample_snapshot(
        products=[{"model_code": "AS155GWDL", "selling_price": 849000, "coupon_amount": 50000, "card_discount_amount": 55900}],
    )
    res = estimate_benefits(["AS155GWDL"], snap, catalog_prices={"AS155GWDL": 669000})
    assert res["per_model"][0]["catalog_price"] == 669000
    assert res["per_model"][0]["price_mismatch"] is True
    assert res["catalog_total_price"] == 669000

    calls = {"n": 0}
    now = {"t": 10.0}

    def fail_fetcher(url: str, headers: dict, timeout: float) -> str:
        calls["n"] += 1
        raise urllib.error.URLError("down")

    client = LgbClient(
        base_url="http://127.0.0.1:5678",
        api_key="k",
        fetcher=fail_fetcher,
        clock=lambda: now["t"],
        negative_ttl_s=15.0,
    )
    _, fb1, err1 = client.get_snapshot()
    _, fb2, err2 = client.get_snapshot()
    assert fb1 is True and fb2 is True and err1 == err2
    assert calls["n"] == 1

    # force=True bypasses negative cache
    client.get_snapshot(force=True)
    assert calls["n"] == 2

    # Non-http scheme rejected without calling fetcher
    bad_scheme = LgbClient(base_url="file:///etc/passwd", api_key="k", fetcher=fail_fetcher)
    s_bad, fb_bad, err_bad = bad_scheme.get_snapshot()
    assert s_bad is None and fb_bad is True and "URL" in (err_bad or "")


def test_common_all_and_category_benefits_without_models_appear_in_needs_check():
    snap = _sample_snapshot(
        products=[
            {"model_code": "RF01", "selling_price": 2000000, "product": "REFRIGERATOR"},
            {"model_code": "WS01", "selling_price": 1500000, "product": "WASHER"},
        ],
        benefits=[
            {
                "id": "all_shinhan",
                "title": "전 제품 신한카드 7% 결제일 할인",
                "category": "카드·결제",
                "channels": ["LGE.COM"],
                "max_rate_pct": 7,
                "cards": [{"issuers": ["신한"], "rate_pct": 7, "cap": 500000, "channel": "LGE.COM"}],
                "sources": [{"url": "https://www.lge.co.kr/all-card", "products": ["전 제품"], "models": []}],
            },
            {
                "id": "all_lotte_only",
                "title": "롯데카드 18만원 캐시백",
                "category": "카드·결제",
                "channels": ["LGE.COM"],
                "max_amount": 180000,
                "cards": [{"issuers": ["롯데"], "flat_amount": 180000, "min_spend": 200000, "channel": "LGE.COM"}],
                "sources": [{"url": "https://www.lge.co.kr/lotte", "products": ["ALL"]}],
            },
            {
                "id": "cat_ref_only",
                "title": "냉장고 공통 5만원 쿠폰",
                "category": "단품",
                "channels": ["LGE.COM"],
                "max_amount": 50000,
                "sources": [{"url": "https://www.lge.co.kr/ref", "products": ["냉장고"], "models": []}],
            },
            {
                "id": "explicit_other_ref",
                "title": "특정 냉장고 전용 10만원 할인",
                "category": "단품",
                "channels": ["LGE.COM"],
                "max_amount": 100000,
                "sources": [{"url": "https://www.lge.co.kr/ref-spec", "products": ["냉장고"], "models": ["OTHER_SKU"]}],
            },
            {
                "id": "all_sub_cond",
                "title": "첫 구독 10만P 증정",
                "category": "구독",
                "channels": ["LGE.COM"],
                "max_amount": 100000,
                "sources": [{"url": "https://www.lge.co.kr/sub", "products": ["전 제품"], "models": []}],
            },
        ],
    )

    # 1) RF01 (refrigerator via catalog_categories & wine_cellar alias)
    res_rf = estimate_benefits(
        ["RF01"],
        snap,
        catalog_prices={"RF01": 2000000},
        catalog_categories={"RF01": "refrigerator"},
    )
    assert res_rf["max_discount_amount"] == 0
    assert res_rf["applied_benefits"] == []
    needs_by_id = {n["id"]: n for n in res_rf["needs_check_benefits"]}
    assert "all_shinhan" in needs_by_id
    assert "전 제품 공통 혜택" in needs_by_id["all_shinhan"]["reason"]
    assert "cat_ref_only" in needs_by_id
    assert "냉장고 공통 혜택" in needs_by_id["cat_ref_only"]["reason"]
    assert "all_sub_cond" in needs_by_id
    assert "전 제품 공통 혜택" in needs_by_id["all_sub_cond"]["reason"]
    assert "구독" in needs_by_id["all_sub_cond"]["reason"]
    # Explicit model list must NOT fall back to category match
    assert "explicit_other_ref" not in needs_by_id

    # wine_cellar maps to 냉장고
    res_wine = estimate_benefits(
        ["WINE01"],
        snap,
        catalog_prices={"WINE01": 1000000},
        catalog_categories={"WINE01": "wine_cellar"},
    )
    assert any(n["id"] == "cat_ref_only" and "냉장고 공통 혜택" in n["reason"] for n in res_wine["needs_check_benefits"])

    # WS01 (washer) must NOT match cat_ref_only
    res_ws = estimate_benefits(
        ["WS01"],
        snap,
        catalog_prices={"WS01": 1500000},
        catalog_categories={"WS01": "washer"},
    )
    ws_ids = {n["id"] for n in res_ws["needs_check_benefits"]}
    assert "cat_ref_only" not in ws_ids
    assert "all_shinhan" in ws_ids

    # 4) Preferred card issuer filtering on common card benefits
    res_shinhan = estimate_benefits(
        ["RF01"],
        snap,
        catalog_categories={"RF01": "refrigerator"},
        preferred_card_issuer="신한",
    )
    sh_ids = {n["id"] for n in res_shinhan["needs_check_benefits"]}
    assert "all_shinhan" in sh_ids
    assert "all_lotte_only" not in sh_ids

    # 5) Fallback category detection via snapshot['products'][i]['product'] when catalog_categories omitted
    res_no_cat = estimate_benefits(["RF01"], snap)
    assert any(n["id"] == "cat_ref_only" and "냉장고 공통 혜택" in n["reason"] for n in res_no_cat["needs_check_benefits"])


def test_multi_item_ceiling_without_rules_never_clamps_cart_to_zero():
    snap = _sample_snapshot(
        products=[
            {"model_code": "D646MEE021", "display_name": "냉장고", "product": "REFRIGERATOR", "selling_price": 3170000, "coupon_amount": 317000, "card_discount_amount": 199700},
            {"model_code": "Z386MEE221", "display_name": "김치냉장고", "product": "KIMCHI_REFRIGERATOR", "selling_price": 2090000, "coupon_amount": 200000, "card_discount_amount": 132300},
        ],
        benefits=[
            {
                "id": "lgb_card_pe01056015_bundle_multi_item",
                "title": "다품목 혜택 · 최대 625만 캐시백 + 최대 140만P",
                "category": "다품목·패키지",
                "channels": ["LGE.COM"],
                "period": {"from": "2026-12-01", "until": "2026-12-31"},
                "max_amount": 6250000,
                "bundle_rules": [],
                "sources": [{"url": "https://www.lge.co.kr/benefits/exhibitions/detail-PE01056015", "products": ["냉장고", "김치냉장고"], "models": ["D646MEE021", "Z386MEE221"]}],
            },
            {
                "id": "card_bill_7",
                "title": "결제일 할인 7%",
                "category": "카드·결제",
                "channels": ["LGE.COM"],
                "period": {"from": "2026-12-01", "until": "2026-12-31"},
                "cards": [{"issuers": ["신한"], "kind": "결제일 할인", "rate_pct": 7, "cap": 1000000, "channel": "LGE.COM"}],
                "sources": [{"url": "https://www.lge.co.kr/benefits/exhibitions/detail-PE01056015", "products": ["냉장고", "김치냉장고"], "models": ["D646MEE021", "Z386MEE221"]}],
            },
        ],
    )
    res = estimate_benefits(["D646MEE021", "Z386MEE221"], snap)
    # 5,260,000 - (517,000 coupon + 332,010 card = 849,010) = 4,410,990 (NEVER clamped to 0!)
    assert res["estimated_min_price"] > 0
    assert res["max_discount_amount"] < res["base_total_price"]
    assert not any(b["id"] == "lgb_card_pe01056015_bundle_multi_item" for b in res["applied_benefits"])
    multi_chk = next(n for n in res["needs_check_benefits"] if n["id"] == "lgb_card_pe01056015_bundle_multi_item")
    assert multi_chk["is_max_cap"] is True
    assert multi_chk["discount_amount"] == 6250000


def test_multi_item_deterministic_bundle_rules_tiers():
    snap = _sample_snapshot(
        products=[
            {"model_code": "M1", "selling_price": 1000000},
            {"model_code": "M2", "selling_price": 1000000},
            {"model_code": "M3", "selling_price": 1000000},
        ],
        benefits=[
            {
                "id": "tiered_multi",
                "title": "다품목 금액 구간 할인",
                "category": "다품목·패키지",
                "channels": ["LGE.COM"],
                "stacking": "쿠폰과 중복 적용 가능",
                "bundle_rules": [
                    {"min_items": 2, "flat_amount": 100000},
                    {"min_items": 3, "flat_amount": 300000},
                ],
                "sources": [{"url": "https://www.lge.co.kr/multi", "models": ["M1", "M2", "M3"]}],
            }
        ],
    )
    res1 = estimate_benefits(["M1"], snap)
    assert res1["max_discount_amount"] == 0
    assert any(n["id"] == "tiered_multi" for n in res1["needs_check_benefits"])

    res2 = estimate_benefits(["M1", "M2"], snap)
    assert res2["max_discount_amount"] == 100000

    res3 = estimate_benefits(["M1", "M2", "M3"], snap)
    assert res3["max_discount_amount"] == 300000


def test_disjoint_per_model_non_stackable_promotions_combine_safely():
    snap = _sample_snapshot(
        products=[
            {"model_code": "SKU_A", "selling_price": 2000000, "product": "TV"},
            {"model_code": "SKU_B", "selling_price": 2000000, "product": "WASHER"},
        ],
        benefits=[
            {
                "id": "promo_a",
                "title": "TV 단독 10만원 할인",
                "category": "기획전",
                "channels": ["LGE.COM"],
                "max_amount": 100000,
                "sources": [{"url": "https://www.lge.co.kr/tv", "products": ["TV"], "models": ["SKU_A"]}],
            },
            {
                "id": "promo_a_alt",
                "title": "TV 중복불가 5만원 할인",
                "category": "기획전",
                "channels": ["LGE.COM"],
                "max_amount": 50000,
                "sources": [{"url": "https://www.lge.co.kr/tv2", "products": ["TV"], "models": ["SKU_A"]}],
            },
            {
                "id": "promo_b",
                "title": "세탁기 단독 15만원 할인",
                "category": "기획전",
                "channels": ["LGE.COM"],
                "max_amount": 150000,
                "sources": [{"url": "https://www.lge.co.kr/washer", "products": ["세탁기"], "models": ["SKU_B"]}],
            },
        ],
    )
    res = estimate_benefits(["SKU_A", "SKU_B"], snap)
    applied_ids = {b["id"] for b in res["applied_benefits"]}
    assert applied_ids == {"promo_a", "promo_b"}
    assert res["max_discount_amount"] == 250000


def test_metadata_enrichment_title_sanitization_and_needs_check_dedup():
    snap = _sample_snapshot(
        products=[
            {"model_code": "Z326GB3", "display_name": "김치냉장고", "product": "KIMCHI_REFRIGERATOR", "selling_price": 1860000, "card_discount_amount": 10000},
            {"model_code": "BEF3AMB4E", "display_name": "인덕션", "product": "COOKING", "selling_price": 1940000, "card_discount_amount": 10000},
        ],
        benefits=[
            {
                "id": "hid_tab_1",
                "title": "(숨은 탭) LGE.COM 단독 결제 혜택 - 최대 무이자 할부 12개월",
                "category": "카드·결제",
                "channels": ["LGE.COM"],
                "period": {"from": "2026-12-01", "until": "2026-12-31"},
                "cards": [{"issuers": ["신한", "현대"], "kind": "무이자 할부", "installment_months": [12], "min_spend": 1000000}],
                "sources": [{"url": "https://www.lge.co.kr/p1", "products": ["김치냉장고"], "models": ["Z326GB3"]}],
            },
            {
                "id": "sub_dup_1",
                "title": "구독 · LGE.COM 첫 구독 시 최대 10만P 증정",
                "category": "구독",
                "channels": ["LGE.COM"],
                "max_amount": 100000,
                "period": {"from": "2026-12-01", "until": "2026-12-31"},
                "conditions": ["첫 구독 고객 대상"],
                "sources": [{"url": "https://www.lge.co.kr/s1", "products": ["전 제품"]}],
            },
            {
                "id": "sub_dup_2",
                "title": "구독 · LGE.COM 첫 구독 시 최대 10만P 증정",
                "category": "구독",
                "channels": ["LGE.COM"],
                "max_amount": 100000,
                "period": {"from": "2026-12-01", "until": "2026-12-31"},
                "conditions": ["첫 구독 고객 대상"],
                "sources": [{"url": "https://www.lge.co.kr/s2", "products": ["전 제품"]}],
            },
            {
                "id": "card_lotte_win",
                "title": "롯데카드 18만원 캐시백",
                "category": "카드·결제",
                "channels": ["LGE.COM"],
                "period": {"from": "2026-12-01", "until": "2026-12-31"},
                "cards": [{"issuers": ["롯데"], "kind": "캐시백", "flat_amount": 180000, "min_spend": 200000, "cap": 180000}],
                "conditions": ["행사 모델 결제 시"],
                "sources": [{"url": "https://www.lge.co.kr/c1", "products": ["김치냉장고", "전 제품"], "models": ["Z326GB3"]}],
            },
        ],
    )
    res = estimate_benefits(["Z326GB3", "BEF3AMB4E"], snap)
    lotte = next(b for b in res["applied_benefits"] if b["id"] == "card_lotte_win")
    assert lotte["period"] == {"from": "2026-12-01", "until": "2026-12-31"}
    assert lotte["target_products"] == ["김치냉장고"]
    assert lotte["matched_models"] == ["Z326GB3"]
    assert lotte["issuers"] == ["롯데"]
    assert lotte["card_detail"]["min_spend"] == 200000
    assert lotte["conditions"] == ["행사 모델 결제 시"]

    sub_items = [n for n in res["needs_check_benefits"] if "첫 구독" in n["title"]]
    assert len(sub_items) == 1
    assert sub_items[0]["period"] == {"from": "2026-12-01", "until": "2026-12-31"}
    assert sub_items[0]["is_max_cap"] is True

    inst_item = next(n for n in res["needs_check_benefits"] if "무이자 할부" in n["title"])
    assert not inst_item["title"].startswith("(숨은 탭)")
    assert inst_item["matched_models"] == ["Z326GB3"]
    assert inst_item["issuers"] == ["신한", "현대"]


def test_issuer_normalization_dual_issuer_and_no_card_mode():
    assert normalize_issuer("LGE.COM 신한카드") == "신한"
    assert normalize_issuer("하나Pay카드") == "하나"
    assert normalize_issuer("현대카드M") == "현대"
    assert normalize_issuer("Trip to 로카 롯데카드") == "롯데"
    assert normalize_issuer("비씨카드") == "BC"

    snap = _sample_snapshot(
        products=[
            {
                "model_code": "M1",
                "display_name": "김치냉장고",
                "product": "KIMCHI_REFRIGERATOR",
                "selling_price": 2000000,
                "coupon_amount": 100000,
                "card_discount_amount": 133000,
            }
        ],
        benefits=[
            {
                "id": "kakaopay_bc",
                "title": "카카오페이 X 비씨카드 15만원 이상 결제 시 8% 할인 혜택",
                "category": "카드·결제",
                "channels": ["LGE.COM"],
                "cards": [
                    {
                        "issuers": ["BC"],
                        "card_name": "카카오페이 X 비씨카드",
                        "kind": "즉시 할인",
                        "rate_pct": 8,
                        "min_spend": 150000,
                        "cap": 1000000,
                        "channel": "LGE.COM",
                    }
                ],
                "sources": [{"url": "https://www.lge.co.kr/bc", "models": ["M1"]}],
            }
        ],
    )
    res_bc = estimate_benefits(["M1"], snap, preferred_card_issuer="BC")
    assert res_bc["max_discount_amount"] == 100000 + 152000

    res_kp = estimate_benefits(["M1"], snap, preferred_card_issuer="카카오페이")
    assert res_kp["max_discount_amount"] == 100000 + 152000
    assert "BC" in res_kp["applied_benefits"][1]["issuers"]
    assert "카카오페이" in res_kp["applied_benefits"][1]["issuers"]

    res_none = estimate_benefits(["M1"], snap, preferred_card_issuer="NONE")
    assert res_none["max_discount_amount"] == 100000
    assert all(b.get("category") != "카드·결제" for b in res_none["applied_benefits"])
    assert res_none["selected_card_summary"]["mode"] == "none"


def test_affiliate_card_toggle_separates_special_cards_when_disabled():
    snap = _sample_snapshot(
        products=[
            {
                "model_code": "RF10",
                "display_name": "냉장고",
                "product": "REFRIGERATOR",
                "selling_price": 2000000,
                "coupon_amount": 100000,
                "card_discount_amount": 133000,
            }
        ],
        benefits=[
            {
                "id": "card_bill_7",
                "title": "결제일 할인 7%",
                "category": "카드·결제",
                "channels": ["LGE.COM"],
                "cards": [
                    {
                        "issuers": ["신한", "현대", "롯데", "KB국민", "우리"],
                        "kind": "결제일 할인",
                        "rate_pct": 7,
                        "cap": 1000000,
                        "channel": "LGE.COM",
                    }
                ],
                "sources": [{"url": "https://www.lge.co.kr/bill7", "models": ["RF10"]}],
            },
            {
                "id": "card_loca_180k",
                "title": "Trip to 로카 롯데카드 20만원 이상 결제 시 18만 캐시백 혜택",
                "category": "카드·결제",
                "channels": ["LGE.COM"],
                "cards": [
                    {
                        "issuers": ["롯데"],
                        "card_name": "Trip to 로카 롯데카드",
                        "kind": "캐시백",
                        "flat_amount": 180000,
                        "min_spend": 200000,
                        "channel": "LGE.COM",
                    }
                ],
                "sources": [{"url": "https://www.lge.co.kr/loca", "models": ["RF10"]}],
            },
            {
                "id": "card_shinhan_plus_10",
                "title": "LGE.COM 신한카드 플러스 서비스 이용 및 50만원 이상 결제 시 10% 캐시백 혜택",
                "category": "카드·결제",
                "channels": ["LGE.COM"],
                "cards": [
                    {
                        "issuers": ["신한"],
                        "card_name": "LGE.COM 신한카드",
                        "kind": "캐시백",
                        "rate_pct": 10,
                        "min_spend": 500000,
                        "cap": 1000000,
                        "channel": "LGE.COM",
                    }
                ],
                "sources": [{"url": "https://www.lge.co.kr/shplus", "models": ["RF10"]}],
            },
        ],
    )

    res_no_aff = estimate_benefits(["RF10"], snap, include_affiliate_cards=False)
    # 7% of 1,900,000 = 133,000 + 100,000 coupon
    assert res_no_aff["max_discount_amount"] == 233000
    card_app = next(b for b in res_no_aff["applied_benefits"] if b["category"] == "카드·결제")
    assert card_app["id"] == "card_bill_7"
    assert res_no_aff["selected_card_summary"]["is_affiliate_card"] is False
    aff_needs = [n for n in res_no_aff["needs_check_benefits"] if n.get("is_affiliate_card")]
    assert len(aff_needs) >= 2
    assert all("제휴카드" in n["reason"] for n in aff_needs)

    res_with_aff = estimate_benefits(["RF10"], snap, include_affiliate_cards=True)
    # 신한 플러스 10% of 1,900,000 = 190,000 + 100,000 coupon
    assert res_with_aff["max_discount_amount"] == 290000
    card_app_aff = next(b for b in res_with_aff["applied_benefits"] if b["category"] == "카드·결제")
    assert card_app_aff["id"] == "card_shinhan_plus_10"
    assert card_app_aff["is_affiliate_card"] is True
    assert res_with_aff["selected_card_summary"]["is_affiliate_card"] is True


def test_per_model_payment_benefits_enables_all_issuers_and_groups_tied_cards():
    pb_rows = [
        {"kind": "결제일 할인", "card": "신한카드", "rate": 7, "cap": 1000000, "min_spend": 500000},
        {"kind": "결제일 할인", "card": "현대카드", "rate": 7, "cap": 1000000, "min_spend": 500000},
        {"kind": "결제일 할인", "card": "KB국민카드", "rate": 7, "cap": 1000000, "min_spend": 500000},
        {"kind": "결제일 할인", "card": "롯데카드", "rate": 7, "cap": 1000000, "min_spend": 500000},
        {"kind": "결제일 할인", "card": "우리카드", "rate": 7, "cap": 1000000, "min_spend": 500000},
        {"kind": "제휴카드", "card": "LGE.COM 신한카드", "rate": 10, "cap": 1000000, "min_spend": 500000},
        {"kind": "간편결제", "card": "카카오페이", "rate": 8, "cap": 1000000, "min_spend": None},
        {"kind": "간편결제", "card": "토스페이", "rate": 1, "cap": 20000, "min_spend": None},
        {"kind": "무이자 할부", "card": "신한카드", "min_spend": 1000000, "months": None},
        {"kind": "특별 캐시백", "benefit": "현대카드M 최대 30만원 + 30만 M포인트 사용 혜택"},
    ]
    snap = _sample_snapshot(
        products=[
            {
                "model_code": "M_PDP",
                "display_name": "LG 냉장고",
                "product": "REFRIGERATOR",
                "selling_price": 2000000,
                "coupon_amount": 100000,
                "card_name": "신한",
                "card_rate": 7,
                "card_discount_amount": 133000,
                "payment_benefits": {"url": "https://www.lge.co.kr/rf/m_pdp", "rows": pb_rows},
            },
            {
                "model_code": "SMALL_1",
                "display_name": "소형1",
                "product": "COOKING",
                "selling_price": 400000,
                "coupon_amount": 0,
                "card_name": "신한",
                "card_rate": 7,
                "card_discount_amount": 28000,
                "payment_benefits": {"url": "https://www.lge.co.kr/s1", "rows": pb_rows},
            },
            {
                "model_code": "SMALL_2",
                "display_name": "소형2",
                "product": "DISHWASHER",
                "selling_price": 400000,
                "coupon_amount": 0,
                "card_name": "신한",
                "card_rate": 7,
                "card_discount_amount": 28000,
                "payment_benefits": {"url": "https://www.lge.co.kr/s2", "rows": pb_rows},
            },
            {
                "model_code": "EXCL_PDP",
                "display_name": "제외모델",
                "product": "VACUUM",
                "selling_price": 1000000,
                "coupon_amount": 0,
                "card_discount_amount": 0,
                "payment_benefits": {"url": "https://www.lge.co.kr/ex", "rows": pb_rows},
            },
        ],
        benefits=[],
    )

    for iss in ("현대", "KB국민", "롯데", "우리"):
        r = estimate_benefits(["M_PDP"], snap, preferred_card_issuer=iss, include_affiliate_cards=False)
        assert r["max_discount_amount"] == 100000 + 133000, f"failed for {iss}"

    r_kp = estimate_benefits(["M_PDP"], snap, preferred_card_issuer="카카오페이", include_affiliate_cards=False)
    assert r_kp["max_discount_amount"] == 100000 + 152000

    r_tp = estimate_benefits(["M_PDP"], snap, preferred_card_issuer="토스페이", include_affiliate_cards=False)
    assert r_tp["max_discount_amount"] == 100000 + 19000

    r_sh_off = estimate_benefits(["M_PDP"], snap, preferred_card_issuer="신한", include_affiliate_cards=False)
    assert r_sh_off["max_discount_amount"] == 100000 + 133000
    assert any(n.get("is_affiliate_card") and "제휴카드" in n["reason"] for n in r_sh_off["needs_check_benefits"])

    r_sh_on = estimate_benefits(["M_PDP"], snap, preferred_card_issuer="신한", include_affiliate_cards=True)
    assert r_sh_on["max_discount_amount"] == 100000 + 190000

    # Tied issuers without easy-pay/affiliate (restrict by testing small+small or checking tied 7% merged entry)
    r_tied = estimate_benefits(["SMALL_1", "SMALL_2"], snap, preferred_card_issuer="KB국민", include_affiliate_cards=False)
    # 400k + 400k = 800k qualifies for min_spend=500k! 7% of 800k = 56,000
    assert r_tied["max_discount_amount"] == 56000

    # When only 7% rows tie on ALL, verify merged issuers contains all 5 banks
    pb_7_only = [r for r in pb_rows if r["kind"] == "결제일 할인"]
    snap_7 = _sample_snapshot(
        products=[{
            "model_code": "M7",
            "selling_price": 2000000,
            "coupon_amount": 100000,
            "card_discount_amount": 133000,
            "payment_benefits": {"url": "https://www.lge.co.kr/m7", "rows": pb_7_only},
        }],
        benefits=[],
    )
    r_all_7 = estimate_benefits(["M7"], snap_7, include_affiliate_cards=False)
    card_7 = next(b for b in r_all_7["applied_benefits"] if b["category"] == "카드·결제")
    assert set(card_7["issuers"]) == {"KB국민", "롯데", "신한", "우리", "현대"}

    # card_discount_amount == 0 blocks payment_benefits card discounts
    r_excl = estimate_benefits(["EXCL_PDP"], snap, preferred_card_issuer="카카오페이", include_affiliate_cards=True)
    assert r_excl["max_discount_amount"] == 0


def test_multi_item_category_fallback_combo_flag_and_bundle_alternative():
    snap = _sample_snapshot(
        products=[
            {
                "model_code": "RF_X",
                "display_name": "디오스 냉장고 X",
                "product": "REFRIGERATOR",
                "selling_price": 3000000,
                "coupon_amount": 300000,
                "card_discount_amount": 189000,
                "flags": {"combo": True},
            },
            {
                "model_code": "RF_Y",
                "display_name": "디오스 냉장고 Y",
                "product": "REFRIGERATOR",
                "selling_price": 2500000,
                "coupon_amount": 200000,
                "card_discount_amount": 161000,
                "flags": {"combo": True},
            },
            {
                "model_code": "DW_X",
                "display_name": "트루스팀 식기세척기 X",
                "product": "DISHWASHER",
                "selling_price": 1500000,
                "coupon_amount": 150000,
                "card_discount_amount": 94500,
                "flags": {"combo": True},
            },
        ],
        bundle_pairs=[
            {
                "url": "https://www.lge.co.kr/rfx",
                "main_model": "RF_X",
                "main_name": "디오스 냉장고 X",
                "main_price": 2900000,
                "main_discount": 100000,
                "partner_model": "DW_X",
                "partner_name": "트루스팀 식기세척기 X",
                "partner_price": 1400000,
                "partner_discount": 100000,
            }
        ],
        benefits=[
            {
                "id": "lgb_card_pe01056015_bundle_multi_item",
                "title": "다품목 혜택 · 최대 625만 캐시백 + 최대 140만P",
                "category": "다품목·패키지",
                "channels": ["LGE.COM"],
                "period": {"from": "2026-12-01", "until": "2026-12-31"},
                "max_amount": 6250000,
                "sources": [
                    {
                        "url": "https://www.lge.co.kr/benefits/exhibitions/detail-PE01056015",
                        "products": ["냉장고", "식기세척기"],
                        "models": ["OTHER_SKU_ONLY"],
                    }
                ],
            }
        ],
    )

    res = estimate_benefits(["RF_X", "DW_X"], snap)
    ms = res["multi_item_summary"]
    assert ms["distinct_model_count"] == 2
    assert ms["distinct_product_groups"] == ["냉장고", "식기세척기"]
    assert ms["combo_eligible_models"] == ["DW_X", "RF_X"]
    assert any(b["id"] == "lgb_card_pe01056015_bundle_multi_item" for b in ms["available_multi_benefits"])
    # Bundle discount is 200k vs individual coupon+card > 700k, so bundle loses and moves to bundle_alternative
    assert res["bundle_applied"] is None
    assert res["bundle_alternative"] is not None
    assert res["bundle_alternative"]["bundle_discount"] == 200000
    assert any(n["id"] == "bundle_alternative_pair" for n in res["needs_check_benefits"])

    # Easy-pay warning when 카카오페이 is selected
    res_kp = estimate_benefits(
        ["RF_X", "DW_X"],
        {
            **snap,
            "benefits": snap["benefits"] + [
                {
                    "id": "kp_8",
                    "title": "카카오페이 8%",
                    "category": "카드·결제",
                    "channels": ["LGE.COM"],
                    "cards": [{"issuers": ["카카오페이"], "kind": "즉시 할인", "rate_pct": 8, "cap": 1000000}],
                    "sources": [{"url": "https://www.lge.co.kr/kp", "models": ["RF_X", "DW_X"]}],
                }
            ],
        },
        preferred_card_issuer="카카오페이",
    )
    assert "간편결제" in res_kp["multi_item_summary"]["note"]

    # Same product group warning (2 refrigerators)
    res_same = estimate_benefits(["RF_X", "RF_Y"], snap)
    assert res_same["multi_item_summary"]["distinct_product_groups"] == ["냉장고"]
    assert "동일 제품군" in res_same["multi_item_summary"]["note"]


def _make_test_xlsx(tabs: dict[str, list[list[object]]]) -> bytes:
    """테스트용 최소 순수 Python XLSX 바이트를 생성한다."""
    import io
    import zipfile
    from xml.sax.saxutils import escape

    strings: list[str] = []
    str_idx: dict[str, int] = {}

    def intern(s: str) -> int:
        if s not in str_idx:
            str_idx[s] = len(strings)
            strings.append(s)
        return str_idx[s]

    def col_letter(idx: int) -> str:
        out = ""
        n = idx + 1
        while n > 0:
            n, rem = divmod(n - 1, 26)
            out = chr(65 + rem) + out
        return out

    sheet_xmls: list[tuple[str, str]] = []
    for name, rows in tabs.items():
        row_xml = []
        for r_i, row in enumerate(rows, start=1):
            cells = []
            for c_i, val in enumerate(row):
                if val is None:
                    continue
                ref = f"{col_letter(c_i)}{r_i}"
                if isinstance(val, (int, float)) and not isinstance(val, bool):
                    cells.append(f'<c r="{ref}"><v>{val}</v></c>')
                else:
                    si = intern(str(val))
                    cells.append(f'<c r="{ref}" t="s"><v>{si}</v></c>')
            row_xml.append(f'<row r="{r_i}">{"".join(cells)}</row>')
        xml = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
            f'<sheetData>{"".join(row_xml)}</sheetData></worksheet>'
        )
        sheet_xmls.append((name, xml))

    sst_items = "".join(f"<si><t>{escape(s)}</t></si>" for s in strings)
    sst_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        f'<sst xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" count="{len(strings)}" uniqueCount="{len(strings)}">'
        f"{sst_items}</sst>"
    )
    wb_sheets = "".join(
        f'<sheet name="{escape(name)}" sheetId="{i}" r:id="rId{i}"/>'
        for i, (name, _) in enumerate(sheet_xmls, start=1)
    )
    wb_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
        f"<sheets>{wb_sheets}</sheets></workbook>"
    )
    rels = "".join(
        f'<Relationship Id="rId{i}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet{i}.xml"/>'
        for i in range(1, len(sheet_xmls) + 1)
    )
    rels_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        f"{rels}</Relationships>"
    )
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("xl/workbook.xml", wb_xml)
        zf.writestr("xl/_rels/workbook.xml.rels", rels_xml)
        zf.writestr("xl/sharedStrings.xml", sst_xml)
        for i, (_, sxml) in enumerate(sheet_xmls, start=1):
            zf.writestr(f"xl/worksheets/sheet{i}.xml", sxml)
    return buf.getvalue()


def test_build_snapshot_from_sheets_and_xlsx_parser():
    xlsx_bytes = _make_test_xlsx(
        {
            "요약_현황": [
                ["항목", "값", "설명 / 활용 방법"],
                ["기준시각(KST)", "2026-12-03 10:00:00 KST", "생성 시각"],
                ["수집상태", "ok", "정상 운영 중"],
            ],
            "혜택_마스터": [
                [
                    "benefit_id", "제목", "분류", "채널", "대상_범위", "대상_가전", "대상_모델수",
                    "최대_금액", "최대_할인율(%)", "시작일", "종료일", "중복_규칙", "요약",
                    "받는_조건", "주의사항", "자체검증", "출처_수", "출처_페이지", "대표_URL", "최종_확인시각",
                ],
                [
                    "card_kakaopay_bc",
                    "카카오페이 X 비씨카드 15만원 이상 결제 시 8% 할인 혜택",
                    "카드·결제",
                    "LGE.COM",
                    "확정모델",
                    "냉장고, 김치냉장고",
                    2,
                    None,
                    8,
                    46357.0,
                    46387.0,
                    "카드사 중복 불가",
                    "8% 즉시 할인",
                    "15만원 이상 결제 / 카카오페이 X 비씨카드 결제",
                    "",
                    "",
                    1,
                    "기획전",
                    "https://www.lge.co.kr/kbc",
                    "2026-12-03 09:00:00 KST",
                ],
                [
                    "card_loca_180k",
                    "Trip to 로카 롯데카드 20만원 이상 결제 시 18만 캐시백 혜택",
                    "카드·결제",
                    "LGE.COM",
                    "확정모델",
                    "냉장고",
                    1,
                    180000,
                    None,
                    46357.0,
                    46387.0,
                    "",
                    "",
                    "20만원 이상 결제",
                    "",
                    "",
                    1,
                    "기획전",
                    "https://www.lge.co.kr/loca",
                    "2026-12-03 09:00:00 KST",
                ],
                [
                    "multi_625",
                    "다품목 혜택 · 최대 625만 캐시백 + 최대 140만P",
                    "다품목·패키지",
                    "LGE.COM",
                    "확정모델",
                    "냉장고, 김치냉장고",
                    1,
                    6250000,
                    None,
                    "상시",
                    "상시",
                    "",
                    "",
                    "서로 다른 제품군 2개 이상",
                    "",
                    "",
                    1,
                    "다품목",
                    "https://www.lge.co.kr/multi",
                    "2026-12-03 09:00:00 KST",
                ],
                ["", "", "", ""],
            ],
            "카드_결제조건": [
                [
                    "benefit_id", "혜택명", "카드사", "할인방식", "할인율(%)", "정액할인",
                    "최소결제", "최대한도", "전월실적", "무이자개월", "채널", "제외조건", "시작일", "종료일",
                ],
                [
                    "card_kakaopay_bc",
                    "카카오페이 X 비씨카드 15만원 이상 결제 시 8% 할인 혜택",
                    "BC",
                    "즉시 할인",
                    8,
                    None,
                    150000,
                    1000000,
                    None,
                    None,
                    "LGE.COM",
                    "",
                    46357.0,
                    46387.0,
                ],
                [
                    "card_loca_180k",
                    "Trip to 로카 롯데카드 20만원 이상 결제 시 18만 캐시백 혜택",
                    "롯데",
                    "캐시백",
                    None,
                    180000,
                    200000,
                    None,
                    None,
                    None,
                    "LGE.COM",
                    "",
                    46357.0,
                    46387.0,
                ],
            ],
            "혜택_대상모델": [
                ["benefit_id", "혜택명", "분류", "매칭범위", "대상_가전", "모델코드", "제품명", "판매가", "최대혜택가", "출처_URL"],
                ["card_kakaopay_bc", "카카오페이 X 비씨카드", "카드·결제", "MODEL", "김치냉장고", "Z386MEE221", "김치", 2090000, 1757690, "https://www.lge.co.kr/kbc"],
                ["card_loca_180k", "Trip to 로카", "카드·결제", "MODEL", "김치냉장고", "Z386MEE221", "김치", 2090000, 1757690, "https://www.lge.co.kr/loca"],
                ["multi_625", "다품목 혜택", "다품목·패키지", "MODEL", "냉장고, 김치냉장고", "OTHER_SKU", "기타", 1000000, 900000, "https://www.lge.co.kr/multi"],
            ],
            "상품_카탈로그": [
                ["모델코드", "제품명", "가전분류", "세부분류", "판매가", "쿠폰할인", "카드사", "카드할인율(%)", "카드할인액", "번들할인", "최대혜택가", "상태", "출처_URL"],
                ["D646MEE021", "LG 디오스 냉장고", "냉장고", "상냉장", 3170000, 317000, "신한", 7, 199710, 0, 2653290, "ACTIVE", "https://www.lge.co.kr/rf/d646"],
                ["Z386MEE221", "LG 디오스 김치냉장고", "김치냉장고", "스탠드", 2090000, 200000, "신한", 7, 132300, 0, 1757700, "ACTIVE", "https://www.lge.co.kr/km/z386"],
                ["NOCARD01", "카드제외모델", "청소기", "", 1000000, 0, "신한", 0, 0, 0, 1000000, "ACTIVE", "https://www.lge.co.kr/vc/nc"],
            ],
            "번들_짝제품": [
                ["본품_모델코드", "본품_제품명", "본품_번들가", "본품_할인", "짝_모델코드", "짝_제품명", "짝_번들가", "짝_할인", "번들_합계", "총_번들할인", "출처_URL"],
                ["D646MEE021", "LG 디오스 냉장고", 2900000, 270000, "Z386MEE221", "LG 디오스 김치냉장고", 1900000, 190000, 4800000, 460000, "https://www.lge.co.kr/rf/d646"],
            ],
            "모델_결제혜택": [
                ["모델코드", "제품명", "종류", "카드·결제수단", "혜택", "조건", "할인율(%)", "최대한도", "최소결제", "무이자개월", "확인시각", "출처_URL"],
                ["D646MEE021", "LG 디오스 냉장고", "결제일 할인", "현대카드", "7% 결제일 할인", "50만 원 이상", 7, 1000000, 500000, None, "2026-12-03 09:00:00 KST", "https://www.lge.co.kr/rf/d646"],
                ["D646MEE021", "LG 디오스 냉장고", "제휴카드", "LGE.COM 신한카드", "[플러스 서비스] 10%", "50만 원 이상", 10, 1000000, 500000, None, "2026-12-03 09:00:00 KST", "https://www.lge.co.kr/rf/d646"],
                ["D646MEE021", "LG 디오스 냉장고", "간편결제", "카카오페이", "8% 즉시할인", "", 8, 1000000, None, None, "2026-12-03 09:00:00 KST", "https://www.lge.co.kr/rf/d646"],
                ["D646MEE021", "LG 디오스 냉장고", "간편결제", "토스페이", "1% 적립", "", 1, 20000, None, None, "2026-12-03 09:00:00 KST", "https://www.lge.co.kr/rf/d646"],
            ],
        }
    )

    parsed = parse_xlsx_sheets(xlsx_bytes)
    assert "혜택_마스터" in parsed and "모델_결제혜택" in parsed
    snap_direct = build_snapshot_from_sheets(parsed)
    assert snap_direct["generated_at"] == "2026-12-03T10:00:00+09:00"
    assert snap_direct["health"]["status"] == "ok"

    client = LgbClient(
        source="sheets",
        sheets_id="1TestSheetId123456",
        sheets_fetcher=lambda url, timeout: xlsx_bytes,
    )
    snap, fb, err = client.get_snapshot()
    assert fb is False and err is None and snap is not None
    by_code = {p["model_code"]: p for p in snap["products"]}
    assert by_code["NOCARD01"]["card_discount_amount"] == 0

    # Excel serial dates -> ISO string, 상시 -> None
    b_map = {b["id"]: b for b in snap["benefits"]}
    assert b_map["card_kakaopay_bc"]["period"] == {"from": "2026-12-01", "until": "2026-12-31"}
    assert b_map["multi_625"]["period"] is None

    # D646MEE021: Hyundai 7%, Affiliate 10%, Kakao 8%, Toss 1%, NONE
    r_hy = estimate_benefits(["D646MEE021"], snap, preferred_card_issuer="현대", include_affiliate_cards=False)
    assert r_hy["estimated_min_price"] == 3170000 - 317000 - 199710
    r_aff = estimate_benefits(["D646MEE021"], snap, include_affiliate_cards=True)
    assert r_aff["estimated_min_price"] == 3170000 - 317000 - 285300
    r_none = estimate_benefits(["D646MEE021"], snap, preferred_card_issuer="NONE")
    assert r_none["estimated_min_price"] == 3170000 - 317000

    # Dual issuer on Z386MEE221: both BC and 카카오페이 match 8% when affiliate=False
    r_bc = estimate_benefits(["Z386MEE221"], snap, preferred_card_issuer="BC", include_affiliate_cards=False)
    r_kp = estimate_benefits(["Z386MEE221"], snap, preferred_card_issuer="카카오페이", include_affiliate_cards=False)
    assert r_bc["estimated_min_price"] == r_kp["estimated_min_price"] == 2090000 - 200000 - round(1890000 * 0.08)

    # Multi-item category fallback + bundle_alternative on D646MEE021 + Z386MEE221
    r_pair = estimate_benefits(["D646MEE021", "Z386MEE221"], snap, include_affiliate_cards=False)
    assert any(b["id"] == "multi_625" for b in r_pair["multi_item_summary"]["available_multi_benefits"])
    assert r_pair["bundle_alternative"] is not None
    assert r_pair["bundle_alternative"]["bundle_discount"] == 460000


def test_lgb_client_sheets_validation_and_error_handling():
    calls = {"n": 0}

    def fail_fetcher(url: str, timeout: float) -> bytes:
        calls["n"] += 1
        raise urllib.error.HTTPError(url, 403, "Forbidden", None, None)

    bad = LgbClient(source="sheets", sheets_id="../bad id!", sheets_fetcher=fail_fetcher)
    s, fb, err = bad.get_snapshot()
    assert s is None and fb is True and "ID" in (err or "")
    assert calls["n"] == 0

    missing = LgbClient(source="sheets", sheets_id="", sheets_fetcher=fail_fetcher)
    s2, fb2, err2 = missing.get_snapshot()
    assert s2 is None and fb2 is True and "LGB_SHEETS_ID" in (err2 or "")
    assert calls["n"] == 0

    now = {"t": 100.0}
    priv = LgbClient(
        source="sheets",
        sheets_id="1TestSheetId123456",
        sheets_fetcher=fail_fetcher,
        clock=lambda: now["t"],
        negative_ttl_s=15.0,
    )
    s3, fb3, err3 = priv.get_snapshot()
    s4, fb4, err4 = priv.get_snapshot()
    assert s3 is None and fb3 is True and "권한" in (err3 or "")
    assert s4 is None and fb4 is True and err3 == err4
    assert calls["n"] == 1


def test_redteam_xlsx_parser_dos_dtd_zip_and_nan_defenses(monkeypatch):
    # 1. Sparse col DoS / German ß / Hangul col refs + formula errors + invalid sharedStrings + NaN/Inf
    wb = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
        '<sheets>'
        '<sheet name="요약_현황" sheetId="1" r:id="rId1"/>'
        '<sheet name="혜택_마스터" sheetId="2" r:id="rId2"/>'
        '<sheet name="상품_카탈로그" sheetId="3" r:id="rId3"/>'
        '<sheet name="상품_카탈로그_복제" sheetId="4" r:id="rId3"/>'
        '</sheets></workbook>'
    )
    rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/>'
        '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet2.xml"/>'
        '<Relationship Id="rId3" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet3.xml"/>'
        '</Relationships>'
    )
    sh1 = (
        '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData>'
        '<row r="1"><c r="A1" t="inlineStr"><is><t>항목</t></is></c><c r="B1" t="inlineStr"><is><t>값</t></is></c></row>'
        '<row r="2"><c r="A2" t="inlineStr"><is><t>기준시각(KST)</t></is></c><c r="B2" t="inlineStr"><is><t>2026-12-03 10:00:00 KST</t></is></c></row>'
        '</sheetData></worksheet>'
    )
    sh2 = (
        '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData>'
        '<row r="1"><c r="A1" t="inlineStr"><is><t>benefit_id</t></is></c><c r="B1" t="inlineStr"><is><t>제목</t></is></c><c r="C1" t="inlineStr"><is><t>분류</t></is></c><c r="D1" t="inlineStr"><is><t>최대_할인율(%)</t></is></c></row>'
        '<row r="2"><c r="A2" t="inlineStr"><is><t>b1</t></is></c><c r="B2" t="e"><v>#REF!</v></c><c r="C2" t="s"><v>notint</v></c><c r="D2" t="inlineStr"><is><t>Infinity</t></is></c><c r="ZZZZZZ2"><v>1</v></c><c r="ß2"><v>2</v></c><c r="가나2"><v>3</v></c></row>'
        '</sheetData></worksheet>'
    )
    sh3 = (
        '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData>'
        '<row r="1"><c r="A1" t="inlineStr"><is><t>모델코드</t></is></c><c r="B1" t="inlineStr"><is><t>판매가</t></is></c><c r="C1" t="inlineStr"><is><t>카드할인율(%)</t></is></c></row>'
        '<row r="2"><c r="A2" t="inlineStr"><is><t>M1</t></is></c><c r="B2" t="inlineStr"><is><t>1e309</t></is></c><c r="C2" t="inlineStr"><is><t>NaN</t></is></c></row>'
        '</sheetData></worksheet>'
    )
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("xl/workbook.xml", wb)
        zf.writestr("xl/_rels/workbook.xml.rels", rels)
        zf.writestr("xl/sharedStrings.xml", '<sst xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><si><t>only</t></si></sst>')
        zf.writestr("xl/worksheets/sheet1.xml", sh1)
        zf.writestr("xl/worksheets/sheet2.xml", sh2)
        zf.writestr("xl/worksheets/sheet3.xml", sh3)

    parsed = parse_xlsx_sheets(buf.getvalue())
    # Duplicate rId target must be deduplicated
    assert "상품_카탈로그_복제" not in parsed
    assert len(parsed["혜택_마스터"][1]) < 30
    snap = build_snapshot_from_sheets(parsed)
    assert snap["products"][0]["selling_price"] is None
    assert snap["products"][0]["card_rate"] is None
    assert snap["benefits"][0]["max_rate_pct"] is None
    # Verify strictly valid JSON serializable (no NaN/Inf!)
    json.dumps(snap, allow_nan=False)

    # 2. DTD / Billion Laughs rejection
    dtd_buf = io.BytesIO()
    with zipfile.ZipFile(dtd_buf, "w") as zf:
        zf.writestr("xl/workbook.xml", '<!DOCTYPE foo [<!ENTITY x "a">]>' + wb)
        zf.writestr("xl/_rels/workbook.xml.rels", rels)
    with pytest.raises(ValueError, match="DTD"):
        parse_xlsx_sheets(dtd_buf.getvalue())

    # 3. Corrupt zlib stream & encrypted RuntimeError caught cleanly by LgbClient with negative cache
    def zlib_fail(url: str, timeout: float) -> bytes:
        raise zlib.error("bad deflate")

    c_z = LgbClient(source="sheets", sheets_id="1TestSheetId123456", sheets_fetcher=zlib_fail)
    sz, fbz, errz = c_z.get_snapshot()
    assert sz is None and fbz is True and errz

    # 4. Blank numeric env vars do not crash _cfg() and unknown LGB_SOURCE gives explicit error
    monkeypatch.setenv("LGB_TIMEOUT_S", "")
    monkeypatch.setenv("LGB_CACHE_TTL_S", "nan")
    monkeypatch.setenv("LGB_SOURCE", "sheet_typo")
    c_bad = LgbClient()
    sb, fbb, errb = c_bad.get_snapshot()
    assert sb is None and fbb is True and "LGB_SOURCE" in (errb or "")


def test_redteam_sheets_ssrf_and_redirect_hardening():
    assert _is_allowed_sheets_url("https://docs.google.com/spreadsheets/d/1ABC1234567890/export?format=xlsx")
    assert _is_allowed_sheets_url("https://doc-0c-08-sheets.googleusercontent.com/export/abc")
    assert _is_allowed_sheets_url("https://docs.googleusercontent.com/uc?export=download")

    for bad_url in [
        "http://docs.google.com/spreadsheets/d/1ABC/export?format=xlsx",
        "https://evil.bc.googleusercontent.com/spreadsheets",
        "https://accounts.google.com/ServiceLogin",
        "https://docs.google.com:8443/spreadsheets/d/1ABC/export",
        "https://user:pass@docs.google.com/spreadsheets/d/1ABC/export",
        "https://docs.google.com/spreadsheets\n/evil",
    ]:
        assert not _is_allowed_sheets_url(bad_url), f"should block {bad_url}"

    assert safe_http_url("https://www.lge.co.kr/item") == "https://www.lge.co.kr/item"
    for bad_href in [
        "https://lge.co.kr@evil.com/phish",
        "http://:80/bad",
        "https://www.lge.co.kr/a\r\nb",
        "javascript:alert(1)",
    ]:
        assert safe_http_url(bad_href) is None, f"should block {bad_href}"


def test_redteam_sheets_data_integrity_and_parity_guards():
    xlsx_bytes = _make_test_xlsx(
        {
            "요약_현황": [
                ["항목", "값", "설명"],
                ["기준시각(KST)", "오전 10시 업데이트", ""],  # non-ISO -> must not expire dated benefits!
                ["수집상태", "ok", ""],
            ],
            "혜택_마스터": [
                [
                    "benefit_id", "제목", "분류", "채널", "대상_범위", "대상_가전", "대상_모델수",
                    "최대_금액", "최대_할인율(%)", "시작일", "종료일", "중복_규칙", "요약",
                    "받는_조건", "주의사항", "자체검증", "출처_수", "출처_페이지", "대표_URL", "최종_확인시각",
                    "이미지판독",
                ],
                # Multi-tier card: title mentions 신한·현대·롯데, but each issuer has different rate!
                [
                    "multi_tier_card", "신한·현대·롯데카드 최대 10% 혜택", "카드·결제", "LGE.COM",
                    "확정모델", "냉장고", 1, 1000000, 10, 46357.0, 46387.75, "", "", "", "", "", 1, "p", "https://www.lge.co.kr/mt", "", "Y",
                ],
                # Title contains ordinary word "우리" / "하나" -> must NOT grant to 우리/하나!
                [
                    "ordinary_word_card", "우리 집 가전 신한카드 하나만 있어도 8% 할인", "카드·결제", "LGE.COM",
                    "확정모델", "냉장고", 1, 500000, 8, 46357.0, 46387.75, "", "", "", "", "", 1, "p", "https://www.lge.co.kr/ow", "", "",
                ],
                # Unconfirmed scope must NEVER turn into common benefit
                [
                    "unconf_1", "미확정 혜택", "단품", "LGE.COM", "대상미확정", "냉장고", 0, 100000, None, "상시", "상시", "", "", "", "", "", 1, "p", "https://www.lge.co.kr/uc", "", "",
                ],
                # Negative max_rate_pct must NOT corrupt DFS
                [
                    "neg_rate", "음수 테스트", "단품", "LGE.COM", "확정모델", "냉장고", 1, None, -10, "상시", "상시", "", "", "", "", "", 1, "p", "https://www.lge.co.kr/nr", "", "",
                ],
            ],
            "카드_결제조건": [
                [
                    "benefit_id", "혜택명", "카드사", "할인방식", "할인율(%)", "정액할인",
                    "최소결제", "최대한도", "전월실적", "무이자개월", "채널", "제외조건", "시작일", "종료일",
                    "카드상품명", "신규전용",
                ],
                ["multi_tier_card", "신한·현대·롯데카드 최대 10% 혜택", "신한", "결제일 할인", 10, None, None, 1000000, None, "2,3,6,12", "LGE.COM", "", 46357.0, 46387.75, "", ""],
                ["multi_tier_card", "신한·현대·롯데카드 최대 10% 혜택", "현대", "결제일 할인", 5, None, None, 1000000, None, None, "LGE.COM", "", 46357.0, 46387.75, "", ""],
                ["ordinary_word_card", "우리 집 가전 신한카드 하나만 있어도 8% 할인", "신한", "결제일 할인", 8, None, None, 500000, None, None, "LGE.COM", "", 46357.0, 46387.75, "", ""],
                ["aff_new_only", "신규 카드 15% 할인", "삼성", "결제일 할인", 15, None, None, 500000, None, None, "LGE.COM", "", 46357.0, 46387.75, "삼성 스페셜카드", "Y"],
            ],
            "혜택_대상모델": [
                ["benefit_id", "혜택명", "분류", "매칭범위", "대상_가전", "모델코드", "제품명", "판매가", "최대혜택가", "출처_URL"],
                ["multi_tier_card", "m", "카드·결제", "MODEL", "냉장고", "RF_T1", "", 2000000, 1800000, "https://www.lge.co.kr/mt"],
                ["ordinary_word_card", "o", "카드·결제", "MODEL", "냉장고", "RF_T1", "", 2000000, 1840000, "https://www.lge.co.kr/ow"],
                ["unconf_1", "u", "단품", "대상미확정", "전 제품", "", "", None, None, "https://www.lge.co.kr/uc"],
                ["neg_rate", "n", "단품", "MODEL", "냉장고", "RF_T1", "", 2000000, None, "https://www.lge.co.kr/nr"],
            ],
            "상품_카탈로그": [
                ["모델코드", "제품명", "가전분류", "세부분류", "판매가", "쿠폰할인", "카드사", "카드할인율(%)", "카드할인액", "번들할인", "최대혜택가", "상태", "출처_URL", "다품목대상"],
                ["RF_T1", "냉장고 T1", "냉장고", "", 2000000, 0, "", None, None, 0, 2000000, "ACTIVE", "https://www.lge.co.kr/rf/t1", "Y"],
                ["RF_EXCL", "제외 모델", "냉장고", "", 2000000, 0, "신한", 0, 0, 0, 2000000, "ACTIVE", "https://www.lge.co.kr/rf/ex", ""],
            ],
            "번들_짝제품": [
                ["본품_모델코드", "본품_제품명", "본품_번들가", "본품_할인", "짝_모델코드", "짝_제품명", "짝_번들가", "짝_할인", "번들_합계", "총_번들할인", "출처_URL"],
                ["RF_T1", "냉장고 T1", -500000, 0, "RF_EXCL", "제외 모델", 1000000, 0, 500000, 0, "https://www.lge.co.kr/rf/t1"],
            ],
            "모델_결제혜택": [],
        }
    )
    snap = build_snapshot_from_sheets(parse_xlsx_sheets(xlsx_bytes))
    assert snap["generated_at"] is None
    assert snap["bundle_pairs"] == []  # negative main_price rejected

    b_map = {b["id"]: b for b in snap["benefits"]}
    assert b_map["multi_tier_card"]["image_read"] is True
    assert b_map["multi_tier_card"]["period"] == {"from": "2026-12-01", "until": "2026-12-31"}  # floored!
    c_shinhan = next(c for c in b_map["multi_tier_card"]["cards"] if "신한" in c["issuers"])
    assert c_shinhan["installment_months"] == [2, 3, 6, 12]
    assert "months" not in c_shinhan or c_shinhan["months"] is None
    assert b_map["unconf_1"]["sources"] == []

    p_map = {p["model_code"]: p for p in snap["products"]}
    assert p_map["RF_T1"]["flags"]["combo"] is True

    # Hyundai MUST get 5% (100,000), NOT Shinhan's 10% (200,000)!
    r_hy = estimate_benefits(["RF_T1"], snap, preferred_card_issuer="현대", include_affiliate_cards=False)
    assert r_hy["max_discount_amount"] == 100000

    # Ordinary Korean words "우리" / "하나" in title must NOT grant Shinhan's 8% discount!
    r_woori = estimate_benefits(["RF_T1"], snap, preferred_card_issuer="우리", include_affiliate_cards=False)
    assert r_woori["max_discount_amount"] == 0
    r_hana = estimate_benefits(["RF_T1"], snap, preferred_card_issuer="하나", include_affiliate_cards=False)
    assert r_hana["max_discount_amount"] == 0

    # Unconfirmed benefit must NOT leak into needs_check_benefits
    assert not any(n["id"] == "unconf_1" for n in r_hy["needs_check_benefits"])

    # Card-excluded model (card_discount_amount=0) must keep discount_amount=None in needs_check
    excl_need_snap = _sample_snapshot(
        products=[{"model_code": "RF_EXCL", "selling_price": 2000000, "card_discount_amount": 0}],
        benefits=[{
            "id": "card_180",
            "title": "롯데 18만 캐시백",
            "category": "카드·결제",
            "max_amount": 180000,
            "cards": [{"issuers": ["롯데"], "flat_amount": 180000}],
            "sources": [{"url": "https://www.lge.co.kr/l", "models": ["RF_EXCL"]}],
        }],
    )
    r_excl = estimate_benefits(["RF_EXCL"], excl_need_snap)
    chk = next(n for n in r_excl["needs_check_benefits"] if n["id"] == "card_180")
    assert chk["discount_amount"] is None






