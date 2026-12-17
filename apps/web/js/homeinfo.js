// 우리 집 정보: 온보딩 질문, 보유 가전 위치, 설비(콘센트·급수·배수) 위치 표시, 설치 전 확인 목록 (docs/specs/utility-pins.md)
// 판정은 서버(recommender/utility.py)가 한다. 여기서는 입력을 받고 결과를 보여 주기만 한다.
import { CATEGORY, CATEGORY_GROUP, api, esc, post, put, toast, guard, currentUser } from "./core.js";
import { PEOPLE_OPTIONS } from "./people.js";
import { plannedFor } from "./prefs.js";
import { planView, svgText } from "./plan.js";
import { viewToWorld } from "./planmath.js";
import { PURPOSE, centroid, closesAt, nameForPurpose, pickAgain, snapZonePoint } from "./areas.js";
import { panelPurpose, panelZoneName, panelZoneInput, panelZoneNamePatch, panelAutoLabel } from "./homepanelview.js";
import { zoomBox } from "./walledit.js";
import { moveVertex, nearestMark } from "./zonevertex.js";
import { IC } from "./wallcheck.js";

export const PIN_KIND = { power: "콘센트", water: "급수", drain: "배수" };
/** 되돌릴 것: 그리던 영역의 점이 있으면 점 하나, 없으면 이 창에서 마지막으로 한 일(history 끝), 없으면 null */
export const undoTarget = (draft, history) => (draft.length ? { type: "point" } : history[history.length - 1] || null);
/** 핀 PATCH를 거꾸로: 바꾼 칸만 원래 값으로 (비어 있던 칸은 null을 보내야 서버가 지운다) */
export const pinBack = (p, body) => Object.fromEntries(Object.keys(body).filter((k) => k !== "confirm").map((k) => [k, p[k] ?? null]));
/** 지운 핀을 같은 내용으로 다시 만드는 POST 몸통. 영역 안이면 공간은 서버가 영역으로 다시 정한다 */
export const pinBody = (p) => ({
  kind: p.kind, status: p.status, source: p.source === "user_confirmed" ? "user" : p.source, xz: p.xz, wall_id: p.wall_id ?? null,
  height_m: p.height_m ?? null, route: p.route ?? null, conn_checked: !!p.conn_checked,
  ...(p.from_pin ? { from_pin: p.from_pin } : {}), ...(p.for_id ? { for_id: p.for_id } : {}), ...(p.space && !p.zone_id ? { space: p.space } : {}),
});
/** 고친 값이 전과 같으면(같은 값으로 두 번 저장 등) 되돌릴 것이 없다 */
export const sameValues = (body, back) => Object.keys(body).every((k) => k === "confirm" || JSON.stringify(body[k] ?? null) === JSON.stringify(back[k] ?? null));
/** 다시 만들어 번호가 바뀐 것: 남은 기록(그 핀을 고친 일, 그 핀에서 옮길 후보)도 새 번호로 */
export const remapHist = (history, type, from, to) => history.forEach((t) => {
  if (t.type === type && t.id === from) t.id = to;
  if (type === "pin" && t.make?.from_pin === from) t.make.from_pin = to;
});
export const homePeoplePatch=(people,touched)=>!touched?{}:{people_count:/^[123]인$/.test(people||'')?Number(people[0]):null};
export const PIN_STATUS = { existing: "기존 위치 확인", estimated: "기존 위치 추정", candidate: "신설·이설 후보" };
const PIN_SHORT = { existing: "기존", estimated: "추정", candidate: "신설 후보" };
const SOURCE = { user: "직접 표시", user_confirmed: "직접 확인", measured: "실측", floorplan: "도면", scan: "스캔", estimate: "앱 추정" };
const SPACE = { kitchen: "주방", living: "거실", veranda: "베란다", other: "기타" };
const PLAN_KIND = { existing: "기존 설비 활용안", work: "별도 공사 검토안", unknown: "설비 확인 필요" };
const ST_CLS = { met: "ok", unmet: "bad", site: "site", na: "na" };
const catKo = (c) => CATEGORY[c] || c;
const PIN_ICON = { power: "M9 4v5M15 4v5M7 9h10v3a5 5 0 0 1-10 0zM12 17v3", water: "M12 3s6 7 6 11a6 6 0 0 1-12 0c0-4 6-11 6-11z", drain: "M4 8h16M7 8v4a5 5 0 0 0 10 0V8M12 17v4" };
const iconSvg = (k) => `<svg class="ic" viewBox="0 0 24 24" aria-hidden="true"><path d="${PIN_ICON[k]}"/></svg>`;

// 영역·설비 창 탭: 무엇을 표시할지 먼저 고른다. 기존 가전은 고른 가전이 있을 때만
const HP_TABS = [["zone", "영역"], ["drain", "배수"], ["water", "급수"], ["power", "콘센트"], ["owned", "기존 가전"]];
export const hpTabs = (tab, { owned = false, counts = {} } = {}) => `<div class="hp-tabs" role="tablist" aria-label="표시할 것">${HP_TABS
  .filter(([k]) => k !== "owned" || owned)
  .map(([k, l]) => `<button type="button" role="tab" data-tab="${k}" aria-selected="${k === tab}" class="${k === tab ? "on" : ""}">${k === "zone" ? `<i class="zc"></i>` : k in PIN_KIND ? iconSvg(k) : ""}${l}${counts[k] ? ` <span class="n">${counts[k]}</span>` : ""}</button>`)
  .join("")}</div>`;
/** 고른 것(영역·핀·기존 가전)이 있는 탭. 핀은 종류 탭 */
export const tabOf = (sel, pins = []) => !sel ? null : sel.type === "zone" ? "zone" : sel.type === "owned" ? "owned"
  : pins.find((p) => p.pin_id === sel.id)?.kind || null;
/** 영역 용도 칩: 드롭다운 대신 늘 보이는 목록. cur 하나만 눌린 상태 (null이면 아무것도) */
export const purposeChips = (cur) => `<div class="hp-chips hp-purposes" role="group" aria-label="영역 용도">${Object.entries(PURPOSE).filter(([k])=>k!=='dining')
  .map(([k, l]) => `<button type="button" class="hp-chip${k === cur ? " on" : ""}" data-purpose="${k}" aria-pressed="${k === cur}"><i class="zc ${k}"></i>${l}</button>`)
  .join("")}</div>`;
const HP_TAB_NAME = Object.fromEntries(HP_TABS);
// 고르기·옮기기 (손 모양, lucide 'hand' 모양을 따름)
const HAND = `<svg class="ic" viewBox="0 0 24 24" aria-hidden="true"><path d="M18 11V6a2 2 0 0 0-4 0"/><path d="M14 10V4a2 2 0 0 0-4 0v2"/><path d="M10 10.5V6a2 2 0 0 0-4 0v8"/><path d="M18 8a2 2 0 1 1 4 0v6a8 8 0 0 1-8 8h-2c-2.8 0-4.5-.86-6-2.34l-3.6-3.6a2 2 0 0 1 2.83-2.82L7 15"/></svg>`;
const statusChips = (cur) => `<div class="hp-chips st" role="group" aria-label="새로 찍을 핀 상태">${Object.entries(PIN_STATUS)
  .map(([k, l]) => `<button type="button" class="hp-chip lg-chip s-${k}${k === cur ? " on" : ""}" data-status="${k}" aria-pressed="${k === cur}">${l}</button>`)
  .join("")}</div>`;

// ---------------- 온보딩 ----------------
const LIVING_SKIP = new Set(["kitchen", "veranda"]);
/** 공간별 연결점 질문. 그 공간에 놓을 가전(보유·구매 예정)을 고르지 않았으면 null(묻지 않음).
 *  고른 가전이 전원만 쓰면 급배수 문구를 뺀다. needs·spaceCats는 서버(GET /home)가 준 표 */
export function utilityQuestion(space, cats, needs, spaceCats) {
  const inSpace = (c) => {
    if (space === "other") return true;
    if (space === "living") return ![...LIVING_SKIP].some((s) => (spaceCats[s] || []).includes(c));
    return (spaceCats[space] || []).includes(c);
  };
  const mine = cats.filter(inSpace);
  if (!mine.length) return null;
  const water = mine.some((c) => (needs[c] || ["power"]).some((k) => k !== "power"));
  return water ? "기존 전원·급배수 연결점을 그대로 사용할 예정인가요?" : "기존 콘센트를 그대로 사용할 예정인가요?";
}
const STEPS = ["people", "owned", "planned", "remodel", "spaces", "works"];
export function homeAreaPatch(value,touched) {
  if(!touched)return {};
  if(String(value??'').trim()==='')return {area_m2:null};
  const area=Number(value);return Number.isFinite(area)&&area>0?{area_m2:area}:null;
}

/** 새 집을 만든 뒤(또는 '우리 집 정보'를 눌렀을 때) 묻는다. 좌표·배관 길이·회로는 묻지 않는다. 안 고르면 '아직 모름'.
 *  집이 아직 없을 때(3D로 만드는 동안)는 save(답)·later()를 넘기면 서버 대신 그쪽으로 넘긴다 (makeflow.js). */
export function openOnboarding({ pid, home, catalog, onDone, save, later }) {
  const prof = home.profile;
  const st = {
    people: prof.people,people_touched:false, remodel: prof.remodel,area_m2:prof.area_m2??'',area_touched:false,
    owned: home.owned.map((o) => ({ category: o.category, sku: o.sku || null })),
    planned: plannedFor(prof.planned, home.pending, currentUser()?.prefs), // 가입 때 고른 관심 가전은 미리 골라 둔다
    spaces: JSON.parse(JSON.stringify(prof.spaces)),
  };
  let step = 0;
  const box = document.createElement("section");
  box.className = "onb";
  box.setAttribute("role", "dialog");
  // 편집기에서는 왼쪽 칸(휴대폰은 아래 시트)에 붙어 3D를 보며 답한다 (docs/ui-rules.md 8). 다른 화면에서는 가운데 창
  box.setAttribute("aria-modal", document.querySelector(".studio") ? "false" : "true");
  box.setAttribute("aria-label", "우리 집 정보");
  document.body.append(box);
  const close = () => box.remove();
  const chip = (on, attrs, label) => `<button type="button" class="onb-chip${on ? " on" : ""}" aria-pressed="${on}" ${attrs}>${label}</button>`;
  const models = (cat) => catalog.filter((p) => p.category === cat && !p.demo_only);
  const pickHtml = (key) => {
    const list = st[key];
    return CATEGORY_GROUP.map(([g, label, cats]) => `<div class="onb-grp"><h4>${esc(label)}</h4><div class="onb-chips">${cats.map((c) =>
      chip(list.some((x) => x.category === c), `data-cat="${c}"`, esc(catKo(c)))).join("")}</div></div>`).join("")
      + (list.length ? `<div class="onb-models"><h4>모델명 <span class="muted">(선택, 모르면 비워 두세요)</span></h4>${list.map((x, i) => `<label class="onb-model">
        <span>${esc(catKo(x.category))}</span><select data-model="${i}"><option value="">모델 모름</option>${models(x.category).map((p) =>
          `<option value="${esc(p.sku)}"${p.sku === x.sku ? " selected" : ""}>${esc(p.name)} · ${esc(p.sku)}</option>`).join("")}</select></label>`).join("")}</div>` : "");
  };
  const chosen = () => [...new Set([...st.owned, ...st.planned].map((x) => x.category))];
  const utilQ = (s) => utilityQuestion(s, chosen(), home.utility_needs || {}, home.space_cats || {});
  const body = () => {
    const k = STEPS[step];
    if (k === "people") return `<h2>몇 인 가구인가요?</h2><div class="onb-chips big">${PEOPLE_OPTIONS.map((v) => chip(st.people === v, `data-people="${v}"`, v)).join("")}</div><label class="onb-model"><span>집 전용면적 ㎡ (선택)</span><input type="number" min="0.1" step="0.1" data-home-area value="${esc(st.area_m2)}"></label>`;
    if (k === "owned") return `<h2>지금 쓰고 있는 가전을 골라 주세요</h2><p class="sub">종류만 골라도 돼요. 어디에 있는지는 편집기에서 표시해요.</p>${pickHtml("owned")}`;
    if (k === "planned") return `<h2>새로 살 계획인 가전이 있나요?</h2><p class="sub">고른 가전은 맞춤가구 배치안을 만들 때 미리 골라 둬요.</p>${pickHtml("planned")}`;
    if (k === "remodel") return `<h2>리모델링·인테리어 계획이 있나요?</h2><div class="onb-chips big">${[["none", "안 해요"], ["partial", "일부 공간만"], ["full", "집 전체"], ["unknown", "아직 모르겠어요"]]
      .map(([v, l]) => chip(st.remodel === v, `data-remodel="${v}"`, l)).join("")}</div>`;
    if (k === "spaces") return `<h2>어느 공간을 꾸밀 건가요?</h2><p class="sub">여러 곳을 골라도 돼요.</p><div class="onb-chips big">${Object.entries(SPACE)
      .map(([s, l]) => chip(st.spaces[s].on, `data-space="${s}"`, l)).join("")}</div>`;
    const on = Object.keys(SPACE).filter((s) => st.spaces[s].on);
    if (!on.length) return `<h2>공간별 공사 계획</h2><p class="sub">꾸밀 공간을 고르지 않았어요. 그대로 마치면 모두 '아직 모름'으로 둘게요.</p>`;
    return `<h2>공간별 공사 계획</h2><p class="sub">답하지 않은 질문은 '아직 모름'으로 둬요.</p>${on.map((s) => `<fieldset class="onb-space"><legend>${SPACE[s]}</legend>
      ${s === "kitchen" ? `<p class="q">싱크대 위치를 바꿀 계획인가요?</p><div class="onb-chips">${[["keep", "유지"], ["move", "이동 고려"], ["unknown", "아직 모르겠어요"]]
        .map(([v, l]) => chip(st.spaces[s].sink === v, `data-sink="${s}" data-v="${v}"`, l)).join("")}</div>` : ""}
      ${utilQ(s) ? `<p class="q">${utilQ(s)}</p><div class="onb-chips">${[["existing", "그대로 사용"], ["consider", "필요한 공사도 고려"], ["unknown", "아직 모르겠어요"]]
        .map(([v, l]) => chip(st.spaces[s].utility === v, `data-util="${s}" data-v="${v}"`, l)).join("")}</div>`
        : s === "kitchen" ? "" : `<p class="sub">이 공간에 놓을 가전을 고르지 않아서 연결점은 묻지 않을게요.</p>`}</fieldset>`).join("")}`;
  };
  const render = () => {
    box.innerHTML = `<div class="onb-card">
      <div class="onb-top"><ol class="onb-dots" aria-label="${step + 1} / ${STEPS.length}">${STEPS.map((_, i) => `<li class="${i <= step ? "on" : ""}"></li>`).join("")}</ol>
        <button type="button" class="linklike" id="onbSkip">나중에 할게요</button></div>
      <div class="onb-body">${body()}</div>
      <div class="onb-foot">${step ? `<button type="button" class="ghost" id="onbPrev">이전</button>` : "<span></span>"}
        <button type="button" class="primary" id="onbNext">${step === STEPS.length - 1 ? "마치기" : "다음"}</button></div></div>`;
    const toggleCat = (key, c) => {
      const i = st[key].findIndex((x) => x.category === c);
      st[key] = i >= 0 ? st[key].filter((_, j) => j !== i) : [...st[key], { category: c, sku: null }];
    };
    box.querySelectorAll("[data-people]").forEach((b) => (b.onclick = () => { st.people = st.people === b.dataset.people ? "unknown" : b.dataset.people;st.people_touched=true; render(); }));
    box.querySelector('[data-home-area]')?.addEventListener('input',e=>{st.area_m2=e.target.value;st.area_touched=true;});
    box.querySelectorAll("[data-remodel]").forEach((b) => (b.onclick = () => { st.remodel = st.remodel === b.dataset.remodel ? "unknown" : b.dataset.remodel; render(); }));
    box.querySelectorAll("[data-cat]").forEach((b) => (b.onclick = () => { toggleCat(STEPS[step], b.dataset.cat); render(); }));
    box.querySelectorAll("[data-model]").forEach((s) => (s.onchange = () => { st[STEPS[step]][+s.dataset.model].sku = s.value || null; }));
    box.querySelectorAll("[data-space]").forEach((b) => (b.onclick = () => { const r = st.spaces[b.dataset.space]; r.on = !r.on; render(); }));
    box.querySelectorAll("[data-sink]").forEach((b) => (b.onclick = () => { const r = st.spaces[b.dataset.sink]; r.sink = r.sink === b.dataset.v ? "unknown" : b.dataset.v; render(); }));
    box.querySelectorAll("[data-util]").forEach((b) => (b.onclick = () => { const r = st.spaces[b.dataset.util]; r.utility = r.utility === b.dataset.v ? "unknown" : b.dataset.v; render(); }));
    box.querySelector("#onbPrev")?.addEventListener("click", () => { step--; render(); });
    box.querySelector("#onbSkip").onclick = guard(async () => {
      if (later) await later(); else if (home.pending) await post(`/api/projects/${pid}/home/skip`, {});
      close(); onDone?.(false);
    });
    box.querySelector("#onbNext").onclick = guard(async () => {
      const area=homeAreaPatch(st.area_m2,st.area_touched);
      if(!area){toast('집 전용면적을 0보다 큰 ㎡ 숫자로 입력하거나 비워 주세요',true);return;}
      if (step < STEPS.length - 1) { step++; render(); return; }
      const spaces = Object.fromEntries(Object.entries(st.spaces).map(([s, r]) => [s, s === "kitchen" ? r : { on: r.on, utility: r.utility }]));
      const answers = { people: st.people, ...homePeoplePatch(st.people,st.people_touched), remodel: st.remodel, owned: st.owned, planned: st.planned, spaces,...area };
      if (save) await save(answers); else await put(`/api/projects/${pid}/home/profile`, answers);
      close();
      if (!save) toast("우리 집 정보를 저장했어요. 기존 가전과 설비 위치는 '영역·설비'에서 표시할 수 있어요");
      onDone?.(true);
    });
    box.querySelector("#onbNext").focus({ preventScroll: true });
  };
  box.addEventListener("keydown", (e) => { if (e.key === "Escape") { e.stopPropagation(); box.querySelector("#onbSkip").click(); } });
  render();
}

// ---------------- 3D 표시용 ----------------
export function homeMarks(home) {
  const owned = (home?.owned || []).filter((o) => o.place).map((o) => ({
    id: o.id, center_xz: o.place.center_xz, yaw_rad: o.place.yaw_rad, size_m: o.size_m, keep: o.keep, sku: o.sku || null,
    label: `보유 ${catKo(o.category)}${o.place.precision === "approx" ? " (대략)" : ""}${o.keep ? "" : " · 이동 가능"}`,
  }));
  const pins = (home?.pins || []).map((p) => ({ ...p, label: `${PIN_KIND[p.kind]} · ${PIN_SHORT[p.status]}` }));
  return { owned, pins };
}

/** 본 화면 평면도에 그리는 영역·설비 고치기 (3D의 homeedit3d.js와 같은 상태 s = {edit, marks}).
 *  손잡이는 data-mark = "v:<번호>" · "p:<핀 id>" · "o:<보유 가전 id>"로 3D와 같은 이름을 쓴다 */
export function homeEditSvg(s, sw) {
  if (!s?.edit) return "";
  const { zones = [], draft = [], snap, marks = [] } = s.edit, on = new Set(marks.filter((m) => m.sel).map((m) => m.mark));
  let h = "";
  const z = zones.find((q) => q.sel);
  if (z) {
    h += `<polygon class="he-zone" points="${z.polygon.map((p) => p.join(",")).join(" ")}" style="stroke-width:${sw(2.5)}px"/>`;
    h += z.polygon.map(([x, y], i) => `<g data-mark="v:${i}"><circle class="he-grip" cx="${x}" cy="${y}" r="${sw(13)}"/><circle class="he-dot" cx="${x}" cy="${y}" r="${sw(5.5)}" style="stroke-width:${sw(2)}px"/></g>`).join("");
  }
  for (const o of s.marks?.owned || []) {
    const [w, , d] = o.size_m, [x, y] = o.center_xz, deg = ((o.yaw_rad - Math.PI / 2) * 180) / Math.PI;
    h += `<g class="hp-own${o.keep ? " keep" : ""}${on.has(`o:${o.id}`) ? " sel" : ""}" data-mark="o:${esc(o.id)}"><rect transform="rotate(${deg} ${x} ${y})" x="${x - w / 2}" y="${y - d / 2}" width="${w}" height="${d}" style="stroke-width:${sw(on.has(`o:${o.id}`) ? 2.5 : 1.5)}px"/></g>`;
  }
  for (const p of s.marks?.pins || []) {
    const [x, y] = p.xz;
    h += `<g class="hp-pin k-${esc(p.kind)} s-${esc(p.status)}${on.has(`p:${p.pin_id}`) ? " sel" : ""}" data-pin="${esc(p.pin_id)}" data-mark="p:${esc(p.pin_id)}"><circle cx="${x}" cy="${y}" r="${sw(9)}" style="stroke-width:${sw(on.has(`p:${p.pin_id}`) ? 3 : 1.5)}px"/></g>`;
  }
  const last = draft[draft.length - 1], dash = `stroke-width:${sw(2)}px;stroke-dasharray:${sw(6)} ${sw(4)}`;
  if (draft.length > 1) h += `<polyline class="hp-draft" points="${draft.map((p) => p.join(",")).join(" ")}" style="${dash}"/>`;
  if (last && snap) h += `<line class="hp-draft" x1="${last[0]}" y1="${last[1]}" x2="${snap.point[0]}" y2="${snap.point[1]}" style="${dash}"/>`;
  h += draft.map((p, i) => `<circle class="hp-draft-pt${i === 0 && draft.length >= 3 ? " close" : ""}" cx="${p[0]}" cy="${p[1]}" r="${sw(i === 0 ? 7 : 5)}"/>`).join("");
  if (snap) h += `<circle class="he-snap" cx="${snap.point[0]}" cy="${snap.point[1]}" r="${sw(snap.close ? 9 : 5)}" style="stroke-width:${sw(2)}px"/>`;
  return h;
}

// ---------------- 2D: 보유 가전·설비 위치 표시 ----------------
/** 큰 평면도 창. 영역(주방·거실…)을 점으로 그리고, 콘센트·급수·배수 핀을 찍고 옮기고 지운다. 보유 가전을 벽에 놓고 옮기고 돌린다.
 *  3D는 onChange로 다시 그린다. first = 처음 집을 만들 때(다 했어요로 닫기, 영역을 도면 방 이름으로 미리 채움. 건너뛰기 버튼은 두지 않는다).
 *  token = 막 만든 집이라 브라우저가 아직 모르는 집 링크 토큰. done은 창이 닫히면 "done"·"skip"으로 풀린다
 *  dock = 편집기 옆 칸에 붙이는 판 (평면도 없이 칸만). 바닥은 본 화면 3D·평면도가 맡는다: 누르기 tap, 끌기 drag·drop, 그림은 onDraw로
 *  넘긴다 ({edit: viewer.setHomeEdit·homeEditSvg, marks: viewer.setHomeMarks}) */
export function openHomePanel({ pid, room, placements, onChange, first = false, token = null, dock = false, onDraw = null, viewDeg = 0 }) {
  const el = document.createElement("section");
  el.className = first ? "hp hp-first" : dock ? "hp hp-dock" : "hp";
  el.setAttribute("role", dock ? "region" : "dialog");
  el.setAttribute("aria-label", "영역·설비·기존 가전");
  if (!dock) document.body.append(el);
  let pinSaving = null, home = null, zones = [], tool = "select", newStatus = "existing", sel = null, placing = null, drag = null;
  let draft = [], newPurpose = "kitchen", filled = false, tidied = false, tab = "zone"; // tab: 영역·배수·급수·콘센트·기존 가전 중 지금 보는 것
  const WHERE = dock ? "바닥" : "도면"; // 안내 글: 본 화면에 붙인 판은 3D든 평면도든 바닥을 누른다
  let hist = [], zv = null, press = null; // 이 창에서 한 일(되돌리기용), 확대한 평면 viewBox (다시 그려도 유지)
  let finish;
  const done = new Promise((r) => (finish = r));
  const close = (how = "done") => { el.remove(); document.removeEventListener("keydown", onKey); onDraw?.(null); finish(how); };
  const onKey = (e) => {
    if ((e.ctrlKey || e.metaKey) && !e.shiftKey && e.key.toLowerCase() === "z" && el.isConnected && !e.target.closest?.("input,select,textarea")) { e.preventDefault(); undo(); return; }
    if (e.key === "Escape" && el.isConnected) {
      if (dock) e.preventDefault(); // 3D 편집기의 Esc(고른 것 풀기)와 겹치지 않게
      if (placing || tool !== "select") { placing = null; tool = "select"; draft = []; render(); }
      else if (sel) { e.target.closest?.("input,select,textarea")?.blur(); sel = null; render(); } // 고른 것부터 풀고, 다시 누르면 닫는다 (쓰던 이름은 blur로 저장)
      else close(first ? "skip" : "done");
    } };
  document.addEventListener("keydown", onKey);
  // 막 만든 집은 링크 토큰을 직접 붙여 보낸다 (makeflow.js)
  const withTok = (opt = {}) => (token ? { ...opt, headers: { ...(opt.headers || {}), "x-share-token": token } } : opt);
  const post = (path, body) => api(path, withTok({ method: "POST", body: JSON.stringify(body) }));
  const load = async () => {
    [home, zones] = await Promise.all([api(`/api/projects/${pid}/home`, withTok()), api(`/api/projects/${pid}/zones`, withTok())]);
    if (first && !zones.length && !filled) { // 처음엔 도면 방 이름(주방·거실·발코니…)으로 영역을 먼저 채워 둔다
      filled = true;
      const r = await post(`/api/projects/${pid}/zones/from-rooms`, {}).catch(() => null);
      if (r?.zones?.length) zones = r.zones;
    }
    if (!tidied && zones.length > 1) { // 예전에 겹친 채 저장된 영역: 창을 열 때 한 번, 나중에 그린 영역 기준으로 정리 (남은 곳은 기타), 둘로 나뉘어 저장된 이어진 기타는 하나로
      tidied = true;
      const r = await post(`/api/projects/${pid}/zones/tidy`, {}).catch(() => null);
      if (r?.changed) { zones = r.zones; toast(r.clipped === false ? (r.joined ? "나뉘어 있던 기타 영역을 하나로 합쳤어요" : "경계에 얇게 남아 있던 기타 영역을 지웠어요") : "겹쳐 있던 영역을 정리했어요. 나중에 그린 영역이 그 자리를 차지하고 남은 곳은 기타예요"); }
    }
  };
  const changed = async () => { await load(); render(); onChange?.(); };

  // 벽에 붙여 놓기: 가장 가까운 벽, 안쪽을 보게, 몸통 절반만큼 띄워서
  const nearWall = (xz) => {
    let best = null;
    for (const w of room.walls) {
      const [ax, az] = w.start, [bx, bz] = w.end, dx = bx - ax, dz = bz - az, L2 = dx * dx + dz * dz || 1;
      const t = Math.max(0, Math.min(1, ((xz[0] - ax) * dx + (xz[1] - az) * dz) / L2));
      const px = ax + dx * t, pz = az + dz * t, d = Math.hypot(xz[0] - px, xz[1] - pz);
      if (!best || d < best.d) best = { w, px, pz, d, L: Math.sqrt(L2), dx, dz };
    }
    return best;
  };
  const center = () => {
    const pts = room.walls.flatMap((w) => [w.start, w.end]);
    return [pts.reduce((a, p) => a + p[0], 0) / pts.length, pts.reduce((a, p) => a + p[1], 0) / pts.length];
  };
  const onWall = (xz, depth) => {
    const b = nearWall(xz);
    if (!b || b.d > 0.8) return { center_xz: xz, yaw_rad: Math.PI / 2, wall_id: null };
    let nx = -b.dz / b.L, nz = b.dx / b.L;
    const c = center();
    if ((c[0] - b.px) * nx + (c[1] - b.pz) * nz < 0) { nx = -nx; nz = -nz; }
    const off = (b.w.thickness_m || 0.1) / 2 + depth / 2 + 0.02;
    return { center_xz: [+(b.px + nx * off).toFixed(3), +(b.pz + nz * off).toFixed(3)], yaw_rad: Math.atan2(nz, nx), wall_id: b.w.wall_id };
  };
  // 가구 칸에 넣기: 누른 자리가 놓은 가구(장·수납장) 안이면 그 가구 폭 안에서 가전 폭만큼 칸을 잡고 가구 방향을 따른다
  const onCell = (xz, o) => {
    for (const h of placements || []) {
      if (!h.size_m || !String(h.sku || "").startsWith("decor:")) continue;
      const [hw, , hd] = h.size_m, [cx, cz] = h.center_xz, yaw = h.yaw_rad ?? 0;
      const ux = -Math.sin(yaw), uz = Math.cos(yaw), fx = Math.cos(yaw), fz = Math.sin(yaw);
      const dx = xz[0] - cx, dz = xz[1] - cz, along = dx * ux + dz * uz, depth = dx * fx + dz * fz;
      if (Math.abs(along) > hw / 2 || Math.abs(depth) > hd / 2) continue;
      const half = Math.max(0, hw / 2 - o.size_m[0] / 2), u = Math.max(-half, Math.min(half, along));
      return { center_xz: [+(cx + ux * u).toFixed(3), +(cz + uz * u).toFixed(3)], yaw_rad: yaw, wall_id: h.wall_id || null, host_id: h.placement_id };
    }
    return null;
  };
  const spot = (xz, o) => onCell(xz, o) || { ...onWall(xz, o.size_m[2]), host_id: null };
  // 서버에 보내는 위치: 영역·공간은 서버가 자리로 다시 정한다
  const placeBody = (pl, extra) => {
    const b = { ...pl, ...extra };
    return { center_xz: b.center_xz, yaw_rad: b.yaw_rad, wall_id: b.wall_id ?? null, precision: b.precision || "exact",
      approx_label: b.approx_label ?? null, source: b.source || "user", host_id: b.host_id ?? null };
  };
  const pinOnWall = (xz) => {
    const b = nearWall(xz);
    if (!b || b.d > 0.35) return { xz, wall_id: null };
    let nx = -b.dz / b.L, nz = b.dx / b.L;
    const c = center();
    if ((c[0] - b.px) * nx + (c[1] - b.pz) * nz < 0) { nx = -nx; nz = -nz; }
    const off = (b.w.thickness_m || 0.1) / 2 + 0.03;
    return { xz: [+(b.px + nx * off).toFixed(3), +(b.pz + nz * off).toFixed(3)], wall_id: b.w.wall_id };
  };

  const overlay = (sw) => {
    let h = "";
    const down = viewToWorld([0, 1], viewDeg); // 화면 아래쪽 (도면 방향으로 돌려 그린 평면도에서도 핀 이름은 핀 밑에)
    if (draft.length) { // 그리는 중인 영역
      const pts = draft.map((p) => p.join(",")).join(" ");
      h += `<polyline class="hp-draft" points="${pts}" style="stroke-width:${sw(2)}px;stroke-dasharray:${sw(6)} ${sw(4)}"/>`;
      h += draft.map((p, i) => `<circle class="hp-draft-pt${i === 0 && draft.length >= 3 ? " close" : ""}" cx="${p[0]}" cy="${p[1]}" r="${sw(i === 0 ? 7 : 5)}"/>`).join("");
    }
    for (const o of home.owned.filter((q) => q.place)) {
      const [w, , d] = o.size_m, [x, y] = o.place.center_xz, deg = ((o.place.yaw_rad - Math.PI / 2) * 180) / Math.PI;
      const on = sel?.type === "owned" && sel.id === o.id;
      h += `<g class="hp-own${o.keep ? " keep" : ""}${o.place.precision === "approx" ? " approx" : ""}${on ? " sel" : ""}" data-own="${esc(o.id)}">
        <rect transform="rotate(${deg} ${x} ${y})" x="${x - w / 2}" y="${y - d / 2}" width="${w}" height="${d}" style="stroke-width:${sw(on ? 2.5 : 1.5)}px${o.place.precision === "approx" ? `;stroke-dasharray:${sw(5)} ${sw(3)}` : ""}"/>
        ${svgText(x, y, sw(10), `기존 ${esc(catKo(o.category))}`, `text-anchor="middle" dominant-baseline="middle"`, "", -viewDeg)}</g>`;
    }
    for (const p of home.pins) {
      const [x, y] = p.xz, r = sw(9), on = sel?.type === "pin" && sel.id === p.pin_id;
      const from = p.from_pin && home.pins.find((q) => q.pin_id === p.from_pin);
      if (from) h += `<line class="hp-move" x1="${from.xz[0]}" y1="${from.xz[1]}" x2="${x}" y2="${y}" style="stroke-width:${sw(1.5)}px;stroke-dasharray:${sw(4)} ${sw(3)}"/>`;
      h += `<g class="hp-pin k-${p.kind} s-${p.status}${on ? " sel" : ""}" data-pin="${esc(p.pin_id)}">
        <circle cx="${x}" cy="${y}" r="${r}" style="stroke-width:${sw(p.status === "existing" ? 2 : 1.5)}px${p.status === "candidate" ? `;stroke-dasharray:${sw(3)} ${sw(2)}` : ""}"/>
        ${svgText(x, y, sw(9), { power: "콘", water: "급", drain: "배" }[p.kind], `text-anchor="middle" dominant-baseline="central"`, "", -viewDeg)}
        ${svgText(x + down[0] * (r + sw(10)), y + down[1] * (r + sw(10)), sw(9), PIN_SHORT[p.status], `class="hp-pin-l" text-anchor="middle"`, "", -viewDeg)}</g>`;
    }
    return h;
  };

  const ownedRow = (o) => {
    const on = sel?.type === "owned" && sel.id === o.id;
    const where = !o.place ? `<span class="hp-tag warn">위치 미확인</span>`
      : `<span class="hp-tag">${o.place.precision === "approx" ? `대략 위치${o.place.approx_label ? ` · ${esc(o.place.approx_label)}` : ""}` : "위치 표시됨"}${o.place.host_id ? " · 가구 칸 안" : ""} · ${esc(SPACE[o.place.space] || "공간 미확인")} · ${esc(SOURCE[o.place.source] || o.place.source)}</span>`;
    return `<li class="hp-own-row${on ? " on" : ""}"><button type="button" class="hp-row-btn" data-pick-own="${esc(o.id)}"><b>기존 ${esc(catKo(o.category))}</b>
      <small>${o.sku ? esc(o.sku) : "모델 모름"}${o.dims_known ? "" : " · 치수 미확인 (같은 종류 평균 크기로 그려요)"}</small></button>${where}
      ${o.place ? "" : `<button type="button" class="small" data-place-own="${esc(o.id)}">${placing === o.id ? `${WHERE}을 눌러 놓기…` : `${WHERE}에 놓기`}</button>`}</li>`;
  };

  // 영역 탭: 용도 칩은 늘 보인다. 고른 영역이 있으면 그 영역 용도를 바꾸고, 없으면 누른 용도로 그리기를 켠다
  const zoneSide = () => {
    const z = sel?.type === "zone" ? zones.find((q) => q.zone_id === sel.id) : null;
    const tip = z ? "다른 용도를 누르면 이 영역이 바로 그 용도로 바뀌어요"
      : tool === "zone" ? `${draft.length >= 3 ? "첫 점이나 마지막 점을 다시 누르면 영역이 닫혀요" : `${WHERE}에서 꼭짓점을 차례로 눌러 주세요`} · 벽·격자에 붙어요 (Alt: 자유롭게)`
      : "용도를 누르고 꼭짓점을 찍으세요";
    return `<h3>${z ? `${esc(panelZoneName(z))} 용도 바꾸기` : "그릴 영역 용도"}</h3><p class="hint-sm">${tip}</p>
    ${purposeChips(z ? z.purpose : tool === "zone" ? newPurpose : null)}
    ${z ? `<button type="button" class="small ghost hp-znew" id="hpZNew">새 영역 그리기</button>` : ""}
    ${zones.length ? `<h3>영역 <span class="count">${zones.length}</span></h3>` : ""}
    ${zones.length ? `<ul class="hp-zones">${zones.map((z) => `<li><button type="button" class="hp-zone-btn${sel?.type === "zone" && sel.id === z.zone_id ? " on" : ""}" data-pick-zone="${esc(z.zone_id)}"><i class="zc ${esc(z.purpose)}"></i>${esc(panelZoneName(z))}${panelZoneName(z) === panelPurpose(z.purpose) ? "" : `<small>${esc(panelPurpose(z.purpose))}</small>`}</button></li>`).join("")}</ul>`
      : first ? "" : `<button type="button" class="small ghost" id="hpFill">도면 방 이름으로 채우기</button>`}`;
  };
  // 배수·급수·콘센트 탭: 새로 찍을 상태 칩, 그 종류 핀 목록
  const pinSide = (kind) => {
    const list = home.pins.filter((p) => p.kind === kind), armed = tool === kind;
    const tip = sel?.type === "relocate" ? `옮길 자리를 ${WHERE}에서 눌러 주세요. 원래 자리는 그대로 남아요`
      : armed ? `${WHERE}을 누르면 벽에 붙여 찍어요 · 이어서 찍고 Esc로 끝내기` : `상태를 누르고 ${WHERE}을 눌러 찍어요`;
    return `<h3>새로 찍을 ${PIN_KIND[kind]}</h3><p class="hint-sm">${tip}</p>
    ${statusChips(armed && sel?.type !== "relocate" ? newStatus : null)}
    <h3>${PIN_KIND[kind]} <span class="count">${list.length}</span></h3>
    ${list.length ? `<ul class="hp-zones hp-pins">${list.map((p, i) => `<li><button type="button" class="hp-zone-btn${sel?.type === "pin" && sel.id === p.pin_id ? " on" : ""}" data-pick-pin="${esc(p.pin_id)}"><i class="pd s-${p.status}"></i>${PIN_KIND[kind]} ${i + 1}<small>${PIN_STATUS[p.status]} · ${esc(SPACE[p.space] || "공간 미확인")}</small></button></li>`).join("")}</ul>`
      : `<p class="hint-sm">아직 찍은 ${PIN_KIND[kind]}가 없어요. 모르는 곳은 비워 둬도 돼요.</p>`}`;
  };
  const detail = () => {
    if (!sel) return tab === "zone" ? "" : `<p class="hint-sm">${tab === "owned" ? "가전을 누르면 유지·이동 여부와 위치를 고쳐요." : "핀을 누르면 높이·경로를 적고 옮기거나 지워요."}</p>`;
    if (sel.type === "zone") {
      const z = zones.find((q) => q.zone_id === sel.id);
      if (!z) return "";
      return `<h4>영역 · ${esc(panelZoneName(z))}</h4>
        <label>이름 <span class="muted">(선택)</span><input id="hpZName" maxlength="30" value="${esc(panelZoneInput(z))}" placeholder="${esc(panelPurpose(z.purpose) || "")}"></label>
        <div class="row"><button type="button" class="small ghost danger" id="hpZDel">영역 지우기</button></div>`;
    }
    if (sel.type === "owned") {
      const o = home.owned.find((q) => q.id === sel.id);
      if (!o) return "";
      return `<h4>기존 ${esc(catKo(o.category))}</h4>
        <div class="seg2" role="group" aria-label="배치안을 만들 때"><button type="button" class="${o.keep ? "on" : ""}" data-keep="1" aria-pressed="${o.keep}">현재 위치 유지</button><button type="button" class="${o.keep ? "" : "on"}" data-keep="0" aria-pressed="${!o.keep}">이동 가능</button></div>
        <p class="hint-sm">${o.keep ? "자동 배치가 이 가전을 옮기거나 지우지 않아요. 문 여닫이·겹침 판정은 그대로 해요." : "배치안이 이 자리를 쓰면 '옮겨야 해요'로 알려 드려요."}</p>
        ${o.place ? `<label class="hp-chk"><input type="checkbox" id="hpApprox"${o.place.precision === "approx" ? " checked" : ""}> 대략 위치예요</label>
          <input id="hpApproxLabel" maxlength="40" aria-label="대략 위치 설명" placeholder="예: 냉장고장 왼쪽 칸" value="${esc(o.place.approx_label || "")}"${o.place.precision === "approx" ? "" : " hidden"}>
          <div class="row"><button type="button" class="small ghost" id="hpRot">90° 돌리기</button><button type="button" class="small ghost" id="hpUnplace">위치 지우기</button></div>` : ""}`;
    }
    const p = home.pins.find((q) => q.pin_id === sel.id);
    if (!p) return "";
    const from = p.from_pin && home.pins.find((q) => q.pin_id === p.from_pin);
    return `<h4>${iconSvg(p.kind)} ${PIN_KIND[p.kind]} · ${PIN_STATUS[p.status]}</h4>
      <p class="hint-sm">${esc(SPACE[p.space] || "공간 미확인")} · 출처: ${esc(SOURCE[p.source] || p.source)}${from ? ` · 원래 자리(${PIN_STATUS[from.status]})는 그대로 남아요` : ""}</p>
      ${p.status === "estimated" && p.source !== "estimate" ? `<button type="button" class="small" id="hpConfirm">직접 확인했어요 → 기존 위치 확인</button>` : ""}
      ${p.status === "estimated" && p.source === "estimate" ? `<p class="hint-sm">앱이 짐작한 자리라 '기존 위치 확인'으로 바꿀 수 없어요. 직접 확인한 자리에 새로 찍어 주세요.</p>` : ""}
      ${p.status === "candidate" ? `<p class="hint-sm">신설·이설 후보는 기존 설비로 바뀌지 않아요. 공사가 필요한 안으로 따로 보여 드려요.</p>` : ""}
      <label>높이 <span class="muted">(선택, m)</span><input id="hpH" type="number" step="0.01" min="0" max="3" value="${p.height_m ?? ""}"></label>
      ${p.kind !== "power" ? `<label>제품까지 실제 호스·배관 경로 길이 <span class="muted">(선택, 직접 잰 값, m)</span><input id="hpRoute" type="number" step="0.01" min="0.01" max="30" value="${p.route?.length_m ?? ""}"></label>
        <p class="hint-sm">직선거리로는 판정하지 않아요. 벽·장을 돌아가는 실제 길이를 적어 주세요.</p>` : ""}
      ${p.status !== "candidate" ? `<label class="hp-chk"><input type="checkbox" id="hpConn"${p.conn_checked ? " checked" : ""}> ${p.kind === "power" ? "회로·접지 같은 전원 연결 조건을 직접 확인했어요" : p.kind === "water" ? "수전·분기 같은 급수 연결 조건을 직접 확인했어요" : "배수구 높이·막힘 같은 배수 조건을 직접 확인했어요"}</label>` : ""}
      <div class="row">${p.status !== "candidate" ? `<button type="button" class="small ghost" id="hpRelocate">옮길 자리(이설 후보) 찍기</button>` : ""}
        <button type="button" class="small ghost danger" id="hpDel">지우기</button></div>`;
  };

  const sugg = () => {
    const s = home.suggestions || { owned: [], pins: [] };
    const own = s.owned.filter((c) => home.owned.some((o) => !o.place && o.category === c.category));
    const pins = s.pins.filter((c) => !home.pins.some((p) => p.kind === c.kind && Math.hypot(p.xz[0] - c.xz[0], p.xz[1] - c.xz[1]) < 0.5));
    const ownB = tab === "owned" ? own.map((c, i) => `<button type="button" class="small ghost" data-sugg-own="${i}">이 ${esc(catKo(c.category))}가 우리 집 ${esc(catKo(c.category))}예요</button>`) : [];
    const pinB = pins.map((c, i) => (c.kind === tab ? `<button type="button" class="small ghost" data-sugg-pin="${i}">${esc(c.near || "싱크대")} 근처 ${PIN_KIND[c.kind]} (추정)으로 표시</button>` : "")).filter(Boolean);
    if (!ownB.length && !pinB.length) return "";
    return `<div class="hp-sugg"><h4>스캔에서 찾은 후보 <span class="muted">맞으면 눌러 주세요</span></h4>${ownB.join("")}${pinB.join("")}</div>`;
  };

  const render = () => {
    const unl = home.owned.filter((o) => !o.place);
    const showOwned = !(first && !home.owned.length);
    if (!showOwned && tab === "owned") tab = "zone";
    const at = tabOf(sel, home.pins);
    if (at && (at !== "owned" || showOwned)) tab = at; // 도면에서 고른 것의 탭으로
    const counts = { zone: zones.length, owned: home.owned.length, ...Object.fromEntries(Object.keys(PIN_KIND).map((k) => [k, home.pins.filter((p) => p.kind === k).length])) };
    const scrolled = el.querySelector(".hp-side")?.scrollTop || 0; // 다시 그려도 오른쪽 목록은 보던 자리 그대로
    el.innerHTML = `<div class="hp-card">
      <header class="hp-head">${first
        ? `<div><h2>영역과 설비 표시</h2><p class="sub">주방·거실 영역과 콘센트·급수·배수를 찍어 두면 가전을 어울리는 곳에 놓아요.</p></div>
        <button type="button" class="primary" id="hpDone">다 했어요</button>`
        : dock ? `<h2 class="insp-name">영역·설비</h2><span><button type="button" class="ghost small" id="hpClose">닫기</button></span>`
        : `<div><h2>영역·설비·기존 가전</h2></div>
        <button type="button" class="ghost small" id="hpClose">닫기</button>`}</header>
      <div class="hp-tools">${hpTabs(tab, { owned: showOwned, counts })}
        <div class="hp-acts">
          <button type="button" class="hp-hand${tool === "select" && !placing ? " on" : ""}" data-tool="select" aria-pressed="${tool === "select" && !placing}" aria-label="고르기·옮기기" title="고르기·옮기기 (Esc)">${HAND}</button>
          <button type="button" id="hpUndo" title="되돌리기 (Ctrl+Z)"${undoTarget(draft, hist) ? "" : " disabled"}>${IC.undo}되돌리기</button>
        </div>
      </div>
      <div class="hp-main">${dock ? "" : `<div class="hp-stage"><svg class="plan hp-plan" id="hpPlan" aria-label="평면도"></svg>
        <div class="wc-zoom" role="group" aria-label="크게·작게">
          <button type="button" data-hpzoom="0.8" aria-label="크게 보기" title="크게 보기">${IC.plus}</button>
          <button type="button" data-hpzoom="1.25" aria-label="작게 보기" title="작게 보기">${IC.minus}</button>
          <button type="button" data-hpzoom="fit" aria-label="집 전체 보기" title="집 전체 보기">${IC.fit}</button>
        </div></div>`}
        <aside class="hp-side" role="tabpanel" aria-label="${esc(HP_TAB_NAME[tab])}">
          ${tab === "zone" ? zoneSide() : tab === "owned" ? `<h3>지금 쓰는 가전 <span class="count">${home.owned.length}</span></h3>
          ${home.owned.length ? `<ul class="hp-owned">${home.owned.map(ownedRow).join("")}</ul>` : `<p class="hint-sm">'우리 집 정보'에서 쓰고 있는 가전을 고르면 여기에 나와요.</p>`}` : pinSide(tab)}
          ${tab === "owned" && unl.length ? `<p class="hp-warn">기존 가전 위치 확인 필요: ${unl.map((o) => esc(catKo(o.category))).join(", ")}. 자리를 몰라 다른 배치와 겹치는지 아직 못 봐요 (자동으로 놓지 않아요).</p>` : ""}
          ${sugg()}
          <div class="hp-detail">${detail()}</div>
          ${tab in PIN_KIND ? `<p class="hp-legend"><span class="lg s-existing">기존 위치 확인</span><span class="lg s-estimated">기존 위치 추정</span><span class="lg s-candidate">신설·이설 후보</span></p>` : ""}
        </aside></div></div>`;
    const svg = el.querySelector("#hpPlan");
    // 스캔+도면 집은 본 화면 평면도처럼 올린 도면 방향으로 돌려 그린다 (viewDeg). 집 좌표로 덧그리는 것은 pv.layer에
    const pv = svg && planView(svg, room, { placements, overlay: "", zones: zones.map((z) => ({ ...z, name: panelZoneName(z) })), labelText: panelAutoLabel, viewDeg });
    // 핀·보유 가전은 놓은 제품 위에 그린다 (밑에 깔리면 누를 수 없다)
    if (svg) {
      pv.layer.insertAdjacentHTML("beforeend", `<g class="hp-top">${overlay(pv.sw)}</g>`);
      if (sel?.type === "zone") svg.querySelector(`[data-zone="${CSS.escape(sel.id)}"]`)?.classList.add("sel");
      svg.classList.toggle("placing", !!placing || tool !== "select");
    } else draw3d();
    el.querySelector("#hpClose")?.addEventListener("click", () => close("done"));
    el.querySelector("#hpDone")?.addEventListener("click", () => close("done"));
    el.querySelectorAll("[data-tool]").forEach((b) => (b.onclick = () => { tool = b.dataset.tool; placing = null; draft = []; if (sel?.type === "relocate") sel = null; render(); }));
    // 탭: 핀 탭은 누르면 바로 그 핀 찍기, 영역·기존 가전 탭은 고르기. 다른 탭의 고른 것은 푼다
    el.querySelectorAll("[data-tab]").forEach((b) => (b.onclick = () => {
      tab = b.dataset.tab; placing = null; draft = [];
      tool = tab in PIN_KIND ? tab : "select";
      if (sel && (sel.type === "relocate" || tabOf(sel, home.pins) !== tab)) sel = null;
      render();
      el.querySelector(`[data-tab="${tab}"]`)?.focus({ preventScroll: true, focusVisible: false }); // 다시 그려도 키보드 자리는 탭에 (마우스로 누를 땐 테두리 없이)
    }));
    el.querySelectorAll("[data-purpose]").forEach((b) => (b.onclick = guard(async () => {
      const k = b.dataset.purpose, z = sel?.type === "zone" && zones.find((q) => q.zone_id === sel.id);
      if (z) { // 고른 영역 용도 바꾸기 (이름을 따로 안 붙였으면 이름도 새 용도로)
        if (k !== z.purpose) { const name = nameForPurpose(z, k); await editZone(z, { purpose: k, ...(name ? { name } : {}) }); await changed(); }
        return;
      }
      newPurpose = k; tool = "zone"; placing = null; render();
    })));
    el.querySelectorAll("[data-status]").forEach((b) => (b.onclick = () => {
      newStatus = b.dataset.status; tool = tab; placing = null; if (sel?.type === "relocate") sel = null; render();
    }));
    el.querySelectorAll("[data-pick-pin]").forEach((b) => (b.onclick = () => {
      const id = b.dataset.pickPin; sel = sel?.type === "pin" && sel.id === id ? null : { type: "pin", id }; tool = "select"; render();
    }));
    el.querySelector("#hpUndo")?.addEventListener("click", () => undo());
    el.querySelector("#hpFill")?.addEventListener("click", guard(async () => {
      const r = await post(`/api/projects/${pid}/zones/from-rooms`, {});
      toast(r.zones.length ? `영역 ${r.zones.length}개를 도면 방 이름으로 만들었어요` : "이름으로 알 수 있는 방이 없어요. 직접 그려 주세요");
      await changed();
    }));
    el.querySelectorAll("[data-pick-zone]").forEach((b) => (b.onclick = () => { pickZone(b.dataset.pickZone); tool = "select"; draft = []; render(); })); // 고르면 그리기를 끝내고 용도 칩이 그 영역을 바꾼다
    el.querySelector("#hpZNew")?.addEventListener("click", () => { sel = null; tool = "zone"; draft = []; render(); });
    el.querySelectorAll("[data-pick-own]").forEach((b) => (b.onclick = () => { sel = { type: "owned", id: b.dataset.pickOwn }; render(); }));
    el.querySelectorAll("[data-place-own]").forEach((b) => (b.onclick = () => { placing = b.dataset.placeOwn; tool = "select"; sel = { type: "owned", id: placing }; render(); }));
    const s = home.suggestions || { owned: [], pins: [] };
    const sOwn = s.owned.filter((c) => home.owned.some((o) => !o.place && o.category === c.category));
    const sPin = s.pins.filter((c) => !home.pins.some((p) => p.kind === c.kind && Math.hypot(p.xz[0] - c.xz[0], p.xz[1] - c.xz[1]) < 0.5));
    el.querySelectorAll("[data-sugg-own]").forEach((b) => (b.onclick = guard(async () => {
      const c = sOwn[+b.dataset.suggOwn], o = home.owned.find((q) => !q.place && q.category === c.category);
      await api(`/api/projects/${pid}/owned/${o.id}`, withTok({ method: "PATCH", body: JSON.stringify({ place: { center_xz: c.center_xz, yaw_rad: c.yaw_rad, precision: "exact", source: "scan" } }) }));
      hist.push({ type: "owned", id: o.id, back: { place: null } });
      sel = { type: "owned", id: o.id };
      await changed();
    })));
    el.querySelectorAll("[data-sugg-pin]").forEach((b) => (b.onclick = guard(async () => {
      const c = sPin[+b.dataset.suggPin];
      const r = await post(`/api/projects/${pid}/pins`, { kind: c.kind, status: "estimated", source: "scan", xz: c.xz, ...(c.space ? { space: c.space } : {}) });
      hist.push({ type: "pin", id: r.pin.pin_id });
      await changed();
    })));
    wireDetail();
    if (svg) wirePlan(svg, pv);
    if (scrolled) el.querySelector(".hp-side").scrollTop = scrolled;
  };

  const patchOwned = (id, body) => api(`/api/projects/${pid}/owned/${id}`, withTok({ method: "PATCH", body: JSON.stringify(body) }));
  // 되돌리기: 그리던 점 하나, 아니면 이 창에서 한 일(핀·영역·보유 가전을 만들고 고치고 지운 것)을 마지막 것부터
  const undo = guard(async () => {
    const t = undoTarget(draft, hist);
    if (!t) return;
    if (t.type === "point") { draft.pop(); render(); return; }
    hist.pop();
    const kind = { pin: "pins", zone: "zones", owned: "owned" }[t.type];
    const del = () => api(`/api/projects/${pid}/${kind}/${t.id}`, withTok({ method: "DELETE" }));
    const patch = () => api(`/api/projects/${pid}/${kind}/${t.id}`, withTok({ method: "PATCH", body: JSON.stringify(t.back) }));
    // 기록 하나 = 한 일을 거꾸로 하는 요청. make 없음: back이면 PATCH, 아니면 만든 것을 지운다.
    // make만: 지운 것을 다시 만든다. make와 back: 지우고 원래대로 다시 만든다(확인 전 출처까지), 못 지우면 PATCH만. restore: 지운 영역을 서버가 같이 빠진 제품과 함께 되살린다. made: 그린 영역을 지우고 겹침 정리도 푼다
    // 그 사이 직접 지운 것이면 서버가 404를 준다: 되돌릴 것이 없으니 넘어간다
    if (t.restore) {
      await post(`/api/projects/${pid}/zones/${t.id}/restore`, {}).catch(() => null);
      sel = { type: t.type, id: t.id };
    } else if (t.made) { // 그린 영역: 지우고, 겹쳐서 줄이거나 지운 기존 영역도 서버가 원래대로
      await post(`/api/projects/${pid}/zones/${t.id}/undo-create`, {}).catch(() => null);
      if (sel?.id === t.id) sel = null;
    } else if (t.make && (!t.back || (await del().then(() => true, () => false)))) {
      const r = await post(`/api/projects/${pid}/${kind}`, t.make);
      const id = t.type === "pin" ? r.pin.pin_id : r.zone_id;
      remapHist(hist, t.type, t.id, id);
      if (sel?.id === t.id || !t.back) sel = { type: t.type, id };
    } else {
      await (t.back ? patch() : del()).catch(() => null);
      if (t.clip) await post(`/api/projects/${pid}/zone-clips/${t.clip}/undo`, {}).catch(() => null); // 끌어서 덮었던 옆 영역도 원래대로
      if (!t.back && sel?.id === t.id) sel = null;
    }
    toast("되돌렸어요");
    await changed();
  });
  const patchPin = (id, body) => api(`/api/projects/${pid}/pins/${id}`, withTok({ method: "PATCH", body: JSON.stringify(body) }));
  // 영역을 누르면 고르고, 고른 영역을 다시 누르거나 빈 곳(id 없음)을 누르면 푼다
  const pickZone = (id) => { const z = pickAgain(sel?.type === "zone" ? sel.id : null, id); sel = z ? { type: "zone", id: z } : null; };
  const patchZone = (id, body) => api(`/api/projects/${pid}/zones/${id}`, withTok({ method: "PATCH", body: JSON.stringify(body) }));
  // 고치고 지우는 일도 되돌리기에 남긴다 (요청이 성공한 뒤에만, 값이 그대로인 것은 빼고)
  const record = (type, id, body, back) => { if (!sameValues(body, back)) hist.push({ type, id, back }); };
  const editPin = async (p, body) => { await patchPin(p.pin_id, body); record("pin", p.pin_id, body, pinBack(p, body)); };
  const editZone = async (z, body) => { await patchZone(z.zone_id, body); record("zone", z.zone_id, body, { purpose: z.purpose, name: z.name ?? null }); };
  const editOwned = async (o, body) => {
    await patchOwned(o.id, body);
    record("owned", o.id, body, "keep" in body ? { keep: !!o.keep } : { place: o.place ? placeBody(o.place, {}) : null });
  };
  const wireDetail = () => {
    const q = (id) => el.querySelector(id);
    if (sel?.type === "zone") {
      const z = zones.find((x) => x.zone_id === sel.id);
      if (!z) return;
      const nm = q("#hpZName");
      nm.onchange = guard(async () => { const body=panelZoneNamePatch(z,nm.value);if(!body)return;await editZone(z,body);await changed(); });
      q("#hpZDel").onclick = guard(async () => {
        await api(`/api/projects/${pid}/zones/${z.zone_id}`, withTok({ method: "DELETE" }));
        hist.push({ type: "zone", id: z.zone_id, restore: true }); // 서버가 같은 번호로, 같이 빠진 제품까지 되살린다
        sel = null;
        await changed();
      });
      return;
    }
    if (sel?.type === "owned") {
      const o = home.owned.find((x) => x.id === sel.id);
      el.querySelectorAll("[data-keep]").forEach((b) => (b.onclick = guard(async () => { await editOwned(o, { keep: b.dataset.keep === "1" }); await changed(); })));
      const ap = q("#hpApprox"), al = q("#hpApproxLabel");
      const savePrec = guard(async () => {
        await editOwned(o, { place: placeBody(o.place, { precision: ap.checked ? "approx" : "exact", approx_label: ap.checked ? al.value.trim() || null : null }) });
        await changed();
      });
      if (ap) { ap.onchange = savePrec; al.onchange = savePrec; }
      q("#hpRot")?.addEventListener("click", guard(async () => { await editOwned(o, { place: placeBody(o.place, { yaw_rad: o.place.yaw_rad + Math.PI / 2, host_id: null }) }); await changed(); }));
      q("#hpUnplace")?.addEventListener("click", guard(async () => { await editOwned(o, { place: null }); await changed(); }));
      return;
    }
    if (sel?.type !== "pin") return;
    const p = home.pins.find((x) => x.pin_id === sel.id);
    if (!p) return;
    q("#hpConfirm")?.addEventListener("click", guard(async () => {
      await patchPin(p.pin_id, { status: "existing", confirm: true });
      hist.push({ type: "pin", id: p.pin_id, back: { status: p.status }, make: pinBody(p) }); // 출처도 확인 전으로 돌리려 다시 만든다
      await changed();
    }));
    const num = (v) => (v === "" ? null : parseFloat(v));
    // 칸 저장은 칸을 벗어날 때 돈다. 높이를 넣고 바로 '지우기'를 누르면 저장 중에 지우게 되니, 지우기는 저장이 끝난 뒤 새 값으로 한다
    const save = (body) => guard(async () => { const job = editPin(p, body()).then(changed); pinSaving = job.catch(() => {}); await job; });
    const h = q("#hpH");
    if (h) h.onchange = save(() => ({ height_m: num(h.value) }));
    const r = q("#hpRoute");
    if (r) r.onchange = save(() => { const v = num(r.value); return { route: v ? { length_m: v } : null }; });
    const c = q("#hpConn");
    if (c) c.onchange = save(() => ({ conn_checked: c.checked }));
    q("#hpRelocate")?.addEventListener("click", () => { tool = p.kind; newStatus = "candidate"; sel = { type: "relocate", from: p.pin_id, id: p.pin_id }; render(); toast(`옮길 자리를 ${WHERE}에서 눌러 주세요. 원래 자리는 그대로 남아요`); });
    q("#hpDel")?.addEventListener("click", guard(async () => {
      await pinSaving;
      const cur = home.pins.find((x) => x.pin_id === p.pin_id) || p;
      await api(`/api/projects/${pid}/pins/${cur.pin_id}`, withTok({ method: "DELETE" })); hist.push({ type: "pin", id: cur.pin_id, make: pinBody(cur) }); sel = null; await changed();
    }));
  };

  const wirePlan = (svg, pv) => {
    // 확대·축소와 옮겨 보기 (벽 확인 화면과 같게): 휠·두 손가락·버튼, 빈 곳을 끌면 옮긴다. 다시 그려도 그대로 둔다
    const vb = svg.viewBox.baseVal, whole = [vb.x, vb.y, vb.width, vb.height];
    const setView = (v) => { zv = v; svg.setAttribute("viewBox", (v || whole).join(" ")); };
    if (zv) setView(zv);
    const toBox = (x, y) => new DOMPoint(x, y).matrixTransform(svg.getScreenCTM().inverse());
    const zoom = (k, at = null) => setView(zoomBox(zv || whole, whole, k, at));
    el.querySelectorAll("[data-hpzoom]").forEach((b) => (b.onclick = () => (b.dataset.hpzoom === "fit" ? setView(null) : zoom(+b.dataset.hpzoom))));
    svg.onwheel = (e) => { e.preventDefault(); zoom(e.deltaY > 0 ? 1.15 : 1 / 1.15, toBox(e.clientX, e.clientY)); };
    const touches = new Map();
    let pan = null, pinch = 0, panned = false;
    // 영역 꼭짓점 찍기 도움: 벽 끝·벽·앞 점과 수평·수직·10 cm 격자에 붙인다 (areas.js snapZonePoint). 붙는 거리는 화면 12px
    pv.layer.insertAdjacentHTML("beforeend", `<g class="hp-snap"></g>`);
    const snapG = svg.querySelector(".hp-snap");
    const snapAt = (e) => {
      const m = pv.layer.getScreenCTM(), q = new DOMPoint(e.clientX, e.clientY).matrixTransform(m.inverse()), raw = [q.x, q.y];
      if (closesAt(draft, raw, Math.max(0.25, pv.sw(14)), pv.sw(14))) return { point: draft[0], kind: "end", guides: [], close: true }; // 마지막 점을 다시 눌러도 닫힌다
      return snapZonePoint(raw, { walls: room.walls, zones, draft, tol: Math.max(0.05, 12 / Math.hypot(m.a, m.b)), free: e.altKey });
    };
    const showSnap = (s) => {
      if (!s) { snapG.innerHTML = ""; return; }
      const k = (zv || whole)[2] / whole[2], w = (px) => pv.sw(px) * k, [x, y] = s.point, last = draft[draft.length - 1];
      snapG.innerHTML = s.guides.map((g) => `<line class="hp-guide" x1="${g.from[0]}" y1="${g.from[1]}" x2="${x}" y2="${y}" style="stroke-width:${w(1.5)}px;stroke-dasharray:${w(4)} ${w(3)}"/>`).join("")
        + (last ? `<line class="hp-draft" x1="${last[0]}" y1="${last[1]}" x2="${x}" y2="${y}" style="stroke-width:${w(2)}px;stroke-dasharray:${w(6)} ${w(4)}"/>` : "")
        + `<circle class="hp-snap-pt k-${s.kind}" cx="${x}" cy="${y}" r="${w(s.kind === "grid" || s.kind === "free" ? 4 : 6)}" style="stroke-width:${w(2)}px"/>`;
    };
    svg.addEventListener("pointerleave", () => showSnap(null));
    svg.addEventListener("pointermove", (e) => { if (tool === "zone" && !pan?.moved && touches.size < 2) showSnap(snapAt(e)); });
    svg.addEventListener("pointerdown", (e) => {
      touches.set(e.pointerId, [e.clientX, e.clientY]);
      if (touches.size === 2) { pan = null; drag = null; pinch = 0; return; }
      panned = false;
      const grabs = tool === "select" && !placing && e.target.closest("[data-pin],[data-own]"); // 핀·보유 가전은 끌어서 옮긴다
      if (!grabs) pan = { last: [e.clientX, e.clientY], x: e.clientX, y: e.clientY, moved: false, id: e.pointerId };
    });
    svg.addEventListener("pointermove", (e) => {
      if (touches.has(e.pointerId)) touches.set(e.pointerId, [e.clientX, e.clientY]);
      if (touches.size === 2) {
        const [a, b] = [...touches.values()], d = Math.hypot(a[0] - b[0], a[1] - b[1]);
        if (pinch && d) zoom(pinch / d, toBox((a[0] + b[0]) / 2, (a[1] + b[1]) / 2));
        pinch = d; panned = true;
        return;
      }
      if (!pan || pan.id !== e.pointerId) return;
      if (!pan.moved && Math.hypot(e.clientX - pan.x, e.clientY - pan.y) > 6) { pan.moved = panned = true; svg.setPointerCapture(e.pointerId); }
      if (!pan.moved) return;
      const was = toBox(...pan.last), now = toBox(e.clientX, e.clientY), [x, y, w, h] = zv || whole;
      setView([x - (now.x - was.x), y - (now.y - was.y), w, h]);
      pan.last = [e.clientX, e.clientY];
    });
    const lift = (e) => { touches.delete(e.pointerId); if (!touches.size) pinch = 0; if (pan?.id === e.pointerId) pan = null; };
    svg.addEventListener("pointercancel", lift);
    svg.onpointerdown = (e) => {
      const g = e.target.closest("[data-pin],[data-own]");
      const zg = !g && tool === "select" && !placing && e.target.closest("[data-zone]");
      press = !g && tool === "select" && !placing ? { zone: zg ? zg.dataset.zone : null } : null; // 영역·빈 곳: 끌지 않고 떼면(onpointerup) 고르거나 푼다
      if (press) return;
      if (tool === "select" && !placing && g) {
        sel = g.dataset.pin ? { type: "pin", id: g.dataset.pin } : { type: "owned", id: g.dataset.own };
        drag = { ...sel, start: pv.toWorld(e), moved: false };
        svg.setPointerCapture(e.pointerId);
      }
    };
    svg.onpointermove = (e) => {
      if (!drag) return;
      const at = pv.toWorld(e);
      if (Math.hypot(at[0] - drag.start[0], at[1] - drag.start[1]) < 0.04) return;
      drag.moved = true;
      drag.at = at;
      const node = svg.querySelector(drag.type === "pin" ? `[data-pin="${drag.id}"]` : `[data-own="${drag.id}"]`);
      if (node) node.setAttribute("transform", `translate(${at[0] - drag.start[0]} ${at[1] - drag.start[1]})`);
    };
    svg.onpointerup = guard(async (e) => {
      lift(e);
      if (panned) { panned = false; drag = null; press = null; return; } // 끌어서 옮겨 본 것: 찍지도 풀지도 않는다
      const d = drag;
      drag = null;
      if (d) {
        if (!d.moved) { render(); return; }
        await dropAt(d);
        return;
      }
      await tapAt(pv.toWorld(e), () => snapAt(e));
    });
  };

  // 바닥을 누른 일 (평면도·3D 공통). snapOf() = 영역 꼭짓점이 붙을 자리
  const tapAt = async (at, snapOf) => {
    if (tool === "zone") {
      const s = snapOf();
      if (!s.close) { draft.push(s.point); render(); return; }
      // 겹친 기존 영역은 서버가 그 자리를 떼고 남은 곳을 '기타'로 바꾼다. 되돌리면 그것까지 원래대로
      const r = await post(`/api/projects/${pid}/zones`, { purpose: newPurpose, polygon_m: draft, replace_overlap: true });
      hist.push({ type: "zone", id: r.zone_id, made: true });
      draft = []; // 그리기는 그대로 둔다: 같은 용도로 다음 영역을 이어서 그린다 (끝내기는 손 모양·Esc)
      toast(r.clip ? `${PURPOSE[newPurpose]} 영역을 만들었어요. 겹친 영역의 나머지는 기타로 바꿨어요`
        : `${PURPOSE[newPurpose]} 영역을 만들었어요. 이어서 그리거나, 목록에서 골라 용도를 바꿀 수 있어요`);
      await changed();
      return;
    }
    if (press) { pickZone(press.zone); press = null; render(); return; }
    if (placing) {
      const o = home.owned.find((x) => x.id === placing);
      await editOwned(o, { place: placeBody(spot(at, o), { precision: "exact", source: "user" }) });
      placing = null;
      await changed();
      return;
    }
    if (tool in PIN_KIND) {
      const w = pinOnWall(at), from = sel?.type === "relocate" ? sel.from : null;
      const r = await post(`/api/projects/${pid}/pins`, { kind: tool, status: from ? "candidate" : newStatus, source: "user", xz: w.xz, wall_id: w.wall_id, ...(from ? { from_pin: from } : {}) });
      sel = { type: "pin", id: r.pin.pin_id };
      hist.push({ type: "pin", id: r.pin.pin_id });
      if (from) tool = "select"; // 옮길 자리는 한 번만. 새로 찍는 핀은 같은 도구로 이어서 찍고, Esc나 다른 도구로 끝낸다
      await changed();
    }
  };
  // 핀·보유 가전을 끌어 놓은 일 (평면도·3D 공통). d = {type, id, at}
  const dropAt = async (d) => {
    if (d.type === "pin") {
      const w = pinOnWall(d.at), p = home.pins.find((x) => x.pin_id === d.id);
      await editPin(p, { xz: w.xz, wall_id: w.wall_id });
    } else {
      const o = home.owned.find((x) => x.id === d.id);
      await editOwned(o, { place: placeBody(o.place, spot(d.at, o)) });
    }
    await changed();
  };

  // ---- 3D (dock): 바닥 그림은 onDraw로, 누르기·끌기는 편집기가 tap·drag·drop으로 넘긴다 ----
  let hoverAt = null, hoverFree = false, moving = null; // 붙을 자리 미리 보기, 끄는 중인 것 {mark, at, poly}
  const SNAP_M = 0.12, CLOSE_M = 0.25; // 3D는 화면 px 대신 바닥 m로 붙인다
  const selZone = () => (sel?.type === "zone" ? zones.find((q) => q.zone_id === sel.id) : null);
  const snap3d = (raw, free = false) => closesAt(draft, raw, CLOSE_M) ? { point: draft[0], kind: "end", guides: [], close: true }
    : snapZonePoint(raw, { walls: room.walls, zones, draft, tol: SNAP_M, free });
  const markList = () => [
    ...home.pins.map((p) => ({ mark: `p:${p.pin_id}`, xz: p.xz, y: p.height_m ?? 0.3, sel: sel?.type === "pin" && sel.id === p.pin_id })),
    ...home.owned.filter((o) => o.place).map((o) => ({ mark: `o:${o.id}`, xz: o.place.center_xz, y: o.size_m[1] / 2, r: Math.max(0.15, Math.min(o.size_m[0], o.size_m[2]) / 2), sel: sel?.type === "owned" && sel.id === o.id })),
  ];
  const draw3d = () => {
    if (!dock || !home) return;
    const z0 = selZone();
    const zs = zones.map((z) => ({ id: z.zone_id, name: panelZoneName(z), sel: z === z0,
      polygon: moving?.poly && z === z0 ? moving.poly : z.polygon_m }));
    const view = moving && moving.mark[0] !== "v" ? { ...home,
      pins: home.pins.map((p) => (`p:${p.pin_id}` === moving.mark ? { ...p, xz: moving.at } : p)),
      owned: home.owned.map((o) => (`o:${o.id}` === moving.mark ? { ...o, place: { ...o.place, center_xz: moving.at } } : o)) } : home;
    const snap = tool === "zone" && hoverAt ? snap3d(hoverAt, hoverFree) : null;
    onDraw?.({ edit: { zones: zs, draft, snap: snap && { point: snap.point, close: !!snap.close }, marks: markList(), placing: !!placing || tool !== "select", saved: zones }, marks: homeMarks(view) });
  };
  const markSel = (m) => (m[0] === "p" ? { type: "pin", id: m.slice(2) } : m[0] === "o" ? { type: "owned", id: m.slice(2) } : null);
  /** 3D 바닥을 눌렀다. mark = 누른 손잡이(없으면 null). 고르기 도구면 핀·가전·영역을 고르고, 아니면 찍는다 */
  const tap = guard(async (at, e = {}, mark = null) => {
    if (!home || !at) return;
    if (tool === "select" && !placing) {
      const near = mark ? markSel(mark) : (() => { const m = nearestMark(markList(), at, 0.25); return m && markSel(m.mark); })();
      if (near) { sel = sel?.id === near.id ? null : near; render(); return; }
      if (mark?.[0] === "v") return; // 고른 영역의 꼭짓점을 누르기만 한 것
      const hit = [...zones].reverse().find((z) => inPoly(at, z.polygon_m));
      pickZone(hit?.zone_id || null); render(); return;
    }
    await tapAt(at, () => snap3d(at, !!e.altKey));
  });
  const hover = (at, free = false) => { if (tool !== "zone") return; hoverAt = at; hoverFree = free; draw3d(); };
  /** 손잡이를 끌 수 있나: 고른 영역의 꼭짓점, 고르기 도구일 때 핀·보유 가전 */
  const canDrag = (mark) => tool === "select" && !placing && (mark[0] === "v" ? !!selZone() : true);
  const dragMark = (mark, at, o = {}) => {
    if (!at) return;
    if (mark[0] === "v") {
      const z = selZone(), i = +mark.slice(2);
      if (!z) return;
      const others = zones.filter((q) => q !== z);
      const p = snapZonePoint(at, { walls: room.walls, zones: others, draft: [], tol: SNAP_M, free: !!o.free }).point;
      moving = { mark, at: p, poly: moveVertex(z.polygon_m, i, p) || z.polygon_m, ok: !!moveVertex(z.polygon_m, i, p) };
    } else {
      if (!sel || `${sel.type[0]}:${sel.id}` !== mark) { sel = markSel(mark); render(); }
      moving = { mark, at };
    }
    draw3d();
  };
  const dropMark = guard(async (mark, at, o = {}) => {
    dragMark(mark, at, o);
    const m = moving;
    moving = null;
    if (!m) return;
    if (mark[0] !== "v") { await dropAt({ ...markSel(mark), at: m.at }); return; }
    const z = selZone();
    if (!m.ok || !z) { toast("영역 변이 서로 엇갈려서 옮기지 않았어요", true); draw3d(); return; }
    const r = await patchZone(z.zone_id, { polygon_m: m.poly, replace_overlap: true }); // 옆 영역을 덮으면 고친 영역이 차지
    hist.push({ type: "zone", id: z.zone_id, back: { polygon_m: z.polygon_m }, clip: r?.clip?.id });
    await changed();
  });
  /** 편집기 오른쪽 칸에 붙인다 (편집기가 칸을 다시 그릴 때마다 부른다) */
  const mount = (box) => { if (el.parentNode !== box) box.replaceChildren(el); if (home) draw3d(); };

  guard(async () => { await load(); render(); })();
  return { close, done, ...(dock ? { mount, tap, hover, canDrag, drag: dragMark, drop: dropMark } : {}) };
}

// 점이 다각형 안인가 (짝홀 규칙)
function inPoly([x, z], poly = []) {
  let inside = false;
  for (let i = 0, j = poly.length - 1; i < poly.length; j = i++) {
    const [xi, zi] = poly[i], [xj, zj] = poly[j];
    if ((zi > z) !== (zj > z) && x < ((xj - xi) * (z - zi)) / (zj - zi) + xi) inside = !inside;
  }
  return inside;
}

// ---------------- 구매 모달: 제품별 판정 ----------------
const itemLi = (i) => `<li class="uc-i ${ST_CLS[i.status]}"><span class="uc-st">${esc(i.status_ko)}</span><b>${esc(i.label)}</b><small>${esc(i.why)}</small></li>`;

/** 편집기 오른쪽(배치 화면): 놓은 제품마다 설비 판정 한 줄과 아직 남은 확인 항목만. 자세한 건 구매 창에서 */
export function utilitySideHtml(chk, nameOf) {
  const list = chk?.products || [], unl = chk?.owned_unlocated || [];
  if (!list.length && !unl.length) return "";
  const open = (u) => u.items.filter((i) => i.status !== "met" && i.status !== "na");
  const water = list.some((p) => (p.utility.needs || []).some((k) => k !== "power"));
  return `<div class="uc uc-side"><p class="uc-side-h"><b>${water ? "전원·급배수 연결" : "전원 연결"}</b><small>놓은 자리 기준으로 다시 계산해요</small></p>
    ${unl.length ? `<p class="uc-warn">${unl.map((o) => esc(o.label)).join(" · ")}</p>` : ""}
    <ul class="uc-side-list">${list.map((p) => {
      const u = p.utility, left = open(u);
      return `<li data-uc-pl="${esc(p.placement_id || "")}"><b>${esc(nameOf(p.sku) || p.name)}</b><span class="uc-h">${esc(p.headline)}</span>
        ${left.length ? `<small>${left.map((i) => esc(i.label)).join(" · ")}</small>` : `<small>${esc(u.summary)}</small>`}</li>`;
    }).join("")}</ul></div>`;
}

/** 제품마다: 공간 판정 · 설비 판정을 나눠서, 남은 확인 항목까지. 공기청정기만 있으면 급배수 이야기는 나오지 않는다. */
export function utilityOrderHtml(chk, nameOf) {
  if (!chk) return "";
  const shown = chk.products;
  const unl = chk.owned_unlocated || [];
  return `<div class="uc">${unl.length ? `<p class="uc-warn">${unl.map((o) => esc(o.label)).join(" · ")} · 자리를 몰라 겹침을 아직 못 봤어요</p>` : ""}
    <ul class="uc-list">${shown.map((p) => {
      const u = p.utility;
      return `<li class="uc-p${p.verdict === "no_fit" ? " nofit" : ""}"><details><summary><span class="nm">${esc(nameOf(p.sku) || p.name)}</span>
        <span class="uc-h">${esc(p.headline)}</span><span class="uc-s">${esc(u.summary)}</span></summary>
        <p class="uc-kind k-${u.plan_kind}">${PLAN_KIND[u.plan_kind]}${u.work_ko.length ? ` · ${esc(u.work_ko.join("·"))}` : ""}${p.default_hidden ? " · 기존 연결점 그대로 사용을 고르셔서 기본 추천은 아니에요" : ""}</p>
        <ul class="uc-items">${u.items.map(itemLi).join("")}</ul>
        ${u.missing.length ? `<p class="hint-sm">공식 자료에 아직 없는 값: ${esc(u.missing.join(", "))}</p>` : ""}
        ${(p.owned_moves || []).map((m) => `<p class="hint-sm">${esc(m.label)}</p>`).join("")}</details></li>`;
    }).join("")}</ul>
    <div class="row uc-act"><button type="button" class="ghost small" id="ucCopy">설치 전 확인 목록 복사</button><button type="button" class="linklike" id="ucShow">목록 보기</button></div>
    <pre class="uc-text" id="ucText" hidden></pre></div>`;
}

export function checklistText(chk, nameOf) {
  const L = ["[설치 전 확인 목록]", ""];
  for (const o of chk.owned_unlocated || []) L.push(`- ${o.label}`);
  for (const p of chk.products) {
    const u = p.utility;
    L.push(`■ ${nameOf(p.sku) || p.name} (${p.sku})`, `  ${p.headline}`, `  ${u.summary} · ${PLAN_KIND[u.plan_kind]}${u.work_ko.length ? ` (${u.work_ko.join("·")})` : ""}`);
    for (const i of u.items) L.push(`  - [${i.status_ko}] ${i.label}: ${i.why}`);
    if (u.missing.length) L.push(`  - 공식 기준 추가 확인 필요: ${u.missing.join(", ")}`);
    L.push("");
  }
  L.push("※ 판정은 표시한 위치와 공식 자료 기준이에요. 공사 여부와 비용은 현장 확인 뒤 정해져요.");
  return L.join("\n");
}

export function wireUtilityOrder(root, chk, nameOf) {
  const pre = root.querySelector("#ucText");
  if (!pre) return;
  const text = checklistText(chk, nameOf);
  root.querySelector("#ucShow").onclick = () => { pre.textContent = text; pre.hidden = !pre.hidden; };
  root.querySelector("#ucCopy").onclick = async () => {
    pre.textContent = text;
    try { await navigator.clipboard.writeText(text); toast("설치 전 확인 목록을 복사했어요"); }
    catch { pre.hidden = false; toast("복사가 막혀 있어요. 아래 목록을 직접 골라 복사해 주세요", true); }
  };
}
