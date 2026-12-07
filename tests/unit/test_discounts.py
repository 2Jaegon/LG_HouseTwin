"""할인 시트 → discounts.json, 제품별·합계 할인 계산 (docs/catalog-sources.md '할인')."""
from recommender.discounts import benefit_of, build_snapshot, total_of

SUMMARY = [{"항목": "기준시각(KST)", "값": "2026-12-02 15:28:06 KST"}, {"항목": "수집상태", "값": "ok"}]
MASTER = [{"benefit_id": "card_7", "제목": "결제일 할인 7%", "분류": "카드·결제", "최대_할인율(%)": "7",
           "받는_조건": "대상 카드: 신한/현대/KB국민/롯데/우리카드 / 제외: 체크카드 / 결제일 할인은 카드사별로 월 100만원 한도로 할인 적용되며",
           "대표_URL": "https://www.lge.co.kr/benefits/exhibitions/detail-PE00482011", "최종_확인시각": "2026-12-02 15:28:06 KST"}]
CAT = [
    {"모델코드": "BEF3AMB4E", "판매가": "1940000", "쿠폰할인": "150000", "카드할인율(%)": "7", "카드할인액": "125300",
     "최대혜택가": "1664700", "상태": "ACTIVE", "출처_URL": "https://www.lge.co.kr/cooktop/bef3amb4e"},
    {"모델코드": "TR15WV5", "판매가": "450000", "쿠폰할인": "0", "카드할인율(%)": "0", "카드할인액": "0",
     "최대혜택가": "450000", "상태": "ACTIVE", "출처_URL": "https://www.lge.co.kr/x/tr15wv5"},
    {"모델코드": "OLD1", "판매가": "1000000", "쿠폰할인": "100000", "카드할인율(%)": "7", "카드할인액": "63000",
     "최대혜택가": "837000", "상태": "SOLD_OUT", "출처_URL": "https://www.lge.co.kr/x/old1"},
    {"모델코드": "NOTOURS", "판매가": "1000000", "쿠폰할인": "100000", "카드할인율(%)": "", "카드할인액": "",
     "최대혜택가": "900000", "상태": "ACTIVE", "출처_URL": "https://www.lge.co.kr/x/n"},
    {"모델코드": "FQ17GU1ED2", "판매가": "2250000", "쿠폰할인": "200000", "카드할인율(%)": "7", "카드할인액": "143500",
     "최대혜택가": "1906500", "상태": "ACTIVE", "출처_URL": "https://www.lge.co.kr/x/fq"},
]
OURS = {"BEF3AMB4E", "TR15WV5", "OLD1", "FQ17GU1ED2"}


def snap():
    return build_snapshot(SUMMARY, MASTER, CAT, OURS)


def test_snapshot_keeps_only_our_active_models_with_a_benefit():
    s = snap()
    skus = {d["sku"] for d in s["discounts"]}
    assert skus == {"BEF3AMB4E", "FQ17GU1ED2"}  # 할인 0원·품절·우리 카탈로그에 없는 모델은 뺀다
    assert set(s["card"]["items"]) == {"BEF3AMB4E", "FQ17GU1ED2"}
    assert s["snapshot"]["checked_at"] == "2026-12-02 15:28:06 KST"
    assert s["snapshot"]["status"] == "ok"


def test_coupon_entry_fits_existing_discount_rules():
    d = next(d for d in snap()["discounts"] if d["sku"] == "BEF3AMB4E")
    assert d["amount_krw"] == 150_000 and d["base_price_krw"] == 1_940_000
    assert d["verified"] is True and d["stackable"] is False
    assert d["channel"] == "LGE.COM" and d["end"] == "상시"
    assert d["source_url"] == "https://www.lge.co.kr/cooktop/bef3amb4e"


def test_card_rule_reads_issuers_and_monthly_cap_from_the_sheet():
    c = snap()["card"]
    assert c["issuers"] == ["신한", "현대", "KB국민", "롯데", "우리카드"]
    assert c["monthly_cap_krw"] == 1_000_000
    assert c["rate"] == 7
    assert c["items"]["BEF3AMB4E"] == {"base_price_krw": 1_940_000, "amount_krw": 125_300}


def test_benefit_when_sale_price_matches():
    b = benefit_of(snap(), "BEF3AMB4E", 1_940_000)
    assert b["status"] == "적용"
    assert b["coupon_krw"] == 150_000
    assert b["price_after_coupon_krw"] == 1_790_000
    assert b["card_krw"] == 125_300
    assert b["max_benefit_price_krw"] == 1_664_700


def test_benefit_needs_check_when_sale_price_differs():
    b = benefit_of(snap(), "FQ17GU1ED2", 2_190_000)  # 우리 판매가 219만, 시트 225만
    assert b["status"] == "확인 필요"
    assert b["coupon_krw"] == 0 and b["price_after_coupon_krw"] == 2_190_000 and b["card_krw"] == 0
    assert "판매가" in b["reason"]


def test_no_benefit_for_unknown_model_or_missing_price():
    assert benefit_of(snap(), "TR15WV5", 450_000)["status"] is None
    assert benefit_of(snap(), "BEF3AMB4E", None)["status"] is None


def test_total_sums_coupons_but_caps_card_at_monthly_limit():
    s = snap()
    s["card"]["monthly_cap_krw"] = 200_000
    t = total_of(s, [("BEF3AMB4E", 1_940_000), ("BEF3AMB4E", 1_940_000), ("FQ17GU1ED2", 2_190_000), ("X", None)])
    assert t["list_krw"] == 1_940_000 * 2 + 2_190_000
    assert t["coupon_krw"] == 300_000
    assert t["after_coupon_krw"] == t["list_krw"] - 300_000
    assert t["card_krw"] == 200_000  # 250,600원이지만 카드사별 월 한도
    assert t["card_capped"] is True
    assert t["needs_check"] == 1 and t["unknown_price"] == 1


def test_total_without_any_benefit():
    t = total_of(snap(), [("TR15WV5", 450_000)])
    assert t["coupon_krw"] == 0 and t["card_krw"] == 0 and t["card_capped"] is False


# ---- 결제 수단별 할인·단짝 번들·조건부 혜택 (모델_결제혜택·번들_짝제품·혜택_마스터 탭) ----
PAY = [
    {"모델코드": "BEF3AMB4E", "종류": "결제일 할인", "카드·결제수단": "신한카드", "혜택": "7% (최대 100만 원) 결제일 할인",
     "조건": "50만 원 이상 결제 시 적용", "할인율(%)": "7", "최대한도": "1000000", "최소결제": "500000"},
    {"모델코드": "BEF3AMB4E", "종류": "결제일 할인", "카드·결제수단": "현대카드", "혜택": "7% (최대 100만 원) 결제일 할인",
     "조건": "50만 원 이상 결제 시 적용", "할인율(%)": "7", "최대한도": "1000000", "최소결제": "500000"},
    {"모델코드": "BEF3AMB4E", "종류": "간편결제", "카드·결제수단": "카카오페이", "혜택": "8% 즉시할인(최대 100만원)",
     "조건": "", "할인율(%)": "8", "최대한도": "1000000", "최소결제": ""},
    {"모델코드": "BEF3AMB4E", "종류": "제휴카드", "카드·결제수단": "LGE.COM 신한카드", "혜택": "[플러스 서비스 캐시백] 10% (최대 100만 원)",
     "조건": "50만 원 이상 결제 시 적용", "할인율(%)": "10", "최대한도": "1000000", "최소결제": "500000"},
    {"모델코드": "BEF3AMB4E", "종류": "무이자 할부", "카드·결제수단": "신한카드", "혜택": "최대 12개월 무이자",
     "조건": "", "할인율(%)": "", "최대한도": "", "최소결제": ""},
    {"모델코드": "BEF3AMB4E", "종류": "특별 캐시백", "카드·결제수단": "", "혜택": "현대카드M 최대 30만원",
     "조건": "", "할인율(%)": "", "최대한도": "", "최소결제": ""},
    {"모델코드": "NOTOURS", "종류": "간편결제", "카드·결제수단": "토스페이", "혜택": "1% 포인트 적립 (최대 2만원)",
     "조건": "", "할인율(%)": "1", "최대한도": "20000", "최소결제": ""},
]
BUNDLES = [  # 같은 짝이 양쪽 제품 페이지에 다른 값으로 잡힐 수 있다
    {"본품_모델코드": "BEF3AMB4E", "본품_번들가": "1790000", "본품_할인": "150000", "짝_모델코드": "TR15WV5",
     "짝_번들가": "400000", "짝_할인": "50000", "총_번들할인": "200000", "출처_URL": "https://www.lge.co.kr/cooktop/bef3amb4e"},
    {"본품_모델코드": "TR15WV5", "본품_번들가": "380000", "본품_할인": "70000", "짝_모델코드": "BEF3AMB4E",
     "짝_번들가": "1700000", "짝_할인": "240000", "총_번들할인": "310000", "출처_URL": "https://www.lge.co.kr/x/tr15wv5"},
    {"본품_모델코드": "BEF3AMB4E", "본품_번들가": "1790000", "본품_할인": "150000", "짝_모델코드": "NOTOURS",
     "짝_번들가": "900000", "짝_할인": "100000", "총_번들할인": "250000", "출처_URL": "https://www.lge.co.kr/cooktop/bef3amb4e"},
]
OFFERS = [
    {"benefit_id": "multi_cashback", "제목": "LGE.COM · 캐시백 지급(다품목)", "분류": "사용 보상", "채널": "LGE.COM", "대상_범위": "전 제품",
     "대상_가전": "", "최대_금액": "6250000", "최대_할인율(%)": "", "종료일": "2026-12-23",
     "받는_조건": "서로 다른 제품군으로 구매 혹은 구독해야 / 간편 결제 시 다품목 캐시백 적용 제외", "대표_URL": "https://www.lge.co.kr/benefits/exhibitions/multiple-products"},
    {"benefit_id": "wedding", "제목": "LGE.COM · 웨딩 인증 추가 할인 쿠폰", "분류": "제휴·회원·이벤트", "채널": "LGE.COM", "대상_범위": "확정모델",
     "대상_가전": "냉장고, 인덕션", "최대_금액": "300000", "최대_할인율(%)": "4", "종료일": "2026-12-31",
     "받는_조건": "웨딩 인증 승인과 동시에 자동 지급", "대표_URL": "https://www.lge.co.kr/benefits/x"},
    {"benefit_id": "tv_only", "제목": "TV 전용 이벤트", "분류": "제휴·회원·이벤트", "채널": "LGE.COM", "대상_범위": "확정모델",
     "대상_가전": "TV", "최대_금액": "100000", "최대_할인율(%)": "", "종료일": "상시", "받는_조건": "리뷰 작성", "대표_URL": "https://www.lge.co.kr/t"},
    {"benefit_id": "sub", "제목": "구독 · 다품목 구독 최대 20만P 증정", "분류": "구독", "채널": "LGE.COM", "대상_범위": "전 제품",
     "대상_가전": "", "최대_금액": "200000", "최대_할인율(%)": "", "종료일": "상시", "받는_조건": "2대 구독", "대표_URL": "https://www.lge.co.kr/s"},
    {"benefit_id": "old", "제목": "지난 이벤트", "분류": "제휴·회원·이벤트", "채널": "LGE.COM", "대상_범위": "전 제품",
     "대상_가전": "", "최대_금액": "100000", "최대_할인율(%)": "", "종료일": "2026-11-30", "받는_조건": "", "대표_URL": "https://www.lge.co.kr/o"},
    {"benefit_id": "pair", "제목": "가전 번들 할인(단짝 가전) · 최대 20%", "분류": "다품목·패키지", "채널": "LGE.COM", "대상_범위": "전 제품",
     "대상_가전": "", "최대_금액": "", "최대_할인율(%)": "20", "종료일": "2026-12-31", "받는_조건": "단짝 가전 구매 시", "대표_URL": "https://www.lge.co.kr/p"},
    MASTER[0],
]


def full():
    return build_snapshot(SUMMARY, OFFERS, CAT, OURS, PAY, BUNDLES)


def test_payments_keep_card_easy_pay_and_affiliate_rows_for_our_models():
    p = full()["payments"]
    assert set(p) == {"BEF3AMB4E"}  # 우리 카탈로그에 없는 모델은 뺀다
    rows = {r["method"]: r for r in p["BEF3AMB4E"]}
    assert set(rows) == {"신한", "현대", "카카오페이", "LGE.COM 신한카드"}  # 무이자·금액 없는 특별 캐시백은 계산에 안 쓴다
    assert rows["신한"] == {"method": "신한", "kind": "결제일 할인", "rate": 7, "cap_krw": 1_000_000, "min_krw": 500_000,
                           "label": "7% (최대 100만 원) 결제일 할인"}
    assert rows["카카오페이"]["kind"] == "간편결제" and rows["카카오페이"]["min_krw"] is None
    assert rows["LGE.COM 신한카드"]["kind"] == "제휴카드"


def test_bundles_keep_pairs_of_our_models_and_the_smaller_value_when_pages_differ():
    b = full()["bundles"]
    assert len(b) == 1  # 짝이 우리 카탈로그에 없으면 뺀다, 같은 짝은 하나만
    x = b[0]
    assert {x["a"], x["b"]} == {"BEF3AMB4E", "TR15WV5"}
    assert x["a_discount_krw"] + x["b_discount_krw"] == 200_000  # 두 페이지 값이 다르면 작은 쪽(확실한 쪽)
    assert x["source_url"] == "https://www.lge.co.kr/cooktop/bef3amb4e"


def test_offers_are_listed_without_amounts_in_the_total():
    o = {x["id"]: x for x in full()["offers"]}
    assert set(o) == {"multi_cashback", "wedding", "tv_only"}  # 구독·끝난 행사·단짝 번들·카드 7%는 다른 곳에서 다루거나 뺀다
    assert o["multi_cashback"]["kind"] == "다품목" and o["multi_cashback"]["cats"] == []
    assert o["wedding"]["kind"] == "조건부" and o["wedding"]["cats"] == ["refrigerator", "cooktop"]
    assert o["tv_only"]["cats"] == ["tv", "portable_tv"]
    assert o["multi_cashback"]["max_krw"] == 6_250_000 and o["multi_cashback"]["end"] == "2026-12-23"
    assert "간편 결제" in o["multi_cashback"]["condition"]


def test_old_three_tab_import_still_works():
    s = snap()
    assert s["payments"] == {} and s["bundles"] == [] and s["offers"] == []


def test_offers_skip_bestshop_subscription_only_and_card_rows_already_in_payments():
    extra = [
        {"benefit_id": "bs", "제목": "베스트샵 · 쿠폰팩", "분류": "제휴·회원·이벤트", "채널": "베스트샵", "대상_범위": "전 제품", "대상_가전": "",
         "최대_금액": "100000", "종료일": "상시", "받는_조건": "", "대표_URL": "https://www.lge.co.kr/b"},
        {"benefit_id": "subonly", "제목": "2품목 이상 구독시 최대 12% 할인", "분류": "다품목·패키지", "채널": "LGE.COM", "대상_범위": "전 제품",
         "대상_가전": "", "최대_금액": "", "종료일": "상시", "받는_조건": "", "대표_URL": "https://www.lge.co.kr/s2"},
        {"benefit_id": "buysub", "제목": "제품 구매/구독 시 3만P", "분류": "사용 보상", "채널": "LGE.COM", "대상_범위": "전 제품",
         "대상_가전": "", "최대_금액": "30000", "종료일": "상시", "받는_조건": "", "대표_URL": "https://www.lge.co.kr/s3"},
        {"benefit_id": "kakao", "제목": "카카오페이 X 비씨카드 8% 할인", "분류": "카드·결제", "채널": "LGE.COM", "대상_범위": "전 제품",
         "대상_가전": "", "최대_금액": "", "종료일": "상시", "받는_조건": "", "대표_URL": "https://www.lge.co.kr/k"},
        {"benefit_id": "lotte", "제목": "롯데카드 20만원 이상 결제 시 18만 캐시백", "분류": "카드·결제", "채널": "LGE.COM", "대상_범위": "전 제품",
         "대상_가전": "", "최대_금액": "180000", "종료일": "상시", "받는_조건": "", "대표_URL": "https://www.lge.co.kr/l"},
        {"benefit_id": "lotte2", "제목": "롯데카드 20만원 이상 결제 시 18만 캐시백", "분류": "카드·결제", "채널": "LGE.COM", "대상_범위": "전 제품",
         "대상_가전": "", "최대_금액": "180000", "종료일": "상시", "받는_조건": "", "대표_URL": "https://www.lge.co.kr/l2"},
    ]
    ids = {o["id"] for o in build_snapshot(SUMMARY, OFFERS + extra, CAT, OURS)["offers"]}
    assert {"bs", "subonly", "kakao", "lotte2"}.isdisjoint(ids)  # 같은 제목은 하나만
    assert {"buysub", "lotte"} <= ids
