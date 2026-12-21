import { describe, expect, it } from "vitest";
import { createRequire } from "node:module";
import { readFileSync } from "node:fs";

const require = createRequire(import.meta.url);
const L = require("../n8n/lib/benefit-lib.cjs");

// 11/23 LGE.COM 기획전(PE00980007) 렌더 원문: 결제 혜택 줄 + '유의사항'을 펼쳤을 때 나오는 구간 (가공하지 않은 줄)
const PAGE = readFileSync(new URL("./fixtures/pe00980007-cards.txt", import.meta.url), "utf8").split("\n").filter((l) => !l.startsWith("#")).join("\n");
const URL_PE = "https://www.lge.co.kr/benefits/exhibitions/detail-PE00980007";

describe("card benefits read by rule from the page (LLM 없음)", () => {
  const items = L.parseCardBenefits(PAGE, { channel: "LGE.COM", url: URL_PE });
  const byTitle = (t: string) => items.find((x: any) => x.title.includes(t));
  const quotes = (b: any) => b.eligibility.conditions.map((c: any) => c.quote);

  it("reads '○○카드 N만원 이상 결제 시 M만원 캐시백' lines", () => {
    expect(byTitle("로카").card_offers).toEqual([expect.objectContaining({ issuer: "LOTTE", kind: "CASHBACK", min_spend: 200000, flat_amount: 180000, rate: null, channel: "LGE.COM" })]);
    expect(byTitle("현대카드M").card_offers[0]).toMatchObject({ issuer: "HYUNDAI", min_spend: 200000, flat_amount: 180000 });
    const plus = byTitle("신한카드 플러스");
    expect(plus.card_offers[0]).toMatchObject({ issuer: "SHINHAN", kind: "CASHBACK", min_spend: 500000, rate: 0.1, card_name: "LGE.COM 신한카드" });
    expect(plus.eligibility.conditions.map((c: any) => c.type)).toContain("APPLY_REQUIRED");
  });

  it("reads easy-pay lines with the numbers from their own notice section", () => {
    expect(byTitle("카카오페이").card_offers[0]).toMatchObject({ issuer: "KAKAOPAY", kind: "INSTANT_DISCOUNT", rate: 0.07, min_spend: null, cap: null });
    const naver = byTitle("네이버페이");
    expect(naver.card_offers[0]).toMatchObject({ issuer: "NAVERPAY", kind: "POINT", rate: 0.07, min_spend: 150000, cap: 100000 });
    expect(naver).toMatchObject({ valid_from: "2026-11-01", valid_until: "2026-11-30" });
    expect(naver.stack.exclusive_types).toContain("CARD_DISCOUNT");
    expect(quotes(naver)).toContain("네이버페이 결제 시 최대 10만원 / 실명 인증 기준 1인당 기간 내 1회 적립됩니다.");
  });

  it("expands '카드 결제일 할인 7%' with its notice: issuers, monthly limit, exclusions, not stackable, and every other notice line", () => {
    const bill = byTitle("카드 결제일 할인");
    expect(bill.card_offers.map((o: any) => o.issuer)).toEqual(["SHINHAN", "HYUNDAI", "KB", "LOTTE", "WOORI"]);
    expect(bill.card_offers[0]).toMatchObject({ kind: "BILLING_DISCOUNT", rate: 0.07, cap: 1000000 });
    expect(bill.card_offers[0].excludes).toEqual(expect.arrayContaining(["CHECK_CARD", "CORPORATE", "GIFT_CARD"]));
    expect(bill.stack.exclusive_types).toContain("CARD_DISCOUNT");
    // 조건은 지우지 않는다: 간편결제 제외·BC카드 제외·비회원 제외도 원문 그대로 남는다
    expect(quotes(bill)).toEqual(expect.arrayContaining([
      "간편결제(네이버페이, 카카오페이, 토스페이, 페이코 등) 이용 시에는 할인이 적용되지 않습니다.",
      "카드 전/후면에 BC마크가 있는 카드의 경우 BC카드이므로, LGE.COM의 7% 결제일 할인이 적용되지 않습니다.",
      "비회원 구매건은 결제일 할인이 적용되지 않습니다.",
    ]));
  });

  it("does not turn legal boilerplate into conditions", () => {
    for (const b of items) for (const q of quotes(b)) expect(q, b.title).not.toMatch(/연체|신용평점|금융소비자보호법|심의필/);
  });

  it("adds page-wide scope lines (exhibition models only, members only) to every benefit", () => {
    for (const b of items) {
      expect(quotes(b), b.title).toEqual(expect.arrayContaining([
        "모든 혜택은 본 기획전 페이지에 노출된 행사 모델에 한하여 적용됩니다.",
        "본 기획전에 안내된 모든 혜택은 LG전자 회원에 한해 적용됩니다.",
      ]));
    }
  });

  it("marks what the page leaves out instead of guessing (no cap, conditions sent to the card company, no notice)", () => {
    expect(byTitle("카드 결제일 할인").detail_missing).toEqual([]);
    expect(byTitle("네이버페이").detail_missing).toEqual([]);
    expect(byTitle("카카오페이").detail_missing.join()).toContain("한도");
    expect(byTitle("신한카드 플러스").detail_missing.join()).toContain("신한카드 홈페이지");
    expect(byTitle("현대카드M").detail_missing.join()).toContain("현대카드 홈페이지");
    expect(byTitle("로카").detail_missing.join()).toContain("유의사항");
  });

  it("skips '최대' lines and link labels", () => {
    expect(byTitle("무이자")).toBeUndefined();
    expect(byTitle("보기")).toBeUndefined();
    expect(items.length).toBe(6);
  });

  it("every number is backed by a verbatim quote from the page", () => {
    for (const b of items) {
      const v = L.verifyEvidence(b, PAGE);
      expect(v.failed, b.title).toEqual([]);
      for (const c of b.eligibility.conditions) expect(PAGE.includes(c.quote), c.quote).toBe(true);
      expect(b.parsed_by).toBe("rule");
    }
  });
});

describe("always-on benefits pass the period check only if re-confirmed on the page within 24h", () => {
  const url = "https://www.lge.co.kr/benefits/exhibitions/detail-PE1";
  const payload = { title: "카카오페이 결제 시 7% 할인", category: "PAYMENT", valid_until: null, lint_warnings: [],
    eligibility: { products: [], conditions: [] } };
  const pp = [{ url, model_code: "A1", product: "TV" }];
  const check = (seenAt: string | null, name = "기간", p: any = payload) => L.verifyBenefit({ payload: p, evidence: [], trust: "OFFICIAL", pageProducts: pp, url,
    today: "2026-11-23", now: "2026-11-23T12:00:00Z", seenAt }).checks.find((c: any) => c.name === name);
  it("passes when seen within 24h", () => {
    expect(check("2026-11-23T03:00:00Z")).toMatchObject({ ok: true });
  });
  it("fails when not seen within 24h or never", () => {
    expect(check("2026-11-21T12:00:00Z").ok).toBe(false);
    expect(check(null).ok).toBe(false);
  });
  it("payment benefits shown on an exhibition page are confirmed for that exhibition's products", () => {
    expect(L.confirmTargets(payload, pp, url)).toMatchObject({ status: "confirmed", basis: "기획전 상품 목록(결제 혜택)" });
  });
  it("fails the '세부 조건' check when the page leaves conditions out", () => {
    expect(check("2026-11-23T03:00:00Z", "세부 조건", { ...payload, detail_missing: ["할인·적립 한도 안내 없음"] })).toMatchObject({ ok: false, detail: "할인·적립 한도 안내 없음" });
    expect(check("2026-11-23T03:00:00Z", "세부 조건")).toMatchObject({ ok: true });
  });
});

describe("rule card items are ready to save, verified on the spot, and stable across renders", () => {
  const products = [{ url: URL_PE, model_code: "OLED65C5ENA", product: "TV" }, { url: URL_PE, model_code: "T873MEE111", product: "REFRIGERATOR" }];
  const nowIso = "2026-11-23T03:00:00.000Z";
  const first = L.ruleCardItems({ text: PAGE, url: URL_PE, trust: "OFFICIAL", existing: [], blacklist: [], nowIso, todayStr: "2026-11-23", pageProducts: products });
  const byTitle = (t: string) => first.find((x: any) => x.title.includes(t));

  it("publishes only lines whose conditions are all on the page; the rest wait for review with the reason", () => {
    expect(first.length).toBe(6);
    for (const it of first) {
      expect(it.program_id).toMatch(/^card_pe00980007_[0-9a-f]{8}$/);
      expect(it.payload.verification).toMatchObject({ seen_at: nowIso, target_basis: "기획전 상품 목록(결제 혜택)" });
      expect(it.payload.parsed_by).toBe("rule");
    }
    for (const t of ["카드 결제일 할인", "네이버페이"]) expect(byTitle(t).decision, byTitle(t).reason).toBe("AUTO");
    for (const t of ["카카오페이", "신한카드 플러스", "로카", "현대카드M"]) {
      expect(byTitle(t).decision).toBe("REVIEW");
      expect(byTitle(t).reason).toContain("세부 조건");
    }
  });

  it("is UNCHANGED on the next render of the same page, with the new read time", () => {
    const existing = first.map((x: any) => ({ program_id: x.program_id, payload: x.payload, evidence: x.evidence, status: "ACTIVE" }));
    const again = L.ruleCardItems({ text: PAGE, url: URL_PE, trust: "OFFICIAL", existing, blacklist: [], nowIso: "2026-11-24T02:00:00.000Z", todayStr: "2026-11-24", pageProducts: products });
    expect(again.map((x: any) => x.decision)).toEqual(first.map(() => "UNCHANGED"));
    expect(again[0].payload.verification.seen_at).toBe("2026-11-24T02:00:00.000Z");
  });

  it("drops LLM items that repeat a rule card benefit (rule wins: every number is quoted)", () => {
    const llm = [
      { program_id: "x1", rules: { card_offers: [{ issuer: "KAKAOPAY", kind: "INSTANT_DISCOUNT", rate: 0.07, flat_amount: null, min_spend: null }] } },
      { program_id: "x2", rules: { card_offers: [] } },
    ];
    expect(L.dropRuleCovered(llm, first).map((x: any) => x.program_id)).toEqual(["x2"]);
  });
});

describe("ended-page detection ignores conditional notice lines", () => {
  const h = (text: string) => L.classifyHealth({ url: URL_PE, status: 200, finalUrl: URL_PE, text }).verdict;
  it("does not treat '소진된 경우 조기 종료될 수 있습니다' (a notice) as ended", () => {
    expect(h(PAGE)).not.toBe("ENDED");
  });
  it("still detects pages that say the stock is gone", () => {
    expect(h("준비된 수량이 모두 소진되었습니다.")).toBe("ENDED");
    expect(h("준비된 수량이 소진되어 이벤트가 종료되었습니다.")).toBe("ENDED");
  });
});

describe("older LLM copies of a rule card benefit are retired, and LG's per-model card data is respected", () => {
  const products = [{ url: URL_PE, model_code: "OLED65C5ENA", product: "TV" }];
  const rule = L.ruleCardItems({ text: PAGE, url: URL_PE, trust: "OFFICIAL", existing: [], blacklist: [], nowIso: "2026-11-24T00:00:00.000Z", pageProducts: products });
  it("treats an LLM card benefit with an overlapping title as the same benefit even if its offer differs", () => {
    const llm = [
      { program_id: "old1", title: "카드 결제일 할인", rules: { card_offers: [{ issuer: "OTHER", kind: "BILLING_DISCOUNT", rate: 0.07 }] } },
      { program_id: "old2", title: "LGE.COM 신한카드", rules: { card_offers: [{ issuer: "SHINHAN", kind: "CASHBACK", rate: 0.1, min_spend: null }] } },
      { program_id: "keep", title: "최대 무이자 할부", rules: { card_offers: [{ issuer: "OTHER", kind: "INTEREST_FREE" }] } },
    ];
    expect(L.dropRuleCovered(llm, rule).map((x: any) => x.program_id)).toEqual(["keep"]);
  });
});

describe("notice section ends where the product list starts (11/24 PE00714002)", () => {
  // 실제 렌더 원문: 마지막 유의사항(네이버페이) 바로 뒤에 '상품 135개' 상품 목록이 이어진다
  const page = readFileSync(new URL("./fixtures/pe00714002-naverpay-notice.txt", import.meta.url), "utf8");
  const naver = L.parseCardBenefits(page, { channel: "LGE.COM", url: "https://www.lge.co.kr/benefits/exhibitions/detail-PE00714002" })
    .find((x: any) => x.title.includes("네이버페이"));
  it("keeps only the notice lines in the conditions", () => {
    expect(naver.conditions).toContain("15만원 이상 결제");
    expect(naver.conditions).not.toContain("98QNED89TKA");
    expect(naver.conditions).not.toContain("상품 135개");
    expect(naver.conditions.length).toBeLessThan(2000);
  });
  it("still reads the numbers from that section", () => {
    expect(naver.card_offers[0]).toMatchObject({ issuer: "NAVERPAY", rate: 0.07, min_spend: 150000, cap: 100000 });
  });
});

describe("PE00714002 LGE.COM exhibition card patterns (결제일 할인 7% + 카카오페이 X 비씨카드)", () => {
  const pePage = [
    "LGE.COM 단독 결제 혜택",
    "LGE.COM 신한카드 플러스 서비스 이용 및 50만원 이상 결제 시 10% 캐시백 혜택",
    "현대카드M 20만원 이상 결제 시 18만 캐시백 혜택",
    "카카오페이 X 비씨카드 15만원 이상 결제 시 8% 할인 혜택 (매일 오전 10시 선착순)",
    "결제일 할인 7%",
    "최대 무이자 할부 12개월",
    "꼭! 알아두세요",
    "모든 혜택은 본 기획전 페이지에 노출된 행사 모델에 한하여 적용됩니다.",
    "결제일 할인 유의사항",
    "7% 결제일 할인 대상 카드 : 신한/현대/KB국민/롯데/우리카드",
    "결제일 할인은 카드사별로 월 100만원 한도로 할인 적용되며, 동일 명의의 카드와 가족 카드는 하나의 카드로 간주되어 할인 금액이 합산됩니다.",
    "결제일 할인은 카드 서비스와 중복 지급 불가합니다.",
    "카카오페이 간편결제 유의사항",
    "프로모션 기간 (2026.12.1(화) ~ 12.31(목)) 중 카카오페이에 등록 된 비씨카드로 15만원 이상 결제 시, 8% 즉시 할인됩니다.(최대 100만원까지 할인)",
    "카카오페이가 자체적으로 제공하는 카드사별 결제일 할인 및 무이자 할부 혜택을 받으실 수 있으며, LGE.COM의 신용카드사별 혜택(결제일 할인, 무이자 할부, 캐시백 등)은 적용되지 않습니다.",
  ].join("\n");
  const peUrl = "https://www.lge.co.kr/benefits/exhibitions/detail-PE00714002";
  const items = L.parseCardBenefits(pePage, { channel: "LGE.COM", url: peUrl });
  const byTitle = (t: string) => items.find((x: any) => x.title.includes(t));

  it("parses '결제일 할인 7%' without leading '카드'", () => {
    const bill = byTitle("결제일 할인 7%");
    expect(bill).toBeTruthy();
    expect(bill.card_offers.map((o: any) => o.issuer)).toEqual(["SHINHAN", "HYUNDAI", "KB", "LOTTE", "WOORI"]);
    expect(bill.card_offers[0]).toMatchObject({ kind: "BILLING_DISCOUNT", rate: 0.07, cap: 1000000 });
    expect(bill.detail_missing).toEqual([]);
    expect(L.verifyEvidence(bill, pePage).failed).toEqual([]);
  });

  it("matches '카카오페이 X 비씨카드' to '카카오페이 간편결제 유의사항' for cap, period and stacking", () => {
    const kbc = byTitle("카카오페이 X 비씨카드");
    expect(kbc).toBeTruthy();
    expect(kbc.card_offers[0]).toMatchObject({ issuer: "BC", kind: "INSTANT_DISCOUNT", rate: 0.08, min_spend: 150000, cap: 1000000 });
    expect(kbc).toMatchObject({ valid_from: "2026-12-01", valid_until: "2026-12-31" });
    expect(kbc.stack.exclusive_types).toContain("CARD_DISCOUNT");
    expect(kbc.detail_missing).toEqual([]);
    expect(L.verifyEvidence(kbc, pePage).failed).toEqual([]);
  });

  it("drops LLM copies of '결제일 할인 7%' regardless of prefix wording", () => {
    const rule = L.ruleCardItems({
      text: pePage, url: peUrl, trust: "OFFICIAL", existing: [], blacklist: [],
      nowIso: "2026-12-02T03:00:00Z", pageProducts: [{ url: peUrl, model_code: "86QNED70AEA", product: "TV" }],
    });
    const llm = [
      { program_id: "llm1", title: "LGE.COM · 결제일 할인 7%", rules: { card_offers: [] } },
      { program_id: "llm2", title: "카드 · 결제일 할인 최대 7%", rules: { card_offers: [{ issuer: "SHINHAN", kind: "BILLING_DISCOUNT", rate: 0.07 }] } },
      { program_id: "keep", title: "쿠폰 · 카카오톡 채널 추가 시 5% 웰컴 할인 쿠폰", rules: { card_offers: [] } },
    ];
    expect(L.dropRuleCovered(llm, rule).map((x: any) => x.program_id)).toEqual(["keep"]);
  });
});
