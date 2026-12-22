// 하우니가 직접 하기 (12-21 지예): "냉장고 넣어 줘"라고 하면 지금 집에서 갈리는 것만 하나씩 묻고,
// 가상 커서가 왼쪽 목록을 눌러 제품을 찾고 3D 자리에 놓는다. 포인터로 고른 벽·영역에 "벽지 바꿔 줘"면 벽지·바닥 탭을 눌러 칠한다 (core/service_paint.py). 질문·추천·자리는 서버가 집 상태로 계산한다 (core/service_agent.py).
// 커서는 보여 주기만 한다. 실제 일은 deps의 함수가 기존 API로 한다 (되돌리기 한 번에 원래대로).
import { esc } from "./core.js";

const reduced = () => globalThis.matchMedia?.("(prefers-reduced-motion: reduce)").matches;
const wait = (ms) => new Promise((ok) => setTimeout(ok, ms));

/** 추천 칩: 질문마다 정확히 하나. 없으면 첫 번째 */
export const recommended = (q) => q.choices.find((c) => c.recommended) || q.choices[0];

/** 질문 하나. step/total은 '1/3'처럼 지금 몇 번째인지 */
export function questionHtml(q, step, total) {
  return `<p class="ag-q"><span class="ag-step">${step}/${total}</span>${esc(q.question)}</p>
    <div class="chips ag-chips">${q.choices.map((c, i) => `<button type="button" class="chip${c.recommended ? " ag-rec" : ""}" data-ag="${i}"${c.sub ? ` title="${esc(c.sub)}"` : ""}>${c.hex ? `<i class="ag-dot" style="background:${esc(c.hex)}"></i>` : ""}<span>${esc(c.label)}${c.recommended ? '<small>추천</small>' : ""}${c.meta ? `<em>${esc(c.meta)}</em>` : ""}</span></button>`).join("")}
    <button type="button" class="chip ghost" data-ag-auto>알아서 해 줘</button></div>`;
}

/** 단계 차례로: 커서가 at으로 가서 누르고 act를 한다. say는 커서 옆에 지금 하는 일. skip()하면 남은 움직임 없이 act만. alive()가 false면 멈춘다 */
export async function runSteps(steps, { cursor, alive = () => true }) {
  for (const s of steps) {
    if (!alive()) throw new Error("cancelled");
    if (s.say) cursor.say?.(s.say, s.why);
    const at = cursor.skipped ? null : await s.at?.();
    if (at) { await cursor.moveTo(at); await cursor.click(); }
    await s.act?.();
    if (s.after && !cursor.skipped) await wait(s.after);
  }
}

/** 화면 위 가상 커서. at = Element(가운데) | [x, y]. name은 이름표 (여러 개 띄울 때 누가 무엇을 하는지),
 *  say(무엇, 근거): 근거는 이름표 둘째 줄 (서버가 잰 숫자 그대로) */
export function createCursor(doc = document, name = "하우니", n = 0) {
  const el = doc.createElement("div");
  el.className = `ag-cursor${n ? ` ag-c${n + 1}` : ""}`;
  el.setAttribute("aria-hidden", "true");
  el.innerHTML = `<svg viewBox="0 0 24 24" class="ag-arrow"><path d="M4 2.5 19.5 13l-7 1.4 3.9 7.2-2.6 1.4-3.9-7.3L4 20.4z"/></svg><span class="ag-tag"><span class="ag-line"><b>${esc(name)}</b><span class="ag-do"></span></span><span class="ag-why"></span></span>`;
  let x = innerWidth * (0.7 - n * 0.12), y = innerHeight * (0.75 - n * 0.1);
  const c = {
    skipped: false, name, why: "",
    show() { if (!el.isConnected) doc.body.append(el); el.style.transform = `translate(${x}px,${y}px)`; el.classList.add("on"); },
    hide() { el.classList.remove("on"); setTimeout(() => el.remove(), 300); },
    skip() { c.skipped = true; el.classList.remove("on"); },
    tag(n) { c.name = n; const b = el.querySelector?.(".ag-line b"); if (b) b.textContent = n; },
    say(text, why = "") {
      c.why = why || "";
      const d = el.querySelector?.(".ag-do"), w = el.querySelector?.(".ag-why");
      if (d) d.textContent = text || "";
      if (w) w.textContent = c.why;
    },
    async moveTo(at) {
      const r = at?.getBoundingClientRect?.();
      const [nx, ny] = r ? [r.left + r.width / 2, r.top + r.height / 2] : at;
      if (!Number.isFinite(nx) || !Number.isFinite(ny)) return;
      const ms = reduced() ? 0 : Math.min(700, 250 + Math.hypot(nx - x, ny - y) * 0.6);
      el.style.transition = ms ? `transform ${ms}ms cubic-bezier(.3,.7,.2,1)` : "none";
      x = nx; y = ny; el.style.transform = `translate(${x}px,${y}px)`;
      if (ms) await wait(ms + 40);
    },
    async click() {
      if (reduced()) return;
      const ring = doc.createElement("span");
      ring.className = "ag-ring";
      ring.style.transform = `translate(${x}px,${y}px)`;
      doc.body.append(ring);
      el.classList.add("press");
      await wait(160);
      el.classList.remove("press");
      setTimeout(() => ring.remove(), 500);
      await wait(120);
    },
  };
  return c;
}

/** 답한 질문은 한 줄 꼬리표로 (질문 글은 툴팁): 되묻는 동안 대화창이 길어지지 않게 (12-22 지예) */
export function answered(q, choice, step, total, note = "") {
  return `<span class="ag-a" title="${esc(q.question)}"><span class="ag-step">${step}/${total}</span><b>${esc(choice.label)}</b>${note ? `<small>${esc(note)}</small>` : ""}</span>`;
}

/** 커서를 띄우고 fn(cursor)을 한다. 화면을 누르거나 Esc면 움직임을 건너뛰고 일만 마친다.
 *  deps: openBot(open), botOpen() — 계산하는 동안 X로 닫은 대화창은 끝난 뒤에도 닫아 둔다.
 *  opt.names: 커서 여러 개를 띄우고 fn(커서 배열)을 한다 (하부장·상부장을 동시에 세우기).
 *  opt.keepBot: 대화창 안 단추를 누르는 일이라 대화창을 건드리지 않는다 (열려 있으면 연 채로, 닫아 두었으면 닫힌 채로) */
export async function cursorRun(deps, fn, opt = {}) {
  const cursors = (opt.names || [null]).map((name, i) => createCursor(document, name || "하우니", i));
  // 건너뛰기만 한다: 그 누름·Esc가 아래 화면(3D 고르기·창 닫기)까지 가지 않게
  const skip = (e) => { if (e.type === "pointerdown" || e.key === "Escape") { e.stopPropagation(); e.preventDefault(); cursors.forEach((c) => c.skip()); } };
  addEventListener("pointerdown", skip, true); addEventListener("keydown", skip, true);
  const wasOpen = deps.botOpen?.() ?? true;
  if (!opt.keepBot) deps.openBot(false); // 휴대폰에서는 대화창이 3D를 가린다
  cursors.forEach((c) => c.show());
  try { await fn(opt.names ? cursors : cursors[0]); } finally {
    removeEventListener("pointerdown", skip, true); removeEventListener("keydown", skip, true);
    cursors.forEach((c) => c.hide());
    if (wasOpen && !opt.keepBot) deps.openBot(true);
  }
}

/** 대화 → 질문 → 커서로 놓기. deps는 remodel.js가 넘긴다:
 *  post, toast, openBot(open), botOpen() 대화창이 열려 있는지, alive(), spots(sku, replace) 자리·색,
 *  libTab() 목록 탭 단추, openCatalog(), searchBox(), search(text) 목록 거르기 → 이전 값, card(sku) 목록 카드,
 *  spotScreen(xz) 3D 자리의 화면 좌표(보이게 돌린 뒤), placed(id) 화면 좌표, remove(id), place(sku, spot) → 배치, batch(fn) 되돌리기 한 번,
 *  name(sku) 제품 이름.
 *  칠하기: finishTab()·openFinish() 벽지·바닥 탭, placeChip(id)·pickPlace(id) 칠할 곳, kindTab(kind)·showKind(kind) 벽지/바닥,
 *  swatch(finish, hex) 색 칩, paint(finish, hex, place) 영역 칠하기, paintWall(finish, hex, wallId) 벽 하나 칠하기 */
export function agentFlow(deps) {
  let acting = false, drop = null; // drop: 묻던 질문을 버린다 (답 안 하고 새로 말하면)
  const ask = (box, q, step, total) => new Promise((ok, no) => {
    const slot = document.createElement("div");
    slot.className = "ag-ask";
    slot.innerHTML = questionHtml(q, step, total);
    box.append(slot);
    deps.scroll?.();
    drop = () => { slot.innerHTML = '<p class="bot-sub">새 요청으로 넘어갔어요.</p>'; no(new Error("cancelled")); };
    const done = (choice, auto) => {
      drop = null;
      slot.className = "ag-ask ag-done";
      slot.innerHTML = answered(q, choice, step, total);
      ok({ choice, auto });
    };
    slot.querySelectorAll("[data-ag]").forEach((b) => (b.onclick = () => done(q.choices[+b.dataset.ag], false)));
    slot.querySelector("[data-ag-auto]").onclick = () => done(recommended(q), true);
  });

  // 질문에 차례로 답 받기. 고를 게 하나뿐이거나 '알아서 해 줘'면 무엇으로 정했는지만 남긴다
  const answerer = (box) => {
    const picked = {};
    let auto = false;
    const answer = async (q, step, total) => {
      if (auto || q.choices.length === 1) {
        picked[q.key] = recommended(q);
        box.insertAdjacentHTML("beforeend", answered(q, picked[q.key], step, total, q.choices.length === 1 ? q.one || "하나만 맞아요" : ""));
        return;
      }
      const r = await ask(box, q, step, total);
      picked[q.key] = r.choice; auto = r.auto;
    };
    return { picked, answer };
  };

  async function start(box, d) {
    if (acting) { box.innerHTML = "<p>지금 하던 일을 마친 뒤 다시 말해 주세요.</p>"; return; }
    drop?.();
    try {
      box.innerHTML = `<p>${esc(d.message)}</p>`;
      if (d.action === "paint") await paintRun(box, d);
      else if (d.action === "cabinet") await cabRun(box, d);
      else await placeRun(box, d);
    } catch (e) {
      if (e.message !== "cancelled") box.insertAdjacentHTML("beforeend", `<p>${esc(e.message || "하지 못했어요")}</p>`);
    } finally { acting = false; deps.scroll?.(); }
  }

  async function placeRun(box, d) {
    const { picked, answer } = answerer(box);
    // 1차: 바꿀지·모델. 2차(모델이 정해져야 알 수 있는 것): 자리·색
    const first = d.questions;
    let total = first.length + 2, n = 0;
    for (const q of first) await answer(q, ++n, total);
    const replace = picked.replace?.id === "replace" ? first.find((q) => q.key === "replace").targets : d.replace || [];
    const sku0 = picked.sku.sku;
    const got = await deps.spots(sku0, replace);
    if (!got.spots.length) { box.insertAdjacentHTML("beforeend", "<p>고른 모델이 들어갈 자리를 찾지 못했어요. 다른 모델로 다시 말해 주세요.</p>"); return; }
    const second = [
      { key: "spot", question: "어디에 둘까요?", choices: got.spots },
      ...(got.colors.length ? [{ key: "color", question: "색은 어떻게 할까요?", choices: got.colors }] : []),
    ];
    total = n + second.length;
    box.querySelectorAll(".ag-step").forEach((s) => (s.textContent = s.textContent.replace(/\/\d+$/, `/${total}`)));
    for (const q of second) await answer(q, ++n, total);
    const sku = picked.color?.sku || sku0, spot = picked.spot;
    box.insertAdjacentHTML("beforeend", `<p class="ag-go">${esc(spot.label)}에 놓아요<small>화면을 누르면 건너뛰어요</small></p>`);
    deps.scroll?.();
    acting = true;
    await act(sku, spot, replace);
    box.insertAdjacentHTML("beforeend", `<p>놓았어요. ${spot.verdict === "fit" ? "" : "설치 전에 자리를 한 번 확인해 주세요. "}되돌리기 한 번이면 원래대로 돌아가요.</p>`);
  }

  // 벽지·바닥 칠하기: 칠할 곳·색을 묻고, 커서가 벽지·바닥 탭 → 칠할 곳 → 벽지/바닥 → 색을 차례로 누른다
  async function paintRun(box, d) {
    if (d.wall_id) {
      const { choice: tone } = await ask(box, d.questions[0], 1, 1);
      if (deps.alive?.() === false) return;
      acting = true;
      await deps.paintWall(tone.finish_id, tone.hex, d.wall_id);
      box.insertAdjacentHTML("beforeend", `<p>선택한 벽을 ${esc(tone.label)} 색으로 바꿨어요. 되돌리기 한 번이면 원래대로 돌아가요.</p>`);
      return;
    }
    const { picked, answer } = answerer(box);
    const total = d.questions.length;
    let n = 0;
    for (const q of d.questions) await answer(q, ++n, total);
    const place = picked.place, tone = picked.tone, what = d.kind === "floor" ? "바닥" : "벽지";
    box.insertAdjacentHTML("beforeend", `<p class="ag-go">${esc(place.label)} ${what} · ${esc(tone.label)}<small>화면을 누르면 건너뛰어요</small></p>`);
    deps.scroll?.();
    acting = true;
    await withCursor((cursor) => runSteps([
      { at: () => deps.finishTab(), act: () => deps.openFinish(), after: 250 },
      { at: () => deps.placeChip(place.id), act: () => deps.pickPlace(place.id), after: 350 },
      { at: () => deps.kindTab(d.kind), act: () => deps.showKind(d.kind), after: 200 },
      { at: () => deps.swatch(tone.finish_id, tone.hex), act: () => deps.paint(tone.finish_id, tone.hex, place.id) },
    ], { cursor, alive: deps.alive }));
    box.insertAdjacentHTML("beforeend", `<p>${esc(place.label)} ${what}를 칠했어요. 되돌리기 한 번이면 원래대로 돌아가요.</p>`);
  }

  // ---- 맞춤장 짜기 (core/service_cabagent.py) ----
  // 포인터로 고른 벽: 어느 쪽·넣을 가전·모델·채우기·문 색·가전 칸 자리를 묻고, 서버가 계산한 안을 맞춤장 편집기에 띄운다.
  // 대화는 닫지 않는다. 띄운 뒤에도 '상부장 빼 줘'·'우드로'·'저장해 줘'를 받는다 (말은 deps.setCab으로 둔 맞춤장에 붙어 서버로 간다).
  let cab = null; // {wall_id, toward_xz, answers, options} 지금 짜는 맞춤장
  async function cabRun(box, d) {
    if (d.step === "save") return cabSave(box);
    if (d.step === "edit") return cabShow(box, d.cab, d.answers);
    if (d.options) cab = { ...d.cab, options: d.options };
    const { picked, answer } = answerer(box);
    const qs = d.questions || [];
    const live = (q) => !q.when || Object.entries(q.when).every(([k, ids]) => ids.includes(picked[k]?.id));
    let n = 0;
    for (const q of qs) {
      if (!live(q)) continue;
      const total = n + qs.filter((x) => !(x.key in picked) && live(x)).length;
      box.querySelectorAll(".ag-step").forEach((s) => (s.textContent = s.textContent.replace(/\/\d+$/, `/${total}`)));
      await answer(q, ++n, total);
    }
    if (d.step === "side") { // 벽 양쪽이 다 공간: 고른 쪽으로 처음부터 다시 묻는다
      const next = await deps.cabAgain(d.cab, picked.side.toward_xz);
      box.insertAdjacentHTML("beforeend", `<p>${esc(next.message)}</p>`);
      if (next.type === "agent" && next.action === "cabinet" && next.step !== "side") return cabRun(box, next);
      return;
    }
    const ans = { ...(d.answers || d.cab.answers || {}) };
    ans.apps = [...(ans.apps || [])];
    for (const q of qs) {
      const c = picked[q.key];
      if (!c) continue;
      if (q.key.startsWith("model:")) { ans.apps = ans.apps.filter((s) => !(q.replace || []).includes(s)); if (!ans.apps.includes(c.sku)) ans.apps.push(c.sku); }
      else if (["fill", "finish", "at"].includes(q.key)) ans[q.key] = c.id;
    }
    await cabShow(box, d.cab, ans);
  }

  async function cabShow(box, at, ans) {
    box.insertAdjacentHTML("beforeend", `<p class="ag-go">맞춤장 계산 중</p>`);
    deps.scroll?.();
    const plan = await deps.cabPlan(at.wall_id, at.toward_xz, ans);
    cab = { ...(cab?.wall_id === at.wall_id ? cab : {}), ...at, toward_xz: plan.inward_xz || at.toward_xz, answers: plan.answers };
    const session = () => deps.setCab({ wall_id: cab.wall_id, toward_xz: cab.toward_xz, label: cab.label || "", prompt: cab.prompt || "", answers: cab.answers });
    if (!plan.rows.base.length && !plan.rows.wall.length) { session(); cabStuck(box, plan); return; } // 둘 자리가 없으면 설계 창을 열지 않는다
    box.insertAdjacentHTML("beforeend", `<p class="ag-go">장을 하나씩 놓아요<small>화면을 누르거나 Esc면 건너뛰어요</small></p>`);
    deps.scroll?.();
    acting = true;
    let opened = false;
    try { opened = await cabBuild(plan); } finally { acting = false; }
    session(); // 설계 창을 연 뒤에: 창을 새로 열면 예전 창과 함께 예전 맞춤장 대화도 끝난다
    if (!opened) { box.insertAdjacentHTML("beforeend", "<p>설계 창을 열지 못했어요. 벽을 다시 골라 말해 주세요.</p>"); return; }
    cabCard(box, plan, deps.planBlock?.() || null);
  }

  // 커서가 벽을 눌러 빈 설계 창을 열고, 장을 한 줄 순서(하부 → 상부)로 하나씩 놓은 뒤 판정을 본다.
  // 놓기는 실제로 설계 창에 장을 하나씩 더한다 (되돌리기는 여기 들어오기 전 모습으로 한 번)
  async function cabBuild(plan) {
    const rows = [...plan.rows.base.map((r) => ["base", r]), ...plan.rows.wall.map((r) => ["wall", r])];
    const upTo = (n) => ({ ...plan, rows: { base: rows.slice(0, n).filter(([t]) => t === "base").map(([, r]) => r), wall: rows.slice(0, n).filter(([t]) => t === "wall").map(([, r]) => r) } });
    let opened = false;
    try {
      await withCursor((cursor) => runSteps([
        { say: "벽 고르기", at: () => deps.wallScreen(plan.wall_id), act: async () => { opened = await deps.openPlan(upTo(0)); if (!opened) throw new Error("cancelled"); }, after: 450 },
        ...rows.map((_, i) => {
          const spot = plan.spots?.[i];
          return { say: `${spot?.label || "장"} 놓기 ${i + 1}/${rows.length}`, at: () => (spot ? deps.screenAt(spot) : null), act: () => deps.stepPlan(upTo(i + 1)), after: 260 };
        }),
        { say: "판정 확인", at: () => deps.verdictBox(), act: () => deps.planReady(), after: 500 },
      ], { cursor, alive: deps.alive }));
    } catch (e) { if (e.message !== "cancelled" || opened) throw e; }
    return opened;
  }

  // 둘 자리가 없다: 까닭과 함께, 걸린 가구를 치우고 다시 짜거나 다른 벽을 고르게 한다
  function cabStuck(box, plan) {
    const el = document.createElement("div");
    el.className = "ag-cab";
    const clear = (plan.blockers || []).slice(0, 2);
    el.innerHTML = `<p>${esc(plan.message)}</p><div class="chips ag-chips">${clear.map((b) => `<button type="button" class="chip ag-rec" data-cab="clear" data-id="${esc(b.id)}">${esc(b.label)} 치우고 다시 짜기</button>`).join("")}<button type="button" class="chip" data-cab="wall">다른 벽 고르기</button></div>
      <p class="bot-sub">다른 모델이나 채우기로 말해 주어도 다시 짤게요.</p>`;
    box.append(el);
    deps.scroll?.();
    cabChips(el, null);
  }

  // 띄운 안: 숫자·판정만 줄로, 고칠 것은 칩으로 (말로도 된다). block: 설계 창이 저장을 막은 까닭 (있으면 저장 칩 대신 까닭)
  function cabCard(box, plan, block) {
    const cats = plan.apps_info || [];
    const more = (cab.options?.more || []).filter((c) => !cats.some((a) => a.category === c.id));
    const chips = [
      block ? "" : `<button type="button" class="chip ag-rec" data-cab="save">이대로 저장</button>`,
      ...(plan.blockers || []).slice(0, 1).map((b) => `<button type="button" class="chip" data-cab="clear" data-id="${esc(b.id)}">${esc(b.label)} 치우고 다시 짜기</button>`),
      ...cats.filter((a) => a.more_models !== false).map((a) => `<button type="button" class="chip" data-cab="say" data-say="다른 ${esc(a.label)} 보여 줘">다른 ${esc(a.label)}</button>`),
      cab.options?.fill ? `<button type="button" class="chip" data-cab="fill">채우기 바꾸기</button>` : "",
      cab.options?.finish ? `<button type="button" class="chip" data-cab="finish">문 색 바꾸기</button>` : "",
      ...more.map((c) => `<button type="button" class="chip ghost" data-cab="say" data-say="${esc(c.label)}도 넣어 줘">+ ${esc(c.label)}</button>`),
    ].join("");
    document.querySelectorAll(".ag-cab .ag-chips").forEach((x) => x.remove()); // 예전 안의 칩은 치운다 (지금 안만 고친다)
    const el = document.createElement("div");
    el.className = "ag-cab";
    el.innerHTML = `<p>${esc(plan.message)}</p>${plan.summary.length ? `<ul class="ag-sum">${plan.summary.map((s) => `<li>${esc(s)}</li>`).join("")}</ul>` : ""}
      ${block ? `<p class="ag-no">아직 저장할 수 없어요. ${esc(block)}</p>` : ""}
      <div class="chips ag-chips">${chips}</div><p class="bot-sub">말로도 고쳐요 (예: 상부장 빼 줘)</p>`;
    box.append(el);
    deps.scroll?.();
    cabChips(el, plan.wall_id);
  }

  // 칩 누르기. wall: 띄운 안이 있는 벽 (설계 창이 닫혔으면 다시 고르게). 없으면 아직 띄운 안이 없다
  function cabChips(el, wall) {
    el.querySelectorAll("[data-cab]").forEach((b) => (b.onclick = async () => {
      if (acting) return;
      const k = b.dataset.cab;
      if (k === "wall") { // 포인터를 켜고 하던 말(벽 번호 뺀)을 입력란에 남긴다: 다른 벽을 누르면 번호가 앞에 들어간다
        deps.otherWall((cab.prompt || "").replace(/#[0-9a-f]{4,8}(?![0-9a-z])/gi, "").replace(/\s+/g, " ").trim());
        return;
      }
      if (wall && !deps.editing(wall)) { el.querySelector(".chips")?.remove(); el.insertAdjacentHTML("beforeend", "<p>설계 창이 닫혔어요. 벽을 다시 골라 말해 주세요.</p>"); return; }
      el.querySelector(".chips")?.remove();
      try {
        if (k === "save") await cabSave(el);
        else if (k === "clear") { await deps.clearObjects([b.dataset.id]); await cabShow(el, cab, cab.answers); }
        else if (k === "say") deps.say(b.dataset.say);
        else { // 채우기·문 색: 그 질문만 다시 묻고 다시 계산
          const { picked, answer } = answerer(el);
          await answer({ ...cab.options[k], choices: cab.options[k].choices.map((c) => ({ ...c, recommended: c.id === cab.answers[k] })) }, 1, 1);
          await cabShow(el, cab, { ...cab.answers, [k]: picked[k].id });
        }
      } catch (e) { if (e.message !== "cancelled") el.insertAdjacentHTML("beforeend", `<p>${esc(e.message || "하지 못했어요")}</p>`); }
      deps.scroll?.();
    }));
  }

  async function cabSave(box) {
    acting = true;
    let r = null;
    try {
      await withCursor((cursor) => runSteps([{ at: () => deps.saveButton(), act: async () => { r = await deps.saveRun(); } }], { cursor, alive: deps.alive }));
    } finally { acting = false; }
    box.insertAdjacentHTML("beforeend", r?.ok ? "<p>저장했어요. 설계 창에서 더 고치거나, 이어서 말해 주세요.</p>"
      : `<p>아직 저장하지 못했어요. ${esc(r?.reason || "설계 창을 확인해 주세요")}</p>`);
    deps.scroll?.();
  }

  const withCursor = (fn) => cursorRun(deps, fn);

  async function act(sku, spot, replace) {
    let before = null;
    try {
      await withCursor((cursor) => deps.batch(() => runSteps([
        ...replace.map((id) => ({ at: () => deps.placed(id), act: () => deps.remove(id), after: 150 })),
        { at: () => deps.libTab(), act: () => deps.openCatalog(), after: 200 },
        { at: () => deps.searchBox(), act: () => typeName(cursor, sku, (t) => { const was = deps.search(t); if (before === null) before = was; }), after: 250 },
        { at: () => deps.card(sku), after: 200 },
        { at: () => deps.spotScreen(spot.pose.center_xz), act: () => deps.place(sku, spot) },
      ], { cursor, alive: deps.alive })));
    } finally { if (before !== null) deps.search(before); }
  }

  // 검색칸에 한 글자씩 (건너뛰거나 움직임 줄이기면 한 번에)
  async function typeName(cursor, text, set) {
    if (cursor.skipped || reduced()) { set(text); return; }
    for (let i = 1; i <= text.length; i++) { set(text.slice(0, i)); await wait(35); if (cursor.skipped) { set(text); return; } }
  }

  return { start, acting: () => acting };
}
