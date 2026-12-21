// n8n 워크플로우 JSON 생성기 (단순화 구성: 워크플로우 3개).
//   npm run build   (= node n8n/build.mjs)
// lib/benefit-lib.cjs + entries.js 의 각 구간을 Code 노드에 인라인해서 workflows/*.json 으로 쓴다.
// Code 로직은 tests/lib.test.ts 로 테스트하고, 워크플로우 JSON 은 이 스크립트로만 고친다.
//
//   LGB 수집   : 트리거 3개(발견 09·13·19시 / 추출 3분 / 링크 점검 06시) + 수동 실행 웹훅
//                → 작업 표시 → 설정 → 작업 분기 → 각 줄
//   LGB API    : 검토 화면(GET) · 검토 처리(POST) · 카드 순위(POST) 웹훅
//   LGB 오류   : 다른 워크플로우 실패 알림
//
// 환경변수($env)는 쓰지 않는다. 바꿀 값은 각 워크플로우의 "설정" 노드에 있다.
// 자격증명 id 는 자리표시자(__PG__, __OPENAI__)이고 n8n/deploy.mjs 가 실제 id 로 바꿔 넣는다.
import { readFileSync, writeFileSync, mkdirSync, readdirSync, unlinkSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { createHash } from "node:crypto";

const here = dirname(fileURLToPath(import.meta.url));
const LIB = readFileSync(join(here, "lib/benefit-lib.cjs"), "utf8");
const RENDER = readFileSync(join(here, "browserless/render.js"), "utf8");
const STATUS_PAGE = readFileSync(join(here, "pages/status.html"), "utf8");
const ENTRIES = Object.fromEntries(
  readFileSync(join(here, "entries.js"), "utf8")
    .split(/^\/\/@@ /m)
    .slice(1)
    .map((chunk) => {
      const nl = chunk.indexOf("\n");
      return [chunk.slice(0, nl).trim(), chunk.slice(nl + 1).trim()];
    }),
);

// 모델별 최신 상품 정보 + 상품 상세 '구매 혜택 안내'의 결제 혜택(8일 안에 다시 확인된 것만, 시트·API 공통)
const PRODUCTS_JSON =
  "coalesce((select jsonb_agg(to_jsonb(p) || jsonb_build_object('payment_benefits',\n" +
  "      (select jsonb_build_object('url', m.url, 'seen_at', m.seen_at, 'rows', m.rows) from lgb.model_payment_benefits m\n" +
  "        where m.model_code = p.model_code and m.seen_at > now() - interval '8 days')) order by p.model_code)\n" +
  "    from lgb.products_latest p), '[]'::jsonb)";

export const PG_CRED = { postgres: { id: "__PG__", name: "LGB Postgres" } };
export const OPENAI_CRED = { openAiApi: { id: "__OPENAI__", name: "__OPENAI_NAME__" } };
// 서비스가 부르는 API(추천·카드 순위)는 헤더 X-LGB-Key 가 맞아야 응답한다 (deploy.mjs 가 .env 의 LGB_API_KEY 로 자격증명을 만듦)
export const API_KEY_CRED = { httpHeaderAuth: { id: "__APIKEY__", name: "LGB API key (X-LGB-Key)" } };

// 설정 기본값 (로컬 n8n 5678 + docker/local-n8n.compose.yml 기준)
const SETTINGS = {
  browserless_url: "http://lgb-browserless:3000",
  browserless_token: "lgb-local-token",
  llm_model: "gpt-5.4-nano",       // 가장 싼 모델. 정확도가 부족하면 gpt-5.4-mini
  llm_vision_model: "gpt-5.4-mini", // 이미지 페이지(글에 금액 없음)만 쓰는 모델. nano 는 한글 이미지 판독이 자주 틀림(11/30). 비우면 llm_model
  llm_reasoning: "",                // 비우면 추론 끔 (low/medium 은 토큰이 더 든다)
  llm_daily_token_budget: 1000000,  // 하루(KST) LLM 토큰 상한 (11/24 30만 → 100만, 약 $0.4/일). 넘으면 다음 날로 미룸. 0 이면 무제한
  llm_max_input_chars: 40000,       // 페이지 본문을 이 길이까지만 보냄
  auto_approve: "verified",        // verified: 엄격 검증 통과한 혜택만 자동 게시(나머지 검증 대기, 렌더마다 재검증) · all: 전부 등록 · on: 예전 기준 · off: 전부 사람 검토
  review_base_url: "http://localhost:5678",
  slack_webhook_url: "",
  sheets_webhook_url: "",
  sheets_webhook_token: "",
};

// 결정적 id (재생성해도 diff 가 작게)
const sid = (s) => {
  const h = createHash("sha1").update(s).digest("hex");
  return `${h.slice(0, 8)}-${h.slice(8, 12)}-${h.slice(12, 16)}-${h.slice(16, 20)}-${h.slice(20, 32)}`;
};

function code(entry, extra = {}) {
  if (!ENTRIES[entry]) throw new Error(`entries.js 에 //@@ ${entry} 가 없습니다`);
  const prelude = [
    "// ===== benefit-lib.cjs (자동 인라인, 직접 수정 금지: n8n/lib 에서 수정 후 npm run build) =====",
    LIB,
    ...Object.entries(extra).map(([k, v]) => `const ${k} = ${JSON.stringify(v)};`),
    `// ===== entry: ${entry} =====`,
  ].join("\n");
  return `${prelude}\n${ENTRIES[entry]}\n`;
}

class WF {
  constructor(name) {
    this.name = name;
    this.nodes = [];
    this.connections = {};
    this.x = 0;
    this.y = 300;
  }
  // 새 줄(row)을 시작한다: x 를 처음으로, y 를 지정
  row(y, x = 0) { this.x = x; this.y = y; }
  add(name, type, typeVersion, parameters, more = {}) {
    const { y = this.y, x, ...rest } = more;
    if (x != null) this.x = x; else this.x += 240;
    this.nodes.push({ id: sid(this.name + "/" + name), name, type, typeVersion, position: [this.x, y], parameters, ...rest });
    return name;
  }
  link(from, to, outputIndex = 0) {
    const c = (this.connections[from] ??= { main: [] });
    while (c.main.length <= outputIndex) c.main.push([]);
    c.main[outputIndex].push({ node: to, type: "main", index: 0 });
  }
  chain(...names) {
    for (let i = 0; i < names.length - 1; i++) this.link(names[i], names[i + 1]);
  }
  toJSON() {
    return {
      name: this.name,
      nodes: this.nodes,
      connections: this.connections,
      settings: { executionOrder: "v1", timezone: "Asia/Seoul", saveDataErrorExecution: "all", saveDataSuccessExecution: "all", saveManualExecutions: true },
    };
  }
}

// ---------- 공용 노드 팩토리
const cron = (w, name, expr, more) =>
  w.add(name, "n8n-nodes-base.scheduleTrigger", 1.2, { rule: { interval: [{ field: "cronExpression", expression: expr }] } }, more);

const setNode = (w, name, values, more = {}, includeOtherFields = false) =>
  w.add(name, "n8n-nodes-base.set", 3.4, {
    assignments: {
      assignments: Object.entries(values).map(([k, v]) => ({
        id: sid(w.name + name + k), name: k, value: v, type: typeof v === "number" ? "number" : "string",
      })),
    },
    ...(includeOtherFields ? { includeOtherFields: true } : {}),
    options: {},
  }, more);

const settingsNode = (w, more) => setNode(w, "설정", SETTINGS, more, true);

const pg = (w, name, query, params, more = {}) =>
  w.add(name, "n8n-nodes-base.postgres", 2.5,
    { operation: "executeQuery", query, options: params ? { queryReplacement: params } : {} },
    { credentials: PG_CRED, ...more });

const js = (w, name, entry, extra, more = {}) =>
  w.add(name, "n8n-nodes-base.code", 2, { mode: "runOnceForAllItems", jsCode: code(entry, extra) }, more);

const ifEq = (w, name, left, value, more) => w.add(name, "n8n-nodes-base.if", 2, {
  conditions: {
    options: { caseSensitive: true, leftValue: "", typeValidation: "loose" },
    conditions: [{ id: sid(w.name + name + "-cond"), leftValue: left, rightValue: value, operator: { type: "string", operation: "equals" } }],
    combinator: "and",
  },
  options: {},
}, more);

const ifNotEmpty = (w, name, left, more) => w.add(name, "n8n-nodes-base.if", 2, {
  conditions: {
    options: { caseSensitive: true, leftValue: "", typeValidation: "loose" },
    conditions: [{ id: sid(w.name + name + "-cond"), leftValue: left, rightValue: "", operator: { type: "string", operation: "notEmpty", singleValue: true } }],
    combinator: "and",
  },
  options: {},
}, more);

// 렌더는 Loop Over Items(1건) → Browserless → 3초 대기 → 다음 건 으로 '순차' 실행한다.
// (HTTP 노드의 batching 은 요청 시작 간격만 벌릴 뿐 앞 요청 완료를 기다리지 않아, 대상 사이트·Browserless 에 동시 요청이 몰린다)
// 반환: 루프 노드 이름 (입력 = 루프, 완료 출력 = 0번)
function render(w, prefix) {
  const loop = w.add(prefix + "렌더 루프", "n8n-nodes-base.splitInBatches", 3, { batchSize: 1, options: {} });
  const http = w.add(prefix + "렌더 (Browserless)", "n8n-nodes-base.httpRequest", 4.2, {
    method: "POST",
    url: "={{ $('설정').first().json.browserless_url }}/function?token={{ $('설정').first().json.browserless_token }}&timeout=150000",
    sendBody: true,
    specifyBody: "json",
    jsonBody: "={{ JSON.stringify($json.render_request) }}",
    options: { timeout: 180000, response: { response: { neverError: true } } },
  }, { onError: "continueRegularOutput", retryOnFail: true, maxTries: 2, waitBetweenTries: 5000, y: w.y + 160 });
  const wait = w.add(prefix + "3초 대기", "n8n-nodes-base.wait", 1.1, { amount: 3, unit: "seconds" },
    { webhookId: sid(w.name + prefix + "wait"), y: w.y + 160 });
  w.x -= 240;
  w.link(loop, http, 1);
  w.link(http, wait);
  w.link(wait, loop);
  return loop;
}

// Slack: 설정에 웹훅 URL 이 있을 때만 보낸다. 입력 item 의 text 를 보낸다.
function slack(w, label, more = {}) {
  const has = ifNotEmpty(w, "Slack 있음? (" + label + ")", "={{ $('설정').first().json.slack_webhook_url }}", more);
  const send = w.add("Slack 전송 (" + label + ")", "n8n-nodes-base.httpRequest", 4.2, {
    method: "POST",
    url: "={{ $('설정').first().json.slack_webhook_url }}",
    sendBody: true,
    specifyBody: "json",
    jsonBody: "={{ JSON.stringify({ text: $json.text, unfurl_links: false, unfurl_media: false }) }}",
    options: {},
  }, { onError: "continueRegularOutput", ...more });
  w.link(has, send, 0);
  return has;
}

// ---------- LGB 수집
function collect() {
  const w = new WF("LGB 수집 (발견·추출·점검·만료)");

  // 트리거 → 작업 표시
  w.row(0, -720);
  const tD = cron(w, "발견 09·13·19시", "0 9,13,19 * * *", { y: 0 });
  const jD = setNode(w, "작업: 발견", { job: "discover" }, { y: 0 });
  // 발견이 실패한 허브만 15분마다 다시 (정규 발견·추출과 겹치지 않게 어긋난 시각, 최대 3번 — db/025 retry_hubs)
  w.row(-160, -720);
  const tR = cron(w, "발견 재시도 15분마다", "11,27,43,59 * * * *");
  const jR = setNode(w, "작업: 발견 재시도", { job: "discover", retry: "1" });
  w.row(160, -720);
  const tE = cron(w, "추출 4분마다", "2-58/4 * * * *");
  const jE = setNode(w, "작업: 추출", { job: "extract" });
  w.row(320, -720);
  const tH = cron(w, "링크 점검 06시", "0 6 * * *");
  const jH = setNode(w, "작업: 점검", { job: "health" });
  w.row(480, -720);
  const tS = cron(w, "시트 동기화 매시 정각", "0 * * * *");
  const jS = setNode(w, "작업: 시트 동기화", { job: "sheets" });
  w.row(640, -720);
  const tW = w.add("수동 실행 (웹훅)", "n8n-nodes-base.webhook", 2,
    { httpMethod: "GET", path: "lgb-run", responseMode: "onReceived", options: {} },
    { webhookId: sid("lgb-run") });
  // GET /webhook/lgb-run?job=discover|extract|health|sheets  (force=1 이면 시각·해시와 관계없이 강제 실행)
  const jW = setNode(w, "작업: 웹훅 지정", { job: "={{ $json.query.job || 'extract' }}", force: "={{ $json.query.force || '' }}" });
  w.chain(tD, jD); w.chain(tR, jR); w.chain(tE, jE); w.chain(tH, jH); w.chain(tS, jS); w.chain(tW, jW);

  w.row(240, -240);
  const st = settingsNode(w);
  const sw = w.add("작업 분기", "n8n-nodes-base.switch", 3.2, {
    rules: {
      values: [["discover", "발견"], ["extract", "추출"], ["health", "점검"], ["sheets", "시트 동기화"]].map(([v, label]) => ({
        conditions: {
          options: { caseSensitive: true, leftValue: "", typeValidation: "strict" },
          conditions: [{ id: sid("job-" + v), leftValue: "={{ $json.job }}", rightValue: v, operator: { type: "string", operation: "equals" } }],
          combinator: "and",
        },
        renameOutput: true,
        outputKey: label,
      })),
    },
    options: {},
  });
  for (const j of [jD, jR, jE, jH, jS, jW]) w.link(j, st);
  w.link(st, sw);

  // 줄 1: 발견 (허브 → 상세 URL → url_queue)
  w.row(-200, 240);
  const hubs = pg(w, "Due hubs",
    "select id, url, link_pattern from lgb.due_hubs() where $2 = ''\n" +
    "union\n" +
    "select id, url, link_pattern from lgb.sources where $1 <> '' and active and kind in ('HUB','NEWS')\n" +
    "union\n" +
    "select id, url, link_pattern from lgb.retry_hubs() where $2 <> '';",
    "={{ [ $('설정').first().json.force || '', $('설정').first().json.retry || '' ] }}");
  const dReq = js(w, "발견 렌더 요청", "make-render-request", { RENDER_CODE: RENDER, SHOTS: false, MORE: true });
  const dLoop = render(w, "발견 ");
  const links = js(w, "Extract links", "extract-links");
  const enq = pg(w, "Enqueue URLs", "select * from lgb.enqueue_urls($1::jsonb);", "={{ [ $json.rows_json ] }}");
  const gone = pg(w, "Mark disappeared",
    "select lgb.mark_disappeared(array(select jsonb_array_elements_text($1::jsonb))) as disappeared;",
    "={{ [ $('Extract links').first().json.source_ids_json ] }}");
  // 발견 결과를 수집 기록에 남긴다 → 수집 상태가 '발견 0건·허브 실패·발견 멈춤'을 '확인 필요'로 본다 (022)
  const dlog = pg(w, "Log discovery", "select lgb.log_discovery($1::jsonb) as id;",
    "={{ [ JSON.stringify({ retry: !!$('설정').first().json.retry, hubs: $('Extract links').first().json.hubs, found: $('Extract links').first().json.found, failed: $('Extract links').first().json.failed, empty_hubs: $('Extract links').first().json.empty_hubs, inserted: $('Enqueue URLs').first().json.inserted, seen: $('Enqueue URLs').first().json.seen, disappeared: $json.disappeared }) ] }}");
  w.link(sw, hubs, 0);
  w.chain(hubs, dReq, dLoop);
  w.link(dLoop, links, 0);
  w.chain(links, enq, gone, dlog);

  // 줄 2: 추출 (만료 정리 → 큐 5건 → 렌더 → 변경 시 OpenAI → 근거 검증 → 저장 → 검토 알림)
  w.row(240, 240);
  const sweep = pg(w, "Sweep expiry", "select * from lgb.sweep_expiry();");
  const look = pg(w, "Lookups",
    "select (select coalesce(jsonb_agg(jsonb_build_object('pattern', pattern, 'reason', reason)), '[]'::jsonb) from lgb.blacklist_patterns where active) as blacklist,\n" +
    "       (select coalesce(jsonb_agg(jsonb_build_object('id', id, 'issuer', issuer, 'name', name)), '[]'::jsonb) from lgb.card_products) as card_products,\n" +
    "       lgb.llm_tokens_today() as tokens_today,\n" +
    "       -- 다품목 혜택가이드 = LGE.COM 다품목 혜택관 고정 주소의 최근 14일 상품 목록(탭 전체). 대상을 '다품목 혜택가이드' 로 넘기는 혜택이 쓴다 (12/03)\n" +
    "       (select coalesce(jsonb_agg(jsonb_build_object('model_code', pp.model_code, 'product', pp.product) order by pp.model_code), '[]'::jsonb)\n" +
    "          from lgb.page_products pp where pp.url = 'https://www.lge.co.kr/benefits/exhibitions/multiple-products'\n" +
    "           and pp.seen_at > now() - interval '14 days') as guide_products,\n" +
    "       -- 같은 내용의 다른 주소(12/03): 내용 해시 → 대표 주소 {url, n}. 게시 혜택이 있는 주소 중 혜택 수(n, 대기열 existing 과 같은 셈)가\n" +
    "       --  가장 많은 것, 같으면 짧은 주소. 상품 상세는 해시가 번들·결제 혜택만이라 제외\n" +
    "       (select coalesce(jsonb_object_agg(t.content_hash, jsonb_build_object('url', t.url, 'n', t.n)), '{}'::jsonb) from (\n" +
    "          select distinct on (q.content_hash) q.content_hash, q.url,\n" +
    "                 (select count(distinct v.program_id) from lgb.benefit_programs p join lgb.benefit_versions v on v.program_id = p.id\n" +
    "                   where p.source_url = q.url and v.status <> 'REJECTED') as n\n" +
    "            from lgb.url_queue q\n" +
    "           where q.content_hash is not null and q.status <> 'gone' and coalesce(q.source_id, '') not like 'lge_pdp%'\n" +
    "             and exists (select 1 from lgb.published_benefits pb where pb.source_url = q.url)\n" +
    "           order by q.content_hash, n desc, length(q.url), q.url) t) as twins;",
    null, { executeOnce: true });
  const claim = pg(w, "Claim queue", "select * from lgb.claim_queue(2);");
  const eReq = js(w, "추출 렌더 요청", "make-render-request", { RENDER_CODE: RENDER, SHOTS: true, MORE: false });
  const eLoop = render(w, "추출 ");
  const prep = js(w, "Prepare page", "prepare-page");
  const needs = ifEq(w, "LLM 필요?", "={{ $json.route }}", "llm");
  const openai = w.add("OpenAI 추출", "n8n-nodes-base.httpRequest", 4.2, {
    method: "POST",
    url: "https://api.openai.com/v1/responses",
    authentication: "predefinedCredentialType",
    nodeCredentialType: "openAiApi",
    sendBody: true,
    specifyBody: "json",
    jsonBody: "={{ JSON.stringify($json.llm_body) }}",
    options: { timeout: 300000, response: { response: { neverError: true } } },
  }, { y: 160, credentials: OPENAI_CRED, onError: "continueRegularOutput", retryOnFail: true, maxTries: 3, waitBetweenTries: 5000 });
  const fin = js(w, "Finalize extraction", "finalize-extraction", {}, { y: 160 });
  // 이미지 페이지의 판독문(두 번째 읽기)을 대기열에 먼저 남긴다 (027 with_image_text)
  // 페이지 제목(기획전 이름)도 대기열에 남긴다 (033 with_page_title)
  const apply = pg(w, "Apply result", "select * from lgb.apply_page_result(lgb.with_page_title(lgb.with_image_text($1::jsonb)));", "={{ [ $json.result_json ] }}");
  w.link(sw, sweep, 1);
  w.chain(sweep, look, claim, eReq, eLoop);
  w.link(eLoop, prep, 0);
  w.chain(prep, needs);
  w.link(needs, openai, 0);
  w.link(needs, apply, 1);
  w.chain(openai, fin, apply);
  // 수집 상태 알림 (곁가지): 상태가 바뀔 때·확인 필요가 6시간 넘게 이어질 때만 행이 나온다 (018)
  w.row(440, 480);
  const loadPending = pg(w, "Load pending",
    "select v.id as version_id, v.program_id, v.payload, v.rules, v.evidence, v.trust,\n" +
    "       v.created_at, bp.source_url as url, q.last_fetched_at,\n" +
    "       coalesce((select jsonb_agg(to_jsonb(pp)) from lgb.page_products pp where pp.url = bp.source_url), '[]'::jsonb) as page_products\n" +
    "  from (select distinct on (program_id) *\n" +
    "          from lgb.benefit_versions\n" +
    "         where status <> 'REJECTED'\n" +
    "         order by program_id, created_at desc, id desc) v\n" +
    "  join lgb.benefit_programs bp on bp.id = v.program_id\n" +
    "  left join lgb.url_queue q on q.url = bp.source_url\n" +
    " where v.status = 'NEEDS_REVIEW'\n" +
    " order by v.created_at desc, v.id desc\n" +
    " limit 500;");
  const selfVer = js(w, "Self-verify pending", "self-verify-pending");
  const applySelf = pg(w, "Apply self-verification", "select lgb.apply_self_verification($1::jsonb);", "={{ [ $json.rows_json ] }}");
  const selfChanged = ifNotEmpty(w, "자체검증 변경?",
    "={{ (Number(($json.apply_self_verification && $json.apply_self_verification.approved) || 0) + Number(($json.apply_self_verification && $json.apply_self_verification.rejected) || 0) + Number(($json.apply_self_verification && $json.apply_self_verification.expired) || 0)) > 0 ? 'changed' : '' }}");
  w.link(sweep, loadPending);
  w.chain(loadPending, selfVer, applySelf, selfChanged);
  w.row(560, 480);
  const hAlert = pg(w, "Health alert", "select * from lgb.health_alert();", null, { onError: "continueRegularOutput" });
  const hAlertMsg = js(w, "Health alert message", "health-alert-message");
  const sHa = slack(w, "수집 상태");
  w.link(sweep, hAlert);
  w.chain(hAlert, hAlertMsg, sHa);

  // 줄 3: 링크 점검
  w.row(640, 240);
  const tg = pg(w, "Health targets", "select url from lgb.health_targets;");
  const hReq = js(w, "점검 렌더 요청", "make-render-request", { RENDER_CODE: RENDER, SHOTS: false, MORE: false });
  const hLoop = render(w, "점검 ");
  const cls = js(w, "Classify", "classify-health");
  const rec = pg(w, "Record health", "select * from lgb.record_health($1::jsonb);", "={{ [ $json.rows_json ] }}");
  const hMsg = js(w, "Health message", "health-message");
  const sH = slack(w, "점검");
  w.link(sw, tg, 2);
  w.chain(tg, hReq, hLoop);
  w.link(hLoop, cls, 0);
  w.chain(cls, rec, hMsg, sH);

  // 줄 4: Google Sheets 자동 동기화 (매시 정각 + 추출/자체검증 변경 시 + ?job=sheets)
  w.row(840, 240);
  const sheetsSnap = pg(w, "Load sheets snapshot",
    "select jsonb_build_object(\n" +
    "  'schema_version', 1,\n" +
    "  'generated_at', now(),\n" +
    "  'health', lgb.collection_health(),\n" +
    "  'benefits', coalesce((select jsonb_agg(jsonb_build_object(\n" +
    "      'version_id', pb.version_id, 'program_id', pb.program_id, 'category', pb.category, 'acquisition_type', pb.acquisition_type,\n" +
    "      'title', pb.payload->>'title', 'valid_from', pb.valid_from::text, 'valid_until', pb.valid_until::text, 'status', pb.status,\n" +
    "      'trust', pb.trust, 'source_url', pb.source_url, 'seen_at', pb.seen_at, 'last_verified_at', pb.last_verified_at,\n" +
    "      'page_title', (select q.page_title from lgb.url_queue q where q.url = pb.source_url),\n" +
    "      'payload', pb.payload, 'rules', pb.rules, 'evidence', b.evidence) order by pb.program_id)\n" +
    "    from lgb.published_benefits pb join lgb.benefit_versions b on b.id = pb.version_id), '[]'::jsonb),\n" +
    "  'bundle_pairs', coalesce((select jsonb_agg(to_jsonb(bp) order by bp.main_model, bp.partner_model) from lgb.bundle_pairs bp\n" +
    "                   where bp.seen_at > now() - interval '2 days' and bp.main_price is not null and bp.partner_price is not null), '[]'::jsonb),\n" +
    "  'card_products', coalesce((select jsonb_agg(to_jsonb(c) order by c.id) from lgb.card_products c), '[]'::jsonb),\n" +
    "  'products', " + PRODUCTS_JSON + "\n" +
    ") as data,\n" +
    "(select content_hash from lgb.sheets_sync_runs where ok and not skipped order by id desc limit 1) as last_hash;",
    null, { executeOnce: true, alwaysOutputData: true, onError: "continueRegularOutput" });
  const prepSheets = js(w, "Prepare sheets sync", "prepare-sheets-sync");
  const needSheets = ifEq(w, "시트 전송 필요?", "={{ String($json.should_send) }}", "true");
  const postSheets = w.add("Google Sheets 전송", "n8n-nodes-base.httpRequest", 4.2, {
    method: "POST",
    url: "={{ $('설정').first().json.sheets_webhook_url }}",
    sendBody: true,
    specifyBody: "json",
    jsonBody: "={{ $json.payload_json }}",
    options: { timeout: 120000, redirect: { redirect: { followRedirects: true } }, response: { response: { neverError: true } } },
  }, { onError: "continueRegularOutput", retryOnFail: true, maxTries: 2, waitBetweenTries: 5000 });
  const parseSheets = js(w, "Parse sheets response", "parse-sheets-response");
  const logSheets = pg(w, "Log sheets sync",
    "insert into lgb.sheets_sync_runs (content_hash, ok, skipped, row_counts, error) values ($1, $2::boolean, $3::boolean, $4::jsonb, nullif($5, '')) returning id;",
    "={{ [ $json.hash, $json.ok, $json.skipped, $json.row_counts_json, $json.error || '' ] }}",
    { onError: "continueRegularOutput" });
  w.link(sw, sheetsSnap, 3);
  w.link(apply, sheetsSnap);
  w.link(selfChanged, sheetsSnap, 0);
  w.chain(sheetsSnap, prepSheets, needSheets);
  w.link(needSheets, postSheets, 0);
  w.chain(postSheets, parseSheets, logSheets);
  return w;
}

// ---------- LGB API (수집 데이터 + 현황 페이지)
function api() {
  // 이름은 예전 그대로 둔다: deploy.mjs 가 이름으로 기존 워크플로우를 찾아 갱신한다 (바꾸면 새로 만들어져 웹훅이 겹침)
  const w = new WF("LGB API (검토·카드 순위)");
  const respondHtml = (name) => w.add(name, "n8n-nodes-base.respondToWebhook", 1.1, {
    respondWith: "text", responseBody: "={{ $json.html }}",
    options: { responseHeaders: { entries: [{ name: "Content-Type", value: "text/html; charset=utf-8" }] } },
  });

  // 현황 페이지 (수집 상태 + 수집한 혜택 목록, 읽기 전용): GET /webhook/lgb-review-list
  w.row(0);
  const hook4 = w.add("Review list", "n8n-nodes-base.webhook", 2,
    { httpMethod: "GET", path: "lgb-review-list", responseMode: "responseNode", options: {} }, { webhookId: sid("lgb-review-list") });
  // 현황 페이지 데이터: 통계 1행 + 검증 대기(혜택마다 최신 버전) + 게시 중
  const listSql =
    "select 'stats' as kind, null::bigint as id, null::text as status, null::text as reason, null::text as updated_at,\n" +
    "       null::jsonb as payload, null::jsonb as rules, null::jsonb as evidence,\n" +
    "       jsonb_build_object(\n" +
    "         'now', to_char(now() at time zone 'Asia/Seoul', 'YYYY-MM-DD HH24:MI'),\n" +
    "         'health', lgb.collection_health(),\n" +
    "         'queue', (select jsonb_object_agg(status, n) from (select status, count(*) n from lgb.url_queue group by 1) q),\n" +
    "         'products', (select count(*) from lgb.page_products),\n" +
    "         'skips_today', (select coalesce(jsonb_object_agg(k, n), '{}'::jsonb) from (select coalesce(detail->>'skip_reason', case when detail ? 'usage' and detail->'usage' <> 'null'::jsonb then 'llm' else detail->>'action' end) k, count(*) n\n" +
    "                          from lgb.crawl_runs where workflow = 'extract' and (created_at at time zone 'Asia/Seoul')::date = (now() at time zone 'Asia/Seoul')::date group by 1) z),\n" +
    "         'tokens_today', (select coalesce(sum((detail->'usage'->>'total_tokens')::int), 0) from lgb.crawl_runs\n" +
    "                           where (created_at at time zone 'Asia/Seoul')::date = (now() at time zone 'Asia/Seoul')::date),\n" +
    "         'errors', (select coalesce(jsonb_agg(jsonb_build_object('url', url, 'err', left(last_error, 160))), '[]'::jsonb)\n" +
    "                      from (select url, last_error from lgb.url_queue where last_error is not null and status = 'error' order by last_fetched_at desc nulls last limit 5) e)\n" +
    "       ) as data\n" +
    "union all\n" +
    "select 'pending', v.id, v.status, v.review_reason,\n" +
    "       to_char(v.created_at at time zone 'Asia/Seoul', 'MM-DD HH24:MI'), v.payload, v.rules, v.evidence,\n" +
    "       jsonb_build_object('trust', v.trust, 'models', (select coalesce(jsonb_agg(jsonb_build_object('model_code', pp.model_code, 'display_name', pp.display_name, 'product', pp.product, 'selling_price', pp.selling_price, 'coupon_amount', pp.coupon_amount, 'last_benefit_price', pp.last_benefit_price, 'flags', pp.flags)), '[]'::jsonb) from lgb.page_products pp where pp.url = (select bp.source_url from lgb.benefit_programs bp where bp.id = v.program_id)))\n" +
    "  from (select distinct on (program_id) *\n" +
    "          from lgb.benefit_versions\n" +
    "         where status <> 'REJECTED'\n" +
    "         order by program_id, created_at desc, id desc) v\n" +
    " where v.status = 'NEEDS_REVIEW' and v.review_status = 'PENDING'\n" +
    "union all\n" +
    "select 'published', v.version_id, v.status, null, to_char(v.last_verified_at at time zone 'Asia/Seoul', 'MM-DD HH24:MI'),\n" +
    "       v.payload, v.rules, b.evidence, jsonb_build_object('trust', b.trust, 'models', (select coalesce(jsonb_agg(jsonb_build_object('model_code', pp.model_code, 'display_name', pp.display_name, 'product', pp.product, 'selling_price', pp.selling_price, 'coupon_amount', pp.coupon_amount, 'last_benefit_price', pp.last_benefit_price, 'flags', pp.flags)), '[]'::jsonb) from lgb.page_products pp where pp.url = v.source_url))\n" +
    "  from lgb.published_benefits v join lgb.benefit_versions b on b.id = v.version_id;";
  const list = pg(w, "Load review list", listSql, null, { alwaysOutputData: true });
  const listPage = js(w, "Review list page", "review-list", { STATUS_PAGE });
  w.chain(hook4, list, listPage, respondHtml("현황 페이지 응답"));

  // 다른 프로젝트용 수집 데이터: GET /webhook/lgb-benefits  (X-LGB-Key). 기본 간결형, ?format=full 예전 형태, ?include=products,models — 필드 설명은 docs/data-contract.md
  //  게시 뷰(엄격 검증 통과 + 원문 확인 시각 신선 + 기간 안)만 내보낸다. 검증 대기는 내보내지 않는다.
  w.row(200);
  const hook8 = w.add("Benefits export", "n8n-nodes-base.webhook", 2,
    { httpMethod: "GET", path: "lgb-benefits", responseMode: "responseNode", authentication: "headerAuth", options: {} },
    { webhookId: sid("lgb-benefits"), credentials: API_KEY_CRED });
  const expQ = pg(w, "Load export",
    "select jsonb_build_object(\n" +
    "  'schema_version', 1,\n" +
    "  'generated_at', now(),\n" +
    "  'health', lgb.collection_health(),\n" +
    "  'benefits', coalesce((select jsonb_agg(jsonb_build_object(\n" +
    "      'version_id', pb.version_id, 'program_id', pb.program_id, 'category', pb.category, 'acquisition_type', pb.acquisition_type,\n" +
    "      'title', pb.payload->>'title', 'valid_from', pb.valid_from::text, 'valid_until', pb.valid_until::text, 'status', pb.status,\n" +
    "      'trust', pb.trust, 'source_url', pb.source_url, 'seen_at', pb.seen_at, 'last_verified_at', pb.last_verified_at,\n" +
    "      'page_title', (select q.page_title from lgb.url_queue q where q.url = pb.source_url),\n" +
    "      'payload', pb.payload, 'rules', pb.rules, 'evidence', b.evidence) order by pb.program_id)\n" +
    "    from lgb.published_benefits pb join lgb.benefit_versions b on b.id = pb.version_id), '[]'::jsonb),\n" +
    "  -- 상품 상세의 번들 짝 제품: 2일 안에 다시 확인됐고 번들가가 둘 다 있는 것만\n" +
    "  'bundle_pairs', coalesce((select jsonb_agg(to_jsonb(bp) order by bp.main_model, bp.partner_model) from lgb.bundle_pairs bp\n" +
    "                   where bp.seen_at > now() - interval '2 days' and bp.main_price is not null and bp.partner_price is not null), '[]'::jsonb),\n" +
    "  'card_products', coalesce((select jsonb_agg(to_jsonb(c) order by c.id) from lgb.card_products c), '[]'::jsonb),\n" +
    "  'products', case when $1 = 'products' then " + PRODUCTS_JSON + " end\n" +
    ") as data;",
    "={{ [ String($json.query.include || '').split(',').includes('products') ? 'products' : '' ] }}", { alwaysOutputData: true, onError: "continueRegularOutput" });
  const shape = js(w, "Shape export", "shape-export");
  const expResp = w.add("수집 데이터 응답", "n8n-nodes-base.respondToWebhook", 1.1,
    { respondWith: "json", responseBody: "={{ JSON.stringify($json.body) }}",
      options: { responseCode: "={{ $json.status || 200 }}" } });
  w.chain(hook8, expQ, shape, expResp);

  return w;
}

// ---------- LGB 오류 알림
function errors() {
  const w = new WF("LGB 오류 알림");
  const t = w.add("On error", "n8n-nodes-base.errorTrigger", 1, {});
  const st = settingsNode(w);
  const msg = js(w, "Error message", "error-message");
  w.chain(t, st, msg, slack(w, "오류"));
  return w;
}

const out = join(here, "workflows");
mkdirSync(out, { recursive: true });
for (const f of readdirSync(out)) if (/^lgb-.*\.json$/.test(f)) unlinkSync(join(out, f)); // 예전 생성물 정리
const all = { "lgb-collect": collect(), "lgb-api": api(), "lgb-error": errors() };
for (const [file, wf] of Object.entries(all)) {
  writeFileSync(join(out, `${file}.json`), JSON.stringify(wf.toJSON(), null, 2) + "\n");
}
console.log(`wrote ${Object.keys(all).length} workflows to ${out}`);
