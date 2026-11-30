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
  assert.match(dHtml, /연결 시간 초과/);
  assert.match(dHtml, /2,000,000원/);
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
  assert.match(sStale, /연결 시간 초과/);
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
