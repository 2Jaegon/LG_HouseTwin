// 벽면 맞춤가구 패널의 시작 흐름: 범위 → 벽 → 가전 여러 개 → 배치안 미리보기 → 적용 (docs/builtin-layout/PROGRESS.md 2026-12-03)
// 배치안은 서버 규칙 엔진(/assembly/plans)이 만든다. 하우니·레퍼런스·AI 없이. 카드를 누르면 미리보기만, '이 배치안 적용'을 눌러야 저장.
// 여기는 상태 → HTML (순수 함수, node 테스트용)과 상태 바꾸기만. 서버 호출·3D는 wallrun.js가 한다.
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
  return { scope: null, wall_id: null, skus: [...(pre.skus || [])], cat: pre.cat || "refrigerator", q: "", plans: null, busy: false, error: null, previewId: null };
}

const reset = (fs) => { fs.plans = null; fs.previewId = null; fs.error = null; };
/** 범위·벽을 바꾸면 배치안만 지운다 (고른 가전은 그대로) */
export function setScope(fs, scope) {
  if (fs.scope === scope) return false;
  fs.scope = scope; reset(fs);
  return true;
}
export function setWall(fs, wid) {
  if (!fs.scope || fs.wall_id === wid) return false;
  fs.wall_id = wid; reset(fs);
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
  return { scope: fs.scope, wall_id: fs.wall_id, skus: [...fs.skus] };
}
export const runLabel = (scope) => (scope === "wall" ? "이 벽 배치안 보기" : "주방 전체 배치안 보기");

const appsList = (apps) => [...(apps.fridges || []), apps.dishwasher, apps.cooktop].filter((a) => a && a.sku).map((a) => a.sku);

function cardHtml(c, fs, h, partial) {
  const on = fs.previewId === c.id;
  const walls = c.walls.map((w) => `벽 ${h.wallNo(w.wall_id)}: ${w.roles.map((r) => ROLE_KO[r]).join("·") || "수납장"}`).join(" / ")
    + (c.island ? (c.layout === "peninsula" ? " / 반도형 작업대" : " / 아일랜드") : "");
  return `<article class="pfl-card${on ? " on" : ""}${partial ? " part" : ""}" data-pf-card="${esc(c.id)}" tabindex="0" role="button" aria-pressed="${on}">
    <header><b>${esc(c.layout_ko)}</b><span class="pfl-walls">${esc(walls)}</span></header>
    <ul class="pfl-apps">${appsList(c.apps).map((s) => `<li>${esc(h.nameOf(s))}</li>`).join("")}</ul>
    ${c.unplaced.length ? `<ul class="pfl-un">${c.unplaced.map((u) => `<li><b>${esc(h.nameOf(u.sku))}</b> 빠짐 <small>${esc(u.why)}</small></li>`).join("")}</ul>` : ""}
    ${c.replaces.map((r) => `<p class="pfl-rep">${esc(r.label)}</p>`).join("")}
    ${c.notes.map((n) => `<p class="pfl-note">${esc(n)}</p>`).join("")}
    ${c.checks.length ? `<details><summary>확인 필요 ${c.checks.length}개</summary><ul class="pfl-checks">${c.checks.map((x) => `<li>${esc(x)}</li>`).join("")}</ul></details>` : `<p class="pfl-note">확인 필요한 조건이 없어요</p>`}
    ${on ? `<div class="re-acts"><button class="primary small" data-pf-apply="${esc(c.id)}">${partial ? "일부만 넣은 이 안 적용" : "이 배치안 적용"}</button><button class="ghost small" data-pf-off>미리보기 끄기</button></div>`
      : `<p class="pfl-tap">누르면 3D로 미리 봐요</p>`}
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
  const run = `<section class="pfl-step"><h4>선택한 가전에 맞는 배치안</h4><button class="primary" data-pf-run ${!ready || fs.busy ? "disabled" : ""}>${fs.busy ? "만드는 중…" : runLabel(fs.scope)}</button>
    ${!ready ? `<p class="hint-sm">벽을 먼저 골라 주세요</p>` : ""}${plansHtml(fs, h)}</section>`;
  const choose = existing ? `<details class="pfl-catalog"${fs.skus.length ? " open" : ""}><summary>새로 놓을 가전 선택</summary>${apps}</details>` : apps;
  return `<div class="pfl">${existing}${choose}${fs.skus.length ? scope + (fs.scope ? wall + run : "") : ""}${manual}</div>`;
}

export function plansHtml(fs, h) {
  if (fs.error) return `<p class="pfl-err">${esc(fs.error)}</p>`;
  const r = fs.plans;
  if (!r) return "";
  const np = r.not_placed.length ? `<div class="pfl-np"><b>배치하지 않은 모델</b><ul>${r.not_placed.map((x) => `<li>${esc(h.nameOf(x.sku))} <small>${esc(x.why)}</small></li>`).join("")}</ul></div>` : "";
  const note = r.note ? `<p class="pfl-msg">${esc(r.note)}</p>` : "";
  const ex = !r.candidates.length && r.excluded.length ? `<ul class="pfl-ex">${r.excluded.map((x) => `<li><b>${esc(x.layout_ko)}</b> ${esc(x.why)}</li>`).join("")}</ul>` : "";
  const cards = r.candidates.map((c) => cardHtml(c, fs, h, false)).join("");
  const part = r.partial.length ? `<details class="pfl-part"${r.candidates.length ? "" : " open"}><summary>일부 가전만 넣은 안 ${r.partial.length}개 <small>고른 가전이 다 들어가지 않아요</small></summary>${r.partial.map((c) => cardHtml(c, fs, h, true)).join("")}</details>` : "";
  const head = `<p class="pfl-count">배치안 ${r.candidates.length}개${r.scope === "kitchen" ? ` · 쓸 수 있는 벽 ${r.walls_allowed.map((w) => h.wallNo(w)).join("·")}${r.walls_from === "zone" ? " (그린 주방 영역)" : ""}` : ""}</p>`;
  return `${head}${np}${note}${ex}<div class="pfl-cards">${cards}</div>${part}`;
}

/** 카드 id로 카드 찾기 (전체·일부 둘 다) */
export function findPlan(fs, id) {
  const r = fs.plans;
  return (r && [...r.candidates, ...r.partial].find((c) => c.id === id)) || null;
}
