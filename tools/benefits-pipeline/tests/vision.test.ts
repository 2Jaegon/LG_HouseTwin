// 이미지 인식 (11/30): 글에 금액이 없는 페이지(베스트샵 이벤트 등)는 내용이 이미지뿐이다.
// 두 번 읽는다 — ① 이미지로 혜택 추출(근거 source=image) ② 이미지 글자 그대로 옮겨 적기(판독문).
// 이미지 근거는 ② 판독문에 그 인용이 있고 값이 들어 있을 때만 통과한다. 판독문은 DB(url_queue.image_text)에 남겨
// 이미지가 그대로인 동안 다시 읽을 때 원문처럼 쓴다.
import { beforeAll, describe, expect, it } from "vitest";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { createRequire } from "node:module";
import vm from "node:vm";

const require = createRequire(import.meta.url);
const L = require("../n8n/lib/benefit-lib.cjs");
const root = process.cwd();
let collect: any, api: any;
beforeAll(() => {
  collect = JSON.parse(readFileSync(join(root, "n8n", "workflows", "lgb-collect.json"), "utf8"));
});
const runNode = (name: string, extra: Record<string, unknown>) => {
  const n = collect.nodes.find((x: any) => x.name === name);
  return vm.runInContext(`(async () => {\n${n.parameters.jsCode}\n})()`, vm.createContext({ ...extra }));
};

const URL_EV = "https://bestshop.lge.co.kr/event/detail/EV11113000";
const benefit = {
  program_id: "bs_grand_coupon", title: "코리아 그랜드 페스티벌 쿠폰팩", category: "COUPON", acquisition_type: "DIRECT_OFFLINE",
  channels: ["BESTSHOP"], purchase_type: ["LUMP_SUM"], target_audience: ["ALL"], benefit_summary: "구매 금액별 할인 쿠폰",
  max_benefit_amount: 300_000, discount_rate_max: null, landing_url: URL_EV, valid_from: "2026-11-01", valid_until: "2026-11-30",
  card_offers: [], bundle_rules: [], eligibility: { products: [], excluded: [], conditions: [] },
  evidence: [
    { field: "max_benefit_amount", quote: "최대 30만원 할인 쿠폰", source: "image" },
    { field: "valid_from", quote: "2026.11.01 ~ 2026.11.30", source: "image" },
    { field: "valid_until", quote: "2026.11.01 ~ 2026.11.30", source: "image" },
  ],
};
const transcript = "코리아 그랜드 페스티벌\nCOUPON PACK\n최대 30만원 할인 쿠폰\n행사기간 2026.11.01 ~ 2026.11.30";

describe("이미지 근거 확인 (verifyEvidence)", () => {
  it("판독문이 없으면 이미지에서 읽은 값은 통과하지 않는다", () => {
    const v = L.verifyEvidence(benefit, "코리아 그랜드 페스티벌 COUPON PACK");
    expect(v.failed).toContain("max_benefit_amount");
    expect(v.evidence.find((e: any) => e.field === "max_benefit_amount").why).toBe("image_unconfirmed");
  });
  it("판독문에 같은 인용·값이 있으면 통과하고 이미지 판독으로 표시한다", () => {
    const v = L.verifyEvidence(benefit, "코리아 그랜드 페스티벌\n[이미지 판독]\n" + transcript);
    expect(v.failed).toEqual([]);
    expect(v.imageOnly).toBe(true);
    expect(v.evidence.find((e: any) => e.field === "max_benefit_amount").why).toBe("image_confirmed");
  });
  it("판독문의 값이 다르면 통과하지 않는다", () => {
    const v = L.verifyEvidence(benefit, "[이미지 판독]\n최대 20만원 할인 쿠폰\n2026.11.01 ~ 2026.11.30");
    expect(v.failed).toContain("max_benefit_amount");
  });
});

describe("이미지 요청 (OpenAI)", () => {
  const shots = ["AAA", "BBB"];
  it("추출 요청은 이미지를 모두 고해상도로 보낸다", () => {
    const req = L.buildLlmRequest({ url: URL_EV, text: "코리아 그랜드 페스티벌", existing: [], shots, model: "gpt-5.4-nano", provider: "openai" });
    const imgs = req.body.input[0].content.filter((c: any) => c.type === "input_image");
    expect(imgs.length).toBe(2);
    expect(imgs.every((c: any) => c.detail === "high")).toBe(true);
    // 11/30 실제: 안내가 없으면 모델이 page_text 만 보고 NOT_A_BENEFIT_PAGE 로 답했다 (쿠폰팩 '최대 104만 혜택' 이미지)
    const text = req.body.input[0].content.find((c: any) => c.type === "input_text").text;
    expect(text).toContain("첨부 이미지");
    expect(text).toContain("source=image");
  });
  it("이미지가 없으면 그 안내를 넣지 않고, 추출 지시 버전도 그대로다", () => {
    const req = L.buildLlmRequest({ url: URL_EV, text: "t", existing: [], shots: [], model: "gpt-5.4-nano", provider: "openai" });
    expect(req.body.input[0].content[0].text).not.toContain("첨부 이미지");
    expect(req.body.instructions).not.toContain("첨부 이미지");
  });
  it("판독 요청은 글자만 옮겨 적게 하고 스키마 없이 글로 받는다", () => {
    const req = L.buildOcrRequest({ shots, model: "gpt-5.4-nano" });
    expect(req.input[0].content.filter((c: any) => c.type === "input_image").every((c: any) => c.detail === "high")).toBe(true);
    expect(JSON.stringify(req)).toContain("그대로");
    expect(req.text).toBeUndefined();
  });
  it("판독 응답에서 글과 사용량을 꺼낸다", () => {
    const raw = { status: "completed", output: [{ type: "message", content: [{ type: "output_text", text: transcript }] }], usage: { total_tokens: 900 } };
    expect(L.parseOcrResponse(raw)).toEqual({ ok: true, text: transcript, usage: { total_tokens: 900 } });
    expect(L.parseOcrResponse({ error: { message: "x" } }).ok).toBe(false);
  });
  it("이미지 토큰을 고해상도 기준으로 어림한다", () => {
    expect(L.estimateTokens(0, 2) - L.estimateTokens(0, 0)).toBeGreaterThanOrEqual(2000);
  });
});

describe("이미지 페이지는 '숫자 없음'으로 건너뛰지 않고, 이미지가 바뀌면 다시 읽는다 (decideLlmNeed)", () => {
  const q = { url: URL_EV, prev_hash: "old", prev_facts: null, last_extracted_at: null, extract_version: null, existing: [] };
  it("글에 금액이 없어도 이미지가 있으면 LLM 으로 간다", () => {
    expect(L.decideLlmNeed(q, { hash: "h", text: "코리아 그랜드 페스티벌" }, { extractVersion: "v" }).skip).toBe("no_benefit_numbers");
    expect(L.decideLlmNeed(q, { hash: "h", text: "코리아 그랜드 페스티벌" }, { extractVersion: "v", images: "img1" }).skip).toBeNull();
  });
  it("이미지가 그대로면 사실이 같다고 보고, 바뀌면 다시 읽는다", () => {
    const facts = L.decideLlmNeed(q, { hash: "h", text: "코리아" }, { extractVersion: "v", images: "img1" }).facts.hash;
    const q2 = { ...q, prev_facts: facts, last_extracted_at: "2026-11-30T01:00:00Z", extract_version: "v" };
    const now = "2026-11-30T02:00:00Z";
    expect(L.decideLlmNeed(q2, { hash: "h2", text: "코리아" }, { extractVersion: "v", images: "img1", now }).skip).toBe("same_facts");
    expect(L.decideLlmNeed(q2, { hash: "h3", text: "코리아" }, { extractVersion: "v", images: "img2", now }).skip).toBeNull();
  });
});

describe("Prepare page → 두 번 읽기 요청, Finalize → 판독문으로 확인 (n8n 샌드박스)", () => {
  const claimedBase = { url: URL_EV, source_id: "bs_event_hub", existing: [], prev_hash: null, prev_facts: null, last_extracted_at: null, extract_version: null };
  const prepare = async (render: any, q: Record<string, unknown> = {}) => {
    const claimed = { ...claimedBase, ...q };
    const $ = (name: string) => ({
      all: () => (name === "Claim queue" ? [{ json: claimed }] : []),
      first: () => ({ json: name === "Lookups" ? { blacklist: [], card_products: [], tokens_today: 0 } : name === "설정" ? { llm_daily_token_budget: 1000000, llm_model: "gpt-5.4-nano", llm_vision_model: "gpt-5.4-mini" } : {} }),
    });
    return runNode("Prepare page", { $input: { all: () => [{ json: render }] }, $ });
  };
  const imgRender = (src: string) => ({ data: { status: 200, finalUrl: URL_EV, title: "t", text: "공유\n코리아 그랜드 페스티벌 COUPON PACK\n이벤트 기간", links: [], xhr: [], shots: ["AAA", "BBB"], productCards: [], eventBlocks: [], images: [src] } });

  it("이미지 페이지는 판독 요청과 추출 요청 두 개를 같은 페이지에 묶어 보낸다", async () => {
    const out = await prepare(imgRender("https://static/a.png"));
    expect(out.length).toBe(2);
    expect(out.map((x: any) => x.json.route)).toEqual(["llm", "llm"]);
    expect(out[0].json.llm_kind).toBe("ocr");
    expect(out[1].json.used_vision).toBe(true);
    expect(out.map((x: any) => x.pairedItem)).toEqual([{ item: 0 }, { item: 0 }]);
    expect(out[1].json.image_hash).toBeTruthy();
  });

  it("이미지 페이지는 이미지용 모델(설정 llm_vision_model)로 두 번 다 읽고, 글 페이지는 기본 모델 그대로", async () => {
    const out = await prepare(imgRender("https://static/a.png"));
    expect(out.map((x: any) => x.json.llm_body.model)).toEqual(["gpt-5.4-mini", "gpt-5.4-mini"]);
    const textPage = { data: { ...imgRender("x").data, text: "카드 결제 시 7% 할인 최대 10만원 2026.11.1 ~ 11.30 쿠폰 5% 30,000원", images: [] } };
    const t = await prepare(textPage);
    expect(t[0].json.llm_body.model).toBe("gpt-5.4-nano");
  });

  it("이미지가 바뀌면 내용 해시도 바뀐다", async () => {
    const a = (await prepare(imgRender("https://static/a.png")))[1].json.content_hash;
    const b = (await prepare(imgRender("https://static/b.png")))[1].json.content_hash;
    expect(a).not.toBe(b);
  });

  it("저장된 판독문은 이미지가 같을 때만 원문처럼 쓴다 (다시 읽을 때 '원문 일치'·확인 시각)", async () => {
    const first = (await prepare(imgRender("https://static/a.png")))[1].json;
    const existing = [{ program_id: "bs_grand_coupon", payload: { ...benefit, verification: { seen_at: "2026-11-29T00:00:00Z" } }, rules: {},
      evidence: [{ field: "max_benefit_amount", value: 300000, quote: "최대 30만원 할인 쿠폰", ok: true, why: "image_confirmed" }] }];
    const same = await prepare(imgRender("https://static/a.png"), { prev_hash: first.content_hash, image_hash: first.image_hash, image_text: transcript, existing, last_extracted_at: "2026-11-30T00:00:00Z", extract_version: L.EXTRACT_VERSION });
    const v1 = JSON.parse(same[0].json.result_json).verify.find((x: any) => x.program_id === "bs_grand_coupon");
    expect(v1.verification.checks.find((c: any) => c.name === "원문 일치").ok).toBe(true);
    const changed = await prepare(imgRender("https://static/a.png"), { prev_hash: first.content_hash, image_hash: "other", image_text: transcript, existing, last_extracted_at: "2026-11-30T00:00:00Z", extract_version: L.EXTRACT_VERSION });
    const v2 = JSON.parse(changed[0].json.result_json).verify.find((x: any) => x.program_id === "bs_grand_coupon");
    expect(v2.verification.checks.find((c: any) => c.name === "원문 일치").ok).toBe(false);
  });

  it("Finalize: 판독문으로 이미지 근거를 확인하고, 판독문·사용량을 함께 저장한다", async () => {
    const prepOcr = { url: URL_EV, llm_kind: "ocr" };
    const prepExt = { url: URL_EV, page_text: "코리아 그랜드 페스티벌 COUPON PACK", page_raw_text: "코리아 그랜드 페스티벌 COUPON PACK", trust: "OFFICIAL", existing: [], blacklist: [],
      products: [], rule_items: [], verify: [], content_hash: "h", used_vision: true, image_hash: "img1" };
    const ocr = { status: "completed", output: [{ type: "message", content: [{ type: "output_text", text: transcript }] }], usage: { total_tokens: 900 } };
    const ext = { status: "completed", output: [{ type: "message", content: [{ type: "output_text", text: JSON.stringify({ page_status: "ACTIVE", benefits: [benefit] }) }] }], usage: { total_tokens: 3000 } };
    const preps = [prepOcr, prepExt];
    const $ = (name: string) => ({ first: () => ({ json: name === "설정" ? { auto_approve: "verified" } : {} }), itemMatching: (i: number) => ({ json: preps[i] }) });
    const res = await runNode("Finalize extraction", { $input: { all: () => [{ json: ocr }, { json: ext }] }, $ });
    expect(res.length).toBe(1);
    const r = JSON.parse(res[0].json.result_json);
    expect(r.image_text).toBe(transcript);
    expect(r.image_hash).toBe("img1");
    expect(r.usage.total_tokens).toBe(3900);
    const it0 = r.items[0];
    expect(it0.evidence.find((e: any) => e.field === "max_benefit_amount").why).toBe("image_confirmed");
    expect(it0.payload.max_benefit_amount).toBe(300000);
    expect(it0.payload.image_read).toBe(true);
  });
});

describe("판독문 저장 (Apply result)", () => {
  it("저장 전에 판독문을 대기열에 남긴다", () => {
    const n = collect.nodes.find((x: any) => x.name === "Apply result");
    expect(n.parameters.query).toContain("lgb.with_image_text($1::jsonb)");
  });
});
