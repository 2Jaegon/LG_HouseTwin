"""LG_benefits(n8n) 할인 혜택 수집 연동 및 규칙 기반 최대 할인 계산기 단위 테스트 (TDD)."""
from __future__ import annotations

import json
import urllib.error
from pathlib import Path

import pytest

from recommender.benefits import LgbClient, NOTICE_TEXT, estimate_benefits, normalize_sku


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

