import { beforeAll, describe, expect, it, vi } from "vitest";
import { readFileSync, readdirSync } from "node:fs";
import { join } from "node:path";

const dir = join(process.cwd(), "n8n");
type Node = { name: string; type: string; parameters: Record<string, any>; credentials?: unknown };
type Workflow = { name: string; nodes: Node[]; connections: Record<string, { main: { node: string }[][] }> };
let workflows: Record<string, Workflow> = {};

beforeAll(() => {
  // 워크플로우 JSON 은 tests/build-once.ts(globalSetup)가 테스트 전에 한 번 만든다
  for (const f of readdirSync(join(dir, "workflows"))) {
    workflows[f] = JSON.parse(readFileSync(join(dir, "workflows", f), "utf8"));
  }
});

const node = (wf: Workflow, name: string) => {
  const n = wf.nodes.find((x) => x.name === name);
  if (!n) throw new Error(`${wf.name}: ${name} 없음`);
  return n;
};
const out = (wf: Workflow, name: string, i = 0) => (wf.connections[name]?.main[i] || []).map((c) => c.node);

describe("generated n8n workflows (단순화 구성)", () => {
  it("builds three workflows", () => {
    expect(Object.keys(workflows).sort()).toEqual(["lgb-api.json", "lgb-collect.json", "lgb-error.json"]);
  });

  it("has unique node names and connections that point at real nodes", () => {
    for (const wf of Object.values(workflows)) {
      const names = wf.nodes.map((n) => n.name);
      expect(new Set(names).size).toBe(names.length);
      for (const [from, c] of Object.entries(wf.connections)) {
        expect(names).toContain(from);
        for (const o of c.main) for (const to of o) expect(names).toContain(to.node);
      }
    }
  });

  it("references only nodes that exist in $('...') expressions and code", () => {
    for (const wf of Object.values(workflows)) {
      const names = new Set(wf.nodes.map((n) => n.name));
      const text = JSON.stringify(wf.nodes.map((n) => n.parameters));
      for (const m of text.matchAll(/\$\(\\?["']([^"'\\]+)\\?["']\)/g)) expect(names, `${wf.name}: ${m[1]}`).toContain(m[1]);
    }
  });

  it("never reads $env (local n8n blocks env access in nodes)", () => {
    for (const wf of Object.values(workflows)) {
      for (const n of wf.nodes) {
        const p = JSON.stringify(n.parameters);
        expect(p.includes("$env."), `${wf.name} / ${n.name}`).toBe(false);
      }
    }
  });

  it("compiles every Code node body", () => {
    for (const wf of Object.values(workflows)) {
      for (const n of wf.nodes.filter((x) => x.type === "n8n-nodes-base.code")) {
        const src = String(n.parameters.jsCode);
        expect(() => new Function("$input", "$", "$now", `return (async () => {\n${src}\n})`), `${wf.name} / ${n.name}`).not.toThrow();
      }
    }
  });

  it("routes every trigger through 설정 into the job switch", () => {
    const wf = workflows["lgb-collect.json"];
    const triggers = wf.nodes.filter((n) => /scheduleTrigger|webhook/.test(n.type));
    expect(triggers.map((t) => t.name).sort()).toEqual(["링크 점검 06시", "발견 09·13·19시", "발견 재시도 15분마다", "수동 실행 (웹훅)", "시트 동기화 매시 정각", "추출 4분마다"].sort());
    // Browserless 동시 슬롯(2)에 맞춰 2건씩 4분마다 실행해 타임아웃/과부하를 방지한다
    expect(JSON.stringify(node(wf, "추출 4분마다").parameters)).toContain("2-58/4 * * * *");
    expect(JSON.stringify(node(wf, "시트 동기화 매시 정각").parameters)).toContain("0 * * * *");
    for (const t of triggers) {
      const [job] = out(wf, t.name);
      expect(out(wf, job)).toEqual(["설정"]);
    }
    expect(out(wf, "설정")).toEqual(["작업 분기"]);
    expect(out(wf, "작업 분기", 0)).toEqual(["Due hubs"]);
    expect(out(wf, "작업 분기", 1)).toEqual(["Sweep expiry"]);
    expect(out(wf, "작업 분기", 2)).toEqual(["Health targets"]);
    expect(out(wf, "작업 분기", 3)).toEqual(["Load sheets snapshot"]);
    const rules = node(wf, "작업 분기").parameters.rules.values.map((r: any) => r.conditions.conditions[0].rightValue);
    expect(rules).toEqual(["discover", "extract", "health", "sheets"]);
  });

  it("asks the renderer to open '더보기' lists only when discovering (11/30: BestShop list page 2 was never seen)", () => {
    const wf = workflows["lgb-collect.json"];
    expect(node(wf, "발견 렌더 요청").parameters.jsCode).toContain("const MORE = true;");
    expect(node(wf, "추출 렌더 요청").parameters.jsCode).toContain("const MORE = false;");
    expect(node(wf, "점검 렌더 요청").parameters.jsCode).toContain("const MORE = false;");
  });

  it("retries only failed hubs 15 minutes after a failed discovery (11/26: browserless outage → 0 links for 6h)", () => {
    const wf = workflows["lgb-collect.json"];
    expect(JSON.stringify(node(wf, "발견 재시도 15분마다").parameters)).toContain("11,27,43,59 * * * *");
    const job = node(wf, "작업: 발견 재시도").parameters.assignments.assignments;
    expect(Object.fromEntries(job.map((a: any) => [a.name, a.value]))).toEqual({ job: "discover", retry: "1" });
    const q = node(wf, "Due hubs").parameters;
    // 재시도 실행은 평소 일정(due_hubs)을 타지 않고 실패한 허브만 다시 본다
    expect(q.query).toMatch(/from lgb\.due_hubs\(\) where \$2 = ''/);
    expect(q.query).toMatch(/from lgb\.retry_hubs\(\) where \$2 <> ''/);
    expect(q.options.queryReplacement).toContain("$('설정').first().json.retry || ''");
    expect(node(wf, "Log discovery").parameters.options.queryReplacement).toContain("retry: !!$('설정').first().json.retry");
  });

  it("wires the extract row: render loop → prepare → OpenAI or DB", () => {
    const wf = workflows["lgb-collect.json"];
    expect(out(wf, "Sweep expiry")).toEqual(["Lookups", "Load pending", "Health alert"]);
    expect(out(wf, "Load pending")).toEqual(["Self-verify pending"]);
    expect(out(wf, "Self-verify pending")).toEqual(["Apply self-verification"]);
    expect(out(wf, "Apply self-verification")).toEqual(["자체검증 변경?"]);
    expect(out(wf, "자체검증 변경?", 0)).toEqual(["Load sheets snapshot"]);
    expect(out(wf, "Apply result")).toEqual(["Load sheets snapshot"]);
    expect(out(wf, "추출 렌더 루프", 0)).toEqual(["Prepare page"]);
    expect(out(wf, "추출 렌더 루프", 1)).toEqual(["추출 렌더 (Browserless)"]);
    expect(out(wf, "LLM 필요?", 0)).toEqual(["OpenAI 추출"]);
    expect(out(wf, "LLM 필요?", 1)).toEqual(["Apply result"]);
    expect(out(wf, "OpenAI 추출")).toEqual(["Finalize extraction"]);
    expect(out(wf, "Finalize extraction")).toEqual(["Apply result"]);
    const oa = node(wf, "OpenAI 추출");
    expect(oa.parameters.url).toBe("https://api.openai.com/v1/responses");
    expect(oa.parameters.nodeCredentialType).toBe("openAiApi");
    expect(oa.credentials).toEqual({ openAiApi: { id: "__OPENAI__", name: "__OPENAI_NAME__" } });
    expect(node(wf, "Claim queue").parameters.query).toContain("lgb.claim_queue(2)");
  });

  it("stores the page title and exports it (12/02 기획전 이름: 033 with_page_title)", () => {
    const collect = workflows["lgb-collect.json"];
    expect(node(collect, "Apply result").parameters.query).toContain("lgb.with_page_title(lgb.with_image_text($1::jsonb))");
    expect(node(collect, "Load sheets snapshot").parameters.query).toContain("'page_title', (select q.page_title from lgb.url_queue q where q.url = pb.source_url)");
    expect(node(workflows["lgb-api.json"], "Load export").parameters.query).toContain("'page_title', (select q.page_title from lgb.url_queue q where q.url = pb.source_url)");
  });

  it("skips shots and sets isPdp=true for lge_pdp in 추출 렌더 요청", async () => {
    const wf = workflows["lgb-collect.json"];
    const n = node(wf, "추출 렌더 요청");
    const fn = new Function("$input", `return (async () => {\n${n.parameters.jsCode}\n})()`);
    const res = await fn({
      all: () => [
        { json: { url: "https://www.lge.co.kr/notebook/15z95u-gs5wk", source_id: "lge_pdp" } },
        { json: { url: "https://www.lge.co.kr/benefits/exhibitions/detail-PE01031002", source_id: "lge_benefits_hub" } },
        { json: { url: "https://www.lge.co.kr/monitors/22u401a", source_id: "lge_pdp_pay" } },
      ],
    });
    expect(res[2].json.render_request.context).toMatchObject({ shots: false, isPdp: true });
    expect(res[0].json.render_request.context).toMatchObject({ url: "https://www.lge.co.kr/notebook/15z95u-gs5wk", shots: false, isPdp: true });
    expect(res[1].json.render_request.context).toMatchObject({ url: "https://www.lge.co.kr/benefits/exhibitions/detail-PE01031002", shots: true, isPdp: false });
  });

  it("puts Postgres credentials on every Postgres node", () => {
    for (const wf of Object.values(workflows)) {
      for (const n of wf.nodes.filter((x) => x.type === "n8n-nodes-base.postgres")) {
        expect(n.credentials, `${wf.name} / ${n.name}`).toEqual({ postgres: { id: "__PG__", name: "LGB Postgres" } });
      }
    }
  });

  it("only sends to Slack when a webhook URL is set", () => {
    for (const wf of Object.values(workflows)) {
      for (const n of wf.nodes.filter((x) => x.name.startsWith("Slack 전송"))) {
        const gate = Object.entries(wf.connections).find(([, c]) => c.main.some((o) => o.some((x) => x.node === n.name)))![0];
        expect(gate.startsWith("Slack 있음?"), `${wf.name} / ${n.name}`).toBe(true);
      }
    }
  });

  it("runs Prepare page end to end: card rule items and their verification go to the DB even without the LLM", async () => {
    vi.useFakeTimers();
    vi.setSystemTime(new Date("2026-11-24T03:00:00Z"));
    try {
      const wf = workflows["lgb-collect.json"];
      const n = node(wf, "Prepare page");
      const url = "https://www.lge.co.kr/benefits/exhibitions/detail-PE00980007";
      const page = readFileSync(join(process.cwd(), "tests", "fixtures", "pe00980007-cards.txt"), "utf8");
      const render = { data: { status: 200, finalUrl: url, title: "t", text: page, links: [], xhr: [], shots: [],
        productCards: [{ model_code: "OLED65C5ENA", category_path: "tvs", name: "LG 올레드 TV", url: "https://www.lge.co.kr/tvs/oled65c5ena" }] } };
      // 예전에 LLM 이 뽑아 게시된 같은 카드 혜택(제목 겹침) → 규칙 항목으로 대체되어 내려가야 한다
      const oldLlm = { program_id: "lgb_pe00980007_lgecom_shinhan_plus_cashback", title: "LGE.COM 신한카드", status: "ACTIVE", evidence: [],
        payload: { title: "LGE.COM 신한카드", category: "PAYMENT", valid_until: null }, rules: { card_offers: [{ issuer: "SHINHAN", kind: "CASHBACK", rate: 0.1 }] } };
      const claimed = { url, existing: [oldLlm], prev_hash: null, prev_facts: null };
      const $input = { all: () => [{ json: render }] };
      const $ = (name: string) => ({
        all: () => (name === "Claim queue" ? [{ json: claimed }] : []),
        first: () => ({ json: name === "Lookups" ? { blacklist: [], card_products: [], tokens_today: 999999999 } : name === "설정" ? { llm_daily_token_budget: 1 } : {} }),
      });
      const fn = new Function("$input", "$", `return (async () => {\n${n.parameters.jsCode}\n})()`);
      const res = await fn($input, $);
      const r = res[0].json.route === "db" ? JSON.parse(res[0].json.result_json) : res[0].json;
      expect(r.trust).toBe("OFFICIAL");
      expect(r.rule_items?.length, JSON.stringify(r).slice(0, 300)).toBe(6);
      expect(r.rule_items.filter((x: any) => x.decision === "AUTO").map((x: any) => x.title).sort()).toEqual(["네이버페이 결제 시 7% 적립", "카드 결제일 할인 7%"]);
      expect(r.verify.map((x: any) => x.program_id)).toEqual(expect.arrayContaining(r.rule_items.map((x: any) => x.program_id)));
      const old = r.verify.find((x: any) => x.program_id === oldLlm.program_id);
      expect(old.verification.verified).toBe(false);
      expect(JSON.stringify(old.verification.checks)).toContain("규칙으로 읽은 같은 카드 혜택");
    } finally {
      vi.useRealTimers();
    }
  });

  it("runs Prepare page on a product page: only bundle partners, no benefit extraction or LLM", async () => {
    const wf = workflows["lgb-collect.json"];
    const n = node(wf, "Prepare page");
    const url = "https://www.lge.co.kr/refrigerators/d646mee021";
    const page = readFileSync(join(process.cwd(), "tests", "fixtures", "pdp-d646mee021-bundle.txt"), "utf8");
    const render = { data: { status: 200, finalUrl: url, title: "t", text: page, links: [], xhr: [], shots: [], productCards: [] } };
    const claimed = { url, source_id: "lge_pdp", existing: [], prev_hash: null, prev_facts: null };
    const $ = (name: string) => ({
      all: () => (name === "Claim queue" ? [{ json: claimed }] : []),
      first: () => ({ json: name === "Lookups" ? { blacklist: [], card_products: [], tokens_today: 0 } : name === "설정" ? { llm_daily_token_budget: 300000 } : {} }),
    });
    const fn = new Function("$input", "$", `return (async () => {\n${n.parameters.jsCode}\n})()`);
    const res = await fn({ all: () => [{ json: render }] }, $);
    expect(res[0].json.route).toBe("db");
    const r = JSON.parse(res[0].json.result_json);
    expect(r).toMatchObject({ action: "touch", skip_reason: "product_page" });
    expect(r.bundle_pairs.map((x: any) => x.partner_model)).toContain("Z386MEE221");
    expect(r.rule_items).toBeUndefined();
    // 렌더가 '구매 혜택 안내'를 못 읽었으면 결제 혜택 칸을 보내지 않는다 (저장된 값을 지우지 않게)
    expect(r.payment_benefits).toBeUndefined();
  });

  it("product pages (lge_pdp, lge_pdp_pay) send the model's payment benefits read from '구매 혜택 안내'", async () => {
    const wf = workflows["lgb-collect.json"];
    const n = node(wf, "Prepare page");
    const url = "https://www.lge.co.kr/refrigerators/t876mqq041";
    const purchase = JSON.parse(readFileSync(join(process.cwd(), "tests", "fixtures", "pdp-t876mqq041-purchase.json"), "utf8"));
    const render = { data: { status: 200, finalUrl: url, title: "t", text: "구매 혜택", links: [], xhr: [], shots: [], productCards: [], purchaseBenefits: purchase } };
    for (const source_id of ["lge_pdp", "lge_pdp_pay"]) {
      const claimed = { url, source_id, existing: [], prev_hash: null, prev_facts: null };
      const $ = (name: string) => ({
        all: () => (name === "Claim queue" ? [{ json: claimed }] : []),
        first: () => ({ json: name === "Lookups" ? { blacklist: [], card_products: [], tokens_today: 0 } : name === "설정" ? { llm_daily_token_budget: 300000 } : {} }),
      });
      const fn = new Function("$input", "$", `return (async () => {\n${n.parameters.jsCode}\n})()`);
      const res = await fn({ all: () => [{ json: render }] }, $);
      const r = JSON.parse(res[0].json.result_json);
      expect(r).toMatchObject({ action: "touch", skip_reason: "product_page" });
      expect(r.payment_benefits.length).toBe(26);
      expect(r.payment_benefits[0]).toMatchObject({ kind: "결제일 할인", card: "신한카드" });
    }
    // 시트·API 의 products 에 모델별 결제 혜택을 붙인다 (8일 안에 상세 페이지에서 다시 확인된 것만)
    for (const q of [node(wf, "Load sheets snapshot").parameters.query, node(workflows["lgb-api.json"], "Load export").parameters.query]) {
      expect(q).toContain("lgb.model_payment_benefits");
      expect(q).toContain("interval '8 days'");
    }
  });

  // 12/03 RED팀: '/care-solutions/rentalService-benefits' 와 '?rental-scrvice=cards' 는 렌더 내용이 같은데(해시 동일)
  //  둘 다 LLM 으로 읽혀(각 3만 토큰) 같은 혜택(다품목 캐시백·재구독 할인)이 시트에 두 줄씩 나갔다
  it("같은 내용의 다른 주소: 대표 주소가 이미 읽었으면 LLM 없이 이 주소의 혜택은 검증 대기로", async () => {
    const wf = workflows["lgb-collect.json"];
    const n = node(wf, "Prepare page");
    const url = "https://www.lge.co.kr/care-solutions/rentalService-benefits?rental-scrvice=cards";
    const canonical = "https://www.lge.co.kr/care-solutions/rentalService-benefits";
    const page = "구독 혜택\nLGE.COM 다품목 캐시백 최대 500만원\n재구독 시 월 구독료 최대 5% 할인\n2026.12.01 ~ 2026.12.31";
    const render = { data: { status: 200, finalUrl: url, title: "t", text: page, links: [], xhr: [], shots: [], productCards: [] } };
    const existing = [{ program_id: "lgb_rental_cards_resub", title: "LGE.COM 재구독 할인(최대 5%)", status: "ACTIVE", evidence: [{ field: "max_discount_rate", ok: true, quote: "최대 5% 할인" }],
      payload: { title: "LGE.COM 재구독 할인(최대 5%)", category: "SUBSCRIPTION", max_discount_rate: 5 }, rules: {} }];
    const run = async (twins: Record<string, { url: string; n: number }>, ex = existing) => {
      const claimed = { url, source_id: "lge_sub_cards", existing: ex, prev_hash: null, prev_facts: null };
      const $ = (name: string) => ({
        all: () => (name === "Claim queue" ? [{ json: claimed }] : []),
        first: () => ({ json: name === "Lookups" ? { blacklist: [], card_products: [], tokens_today: 0, twins } : name === "설정" ? { llm_daily_token_budget: 1000000 } : {} }),
      });
      const fn = new Function("$input", "$", `return (async () => {\n${n.parameters.jsCode}\n})()`);
      const res = await fn({ all: () => [{ json: render }] }, $);
      return res[0].json.route === "db" ? { route: "db", ...JSON.parse(res[0].json.result_json) } : res[0].json;
    };
    // 대표 주소 없음 → 지금처럼 LLM
    const first = await run({});
    expect(first.route).toBe("llm");
    const hash = first.content_hash;
    // 대표 주소가 자기 자신이면 그대로
    expect((await run({ [hash]: { url, n: 1 } })).route).toBe("llm");
    // 12/03 사고: 대표 주소의 혜택 수가 이 주소보다 적으면 내리지 않는다
    //  (다품목 혜택관 9건이 혜택 1건짜리 PE00356001 을 대표로 잡아 모두 검증 대기로 내려갔다 — 다시 읽어도 계속 내려가는 상태)
    const two = [existing[0], { ...existing[0], program_id: "lgb_rental_cards_multi" }];
    expect((await run({ [hash]: { url: canonical, n: 1 } }, two)).route).toBe("llm");
    // 다른 주소가 같은 내용을 이미 읽었으면: LLM 없음, 규칙 읽기 없음, 이 주소의 혜택은 검증 대기(내리기만, 지우지 않음)
    const r = await run({ [hash]: { url: canonical, n: 1 } });
    expect(r).toMatchObject({ route: "db", action: "touch", skip_reason: "same_as_other_url", content_hash: hash });
    expect(r.rule_items).toEqual([]);
    expect(r.verify).toEqual([{ program_id: "lgb_rental_cards_resub", verification: { verified: false,
      checks: [{ name: "다른 주소와 같은 내용", ok: false, detail: canonical }] } }]);
    // 자체검증이 다시 게시하지 않는다 (처음 보는 실패 항목은 보류)
    const L = require("../n8n/lib/benefit-lib.cjs");
    expect(L.selfVerify({ payload: { ...existing[0].payload, verification: r.verify[0].verification }, rules: {}, evidence: existing[0].evidence, trust: "OFFICIAL", url }).action).toBe("KEEP_PENDING");
    // 대표 주소 후보: 같은 해시 중 게시 혜택이 있고 혜택 수가 가장 많은 주소, 같으면 짧은 주소 (상품 상세는 해시가 번들·결제 혜택만이라 제외)
    const q = node(wf, "Lookups").parameters.query;
    expect(q).toContain("as twins");
    expect(q).toContain("jsonb_build_object('url', t.url, 'n', t.n)");
    expect(q).toContain("order by q.content_hash, n desc, length(q.url), q.url");
    expect(q).toContain("lgb.published_benefits");
    expect(q).toContain("not like 'lge_pdp%'");
  });

  // 12/03 다품목 혜택관: 상품 탭 28개가 탭마다 따로 불러와져 TV 36개만 저장됐고, 구독 혜택 페이지의 다품목 캐시백은
  //  '자세한 내용은 다품목 혜택가이드' 로 대상을 넘기는데 그 목록을 받을 길이 없어 대상 미확정이었다
  it("다품목 혜택관 탭별 상품을 저장하고, 다품목 캐시백은 Lookups 의 혜택관 상품 목록으로 대상을 확정한다", async () => {
    const wf = workflows["lgb-collect.json"];
    const q = node(wf, "Lookups").parameters.query;
    expect(q).toContain("as guide_products");
    expect(q).toContain("https://www.lge.co.kr/benefits/exhibitions/multiple-products");
    expect(node(wf, "Finalize extraction").parameters.jsCode).toContain("guide_products");
    const n = node(wf, "Prepare page");
    const run = async (url: string, render: any, existing: any[], guide: any[]) => {
      const claimed = { url, source_id: "lge", existing, prev_hash: null, prev_facts: null };
      const $ = (name: string) => ({
        all: () => (name === "Claim queue" ? [{ json: claimed }] : []),
        first: () => ({ json: name === "Lookups" ? { blacklist: [], card_products: [], tokens_today: 0, twins: {}, guide_products: guide } : name === "설정" ? { llm_daily_token_budget: 1000000 } : {} }),
      });
      const fn = new Function("$input", "$", `return (async () => {\n${n.parameters.jsCode}\n})()`);
      const res = await fn({ all: () => [{ json: render }] }, $);
      const j = res[res.length - 1].json;
      return j.route === "db" ? JSON.parse(j.result_json) : j;
    };
    const hub = "https://www.lge.co.kr/benefits/exhibitions/multiple-products";
    const hubRender = { data: { status: 200, finalUrl: hub, title: "t", text: "다품목 혜택\n최대 625만 캐시백 지급\n*다품목할인 대상 제품 한정", links: [], xhr: [], shots: [],
      productCards: [{ model_code: "OLED65C6ENA", category_path: "tvs", name: "LG 올레드 evo", url: "https://www.lge.co.kr/tvs/oled65c6ena" }],
      tabProducts: [{ model_code: "OLED65C6ENA", category_eng: "tvs", name: "LG 올레드 evo", tab: "TV" },
        { model_code: "F904ND79E", category_eng: "refrigerators", name: "LG SIGNATURE 상냉장고", selling_price: 10500000, tab: "냉장고" }] } };
    const h = await run(hub, hubRender, [], []);
    expect(h.products.map((x: any) => x.model_code).sort()).toEqual(["F904ND79E", "OLED65C6ENA"]);
    const RS = "https://www.lge.co.kr/care-solutions/rentalService-benefits";
    const rsText = ["가전 구독 혜택", "다품목 캐시백 최대 500만원", "LGE.COM에서 서로 다른 제품군의 대상모델 2개 이상을 구매/구독시 적용", "더 알아보면 좋은 이야기",
      "[숨은 탭: 다품목 캐시백 최대 500만원 LGE.COM에서 서로 다른 제품군의 대상모델 2개 이상을 구매/구독시 적용]",
      "한 개 이상의 가전 제품을 구매해야만 다품목 캐시백 혜택이 적용됩니다.", "구매와 구독하는 가전 수에 따라 되돌려 받는 금액이 올라가요.",
      "자세한 내용은 다품목 혜택가이드를", "참고하세요."].join("\n");
    const cond = (t: string) => ({ type: "MIN_ITEMS", value: t, quote: t, quote_ok: true });
    const existing = [{ program_id: "lg_multi_item_cashback", status: "ACTIVE", rules: {}, evidence: [{ field: "max_benefit_amount", ok: true, quote: "다품목 캐시백 최대 500만원" }],
      payload: { title: "다품목 · 다품목 캐시백", category: "USAGE_REWARD", max_benefit_amount: 5000000,
        eligibility: { products: [{ product: "ALL", models: [] }], conditions: [cond("서로 다른 제품군의 대상모델 2개 이상을 구매/구독시 적용"), cond("한 개 이상의 가전 제품을 구매해야만 다품목 캐시백 혜택이 적용됩니다.")] } } }];
    const rsRender = { data: { status: 200, finalUrl: RS, title: "t", text: rsText, links: [], xhr: [], shots: [], productCards: [] } };
    const guide = [{ model_code: "OLED65C6ENA", product: "TV" }, { model_code: "F904ND79E", product: "REFRIGERATOR" }];
    const v = (await run(RS, rsRender, existing, guide)).verify.find((x: any) => x.program_id === "lg_multi_item_cashback").verification;
    expect(v.checks.find((c: any) => c.name === "대상 제품").ok).toBe(true);
    expect(v.target_models).toEqual(["OLED65C6ENA", "F904ND79E"]);
    // 혜택관 목록을 아직 못 받았으면 지금처럼 미확정
    const v0 = (await run(RS, rsRender, existing, [])).verify.find((x: any) => x.program_id === "lg_multi_item_cashback").verification;
    expect(v0.checks.find((c: any) => c.name === "대상 제품").ok).toBe(false);
  });

  it("현황 페이지: 데이터 안의 '$&'·\"$'\" 같은 글자가 페이지를 망가뜨리지 않는다", async () => {
    const n = node(workflows["lgb-api.json"], "Review list page");
    const rows = [
      { kind: "stats", data: { now: "2026-12-03 12:00", health: { status: "ok" }, queue: {}, errors: [] } },
      { kind: "published", id: 1, status: "ACTIVE", updated_at: "12-03 12:00", payload: { title: "쿠폰 $& 테스트 $' 끝 $` 꼬리", category: "COUPON" }, rules: {}, evidence: [], data: { trust: "OFFICIAL", models: [] } },
    ];
    const fn = new Function("$input", "$", `return (async () => {\n${n.parameters.jsCode}\n})()`);
    const res = await fn({ all: () => rows.map((json) => ({ json })) }, () => ({ first: () => ({ json: {} }) }));
    const html = res[0].json.html;
    expect(html).toContain("쿠폰 $& 테스트 $' 끝 $` 꼬리");
    expect(html.match(/<\/html>/g)?.length).toBe(1);
  });

  it("현황 페이지: 같은 혜택을 합칠 때 대상이 확정된 출처를 대표로 보인다 (12/03 카드 4건이 허브 페이지 출처라 '미분류')", async () => {
    const n = node(workflows["lgb-api.json"], "Review list page");
    const payload = { title: "현대카드M 20만원 이상 결제 시 18만 캐시백 혜택", category: "CARD", max_benefit_amount: 180000, valid_to: "2026-12-31" };
    const rows = [
      { kind: "stats", data: { now: "2026-12-03 15:00", health: { status: "ok" }, queue: {}, errors: [] } },
      { kind: "published", id: 1, status: "ACTIVE", updated_at: "12-03 15:00", rules: {}, evidence: [], data: { trust: "OFFICIAL", models: [] },
        payload: { ...payload, source_url: "https://www.lge.co.kr/benefits/exhibitions/detail-PE00900001", eligible_products: ["TV"],
          verification: { verified: true, target_products: ["TV"], target_basis: "기획전 상품 목록", checks: [{ name: "대상 제품", ok: true }] } } },
      { kind: "published", id: 2, status: "ACTIVE", updated_at: "12-03 15:00", rules: {}, evidence: [], data: { trust: "OFFICIAL", models: [] },
        payload: { ...payload, source_url: "https://www.lge.co.kr/benefits/exhibitions/detail-PE00482011", eligible_products: [],
          verification: { verified: false, target_products: [], checks: [{ name: "대상 제품", ok: false }] } } },
    ];
    const fn = new Function("$input", "$", `return (async () => {\n${n.parameters.jsCode}\n})()`);
    const html = (await fn({ all: () => rows.map((json) => ({ json })) }, () => ({ first: () => ({ json: {} }) })))[0].json.html;
    expect(html).toContain("\"duplicates\":1");
    expect(html).toContain("\"products\":[\"TV\"]");
    expect(html).not.toContain("미분류");
  });

  it("sends a Slack alert when collection health changes (수집 상태 알림)", async () => {
    const wf = workflows["lgb-collect.json"];
    expect(out(wf, "Sweep expiry")).toContain("Health alert");
    expect(node(wf, "Health alert").parameters.query).toContain("lgb.health_alert()");
    expect(out(wf, "Health alert")).toEqual(["Health alert message"]);
    expect(out(wf, "Health alert message")).toEqual(["Slack 있음? (수집 상태)"]);
    const n = node(wf, "Health alert message");
    const run = (rows: any[]) => new Function("$input", "$", `return (async () => {\n${n.parameters.jsCode}\n})()`)(
      { all: () => rows.map((json) => ({ json })) },
      (name: string) => ({ first: () => ({ json: name === "설정" ? { review_base_url: "http://127.0.0.1:5678/" } : {} }) }));
    const health = { status: "warn", overdue_pages: 3, stuck_pages: 1, errors_24h: 4, runs_24h: 200, deferred_pages: 31, never_fetched_pages: 31, last_success_at: "2026-11-24T06:40:59Z" };
    const warn = (await run([{ alert_status: "warn", prev_status: "ok", health }]))[0].json.text;
    expect(warn).toContain("확인 필요");
    expect(warn).toContain("밀림 3");
    expect(warn).toContain("멈춤·포기 1");
    expect(warn).toContain("http://127.0.0.1:5678/webhook/lgb-review-list");
    expect(warn).toContain("n8n PC에서만 열림"); // 휴대폰 Slack 에서는 localhost 링크가 안 열린다
    expect((await run([{ alert_status: "warn", prev_status: "warn", health }]))[0].json.text).toContain("6시간 넘게");
    // OpenAI 크레딧 소진이면 무엇을 해야 하는지 첫 줄에
    const billing = (await run([{ alert_status: "warn", prev_status: "ok", health: { ...health, llm_billing: true } }]))[0].json.text;
    expect(billing.split("\n")[0]).toContain("OpenAI 크레딧");
    expect(warn).not.toContain("OpenAI 크레딧");
    expect((await run([{ alert_status: "ok", prev_status: "warn", health: { ...health, status: "ok" } }]))[0].json.text).toContain("정상으로 돌아옴");
    expect(await run([])).toEqual([]);
  });

  it("re-extracts pages after an instruction change only while half the daily budget is left", async () => {
    const L = (await import("../n8n/lib/benefit-lib.cjs")).default;
    const wf = workflows["lgb-collect.json"];
    const n = node(wf, "Prepare page");
    const url = "https://www.lge.co.kr/benefits/exhibitions/detail-PE07020001";
    const text = "카드혜택\n결제일 할인 7% 최대 100만원\n행사기간: 2026.11.1 ~ 2026.11.30";
    const render = { data: { status: 200, finalUrl: url, title: "t", text, links: [], xhr: [], shots: [], productCards: [] } };
    const run = async (tokensToday: number, version: string) => {
      const claimed = { url, source_id: "lge_benefits_hub", existing: [], prev_hash: null, prev_facts: null, last_extracted_at: "2026-11-24T00:00:00Z", extract_version: version };
      const $ = (name: string) => ({
        all: () => (name === "Claim queue" ? [{ json: claimed }] : []),
        first: () => ({ json: name === "Lookups" ? { blacklist: [], card_products: [], tokens_today: tokensToday } : name === "설정" ? { llm_daily_token_budget: 1000000 } : {} }),
      });
      const fn = new Function("$input", "$", `return (async () => {\n${n.parameters.jsCode}\n})()`);
      return (await fn({ all: () => [{ json: render }] }, $))[0].json;
    };
    // 같은 내용이어도 예전 지시 버전이면 다시 추출 — 첫 비교는 내용 해시가 같게 만들고 본다
    const first = await run(0, "old");
    expect(first.route).toBe("llm");
    const waiting = await run(600000, "old");
    expect(waiting.route).toBe("db");
    expect(waiting.skip_reason).toBe("prompt_changed_wait");
    // 새로 추출한 결과에는 지금 지시 버전이 실려 DB 에 저장된다
    expect(node(wf, "Finalize extraction").parameters.jsCode).toContain("extract_version: LGB.EXTRACT_VERSION");
    expect(L.EXTRACT_VERSION).toBeTruthy();
  });

  it("reads event guide blocks by rule and skips the LLM when nothing else is left (이벤트 안내 블록)", async () => {
    const wf = workflows["lgb-collect.json"];
    const n = node(wf, "Prepare page");
    const url = "https://www.lge.co.kr/benefits/exhibitions/detail-PE01015002";
    const blocks = JSON.parse(readFileSync(join(process.cwd(), "tests", "fixtures", "pe01015002-event-blocks.json"), "utf8"));
    const flat = blocks.flatMap((b: any) => [b.title, ...b.pairs.flatMap((p: any) => [p.label + " " + p.value, ...p.items]), ...b.notes]).join("\n");
    const text = ["LG AI 하이드로타워 Max 론칭", flat, "상품 2개", "LG 퓨리케어 AI 오브제컬렉션 하이드로타워 Max", "모델명", "HY850MWA", "판매가", "1,990,000"].join("\n");
    const render = { data: { status: 200, finalUrl: url, title: "t", text, links: [], xhr: [], shots: [], productCards: [], eventBlocks: blocks } };
    // 예전에 LLM 이 같은 블록에서 뽑은 혜택 (근거 인용이 블록 안에 있음) → 규칙 항목으로 대체
    const oldLlm = { program_id: "lgb_pe01015002_launch_benefit", title: "론칭 혜택", status: "ACTIVE",
      payload: { title: "론칭 혜택", eligibility: {}, max_benefit_amount: 30000 }, rules: {}, evidence: [{ field: "max_benefit_amount", ok: true, quote: "멤버십 포인트 3만P 증정" }] };
    const claimed = { url, source_id: "lge_benefits_hub", existing: [oldLlm], prev_hash: null, prev_facts: null, last_extracted_at: null, extract_version: null };
    const $ = (name: string) => ({
      all: () => (name === "Claim queue" ? [{ json: claimed }] : []),
      first: () => ({ json: name === "Lookups" ? { blacklist: [], card_products: [], tokens_today: 0 } : name === "설정" ? { llm_daily_token_budget: 1000000 } : {} }),
    });
    const fn = new Function("$input", "$", `return (async () => {\n${n.parameters.jsCode}\n})()`);
    const res = (await fn({ all: () => [{ json: render }] }, $))[0].json;
    expect(res.route).toBe("db");
    expect(res.skip_reason).toBe("rule_covered");
    const r = JSON.parse(res.result_json);
    expect(r.rule_items.map((x: any) => x.program_id.slice(0, 14))).toEqual(["evt_pe01015002", "evt_pe01015002", "evt_pe01015002"]);
    expect(r.verify.find((v: any) => v.program_id === oldLlm.program_id).verification.checks[0].name).toBe("중복");
  });

  it("falls back to stored_products when a render returns empty productCards, without re-saving stale rows", async () => {
    const wf = workflows["lgb-collect.json"];
    const n = node(wf, "Prepare page");
    const url = "https://www.lge.co.kr/benefits/exhibitions/detail-PE00725003";
    const text = "카드혜택\n결제일 할인 7% 최대 100만원\n행사기간: 2026.11.1 ~ 2026.12.31";
    const render = { data: { status: 200, finalUrl: url, title: "t", text, links: [], xhr: [], shots: [], productCards: [] } };
    const existing = [{
      program_id: "lgb_pe00725003_1", title: "기획전 7% 할인", status: "ACTIVE",
      payload: { title: "기획전 7% 할인", category: "PROMOTION", discount_rate_max: 7, valid_until: "2099-12-31", eligibility: { products: [], conditions: [] } },
      rules: {}, evidence: [{ field: "discount_rate_max", quote: "결제일 할인 7%", ok: true }],
    }];
    const claimed = {
      url, source_id: "lge_benefits_hub", existing, prev_hash: "prev", prev_facts: "same",
      last_extracted_at: "2026-12-02T00:00:00Z", extract_version: "old",
      stored_products: [{ url, model_code: "T873MEE111", product: "REFRIGERATOR", display_name: "LG 냉장고" }],
    };
    const $ = (name: string) => ({
      all: () => (name === "Claim queue" ? [{ json: claimed }] : []),
      first: () => ({ json: name === "Lookups" ? { blacklist: [], card_products: [], tokens_today: 999999999 } : name === "설정" ? { llm_daily_token_budget: 1 } : {} }),
    });
    const fn = new Function("$input", "$", `return (async () => {\n${n.parameters.jsCode}\n})()`);
    const res = (await fn({ all: () => [{ json: render }] }, $))[0].json;
    const r = JSON.parse(res.result_json);
    const v = r.verify.find((x: any) => x.program_id === "lgb_pe00725003_1");
    expect(v.verification.verified).toBe(true);
    expect(v.verification.target_basis).toBe("기획전 상품 목록");
    expect(r.products).toEqual([]);
  });

  it("checks evidence and titleGrounding against page_raw_text in Finalize extraction", async () => {
    const wf = workflows["lgb-collect.json"];
    const n = node(wf, "Finalize extraction");
    const url = "https://www.lge.co.kr/benefits/exhibitions/detail-PE01028013";
    const rawText = "사전예약 단독 5만원 캐시백\n행사기간 2026.11.01 ~ 2099.12.31";
    const prep = {
      url, page_text: "일부 요약 텍스트만 남음", page_raw_text: rawText, trust: "OFFICIAL",
      existing: [], blacklist: [], products: [{ url, model_code: "T873MEE111", product: "REFRIGERATOR" }],
      fresh_products: [], rule_items: [], verify: [], content_hash: "h",
    };
    const benefit = {
      program_id: "lgb_pe01028013_cashback", title: "사전예약 단독 5만원 캐시백", category: "PROMOTION",
      acquisition_type: "DIRECT_ONLINE", channels: ["LGE.COM"], purchase_type: ["LUMP_SUM"],
      target_audience: ["ALL"], benefit_summary: "5만원 캐시백", max_benefit_amount: 50000,
      landing_url: url, valid_from: "2026-11-01", valid_until: "2099-12-31",
      card_offers: [], bundle_rules: [], eligibility: { products: [], excluded: [], conditions: [] },
      evidence: [
        { field: "max_benefit_amount", quote: "사전예약 단독 5만원 캐시백", source: "text" },
        { field: "valid_from", quote: "2026.11.01 ~ 2099.12.31", source: "text" },
        { field: "valid_until", quote: "2026.11.01 ~ 2099.12.31", source: "text" },
      ],
    };
    const llm = { content: [{ type: "text", text: JSON.stringify({ page_status: "ACTIVE", benefits: [benefit] }) }] };
    const $ = (name: string) => ({
      first: () => ({ json: name === "설정" ? { auto_approve: "verified" } : {} }),
      itemMatching: () => ({ json: prep }),
    });
    const fn = new Function("$input", "$", `return (async () => {\n${n.parameters.jsCode}\n})()`);
    const r = JSON.parse((await fn({ all: () => [{ json: llm }] }, $))[0].json.result_json);
    expect(r.products).toEqual([]);
    expect(r.items[0].decision).toBe("AUTO");
  });

});

describe("service API (11/23)", () => {
  it("exports collected data for other projects (GET /webhook/lgb-benefits, X-LGB-Key)", () => {
    const wf = workflows["lgb-api.json"];
    const hook = node(wf, "Benefits export");
    expect(hook.parameters).toMatchObject({ httpMethod: "GET", path: "lgb-benefits", authentication: "headerAuth" });
    expect(hook.credentials).toEqual({ httpHeaderAuth: { id: "__APIKEY__", name: "LGB API key (X-LGB-Key)" } });
    const [q] = out(wf, "Benefits export");
    const sql = node(wf, q).parameters.query;
    // 검증·신선도 기준을 통과한 게시 뷰만 내보내고, 수집 상태를 함께 준다
    expect(sql).toContain("lgb.published_benefits");
    expect(sql).toContain("lgb.collection_health()");
    expect(sql).not.toMatch(/NEEDS_REVIEW|PENDING/);
    // 11/30: 기본은 간결형(schema_version 2), ?format=full 이면 예전 형태 — Shape export 가 고른다
    expect(out(wf, q)).toEqual(["Shape export"]);
    expect(out(wf, "Shape export")).toEqual(["수집 데이터 응답"]);
  });
  it("shows collection health on the status page", () => {
    expect(node(workflows["lgb-api.json"], "Load review list").parameters.query).toContain("'health', lgb.collection_health()");
  });
  it("counts only extract runs in today's skips (discover runs have no key → jsonb_object_agg fails)", () => {
    const sql = node(workflows["lgb-api.json"], "Load review list").parameters.query as string;
    const skips = sql.slice(sql.indexOf("'skips_today'"), sql.indexOf("'tokens_today'"));
    expect(skips).toContain("workflow = 'extract'");
  });
  it("filters Load review list pending rows after taking distinct latest version per program (no ghost pending)", () => {
    const sql = node(workflows["lgb-api.json"], "Load review list").parameters.query as string;
    expect(sql).toMatch(/from\s*\(\s*select\s+distinct\s+on\s*\(\s*program_id\s*\)/i);
  });
  it("runs Self-verify pending node across APPROVE, REJECT, EXPIRE, and KEEP_PENDING items", async () => {
    const wf = workflows["lgb-collect.json"];
    const n = node(wf, "Self-verify pending");
    const chk = (fail: Record<string, string>) => [
      "공식 출처", "숫자 근거", "규칙 검사", "기간", "대상 제품", "받는 조건 원문", "세부 조건", "혜택 값", "제목 근거", "원문 일치",
    ].map((name) => ({ name, ok: !(name in fail), detail: fail[name] || null }));
    const inputs = [
      {
        version_id: 101, program_id: "p_app", trust: "OFFICIAL", url: "https://www.lge.co.kr/benefits/exhibitions/detail-PE1",
        page_products: [], last_fetched_at: "2099-01-01T00:00:00Z", created_at: "2099-01-01T00:00:00Z",
        payload: { title: "현대카드M 18만원", valid_until: "2099-12-31", detail_missing: ["현대카드 홈페이지 참고"], verification: { checks: chk({ "세부 조건": "외부" }) } },
        rules: {}, evidence: [],
      },
      {
        version_id: 102, program_id: "p_rej", trust: "OFFICIAL", url: "https://www.lge.co.kr/benefits/exhibitions/detail-PE1",
        page_products: [], last_fetched_at: "2099-01-01T00:00:00Z", created_at: "2099-01-01T00:00:00Z",
        payload: { title: "값 없음", valid_until: "2099-12-31", verification: { checks: chk({ "혜택 값": "없음" }) } },
        rules: {}, evidence: [],
      },
      {
        version_id: 103, program_id: "p_exp", trust: "OFFICIAL", url: "https://www.lge.co.kr/benefits/exhibitions/detail-PE1",
        page_products: [], last_fetched_at: "2099-01-01T00:00:00Z", created_at: "2099-01-01T00:00:00Z",
        payload: { title: "만료됨", valid_until: "2020-01-01", verification: { checks: chk({ "기간": "종료일 지남" }) } },
        rules: {}, evidence: [],
      },
      {
        version_id: 104, program_id: "p_keep", trust: "OFFICIAL", url: "https://www.lge.co.kr/benefits/exhibitions/detail-PE1",
        page_products: [], last_fetched_at: "2099-01-01T00:00:00Z", created_at: "2099-01-01T00:00:00Z",
        payload: { title: "숫자 미확인", valid_until: "2099-12-31", verification: { checks: chk({ "숫자 근거": "fail" }) } },
        rules: {}, evidence: [],
      },
    ];
    const fn = new Function("$input", `return (async () => {\n${n.parameters.jsCode}\n})()`);
    const outRes = (await fn({ all: () => inputs.map((json) => ({ json })) }))[0].json;
    expect(outRes).toMatchObject({ total: 4, approved: 1, rejected: 1, expired: 1, kept: 1 });
    const rows = JSON.parse(outRes.rows_json);
    expect(rows.map((r: any) => [r.version_id, r.action])).toEqual([[101, "APPROVE"], [102, "REJECT"], [103, "EXPIRE"]]);
  });

  it("wires Google Sheets sync row and tests Prepare sheets sync + Parse sheets response", async () => {
    const wf = workflows["lgb-collect.json"];
    expect(out(wf, "Load sheets snapshot")).toEqual(["Prepare sheets sync"]);
    expect(out(wf, "Prepare sheets sync")).toEqual(["시트 전송 필요?"]);
    expect(out(wf, "시트 전송 필요?", 0)).toEqual(["Google Sheets 전송"]);
    expect(out(wf, "Google Sheets 전송")).toEqual(["Parse sheets response"]);
    expect(out(wf, "Parse sheets response")).toEqual(["Log sheets sync"]);

    const prepNode = node(wf, "Prepare sheets sync");
    const parseNode = node(wf, "Parse sheets response");
    const sampleData = {
      schema_version: 1,
      generated_at: "2026-12-02T05:00:00Z",
      health: { status: "ok" },
      benefits: [],
      bundle_pairs: [],
      card_products: [],
      products: [{ model_code: "86QNED70AEA", display_name: "LG QNED AI", product: "TV", selling_price: 2390000 }],
    };

    const runPrep = async (cfg: Record<string, any>, input: Record<string, any>) => {
      const $ = (name: string) => ({ first: () => ({ json: name === "설정" ? cfg : {} }) });
      const fn = new Function("$input", "$", `return (async () => {\n${prepNode.parameters.jsCode}\n})()`);
      return (await fn({ all: () => [{ json: input }], first: () => ({ json: input }) }, $))[0].json;
    };

    // 1) 웹훅 미설정 시 전송 생략
    const noHook = await runPrep({ sheets_webhook_url: "" }, { data: sampleData, last_hash: null });
    expect(noHook.should_send).toBe(false);
    expect(noHook.skip_reason).toBe("no_webhook");
    expect(noHook.hash).toBeTruthy();

    // 2) 해시 동일 시 전송 생략
    const unchanged = await runPrep(
      { sheets_webhook_url: "https://script.google.com/macros/s/test/exec", sheets_webhook_token: "sec123" },
      { data: sampleData, last_hash: noHook.hash },
    );
    expect(unchanged.should_send).toBe(false);
    expect(unchanged.skip_reason).toBe("unchanged");

    // 3) 해시 변경 시 전송 + payload 생성
    const changed = await runPrep(
      { sheets_webhook_url: "https://script.google.com/macros/s/test/exec", sheets_webhook_token: "sec123" },
      { data: sampleData, last_hash: "different_hash" },
    );
    expect(changed.should_send).toBe(true);
    const body = JSON.parse(changed.payload_json);
    expect(body.token).toBe("sec123");
    expect(body.sheet_order).toEqual(["AI_안내", "요약_현황", "혜택_마스터", "카드_결제조건", "혜택_대상모델", "상품_카탈로그", "번들_짝제품", "모델_결제혜택"]);
    expect(body.sheets.상품_카탈로그.length).toBe(2);

    // 4) force=1 이면 해시 같아도 강제 전송
    const forced = await runPrep(
      { sheets_webhook_url: "https://script.google.com/macros/s/test/exec", sheets_webhook_token: "sec123", force: "1" },
      { data: sampleData, last_hash: noHook.hash },
    );
    expect(forced.should_send).toBe(true);

    // 5) Parse sheets response: 정상 JSON, 오류 JSON, HTML 오류 (토큰 마스킹 포함)
    const runParse = async (respJson: Record<string, any>) => {
      const $ = (name: string) => ({
        first: () => ({
          json:
            name === "Prepare sheets sync"
              ? { hash: changed.hash, row_counts_json: changed.row_counts_json }
              : name === "설정"
                ? { sheets_webhook_token: "sec123" }
                : {},
        }),
      });
      const fn = new Function("$input", "$", `return (async () => {\n${parseNode.parameters.jsCode}\n})()`);
      return (await fn({ all: () => [{ json: respJson }], first: () => ({ json: respJson }) }, $))[0].json;
    };

    const okRes = await runParse({ ok: true, hash: changed.hash });
    expect(okRes).toMatchObject({ ok: true, skipped: false, error: "" });

    const errJson = await runParse({ ok: false, error: "인증 토큰 불일치 sec123" });
    expect(errJson.ok).toBe(false);
    expect(errJson.error).not.toContain("sec123");
    expect(errJson.error).toContain("***");

    const htmlErr = await runParse({ data: "<html><title>Error 403</title></html>" });
    expect(htmlErr.ok).toBe(false);
    expect(htmlErr.error).toContain("Error 403");
  });
});

