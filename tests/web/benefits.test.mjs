// 할인 혜택 UI 렌더링 순수 로직 (apps/web/js/benefits.js). 실행: node --test tests/web/benefits.test.mjs
import test from "node:test";
import assert from "node:assert/strict";
import {
  BENEFIT_ISSUERS,
  benefitsBarHtml,
  compactBenefitHtml,
  DEFAULT_BENEFIT_NOTICE,
  orderBenefitsHtml,
} from "../../apps/web/js/benefits.js";

test("정상 할인 시 하단 요약 바와 신청 시트 HTML에 예상가·출처·결제시점 안내가 들어간다", () => {
  const data = {
    available: true,
    health_status: "ok",
    notice: DEFAULT_BENEFIT_NOTICE,
    base_total_price: 2000000,
    estimated_min_price: 1860000,
    max_discount_amount: 140000,
    applied_benefits: [
      {
        id: "card_7",
        title: "카드 결제일 할인 7%",
        category: "카드·결제",
        discount_amount: 140000,
        period: { from: "2026-11-01", until: "2026-11-30" },
        stacking: "결제일 할인은 카드 서비스와 중복 지급 불가",
        image_read: true,
        source_url: "https://www.lge.co.kr/b/1",
      },
    ],
    needs_check_benefits: [
      { id: "sub_1", title: "구독 3%", discount_amount: null, reason: "구독 전용 혜택 (일시불 구매가 미반영)", image_read: false },
      { id: "ev_1", title: "추가 이벤트", discount_amount: 30000, reason: "조건부 추가 혜택 (응모·리뷰·교체·대상 인증 필요)", image_read: false },
    ],
    bundle_suggestions: [
      {
        for_model: "D646MEE021",
        partner_model: "W0082GLE",
        partner_name: "와인셀러 8병",
        bundle_total_price: 3222000,
        bundle_discount: 398000,
        in_catalog: true,
      },
    ],
    per_model: [
      { sku: "A", normalized_sku: "A", display_name: "제품A", base_price: 1000000, estimated_price: 930000, discount_amount: 70000, in_bundle: false },
      { sku: "B", normalized_sku: "B", display_name: "제품B", base_price: 1000000, estimated_price: 930000, discount_amount: 70000, in_bundle: false },
    ],
  };

  const bar = benefitsBarHtml(data);
  assert.match(bar, /1,860,000원/);
  assert.match(bar, /-140,000원/);

  const compact = compactBenefitHtml(data);
  assert.match(compact, /1,860,000원/);
  assert.match(compact, /이미지 판독/);
  assert.match(compact, /와인셀러 8병/);
  assert.match(compact, /data-benefit-sku="W0082GLE"/);

  const sheet = orderBenefitsHtml(data, "신한");
  assert.match(sheet, /1,860,000원/);
  assert.match(sheet, /이미지 판독/);
  assert.match(sheet, /제품별 예상가 내역 \(2개\)/);
  assert.match(sheet, /함께 놓으면 번들 할인/);
  assert.match(sheet, /조건부 · 확인 필요 혜택 2건/);
  assert.match(sheet, /구독/);
  assert.match(sheet, /조건부/);
  assert.match(sheet, /결제 시점의 LGE\.COM·카드사 안내가 우선합니다\./);
});

test("health_status가 warn이면 혜택 정보 확인 중 배너가 뜨고 금액을 강조하지 않는다", () => {
  const data = {
    available: true,
    health_status: "warn",
    health_notice: "혜택 정보 확인 중",
    notice: DEFAULT_BENEFIT_NOTICE,
    base_total_price: 1500000,
    estimated_min_price: 1400000,
    max_discount_amount: 100000,
    applied_benefits: [],
    needs_check_benefits: [],
  };
  assert.match(benefitsBarHtml(data), /혜택 정보 확인 중/);
  assert.match(orderBenefitsHtml(data), /혜택 정보 확인 중/);
});

test("번들 적용 및 API 장애 폴백 시 안전하게 기본가와 안내를 보여 준다", () => {
  const bundleData = {
    available: true,
    health_status: "ok",
    notice: DEFAULT_BENEFIT_NOTICE,
    base_total_price: 3500000,
    estimated_min_price: 3050000,
    max_discount_amount: 450000,
    bundle_applied: {
      main_name: "냉장고",
      partner_name: "김치냉장고",
      bundle_total_price: 3050000,
      bundle_discount: 450000,
      url: "https://www.lge.co.kr/bundle",
    },
    applied_benefits: [],
    needs_check_benefits: [],
  };
  const bHtml = orderBenefitsHtml(bundleData);
  assert.match(bHtml, /단짝 번들가 적용/);
  assert.match(bHtml, /3,050,000원/);

  const downData = {
    available: false,
    base_total_price: 2000000,
    error_note: "LG_benefits API 연결 시간 초과",
    notice: DEFAULT_BENEFIT_NOTICE,
  };
  assert.equal(benefitsBarHtml(downData), "");
  assert.equal(compactBenefitHtml(downData), "");
  const dHtml = orderBenefitsHtml(downData);
  assert.match(dHtml, /할인 정보를 불러오지 못했어요/);
  assert.doesNotMatch(dHtml, /연결 시간 초과/);
  assert.match(dHtml, /2,000,000원/);
  // 설정이 비어 있을 때 서버가 남기는 개발용 문구(키 이름)는 고객 화면에 나오지 않는다
  const keyless = orderBenefitsHtml({ ...downData, error_note: "LG_benefits API 연동 설정(LGB_API_KEY)이 필요합니다." });
  assert.doesNotMatch(keyless, /LGB_API_KEY|API|연동 설정/);
});

test("safeHref로 비-HTTP 스킴 URL을 차단하고 확장된 카드사 목록을 제공한다", () => {
  for (const name of ["삼성", "하나", "NH농협"]) {
    assert.ok(BENEFIT_ISSUERS.includes(name), `${name} missing from BENEFIT_ISSUERS`);
  }
  const data = {
    available: true,
    health_status: "ok",
    notice: DEFAULT_BENEFIT_NOTICE,
    base_total_price: 3000000,
    estimated_min_price: 2500000,
    max_discount_amount: 500000,
    bundle_applied: {
      main_name: "냉장고",
      partner_name: "김치",
      bundle_total_price: 2500000,
      bundle_discount: 500000,
      url: "javascript:alert(1)",
    },
    applied_benefits: [
      { id: "b1", title: "위험 링크", category: "카드·결제", discount_amount: 100000, source_url: "javascript:fetch('evil')" },
      { id: "b2", title: "안전 링크", category: "쿠폰", discount_amount: 50000, source_url: "https://www.lge.co.kr/safe" },
    ],
    needs_check_benefits: [
      { id: "n1", title: "데이터 링크", reason: "구독 전용", source_url: "data:text/html,<script>1</script>" },
    ],
    bundle_suggestions: [
      { for_model: "A", partner_model: "B", partner_name: "B", bundle_total_price: 1000000, bundle_discount: 100000, in_catalog: false, url: "javascript:void(0)" },
    ],
  };
  const sheet = orderBenefitsHtml(data);
  assert.doesNotMatch(sheet, /javascript:/i);
  assert.doesNotMatch(sheet, /data:text\/html/i);
  assert.match(sheet, /href="https:\/\/www\.lge\.co\.kr\/safe"/);
});

test("warn·fallback_used·기준가 불일치 시 안전하게 안내하고 할인을 과장하지 않는다", () => {
  const warnData = {
    available: true,
    health_status: "warn",
    health_notice: "혜택 정보 확인 중",
    notice: DEFAULT_BENEFIT_NOTICE,
    base_total_price: 1500000,
    estimated_min_price: 1400000,
    max_discount_amount: 100000,
    applied_benefits: [],
    needs_check_benefits: [],
  };
  const cWarn = compactBenefitHtml(warnData);
  const sWarn = orderBenefitsHtml(warnData);
  assert.match(cWarn, /혜택 정보 확인 중/);
  assert.doesNotMatch(cWarn, /최대 혜택 예상가/);
  assert.doesNotMatch(sWarn, /class="bp-disc"/);

  const staleData = {
    available: true,
    health_status: "ok",
    fallback_used: true,
    error_note: "LG_benefits API 연결 시간 초과",
    checked_at: "2026-11-30T10:00:00+09:00",
    notice: DEFAULT_BENEFIT_NOTICE,
    base_total_price: 1000000,
    estimated_min_price: 930000,
    max_discount_amount: 70000,
    applied_benefits: [],
    needs_check_benefits: [],
  };
  const sStale = orderBenefitsHtml(staleData);
  assert.doesNotMatch(sStale, /연결 시간 초과/);
  assert.match(sStale, /최근에 확인한 할인 정보/);
  assert.match(sStale, /2026-11-30/);

  const mismatchData = {
    available: true,
    health_status: "ok",
    notice: DEFAULT_BENEFIT_NOTICE,
    base_total_price: 849000,
    catalog_total_price: 669000,
    estimated_min_price: 743100,
    max_discount_amount: 105900,
    per_model: [
      {
        sku: "AS155GWDL",
        normalized_sku: "AS155GWDL",
        display_name: "에어로부스터",
        base_price: 849000,
        catalog_price: 669000,
        price_mismatch: true,
        estimated_price: 743100,
        discount_amount: 105900,
        price_source: "lgb_products",
        in_bundle: false,
      },
    ],
    applied_benefits: [],
    needs_check_benefits: [],
  };
  assert.match(compactBenefitHtml(mismatchData), /카탈로그/);
  assert.match(orderBenefitsHtml(mismatchData), /카탈로그/);
});

test("공통 혜택은 '공통' 배지로, 구독 공통 혜택은 '구독' 배지로 표시한다", () => {
  const data = {
    available: true,
    health_status: "ok",
    notice: DEFAULT_BENEFIT_NOTICE,
    base_total_price: 2000000,
    estimated_min_price: 2000000,
    max_discount_amount: 0,
    applied_benefits: [],
    needs_check_benefits: [
      { id: "c1", title: "전 제품 카드 7%", reason: "전 제품 공통 혜택 · 대상 모델 적용 여부 확인 필요", source_url: "https://www.lge.co.kr/c1" },
      { id: "c2", title: "정수기 첫 구독", reason: "정수기 공통 혜택 · 구독 전용 혜택 (일시불 구매가 미반영)", source_url: "https://www.lge.co.kr/c2" },
    ],
  };
  const sheet = orderBenefitsHtml(data);
  assert.match(sheet, /class="benefit-badge info">공통<\/span>/);
  assert.match(sheet, /class="benefit-badge sub">구독<\/span>/);
});

test("적용 모델·대상 가전·이벤트 기간·카드 조건·다품목 배지 및 최대 한도 라벨을 렌더링한다", () => {
  const data = {
    available: true,
    health_status: "ok",
    notice: DEFAULT_BENEFIT_NOTICE,
    base_total_price: 5260000,
    estimated_min_price: 4410990,
    max_discount_amount: 849010,
    applied_benefits: [
      {
        id: "card_10",
        title: "신한카드 플러스 10%",
        category: "카드·결제",
        discount_amount: 350000,
        period: { from: "2026-12-01", until: "2026-12-31" },
        matched_models: ["Z326GB3", "BEF3AMB4E"],
        target_products: ["김치냉장고", "조리가전"],
        issuers: ["신한"],
        card_detail: { min_spend: 500000, cap: 1000000 },
        conditions: ["대상 카드 결제 시", "행사 모델 한정"],
        source_url: "https://www.lge.co.kr/c1",
      },
    ],
    needs_check_benefits: [
      {
        id: "multi_cap",
        title: "다품목 혜택 · 최대 625만 캐시백",
        category: "다품목·패키지",
        discount_amount: 6250000,
        is_max_cap: true,
        reason: "다품목 품목·구간별 차등 혜택 (상세 조건 확인 필요)",
        period: { from: "2026-12-01", until: "2026-12-31" },
        matched_models: ["D646MEE021", "Z386MEE221"],
        target_products: ["냉장고", "김치냉장고"],
        issuers: ["신한", "현대"],
        source_url: "https://www.lge.co.kr/m1",
      },
    ],
  };
  const sheet = orderBenefitsHtml(data);
  assert.match(sheet, /적용 Z326GB3, BEF3AMB4E/);
  assert.match(sheet, /기간 2026-12-01 ~ 2026-12-31/);
  assert.match(sheet, /500,000원 이상/);
  assert.match(sheet, /한도 1,000,000원/);
  assert.match(sheet, /대상 카드 결제 시/);
  assert.match(sheet, /class="benefit-badge cond">다품목<\/span>/);
  assert.match(sheet, /최대 6,250,000원/);
  assert.match(sheet, /카드 신한·현대/);
});

test("카드 드롭다운 확장·제휴카드 토글·선택 카드 요약·다품목 상시 안내 패널을 중복 없이 렌더링한다", () => {
  for (const name of ["없음", "BC", "카카오페이", "토스페이"]) {
    assert.ok(BENEFIT_ISSUERS.includes(name), `${name} missing from BENEFIT_ISSUERS`);
  }
  const data = {
    available: true,
    health_status: "ok",
    notice: DEFAULT_BENEFIT_NOTICE,
    base_total_price: 5260000,
    estimated_min_price: 4410990,
    max_discount_amount: 849010,
    selected_card_summary: {
      mode: "auto",
      requested_issuer: null,
      include_affiliate_cards: false,
      applied_card_title: "LGE.COM 결제일 할인 (7%)",
      applied_issuers: ["KB국민", "롯데", "신한", "우리", "현대"],
      is_affiliate_card: false,
      discount_amount: 332010,
    },
    bundle_alternative: {
      main_name: "냉장고",
      partner_name: "김치냉장고",
      bundle_total_price: 4700000,
      bundle_discount: 560000,
      diff_vs_best: 289010,
      url: "https://www.lge.co.kr/bundle-alt",
    },
    per_model: [
      { sku: "D646MEE021", normalized_sku: "D646MEE021", display_name: "냉장고", base_price: 3170000, estimated_price: 2653300, discount_amount: 516700, in_bundle: false, is_multi_item_eligible: true },
      { sku: "Z386MEE221", normalized_sku: "Z386MEE221", display_name: "김치냉장고", base_price: 2090000, estimated_price: 1757690, discount_amount: 332310, in_bundle: false, is_multi_item_eligible: true },
    ],
    applied_benefits: [
      {
        id: "aff_1",
        title: "신한카드 플러스 10%",
        category: "카드·결제",
        discount_amount: 474300,
        is_affiliate_card: true,
        issuers: ["신한"],
      },
    ],
    multi_item_summary: {
      distinct_model_count: 2,
      distinct_product_groups: ["김치냉장고", "냉장고"],
      combo_eligible_models: ["D646MEE021", "Z386MEE221"],
      applied_multi_benefits: [],
      available_multi_benefits: [
        {
          id: "multi_1",
          title: "다품목 혜택 · 최대 625만 캐시백 + 최대 140만P",
          category: "다품목·패키지",
          discount_amount: 6250000,
          is_max_cap: true,
          reason: "다품목 품목·모델별 차등 혜택",
          period: { from: "2026-12-01", until: "2026-12-31" },
          target_products: ["김치냉장고", "냉장고"],
          source_url: "https://www.lge.co.kr/multi-1",
        },
      ],
      note: "서로 다른 제품군 2종 이상 조합입니다.",
    },
    needs_check_benefits: [
      { id: "multi_1", title: "다품목 혜택 · 최대 625만 캐시백 + 최대 140만P", category: "다품목·패키지", discount_amount: 6250000, is_max_cap: true, reason: "다품목" },
      { id: "bundle_alternative_pair", title: "단짝 번들가 비교", category: "다품목·패키지", discount_amount: 560000, reason: "비교 옵션" },
      { id: "other_1", title: "포토리뷰 이벤트", category: "사용 보상", discount_amount: 30000, reason: "조건부 추가 혜택" },
    ],
  };

  const sheetOff = orderBenefitsHtml(data, "", false);
  assert.match(sheetOff, /전체 \(최대 할인 카드 자동\)/);
  assert.match(sheetOff, /<option value="NONE">카드 할인 미적용<\/option>/);
  assert.match(sheetOff, /id="benefitAffiliate"/);
  assert.doesNotMatch(sheetOff, /id="benefitAffiliate"[^>]*checked/);
  assert.match(sheetOff, /자동 선택: <b>LGE\.COM 결제일 할인 \(7%\)<\/b>/);
  assert.match(sheetOff, /class="benefit-badge aff">제휴카드<\/span>/);
  assert.match(sheetOff, /class="benefit-multi"/);
  assert.match(sheetOff, /다품목 추가 혜택 안내/);
  assert.match(sheetOff, /2개 제품군/);
  assert.match(sheetOff, /다품목할인 대상 2개/);
  assert.match(sheetOff, /비교 옵션<\/span>\s*<b>단짝 번들가/);
  assert.match(sheetOff, /289,010원/);
  // multi_1 and bundle_alternative_pair should NOT be duplicated inside .benefit-check
  const checkSection = sheetOff.split('class="benefit-check"')[1] || "";
  assert.doesNotMatch(checkSection, /다품목 혜택 · 최대 625만 캐시백/);
  assert.doesNotMatch(checkSection, /단짝 번들가 비교/);
  assert.match(checkSection, /포토리뷰 이벤트/);
  assert.match(checkSection, /조건부 · 확인 필요 혜택 1건/);

  const sheetOn = orderBenefitsHtml(data, "신한", true);
  assert.match(sheetOn, /id="benefitAffiliate"[^>]*checked/);

  const bundleWinner = orderBenefitsHtml({
    available: true,
    health_status: "ok",
    notice: DEFAULT_BENEFIT_NOTICE,
    base_total_price: 5260000,
    estimated_min_price: 4375900,
    max_discount_amount: 884100,
    bundle_applied: { main_name: "A", partner_name: "B", bundle_total_price: 4375900, bundle_discount: 884100 },
    selected_card_summary: { mode: "issuer", requested_issuer: "현대", include_affiliate_cards: false, applied_card_title: null, applied_issuers: [], is_affiliate_card: false, discount_amount: 0 },
    applied_benefits: [],
    needs_check_benefits: [],
  }, "현대", false);
  assert.match(bundleWinner, /단짝 번들가 우선 적용 \(현대 중복 여부는 확인 필요 참고\)/);
});

test("Red-Team UI 회귀: 실패 시 컨트롤·재시도 보존, NONE 체크해제, warn/카탈로그역전/0원·NaN 방어", () => {
  const errHtml = orderBenefitsHtml(null, "현대", true);
  assert.match(errHtml, /id="benefitIssuer"/);
  assert.match(errHtml, /id="benefitAffiliate"/);
  assert.match(errHtml, /id="benefitRetry"/);

  const noneHtml = orderBenefitsHtml({
    available: true,
    health_status: "ok",
    notice: DEFAULT_BENEFIT_NOTICE,
    base_total_price: 2000000,
    estimated_min_price: 2000000,
    max_discount_amount: 0,
    applied_benefits: [],
    needs_check_benefits: [],
    selected_card_summary: { mode: "none", requested_issuer: "NONE", include_affiliate_cards: false, applied_card_title: null, applied_issuers: [], is_affiliate_card: false, discount_amount: 0 },
  }, "NONE", true);
  assert.match(noneHtml, /id="benefitAffiliate"[^>]*disabled/);
  assert.doesNotMatch(noneHtml, /id="benefitAffiliate"[^>]*checked/);

  assert.match(benefitsBarHtml({ available: true, health_status: "warn", health_notice: "혜택 정보 확인 중", max_discount_amount: 0 }), /혜택 정보 확인 중/);
  assert.match(benefitsBarHtml({ available: true, health_status: "ok", base_total_price: 849000, catalog_total_price: 669000, estimated_min_price: 743100, max_discount_amount: 105900 }), /LGE\.COM 혜택가 확인 필요/);

  const edgeHtml = orderBenefitsHtml({
    available: true,
    health_status: "ok",
    notice: DEFAULT_BENEFIT_NOTICE,
    base_total_price: Number.NaN,
    estimated_min_price: 1000000,
    max_discount_amount: 0,
    applied_benefits: [{ id: "a", title: "테스트", category: "쿠폰", discount_amount: 0, source_url: "https://www.lge.co.kr/a" }],
    needs_check_benefits: [{ id: "n", title: "참고", reason: "확인", discount_amount: 0 }],
  }, "", false);
  assert.doesNotMatch(edgeHtml, /NaN/);
  assert.doesNotMatch(edgeHtml, /-0원/);
  assert.doesNotMatch(edgeHtml, /예상 0원/);
  assert.match(edgeHtml, /rel="noopener noreferrer"/);

  const compactAff = compactBenefitHtml({
    available: true,
    health_status: "ok",
    notice: DEFAULT_BENEFIT_NOTICE,
    base_total_price: 2000000,
    estimated_min_price: 1800000,
    max_discount_amount: 200000,
    applied_benefits: [{ id: "aff", category: "카드·결제", discount_amount: 200000, is_affiliate_card: true }],
  });
  assert.match(compactAff, /class="benefit-badge aff">제휴카드<\/span>/);
});
