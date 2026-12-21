// 하우니로 공간 꾸미기 (12-22 지예): 포인터로 고른 벽에 "주방 꾸며 줘" → 스타일 하나 고르기 → 서버가 치우고 장·마감을 깐다
// (core/service_space.py) → 커서 둘이 치운 것을 빼고 하부장·상부장을 동시에 세워 보여 준다 (이름표에 서버가 잰 근거 한 줄)
// → 빈 가전 칸마다 넣을 가전을 이 카드에서 고른다 ('추천대로'면 커서가 추천 칩을 직접 누른다).
// 계산·판정·저장은 서버가 한다. 여기는 카드와 보여 주기만 (되돌리기 한 번이면 꾸미기 전으로).
import { esc } from "./core.js";
import { cursorRun, runSteps } from "./hauniact.js";

const MAX = { clear: 8, base: 8, upper: 6 }; // 단계가 많으면 묶는다 (한 단계마다 3D를 다시 그린다)
const LANES = ["하부장", "상부장"]; // 커서 둘이 동시에: 아래 줄(하부장·키큰장·틈막이판)과 위 줄(상부장·후드장)
const SPACE_KO = { kitchen: "주방" };
const VERDICT_KO = { fit: "적합", conditional: "조건부", no_fit: "안 맞아요", unknown: "판정 불가" };
const HEX = /^#[0-9a-f]{3,8}$/i;

const groups = (xs, most) => {
  const k = Math.ceil(xs.length / most) || 1, out = [];
  for (let i = 0; i < xs.length; i += k) out.push(xs.slice(i, i + k));
  return out;
};

// 설계 규칙으로 자리를 정한 장(key: 싱크·인덕션·냉장고 칸·후드장·틈막이판)은 따로, 그 사이 수납장만 묶는다 (근거가 묶음에 가려지지 않게)
const keyGroups = (xs, most) => {
  const out = [], free = xs.filter((x) => !x.key).length, slots = Math.max(1, most - xs.filter((x) => x.key).length);
  const k = Math.max(1, Math.ceil(free / slots));
  let run = [];
  for (const x of xs) {
    if (x.key) { if (run.length) out.push(run); run = []; out.push([x]); continue; }
    run.push(x);
    if (run.length >= k) { out.push(run); run = []; }
  }
  if (run.length) out.push(run);
  return out;
};

const lane = (items, most, say, key = false) => (key ? keyGroups : groups)(items, most).map((g, i, all) =>
  ({ ids: g.map((x) => x.id), kind: g[0].kind, at: { xz: g[0].xz, y: g[0].y }, say: say(g[0], i + 1, all.length), why: g[0].why || "" }));

/** 커서 일감: 치울 것(장 안 가전은 장과 같이 빠지니 빼고), 하부장 줄, 상부장 줄. 단계마다 커서가 가리킬 곳(at: 물건 가운데 높이)과
 *  서버가 잰 근거 한 줄(why). 장면은 sceneOf가 만든다 */
export function lanesOf(ss0, out) {
  const have = new Set(out.scene_state.placements.map((x) => x.placement_id));
  const mods = (out.modules || []).filter((m) => have.has(m.id));
  return {
    clear: lane((out.cleared || []).filter((c) => !c.inside), MAX.clear, (c, i, n) => `${c.label} 치우기 ${i}/${n}`),
    base: lane(mods.filter((m) => m.lane !== "upper"), MAX.base, (m, i, n) => `${m.label} ${i}/${n}`, true),
    upper: lane(mods.filter((m) => m.lane === "upper"), MAX.upper, (m, i, n) => `${m.label} ${i}/${n}`, true),
  };
}

/** 지금까지 한 일로 그릴 장면. 치우는 동안: 처음 장면에서 뺀 것만 (장을 빼면 장 안 가전도 같이). 세우는 동안: 남긴 것 + 세운 장(장 안 가전 같이).
 *  마감·식탁은 마지막에 서버 장면 그대로 그린다. 처음 장면은 바꾸지 않는다 */
export function sceneOf(ss0, out, { gone, hid, shown, building }) {
  const hidden_objects = [...new Set([...(ss0.hidden_objects || []), ...hid])];
  if (!building) {
    return { ...ss0, hidden_objects, placements: ss0.placements.filter((x) => !gone.has(x.placement_id) && !gone.has(x.in_cab) && !gone.has(x.host_of)) };
  }
  const ids0 = new Set(ss0.placements.map((x) => x.placement_id));
  return { ...ss0, hidden_objects, placements: out.scene_state.placements.filter((x) => ids0.has(x.placement_id)
    || shown.has(x.placement_id) || shown.has(x.in_cab) || shown.has(x.host_of)) };
}

/** 설계 근거: 작업 삼각형·손질 작업대·키큰장 자리·창 앞 상부장. 숫자는 서버가 잰 그대로, 권장과 다르면 표시 */
export const basisHtml = (rows) => rows?.length ? `<details class="sp-basis"><summary>설계 근거 ${rows.length}가지</summary><ul>${rows.map((r) =>
  `<li class="${r.ok ? "ok" : "no"}"><span>${esc(r.label)}</span><b>${esc(r.value)}</b>${r.ok ? "" : "<em>권장과 달라요</em>"}</li>`).join("")}</ul></details>` : "";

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
  let busy = false, live = null, pending = null; // live: 지금 카드. 예전 카드의 칸은 되돌렸거나 다시 꾸며 없어졌을 수 있다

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
      if (k === "bay") return (pending = setBay(st, render, b.dataset.id, b.dataset.sku));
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
    return `${head}${look}${summaryHtml(o.summary)}${basisHtml(o.basis)}${(o.notes || []).slice(0, 2).map((n) => `<p class="sp-note">${esc(n)}</p>`).join("")}
      ${bays.length ? `<p class="sp-q">${empty ? `빈 칸 ${empty}곳에 넣을 가전을 골라요` : "가전 칸"}</p>${bays.map((b) => bayHtml(b, st.got[b.id])).join("")}` : ""}
      <div class="chips ag-chips">${st.styles?.length ? '<button type="button" class="chip" data-sp="restyle">다른 스타일로</button>' : ""}</div>
      <p class="bot-sub">되돌리기 한 번이면 꾸미기 전으로 돌아가요</p>`;
  }

  async function build(st, render) {
    busy = true;
    st.phase = "working"; st.fail = null; st.got = {};
    render();
    deps.hold(true); // 서버가 저장한 새 장면을 다시 읽기가 먼저 그리지 않게, 부르기 전에 멈춘다 (안 그러면 커서가 누르기도 전에 치울 것이 사라진다)
    let held = true;
    try {
      const ss0 = deps.state();
      // '추천대로'여도 칸은 비워 두고 꾸민 뒤, 커서가 이 카드의 추천 칩을 직접 눌러 넣는다 (사람이 누르는 것과 같은 길·같은 판정)
      const res = await deps.design({ space: st.intent.space, wall_id: st.intent.wall_id, style: st.style.id, clear: !!st.intent.clear, fill: false });
      if (!res?.ok) { st.phase = "failed"; st.fail = res || {}; return; }
      deps.remember();
      st.out = res; st.style = res.style || st.style;
      held = false; // 이제 play가 풀고 저장된 장면으로 맞춘다
      await play(st, ss0, res);
      st.phase = "done";
    } catch (e) {
      if (e.message === "cancelled") { st.phase = st.out ? "done" : "failed"; st.fail ??= { reasons: ["화면을 떠나 멈췄어요"] }; }
      else { st.phase = st.out ? "done" : "failed"; st.fail = { reasons: [e.message || "꾸미지 못했어요"], would_clear: [] }; }
    } finally { if (held) deps.hold(false); busy = false; render(); }
    if (st.phase === "done" && st.intent.fill && deps.alive()) await fillBays(st, render);
  }

  // 빈 칸마다 추천 칩을 커서가 누른다. 누르면 카드가 받아 setBay로 넣는다.
  // 대화창을 X로 닫아 두었으면 열지 않고 커서 없이 넣기만 한다 (칩이 안 보이면 커서가 갈 곳도 없다)
  async function fillBays(st, render) {
    const todo = (st.out.bays || []).map((b) => [b, (b.options || []).find((o) => o.recommended)]).filter(([b, o]) => o && !(st.got[b.id]?.sku ?? b.sku));
    if (!todo.length) return;
    if (!deps.botOpen?.()) { for (const [b, o] of todo) await setBay(st, render, b.id, o.sku); return; }
    const chip = (b, o) => live?.querySelector(`[data-sp="bay"][data-id="${b.id.replace(/"/g, "")}"][data-sku="${o.sku.replace(/"/g, "")}"]`);
    await cursorRun(deps, (cursor) => runSteps(todo.map(([b, o], i) => ({
      say: `${b.label} ${i + 1}/${todo.length}`, why: `${shortName(o.name)} · 추천 모델 · 칸 폭 ${Number(b.w_mm).toLocaleString("ko-KR")} mm`,
      at: () => { const c = chip(b, o); c?.scrollIntoView?.({ block: "nearest" }); return c || null; },
      act: async () => { chip(b, o)?.click(); await pending; },
      after: 250,
    })), { cursor, alive: deps.alive }), { keepBot: true }).catch(() => {});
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

  // 서버는 이미 저장했다. 다시 읽기를 멈춘 채로 커서 둘이 먼저 같이 치운 뒤 하부장·상부장을 동시에 세워 그린다.
  // 끝나면 저장된 장면으로 맞춘다 (건너뛰면 남은 일은 그리지 않고 마지막 장면만)
  async function play(st, ss0, res) {
    const L = lanesOf(ss0, res), done = { gone: new Set(), hid: new Set(), shown: new Set(), building: false };
    const mark = (s) => {
      if (s.kind === "object") s.ids.forEach((id) => done.hid.add(id));
      else if (done.building) s.ids.forEach((id) => done.shown.add(id));
      else s.ids.forEach((id) => done.gone.add(id));
    };
    const step = (cursor, s) => ({ say: s.say, why: s.why, at: s.at ? () => deps.screenOf(s.at.xz, s.at.y) : null,
      act: () => { mark(s); if (!cursor.skipped) deps.show(sceneOf(ss0, res, done)); }, after: 160 });
    // 한 손이 멈추면 다른 손도 다음 단계에서 멈춘다 (alive). 실패는 둘 다 끝난 뒤 하나만 알린다
    const both = async (jobs) => { const r = await Promise.allSettled(jobs); const bad = r.find((x) => x.status === "rejected"); if (bad) throw bad.reason; };
    try { // 다시 읽기는 build가 꾸미기를 부르기 전에 멈춰 두었다
      await cursorRun(deps, async (cs) => {
        cs[0].say("꾸밀 자리 보기", `${res.layout_ko || ""} ${(res.walls || []).length ? `벽 ${res.walls.length}면` : ""}`.trim());
        await deps.frame(st.intent.wall_id, framePts(res), frameDir(res));
        if (L.clear.length) {
          cs.forEach((c) => c.tag("치우기"));
          await both(cs.map((c, k) => runSteps(L.clear.filter((_, i) => i % cs.length === k).map((s) => step(c, s)), { cursor: c, alive: deps.alive })));
          cs.forEach((c, k) => c.tag(LANES[k]));
        }
        done.building = true;
        await both([L.base, L.upper].map((ss, k) => runSteps(ss.map((s) => step(cs[k], s)), { cursor: cs[k], alive: deps.alive })));
        cs.forEach((c) => c.say("마감", ""));
        deps.show(res.scene_state);
        if (!cs[0].skipped) await new Promise((r) => setTimeout(r, 300));
      }, { names: LANES });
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
