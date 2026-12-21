import { describe, expect, it } from "vitest";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const L = require("../n8n/lib/benefit-lib.cjs");

describe("Korean amount parsing", () => {
  it("reads 만/억/원 forms", () => {
    expect(L.parseKrwAmounts("최대 100만 원")).toEqual([1_000_000]);
    expect(L.parseKrwAmounts("1,000,000원 할인")).toEqual([1_000_000]);
    expect(L.parseKrwAmounts("1억 2000만 원")).toEqual([120_000_000]);
    expect(L.parseKrwAmounts("3천만 원 이상")).toEqual([30_000_000]);
    expect(L.parseKrwAmounts("월 최대 17,000원/27,000원")).toEqual([17_000, 27_000]);
  });
  it("does not merge separate amounts", () => {
    expect(L.parseKrwAmounts("10만 20만 50만")).toEqual([100_000, 200_000, 500_000]);
  });
  it("ignores bare numbers", () => {
    expect(L.parseKrwAmounts("12개월 7%")).toEqual([]);
  });
});

describe("URL handling", () => {
  it("normalizes and filters detail links", () => {
    const links = L.extractLinks(
      [
        "/benefits/exhibitions/detail-PE00343001?tab=TV",
        "https://www.lge.co.kr/benefits/exhibitions/detail-PE00343001#x",
        "https://www.lge.co.kr/benefits/liveshow/detail-LE00000242?utm_source=a",
        "https://www.lge.co.kr/support/x",
        "javascript:void(0)",
      ],
      "https://www.lge.co.kr/benefits",
      "^https://www\\.lge\\.co\\.kr/benefits/(exhibitions/detail-PE\\d+|liveshow/detail-LE\\d+)",
    );
    expect(links).toEqual([
      "https://www.lge.co.kr/benefits/exhibitions/detail-PE00343001",
      "https://www.lge.co.kr/benefits/liveshow/detail-LE00000242",
    ]);
  });
  it("works without a global URL (n8n Code sandbox)", () => {
    const saved = globalThis.URL;
    // @ts-expect-error simulate sandbox without URL
    delete globalThis.URL;
    try {
      expect(L.normalizeUrl("detail-PE1?inflow=lgekor&b=2#x", "https://bestshop.lge.co.kr/event/list/")).toBe("https://bestshop.lge.co.kr/event/list/detail-PE1?b=2");
      expect(L.normalizeUrl("//www.lge.co.kr/a?tab=x", "https://www.lge.co.kr/")).toBe("https://www.lge.co.kr/a");
      expect(L.domainTrust("https://www.lge.co.kr:443/x")).toBe("OFFICIAL");
      expect(L.isHomeUrl("https://www.lge.co.kr/")).toBe(true);
    } finally {
      globalThis.URL = saved;
    }
  });
  it("rates source trust by domain", () => {
    expect(L.domainTrust("https://bestshop.lge.co.kr/x")).toBe("OFFICIAL");
    expect(L.domainTrust("https://www.etnews.com/1")).toBe("PRESS");
    expect(L.domainTrust("https://someblog.tistory.com/1")).toBe("UNOFFICIAL");
  });
});

describe("link health", () => {
  it("catches ended pages that still return 200", () => {
    const r = L.classifyHealth({ url: "https://www.lge.co.kr/benefits/exhibitions/detail-PE1", status: 200, finalUrl: "https://www.lge.co.kr/benefits/exhibitions/detail-PE1", text: "안내\n기획전이 종료되었습니다." });
    expect(r.verdict).toBe("ENDED");
  });
  it("catches redirect to home", () => {
    const r = L.classifyHealth({ url: "https://www.lge.co.kr/benefits/exhibitions/detail-PE1", status: 200, finalUrl: "https://www.lge.co.kr/", text: "메인" });
    expect(r.verdict).toBe("REDIRECT_HOME");
  });
  it("passes a live page", () => {
    expect(L.classifyHealth({ url: "https://a.lge.co.kr/x", status: 200, finalUrl: "https://a.lge.co.kr/x", text: "7% 청구할인" }).verdict).toBe("OK");
  });
});

describe("change detection (hash stability)", () => {
  const hash = (text: string, xhr: { url: string; body: string }[]) =>
    L.contentHash(L.stableTextForHash(L.normalizeText(text)) + "\n" + L.prepareXhr(xhr).forHash);

  it("ignores product spec order and list order seen on real LGE.COM renders", () => {
    const a = "카드 7% 청구할인 최대 100만 원\nLG 퓨리케어 에어로 Hit3등급31.4㎡\nLG 퓨리케어 360˚ Hit62㎡2등급";
    const b = "LG 퓨리케어 360˚ Hit2등급62㎡\n카드 7% 청구할인 최대 100만 원\nLG 퓨리케어 에어로 Hit31.4㎡3등급";
    expect(hash(a, [])).toBe(hash(b, []));
  });

  it("still detects a real benefit change", () => {
    expect(hash("최대 15만 원 캐시백", [])).not.toBe(hash("최대 51만 원 캐시백", []));
    expect(hash("7% 청구할인", [])).not.toBe(hash("5% 청구할인", []));
    expect(hash("행사기간 2026.11.01 ~ 2026.11.30", [])).not.toBe(hash("행사기간 2026.11.01 ~ 2026.12.15", []));
  });

  it("drops noise XHR (menus, login, cart, wish, product prices) from hash and LLM input", () => {
    const noise = [
      { url: "https://apiv2.lge.co.kr/layoutsvc/ajax/v1/gnb/contents?contentsId=story&isMobile=Y", body: '{"a":1}' },
      { url: "https://www.lge.co.kr/mkt/ajax/commonmodule/memberInfo", body: '{"t":1}' },
      { url: "https://www.lge.co.kr/mkt/commonModule/addWish.lgajax?type=list&_=1795327975827", body: "{}" },
      { url: "https://apiv2.lge.co.kr/itemsvc/ajax/v1/model/retrieveMultipleModelInfo", body: '{"price":1}' },
    ];
    const noise2 = noise.map((x) => ({ ...x, body: x.body.replace("1", "2") }));
    const benefit = { url: "https://www.lge.co.kr/evt/ajax/exhibitions/benefitInfo?planEventId=PE00343001", body: '{"rate":7}' };
    const p = L.prepareXhr([...noise, benefit]);
    expect(p.kept.map((x: { url: string }) => x.url)).toEqual([benefit.url]);
    expect(p.forLlm).toBe('{"rate":7}');
    expect(hash("x", [...noise, benefit])).toBe(hash("x", [...noise2, benefit]));
  });

  it("drops lazily loaded product lists and oversized catalog responses", () => {
    const p = L.prepareXhr([
      { url: "https://www.lge.co.kr/benefits/exhibitions/exhibitionDetailMltpl.lgajax?planEventId=PE00343001&categoryName=TV&_=1", body: "{}" },
      { url: "https://www.lge.co.kr/evt/ajax/exhibitions/big", body: JSON.stringify({ items: "x".repeat(60000) }) },
      { url: "https://www.lge.co.kr/evt/ajax/exhibitions/employeeCategory?planEventId=PE00343001", body: '{"ok":true}' },
    ]);
    expect(p.kept.map((x: { url: string }) => x.url)).toEqual(["https://www.lge.co.kr/evt/ajax/exhibitions/employeeCategory?planEventId=PE00343001"]);
  });

  it("compares kept JSON regardless of key order, array order and volatile keys", () => {
    const u = "https://www.lge.co.kr/evt/ajax/exhibitions/x";
    const a = [{ url: u, body: '{"list":[{"id":1},{"id":2}],"serverTime":111,"rate":7}' }];
    const b = [{ url: u, body: '{"rate":7,"serverTime":222,"list":[{"id":2},{"id":1}]}' }];
    const c = [{ url: u, body: '{"rate":5,"serverTime":222,"list":[{"id":2},{"id":1}]}' }];
    expect(hash("x", a)).toBe(hash("x", b));
    expect(hash("x", a)).not.toBe(hash("x", c));
  });
});

describe("blacklist", () => {
  it("rejects the ended 2025 rebate", () => {
    const hit = L.checkBlacklist("2026 전 국민 1등급 10% 환급 받는 법", [{ pattern: "전\\s*국민\\s*1등급\\s*10\\s*%\\s*환급", reason: "종료" }]);
    expect(hit?.reason).toBe("종료");
  });
});

const page = `카드 혜택
신한·현대·KB국민·롯데·하나·우리카드로 50만 원 이상 결제 시 7% 결제일 할인 (최대 100만 원)
행사기간 2026.11.01 ~ 2026.11.30
체크카드·법인카드 제외`;

const benefit = {
  program_id: "lge_card_7pct_billing",
  title: "LGE.COM 카드 7% 청구할인",
  category: "PAYMENT",
  sub_category: "카드 청구할인",
  acquisition_type: "DIRECT_ONLINE",
  channels: ["LGE.COM"],
  purchase_type: ["LUMP_SUM", "INSTALLMENT"],
  target_audience: ["ALL"],
  benefit_summary: "50만 원 이상 결제 시 7% 결제일 할인",
  max_benefit_amount: 1_000_000,
  discount_rate_max: 7,
  conditions: "50만 원 이상",
  required_verification: null,
  how_to_claim: ["카드로 결제"],
  stackable_rules: "신한 플러스와 중복 불가",
  trap_warnings: ["체크·법인카드 제외"],
  landing_url: "https://www.lge.co.kr/benefits/card-discount",
  valid_from: "2026-11-01",
  valid_until: "2026-11-30",
  coupon_validity_days: null,
  card_offers: [
    { issuer: "HANA", card_name: null, card_product_id: null, channel: "LGE.COM", kind: "BILLING_DISCOUNT", rate: 0.07, flat_amount: null, cap: 1_000_000, min_spend: 500_000, prev_month_spend: null, commitment_spend: null, commitment_months: null, months: null, new_customer_only: false, dormant_months: null, installment_months: [], purchase_types: [], excludes: ["CHECK_CARD", "CORPORATE"], stack_group: "LGECOM_CARD_MAIN" },
  ],
  stack: { stack_group: "LGECOM_CARD_MAIN", exclusive_with: ["lge_card_shinhan_plus"], stackable_with: [] },
  evidence: [
    { field: "max_benefit_amount", quote: "(최대 100만 원)", source: "text" },
    { field: "discount_rate_max", quote: "7% 결제일 할인", source: "text" },
    { field: "valid_from", quote: "행사기간 2026.11.01", source: "text" },
    { field: "valid_until", quote: "2026.11.30", source: "text" },
    { field: "card_offers[0].rate", quote: "7% 결제일 할인", source: "text" },
    { field: "card_offers[0].cap", quote: "(최대 100만 원)", source: "text" },
    { field: "card_offers[0].min_spend", quote: "50만 원 이상 결제", source: "text" },
  ],
};

describe("evidence gate", () => {
  it("accepts values whose quotes are on the page", () => {
    const v = L.verifyEvidence(benefit, page);
    expect(v.failed).toEqual([]);
    expect(v.benefit.max_benefit_amount).toBe(1_000_000);
  });
  it("nulls a hallucinated amount", () => {
    const bad = { ...benefit, max_benefit_amount: 2_000_000 };
    const v = L.verifyEvidence(bad, page);
    expect(v.failed).toContain("max_benefit_amount");
    expect(v.benefit.max_benefit_amount).toBeNull();
  });
  it("nulls a quote that is not on the page", () => {
    const bad = { ...benefit, evidence: benefit.evidence.map((e) => (e.field === "valid_until" ? { ...e, quote: "2026.12.31" } : e)), valid_until: "2026-12-31" };
    // 12/02: 원문 어디에도 없는 날짜는 지어낸 값 → 비우고(종료일 없음 규칙을 따름) 대기 사유로 남기지 않는다
    const v = L.verifyEvidence(bad, page);
    expect(v.benefit.valid_until).toBeNull();
    expect(v.evidence.find((e: any) => e.field === "valid_until").why).toBe("date_not_in_page");
  });
  it("rejects a benefit period taken from a legal approval line (심의필 유효기간)", () => {
    // 11/24 실제: PE00482011 결제일 할인의 종료일이 카드 광고 심의필 유효기간 2027-09-09 로 저장됨
    const legalPage = "카드 결제일 할인 7%\n※ 준법감시 심의필 제20260910-Cpi-010호 (2026.09.10~2027.09.09)";
    const b = { ...benefit, max_benefit_amount: null, discount_rate_max: null, card_offers: [], valid_from: "2026-09-10", valid_until: "2027-09-09",
      evidence: [{ field: "valid_from", quote: "2026.09.10~2027.09.09", source: "text" }, { field: "valid_until", quote: "2026.09.10~2027.09.09", source: "text" }] };
    const v = L.verifyEvidence(b, legalPage);
    // 12/02: 심의필 줄에만 있는 날짜는 혜택 기간이 아니므로 버린다(값 비움)
    expect(v.benefit.valid_from).toBeNull();
    expect(v.benefit.valid_until).toBeNull();
    expect(v.evidence[1].why).toBe("date_not_in_page");
    // 같은 날짜가 행사 안내 줄에도 있으면 통과
    expect(L.verifyEvidence(b, legalPage + "\n행사 기간 2026.09.10~2027.09.09").failed).toEqual([]);
  });
  it("matches table-row quotes with or without the | separators", () => {
    const tablePage = "결제일 할인 혜택\n30만원 이상 | 13,000원 | 2,000원 | 15,000원";
    const b = { ...benefit, max_benefit_amount: 15_000, valid_from: null, valid_until: null, discount_rate_max: null, card_offers: [],
      evidence: [{ field: "max_benefit_amount", quote: "30만원 이상 13,000원 2,000원 15,000원", source: "text" }] };
    expect(L.verifyEvidence(b, tablePage).failed).toEqual([]);
  });
});

describe("card channel from title", () => {
  it("reads the channel prefix the prompt asks for", () => {
    expect(L.channelFromTitle("구독 · LG전자 KB국민 카드")).toBe("SUBSCRIPTION");
    expect(L.channelFromTitle("베스트샵 · 카드사별 혜택")).toBe("BESTSHOP");
    expect(L.channelFromTitle("LGE.COM · LGE.COM 신한카드")).toBe("LGE.COM");
    expect(L.channelFromTitle("구독케어 신한카드")).toBeNull();
  });
  it("overrides a wrong card_offers.channel in buildItem", () => {
    const b = { ...benefit, title: "구독 · LG전자 KB국민 카드", card_offers: [{ issuer: "KB", kind: "BILLING_DISCOUNT", channel: "LGE.COM" }] };
    const item = L.buildItem({ benefit: b, idx: 0, url: "https://www.lge.co.kr/benefits/card-discount", pageText: page, trust: "OFFICIAL", existing: [], blacklist: [], nowIso: "2026-11-23T00:00:00Z" });
    expect(item.rules.card_offers[0].channel).toBe("SUBSCRIPTION");
  });
});

describe("decide", () => {
  const base = { trust: "OFFICIAL", todayStr: "2026-11-22" };
  const ver = (b: typeof benefit) => L.verifyEvidence(b, page);
  it("sends a new program to review", () => {
    expect(L.decide({ ...base, isNew: true, next: benefit, verification: ver(benefit) }).decision).toBe("REVIEW");
  });
  it("marks identical content unchanged", () => {
    expect(L.decide({ ...base, isNew: false, prevPayload: benefit, next: { ...benefit }, verification: ver(benefit) }).decision).toBe("UNCHANGED");
  });
  it("auto-applies a period extension", () => {
    const next = { ...benefit, valid_until: "2026-12-15" };
    expect(L.decide({ ...base, isNew: false, prevPayload: benefit, next, verification: { failed: [], imageOnly: false } }).decision).toBe("AUTO");
  });
  it("reviews a rate change", () => {
    const next = { ...benefit, discount_rate_max: 5 };
    const d = L.decide({ ...base, isNew: false, prevPayload: benefit, next, verification: { failed: [], imageOnly: false } });
    expect(d.decision).toBe("REVIEW");
    expect(d.reason).toContain("discount_rate_max");
  });
  it("expires past end dates", () => {
    const next = { ...benefit, valid_until: "2026-10-31" };
    expect(L.decide({ ...base, isNew: false, prevPayload: benefit, next, verification: { failed: [], imageOnly: false } }).decision).toBe("EXPIRED");
  });
  it("reviews non-official sources even when unchanged fields shift", () => {
    const next = { ...benefit, valid_until: "2026-12-15" };
    expect(L.decide({ ...base, trust: "PRESS", isNew: false, prevPayload: benefit, next, verification: { failed: [], imageOnly: false } }).decision).toBe("REVIEW");
  });
});

describe("LLM request", () => {
  it("defaults to OpenAI Responses API with a strict JSON schema", () => {
    const req = L.buildLlmRequest({ url: "https://www.lge.co.kr/x", text: "abc", existing: [], shots: ["QUJD"] });
    expect(req.provider).toBe("openai");
    expect(req.truncated).toBe(false);
    const b = req.body;
    expect(b.model).toBe("gpt-5.4-nano");
    expect(b.max_output_tokens).toBe(16000);
    expect(b.instructions).toContain("추출기");
    expect(b.text.format).toMatchObject({ type: "json_schema", name: "lg_benefits", strict: true });
    expect(b.input[0].content[0]).toEqual({ type: "input_image", image_url: "data:image/jpeg;base64,QUJD", detail: "high" });
    expect(b.input[0].content[1].type).toBe("input_text");
    expect(b).not.toHaveProperty("fallbacks");
    expect(b).not.toHaveProperty("output_config");
  });

  it("keeps every object strict for OpenAI (all keys required, no extra keys)", () => {
    const walk = (s: any, path: string) => {
      if (s && s.type === "object") {
        expect(s.additionalProperties, path).toBe(false);
        expect([...s.required].sort(), path).toEqual(Object.keys(s.properties).sort());
        for (const [k, v] of Object.entries(s.properties)) walk(v, path + "." + k);
      }
      if (s && s.type === "array") walk(s.items, path + "[]");
    };
    walk(L.llmSchema(), "root");
  });

  it("builds a Claude request when the provider is anthropic", () => {
    const { body, provider } = L.buildLlmRequest({ url: "https://www.lge.co.kr/x", text: "abc", existing: [], provider: "anthropic" });
    expect(provider).toBe("anthropic");
    expect(body.model).toBe("claude-opus-5-5");
    expect(body.output_config.format.type).toBe("json_schema");
    expect(body.output_config.format.schema.properties.benefits.items.required).toContain("evidence");
  });

  it("falls back to the provider default when .env still names the other provider's model", () => {
    expect(L.resolveModel("openai", "claude-opus-5-5")).toBe("gpt-5.4-nano");
    expect(L.resolveModel("anthropic", "gpt-5.4")).toBe("claude-opus-5-5");
    expect(L.resolveModel("openai", "gpt-5.4")).toBe("gpt-5.4");
    expect(L.normalizeProvider(undefined)).toBe("openai");
  });

  it("parses OpenAI Responses output, refusals and truncation", () => {
    const ok = {
      object: "response", status: "completed", model: "gpt-5.4-mini", usage: { input_tokens: 10, output_tokens: 5 },
      output: [
        { type: "reasoning", summary: [] },
        { type: "message", role: "assistant", content: [{ type: "output_text", text: '{"page_status":"ACTIVE","benefits":[]}' }] },
      ],
    };
    const p = L.parseLlmResponse(ok);
    expect(p.ok).toBe(true);
    expect(p.data.page_status).toBe("ACTIVE");
    expect(p.usage.input_tokens).toBe(10);
    const refused = { object: "response", status: "completed", output: [{ type: "message", content: [{ type: "refusal", refusal: "no" }] }] };
    expect(L.parseLlmResponse(refused)).toMatchObject({ ok: false });
    expect(L.parseLlmResponse(refused).error).toContain("refusal");
    const cut = { object: "response", status: "incomplete", incomplete_details: { reason: "max_output_tokens" }, output: [] };
    expect(L.parseLlmResponse(cut).error).toContain("max_output_tokens");
    const bad = { error: { message: "Incorrect API key provided", type: "invalid_request_error" } };
    expect(L.parseLlmResponse(bad).ok).toBe(false);
    // n8n HTTP 노드가 401 을 넘겨준 실제 형태 (2026-11-22 확인)
    const n8nWrapped = { data: '{\n  "error": {\n    "message": "Incorrect API key provided: sk-inval**********test.",\n    "type": "invalid_request_error",\n    "code": "invalid_api_key"\n  },\n  "status": 401\n}' };
    const w = L.parseLlmResponse(n8nWrapped);
    expect(w.ok).toBe(false);
    expect(w.error).toContain("invalid_api_key");
  });

  it("parses refusals and text", () => {
    expect(L.parseLlmResponse({ stop_reason: "refusal", content: [] }).ok).toBe(false);
    expect(L.parseLlmResponse({ stop_reason: "end_turn", content: [{ type: "text", text: '{"page_status":"ACTIVE","benefits":[]}' }] }).data.page_status).toBe("ACTIVE");
  });
  it("builds a save item and keeps existing program ids", () => {
    const item = L.buildItem({ benefit, idx: 0, url: "https://www.lge.co.kr/benefits/card-discount", pageText: page, trust: "OFFICIAL",
      existing: [{ program_id: "lge_card_7pct_billing", title: "x", payload: benefit, status: "ACTIVE" }], blacklist: [], nowIso: "2026-11-22T00:00:00Z", todayStr: "2026-11-22" });
    expect(item.program_id).toBe("lge_card_7pct_billing");
    expect(item.rules.card_offers[0].issuer).toBe("HANA");
  });
});

describe("display summary (benefitView)", () => {
  it("formats won amounts the Korean way", () => {
    expect(L.won(1_000_000)).toBe("100만원");
    expect(L.won(15_000)).toBe("1만 5천원");
    expect(L.won(9_000)).toBe("9천원");
    expect(L.won(12_345_000)).toBe("1,234만 5천원");
    expect(L.won(null)).toBeNull();
  });
  it("describes a card offer in one line", () => {
    expect(L.describeOffer({ issuer: "KB", kind: "BILLING_DISCOUNT", rate: 0.07, cap: 1_000_000, min_spend: 500_000, prev_month_spend: 300_000, excludes: ["CHECK_CARD"] }))
      .toBe("KB국민 · 결제일 할인 7% (최대 100만원) · 50만원 이상 결제 · 전월 실적 30만원 이상 · 체크카드 제외");
    expect(L.describeOffer({ issuer: "HYUNDAI", kind: "INTEREST_FREE", installment_months: [3, 2] })).toBe("현대 · 무이자 할부 2~3개월");
  });
  it("builds a view with channels, products and evidence counts", () => {
    const v = L.benefitView(
      { title: "구독 · KB", channels: ["LGE.COM"], eligible_products: ["REFRIGERATOR", "WASHER"], max_benefit_amount: 15_000, conditions: "자동이체", trap_warnings: ["실적 미달 시 미적용"] },
      { card_offers: [{ issuer: "KB", kind: "SUBSCRIPTION_MONTHLY", flat_amount: 15_000, months: 72, prev_month_spend: 300_000, channel: "SUBSCRIPTION" }] },
      [{ field: "max_benefit_amount", ok: true }, { field: "x", ok: false }],
    );
    expect(v.channels).toEqual(["구독", "LGE.COM"]);
    expect(v.products).toEqual(["냉장고", "세탁기"]);
    expect(v.method[0]).toBe("KB국민 · 구독료 월 할인 1만 5천원 × 72개월 · 전월 실적 30만원 이상");
    expect(v.max_benefit).toBe("1만 5천원");
    expect([v.evidence_ok, v.evidence_all]).toEqual([1, 2]);
  });
});

describe("normalizeProduct", () => {
  it("accepts Korean product names and LG brand series", () => {
    expect(L.normalizeProduct("냉장고")).toBe("REFRIGERATOR");
    expect(L.normalizeProduct("워시타워")).toBe("WASHER");
    expect(L.normalizeProduct("LG 올레드 TV")).toBe("TV");
    expect(L.normalizeProduct("TV")).toBe("TV");
    expect(L.normalizeProduct("자동차")).toBeNull();
    expect(L.normalizeProduct("LG QNED AI (벽걸이형)")).toBe("TV");
    expect(L.normalizeProduct("LG 스탠바이미 2")).toBe("TV");
    expect(L.normalizeProduct("LG 코드제로 오브제컬렉션 A9")).toBe("VACUUM");
    expect(L.normalizeProduct("LG HOM-BOT AI 로니")).toBe("VACUUM");
    expect(L.normalizeProduct("LG 퓨리케어 하이드로타워")).toBe("AIR_PURIFIER");
    expect(L.normalizeProduct("LG 컨버터블 패키지 (냉동전용고)")).toBe("REFRIGERATOR");
    expect(L.normalizeProduct("LG 디오스 와인셀러")).toBe("REFRIGERATOR");
    expect(L.normalizeProduct("LG 휘센")).toBe("AIR_CONDITIONER");
    expect(L.normalizeProduct("LG 트롬")).toBe("WASHER");
    expect(L.normalizeProduct("LG 시네빔")).toBe("PROJECTOR");
  });
  it("maps real LGE.COM category path slugs in parseProductCards", () => {
    const cards = ["notebook", "air-purifier", "convertible-refrigerators", "lg-styler", "wash-combo", "humidifying-air-purifier", "winecellar"]
      .map((slug, idx) => ({ model_code: `MOD00${idx}`, category_path: slug, name: "", url: `https://www.lge.co.kr/${slug}/mod00${idx}` }));
    expect(L.parseProductCards(cards, []).map((x: any) => x.product)).toEqual([
      "PC_MONITOR", "AIR_PURIFIER", "REFRIGERATOR", "STYLER", "WASHER", "AIR_PURIFIER", "REFRIGERATOR",
    ]);
  });
  it("extracts nested /care-solutions/<slug>/ categories from product URLs", () => {
    const cards = [
      { model_code: "WD523ACB", category_path: "care-solutions", name: "", url: "https://www.lge.co.kr/care-solutions/water-purifiers/wd523acb" },
      { model_code: "FX24WSR", category_path: "care-solutions", name: "", url: "https://www.lge.co.kr/care-solutions/washing_machines/fx24wsr" },
      { model_code: "27LX6TPGA", category_path: "care-solutions", name: "", url: "https://www.lge.co.kr/care-solutions/stan-by-me/27lx6tpga" },
      { model_code: "MH61G", category_path: "care-solutions", name: "", url: "https://www.lge.co.kr/care-solutions/massage-chairs/mh61g" },
      { model_code: "SC5MSR42S", category_path: "care-solutions", name: "", url: "https://www.lge.co.kr/care-solutions/lg-styler/sc5msr42s" },
    ];
    expect(L.parseProductCards(cards, []).map((x: any) => x.product)).toEqual([
      "WATER_PURIFIER", "WASHER", "TV", "MASSAGE", "STYLER",
    ]);
  });
  // 12/03 다품목 혜택관: 렌더 스크립트가 탭마다 모은 목록(tabProducts) → 상품 행. 분류 영문 이름은 밑줄(vacuum_cleaners)이고,
  //  화면 카드·상품 목록 응답에 이미 있는 모델과 탭끼리 겹친 모델은 한 번만
  it("turns per-tab exhibition lists (tabProducts) into product rows", () => {
    const tabRows = [
      { model_code: "AS527WA", name: "LG 코드제로 A9S 오브제컬렉션", category: "청소기", sub_category: "", category_eng: "vacuum_cleaners", url: "https://www.lge.co.kr/product/vacuum-cleaners/as527wa", selling_price: 1090000, original_price: "1,290,000", status: "ACTIVE", tab: "청소기" },
      { model_code: "W825SVV182S", name: "LG 디오스 오브제컬렉션 STEM 얼음정수 냉장고", category: "냉장고", sub_category: "STEM", category_eng: "refrigerators", url: null, selling_price: 5650000, original_price: "6,272,000", status: "ACTIVE", tab: "냉장고" },
      { model_code: "L023E1P42", name: "LG 틔운 미니", category: "틔운미니", sub_category: "", category_eng: "lg_tiiun", url: null, selling_price: 199000, original_price: "199,000", status: "ACTIVE", tab: "틔운미니" },
      { model_code: "as527wa", name: "중복", category_eng: "vacuum_cleaners", tab: "R9" },
      { model_code: "OLED65C6ENA", name: "이미 화면 카드에 있음", category_eng: "tvs", tab: "TV" },
    ];
    const rows = L.parseTabProducts(tabRows, [{ model_code: "oled65c6ena" }]);
    expect(rows.map((x: any) => [x.model_code, x.product, x.selling_price, x.original_price, x.flags.source, x.flags.tab])).toEqual([
      ["AS527WA", "VACUUM", 1090000, 1290000, "tab", "청소기"],
      ["W825SVV182S", "REFRIGERATOR", 5650000, 6272000, "tab", "냉장고"],
      ["L023E1P42", "PLANT", 199000, 199000, "tab", "틔운미니"],
    ]);
    expect(L.parseTabProducts(undefined, [])).toEqual([]);
  });
});

describe("eligibility (대상 제품·받는 조건)", () => {
  const elig = {
    products: [{ product: "REFRIGERATOR", series: ["오브제컬렉션"], models: [], min_price: 1_000_000, note: null }],
    excluded: ["리퍼브"],
    conditions: [
      { type: "MIN_PURCHASE_AMOUNT", value: "150만원 이상 구매", amount: 1_500_000, quote: "150만원 이상" },
      { type: "APPLY_REQUIRED", value: "구매 후 30일 이내 응모", amount: null, quote: "30일 이내 응모" },
    ],
  };
  it("flags condition quotes found on the page without deleting conditions", () => {
    const r = L.checkConditionQuotes(elig, "행사 안내: 150만원 이상 구매 시");
    expect(r.conditions.map((c: any) => c.quote_ok)).toEqual([true, false]);
    expect(r.conditions.length).toBe(2);
  });
  it("matches ellipsis quotes when every substantial fragment appears on the page", () => {
    const el = {
      products: [], excluded: [],
      conditions: [
        { type: "NEW_CUSTOMER", value: "첫 구독 고객", quote: "LGE.COM 첫 구독 고객이라면…(1개 제품 구독 시", amount: null },
        { type: "APPLY_REQUIRED", value: "없는 문구", quote: "LGE.COM 첫 구독 고객이라면…존재하지않는단어", amount: null },
      ],
    };
    const r = L.checkConditionQuotes(el, "행사 안내: LGE.COM 첫 구독 고객이라면 혜택을 받을 수 있어요 (1개 제품 구독 시 적용)");
    expect(r.conditions.map((c: any) => c.quote_ok)).toEqual([true, false]);
  });
});

describe("period instructions for the LLM (11/24: '행사 기간 내 (2026.11.1 ~ 11.30)' 이 있는데 종료일을 비움)", () => {
  it("tells the model where a benefit period comes from and what is not a period", () => {
    const p = L.SYSTEM_PROMPT;
    expect(p).toMatch(/행사·이벤트·프로모션 기간/);      // 혜택 구간의 기간 문구로 채운다
    expect(p).toMatch(/연도가 없으면/);                   // '11.1(일) ~ 11.30(월)' 처럼 연도 없는 기간
    for (const notPeriod of ["쿠폰 사용기한", "지급일", "심의필", "최근 인기있는 혜택/이벤트"]) expect(p).toContain(notPeriod);
  });
});

describe("token saving (OpenAI 없이 판단)", () => {
  const page = "카드혜택\n결제일 할인 7% 최대 100만원\n행사기간: 2026.11.1 ~ 2026.11.30\nKB국민카드\n연체이자율 : 회원별 약정금리+최대 연 3%\n대표이사 : 홍길동\n유튜브 로고";
  it("drops legal boilerplate, footer and logo lines", () => {
    const t = L.trimForLlm(page, 40000).text;
    expect(t).toContain("결제일 할인 7%");
    expect(t).not.toContain("연체이자율");
    expect(t).not.toContain("대표이사");
    expect(t).not.toContain("로고");
  });
  it("drops the '최근 인기있는 혜택/이벤트' carousel (다른 기획전의 기간)", () => {
    const withCarousel = "구독 혜택\n첫 구독 10만P\n최근 인기있는 혜택/이벤트\n이벤트 제목\nLGE.COM 엘지닷 블랙프라이데이\n이벤트 기간\n2026.10.29~2026.11.30\n" +
      "이벤트 제목\nTHE NEXT SCREEN\n이벤트 기간\n2026.08.14~2026.11.30\n1번 내용 보기\n2번 내용 보기\n다음\n유의사항\n2026.12.31 지급";
    const t = L.trimForLlm(withCarousel, 40000).text;
    expect(t).toContain("첫 구독 10만P");
    expect(t).not.toContain("블랙프라이데이");
    expect(t).not.toContain("2026.10.29");
    expect(t).not.toContain("2026.08.14");
    expect(t).toContain("유의사항\n2026.12.31 지급"); // 캐러셀 뒤 본문은 그대로
  });
  it("fingerprints facts so wording changes do not trigger the LLM", () => {
    const a = L.pageFacts(page);
    const b = L.pageFacts(page.replace("카드혜택", "카드 혜택 안내 (문구 변경)"));
    const c = L.pageFacts(page.replace("7%", "10%"));
    expect(a.hash).toBe(b.hash);
    expect(a.hash).not.toBe(c.hash);
    expect(a.list).toContain("card:KB국민");
  });
  it("decides when OpenAI is needed", () => {
    const f = L.pageFacts(page);
    expect(L.decideLlmNeed({ prev_hash: "h" }, { hash: "h", text: page }).skip).toBe("same_content");
    expect(L.decideLlmNeed({ prev_hash: "x", prev_facts: f.hash }, { hash: "h", text: page }).skip).toBe("same_facts");
    const existing = [{ evidence: [{ ok: true, quote: "최대 100만원" }, { ok: true, quote: "2026.11.30" }] }];
    expect(L.decideLlmNeed({ prev_hash: "x", existing }, { hash: "h", text: page }).skip).toBe("evidence_still_present");
    expect(L.decideLlmNeed({}, { hash: "h", text: "회사소개\n이용약관" }).skip).toBe("no_benefit_numbers");
    expect(L.decideLlmNeed({ prev_hash: "x", prev_facts: "old" }, { hash: "h", text: page }).skip).toBeNull();
    // 같은 날(24h 이내) 변동성 XHR/가격 차이로 prev_facts 만 바뀌었더라도 기존 근거 인용이 모두 살아있으면 재추출 생략
    expect(L.decideLlmNeed(
      { prev_hash: "x", prev_facts: "old", last_extracted_at: "2026-11-30T03:00:00Z", existing },
      { hash: "h", text: page },
      { now: "2026-11-30T12:00:00Z" },
    ).skip).toBe("evidence_still_present");
    // 단, 24h 이 지난 뒤 사실 지문이 바뀌었으면 다시 추출한다
    expect(L.decideLlmNeed(
      { prev_hash: "x", prev_facts: "old", last_extracted_at: "2026-11-28T00:00:00Z", existing },
      { hash: "h", text: page },
      { now: "2026-11-30T12:00:00Z" },
    ).skip).toBeNull();
  });
  it("does not skip the LLM just because rule-read card items are still on the page", () => {
    // 11/24 실제: LLM 추출을 한 번도 못 한 기획전 9곳이 규칙 카드 혜택의 근거만 보고 '근거 그대로' 로 건너뜀 → 나머지 혜택 영영 미수집
    const ruleOnly = [{ payload: { parsed_by: "rule", eligibility: {} }, evidence: [{ ok: true, quote: "최대 100만원" }] }];
    expect(L.decideLlmNeed({ prev_hash: "x", existing: ruleOnly }, { hash: "h", text: page }).skip).toBeNull();
    const llm = [{ payload: { eligibility: {} }, evidence: [{ ok: true, quote: "최대 100만원" }, { ok: true, quote: "2026.11.30" }] }];
    expect(L.decideLlmNeed({ prev_hash: "x", existing: [...ruleOnly, ...llm] }, { hash: "h", text: page }).skip).toBe("evidence_still_present");
  });
  it("re-extracts when the extraction instructions changed (추출 지시 버전)", () => {
    // 지시·스키마가 바뀌면 버전(해시)이 자동으로 바뀐다 → 예전 버전으로 추출한 페이지는 내용이 같아도 다시 추출
    expect(L.EXTRACT_VERSION).toMatch(/^[0-9a-f]{8,}$/);
    const opts = { extractVersion: L.EXTRACT_VERSION };
    const old = { prev_hash: "h", last_extracted_at: "2026-11-24T00:00:00Z", extract_version: "old" };
    expect(L.decideLlmNeed(old, { hash: "h", text: page }, opts)).toMatchObject({ skip: null, forced: "prompt_changed" });
    expect(L.decideLlmNeed({ ...old, extract_version: L.EXTRACT_VERSION }, { hash: "h", text: page }, opts).skip).toBe("same_content");
    // LLM 으로 한 번도 추출하지 못한 페이지(대기열이 last_extracted_at = null 로 줌)는 내용이 같아도 추출한다
    //  (11/24 실제: 크레딧 소진으로 추출 못 한 기획전이 '내용 동일'·'숫자 동일' 로 계속 건너뜀)
    const never = { prev_hash: "h", prev_facts: L.pageFacts(page).hash, last_extracted_at: null, extract_version: null };
    expect(L.decideLlmNeed(never, { hash: "h", text: page }, opts)).toMatchObject({ skip: null, forced: "never_extracted" });
    expect(L.decideLlmNeed(never, { hash: "h", text: "회사소개\n이용약관" }, opts).skip).toBe("no_benefit_numbers");
    // 혜택 숫자가 없는 페이지는 다시 부르지 않음
    expect(L.decideLlmNeed(old, { hash: "h", text: "회사소개\n이용약관" }, opts).skip).toBe("no_benefit_numbers");
  });
  it("sends no reasoning by default and caps output", () => {
    const { body } = L.buildLlmRequest({ url: "u", text: "t", existing: [], provider: "openai" });
    expect(body.reasoning).toBeUndefined();
    expect(body.max_output_tokens).toBe(16000);
    const withShot = L.buildLlmRequest({ url: "u", text: "t", existing: [], provider: "openai", shots: ["AAA"] }).body;
    expect(withShot.input[0].content[0].detail).toBe("high");
  });
});

describe("service readiness (11/23 개선)", () => {
  it("parses LGE.COM model info into products without the LLM", () => {
    const body = JSON.stringify({ data: [{ modelName: "T873MEE111", modelDisplayName: "LG 디오스 오브제컬렉션 냉장고", categoryName: "냉장고", subCategoryName: "상냉장/하냉동",
      modelStatusCode: "ACTIVE", priceInfo: { obsOriginalPrice: 2800000, obsSellingPrice: 2290000, couponPrice: 200000, bundleDiscountAmount: 274800, lastBenefitPrc: 1943700 },
      benefitInfo: { cardNm: "신한", dcRate: 7, payDcAmt: 146300 }, cmbnDcFlag: "Y" },
      { modelName: "WL21EGZU", modelDisplayName: "LG 트롬 오브제컬렉션 워시타워", categoryName: "세탁 건조기", subCategoryName: "워시타워", priceInfo: {}, benefitInfo: {} }] });
    const p = L.parseModelInfo([{ url: "https://apiv2.lge.co.kr/itemsvc/ajax/v1/model/retrieveMultipleModelInfo", body }]);
    expect(p.map((x: any) => x.product)).toEqual(["REFRIGERATOR", "WASHER"]);
    expect(p[0]).toMatchObject({ model_code: "T873MEE111", selling_price: 2290000, coupon_amount: 200000, card_name: "신한", card_rate: 7, last_benefit_price: 1943700 });
    expect(p[0].flags.combo).toBe(true);
  });

  it("flags product/category mismatches by rule", () => {
    const w = L.lintBenefit({ title: "식기세척기 특가", conditions: "식기세척기 구매 시", eligible_products: ["COOKING"], card_offers: [], bundle_rules: [] });
    expect(w.join()).toContain("식기세척기");
    const w2 = L.lintBenefit({ title: "가전+가구 결합", conditions: "가전과 가구를 함께", eligible_products: ["ALL"],
      bundle_rules: [{ required_products: ["ALL"], discount_rate: 0.1 }], card_offers: [] });
    expect(w2.some((x: string) => x.includes("가구"))).toBe(true);
    expect(L.lintBenefit({ title: "냉장고 쿠폰", eligible_products: ["REFRIGERATOR"], card_offers: [], bundle_rules: [] })).toEqual([]);
  });
  it("drops the same benefit extracted twice from one page (같은 페이지 중복)", () => {
    // 11/24 실제: PE00969003 '구독 · LGE.COM 첫 구독 10만P' 가 _p, _p_2 로 두 번 게시 → 받는 쪽이 20만P 로 합산할 위험
    const item = (id: string, title: string, amt: number) => ({ program_id: id, payload: { title, max_benefit_amount: amt }, rules: {} });
    const out = L.dropSameBenefit([item("a", "구독 · LGE.COM 첫 구독 10만P", 100000), item("a", "LGE.COM 첫 구독 10만P", 100000), item("b", "다품목 구독 20만P", 200000)]);
    expect(out.map((x: any) => x.payload.title)).toEqual(["구독 · LGE.COM 첫 구독 10만P", "다품목 구독 20만P"]);
    // 금액이 다르면 다른 혜택
    expect(L.dropSameBenefit([item("a", "첫 구독", 100000), item("a", "첫 구독", 50000)]).length).toBe(2);
  });
  it("re-lints a stored benefit with the current rules (규칙을 바꾸면 저장된 혜택에도 자동 반영)", () => {
    // 저장된 payload 의 lint_warnings 는 추출 당시 규칙. 다시 읽을 때 지금 규칙으로 다시 계산한다
    const payload = { title: "엘지닷 쿠폰 혜택", eligible_products: ["ALL"], max_benefit_amount: 1_000_000, lint_warnings: [], benefit_summary: "총 100만원 앱전용 6종 쿠폰팩" };
    const evidence = [{ field: "max_benefit_amount", quote: "총 100만원", ok: true }];
    expect(L.relintBenefit(payload, {}, evidence).join()).toContain("쿠폰팩 총액");
    // 카드 규칙은 rules 쪽 값을 본다 (payload 의 card_offers 는 옛 값일 수 있음)
    const card = { title: "카드 7%", category: "PAYMENT", eligible_products: ["ALL"], card_offers: [], lint_warnings: [] };
    expect(L.relintBenefit(card, { card_offers: [{ issuer: "KB", kind: "BILLING_DISCOUNT", rate: 0.07 }] }, [])).toEqual([]);
    expect(L.relintBenefit(card, {}, []).join()).toContain("카드 혜택 항목 없음");
  });
  it("settles verification: targets first, then the rule check with the current rules (verifyAndSettle)", () => {
    const url = "https://www.lge.co.kr/benefits/exhibitions/detail-PE00923012";
    const pp = [{ url, model_code: "OLED65C5ENA", product: "TV" }, { url, model_code: "16Z90U-KU7WK", product: "PC_MONITOR" }];
    const ctx = { trust: "OFFICIAL", pageProducts: pp, url, today: "2026-11-24", now: "2026-11-24T08:00:00Z", seenAt: "2026-11-24T08:00:00Z" };
    // 11/24 실제: 규칙 카드 혜택이 대상 132모델로 확정됐는데 경고는 '대상 가전이 비어 있음' 그대로 (경고를 대상 확정 전에 계산)
    const card = { title: "카드 결제일 할인 7%", category: "PAYMENT", valid_until: "2026-11-30", eligible_products: [], lint_warnings: ["대상 가전이 비어 있음"] };
    const v = L.verifyAndSettle({ ...ctx, payload: card, evidence: [], rules: { card_offers: [{ issuer: "SHINHAN", kind: "BILLING_DISCOUNT", rate: 0.07 }] } });
    expect(v.verified).toBe(true);
    expect(card.eligible_products).toEqual(["TV", "PC_MONITOR"]);
    expect(card.lint_warnings).toEqual([]);
    expect(card.verification).toMatchObject({ verified: true, target_basis: "기획전 상품 목록(결제 혜택)" });
    // 11/24 실제: '정수기 가전 연계 할인' 이 정수기 없는 기획전 상품으로 확정돼 게시 → 확정 뒤 규칙 검사에서 걸러야 한다
    const purifier = { title: "정수기 가전 연계 3% 할인", category: "SUBSCRIPTION", valid_until: "2026-11-30", eligible_products: ["WATER_PURIFIER"], lint_warnings: [], discount_rate_max: 3 };
    const v2 = L.verifyAndSettle({ ...ctx, payload: purifier, evidence: [], rules: {} });
    expect(purifier.lint_warnings.join()).toContain("정수기");
    expect(v2.verified).toBe(false);
    expect(purifier.verification.verified).toBe(false);
  });

  it("confirms /benefits/exhibitions/multiple-products via exhibition product list", () => {
    const url = "https://www.lge.co.kr/benefits/exhibitions/multiple-products";
    const pp = [{ url, model_code: "T873MEE111", product: "REFRIGERATOR" }];
    expect(L.confirmTargets({ category: "PROMOTION", eligibility: { products: [], conditions: [] } }, pp, url)).toMatchObject({
      status: "confirmed", basis: "기획전 상품 목록", models: ["T873MEE111"], products: ["REFRIGERATOR"],
    });
    expect(L.confirmTargets({ category: "PAYMENT", eligibility: { products: [], conditions: [] } }, pp, url)).toMatchObject({
      status: "confirmed", basis: "기획전 상품 목록(결제 혜택)", models: ["T873MEE111"], products: ["REFRIGERATOR"],
    });
  });
  it("flags a coupon-pack total stored as the max benefit (쿠폰팩 총액)", () => {
    // 11/24 실제: '총 100만원 앱전용 6종 쿠폰팩' 이 최대 혜택 100만원으로 게시됨 (한 번 구매에 받는 금액이 아님)
    const pack = { title: "엘지닷 쿠폰 혜택", eligible_products: ["ALL"], max_benefit_amount: 1_000_000, card_offers: [], bundle_rules: [],
      evidence: [{ field: "max_benefit_amount", quote: "총 100만원", ok: true }], benefit_summary: "총 100만원 앱전용 6종 쿠폰팩" };
    expect(L.lintBenefit(pack).join()).toContain("쿠폰팩 총액");
    expect(L.lintBenefit({ ...pack, title: "앱전용 쿠폰팩", benefit_summary: "", evidence: [{ field: "max_benefit_amount", quote: "총 100만원 앱전용", ok: true }] }).join()).toContain("쿠폰팩 총액");
    // 쿠폰팩이 아닌 '총' (예: 총 3만P 지급)은 그대로
    expect(L.lintBenefit({ ...pack, title: "포토리뷰", benefit_summary: "총 3만P 지급", evidence: [{ field: "max_benefit_amount", quote: "총 3만P", ok: true }] })).toEqual([]);
  });

  it("auto-approves only official, fully verified, warning-free, dated benefits", () => {
    const base = { isNew: true, next: { valid_until: "2026-12-31" }, trust: "OFFICIAL", todayStr: "2026-11-23", autoApprove: true,
      verification: { failed: [], imageOnly: false, evidence: [{ ok: true }] }, warnings: [] };
    expect(L.decide(base).decision).toBe("AUTO");
    expect(L.decide({ ...base, autoApprove: false }).decision).toBe("REVIEW");
    expect(L.decide({ ...base, warnings: ["x"] }).decision).toBe("REVIEW");
    expect(L.decide({ ...base, trust: "PRESS" }).decision).toBe("REVIEW");
    expect(L.decide({ ...base, next: { valid_until: null } }).decision).toBe("REVIEW");
    expect(L.decide({ ...base, verification: { failed: ["max_benefit_amount"], imageOnly: false, evidence: [] } }).decision).toBe("REVIEW");
  });

  it("gives the same benefit from different pages the same key", () => {
    const a = { title: "카카오톡 채널 추가 5% 웰컴 할인 쿠폰", discount_rate_max: 5 };
    const b = { title: "쿠폰 혜택 · 카카오톡 채널 추가 5% 웰컴 할인 쿠폰", discount_rate_max: 5 };
    expect(L.benefitKey(a, {})).toBe(L.benefitKey(b, {}));
    expect(L.benefitKey(a, {})).not.toBe(L.benefitKey({ ...a, discount_rate_max: 10 }, {}));
  });

  it("forces re-extraction for stale pages and skips non-benefit articles", () => {
    const page = "결제일 할인 7% 최대 100만원 2026.11.30";
    const f = L.pageFacts(page);
    const stale = { url: "https://www.lge.co.kr/benefits/x", prev_hash: "a", prev_facts: f.hash, last_extracted_at: "2026-11-01T00:00:00Z" };
    expect(L.decideLlmNeed(stale, { hash: "b", text: page }, { now: "2026-11-23T00:00:00Z" })).toMatchObject({ skip: null, forced: "weekly" });
    const missing = { url: "u", prev_hash: "a", prev_facts: f.hash, existing: [{ payload: { title: "x" } }] };
    expect(L.decideLlmNeed(missing, { hash: "b", text: page }).forced).toBe("missing_fields");
    expect(L.decideLlmNeed({ url: "https://www.lge.co.kr/story/newsroom/1" }, { hash: "h", text: "신제품 출시 2026.11.30 가격 100만원" }).skip).toBe("not_benefit_article");
    expect(L.pageFacts("모델 T873MEE111 냉장고").list).toEqual(expect.arrayContaining(["model:T873MEE111", "product:REFRIGERATOR"]));
  });
});

describe("status view re-lints old data", () => {
  it("shows rule warnings even when none were stored", () => {
    const v = L.benefitView({ title: "결합할인 안내", conditions: "가전 1개 이상과 가구 1개 이상", eligible_products: ["ALL"] },
      { card_offers: [], bundle_rules: [{ required_products: ["ALL"], discount_rate: 0.1 }] }, []);
    expect(v.warnings.some((w: string) => w.includes("가구"))).toBe(true);
  });
});

describe("normalizeEligibility (대상 제품·조건 바로잡기)", () => {
  const pp = [
    { model_code: "DUE6BGL2E", product: "DISHWASHER", coupon_amount: 100000, flags: { combo: true, gift: false } },
    { model_code: "BEI3QKBLOE", product: "COOKING", coupon_amount: 100000, flags: { combo: true, gift: true } },
    { model_code: "T873MEE111", product: "REFRIGERATOR", coupon_amount: 0, flags: { combo: false, gift: true } },
  ];
  it("re-types conditions by their wording", () => {
    expect(L.retypeCondition({ type: "MIN_PURCHASE_AMOUNT", value: "전월 실적 30만원 이상" }).type).toBe("PREV_MONTH_SPEND");
    expect(L.retypeCondition({ type: "OTHER", value: "카카오톡 채널 추가" }).type).toBe("ACTION_REQUIRED");
    expect(L.retypeCondition({ type: "COUPON_DOWNLOAD", value: "쿠폰 다운로드" }).type).toBe("COUPON_DOWNLOAD");
  });
  it("uses card prev-month spend to fix amount conditions", () => {
    const r = L.normalizeEligibility({ title: "구독 · 현대카드", card_offers: [{ prev_month_spend: 400000 }],
      eligibility: { products: [], excluded: [], conditions: [{ type: "MIN_PURCHASE_AMOUNT", value: "40만원 이상", amount: 400000, quote: "40만원 이상" }] } }, []);
    expect(r.eligibility.conditions[0].type).toBe("PREV_MONTH_SPEND");
  });
  it("re-classifies models by LGE.COM product data and syncs eligible_products", () => {
    const r = L.normalizeEligibility({ title: "번들 할인", eligible_products: ["ALL"],
      eligibility: { products: [{ product: "COOKING", series: ["오브제컬렉션 식기세척기", "인덕션"], models: ["DUE6BGL2E", "BEI3QKBLOE"], min_price: null, note: null }], excluded: [], conditions: [] } }, pp);
    expect(r.eligible_products.sort()).toEqual(["COOKING", "DISHWASHER"]);
    const dw = r.eligibility.products.find((x: any) => x.product === "DISHWASHER");
    expect(dw.models).toEqual(["DUE6BGL2E"]);
    expect(dw.series).toEqual(["오브제컬렉션 식기세척기"]);
    expect(r.normalize_fixes.join()).toContain("DUE6BGL2E");
  });
  it("sets per-product-flag benefits from product data", () => {
    const r = L.normalizeEligibility({ title: "사은품", eligible_products: ["ALL"],
      eligibility: { products: [], excluded: [], conditions: [{ type: "OTHER", value: "사은품 표시 상품" }] } }, pp);
    expect(r.eligibility.products.flatMap((x: any) => x.models).sort()).toEqual(["BEI3QKBLOE", "T873MEE111"]);
    expect(r.eligible_products.sort()).toEqual(["COOKING", "REFRIGERATOR"]);
  });
});

describe("normalizeEligibility is conservative", () => {
  it("keeps purchase-amount conditions that also mention applying", () => {
    expect(L.retypeCondition({ type: "MIN_PURCHASE_AMOUNT", value: "LGE.COM에서 50만원 이상 결제 시 신청 가능" }).type).toBe("MIN_PURCHASE_AMOUNT");
  });
  it("does not narrow a site-wide coupon to product-coupon models", () => {
    const pp = [{ model_code: "A1", product: "TV", coupon_amount: 100000, flags: {} }];
    const r = L.normalizeEligibility({ title: "카카오톡 채널 추가 5% 웰컴 할인 쿠폰", eligible_products: ["ALL"],
      eligibility: { products: [], excluded: [], conditions: [{ type: "COUPON_DOWNLOAD", value: "카카오톡 채널 추가" }] } }, pp);
    expect(r.eligible_products).toEqual(["ALL"]);
    expect(r.eligibility.products).toEqual([]);
  });
});

describe("target-product section on the page (대상 제품 안내 칸)", () => {
  const page = [
    "그램 포토리뷰 이벤트",
    "구매 기간", "11.1(일) ~ 11.30(월)",
    "대상 제품",
    "LG 그램 Pro 360 AI 2026, LG 그램 Pro AI 2026,",
    "LG 그램 AI 2026 구매 대상 5만P 증정",
    "(90U/95U/95TP)",
    "100만원 이상 제품 구매 대상 3만P 증정",
    "50만원 이상 제품 구매 대상 2만P 증정",
    "참여 방법",
    "LGE.COM에서 해당 제품 구매 후",
  ].join("\n");
  const pp = [
    { model_code: "16Z90U-KU7WK", display_name: "LG 그램 AI", product: "PC_MONITOR" },
    { model_code: "16Z95TP-GS5WK", display_name: "LG 그램 Pro 360", product: "PC_MONITOR" },
    { model_code: "27UP850N", display_name: "모니터", product: "PC_MONITOR" },
  ];
  it("reads the lines under the heading until the next heading", () => {
    const s = L.extractTargetSections(page);
    expect(s.length).toBe(1);
    expect(s[0].lines[0]).toBe("LG 그램 Pro 360 AI 2026, LG 그램 Pro AI 2026,");
    expect(s[0].lines).toContain("50만원 이상 제품 구매 대상 2만P 증정");
    expect(s[0].lines.join()).not.toContain("LGE.COM에서 해당 제품 구매 후");
  });
  it("parses model families and links real models", () => {
    const t = L.parseTargetLines(L.extractTargetSections(page)[0].lines);
    expect(t.families).toEqual(["90U", "95U", "95TP"]);
    expect(t.products).toContain("PC_MONITOR");
    expect(L.matchTargetModels(t, pp).map((x: any) => x.model_code)).toEqual(["16Z90U-KU7WK", "16Z95TP-GS5WK"]);
  });
  it("annotates the benefit on that page", () => {
    const r = L.annotateTargets([{ program_id: "p", payload: { title: "그램 포토리뷰 이벤트" } }], page);
    expect(r[0]).toMatchObject({ program_id: "p", target_heading: "대상 제품", target_families: ["90U", "95U", "95TP"] });
  });
});

describe("target section noise", () => {
  it("ignores sentences that merely start with 대상 제품", () => {
    expect(L.extractTargetSections("대상 제품\n은 현재 일시 품절입니다.").length).toBe(0); // 품절 문구만 있으면 칸 없음
    expect(L.extractTargetSections("대상 제품은 현재 일시 품절입니다.\n참여 방법").length).toBe(0);
  });
  it("drops UI lines and stops at the next heading", () => {
    const s = L.extractTargetSections("대상 제품\n하이드로타워 Max\n품절\n1,290,000원\n지급 일자\n구매 : 12.31 지급\n구매하기");
    expect(s[0].lines).toEqual(["하이드로타워 Max"]);
  });
  it("does not attach a lone section to unrelated benefits on the page", () => {
    const page = "카카오페이 결제\n카카오페이로 결제 시 할인\n" + "x".repeat(2000) + "\nTV 교체 보상\n대상 제품\nOLED evo (C5/G5)\n참여 방법";
    const r = L.annotateTargets([{ program_id: "pay", payload: { title: "카카오페이 결제" } }, { program_id: "tv", payload: { title: "TV 교체 보상" } }], page);
    expect(r.map((x: any) => x.program_id)).toEqual(["tv"]);
  });
});

describe("product cards from the page", () => {
  it("turns LGE.COM product links into product rows and skips known models", () => {
    const rows = L.parseProductCards([
      { model_code: "OLED65C5KNA", category_path: "tvs", name: "LG 올레드 evo AI 65", url: "https://www.lge.co.kr/tvs/oled65c5kna" },
      { model_code: "T873MEE111", category_path: "refrigerators", name: "디오스" },
    ], [{ model_code: "T873MEE111" }]);
    expect(rows.length).toBe(1);
    expect(rows[0]).toMatchObject({ model_code: "OLED65C5KNA", product: "TV", display_name: "LG 올레드 evo AI 65" });
  });
});

describe("models from page text (모델명 ⏎ 코드 ⏎ 판매가 ⏎ 가격)", () => {
  const text = ["LG 올레드 AI (벽걸이형)", "모델명", "OLED77B6BNA", "판매가", "5,090,000", "원", "회원할인가",
    "LG 올레드 evo AI", "BEST", "모델명", "OLED65C5ENA", "판매가", "2,890,000", "원"].join("\n");
  it("reads model code, name and price from card text", () => {
    const rows = L.parseModelsFromText(text, []);
    expect(rows.map((x: any) => x.model_code)).toEqual(["OLED77B6BNA", "OLED65C5ENA"]);
    expect(rows[0]).toMatchObject({ display_name: "LG 올레드 AI (벽걸이형)", selling_price: 5090000, product: "TV" });
    expect(rows[1].display_name).toBe("LG 올레드 evo AI");
  });
  it("skips models already known from other sources", () => {
    expect(L.parseModelsFromText(text, [{ model_code: "OLED77B6BNA" }]).map((x: any) => x.model_code)).toEqual(["OLED65C5ENA"]);
  });
});

describe("infrastructure errors are retried, not counted as page failures", () => {
  it("recognises render-service outages", () => {
    expect(L.isInfraError('{"message":"connect ECONNREFUSED 172.18.0.3:3000"}')).toBe(true);
    expect(L.isInfraError('{"message":"timeout of 180000ms exceeded","name":"AxiosError"}')).toBe(true);
    expect(L.isInfraError("HTTP undefined")).toBe(true);
    expect(L.isInfraError("HTTP 502")).toBe(true);
    expect(L.isInfraError("Protocol error: Target closed")).toBe(true);
    expect(L.isInfraError("Navigation timeout of 30000 ms exceeded")).toBe(true);
    expect(L.isInfraError("socket hang up")).toBe(true);
    expect(L.isInfraError("Request has timed out")).toBe(true);
    expect(L.isInfraError("HTTP 400")).toBe(false);
    expect(L.isInfraError("HTTP 404")).toBe(false);
    expect(L.isInfraError("LLM: invalid JSON")).toBe(false);
  });
  it("defers pages when the LLM account is out of credits (페이지 잘못이 아님)", () => {
    // 11/24 실제: OpenAI 크레딧 소진으로 22페이지가 '실패' 처리 → 5번 쌓이면 영구 포기될 뻔
    const credit = 'LLM: {"code":"credit_balance_exhausted","message":"You have no credits remaining. Add credits to continue."}';
    expect(L.llmFailureAction(credit)).toBe("defer");
    expect(L.llmFailureAction('LLM: {"error":{"code":"insufficient_quota","message":"You exceeded your current quota"}}')).toBe("defer");
    expect(L.llmFailureAction("LLM: The connection to the server was closed unexpectedly")).toBe("retry");
    expect(L.llmFailureAction("LLM: max_output_tokens (페이지가 너무 큼)")).toBe("fail");
  });
});

describe("'최대 N원' is a cap, not a guaranteed cashback", () => {
  const loca = { title: "롯데카드 LGE.COM 특별 혜택", category: "PAYMENT", eligible_products: ["ALL"],
    card_offers: [{ issuer: "LOTTE", kind: "CASHBACK", flat_amount: 500000, rate: null, min_spend: null, cap: null, channel: "LGE.COM" }],
    evidence: [{ field: "card_offers[0].flat_amount", quote: "최대 50만원" }] };
  it("turns a '최대' flat amount without a spend condition into a cap", () => {
    const r = L.fixMaxOnlyOffers(loca);
    expect(r.card_offers[0]).toMatchObject({ flat_amount: null, cap: 500000 });
    expect(r.normalize_fixes.join()).toContain("최대");
  });
  it("keeps real tiers (amount with a spend condition)", () => {
    const tier = { ...loca, card_offers: [{ ...loca.card_offers[0], flat_amount: 180000, min_spend: 200000 }],
      evidence: [{ field: "card_offers[0].flat_amount", quote: "20만원 이상 결제 시 18만" }] };
    expect(L.fixMaxOnlyOffers(tier).card_offers[0].flat_amount).toBe(180000);
  });
  it("then gets a rule warning", () => {
    const fixed = L.fixMaxOnlyOffers(loca);
    expect(L.lintBenefit({ ...fixed, bundle_rules: [] }).join()).toContain("할인 값 없음");
  });
});

describe("'최대' fix keeps the cap through the evidence check", () => {
  it("moves the evidence with the value", () => {
    const raw = { title: "롯데카드", category: "PAYMENT", eligible_products: ["ALL"], channels: ["LGE.COM"], valid_until: "2026-11-30",
      card_offers: [{ issuer: "LOTTE", kind: "CASHBACK", flat_amount: 500000, rate: null, min_spend: null, cap: null }],
      evidence: [{ field: "card_offers[0].flat_amount", quote: "최대 50만원", source: "text" }] };
    const item = L.buildItem({ benefit: raw, idx: 0, url: "https://www.lge.co.kr/benefits/affiliate-channel", pageText: "Trip to 로카 최대 50만원 캐시백",
      trust: "OFFICIAL", existing: [], blacklist: [], nowIso: "2026-11-23T00:00:00Z", autoApprove: true });
    expect(item.rules.card_offers[0]).toMatchObject({ flat_amount: null, cap: 500000 });
    expect(item.decision).toBe("REVIEW"); // 할인 값 없음 경고 → 자동 승인 안 됨
  });
});

describe("generalised mis-collection rules (오수집 유형)", () => {
  it("flags promo-card-only benefits (홍보 문구만) and keeps them out of calculations", () => {
    const teaser = { title: "현대카드 LGE.COM 특별 혜택", benefit_summary: "최대 30만원 캐시백 혜택 확인해보세요", conditions: "",
      category: "PAYMENT", eligible_products: ["ALL"], card_offers: [{ issuer: "HYUNDAI", kind: "CASHBACK", cap: 300000 }], bundle_rules: [],
      eligibility: { products: [], excluded: [], conditions: [] } };
    expect(L.isTeaserOnly(teaser)).toBe(true);
    expect(L.lintBenefit(teaser).join()).toContain("홍보 문구");
    const detailed = { ...teaser, benefit_summary: "20만원 이상 결제 시 18만원 캐시백", card_offers: [{ issuer: "HYUNDAI", kind: "CASHBACK", flat_amount: 180000, min_spend: 200000 }] };
    expect(L.isTeaserOnly(detailed)).toBe(false);
  });
  it("warns when several tier values were collapsed into one offer", () => {
    const b = { title: "KB 캐시백", eligible_products: ["ALL"], bundle_rules: [],
      card_offers: [{ issuer: "KB", kind: "CASHBACK", flat_amount: 540000, min_spend: 12000000 }],
      evidence: [{ field: "card_offers[0].flat_amount", quote: "18/32/54만원 캐시백" }] };
    expect(L.lintBenefit(b).join()).toContain("단계");
  });
  it("warns when a '최대' rate was stored as a fixed rate without a condition", () => {
    const b = { title: "카드 할인", eligible_products: ["ALL"], bundle_rules: [],
      card_offers: [{ issuer: "KB", kind: "BILLING_DISCOUNT", rate: 0.1, min_spend: null }],
      evidence: [{ field: "card_offers[0].rate", quote: "최대 10% 청구할인" }] };
    expect(L.lintBenefit(b).join()).toContain("최대");
  });
  it("finds in-site detail links to collect for promo-only benefits", () => {
    const links = L.detailLinksFor([{ payload: { title: "현대카드 특별 혜택", benefit_summary: "확인해보세요", landing_url: "https://www.lge.co.kr/benefits/exhibitions/detail-PE01111001" }, program_id: "h" },
      { payload: { title: "롯데", benefit_summary: "확인해보세요", landing_url: "https://www.lottecard.co.kr/x" }, program_id: "l" }], "https://www.lge.co.kr/benefits/affiliate-channel");
    expect(links).toEqual(["https://www.lge.co.kr/benefits/exhibitions/detail-PE01111001"]);
  });
});

describe("confidence for fully automatic registration", () => {
  const ok = [{ field: "max_benefit_amount", ok: true }];
  it("high: official, all evidence ok, no warnings, dated, products from the page/LLM", () => {
    const c = L.assessConfidence({ payload: { eligible_products: ["TV"], valid_until: "2026-11-30" }, evidence: ok, trust: "OFFICIAL", warnings: [] });
    expect(c.level).toBe("high");
  });
  it("medium: products estimated by rule or no end date", () => {
    expect(L.assessConfidence({ payload: { eligible_products: ["TV"], eligible_products_source: "rule", valid_until: "2026-11-30" }, evidence: ok, trust: "OFFICIAL", warnings: [] }).level).toBe("medium");
    expect(L.assessConfidence({ payload: { eligible_products: ["ALL"], valid_until: null }, evidence: ok, trust: "OFFICIAL", warnings: [] }).level).toBe("medium");
    expect(L.assessConfidence({ payload: { eligible_products: [] , valid_until: "2026-11-30" }, evidence: ok, trust: "OFFICIAL", warnings: ["대상 가전이 비어 있음"] }).level).toBe("medium");
  });
  it("low: mis-collection signals, failed evidence, unofficial source", () => {
    const base = { payload: { eligible_products: ["ALL"], valid_until: "2026-11-30" }, evidence: ok, trust: "OFFICIAL" };
    expect(L.assessConfidence({ ...base, warnings: ["카드 혜택 1: 할인 값 없음"] }).level).toBe("low");
    expect(L.assessConfidence({ ...base, warnings: ["홍보 문구만 있고 조건이 없음 (상세 조건 페이지 확인 필요, 금액 계산에서 제외)"] }).level).toBe("low");
    expect(L.assessConfidence({ ...base, warnings: [], evidence: [{ field: "card_offers[0].min_spend", ok: false }] }).level).toBe("low");
    // 조건이 아닌 값(최대 혜택액 등)의 근거 실패는 그 값만 지워졌으므로 medium
    expect(L.assessConfidence({ ...base, warnings: [], evidence: [{ field: "max_benefit_amount", ok: false }] }).level).toBe("medium");
    expect(L.assessConfidence({ ...base, warnings: [], trust: "PRESS" }).level).toBe("low");
  });
  it("auto-publishes every level when auto_approve is 'all' (fully automatic)", () => {
    const v = { failed: ["max_benefit_amount"], imageOnly: false, evidence: [{ ok: false }] };
    const d = L.decide({ isNew: true, next: { valid_until: "2026-12-31" }, trust: "OFFICIAL", todayStr: "2026-11-23", autoApprove: "all", verification: v, warnings: ["카드 혜택 1: 할인 값 없음"] });
    expect(d.decision).toBe("AUTO");
    expect(d.reason).toContain("low");
  });
});

describe("model prices are filled from page text when cards lack them", () => {
  it("enriches card rows with the text price", () => {
    const rows = L.fillPricesFromText([{ model_code: "OLED65C5ENA", selling_price: null, display_name: "LG 올레드" }],
      ["LG 올레드 evo AI", "모델명", "OLED65C5ENA", "판매가", "2,890,000", "원"].join("\n"));
    expect(rows[0].selling_price).toBe(2890000);
  });
});

describe("strict verification (검증된 것만 노출)", () => {
  const url = "https://www.lge.co.kr/benefits/exhibitions/detail-PE1";
  const pp = [{ url, model_code: "16Z90U-KU7WK", product: "PC_MONITOR" }, { url, model_code: "27UP850N", product: "PC_MONITOR" }];
  // 11/26 부터 '혜택 값' 필수 — 근거(okEv)가 가리키는 값을 payload 에도 둔다
  const base = { title: "그램 포토리뷰", eligible_products: ["PC_MONITOR"], valid_until: "2099-12-31", lint_warnings: [], max_benefit_amount: 50000 };
  const okEv = [{ field: "max_benefit_amount", ok: true }];

  it("confirms targets from the page's target section matched to page products", () => {
    const t = L.confirmTargets({ ...base, target_text: ["LG 그램 (90U)"], target_families: ["90U"] }, pp, url);
    expect(t).toMatchObject({ status: "confirmed", basis: "안내 칸 + 상품 목록" });
    expect(t.models).toEqual(["16Z90U-KU7WK"]);
  });
  it("confirms extracted models only when they exist on the page", () => {
    const yes = L.confirmTargets({ ...base, eligibility: { products: [{ product: "PC_MONITOR", models: ["27UP850N"] }], conditions: [] } }, pp, url);
    expect(yes.status).toBe("confirmed");
    const no = L.confirmTargets({ ...base, eligibility: { products: [{ product: "PC_MONITOR", models: ["XX999"] }], conditions: [] } }, [], "https://www.lge.co.kr/benefits/card-discount");
    expect(no.status).toBe("unconfirmed");
  });
  it("uses the exhibition product list for exhibition benefits", () => {
    expect(L.confirmTargets(base, pp, url)).toMatchObject({ status: "confirmed", basis: "기획전 상품 목록" });
  });
  it("does not confirm keyword guesses or 'no restriction' for payment benefits", () => {
    const card = { title: "KB 카드 할인", category: "PAYMENT", eligible_products: ["ALL"], eligible_products_source: "rule", valid_until: "2099-12-31" };
    expect(L.confirmTargets(card, [], "https://www.lge.co.kr/benefits/card-discount").status).toBe("unconfirmed");
    const explicit = { ...card, eligibility: { products: [], conditions: [{ type: "OTHER", value: "LGE.COM 전 제품 대상", quote: "전 제품 대상", quote_ok: true }] } };
    expect(L.confirmTargets(explicit, [], "https://www.lge.co.kr/benefits/card-discount")).toMatchObject({ status: "confirmed", basis: "원문 '전 제품' 문구" });
  });
  it("confirms ALL when the target section's own line says '전 모델 대상' (12/02 PE00983007·PE00482011)", () => {
    // 페이지에 상품 목록이 없어도 안내 칸 첫 줄이 '전 모델 대상' 이면 원문 근거가 있다
    const sub = { title: "구독 · 재구독 시 월 구독료 최대 5% 할인", category: "SUBSCRIPTION", valid_until: null,
      target_heading: "행사 모델", target_text: ["LGE.COM에서 구독 가능한 전 모델 대상", "혜택 지급일 : 배송 완료 후 익월 말 지급"], target_products: [], target_models: [] };
    const url2 = "https://www.lge.co.kr/benefits/exhibitions/detail-PE00983007";
    expect(L.confirmTargets(sub, [], url2)).toMatchObject({ status: "confirmed", basis: "안내 칸 '전 모델' 문구", products: ["ALL"] });
    // 안내 칸의 뒷줄(유의사항 등)에 있는 '전 제품' 은 대상 근거로 쓰지 않는다
    const later = { ...sub, target_text: ["혜택 지급일 : 배송 완료 후 익월 말 지급", "전 제품 무료 배송"] };
    expect(L.confirmTargets(later, [], url2).status).toBe("unconfirmed");
  });
  it("does not read a partner's '전상품' as all LG products (제휴사 혜택)", () => {
    // 11/24 실제: 꾸까 '전상품 10%할인' 이 LG 전 제품 대상으로 게시됨
    const perk = { title: "꾸까 제휴 혜택", category: "PROMOTION", acquisition_type: "EXTERNAL_PARTNER", valid_until: "2026-12-31",
      eligibility: { products: [], conditions: [{ type: "OTHER", value: "전상품 10% 할인 혜택", quote: "전상품 10%할인 혜택", quote_ok: true }] } };
    expect(L.confirmTargets(perk, [], "https://www.lge.co.kr/benefits/affiliate-channel").status).toBe("unconfirmed");
    expect(L.confirmTargets({ ...perk, acquisition_type: "DIRECT_ONLINE" }, [], "https://www.lge.co.kr/benefits/card-discount").status).toBe("confirmed");
  });
  it("verifies only when every check passes", () => {
    const good = { payload: { ...base, target_text: ["LG 그램 (90U)"], target_families: ["90U"] }, evidence: okEv, trust: "OFFICIAL", pageProducts: pp, url, today: "2026-11-23" };
    expect(L.verifyBenefit(good).verified).toBe(true);
    const fails = (patch: any) => L.verifyBenefit({ ...good, ...patch }).checks.filter((c: any) => !c.ok).map((c: any) => c.name);
    expect(fails({ evidence: [{ field: "max_benefit_amount", ok: false }] })).toContain("숫자 근거");
    expect(fails({ payload: { ...good.payload, valid_until: null } })).toContain("기간");
    expect(fails({ payload: { ...good.payload, lint_warnings: ["카드 혜택 1: 할인 값 없음"] } })).toContain("규칙 검사");
    expect(fails({ trust: "PRESS" })).toContain("공식 출처");
    expect(fails({ payload: { ...good.payload, eligibility: { products: [], conditions: [{ value: "x", quote: "x", quote_ok: false }] } } })).toContain("받는 조건 원문");
    expect(fails({ pageProducts: [], payload: { ...base } , url: "https://www.lge.co.kr/benefits/card-discount" })).toContain("대상 제품");
  });
  it("withdraws a benefit whose quotes are no longer on the current page (원문 일치)", () => {
    const qEv = [{ field: "max_benefit_amount", ok: true, quote: "최대 5만 포인트" }];
    const good = { payload: { ...base, target_text: ["LG 그램 (90U)"], target_families: ["90U"] }, evidence: qEv, trust: "OFFICIAL", pageProducts: pp, url, today: "2026-11-23" };
    const pageWith = "포토리뷰 작성 시 최대 5만  포인트 지급";
    const check = (pageText: any, ev: any = qEv) => L.verifyBenefit({ ...good, evidence: ev, pageText }).checks.find((c: any) => c.name === "원문 일치");
    expect(check(undefined)).toBeUndefined(); // 페이지를 다시 읽지 않은 판정(새로 뽑은 혜택)은 이 항목 없음
    expect(check(pageWith).ok).toBe(true);
    expect(check("금액이 바뀐 새 페이지").ok).toBe(false);
    expect(L.verifyBenefit({ ...good, pageText: "금액이 바뀐 새 페이지" }).verified).toBe(false);
    expect(check(pageWith, []).ok).toBe(false); // 근거 인용이 하나도 없으면 확인할 수 없음
  });
});

describe("never fill targets by guessing (추측 금지)", () => {
  it("replaces the target with the confirmed one when verified", () => {
    const p = L.applyVerifiedTargets({ title: "x", eligible_products: ["WASHER"], eligible_products_source: "rule", eligible_products_note: "규칙 추정" },
      { verified: true, target_basis: "기획전 상품 목록", target_products: ["TV", "OTHER"], target_models: ["OLED65C5ENA"] });
    expect(p).toMatchObject({ eligible_products: ["TV"], eligible_products_source: "verified" });
    expect(p.eligible_products_note).toContain("기획전 상품 목록");
  });
  it("removes rule guesses when not verified", () => {
    const p = L.applyVerifiedTargets({ title: "x", eligible_products: ["WASHER"], eligible_products_source: "rule", eligible_products_note: "규칙 추정" },
      { verified: false });
    expect(p.eligible_products).toBeUndefined();
    expect(p.eligible_products_source).toBeUndefined();
  });
  it("keeps LLM-extracted values for unverified items (still not shown to customers)", () => {
    const p = L.applyVerifiedTargets({ title: "x", eligible_products: ["TV"] }, { verified: false });
    expect(p.eligible_products).toEqual(["TV"]);
  });
});

describe("empty target warning is judged by the target check only", () => {
  it("passes the rule check when the only warning is the empty target and the target is confirmed by the page", () => {
    const url = "https://www.lge.co.kr/benefits/exhibitions/detail-PE1";
    const v = L.verifyBenefit({ payload: { title: "앱전용 쿠폰", valid_until: "2099-12-31", lint_warnings: ["대상 가전이 비어 있음"], max_benefit_amount: 10000 },
      evidence: [], trust: "OFFICIAL", pageProducts: [{ url, model_code: "A1", product: "TV" }], url });
    expect(v.checks.find((c: any) => c.name === "규칙 검사").ok).toBe(true);
    expect(v.verified).toBe(true);
  });
});

describe("selfVerify (검증 대기 자체 2차 검증)", () => {
  const mkCheck = (failMap: Record<string, string | null>) => [
    ...["공식 출처", "숫자 근거", "규칙 검사", "기간", "대상 제품", "받는 조건 원문", "세부 조건", "혜택 값", "제목 근거", "원문 일치"]
      .map((name) => ({ name, ok: !(name in failMap), detail: failMap[name] ?? null })),
    ...("중복" in failMap ? [{ name: "중복", ok: false, detail: failMap["중복"] ?? null }] : []),
  ];

  it("expires past dates, stale always-on items after refetch, and persistent source mismatches", () => {
    expect(L.selfVerify({
      payload: { title: "지난 이벤트", valid_until: "2026-11-30", verification: { checks: mkCheck({ "기간": "종료일 지남" }) } },
      today: "2026-12-02",
    }).action).toBe("EXPIRE");

    expect(L.selfVerify({
      payload: { title: "상시 카드 할인", valid_until: null, verification: { seen_at: "2026-11-29T00:00:00Z", checks: mkCheck({ "기간": "종료일 없음" }) } },
      lastFetchedAt: "2026-12-02T01:00:00Z",
      today: "2026-12-02",
    }).action).toBe("EXPIRE");

    expect(L.selfVerify({
      payload: { title: "원문 불일치", valid_until: "2026-12-31", verification: { checks: mkCheck({ "원문 일치": "근거 인용 없음" }) } },
      createdAt: "2026-12-01T00:00:00Z",
      lastFetchedAt: "2026-12-01T08:00:00Z",
      today: "2026-12-02",
    }).action).toBe("EXPIRE");
  });

  it("rejects duplicates, ungrounded titles, valueless entries, junk warnings, and external partner non-appliance offers", () => {
    expect(L.selfVerify({ payload: { title: "중복", verification: { checks: mkCheck({ "중복": "대체" }) } } }).action).toBe("REJECT");
    expect(L.selfVerify({ payload: { title: "제목 환각", verification: { checks: mkCheck({ "제목 근거": "신한카드 없음" }) } } }).action).toBe("REJECT");
    expect(L.selfVerify({ payload: { title: "값 없음", verification: { checks: mkCheck({ "혜택 값": "없음" }) } } }).action).toBe("REJECT");
    for (const w of ["최대 혜택이 쿠폰팩 총액('총 100만원')", "혜택이 아닌 안내 문구 (할인 값 없음)", "홍보 문구만 있고 조건이 없음"]) {
      expect(L.selfVerify({ payload: { title: "제외", lint_warnings: [w], verification: { checks: mkCheck({ "규칙 검사": w }) } } }).action).toBe("REJECT");
    }
    expect(L.selfVerify({
      payload: { title: "통인익스프레스 제휴 혜택", acquisition_type: "EXTERNAL_PARTNER", verification: { checks: mkCheck({ "대상 제품": "미확인" }) } },
      url: "https://www.lge.co.kr/benefits/affiliate-channel",
      pageProducts: [],
    }).action).toBe("REJECT");
    expect(L.selfVerify({
      payload: { title: "LGE.COM+제휴(제주패스): 렌터카 전 차종 10% 즉시 할인", acquisition_type: "AUTH_GATED", verification: { checks: mkCheck({ "대상 제품": "미확인" }) } },
      url: "https://www.lge.co.kr/story/insight/detail/IN10007001",
      pageProducts: [],
    }).action).toBe("REJECT");
    for (const badTitle of ["혜택 01", "LGE.COM", "LGE.COM · (카드 정보/할인조건 미기재)"]) {
      expect(L.selfVerify({
        payload: { title: badTitle, acquisition_type: "DIRECT_ONLINE", verification: { checks: mkCheck({ "대상 제품": "미확인" }) } },
        url: "https://bestshop.lge.co.kr/event/detail/EV1",
        pageProducts: [],
      }).action).toBe("REJECT");
    }
    for (const accTitle of ["LGE.COM · (카드/쿠폰 공통) 12월 소모품 할인 혜택", "구모델 정품 케이스", "서비스센터 · A9/A9S/A7 배터리 반납"]) {
      expect(L.selfVerify({
        payload: { title: accTitle, acquisition_type: "DIRECT_ONLINE", verification: { checks: mkCheck({ "대상 제품": "미확인" }) } },
        url: "https://www.lge.co.kr/benefits/exhibitions/detail-PE1",
        pageProducts: [],
      }).action).toBe("REJECT");
    }
  });

  it("approves soft-only issues with explicit cautions and inferred official targets", () => {
    const rCard = L.selfVerify({
      payload: {
        title: "현대카드M 20만원 이상 결제 시 18만원 캐시백 혜택",
        valid_until: "2026-12-31",
        detail_missing: ["세부 조건이 외부 안내로 넘어감: 현대카드 홈페이지 참고"],
        verification: { checks: mkCheck({ "세부 조건": "외부 안내" }) },
      },
      trust: "OFFICIAL",
      today: "2026-12-02",
    });
    expect(rCard.action).toBe("APPROVE");
    expect(rCard.self_verified).toBe(true);
    expect(rCard.cautions[0]).toContain("확인 필요");

    const rTarget = L.selfVerify({
      payload: {
        title: "스탠드정수기 15% 할인혜택",
        acquisition_type: "OFFLINE_VISIT",
        valid_until: "2026-12-31",
        verification: { checks: mkCheck({ "대상 제품": "미확인" }) },
      },
      trust: "OFFICIAL",
      url: "https://bestshop.lge.co.kr/event/detail/EV11076007",
      pageProducts: [],
      today: "2026-12-02",
    });
    expect(rTarget.action).toBe("APPROVE");
    // 12/02: 대상은 원문(혜택 주변 품목 문구)으로만 확정. 자체검증은 제목 단어로 채우지 않는다
    expect(rTarget.target_products).toBeNull();
    expect(rTarget.cautions.join()).toContain("대상 모델");

    const rAll = L.selfVerify({
      payload: {
        title: "재구독 · 재구독 할인",
        acquisition_type: "DIRECT_ONLINE",
        valid_until: "2026-12-31",
        verification: { checks: mkCheck({ "대상 제품": "미확인" }) },
      },
      trust: "OFFICIAL",
      url: "https://www.lge.co.kr/care-solutions/rentalService-benefits",
      pageProducts: [],
      today: "2026-12-02",
    });
    expect(rAll.action).toBe("APPROVE");
    expect(rAll.target_products).toBeNull(); // 12/02: '전 제품'으로 채우지 않음 (대상미확정)

    const rCond = L.selfVerify({
      payload: {
        title: "포토리뷰 최대 1만P",
        valid_until: "2026-12-31",
        eligibility: { conditions: [{ type: "ACTION_REQUIRED", value: "해당 제품 구매 후 포토리뷰 작성", quote_ok: false }] },
        verification: { checks: mkCheck({ "받는 조건 원문": "구매 후 작성" }) },
      },
      trust: "OFFICIAL",
      today: "2026-12-02",
    });
    expect(rCond.action).toBe("APPROVE");
    expect(rCond.cautions.join()).toContain("원문 유의사항");
  });

  it("keeps pending when number grounding fails, rule mismatches exist, or unquoted condition introduces unverified amount", () => {
    expect(L.selfVerify({
      payload: { title: "숫자 미확인", valid_until: "2026-12-31", verification: { checks: mkCheck({ "숫자 근거": "fail" }) } },
      trust: "OFFICIAL",
      today: "2026-12-02",
    }).action).toBe("KEEP_PENDING");

    expect(L.selfVerify({
      payload: { title: "냉장고 할인", lint_warnings: ["'냉장고' 언급, 대상 가전에 냉장고 없음"], valid_until: "2026-12-31", verification: { checks: mkCheck({ "규칙 검사": "mismatch" }) } },
      trust: "OFFICIAL",
      today: "2026-12-02",
    }).action).toBe("KEEP_PENDING");

    expect(L.selfVerify({
      payload: {
        title: "카드 7% 할인",
        valid_until: "2026-12-31",
        eligibility: { conditions: [{ type: "MIN_PURCHASE_AMOUNT", value: "300만원 이상 결제 시", quote_ok: false }] },
        verification: { checks: mkCheck({ "받는 조건 원문": "300만원 이상 결제 시" }) },
      },
      evidence: [],
      trust: "OFFICIAL",
      today: "2026-12-02",
    }).action).toBe("KEEP_PENDING");
  });

  it("rejects broken structural lint, external non-LG hosts, and persistent hard-gate failures, and normalizes 스탠드정수기", () => {
    for (const badLint of [
      "결제 혜택인데 카드 혜택 항목 없음",
      "카드 혜택 1: 할인 값 없음",
      "다품목 규칙 1: 할인 값 없음",
      "다품목 규칙 1: 개수·금액·필수 품목 조건 없음",
      "대상 가전이 비어 있음",
    ]) {
      const r = L.selfVerify({
        payload: { title: "불완전 추출", valid_until: "2026-12-31", lint_warnings: [badLint], verification: { checks: mkCheck({ "규칙 검사": badLint }) } },
        trust: "OFFICIAL",
        today: "2026-12-02",
      });
      expect(r.action).toBe("REJECT");
    }

    const rExt = L.selfVerify({
      payload: {
        title: "LG전자 가전 구독 결합 Npay 혜택",
        acquisition_type: "POST_PURCHASE_CLAIM",
        verification: { checks: mkCheck({ "대상 제품": "미확인" }) },
      },
      trust: "OFFICIAL",
      url: "https://www.uplusumobile.com/product/subscribe/lge",
      pageProducts: [],
      today: "2026-12-02",
    });
    expect(rExt.action).toBe("REJECT");

    // Persistent hard-gate failures after refetch (>6h) or age (>24h) -> REJECT
    expect(L.selfVerify({
      payload: { title: "장기 숫자 미검증", valid_until: "2026-12-31", verification: { checks: mkCheck({ "숫자 근거": "fail" }) } },
      trust: "OFFICIAL",
      createdAt: "2026-12-01T00:00:00Z",
      lastFetchedAt: "2026-12-01T07:00:00Z",
      now: "2026-12-01T08:00:00Z",
      today: "2026-12-01",
    }).action).toBe("REJECT");

    expect(L.selfVerify({
      payload: {
        title: "장기 인용 미확인 수치",
        valid_until: "2026-12-31",
        eligibility: { conditions: [{ type: "MIN_PURCHASE_AMOUNT", value: "300만원 이상 결제 시", quote_ok: false }] },
        verification: { checks: mkCheck({ "받는 조건 원문": "300만원 이상 결제 시" }) },
      },
      evidence: [],
      trust: "OFFICIAL",
      createdAt: "2026-12-01T00:00:00Z",
      now: "2026-12-02T01:00:00Z",
      today: "2026-12-02",
    }).action).toBe("REJECT");

    expect(L.normalizeProduct("스탠드정수기")).toBe("WATER_PURIFIER");
  });
});

describe("PE00714002 spotlights, organic target scoping, and canonical dedupe keys", () => {
  it("parses inline '제품 모델명 : ...' including hidden tabs with product category", () => {
    const txt = [
      "가장 잘 아니까, MD가 직접 선택한 이달의 가전",
      "LG QNED AI",
      "새롭게 살아나는 컬러",
      "거실 벽면에 걸려 있는 대형 TV 화면 사진.",
      "제품 모델명 : 86QNED70AEA",
      "[숨은 탭: 스타일러]",
      "LG 스타일러 오브제컬렉션 (NEW)",
      "#강력한 스팀 살균",
      "거실 소파 옆 벽면에 슬림하게 세워져 있는 화이트 전면 도어 디자인의 의류관리기 제품 사진.",
      "제품 모델명 : SC5MSR82A",
    ].join("\n");
    const models = L.parseModelsFromText(txt, []);
    expect(models.map((m: any) => m.model_code)).toEqual(["86QNED70AEA", "SC5MSR82A"]);
    expect(models[0]).toMatchObject({ display_name: "LG QNED AI", product: "TV" });
    expect(models[1]).toMatchObject({ display_name: "LG 스타일러 오브제컬렉션 (NEW)", product: "STYLER" });
  });

  it("extracts 이달의 가전 spotlight section for nearby non-payment benefit, not site-wide card benefit", () => {
    const page = [
      "가장 잘 아니까, MD가 직접 선택한 이달의 가전",
      "LG QNED AI",
      "제품 모델명 : 86QNED70AEA",
      "이달의 가전 특별 추가 혜택",
      "구매 혜택",
      "결제일 할인 7%",
    ].join("\n");
    const sections = L.extractTargetSections(page);
    expect(sections.length).toBe(1);
    const ann = L.annotateTargets([
      { program_id: "spot", payload: { title: "이달의 가전 특별 추가 혜택", category: "PROMOTION" } },
      { program_id: "card", payload: { title: "결제일 할인 7%", category: "PAYMENT", card_offers: [{ issuer: "SHINHAN", kind: "BILLING_DISCOUNT", rate: 0.07 }] } },
    ], page);
    expect(ann.map((x: any) => x.program_id)).toEqual(["spot"]);
    expect(ann[0].target_models).toContain("86QNED70AEA");
  });

  it("organically narrows multi-category exhibition models by mentioned appliance for non-payment benefits", () => {
    const url = "https://www.lge.co.kr/benefits/exhibitions/detail-PE00714002";
    const pp = [
      { url, model_code: "86QNED70AEA", product: "TV" },
      { url, model_code: "S834MEE111", product: "REFRIGERATOR" },
      { url, model_code: "SC5MSR82A", product: "STYLER" },
    ];
    const stylerPromo = { title: "스타일러 구매 시 멤버십 5만P 증정", category: "PROMOTION", eligible_products: ["STYLER"] };
    const tStyler = L.confirmTargets(stylerPromo, pp, url);
    expect(tStyler).toMatchObject({ status: "confirmed", basis: "기획전 해당 품목 상품 목록", models: ["SC5MSR82A"], products: ["STYLER"] });

    const siteCoupon = { title: "쿠폰 · 카카오톡 채널 추가 시 5% 웰컴 할인 쿠폰", category: "PROMOTION" };
    expect(L.confirmTargets(siteCoupon, pp, url)).toMatchObject({ status: "confirmed", basis: "기획전 상품 목록", models: ["86QNED70AEA", "S834MEE111", "SC5MSR82A"] });

    const cardPay = { title: "결제일 할인 7%", category: "PAYMENT", card_offers: [{ issuer: "SHINHAN", kind: "BILLING_DISCOUNT", rate: 0.07 }] };
    expect(L.confirmTargets(cardPay, pp, url)).toMatchObject({ status: "confirmed", basis: "기획전 상품 목록(결제 혜택)", models: ["86QNED70AEA", "S834MEE111", "SC5MSR82A"] });
  });

  // 12/03 다품목 혜택관: 상품 탭이 TV 부터 보여서 LLM 이 쿠폰·캐시백 9건 모두에 TV 를 넣었고, 혜택관 426개 중 TV 59개만 대상이 됐다.
  //  원문은 '모든 혜택은 본 기획전 페이지에 노출된 행사 모델에 한하여 적용' — 혜택 자체 문구에 없는 품목으로는 좁히지 않는다
  it("does not narrow exhibition targets by an LLM product that the benefit's own text never mentions", () => {
    const url = "https://www.lge.co.kr/benefits/exhibitions/multiple-products";
    const pp = [
      { url, model_code: "OLED65C6ENA", product: "TV" },
      { url, model_code: "F904ND79E", product: "REFRIGERATOR" },
      { url, model_code: "FX25WSQR", product: "WASHER" },
    ];
    const all = ["OLED65C6ENA", "F904ND79E", "FX25WSQR"];
    const wedding = { title: "LGE.COM · 웨딩 인증 추가 할인 쿠폰", category: "PROMOTION", eligible_products: ["TV"], discount_rate_max: 4, max_benefit_amount: 300000 };
    const ev = [{ field: "max_benefit_amount", ok: true, quote: "쿠폰 최대 할인금액은 30만원" }, { field: "discount_rate_max", ok: true, quote: "4% 할인율" }];
    expect(L.confirmTargets(wedding, pp, url, { evidence: ev })).toMatchObject({ status: "confirmed", basis: "기획전 상품 목록", models: all });
    // 혜택 자체의 확인된 인용에 그 품목이 있으면 좁힌다
    const evTv = [...ev, { field: "eligible_products", ok: true, quote: "TV 구매 고객 대상 추가 할인" }];
    expect(L.confirmTargets(wedding, pp, url, { evidence: evTv })).toMatchObject({ basis: "기획전 해당 품목 상품 목록", models: ["OLED65C6ENA"], products: ["TV"] });
    // 확인 안 된 인용(ok: false)의 품목은 근거가 아니다
    const evBad = [...ev, { field: "eligible_products", ok: false, quote: "TV 구매 고객 대상 추가 할인" }];
    expect(L.confirmTargets(wedding, pp, url, { evidence: evBad })).toMatchObject({ basis: "기획전 상품 목록", models: all });
  });

  it("canonicalizes benefitKey for billing 7%, 12-month interest-free, and KakaoTalk 5% welcome coupon variants", () => {
    expect(L.benefitKey({ title: "카드 결제일 할인 7%" }, {})).toBe(L.benefitKey({ title: "결제일 할인 7%" }, {}));
    expect(L.benefitKey({ title: "구독/결제 · 최대 무이자 할부 12개월" }, {})).toBe(
      L.benefitKey({ title: "(숨은 탭) LGE.COM 단독 결제 혜택 - 최대 무이자 할부 12개월" }, {})
    );
    expect(L.benefitKey({ title: "쿠폰 · 카카오톡 채널 추가 시 5% 웰컴 할인 쿠폰" }, {})).toBe(
      L.benefitKey({ title: "LGE.COM 카카오톡 채널 추가 5% 웰컴 할인 쿠폰" }, {})
    );
  });
});

describe("generalized card-discount and subscription card verification", () => {
  it("grounds prev_month_spend from sibling min_spend quote only when numeric values match and quote is on page", () => {
    const page = "전월 실적 30만 원 이상 이용 시 월 13,000원 할인";
    const sameVal = {
      card_offers: [{ issuer: "SHINHAN", kind: "SUBSCRIPTION_MONTHLY", flat_amount: 13000, min_spend: 300000, prev_month_spend: 300000 }],
      evidence: [
        { field: "card_offers[0].flat_amount", quote: "13,000원", source: "text" },
        { field: "card_offers[0].min_spend", quote: "30만 원 이상", source: "text" },
      ],
    };
    expect(L.verifyEvidence(sameVal, page).failed).toEqual([]);

    const diffVal = {
      card_offers: [{ issuer: "SHINHAN", kind: "SUBSCRIPTION_MONTHLY", flat_amount: 13000, min_spend: 300000, prev_month_spend: 500000 }],
      evidence: sameVal.evidence,
    };
    expect(L.verifyEvidence(diffVal, page).failed).toContain("card_offers[0].prev_month_spend");
  });

  it("passes 숫자 근거 check in verifyBenefit when prev_month_spend no_quote has identical grounded min_spend", () => {
    const ev = [
      { field: "card_offers[0].flat_amount", value: 13000, quote: "13,000원", ok: true, why: "ok" },
      { field: "card_offers[0].min_spend", value: 300000, quote: "30만 원 이상", ok: true, why: "ok" },
      { field: "card_offers[0].prev_month_spend", value: 300000, quote: null, ok: false, why: "no_quote" },
    ];
    const v = L.verifyBenefit({
      payload: { title: "구독 · LG전자 신한카드", category: "SUBSCRIPTION", valid_until: "2026-12-31", lint_warnings: [] },
      evidence: ev,
      trust: "OFFICIAL",
      pageProducts: [],
      url: "https://www.lge.co.kr/benefits/card-discount",
      today: "2026-12-02",
    });
    expect(v.checks.find((c: any) => c.name === "숫자 근거").ok).toBe(true);
  });

  it("approves LG card offers on official /benefits/card-discount pages instead of rejecting as EXTERNAL_PARTNER", () => {
    const checks = ["공식 출처", "숫자 근거", "규칙 검사", "기간", "받는 조건 원문", "세부 조건", "혜택 값", "제목 근거", "원문 일치"]
      .map((name) => ({ name, ok: true, detail: null }))
      .concat([{ name: "대상 제품", ok: false, detail: "미확인" }]);
    const res = L.selfVerify({
      payload: {
        title: "LGE.COM × 현대카드M 최대 30만원 캐시백",
        acquisition_type: "EXTERNAL_PARTNER",
        valid_until: "2026-12-31",
        verification: { checks },
      },
      trust: "OFFICIAL",
      url: "https://www.lge.co.kr/benefits/card-discount/lgeshinhancard",
      pageProducts: [],
      today: "2026-12-02",
    });
    expect(res.action).toBe("APPROVE");
    expect(res.target_products).toBeNull(); // 12/02: 대상 미확인이면 채우지 않음 (대상미확정)
  });
});

describe("QA optimization: page period extraction, category isolation, and title sanitization", () => {
  it("extracts page-level periods across single-line, two-line, and top-banner formats", () => {
    expect(L.extractPagePeriod("이벤트 안내\n행사기간 : 2026.12.01 ~ 2026.12.31\n결제일 할인 7%")).toEqual({
      from: "2026-12-01",
      until: "2026-12-31",
      quote: "행사기간 : 2026.12.01 ~ 2026.12.31",
    });
    expect(L.extractPagePeriod("이벤트 안내\n행사기간\n2026.12.01 - 12.31\n상세")).toEqual({
      from: "2026-12-01",
      until: "2026-12-31",
      quote: "2026.12.01 - 12.31",
    });
    expect(L.extractPagePeriod("MD'S CHOICE\n2026.12.01 ~ 2026.12.31\n기획전 본문")).toEqual({
      from: "2026-12-01",
      until: "2026-12-31",
      quote: "2026.12.01 ~ 2026.12.31",
    });
    expect(L.extractPagePeriod("기간 없는 상시 안내\n결제일 할인 7%")).toBeNull();
  });

  it("attaches page-level period and verbatim evidence to BILL_LINE, CARD_LINE, and PAY_LINE when notice lacks explicit period", () => {
    const pageTxt = [
      "12월 MD'S CHOICE",
      "행사기간 : 2026.12.01 ~ 2026.12.31",
      "결제 혜택",
      "결제일 할인 7%",
      "현대카드M 20만원 이상 결제 시 18만 캐시백 혜택",
      "네이버페이 결제 시 7% 할인",
      "결제일 할인 유의사항",
      "결제일 할인 대상 카드 : 신한/현대",
      "결제일 할인 월 100만원 한도",
    ].join("\n");
    const items = L.parseCardBenefits(pageTxt, { url: "https://www.lge.co.kr/benefits/exhibitions/detail-PE00714002" });
    expect(items.length).toBeGreaterThanOrEqual(3);
    for (const b of items) {
      expect(b.valid_from).toBe("2026-12-01");
      expect(b.valid_until).toBe("2026-12-31");
      expect(b.evidence.some((e: any) => e.field === "valid_from")).toBe(true);
      expect(b.evidence.some((e: any) => e.field === "valid_until")).toBe(true);
    }
  });

  it("never leaks ALL or unrelated dishwashers/washers onto appliance-specific benefits like 정수기 구독", () => {
    const url = "https://www.lge.co.kr/benefits/exhibitions/detail-PE00721001";
    const mixedProducts = [
      { url, model_code: "DUE6BGE", product: "DISHWASHER" },
      { url, model_code: "FX25WSQR", product: "WASHER" },
      { url, model_code: "WU523AWB", product: "WATER_PURIFIER" },
    ];
    const unrelatedOnly = mixedProducts.slice(0, 2);
    const wpPromo = {
      title: "구독 · 정수기 가전 연계 최대 3% 할인",
      category: "SUBSCRIPTION",
      eligible_products: ["WATER_PURIFIER"],
    };
    const tMixed = L.confirmTargets(wpPromo, mixedProducts, url);
    expect(tMixed).toMatchObject({
      status: "confirmed",
      basis: "기획전 해당 품목 상품 목록",
      models: ["WU523AWB"],
      products: ["WATER_PURIFIER"],
    });
    const wpUnrelatedPayload: any = { ...wpPromo, valid_until: "2026-12-31", discount_rate_max: 3, lint_warnings: [] };
    const vUnrelated = L.verifyAndSettle({
      payload: wpUnrelatedPayload,
      evidence: [],
      rules: {},
      trust: "OFFICIAL",
      pageProducts: unrelatedOnly,
      url,
      today: "2026-12-02",
      seenAt: "2026-12-02T00:00:00Z",
    });
    expect(vUnrelated.verified).toBe(false);
    expect(wpUnrelatedPayload.lint_warnings.join()).toContain("정수기");

    // Step 1: '구독 가능한 전 모델 대상' under a title naming 정수기 must scope to WATER_PURIFIER, not ALL
    const t1 = L.confirmTargets(
      {
        title: "LGE.COM 정수기 구독 · 구독 기본 혜택(첫 구독 최대 10만P)",
        category: "USAGE_REWARD",
        target_text: ["구독 가능한 전 모델 대상"],
      },
      [],
      "https://www.lge.co.kr/benefits/exhibitions/detail-PE01037002",
    );
    expect(t1.products).toEqual(["WATER_PURIFIER"]);

    // Step 4: '전 제품' quote in conditions under a title naming 정수기 must also stay WATER_PURIFIER
    const t4 = L.confirmTargets(
      {
        title: "정수기 첫 구독 10만P",
        category: "USAGE_REWARD",
        eligibility: { conditions: [{ quote_ok: true, quote: "전 제품 대상", value: "전 제품 대상" }] },
      },
      [],
      "https://www.lge.co.kr/care-solutions/rentalService-benefits",
    );
    expect(t4.products).toEqual(["WATER_PURIFIER"]);
  });

  it("strips (숨은 탭) markers, unifies rate-bearing benefitKey, and merges best period across compactExport sources", () => {
    expect(L.sanitizeBenefitTitle("(숨은 탭) LGE.COM 단독 결제 혜택 - 최대 무이자 할부 12개월")).toBe(
      "LGE.COM 단독 결제 혜택 - 최대 무이자 할부 12개월",
    );
    const kRule = L.benefitKey(
      { title: "결제일 할인 7%", discount_rate_max: null },
      { card_offers: [{ issuer: "SHINHAN", kind: "BILLING_DISCOUNT", rate: 0.07 }] },
    );
    const kLlm = L.benefitKey(
      { title: "카드 결제일 할인 7%", discount_rate_max: 7 },
      { card_offers: [{ issuer: "SHINHAN", kind: "BILLING_DISCOUNT", rate: 0.07 }] },
    );
    expect(kRule).toBe(kLlm);

    const exported = L.compactExport({
      generated_at: "2026-12-02T09:00:00Z",
      health: { status: "ok" },
      benefits: [
        {
          program_id: "card_a_1",
          category: "PAYMENT",
          source_url: "https://www.lge.co.kr/benefits/exhibitions/detail-PE1",
          seen_at: "2026-12-02T09:00:00Z",
          valid_from: null,
          valid_until: "2026-12-31",
          payload: {
            title: "(숨은 탭) 결제일 할인 7%",
            category: "PAYMENT",
            valid_until: "2026-12-31",
            verification: { verified: true, checks: [], target_products: ["TV"], target_models: ["65QNED"] },
          },
          rules: { card_offers: [{ issuer: "SHINHAN", kind: "BILLING_DISCOUNT", rate: 0.07 }] },
        },
        {
          program_id: "card_b_1",
          category: "PAYMENT",
          source_url: "https://www.lge.co.kr/benefits/exhibitions/detail-PE2",
          seen_at: "2026-12-02T08:00:00Z",
          valid_from: "2026-12-01",
          valid_until: "2026-12-31",
          payload: {
            title: "카드 결제일 할인 7%",
            category: "PAYMENT",
            discount_rate_max: 7,
            valid_from: "2026-12-01",
            valid_until: "2026-12-31",
            verification: { verified: true, checks: [], target_products: ["TV"], target_models: ["75QNED"] },
          },
          rules: { card_offers: [{ issuer: "SHINHAN", kind: "BILLING_DISCOUNT", rate: 0.07 }] },
        },
      ],
    }, { includeModels: true });

    expect(exported.benefits.length).toBe(1);
    expect(exported.benefits[0].title).toBe("결제일 할인 7%");
    expect(exported.benefits[0].period).toEqual({ from: "2026-12-01", until: "2026-12-31" });
  });

  it("skips price labels and duplicate SKU lines as product names in parseModelsFromText", () => {
    const txt = [
      "구독 혜택가 : 85,100원",
      "LG 디오스 얼음정수기 냉장고",
      "B94AHB",
      "모델명",
      "B94AHB",
      "판매가",
      "3,000,000",
    ].join("\n");
    const out = L.parseModelsFromText(txt, []);
    expect(out.length).toBe(1);
    expect(out[0].display_name).toBe("LG 디오스 얼음정수기 냉장고");
  });
});
