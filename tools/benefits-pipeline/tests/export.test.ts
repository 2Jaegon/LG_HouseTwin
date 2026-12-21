// 수집 데이터 API 간결형 (schema_version 2, 11/30)
// 다른 AI 서비스가 읽는다. 11/30 측정: 예전 형태는 161건에 937KB(약 30만 토큰) — 같은 혜택이 기획전마다 반복(카드 7% ×17),
// card_offers 가 payload·rules 에 두 번, 내부 검증 기록·정규화 기록·null 칸·대상 모델 코드 5천여 개가 섞여 있었다.
import { describe, expect, it } from "vitest";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const L = require("../n8n/lib/benefit-lib.cjs");

const card = (issuer: string) => ({ issuer, kind: "BILLING_DISCOUNT", rate: 0.07, cap: 1000000, min_spend: null, flat_amount: null, channel: "LGE.COM",
  excludes: ["CHECK_CARD"], card_product_id: null, stack_group: "LGECOM_BILLING", months: null, new_customer_only: false, installment_months: [] });
const billing = (url: string, products: string[], models: string[], seen: string) => ({
  version_id: 1, program_id: "card_" + url.slice(-4), category: "PAYMENT", acquisition_type: "DIRECT_ONLINE", title: "카드 결제일 할인 7%",
  valid_from: null, valid_until: "2026-12-31", status: "ACTIVE", trust: "OFFICIAL", source_url: url, seen_at: seen, last_verified_at: seen,
  payload: {
    id: "card_" + url.slice(-4), title: "카드 결제일 할인 7%", category: "PAYMENT", channels: ["LGE.COM"], valid_until: "2026-12-31",
    discount_rate_max: 7, max_benefit_amount: null, benefit_summary: "카드 결제일 할인 7%", source_url: url, landing_url: url,
    card_offers: [card("SHINHAN"), card("HYUNDAI")], parsed_by: "rule", confidence: "medium", confidence_reasons: ["x"],
    normalize_fixes: ["조건 유형 OTHER→PAYMENT_METHOD"], lint_warnings: [], crawlability: "AUTO_DYNAMIC_JS",
    eligibility: { products: [], excluded: [], conditions: [{ type: "PAYMENT_METHOD", value: "대상 카드: 신한/현대", quote: "대상 카드 : 신한/현대", quote_ok: true }] },
    stack: { note: "카드 서비스와 중복 지급 불가", exclusive_types: ["CARD_DISCOUNT"], stackable_types: [] },
    trap_warnings: ["간편결제는 제외"], how_to_claim: [],
    verification: { verified: true, checks: [{ name: "공식 출처", ok: true }], target_products: products, target_models: models, seen_at: seen },
  },
  rules: { card_offers: [card("SHINHAN"), card("HYUNDAI")], bundle_rules: [], stack: { note: "카드 서비스와 중복 지급 불가" } },
  evidence: [{ field: "discount_rate_max", value: 7, quote: "결제일 할인 7%", ok: true, why: "ok" }],
});
const coupon = {
  version_id: 3, program_id: "bs_coupon", category: "PROMOTION", title: "쿠폰팩", valid_from: "2026-11-01", valid_until: "2026-11-30",
  source_url: "https://bestshop.lge.co.kr/event/detail/EV1", seen_at: "2026-11-30T01:00:00Z",
  payload: { title: "쿠폰팩", category: "PROMOTION", channels: ["BESTSHOP"], valid_from: "2026-11-01", valid_until: "2026-11-30", max_benefit_amount: 1040000,
    image_read: true, eligibility: { products: [], excluded: [], conditions: [] }, verification: { target_products: ["TV"], target_models: ["OLED65C5"] } },
  rules: { card_offers: [], bundle_rules: [] }, evidence: [],
};
const data = {
  schema_version: 1, generated_at: "2026-11-30T02:00:00Z",
  health: { status: "ok", checked_at: "2026-11-30T02:00:00Z", last_success_at: "2026-11-30T01:59:00Z", runs_24h: 224, errors_24h: 3, discover_problem: null, llm_billing: false },
  benefits: [
    billing("https://www.lge.co.kr/benefits/exhibitions/detail-PE0001", ["WASHER", "DRYER"], ["W1", "W2"], "2026-11-30T00:00:00Z"),
    billing("https://www.lge.co.kr/benefits/exhibitions/detail-PE0002", ["TV"], ["T1"], "2026-11-30T01:00:00Z"),
    coupon,
  ],
  bundle_pairs: [{ url: "https://www.lge.co.kr/x", seen_at: "s", main_model: "M", main_name: "본품", main_price: 100, main_quote: "1만원 번들할인", partner_model: "P", partner_name: "짝", partner_price: 50, partner_quote: "q", main_discount: 10, partner_discount: 5 }],
  card_products: [{ id: "c1", issuer: "SHINHAN" }],
  products: null,
};

describe("compactExport", () => {
  const out = L.compactExport(data, {});
  const s = JSON.stringify(out);

  it("같은 혜택은 한 건으로, 출처마다 대상 가전·모델 수를 따로 남긴다 (기획전마다 행사 모델이 다름)", () => {
    expect(out.schema_version).toBe(2);
    expect(out.benefits.length).toBe(2);
    const b = out.benefits.find((x: any) => x.title === "카드 결제일 할인 7%");
    expect(b.sources).toEqual([
      { url: "https://www.lge.co.kr/benefits/exhibitions/detail-PE0001", products: ["세탁기", "건조기"], model_count: 2 },
      { url: "https://www.lge.co.kr/benefits/exhibitions/detail-PE0002", products: ["TV"], model_count: 1 },
    ]);
    expect(b.checked_at).toBe("2026-11-30T01:00:00Z");
  });

  it("조건이 같은 카드사는 묶고, 이름·방식은 한글, 율은 %, 빈 칸은 뺀다", () => {
    const b = out.benefits.find((x: any) => x.title === "카드 결제일 할인 7%");
    expect(b.cards).toEqual([{ issuers: ["신한", "현대"], kind: "결제일 할인", rate_pct: 7, cap: 1000000, channel: "LGE.COM", excludes: ["CHECK_CARD"] }]);
    expect(b.category).toBe("카드·결제");
    expect(b.conditions).toEqual(["대상 카드: 신한/현대"]);
    expect(b.stacking).toBe("카드 서비스와 중복 지급 불가");
    expect(b.cautions).toEqual(["간편결제는 제외"]);
    expect(b.period).toEqual({ until: "2026-12-31" });
  });

  it("내부 검증·정규화 기록, 원문 인용, null 은 내보내지 않는다", () => {
    for (const k of ["verification", "normalize_fixes", "lint_warnings", "confidence", "evidence", "parsed_by", "quote_ok", "crawlability", "landing_url", "stack_group", "card_product_id", "main_quote", ":null"]) {
      expect(s, k).not.toContain(k);
    }
  });

  it("이미지에서 읽은 혜택 표시는 남긴다", () => {
    expect(out.benefits.find((x: any) => x.title === "쿠폰팩")).toMatchObject({ image_read: true, max_amount: 1040000, period: { from: "2026-11-01", until: "2026-11-30" } });
  });

  it("모델 코드 목록은 include=models 일 때만", () => {
    expect(s).not.toContain("W1");
    const full = L.compactExport(data, { includeModels: true });
    expect(full.benefits.find((x: any) => x.title === "카드 결제일 할인 7%").sources[0].models).toEqual(["W1", "W2"]);
  });

  it("수집 상태는 받는 쪽이 판단할 것만, 번들 짝은 값만", () => {
    expect(out.health).toEqual({ status: "ok", checked_at: "2026-11-30T02:00:00Z", last_success_at: "2026-11-30T01:59:00Z" });
    expect(out.bundle_pairs[0]).toEqual({ url: "https://www.lge.co.kr/x", main_model: "M", main_name: "본품", main_price: 100, main_discount: 10, partner_model: "P", partner_name: "짝", partner_price: 50, partner_discount: 5 });
    expect(out.card_products).toEqual([{ id: "c1", issuer: "SHINHAN" }]);
  });
});

describe("제목만 다른 같은 혜택 통합 (12/02 포토리뷰 3만P 두 건)", () => {
  const URLM = "https://www.lge.co.kr/benefits/exhibitions/detail-PE00923012";
  const item = (id: string, title: string, over: Record<string, unknown> = {}, src = URLM) => ({
    version_id: 9, program_id: id, category: "USAGE_REWARD", title, valid_from: "2026-12-01", valid_until: "2026-12-31",
    source_url: src, seen_at: "2026-12-02T01:00:00Z", page_title: "LG 모니터 통합 기획전",
    payload: { title, category: "USAGE_REWARD", channels: ["LGE.COM"], valid_from: "2026-12-01", valid_until: "2026-12-31", max_benefit_amount: 30000,
      eligibility: { products: [], excluded: [], conditions: [{ value: id + " 조건" }] }, verification: { target_products: ["PC_MONITOR"], target_models: ["27U1"] }, ...over },
    rules: { card_offers: [], bundle_rules: [] }, evidence: [],
  });
  const run = (benefits: any[]) => L.compactExport({ generated_at: "x", health: {}, benefits }, {}).benefits;

  it("같은 페이지·같은 값·같은 종료일·같은 혜택 종류(포토리뷰)면 한 건으로, 받는 조건은 모두 남긴다", () => {
    const b = run([item("a", "포토리뷰 작성 · 최대 3만P 증정"), item("b", "포토리뷰 이벤트(회원 ID별 1회) · 최대 3만P")]);
    expect(b.length).toBe(1);
    expect(b[0].conditions).toEqual(["a 조건", "b 조건"]);
    expect(b[0].sources).toEqual([{ url: URLM, page: "LG 모니터 통합 기획전", products: ["PC·모니터"], model_count: 1 }]);
  });
  it("혜택 종류가 다르거나(재구독/다품목·베스트 리뷰어) 값·출처가 다르면 합치지 않는다", () => {
    expect(run([item("a", "구독 · 다품목 구독 시 월 구독료 최대 5% 할인"), item("b", "구독 · 재구독 시 월 구독료 최대 5% 할인")]).length).toBe(2);
    expect(run([item("a", "포토리뷰 최대 3만P"), item("b", "포토리뷰 · 베스트 리뷰어 이벤트(추첨/전원)")]).length).toBe(2);
    expect(run([item("a", "포토리뷰 최대 3만P"), item("b", "포토리뷰 최대 3만P 증정", { max_benefit_amount: 20000 })]).length).toBe(2);
    expect(run([item("a", "포토리뷰 최대 3만P"), item("b", "포토리뷰 3만P 증정", {}, "https://www.lge.co.kr/benefits/exhibitions/detail-PE00000001")]).length).toBe(2);
    expect(run([item("a", "LGE.COM 신한카드 7%"), item("b", "LGE.COM 우리카드 7%")]).length).toBe(2);
  });
  it("페이지 제목에서 ' | 혜택/이벤트 | LG전자' 같은 꼬리를 뗀다", () => {
    expect(L.pageTitleOf("LG 모니터 통합 기획전 | 혜택/이벤트 | LG전자")).toBe("LG 모니터 통합 기획전");
    expect(L.pageTitleOf("[12월 9일] 다품목&가전구독 LIVE 사전 알림 신청 EVENT | LG전자 : BEST SHOP")).toBe("[12월 9일] 다품목&가전구독 LIVE 사전 알림 신청 EVENT");
    expect(L.pageTitleOf("")).toBe(null);
  });
});

describe("같은 카드 혜택 통합 (12/03 하나·현대 카드가 카드혜택·구독혜택 두 페이지에, NH 올원이 한 페이지에 두 ID 로)", () => {
  const CD = "https://www.lge.co.kr/benefits/card-discount";
  const RS = "https://www.lge.co.kr/care-solutions/rentalService-benefits";
  const tier = (flat: number, spend: number | null, over: Record<string, unknown> = {}) => ({ issuer: "OTHER", kind: "BILLING_DISCOUNT", rate: null, cap: null,
    flat_amount: flat, min_spend: spend, prev_month_spend: null, channel: "SUBSCRIPTION", months: null, stack_group: null, excludes: [], purchase_types: ["SUBSCRIPTION"], ...over });
  const row = (id: string, url: string, offers: any[], over: Record<string, unknown> = {}, title = "구독 · LG전자 플러스 하나카드", seen = "2026-12-03T01:00:00Z") => ({
    version_id: 1, program_id: id, category: "SUBSCRIPTION", title, valid_from: null, valid_until: null, source_url: url, seen_at: seen,
    payload: { title, category: "SUBSCRIPTION", channels: ["LGE.COM"], card_offers: offers, eligibility: { products: [], excluded: [], conditions: [] }, verification: {}, ...over },
    rules: { card_offers: offers, bundle_rules: [] }, evidence: [],
  });
  const run = (benefits: any[]) => L.compactExport({ generated_at: "x", health: {}, benefits }, {}).benefits;

  it("제목·단계 금액이 같고 실적 조건을 한쪽만 못 읽었으면 한 건, 대표는 조건을 읽은 쪽", () => {
    const cd = row("cd", CD, [tier(13000, null), tier(17000, null)]);
    const rs = row("rs", RS, [tier(13000, 300000), tier(17000, 700000)], { max_benefit_amount: 17000 }, undefined, "2026-12-03T00:00:00Z");
    const b = run([cd, rs]);
    expect(b.length).toBe(1);
    expect(b[0].id).toBe("rs");
    expect(b[0].cards.map((c: any) => c.min_spend)).toEqual([300000, 700000]);
    expect(b[0].sources.map((s: any) => s.url).sort()).toEqual([RS, CD].sort());
    // 현황 페이지도 같은 함수로 합친다
    const out = L.mergeSameKind([[cd], [rs]]);
    expect(out.length).toBe(1);
    expect(out[0].g[0].program_id).toBe("rs");
  });

  it("같은 페이지에 같은 카드가 두 ID 로 있어도(재추출 때 ID 가 바뀜) 한 건", () => {
    const t = "구독 · NH 올원 LG전자 BEST 카드";
    const b = run([
      row("lg_5", CD, [tier(10000, 300000), tier(15000, 600000), tier(20000, 1000000), tier(10000, null)], { valid_from: "2026-12-01", valid_until: "2026-12-31" }, t),
      row("nh_lg_best", CD, [tier(10000, null), tier(20000, null), tier(15000, null), tier(10000, null)], {}, t),
    ]);
    expect(b.length).toBe(1);
    expect(b[0].id).toBe("lg_5");
  });

  it("단계 금액·실적 조건·제공 개월이 서로 다르거나 제목(카드)·카드사가 다르면 따로 둔다", () => {
    const jb = "구독 · 전북은행 베스트케어 카드";
    // 한쪽이 단계를 빠뜨림 (12/03 전북 카드혜택 페이지 행에 100만원 단계 없음) → 금액 묶음이 달라 따로
    expect(run([row("a", CD, [tier(8000, null), tier(8000, null)], {}, jb), row("b", RS, [tier(8000, 300000), tier(8000, null), tier(20000, 1000000)], {}, jb)]).length).toBe(2);
    expect(run([row("a", CD, [tier(13000, 300000)]), row("b", RS, [tier(13000, 400000)])]).length).toBe(2);
    expect(run([row("a", CD, [tier(13000, null, { months: 60 })]), row("b", RS, [tier(13000, 300000, { months: 36 })])]).length).toBe(2);
    expect(run([row("a", CD, [tier(8000, null)], {}, "구독 · LG전자 현대카드"), row("b", RS, [tier(8000, 400000)], {}, "구독 · LG전자 플러스 하나카드")]).length).toBe(2);
    expect(run([row("a", CD, [tier(8000, null, { issuer: "HANA" })]), row("b", RS, [tier(8000, 400000, { issuer: "HYUNDAI" })])]).length).toBe(2);
    expect(run([row("a", CD, [tier(8000, null)], { valid_until: "2026-12-31" }), row("b", RS, [tier(8000, 400000)], { valid_until: "2027-01-31" })]).length).toBe(2);
  });

  it("카드 이름 표기만 다른 같은 카드(은행·카드 붙임, 'LG전자', 카드사 생략)는 단계가 같으면 한 건 (12/03 전북·광주·NH·구독엔로카)", () => {
    const bc = () => [tier(8000, null), tier(8000, 300000), tier(20000, 1000000)];
    const jb = run([row("a", CD, bc(), {}, "구독 · 전북은행 베스트케어 카드"), row("b", RS, bc(), {}, "구독 · 베스트케어 전북카드")]);
    expect(jb.length).toBe(1);
    expect(jb[0].sources.map((s: any) => s.url).sort()).toEqual([RS, CD].sort());
    expect(run([row("a", CD, bc(), {}, "구독 · 광주은행 베스트케어 카드"), row("b", RS, bc(), {}, "구독 · 베스트케어 광주카드")]).length).toBe(1);
    const nh = () => [tier(10000, null, { issuer: "NH" }), tier(10000, 300000, { issuer: "NH" }), tier(15000, 600000, { issuer: "NH" }), tier(20000, 1000000, { issuer: "NH" })];
    expect(run([row("a", CD, nh(), {}, "구독 · NH 올원 LG전자 BEST 카드"), row("b", RS, nh(), {}, "구독 · 올원 LG전자 NH카드")]).length).toBe(1);
    const lo = (m: number | null = null) => [tier(13000, 400000, { issuer: "LOTTE", months: m }), tier(18000, 800000, { issuer: "LOTTE", months: m })];
    expect(run([row("a", CD, lo(), {}, "구독 · LG구독엔로카 롯데카드"), row("b", RS, lo(), {}, "구독 · LG전자 LG구독엔로카 카드")]).length).toBe(1);
    // 프로모션 행: 제공 개월을 한쪽만 읽음(카드혜택 페이지는 없음)
    expect(run([row("a", CD, lo(), {}, "구독 · LG구독엔로카 롯데카드 프로모션 추가 할인"), row("b", RS, lo(72), {}, "구독 · LG전자 LG구독엔로카 카드 프로모션 추가 할인")]).length).toBe(1);
  });

  it("단계가 같아도 이름에 다른 낱말이 있거나(전북·광주) 겹치는 낱말이 카드사 이름뿐이면 따로 둔다", () => {
    const bc = () => [tier(8000, null), tier(8000, 300000), tier(20000, 1000000)];
    expect(run([row("a", CD, bc(), {}, "구독 · 전북은행 베스트케어 카드"), row("b", RS, bc(), {}, "구독 · 베스트케어 광주카드")]).length).toBe(2);
    const lo = () => [tier(13000, 400000, { issuer: "LOTTE" })];
    expect(run([row("a", CD, lo(), {}, "구독 · LG전자 롯데카드"), row("b", RS, lo(), {}, "구독 · LG구독엔로카 롯데카드")]).length).toBe(2);
    // 기본 혜택과 프로모션 추가 할인은 다른 혜택
    expect(run([row("a", CD, lo(), {}, "구독 · LG구독엔로카 롯데카드"), row("b", RS, lo(), {}, "구독 · LG구독엔로카 롯데카드 프로모션 추가 할인")]).length).toBe(2);
  });
});

describe("Shape export 노드 (n8n 샌드박스)", () => {
  const run = async (query: Record<string, string>, input: any) => {
    const { readFileSync } = await import("node:fs");
    const vm = await import("node:vm");
    const wf = JSON.parse(readFileSync("n8n/workflows/lgb-api.json", "utf8"));
    const n = wf.nodes.find((x: any) => x.name === "Shape export");
    const $ = (name: string) => ({ first: () => ({ json: name === "Benefits export" ? { query } : {} }) });
    return vm.runInContext(`(async () => {\n${n.parameters.jsCode}\n})()`, vm.createContext({ $input: { first: () => ({ json: input }) }, $ }));
  };
  it("기본은 간결형", async () => {
    const r = await run({}, { data });
    expect(r[0].json.body.schema_version).toBe(2);
  });
  it("format=full 이면 예전 형태 그대로", async () => {
    const r = await run({ format: "full" }, { data });
    expect(r[0].json.body).toEqual(data);
  });
  it("include=models 면 출처마다 모델 목록", async () => {
    const r = await run({ include: "products,models" }, { data });
    expect(r[0].json.body.benefits[0].sources[0].models).toEqual(["W1", "W2"]);
  });
  it("DB 조회 실패는 오류로", async () => {
    const r = await run({}, { error: { message: "x" } });
    expect(r[0].json).toEqual({ status: 500, body: { error: "수집 DB 조회 실패" } });
  });
});
