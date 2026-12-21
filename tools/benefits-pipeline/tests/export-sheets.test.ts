import { describe, expect, it } from "vitest";
import { createRequire } from "node:module";
import { buildNormalizedTables, SHEET_ORDER, sheetsContentHash } from "../n8n/tools/sheets-schema.mjs";

const require = createRequire(import.meta.url);
const LGB = require("../n8n/lib/benefit-lib.cjs");

const SAMPLE_SNAPSHOT = {
  schema_version: 2,
  generated_at: "2026-12-02T03:00:00Z",
  health: { status: "ok" },
  products: [
    {
      model_code: "86QNED70AEA",
      display_name: "LG QNED AI",
      product: "TV",
      sub_category: "QNED",
      selling_price: 2390000,
      coupon_amount: 100000,
      card_name: "신한",
      card_rate: 7,
      card_discount_amount: 160300,
      bundle_discount_amount: 0,
      last_benefit_price: 2036700,
      model_status: "SALE",
      flags: { url: "/tvs/86qned70aea" },
      seen_at: "2026-12-02T02:55:00Z",
    },
    {
      model_code: "86QNED70AEA.AKOR",
      display_name: "LG QNED AI",
      product: "TV",
      selling_price: 2390000,
      last_benefit_price: 2036700,
      seen_at: "2026-12-01T02:00:00Z",
    },
  ],
  bundle_pairs: [
    {
      main_model: "86QNED70AEA",
      main_name: "LG QNED AI",
      main_price: 2300000,
      main_discount: 90000,
      partner_model: "SC5MSR82A",
      partner_name: "LG 스타일러",
      partner_price: 1500000,
      partner_discount: 50000,
      url: "https://www.lge.co.kr/tvs/86qned70aea",
    },
    {
      main_model: "86QNED70AEA",
      main_name: "LG QNED AI",
      main_price: 2300000,
      main_discount: 90000,
      partner_model: "SC5MSR82A",
      partner_name: "LG 스타일러",
      partner_price: 1500000,
      partner_discount: 50000,
      url: "https://www.lge.co.kr/tvs/86qned70aea",
    },
  ],
  benefits: [
    {
      id: "card_bill_7",
      title: "결제일 할인 7%",
      category: "카드·결제",
      channels: ["LGE.COM"],
      period: { from: "2026-12-01", until: "2026-12-31" },
      max_rate_pct: 7,
      summary: "결제일 할인 7%",
      stacking: "카드 서비스와 중복 불가",
      conditions: ["대상 카드: 신한/현대"],
      cautions: [],
      self_verified: false,
      cards: [
        { issuers: ["신한", "현대"], kind: "결제일 할인", rate_pct: 7, cap: 1000000, channel: "LGE.COM", excludes: ["CHECK_CARD"] },
      ],
      sources: [
        { url: "https://www.lge.co.kr/benefits/exhibitions/detail-PE00714002", products: ["TV", "전 제품"], models: ["86QNED70AEA"] },
      ],
      checked_at: "2026-12-02T03:00:00Z",
    },
    {
      id: "sub_all",
      title: "구독 · LG전자 신한카드",
      category: "구독",
      channels: ["LGE.COM", "구독"],
      summary: "월 13,000원 할인",
      self_verified: true,
      cautions: ["적용 대상 모델 확인 필요"],
      cards: [
        { issuers: ["신한"], kind: "구독료 월 할인", flat_amount: 13000, min_spend: 300000, prev_month_spend: 300000, channel: "SUBSCRIPTION" },
      ],
      sources: [
        { url: "https://www.lge.co.kr/benefits/card-discount", products: ["전 제품"] },
      ],
      checked_at: "2026-12-02T03:00:00Z",
    },
    {
      id: "wp_cat",
      title: "정수기 연계 할인 3%",
      category: "구독",
      channels: ["LGE.COM"],
      max_rate_pct: 3,
      sources: [
        { url: "https://www.lge.co.kr/care-solutions/rentalService-benefits", products: ["정수기"] },
      ],
    },
  ],
};

describe("normalized Google Sheets export tables", () => {
  it("builds all 6 sheets with deduplication, per-issuer card rows, MODEL/ALL/CATEGORY scopes, and no null cells", () => {
    const tables = buildNormalizedTables(SAMPLE_SNAPSHOT);
    expect(Object.keys(tables)).toEqual(SHEET_ORDER);

    // 혜택_마스터: 1 header + 3 benefits
    expect(tables.혜택_마스터.length).toBe(4);
    expect(tables.혜택_마스터[1]).toContain("확정모델");
    expect(tables.혜택_마스터[1][5]).toBe("TV");
    expect(tables.혜택_마스터[2]).toContain("전제품공통");
    expect(tables.혜택_마스터[3]).toContain("품목공통");

    // 카드_결제조건: 1 header + 2 issuers for card_bill_7 + 1 for sub_all = 4 rows
    expect(tables.카드_결제조건.length).toBe(4);
    expect(tables.카드_결제조건.slice(1).map((r) => r[2])).toEqual(["신한", "현대", "신한"]);

    // 혜택_대상모델: MODEL + ALL + CATEGORY
    expect(tables.혜택_대상모델.length).toBe(4);
    expect(tables.혜택_대상모델[1][3]).toBe("MODEL");
    expect(tables.혜택_대상모델[1][6]).toBe("LG QNED AI");
    expect(tables.혜택_대상모델[2][3]).toBe("ALL");
    expect(tables.혜택_대상모델[3][3]).toBe("CATEGORY");
    expect(tables.혜택_대상모델[3][4]).toBe("정수기");

    // 상품_카탈로그: deduplicated normalized 86QNED70AEA -> 1 header + 1 product
    expect(tables.상품_카탈로그.length).toBe(2);
    expect(tables.상품_카탈로그[1][0]).toBe("86QNED70AEA");
    expect(tables.상품_카탈로그[1][12]).toBe("https://www.lge.co.kr/tvs/86qned70aea");

    // 번들_짝제품: deduplicated -> 1 header + 1 pair with totals computed
    expect(tables.번들_짝제품.length).toBe(2);
    expect(tables.번들_짝제품[1][8]).toBe(3800000);
    expect(tables.번들_짝제품[1][9]).toBe(140000);

    // No null / undefined cells anywhere
    for (const rows of Object.values(tables)) {
      for (const row of rows) {
        for (const cell of row) {
          expect(cell).not.toBeNull();
          expect(cell).not.toBeUndefined();
        }
      }
    }
  });

  it("writes '상시' when the source has no end date (period 없음·종료일 없음)", () => {
    const t = buildNormalizedTables(SAMPLE_SNAPSHOT);
    const h = t.혜택_마스터[0];
    const [iFrom, iUntil] = [h.indexOf("시작일"), h.indexOf("종료일")];
    // 기간 있음 → 날짜 그대로
    expect([t.혜택_마스터[1][iFrom], t.혜택_마스터[1][iUntil]]).toEqual(["2026-12-01", "2026-12-31"]);
    // 기간 없음 → 시작·종료 모두 상시
    expect([t.혜택_마스터[2][iFrom], t.혜택_마스터[2][iUntil]]).toEqual(["상시", "상시"]);
    // 시작일만 있음 → 종료일 상시
    const fromOnly = { ...SAMPLE_SNAPSHOT, benefits: [{ ...SAMPLE_SNAPSHOT.benefits[2], period: { from: "2026-08-27" } }] };
    const t2 = buildNormalizedTables(fromOnly);
    expect([t2.혜택_마스터[1][iFrom], t2.혜택_마스터[1][iUntil]]).toEqual(["2026-08-27", "상시"]);
    // 카드_결제조건도 같은 기간 표기
    const ch = t.카드_결제조건[0];
    expect(t.카드_결제조건[3][ch.indexOf("종료일")]).toBe("상시");
  });

  it("fills 최대_금액·최대_할인율 from card terms when the benefit row has none (AI 가 탭을 조인하지 않아도 값이 보이게)", () => {
    const cashback = { ...SAMPLE_SNAPSHOT.benefits[1], max_amount: undefined, max_rate_pct: undefined,
      cards: [{ issuers: ["현대"], kind: "캐시백", flat_amount: 180000, min_spend: 200000 }, { issuers: ["신한"], kind: "캐시백", rate_pct: 10 }] };
    const t = buildNormalizedTables({ ...SAMPLE_SNAPSHOT, benefits: [cashback] });
    const h = t.혜택_마스터[0];
    expect(t.혜택_마스터[1][h.indexOf("최대_금액")]).toBe(180000);
    expect(t.혜택_마스터[1][h.indexOf("최대_할인율(%)")]).toBe(10);
  });

  it("adds the source page name next to the URL (출처_페이지)", () => {
    const withPage = { ...SAMPLE_SNAPSHOT, benefits: [{ ...SAMPLE_SNAPSHOT.benefits[0], sources: [{ ...SAMPLE_SNAPSHOT.benefits[0].sources[0], page: "LG 모니터 통합 기획전" }] }] };
    const t = buildNormalizedTables(withPage);
    const h = t.혜택_마스터[0];
    expect(h.indexOf("출처_페이지")).toBe(h.indexOf("대표_URL") - 1);
    expect(t.혜택_마스터[1][h.indexOf("출처_페이지")]).toBe("LG 모니터 통합 기획전");
  });

  it("대상을 원문으로 확인 못 한 혜택은 '대상미확정' — 모델 조회(혜택_대상모델)에 붙지 않는다 (12/02 바스에어 이벤트가 건조기에 붙음)", () => {
    const b = { ...SAMPLE_SNAPSHOT.benefits[0], id: "unconf", sources: [{ url: "https://bestshop.lge.co.kr/event/detail/EV1", target_unconfirmed: true }] };
    const t = buildNormalizedTables({ ...SAMPLE_SNAPSHOT, benefits: [b] });
    const h = t.혜택_마스터[0];
    expect(t.혜택_마스터[1][h.indexOf("대상_범위")]).toBe("대상미확정");
    expect(t.혜택_대상모델.slice(1).filter((r) => r[0] === "unconf")).toEqual([]);
    expect(t.AI_안내.map((r) => r.join(" ")).join("\n")).toContain("대상미확정");
  });

  it("puts an AI_안내 tab first that explains every tab, column and usage rule", () => {
    const t = buildNormalizedTables(SAMPLE_SNAPSHOT);
    expect(SHEET_ORDER[0]).toBe("AI_안내");
    const text = t.AI_안내.map((r) => r.join(" ")).join("\n");
    // 모든 탭·마스터의 모든 열에 설명이 있다
    for (const tab of SHEET_ORDER.filter((x) => x !== "AI_안내")) expect(text).toContain(tab);
    for (const col of t.혜택_마스터[0]) expect(text).toContain(col);
    // 핵심 사용 규칙
    for (const rule of ["상시", "합산", "MODEL", "benefit_id", "빈칸"]) expect(text).toContain(rule);
    for (const row of t.AI_안내) expect(row.length).toBe(t.AI_안내[0].length);
  });

  it("exports SHEET_ORDER, buildNormalizedTables, and sheetsContentHash from benefit-lib.cjs", () => {
    expect(LGB.SHEET_ORDER).toEqual(SHEET_ORDER);
    const fromLib = LGB.buildNormalizedTables(SAMPLE_SNAPSHOT);
    const fromCli = buildNormalizedTables(SAMPLE_SNAPSHOT);
    expect(fromLib).toEqual(fromCli);
    expect(typeof LGB.sheetsContentHash(fromLib)).toBe("string");
    expect(LGB.sheetsContentHash(fromLib)).toBe(sheetsContentHash(fromCli));
  });

  it("keeps sheetsContentHash stable when only timestamps change, and changes when data changes", () => {
    const baseTables = LGB.buildNormalizedTables(SAMPLE_SNAPSHOT);
    const baseHash = LGB.sheetsContentHash(baseTables);

    const onlyTimestampsChanged = {
      ...SAMPLE_SNAPSHOT,
      generated_at: "2099-01-01T00:00:00Z",
      benefits: SAMPLE_SNAPSHOT.benefits.map((b) => ({ ...b, checked_at: "2099-01-01T00:00:00Z" })),
    };
    expect(LGB.sheetsContentHash(LGB.buildNormalizedTables(onlyTimestampsChanged))).toBe(baseHash);

    const changedTitle = {
      ...SAMPLE_SNAPSHOT,
      benefits: SAMPLE_SNAPSHOT.benefits.map((b, i) => (i === 0 ? { ...b, title: "결제일 할인 8%" } : b)),
    };
    expect(LGB.sheetsContentHash(LGB.buildNormalizedTables(changedTitle))).not.toBe(baseHash);

    const changedHealth = { ...SAMPLE_SNAPSHOT, health: { status: "warn" } };
    expect(LGB.sheetsContentHash(LGB.buildNormalizedTables(changedHealth))).not.toBe(baseHash);

    const changedCard = {
      ...SAMPLE_SNAPSHOT,
      benefits: SAMPLE_SNAPSHOT.benefits.map((b, i) =>
        i === 0 ? { ...b, cards: [{ ...b.cards[0], rate_pct: 8 }] } : b,
      ),
    };
    expect(LGB.sheetsContentHash(LGB.buildNormalizedTables(changedCard))).not.toBe(baseHash);

    const changedProduct = {
      ...SAMPLE_SNAPSHOT,
      products: SAMPLE_SNAPSHOT.products.map((p, i) => (i === 0 ? { ...p, selling_price: 2100000 } : p)),
    };
    expect(LGB.sheetsContentHash(LGB.buildNormalizedTables(changedProduct))).not.toBe(baseHash);

    const changedBundle = {
      ...SAMPLE_SNAPSHOT,
      bundle_pairs: SAMPLE_SNAPSHOT.bundle_pairs.map((bp) => ({ ...bp, partner_discount: 70000 })),
    };
    expect(LGB.sheetsContentHash(LGB.buildNormalizedTables(changedBundle))).not.toBe(baseHash);
  });
});
