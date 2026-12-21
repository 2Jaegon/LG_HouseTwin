import { describe, expect, it } from "vitest";
import { createRequire } from "node:module";
import { readFileSync } from "node:fs";

const require = createRequire(import.meta.url);
const L = require("../n8n/lib/benefit-lib.cjs");

// 11/24 LGE.COM 기획전 '혜택 더보기' 안의 이벤트 안내: 혜택 이미지(대체텍스트 없음) 옆 화면에 안 보이는 글(div.blind)이
// '제목 + 라벨(strong)·값' 구조로 같은 내용을 담고 있다. 렌더 스크립트가 블록 구조 그대로 넘긴다 (render.js eventBlocks).
const load = (f: string) => JSON.parse(readFileSync(new URL("./fixtures/" + f, import.meta.url), "utf8"));
const flat = (blocks: any[]) => blocks.flatMap((b: any) => [b.title, ...b.pairs.flatMap((p: any) => [p.label + " " + p.value, ...p.items]), ...b.notes]).join("\n");
const NOW = "2026-11-24T08:00:00Z";

describe("event guide blocks read by rule (LLM 없음)", () => {
  const url = "https://www.lge.co.kr/benefits/exhibitions/detail-PE01015002";
  const blocks = load("pe01015002-event-blocks.json");
  const pp = [{ url, model_code: "HY850MWA", display_name: "LG 퓨리케어 AI 오브제컬렉션 하이드로타워 Max", product: "AIR_PURIFIER" },
    { url, model_code: "AS353NS4A", display_name: "LG 퓨리케어 오브제컬렉션 에어로타워", product: "AIR_PURIFIER" }];
  const items = L.eventBlockItems({ blocks, text: flat(blocks), url, trust: "OFFICIAL", existing: [], blacklist: [], nowIso: NOW, todayStr: "2026-11-24", pageProducts: pp });
  const byTitle = (t: string) => items.find((x: any) => x.title.includes(t));

  it("makes one rule item per block that states its benefit amount", () => {
    expect(items.map((x: any) => x.payload.max_benefit_amount)).toEqual([30000, 50000, 100000]);
    expect(items.every((x: any) => x.payload.parsed_by === "rule" && x.payload.rule_source === "event_block")).toBe(true);
    expect(items.every((x: any) => x.program_id.startsWith("evt_pe01015002_"))).toBe(true);
  });
  it("takes the period from the block, with the year confirmed in the same block", () => {
    expect(byTitle("론칭")).toMatchObject({ valid_from: "2026-11-01", valid_until: "2026-11-30" });
    expect(byTitle("포토리뷰")).toMatchObject({ valid_from: "2026-11-01", valid_until: "2026-11-30" });
    expect(byTitle("첫 가전 구독").valid_until ?? null).toBeNull(); // 기간 표시가 없으면 상시(24시간 원문 재확인)
    // 숫자마다 원문 인용, 모두 통과
    expect(byTitle("론칭").evidence.every((e: any) => e.ok)).toBe(true);
  });
  it("confirms the '대상 제품' row against the page product names only", () => {
    const launch = byTitle("론칭");
    expect(launch.payload.verification.target_models).toEqual(["HY850MWA"]);
    expect(launch.payload.verification.verified).toBe(true);
    expect(launch.payload.eligible_products).toEqual(["AIR_PURIFIER"]);
    expect(launch.decision).toBe("AUTO");
  });
  it("keeps benefit rows, conditions and payout in the right fields", () => {
    const launch = byTitle("론칭");
    expect(launch.payload.benefit_summary).toContain("일시불 구매 혜택: LGE.COM 멤버십 포인트 3만P 증정");
    expect(launch.payload.benefit_summary).toContain("구독 계약 혜택: 구독 월 요금 1만원 할인");
    expect(launch.payload.how_to_claim).toContain("구매 : 12.31(목) 지급");
    expect(launch.payload.eligibility.conditions.map((c: any) => c.type)).toContain("TARGET_GROUP");
    expect(byTitle("포토리뷰").payload.category).toBe("USAGE_REWARD");
    expect(byTitle("첫 가전 구독").payload.category).toBe("SUBSCRIPTION");
  });
});

describe("event guide blocks that cannot be confirmed stay waiting (추측 금지)", () => {
  const url = "https://www.lge.co.kr/benefits/exhibitions/detail-PE00958003";
  const blocks = load("pe00958003-event-blocks.json");
  const items = L.eventBlockItems({ blocks, text: flat(blocks), url, trust: "OFFICIAL", existing: [], blacklist: [], nowIso: NOW, todayStr: "2026-11-24", pageProducts: [] });

  it("skips blocks whose amount is only in the image (교체보상·포토리뷰 안내)", () => {
    expect(items.map((x: any) => x.title)).toEqual(["사연 응모 이벤트 안내"]);
  });
  it("does not take a year from another date in the block (지급 일자 2027.1.15)", () => {
    const story = items[0];
    expect(story.payload.max_benefit_amount).toBe(200000);
    expect(story.valid_until ?? null).toBeNull();
    expect(story.payload.detail_missing.join()).toContain("연도");
    expect(story.payload.detail_missing.join()).toContain("대상 제품");
    expect(story.decision).toBe("REVIEW");
  });
});

describe("rule-covered lines are left out of the LLM input", () => {
  it("removes event block lines, card lines read by rule and the product list", () => {
    const blocks = load("pe01015002-event-blocks.json");
    const text = ["기획전 소개", flat(blocks), "구매 혜택 안내 30% 할인 쿠폰", "상품 12개", "LG 퓨리케어 하이드로타워 Max", "판매가", "1,990,000", "유의사항", "쿠폰은 1인 1회"].join("\n");
    const out = L.stripRuleCovered(text, { blocks, ruleItems: [{ title: "카드 결제일 할인 7%", payload: { conditions: "카드 결제일 할인 7% / 월 100만원 한도" } }] });
    expect(out).toContain("기획전 소개");
    expect(out).toContain("구매 혜택 안내 30% 할인 쿠폰");
    expect(out).toContain("쿠폰은 1인 1회");
    expect(out).not.toContain("멤버십 포인트 3만P");
    expect(out).not.toContain("1,990,000");
    expect(out).not.toContain("상품 12개");
  });
});
