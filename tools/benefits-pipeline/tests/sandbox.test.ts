// n8n Code 노드와 같은 조건에서 돌려 보는 테스트.
// n8n 의 JS 태스크 러너는 vm 컨텍스트에서 코드를 돌리고 URL 전역을 넣어 주지 않는다 (Buffer·setTimeout·TextEncoder 등만).
// 일반 Node 에서만 테스트하면 URL 이 있어서 통과하지만 n8n 에서는 조용히 실패한다 (11/24~26 발견 0건 사고).
import { beforeAll, describe, expect, it } from "vitest";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import vm from "node:vm";

const root = process.cwd();
let collect: any;
const n8nContext = (extra: Record<string, unknown>) => vm.createContext({ ...extra });
const runNode = (name: string, extra: Record<string, unknown>) => {
  const n = collect.nodes.find((x: any) => x.name === name);
  if (!n) throw new Error(name + " 없음");
  const ctx = n8nContext(extra);
  return vm.runInContext(`(async () => {\n${n.parameters.jsCode}\n})()`, ctx);
};
const loadLib = () => {
  const ctx = n8nContext({ module: { exports: {} } });
  vm.runInContext(readFileSync(join(root, "n8n", "lib", "benefit-lib.cjs"), "utf8"), ctx);
  return (ctx as any).module.exports;
};

beforeAll(() => {
  // 워크플로우 JSON 은 tests/build-once.ts(globalSetup)가 테스트 전에 한 번 만든다
  collect = JSON.parse(readFileSync(join(root, "n8n", "workflows", "lgb-collect.json"), "utf8"));
});

describe("n8n 샌드박스(URL 없음)에서도 동작", () => {
  it("샌드박스에는 URL 이 없다 (테스트 전제)", () => {
    expect(vm.runInContext("typeof URL", n8nContext({}))).toBe("undefined");
  });

  it("발견: 허브 링크에서 상세 URL 을 뽑는다", async () => {
    const hub = { id: "lge_newsroom_hub", url: "https://www.lge.co.kr/story/newsroom", link_pattern: "^https://www\\.lge\\.co\\.kr/story/newsroom/\\d+$" };
    const render = { data: { status: 200, finalUrl: hub.url, links: ["https://www.lge.co.kr/story/newsroom/236251", "/story/newsroom/236250", "https://www.lge.co.kr/search/result?q=x"] } };
    const $ = (name: string) => ({ all: () => (name === "Due hubs" ? [{ json: hub }] : []) });
    const res = (await runNode("Extract links", { $input: { all: () => [{ json: render }] }, $ }))[0].json;
    expect(res.found).toBe(2);
    expect(JSON.parse(res.rows_json).map((r: any) => r.url)).toEqual([
      "https://www.lge.co.kr/story/newsroom/236251", "https://www.lge.co.kr/story/newsroom/236250"]);
  });

  it("robots 금지 경로는 계속 뺀다", () => {
    const L = loadLib();
    expect(L.robotsAllowed("https://www.lge.co.kr/benefits/exhibitions/detail-PE00958003")).toBe(true);
    expect(L.robotsAllowed("https://www.lge.co.kr/search/result?q=x")).toBe(false);
    expect(L.robotsAllowed("not a url")).toBe(false);
  });

  it("XHR 응답이 변경 감지·LLM 입력에 남는다", () => {
    const L = loadLib();
    const x = L.prepareXhr([{ url: "https://www.lge.co.kr/evt/ajax/exhibitions/benefitInfo?planEventId=PE1", body: '{"rate":7}' }], 1000);
    expect(x.kept.length).toBe(1);
    expect(x.forHash).toContain("rate");
  });

  it("홍보 카드의 LG 상세 링크를 수집 대기열로 넘긴다", () => {
    const L = loadLib();
    const teaser = { payload: { title: "카드 혜택 확인해보세요", benefit_summary: "자세히 보기", landing_url: "https://www.lge.co.kr/benefits/card-discount/lgeshinhancard?utm_source=x", card_offers: [], bundle_rules: [], eligibility: { conditions: [] } } };
    expect(L.isTeaserOnly(teaser.payload)).toBe(true);
    expect(L.detailLinksFor([teaser], "https://www.lge.co.kr/benefits")).toEqual(["https://www.lge.co.kr/benefits/card-discount/lgeshinhancard"]);
  });
});

describe("발견 결과 기록 (11/26: 발견 0건이 이틀 동안 수집 상태에 안 보임)", () => {
  const hubA = { id: "lge_newsroom_hub", url: "https://www.lge.co.kr/story/newsroom", link_pattern: "^https://www\\.lge\\.co\\.kr/story/newsroom/\\d+$" };
  const hubB = { id: "lge_live_hub", url: "https://www.lge.co.kr/livecommerce", link_pattern: "^https://www\\.lge\\.co\\.kr/livecommerce/livecommerce-WI\\d+$" };
  it("링크를 하나도 못 뽑은 허브는 '사라짐' 판정에 쓰지 않고 따로 알린다", async () => {
    const ok = { data: { status: 200, links: ["/story/newsroom/236251"] } };
    const empty = { data: { status: 200, links: ["https://www.lge.co.kr/", "https://www.lge.co.kr/benefits"] } };
    const $ = (name: string) => ({ all: () => (name === "Due hubs" ? [{ json: hubA }, { json: hubB }] : []) });
    const res = (await runNode("Extract links", { $input: { all: () => [{ json: ok }, { json: empty }] }, $ }))[0].json;
    expect(res.found).toBe(1);
    expect(JSON.parse(res.source_ids_json)).toEqual(["lge_newsroom_hub"]);
    expect(res.empty_hubs).toEqual(["lge_live_hub"]);
    expect(res.hubs).toBe(2);
  });
  it("발견 결과를 수집 기록에 남긴다", () => {
    const n = collect.nodes.find((x: any) => x.name === "Log discovery");
    expect(n.parameters.query).toContain("lgb.log_discovery(");
    expect(collect.connections["Mark disappeared"].main[0][0].node).toBe("Log discovery");
  });
  it("Slack 알림에 발견 문제를 적는다", async () => {
    const h = { status: "warn", discover_problem: "no_links", discover_found: 0, discover_last_at: "2026-11-26T09:00:00+09:00", overdue_pages: 0, stuck_pages: 0, errors_24h: 1, runs_24h: 5 };
    const $ = (name: string) => ({ first: () => ({ json: name === "설정" ? { review_base_url: "http://localhost:5678" } : {} }) });
    const res = await runNode("Health alert message", { $input: { all: () => [{ json: { alert_status: "warn", prev_status: "ok", health: h } }] }, $ });
    expect(res[0].json.text).toContain("신규 혜택 페이지 발견 0건");
  });
});

describe("혜택 없는 기사·라이브는 LLM 없이 (11/25: 호출 39% 가 혜택 0건)", () => {
  const prepare = async (url: string, text: string, q: Record<string, unknown>) => {
    const claimed = { url, source_id: "lge_newsroom_hub", existing: [], prev_hash: null, prev_facts: null, ...q };
    const $ = (name: string) => ({
      all: () => (name === "Claim queue" ? [{ json: claimed }] : []),
      first: () => ({ json: name === "Lookups" ? { blacklist: [], card_products: [], tokens_today: 0 } : name === "설정" ? { llm_daily_token_budget: 1000000 } : {} }),
    });
    const render = { data: { status: 200, finalUrl: url, title: "t", text, links: [], xhr: [], shots: [], productCards: [], eventBlocks: [] } };
    return (await runNode("Prepare page", { $input: { all: () => [{ json: render }] }, $ }))[0].json;
  };
  const news = "본문 바로가기\n회사소개\n지속가능경영\nLG전자, 9개 제품 2026 우수디자인 선정\n점유율 83.6% 달성, 매출 2,280,000원\n2026.11.25";
  it("지시 버전이 바뀐 기사도 혜택 단어가 없으면 LLM 을 부르지 않는다", async () => {
    const res = await prepare("https://www.lge.co.kr/story/newsroom/236239", news, { last_extracted_at: "2026-11-23T00:00:00Z", extract_version: "old" });
    expect(res.route).toBe("db");
    expect(res.skip_reason).toBe("not_benefit_article");
    expect(JSON.parse(res.result_json)).toMatchObject({ action: "save", items: [] });
  });
  it("메뉴의 '이벤트/혜택' 글자는 혜택 단어로 보지 않는다", async () => {
    const t = "MY\n웹사이트 전체메뉴\n매장 안내\n이벤트/혜택\n스토리\n홈\n이벤트/혜택\n베스트 인사이트\n신혼 가전 고르는 법\n용량 15% 큰 냉장고 1,300,000원";
    const res = await prepare("https://bestshop.lge.co.kr/story/insight/detail/IN10008000", t, { last_extracted_at: null });
    expect(res.skip_reason).toBe("not_benefit_article");
  });
  it("혜택 문구가 있는 기사는 LLM 으로 읽는다", async () => {
    const t = news + "\n제휴 신용카드 결제 시 월 구독료 할인 30,000원";
    const res = await prepare("https://www.lge.co.kr/story/newsroom/236237", t, { last_extracted_at: null });
    expect(res.route).toBe("llm");
  });
});

describe("렌더마다 바뀌는 응답 때문에 LLM 을 다시 부르지 않는다 (11/26: 게시 페이지가 20~50분 간격으로 재추출, 하루 예산 소진)", () => {
  it("세션·접속 시각 응답과 다른 기획전 추천 목록은 변경 감지에서 뺀다", () => {
    const L = loadLib();
    const mk = (ts: string, sid: string) => [
      { url: "https://www.lge.co.kr/ai-commerce/adapter/getSessionId", body: JSON.stringify({ status: 200, timestamp: ts, data: { SESSION: sid } }) },
      { url: "https://www.lge.co.kr/evt/api/event/retrieveRecommendEventList.lgajax", body: JSON.stringify({ list: [{ title: "다른 기획전 " + sid }] }) },
      { url: "https://www.lge.co.kr/evt/ajax/exhibitions/aiWidgetCondition?planEventId=PE1", body: '{"rate":7}' },
    ];
    const a = L.prepareXhr(mk("2026-11-26T03:28:18Z", "8e83"), 1000), b = L.prepareXhr(mk("2026-11-26T03:43:11Z", "1443"), 1000);
    expect(a.forHash).toBe(b.forHash);
    expect(a.kept.map((x: any) => x.url)).toEqual(["https://www.lge.co.kr/evt/ajax/exhibitions/aiWidgetCondition?planEventId=PE1"]);
  });
  it("대상·조건 칸이 빈 예전 혜택이 있어도, 하루 안에 LLM 으로 추출한 페이지는 사실이 같으면 건너뛴다", () => {
    const L = loadLib();
    const text = "카드 결제일 할인 7% 2026.11.1 ~ 11.30";
    const facts = L.pageFacts(text).hash;
    const q = { url: "https://www.lge.co.kr/benefits/exhibitions/detail-PE00968003", prev_hash: "old", prev_facts: facts,
      last_extracted_at: "2026-11-26T03:00:00Z", extract_version: "v", existing: [{ program_id: "lgb_x", payload: { title: "옛 혜택" } }] };
    expect(L.decideLlmNeed(q, { hash: "new", text }, { extractVersion: "v", now: "2026-11-26T03:45:00Z" }).skip).toBe("same_facts");
    // 마지막 추출이 하루 넘게 지났으면 예전처럼 한 번 다시 추출해 칸을 채운다
    expect(L.decideLlmNeed({ ...q, last_extracted_at: "2026-11-24T03:00:00Z" }, { hash: "new", text }, { extractVersion: "v", now: "2026-11-26T03:45:00Z" }).forced).toBe("missing_fields");
  });
  it("규칙으로 읽은 혜택은 대상·조건 칸 검사에 쓰지 않는다", () => {
    const L = loadLib();
    const text = "카드 결제일 할인 7% 2026.11.1 ~ 11.30";
    const q = { url: "https://www.lge.co.kr/benefits/exhibitions/detail-PE1", prev_hash: "old", prev_facts: L.pageFacts(text).hash,
      last_extracted_at: "2026-11-20T03:00:00Z", extract_version: "v", existing: [{ program_id: "card_pe1_x", payload: { title: "카드", parsed_by: "rule" } }] };
    expect(L.decideLlmNeed(q, { hash: "new", text }, { extractVersion: "v", now: "2026-11-21T03:45:00Z" }).skip).toBe("same_facts");
  });
});

describe("페이지 종료 판정은 코드로 확인된 것만", () => {
  // 11/25: LLM 이 진행 중인 기획전 8곳을 page_status=ENDED 로 답해 검증된 혜택 26개가 만료됐다.
  // 종료 문구·홈 리다이렉트는 Prepare page 에서 코드가 먼저 판정하므로, LLM 단계까지 온 페이지는 코드가 종료를 찾지 못한 페이지다.
  it("LLM 의 ENDED 는 페이지를 만료시키지 않고 혜택도 버리지 않는다", async () => {
    const url = "https://www.lge.co.kr/benefits/card-discount";
    const page = "카드 혜택\n행사기간 2026.11.01 ~ 2026.11.30\nHANA카드 50만 원 이상 결제 시 7% 결제일 할인 (최대 100만 원)";
    const benefit = {
      program_id: "lge_card_7pct_billing", title: "LGE.COM 카드 7% 청구할인", category: "PAYMENT", acquisition_type: "DIRECT_ONLINE",
      channels: ["LGE.COM"], purchase_type: ["LUMP_SUM"], target_audience: ["ALL"], benefit_summary: "50만 원 이상 결제 시 7% 결제일 할인",
      max_benefit_amount: 1_000_000, discount_rate_max: 7, landing_url: url, valid_from: "2026-11-01", valid_until: "2026-11-30",
      card_offers: [], bundle_rules: [], eligibility: { products: [], excluded: [], conditions: [] },
      evidence: [{ field: "max_benefit_amount", quote: "(최대 100만 원)", source: "text" }],
    };
    const llm = { content: [{ type: "text", text: JSON.stringify({ page_status: "ENDED", benefits: [benefit] }) }], usage: { input_tokens: 1, output_tokens: 1 } };
    const prep = { url, page_text: page, page_raw_text: page, trust: "OFFICIAL", existing: [], blacklist: [], products: [], rule_items: [], verify: [], content_hash: "h" };
    const $ = (name: string) => ({
      first: () => ({ json: name === "설정" ? { auto_approve: "verified" } : {} }),
      itemMatching: () => ({ json: prep }),
    });
    const res = (await runNode("Finalize extraction", { $input: { all: () => [{ json: llm }] }, $ }))[0].json;
    const r = JSON.parse(res.result_json);
    expect(r.page_status).toBe("ACTIVE");
    expect(r.llm_page_status).toBe("ENDED");
    expect(r.items.length).toBe(1);
  });

  it("혜택 페이지가 아니라는 LLM 판단은 그대로 쓴다 (혜택 없음)", async () => {
    const url = "https://www.lge.co.kr/story/newsroom/236251";
    const llm = { content: [{ type: "text", text: JSON.stringify({ page_status: "NOT_A_BENEFIT_PAGE", benefits: [] }) }] };
    const prep = { url, page_text: "뉴스", trust: "OFFICIAL", existing: [], blacklist: [], products: [], rule_items: [], verify: [] };
    const $ = (name: string) => ({ first: () => ({ json: name === "설정" ? { auto_approve: "verified" } : {} }), itemMatching: () => ({ json: prep }) });
    const r = JSON.parse((await runNode("Finalize extraction", { $input: { all: () => [{ json: llm }] }, $ }))[0].json.result_json);
    expect(r.page_status).toBe("ACTIVE");
    expect(r.items).toEqual([]);
  });
});
