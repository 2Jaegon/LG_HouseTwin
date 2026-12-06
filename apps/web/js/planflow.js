// 벽면 맞춤가구 패널의 시작 흐름: 범위 → 벽 → 가전 여러 개 → 배치안 미리보기 → 적용 (docs/builtin-layout/PROGRESS.md 2026-12-03)
// 배치안은 서버 규칙 엔진(/assembly/plans)이 만든다. 하우니·레퍼런스·AI 없이. 카드를 누르면 미리보기만, '이 배치안 적용'을 눌러야 저장.
// 여기는 상태 → HTML (순수 함수, node 테스트용)과 상태 바꾸기만. 서버 호출·3D는 wallrun.js가 한다.
import { editorHtml, zoneSummaryHtml } from "./kitchenarea.js";

const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);

export const SCOPES = [
  ["kitchen", "주방 전체 꾸미기", "고른 벽에서 시작해 같은 주방의 다른 벽도 써요"],
  ["wall", "벽 한 면 꾸미기", "고른 벽에만 놓아요. 다른 벽과 그쪽 물건은 그대로예요"],
];
export const APP_CATS = [
  ["refrigerator", "냉장고"], ["kimchi_refrigerator", "김치냉장고"], ["dishwasher", "식기세척기"], ["cooktop", "인덕션"],
];
const ROLE_KO = { tall: "냉장고장", sink: "싱크대", dishwasher: "식기세척기", cooktop: "인덕션" };

/** 새 흐름 상태. 가전 목록(skus)은 범위·벽을 바꿔도 남는다 */
export function newFlow(pre = {}) { // pre: 온보딩에서 고른 구매 예정 가전 {skus, cat}
  // walls: 주방 전체에서 직접 고른 벽 (null = 자동), clear: 치우고 계산할 스캔 가구, area: 다시 계산하는 동안에도 보여 줄 마지막 벽·가구 목록
  return { scope: null, wall_id: null, skus: [...(pre.skus || [])], cat: pre.cat || "refrigerator", q: "", plans: null, busy: false, error: null, previewId: null, requestSeq: 0,
    walls: null, clear: [], area: null, zone: undefined, ka: null, status: null };
}

const reset = (fs) => { fs.plans = null; fs.previewId = null; fs.error = null; fs.busy = false; fs.status = null; fs.requestSeq = (fs.requestSeq || 0) + 1; };
/** 범위·벽을 바꾸면 배치안만 지운다 (고른 가전은 그대로) */
export function setScope(fs, scope) {
  if (fs.scope === scope) return false;
  fs.scope = scope; fs.walls = null; fs.clear = []; fs.area = null; fs.ka = null; reset(fs);
  return true;
}
export function setWall(fs, wid) {
  if (!fs.scope || fs.wall_id === wid) return false;
  fs.wall_id = wid; fs.walls = null; fs.area = null; fs.ka = null; reset(fs); // 시작 벽을 바꾸면 쓸 벽은 다시 자동. 치우기로 고른 가구는 그대로
  return true;
}
const areaOf = (fs) => fs.plans && fs.plans.scope === "kitchen"
  ? { auto: fs.plans.walls_auto || fs.plans.walls_allowed || [], allowed: fs.plans.walls_allowed || [], items: fs.plans.items || [] } : fs.area;
/** 주방 전체에서 쓸 벽 켜고 끄기. 시작 벽은 늘 쓴다. 바뀌면 배치안을 지운다 (부르는 쪽이 다시 계산) */
export function toggleWall(fs, wid) {
  if (fs.scope !== "kitchen" || !fs.wall_id || wid === fs.wall_id) return false;
  const a = areaOf(fs);
  const cur = new Set(fs.walls || a?.allowed || [fs.wall_id]);
  if (cur.has(wid)) cur.delete(wid); else cur.add(wid);
  cur.add(fs.wall_id);
  fs.walls = [...cur].sort();
  fs.area = a && { ...a, allowed: fs.walls }; reset(fs);
  return true;
}
/** 벽 앞 스캔 가구 유지 ↔ 치우기. 치우기는 숨기기라 되돌릴 수 있다 */
export function toggleClear(fs, oid) {
  if (fs.scope !== "kitchen" || !oid) return false;
  const a = areaOf(fs);
  fs.clear = fs.clear.includes(oid) ? fs.clear.filter((x) => x !== oid) : [...fs.clear, oid].sort();
  fs.area = a && { ...a, items: a.items.map((i) => (i.id === oid ? { ...i, cleared: fs.clear.includes(oid), blocks: 0 } : i)) }; reset(fs);
  return true;
}
export function addSku(fs, sku) {
  if (!sku || fs.skus.includes(sku)) return false;
  fs.skus = [...fs.skus, sku]; reset(fs);
  return true;
}
export function dropSku(fs, sku) {
  if (!fs.skus.includes(sku)) return false;
  fs.skus = fs.skus.filter((s) => s !== sku); reset(fs);
  return true;
}
/** 서버에 보낼 요청 (고른 SKU 전부, 고른 순서대로) */
export function planRequest(fs) {
  const req = { scope: fs.scope, wall_id: fs.wall_id, skus: [...fs.skus] };
  if (fs.scope === "kitchen" && fs.walls) req.walls = [...fs.walls];
  if (fs.scope === "kitchen" && fs.clear?.length) req.clear = [...fs.clear];
  return req;
}
export const runLabel = (scope) => (scope === "wall" ? "이 벽 배치안 보기" : "주방 전체 배치안 보기");
export const samePlanRequest = (fs, req) => fs.scope === req.scope && fs.wall_id === req.wall_id
  && JSON.stringify(fs.skus) === JSON.stringify(req.skus)
  && JSON.stringify(planRequest(fs).walls) === JSON.stringify(req.walls) && JSON.stringify(planRequest(fs).clear) === JSON.stringify(req.clear);
/** ['수납장', '수납장', '거실장'] → '수납장 2개, 거실장' */
export function countKo(labels) {
  const n = new Map();
  for (const x of labels) n.set(x, (n.get(x) || 0) + 1);
  return [...n].map(([k, v]) => (v > 1 ? `${k} ${v}개` : k)).join(", ");
}

const appsList = (apps) => [...(apps.fridges || []), apps.dishwasher, apps.cooktop].filter((a) => a && a.sku).map((a) => a.sku);

function cardHtml(c, fs, h, partial) {
  const on = fs.previewId === c.id;
  const previewable = c.can_preview !== false, applicable = c.can_apply !== false;
  const walls = c.walls.map((w) => `벽 ${h.wallNo(w.wall_id)}: ${w.roles.map((r) => ROLE_KO[r]).join("·") || "수납장"}`).join(" / ")
    + (c.island ? (c.layout === "peninsula" ? " / 반도형 작업대" : " / 아일랜드") : "");
  return `<article class="pfl-card${on ? " on" : ""}${partial ? " part" : ""}" ${previewable ? `data-pf-card="${esc(c.id)}" tabindex="0" role="button" aria-pressed="${on}"` : 'role="group"'}>
    <header><b>${esc(c.layout_ko)}</b><span class="pfl-walls">${esc(walls)}</span></header>
    <ul class="pfl-apps">${appsList(c.apps).map((s) => `<li>${esc(h.nameOf(s))}</li>`).join("")}</ul>
    ${c.unplaced.length ? `<ul class="pfl-un">${c.unplaced.map((u) => `<li><b>${esc(h.nameOf(u.sku))}</b> 빠짐 <small>${esc(u.why)}</small></li>`).join("")}</ul>` : ""}
    ${c.replaces.map((r) => `<p class="pfl-rep">${esc(r.label)}</p>`).join("")}
    ${c.notes.map((n) => `<p class="pfl-note">${esc(n)}</p>`).join("")}
    ${c.checks.length ? `<details><summary>확인 필요 ${c.checks.length}개</summary><ul class="pfl-checks">${c.checks.map((x) => `<li>${esc(x)}</li>`).join("")}</ul></details>` : `<p class="pfl-note">배치 기준을 비교한 안이에요. 실제 설치 조건은 별도 확인해 주세요</p>`}
    ${on ? `<div class="re-acts">${applicable ? `<button class="primary small" data-pf-apply="${esc(c.id)}">${partial ? "일부만 넣은 이 안 적용" : c.clears?.length ? `${esc(countKo(c.clears.map((x) => x.label)))} 치우고 이 안 적용` : "이 배치안 적용"}</button>` : '<p class="pfl-note">적용 전 추가 확인이 필요한 배치 초안이에요</p>'}<button class="ghost small" data-pf-off>미리보기 끄기</button></div>`
      : previewable ? `<p class="pfl-tap">누르면 3D로 미리 봐요</p>` : ""}
  </article>`;
}

/** 흐름 전체 HTML. h: {nameOf(sku), wallNo(wall_id), products(cat) → [{sku,name,color}], product(sku)} */
export function flowHtml(fs, h) {
  const scope = `<section class="pfl-step"><h4>어디까지 설계할까요?</h4><div class="pfl-scopes">${SCOPES.map(([v, t, d]) =>
    `<button class="pfl-scope${fs.scope === v ? " on" : ""}" data-pf-scope="${v}" aria-pressed="${fs.scope === v}"><b>${t}</b><small>${d}</small></button>`).join("")}</div></section>`;
  const manual = `<p class="pfl-manual"><button class="link" data-pf-manual>배치안 없이 벽 하나를 직접 고칠래요</button></p>`;
  const wall = `<section class="pfl-step"><h4>벽 고르기</h4>${fs.wall_id
    ? `<p class="pfl-on">벽 ${h.wallNo(fs.wall_id)}을 골랐어요 <small>다른 벽을 누르면 바꿔요</small></p>`
    : `<p>3D에서 ${fs.scope === "wall" ? "꾸밀 벽" : "주방을 시작할 벽"}을 눌러 주세요. 누르기만 해서는 아무것도 바뀌지 않아요.</p>`}</section>`;
  const list = h.products(fs.cat).filter((p) => !fs.q || `${p.name} ${p.sku}`.toLowerCase().includes(fs.q.toLowerCase()));
  const placed = h.placed?.() || [];
  const existing = placed.length ? `<section class="pfl-step"><h4>배치한 냉장고로 장 만들기</h4><p>벽 가까이에 놓인 냉장고예요. 고른 제품이 있는 벽에서 시작해요.</p><ul class="pfl-list pfl-existing">${placed.map((p) => `<li><span><b>${esc(p.name)}</b><small>${esc(p.sku)} · 벽 ${p.wallNo} · 벽 기준 중심 ${Math.round(p.s).toLocaleString("ko-KR")} mm</small></span><button class="primary small" data-pf-existing="${esc(p.id)}">이 제품으로 설계</button></li>`).join("")}</ul></section>` : "";
  const apps = `<section class="pfl-step"><h4>놓을 가전 먼저 선택 <small>여러 개 고를 수 있어요</small></h4>
    <div class="re-chips" role="tablist">${APP_CATS.map(([c, t]) => `<button class="re-chip${fs.cat === c ? " on" : ""}" data-pf-cat="${c}" role="tab" aria-selected="${fs.cat === c}">${t}</button>`).join("")}</div>
    <input type="search" class="pfl-q" id="pfQ" placeholder="모델명·모델 번호 검색" value="${esc(fs.q)}" aria-label="가전 모델 검색">
    <ul class="pfl-list">${list.slice(0, 30).map((p) => { const got = fs.skus.includes(p.sku); return `<li><span>${esc(p.name)}<small>${esc(p.sku)}${p.color ? ` · ${esc(p.color)}` : ""}</small></span>
      <button class="${got ? "ghost" : "primary"} small" data-pf-${got ? "drop" : "add"}="${esc(p.sku)}">${got ? "빼기" : "+ 넣기"}</button></li>`; }).join("") || `<li class="pfl-empty">맞는 모델이 없어요</li>`}</ul>
    <div class="pfl-picked"><b>선택한 가전 ${fs.skus.length}개</b>${fs.skus.length ? `<ul>${fs.skus.map((s) => { const p = h.product(s); return `<li><span>${esc(p?.name || s)}<small>${esc(s)}${p?.color ? ` · ${esc(p.color)}` : ""}</small></span><button class="ghost small" data-pf-drop="${esc(s)}" aria-label="${esc(p?.name || s)} 빼기">빼기</button></li>`; }).join("")}</ul>`
      : `<p class="hint-sm">장을 맞출 제품을 먼저 골라 주세요. 선택 전에는 장을 만들지 않아요.</p>`}</div></section>`;
  const ready = fs.scope && fs.wall_id && fs.skus.length;
  // 주방 영역: 배치안을 만들기 전에 그린다 (zone === undefined 는 아직 못 읽음)
  const room = fs.scope === "kitchen" && fs.wall_id && h.room?.();
  const zone = !room ? "" : fs.zone === undefined
    ? (fs.zoneError ? `<div class="ka-sum"><p class="pfl-err" role="alert">주방 영역을 읽지 못했어요: ${esc(fs.zoneError)}</p><button class="ghost small" data-ka-retry>다시 읽기</button></div>` : "")
    : fs.ka ? editorHtml(fs.ka, room) : zoneSummaryHtml(fs.zone, fs.busy);
  const run = `<section class="pfl-step"><h4>선택한 가전에 맞는 배치안</h4>${zone}<button class="primary" data-pf-run ${!ready || fs.busy || fs.ka ? "disabled" : ""}>${fs.busy ? "만드는 중…" : runLabel(fs.scope)}</button>
    ${!ready ? `<p class="hint-sm">벽을 먼저 골라 주세요</p>` : ""}${fs.scope === "kitchen" && fs.wall_id ? areaHtml(fs, h) : ""}${fs.status ? statusHtml(fs.status, h) : ""}${plansHtml(fs, h)}</section>`;
  const choose = existing ? `<details class="pfl-catalog"${fs.skus.length ? " open" : ""}><summary>새로 놓을 가전 선택</summary>${apps}</details>` : apps;
  return `<div class="pfl">${existing}${choose}${fs.skus.length ? scope + (fs.scope ? wall + run : "") : ""}${manual}</div>`;
}

/** 주방 전체: 쓸 벽 칩 + 벽 앞 스캔 가구 유지/치우기. 배치안을 한 번 계산한 뒤부터 보인다 */
export function areaHtml(fs, h) {
  const a = areaOf(fs);
  if (!a) return "";
  const on = new Set(fs.walls || a.allowed);
  const all = h.allWalls?.() || [...new Set([...a.auto, ...a.allowed])];
  const chips = all.map((w) => {
    const start = w === fs.wall_id;
    return `<button class="re-chip${on.has(w) ? " on" : ""}" data-pf-wall-toggle="${esc(w)}" aria-pressed="${on.has(w)}"${start || fs.busy ? " disabled" : ""}>벽 ${h.wallNo(w)}${start ? " (시작)" : ""}</button>`;
  }).join("");
  const picked = a.items.filter((i) => i.cleared).length;
  const items = a.items.map((i) => `<li><span>${esc(i.label)}<small>${i.cleared ? "치우기로 골랐어요" : i.blocks ? `배치안 ${i.blocks}개를 막아요` : "그대로 둬요"}</small></span>
    <button class="${i.cleared ? "ghost" : i.blocks ? "primary" : "ghost"} small" data-pf-clear="${esc(i.id)}" aria-pressed="${!!i.cleared}"${fs.busy ? " disabled" : ""}>${i.cleared ? "되돌리기" : "치우기"}</button></li>`).join("");
  return `<div class="pfl-area"><p class="pfl-sub"><b>쓸 벽</b> <small>켜고 끄면 다시 계산해요</small></p><div class="re-chips">${chips}</div>
    ${a.items.length ? `<p class="pfl-sub"><b>벽 앞 가구${picked ? ` · 치우기로 고른 가구 ${picked}개` : ""}</b> <small>치우기는 지우지 않고 숨겨요. '가구 치우기'에서 다시 보이게 할 수 있어요</small></p><ul class="pfl-list pfl-items">${items}</ul>` : ""}</div>`;
}

export function plansHtml(fs, h) {
  if (fs.error) return `<p class="pfl-err">${esc(fs.error)}</p>`;
  const r = fs.plans;
  if (!r) return "";
  const np = r.not_placed.length ? `<div class="pfl-np"><b>배치하지 않은 모델</b><ul>${r.not_placed.map((x) => `<li>${esc(h.nameOf(x.sku))} <small>${esc(x.why)}</small></li>`).join("")}</ul></div>` : "";
  const note = r.note ? `<p class="pfl-msg">${esc(r.note)}</p>` : "";
  const exList = `<ul class="pfl-ex">${r.excluded.map((x) => `<li><b>${esc(x.layout_ko)}</b> ${esc(x.why)}</li>`).join("")}</ul>`;
  const oneWall = r.scope === "kitchen" && ["legacy", "review"].includes(r.source);
  const ex = !r.excluded.length ? "" : !r.candidates.length || oneWall ? exList
    : `<details class="pfl-part pfl-exd"><summary>뺀 형태 ${r.excluded.length}개 <small>왜 안 되는지 보기</small></summary>${exList}</details>`;
  const draft = oneWall ? `<p class="pfl-draft"><span class="kit-tag check">주방 전체 검토 미완료 · 한 면 초안</span> 주방 전체 배치안을 계산하지 못해 벽 한 면에만 놓은 초안이에요. 다른 벽·형태는 아직 보지 않았어요.</p>` : "";
  const cards = r.candidates.map((c) => cardHtml(c, fs, h, false)).join("");
  const part = r.partial.length ? `<details class="pfl-part"${r.candidates.length ? "" : " open"}><summary>일부 가전만 넣은 안 ${r.partial.length}개 <small>고른 가전이 다 들어가지 않아요</small></summary>${r.partial.map((c) => cardHtml(c, fs, h, true)).join("")}</details>` : "";
  const cp = r.clear_plans || [];
  const clearPart = cp.length ? `<details class="pfl-part pfl-clear"${r.candidates.length ? "" : " open"}><summary>치우면 되는 안 ${cp.length}개 <small>벽 앞 스캔 가구를 숨기고 놓아요</small></summary>${cp.map((c) => cardHtml(c, fs, h, false)).join("")}</details>` : "";
  const work = (r.work_plans || []).length ? `<details class="pfl-part"${r.candidates.length ? "" : " open"}><summary>공사 검토안 ${r.work_plans.length}개</summary>${r.work_plans.map(c => cardHtml({ ...c, can_apply: false }, fs, h, false)).join("")}</details>` : "";
  const adjustments = (r.adjustments || []).map(c => `<article class="pfl-card part" role="group" aria-label="조건 조정안">
    <header><b>${esc(c.layout_ko)}</b><span class="kit-tag check">배치 위치 미확정 · 조정 필요</span></header>
    <p>선택한 제품을 유지한 검토안이에요. 실제 배치·설치 가능으로 판정한 결과가 아니에요.</p>
    <ol class="pfl-apps">${(c.requested_skus || []).map(s => `<li>${esc(h.nameOf(s))}</li>`).join("")}</ol>
    <ul class="pfl-un">${(c.blocking || []).map(s => `<li>${esc(s)}</li>`).join("")}</ul>
    <ol>${(c.actions || []).map(s => `<li>${esc(s)}</li>`).join("")}</ol></article>`).join("");
  const head = `<p class="pfl-count">배치안 ${r.candidates.length}개${adjustments ? ` · 조정안 ${r.adjustments.length}개` : ""}${r.scope === "kitchen" ? ` · 쓸 수 있는 벽 ${r.walls_allowed.map((w) => h.wallNo(w)).join("·")}${r.walls_from === "zone" ? " (그린 주방 영역)" : r.walls_from === "picked" ? " (직접 고른 벽)" : ""}` : ""}</p>`;
  return `${head}${draft}${np}${note}${ex}<div class="pfl-cards">${cards}</div>${clearPart}${part}${work}${adjustments}`;
}

/** 카드 id로 카드 찾기 (전체·일부 둘 다) */
export function findPlan(fs, id) {
  const r = fs.plans;
  const c = (r && [...r.candidates, ...(r.clear_plans || []), ...r.partial, ...(r.work_plans || [])].find((c) => c.id === id)) || null;
  return c && (r.work_plans || []).includes(c) ? { ...c, can_apply: false } : c;
}

const STATE_KO = {
  shown: ["3D 표시 완료", "ok"],
  loading: ["위치 계산 완료 · 3D 모델 불러오는 중", "check"],
  box: ["위치 계산 완료 · 3D 모델을 못 불러와 치수 상자로 표시", "check"],
  none: ["배치하지 못함", "no"],
};
/** 고른 가전마다 상태. placements = 미리보기 장면, missing = {sku: 못 놓은 까닭}, models = {sku: "ok"|"fail"|"loading"} */
export function productStatus(skus, placements, missing = {}, models = {}) {
  return skus.map((sku) => {
    const placed = placements.some((p) => p.sku === sku && !p.cab);
    if (!placed) return { sku, state: "none", why: missing[sku] || "이 배치안에 들어가지 않았어요" };
    const m = models[sku];
    return { sku, state: m === "ok" ? "shown" : m === "fail" ? "box" : "loading", why: null };
  });
}
export function statusHtml(list, h) {
  return `<div class="pfl-st" aria-live="polite"><p class="pfl-sub"><b>고른 가전 상태</b> <small>미리보기 기준</small></p><ul>${list.map((x) => {
    const [label, tone] = STATE_KO[x.state];
    return `<li class="st-${x.state}"><span>${esc(h.nameOf(x.sku))}<small>${esc(x.sku)}</small></span><span class="kit-tag ${tone}">${label}</span>${x.why ? `<small class="pfl-why">${esc(x.why)}</small>` : ""}</li>`;
  }).join("")}</ul></div>`;
}
