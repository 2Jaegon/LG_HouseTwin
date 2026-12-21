// 하우니로 공간 꾸미기 (12-22 지예): 포인터로 고른 벽에 "주방 꾸며 줘" → 스타일 하나 고르기 → 서버가 치우고 장·마감을 깐다
// (core/service_space.py) → 커서가 치운 것을 하나씩 빼고 장을 하나씩 세워 보여 준다 → 빈 가전 칸마다 넣을 가전을 이 카드에서 고른다.
// 계산·판정·저장은 서버가 한다. 여기는 카드와 보여 주기만 (되돌리기 한 번이면 꾸미기 전으로).
import { esc } from "./core.js";
import { cursorRun, runSteps } from "./hauniact.js";

const MAX_CLEAR = 8, MAX_BUILD = 12; // 단계가 많으면 묶는다 (한 단계마다 3D를 다시 그린다)
const SPACE_KO = { kitchen: "주방" };
const VERDICT_KO = { fit: "적합", conditional: "조건부", no_fit: "안 맞아요", unknown: "판정 불가" };
const HEX = /^#[0-9a-f]{3,8}$/i;

const groups = (xs, most) => {
  const k = Math.ceil(xs.length / most) || 1, out = [];
  for (let i = 0; i < xs.length; i += k) out.push(xs.slice(i, i + k));
  return out;
};

/** 보여 줄 장면 차례: 치우기(장 안 가전은 장과 같이) → 장 하나씩(장 안 가전 같이) → 마지막에 서버 장면 그대로(마감·식탁).
 *  at: 커서가 가리킬 곳 (물건 가운데 높이). 처음 장면은 바꾸지 않는다 */
export function stagesOf(ss0, out) {
  const fin = out.scene_state, steps = [];
  const gone = new Set(), hid = [...(ss0.hidden_objects || [])];
  let pls = ss0.placements;
  const tops = groups((out.cleared || []).filter((c) => !c.inside), MAX_CLEAR);
  tops.forEach((g, i) => {
    for (const c of g) {
      if (c.kind === "object") { if (!hid.includes(c.id)) hid.push(c.id); } else gone.add(c.id);
    }
    pls = ss0.placements.filter((x) => !gone.has(x.placement_id) && !gone.has(x.in_cab) && !gone.has(x.host_of));
    steps.push({ kind: "clear", at: { xz: g[0].xz, y: g[0].y }, say: `${g[0].label} 치우기 ${i + 1}/${tops.length}`,
      ss: { ...ss0, placements: pls, hidden_objects: [...hid] } });
  });
  const ids0 = new Set(ss0.placements.map((x) => x.placement_id)), have = new Set(fin.placements.map((x) => x.placement_id));
  const kept = fin.placements.filter((x) => ids0.has(x.placement_id));
  const shown = new Set(), mods = groups((out.modules || []).filter((m) => have.has(m.id)), MAX_BUILD);
  mods.forEach((g, i) => {
    g.forEach((m) => shown.add(m.id));
    const add = fin.placements.filter((x) => !ids0.has(x.placement_id) && (shown.has(x.placement_id) || shown.has(x.in_cab) || shown.has(x.host_of)));
    steps.push({ kind: "build", at: { xz: g[0].xz, y: g[0].y }, say: `${g[0].label} ${i + 1}/${mods.length}`,
      ss: { ...ss0, placements: [...kept, ...add], hidden_objects: [...hid] } });
  });
  steps.push({ kind: "finish", at: null, say: "마감", ss: fin });
  return steps;
}

const swatch = (palette) => `<span class="sp-sw" aria-hidden="true">${(palette || []).slice(0, 4).map((h) => `<i style="background:${HEX.test(h) ? h : "transparent"}"></i>`).join("")}</span>`;

export const styleTilesHtml = (styles) => `<div class="sp-styles" role="group" aria-label="스타일">${styles.map((s) =>
  `<button type="button" class="sp-style${s.recommended ? " sp-rec" : ""}" data-sp="style" data-id="${esc(s.id)}">${swatch(s.palette)}<b>${esc(s.label)}</b>${s.recommended ? "<small>추천</small>" : ""}</button>`).join("")}</div>`;

export const intentHtml = (it) => `<p class="sp-intent"><span>${esc(it.label)}</span><span>${esc(SPACE_KO[it.space] || it.space)}</span>${it.clear ? "<span>치우고</span>" : ""}${it.fill ? "<span>가전까지</span>" : ""}</p>`;

export const summaryHtml = (rows) => rows?.length ? `<dl class="sp-sum">${rows.map((r) => `<div><dt>${esc(r.k)}</dt><dd>${esc(r.v)}</dd></div>`).join("")}</dl>` : "";

// 칩에는 브랜드·라인 이름을 떼고 짧게 (전체 이름은 툴팁). "LG 디오스 AI 오브제컬렉션 냉장고 Fit & Max" → "냉장고 Fit & Max"
const shortName = (n) => { const t = String(n || "").replace(/^(?:(?:LG|디오스|DIOS|AI|오브제\s?컬렉션)\s+)+/i, ""); return t.length > 22 ? `${t.slice(0, 21)}…` : t; };

/** 가전 칸 하나: 지금 든 것(없으면 빈 칸)·판정과 넣을 후보 칩. got = 이 카드에서 넣은 결과 {sku, verdict, reason} */
export function bayHtml(b, got = null) {
  const now = got?.sku ?? b.sku, verdict = got ? got.verdict : now === b.sku ? b.verdict : null;
  const tag = verdict ? `<span class="sp-v v-${esc(verdict)}">${esc(VERDICT_KO[verdict] || verdict)}</span>`
    : got?.busy ? '<span class="sp-v sp-empty">넣는 중</span>'
      : now ? `<span class="sp-v v-unknown">${esc(now)}</span>` : '<span class="sp-v sp-empty">빈 칸</span>';
  return `<div class="sp-bay"><p><b>${esc(b.label)}</b><span class="sp-w">${Number(b.w_mm).toLocaleString("ko-KR")} mm</span>${tag}</p>
    ${got?.reason ? `<p class="sp-why">${esc(got.reason)}</p>` : ""}
    <div class="chips sp-opts">${(b.options || []).map((o) => `<button type="button" class="chip${o.recommended ? " sp-rec" : ""}${o.sku === now ? " on" : ""}" data-sp="bay" data-id="${esc(b.id)}" data-sku="${esc(o.sku)}" title="${esc(o.name)}" aria-pressed="${o.sku === now}">${esc(shortName(o.name))}${o.recommended ? "<small>추천</small>" : ""}<em>${esc(o.sku)}</em></button>`).join("")}</div></div>`;
}

/** deps (remodel.js): design(body) POST /space-design, state() 지금 장면, show(ss) 화면에만 그리기, hold(on) 다시 읽기 멈춤,
 *  frame(wall_id) 그 벽이 보이게 (시점이 멈출 때까지), screenOf(xz, y) 화면 좌표(안 보이면 null), remember() 되돌리기 한 번,
 *  refresh() 저장된 장면 다시 읽기, setBay(id, sku) → {verdict, reason}, otherWall(), openBot·botOpen·alive·scroll (커서) */
export function spaceFlow(deps) {
  let busy = false, live = null; // live: 지금 카드. 예전 카드의 칸은 되돌렸거나 다시 꾸며 없어졌을 수 있다

  async function start(box, d) {
    if (busy) { box.innerHTML = "<p>지금 꾸미는 중이에요. 끝난 뒤 다시 말해 주세요.</p>"; return; }
    const card = document.createElement("div");
    card.className = "sp-card";
    box.innerHTML = "";
    box.append(card);
    if (live) { live.classList.add("sp-old"); live.querySelectorAll("button").forEach((b) => { b.disabled = true; }); }
    live = card;
    const st = { intent: { ...d.intent }, styles: d.styles || null, style: d.style || null, phase: d.step === "build" && d.style ? "working" : "style",
      ask: d.message, out: null, fail: null, got: {} };
    const render = () => { card.innerHTML = view(st); deps.scroll?.(); };
    card.onclick = (e) => {
      const b = e.target.closest?.("[data-sp]");
      if (!b || b.disabled || busy || card !== live) return;
      const k = b.dataset.sp;
      if (k === "style") { st.style = (st.styles || []).find((s) => s.id === b.dataset.id) || st.style; return build(st, render); }
      if (k === "retry") { st.intent.clear = true; return build(st, render); }
      if (k === "restyle") { st.phase = "style"; st.ask = "어떤 스타일로 다시 꾸밀까요?"; render(); return; }
      if (k === "wall") { deps.otherWall?.(); return; }
      if (k === "bay") return setBay(st, render, b.dataset.id, b.dataset.sku);
    };
    if (st.phase === "working") return build(st, render);
    render();
  }

  function view(st) {
    const head = intentHtml(st.intent);
    if (st.phase === "style") return `${head}<p class="sp-q">${esc(st.ask || "어떤 스타일로 꾸밀까요?")}</p>${styleTilesHtml(st.styles || [])}`;
    const look = st.style ? `<p class="sp-look">${swatch(st.style.palette)}<b>${esc(st.style.label)}</b></p>` : "";
    if (st.phase === "working") return `${head}${look}<p class="sp-go" role="status">치우고 장을 놓는 중<small>화면을 누르면 건너뛰어요</small></p>`;
    if (st.phase === "failed") {
      const [why, ...more] = st.fail.reasons || [];
      const can = (st.fail.would_clear || []).slice(0, 2);
      return `${head}${look}<p class="ag-no">${esc(why || "꾸미지 못했어요")}</p>${more.slice(0, 2).map((r) => `<p class="sp-note">${esc(r)}</p>`).join("")}
        <div class="chips ag-chips">${can.length && !st.intent.clear ? `<button type="button" class="chip ag-rec" data-sp="retry">${esc(can.join("·"))} 치우고 다시 꾸미기</button>` : ""}<button type="button" class="chip" data-sp="wall">다른 벽 고르기</button></div>`;
    }
    const o = st.out;
    const bays = o.bays || [];
    const empty = bays.filter((b) => !(st.got[b.id]?.sku ?? b.sku)).length;
    return `${head}${look}${summaryHtml(o.summary)}${(o.notes || []).slice(0, 2).map((n) => `<p class="sp-note">${esc(n)}</p>`).join("")}
      ${bays.length ? `<p class="sp-q">${empty ? `빈 칸 ${empty}곳에 넣을 가전을 골라요` : "가전 칸"}</p>${bays.map((b) => bayHtml(b, st.got[b.id])).join("")}` : ""}
      <div class="chips ag-chips">${st.styles?.length ? '<button type="button" class="chip" data-sp="restyle">다른 스타일로</button>' : ""}</div>
      <p class="bot-sub">되돌리기 한 번이면 꾸미기 전으로 돌아가요</p>`;
  }

  async function build(st, render) {
    busy = true;
    st.phase = "working"; st.fail = null; st.got = {};
    render();
    try {
      const ss0 = deps.state();
      const res = await deps.design({ space: st.intent.space, wall_id: st.intent.wall_id, style: st.style.id, clear: !!st.intent.clear, fill: !!st.intent.fill });
      if (!res?.ok) { st.phase = "failed"; st.fail = res || {}; return; }
      deps.remember();
      st.out = res; st.style = res.style || st.style;
      await play(st, ss0, res);
      st.phase = "done";
    } catch (e) {
      if (e.message === "cancelled") { st.phase = st.out ? "done" : "failed"; st.fail ??= { reasons: ["화면을 떠나 멈췄어요"] }; }
      else { st.phase = st.out ? "done" : "failed"; st.fail = { reasons: [e.message || "꾸미지 못했어요"], would_clear: [] }; }
    } finally { busy = false; render(); }
  }

  // 시점에 담을 자리: 놓을 장 + 그 근처에서 치울 것 (영역이 없으면 집 반대편 주방 가전까지 치우는데, 그것까지 담으면 너무 멀어진다)
  const framePts = (res) => {
    const mods = (res.modules || []).map((m) => m.xz);
    const near = (p) => !mods.length || mods.some((q) => Math.hypot(p[0] - q[0], p[1] - q[1]) < 2.5);
    return [...mods, ...(res.cleared || []).map((c) => c.xz).filter(near)];
  };

  // 보는 쪽: 장 앞면들이 보는 방향의 평균 (ㄱ자면 모서리 맞은편). 줄 옆에서 보면 앞 장이 뒤 장을 가려 커서가 엉뚱한 장을 누른다
  const frameDir = (res) => {
    const s = (res.modules || []).reduce((a, m) => [a[0] + (m.front?.[0] || 0), a[1] + (m.front?.[1] || 0)], [0, 0]), n = Math.hypot(...s);
    return n > 1e-6 ? [s[0] / n, s[1] / n] : null;
  };

  // 서버는 이미 저장했다. 다시 읽기를 멈추고 단계 장면을 차례로 그린 뒤 저장된 장면으로 맞춘다 (건너뛰면 마지막 장면만)
  async function play(st, ss0, res) {
    const stages = stagesOf(ss0, res);
    deps.hold(true);
    try {
      await cursorRun(deps, (cursor) => runSteps([
        { say: "꾸밀 자리 보기", act: () => deps.frame(st.intent.wall_id, framePts(res), frameDir(res)) },
        ...stages.map((s, i) => ({ say: s.say, at: s.at ? () => deps.screenOf(s.at.xz, s.at.y) : null,
          act: () => (cursor.skipped && i < stages.length - 1 ? null : deps.show(s.ss)), after: s.kind === "finish" ? 300 : 160 })),
      ], { cursor, alive: deps.alive }));
    } finally { deps.hold(false); await deps.refresh(); }
  }

  async function setBay(st, render, id, sku) {
    busy = true;
    st.got[id] = { ...(st.got[id] || {}), busy: true, verdict: null };
    render();
    try {
      const r = await deps.setBay(id, sku);
      st.got[id] = { sku, verdict: r.verdict, reason: r.reason };
    } catch (e) {
      st.got[id] = { sku: st.got[id]?.sku ?? null, verdict: "no_fit", reason: e.message || "넣지 못했어요" };
    } finally { busy = false; render(); }
  }

  return { start, busy: () => busy };
}
