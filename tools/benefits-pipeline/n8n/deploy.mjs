// 로컬 n8n 에 워크플로우 3개를 등록(있으면 덮어쓰기)하고 활성화한다.
//   npm run deploy            (= node n8n/build.mjs && node n8n/deploy.mjs)
//   node n8n/deploy.mjs --no-activate   등록만
//   node n8n/deploy.mjs --reset-settings  n8n 화면에서 바꾼 "설정" 노드 값을 코드 기본값으로 되돌림 (기본은 화면 값 유지)
//
// .env 에서 읽는 값
//   N8N_URL                 기본 http://127.0.0.1:5678
//   N8N_API_KEY             n8n Settings → n8n API 에서 만든 키 (필수)
//   LGB_OPENAI_CRED_NAME    워크플로우에 연결할 기존 OpenAI 자격증명 이름 (기본 "OpenAI account")
//   OPENAI_API_KEY          값이 있으면 "LGB OpenAI" 자격증명을 만들어(또는 갱신해) 그걸 쓴다
//   POSTGRES_PASSWORD       "LGB Postgres" 자격증명 비밀번호 (기본 lgb-local)
//   LGB_API_KEY             서비스용 API(추천·카드 순위) 헤더 X-LGB-Key 값. 없으면 만들어 .env 에 추가
//   SLACK_WEB_HOOK          값이 있으면 "설정" 노드의 slack_webhook_url 을 이 값으로 (화면 값보다 우선). 로그에는 찍지 않음
// 워크플로우는 이름으로 찾는다. 이름을 바꾸면 새로 만들어진다.
import { readFileSync, existsSync, appendFileSync } from "node:fs";
import { randomBytes } from "node:crypto";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const here = dirname(fileURLToPath(import.meta.url));
const root = join(here, "..");
const env = { ...loadEnv(join(root, ".env")), ...process.env };
const BASE = (env.N8N_URL || "http://127.0.0.1:5678").replace(/\/$/, "") + "/api/v1";
const KEY = env.N8N_API_KEY;
const activate = !process.argv.includes("--no-activate");
if (!KEY) fail(".env 에 N8N_API_KEY 가 없습니다 (n8n → Settings → n8n API 에서 만들기)");

function loadEnv(file) {
  if (!existsSync(file)) return {};
  const out = {};
  for (const line of readFileSync(file, "utf8").split(/\r?\n/)) {
    const m = line.match(/^\s*([A-Z0-9_]+)\s*=\s*(.*)\s*$/);
    if (m) out[m[1]] = m[2].replace(/^["']|["']$/g, "");
  }
  return out;
}
function fail(msg) { console.error("✗ " + msg); process.exit(1); }

async function api(method, path, body) {
  const res = await fetch(BASE + path, {
    method,
    headers: { "X-N8N-API-KEY": KEY, "content-type": "application/json", accept: "application/json" },
    body: body ? JSON.stringify(body) : undefined,
  });
  const text = await res.text();
  if (!res.ok) throw new Error(`${method} ${path} → ${res.status} ${text.slice(0, 400)}`);
  return text ? JSON.parse(text) : {};
}
async function listAll(path) {
  const items = [];
  let cursor = "";
  do {
    const sep = path.includes("?") ? "&" : "?";
    const r = await api("GET", `${path}${sep}limit=100${cursor ? "&cursor=" + encodeURIComponent(cursor) : ""}`);
    items.push(...(r.data || []));
    cursor = r.nextCursor || "";
  } while (cursor);
  return items;
}

// ---------- 자격증명
async function upsertCredential(existing, name, type, data) {
  const found = existing.find((c) => c.name === name && c.type === type);
  if (found) {
    await api("PATCH", `/credentials/${found.id}`, { name, type, data });
    console.log(`  자격증명 갱신: ${name} (${found.id})`);
    return { id: found.id, name };
  }
  const created = await api("POST", "/credentials", { name, type, data });
  console.log(`  자격증명 생성: ${name} (${created.id})`);
  return { id: created.id, name };
}

async function credentials() {
  const existing = await listAll("/credentials");
  const pg = await upsertCredential(existing, "LGB Postgres", "postgres", {
    host: "lgb-postgres", port: 5432, database: "lgb", user: "lgb",
    password: env.POSTGRES_PASSWORD || "lgb-local", ssl: "disable", allowUnauthorizedCerts: false, sshTunnel: false,
  });
  let openai;
  if (env.OPENAI_API_KEY) {
    openai = await upsertCredential(existing, "LGB OpenAI", "openAiApi", { apiKey: env.OPENAI_API_KEY });
  } else {
    const want = env.LGB_OPENAI_CRED_NAME || "OpenAI account";
    const found = existing.find((c) => c.type === "openAiApi" && c.name === want);
    if (!found) {
      const names = existing.filter((c) => c.type === "openAiApi").map((c) => c.name);
      fail(`OpenAI 자격증명 "${want}" 이 없습니다. 있는 것: ${names.join(", ") || "없음"} — .env 의 LGB_OPENAI_CRED_NAME 또는 OPENAI_API_KEY 를 지정하세요`);
    }
    openai = { id: found.id, name: found.name };
    console.log(`  기존 OpenAI 자격증명 사용: ${found.name} (${found.id})`);
  }
  let apiKey = env.LGB_API_KEY;
  if (!apiKey) {
    apiKey = randomBytes(24).toString("hex");
    appendFileSync(join(root, ".env"), ["", "# 서비스용 API 키 (헤더 X-LGB-Key). deploy.mjs 가 만듦", "LGB_API_KEY=" + apiKey, ""].join("\n"));
    console.log("  LGB_API_KEY 를 새로 만들어 .env 에 추가했습니다");
  }
  const apiCred = await upsertCredential(existing, "LGB API key (X-LGB-Key)", "httpHeaderAuth", { name: "X-LGB-Key", value: apiKey });
  return { pg, openai, apiCred };
}

// ---------- 워크플로우
function load(file, creds, errorWorkflowId) {
  let s = readFileSync(join(here, "workflows", file), "utf8");
  s = s.replaceAll("__PG__", creds.pg.id).replaceAll("__OPENAI__", creds.openai.id).replaceAll("__OPENAI_NAME__", creds.openai.name)
    .replaceAll("__APIKEY__", creds.apiCred.id);
  const wf = JSON.parse(s);
  if (errorWorkflowId) wf.settings.errorWorkflow = errorWorkflowId;
  return wf;
}

// n8n 화면에서 바꾼 "설정" 노드 값은 배포해도 유지한다.
// 새 코드에 있는 항목만 옮기고(이름이 같은 것), 새로 생긴 항목은 코드 기본값을 쓴다. --reset-settings 면 기본값으로 덮어쓴다.
const resetSettings = process.argv.includes("--reset-settings");
function keepSettings(newWf, oldWf) {
  const kept = [];
  if (resetSettings || !oldWf) return kept;
  const oldNode = (oldWf.nodes || []).find((n) => n.name === "설정");
  const newNode = (newWf.nodes || []).find((n) => n.name === "설정");
  const oldList = oldNode && oldNode.parameters && oldNode.parameters.assignments && oldNode.parameters.assignments.assignments;
  const newList = newNode && newNode.parameters && newNode.parameters.assignments && newNode.parameters.assignments.assignments;
  if (!oldList || !newList) return kept;
  for (const a of newList) {
    const o = oldList.find((x) => x.name === a.name);
    if (o && JSON.stringify(o.value) !== JSON.stringify(a.value)) {
      a.value = o.value;
      kept.push(`${a.name}=${/token|key|webhook/i.test(a.name) ? "(비밀값)" : JSON.stringify(o.value)}`);
    }
  }
  return kept;
}

// .env 의 SLACK_WEB_HOOK → "설정" 노드 slack_webhook_url (그 항목이 있는 워크플로우만)
const SLACK = String(env.SLACK_WEB_HOOK || "").trim();
if (SLACK && !/^https:\/\/hooks\.slack\.com\/services\//.test(SLACK)) fail(".env 의 SLACK_WEB_HOOK 이 Slack 웹훅 주소(https://hooks.slack.com/services/…)가 아닙니다");
function applySlack(wf) {
  const n = (wf.nodes || []).find((x) => x.name === "설정");
  const a = n && n.parameters && n.parameters.assignments && n.parameters.assignments.assignments.find((x) => x.name === "slack_webhook_url");
  if (!SLACK || !a) return false;
  a.value = SLACK;
  return true;
}

// .env 의 SHEETS_WEBHOOK_URL / SHEETS_WEBHOOK_TOKEN → "설정" 노드 (비밀값은 로그에 찍지 않음)
const SHEETS_URL = String(env.SHEETS_WEBHOOK_URL || "").trim();
const SHEETS_TOKEN = String(env.SHEETS_WEBHOOK_TOKEN || "").trim();
if (SHEETS_URL && !/^https:\/\//.test(SHEETS_URL)) fail(".env 의 SHEETS_WEBHOOK_URL 이 https:// 주소가 아닙니다");
function applySheets(wf) {
  const n = (wf.nodes || []).find((x) => x.name === "설정");
  const list = n && n.parameters && n.parameters.assignments && n.parameters.assignments.assignments;
  if (!list) return false;
  let changed = false;
  const u = list.find((x) => x.name === "sheets_webhook_url");
  const t = list.find((x) => x.name === "sheets_webhook_token");
  if (SHEETS_URL && u) { u.value = SHEETS_URL; changed = true; }
  if (SHEETS_TOKEN && t) { t.value = SHEETS_TOKEN; changed = true; }
  return changed;
}

async function upsertWorkflow(existing, wf) {
  const found = existing.find((w) => w.name === wf.name);
  if (found) {
    const current = await api("GET", `/workflows/${found.id}`);
    const kept = keepSettings(wf, current);
    if (kept.length) console.log(`  설정 유지: ${kept.join(", ")}`);
  }
  if (applySlack(wf)) console.log("  Slack 웹훅: .env SLACK_WEB_HOOK 적용");
  if (applySheets(wf)) console.log("  Sheets 웹훅: .env SHEETS_WEBHOOK 설정 적용");
  const body = { name: wf.name, nodes: wf.nodes, connections: wf.connections, settings: wf.settings };
  if (found) {
    await api("PUT", `/workflows/${found.id}`, body);
    console.log(`  워크플로우 갱신: ${wf.name} (${found.id})`);
    return found.id;
  }
  const created = await api("POST", "/workflows", body);
  console.log(`  워크플로우 생성: ${wf.name} (${created.id})`);
  return created.id;
}

console.log(`n8n: ${BASE}`);
const creds = await credentials();
const existing = await listAll("/workflows");
const errId = await upsertWorkflow(existing, load("lgb-error.json", creds));
const ids = [];
for (const f of ["lgb-api.json", "lgb-collect.json"]) ids.push(await upsertWorkflow(existing, load(f, creds, errId)));
if (activate) {
  for (const id of ids) {
    await api("POST", `/workflows/${id}/activate`);
    console.log(`  활성화: ${id}`);
  }
}
console.log("완료");
