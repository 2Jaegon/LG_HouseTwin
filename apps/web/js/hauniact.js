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

/** 단계 차례로: 커서가 at으로 가서 누르고 act를 한다. skip()하면 남은 움직임 없이 act만. alive()가 false면 멈춘다 */
export async function runSteps(steps, { cursor, alive = () => true }) {
  for (const s of steps) {
    if (!alive()) throw new Error("cancelled");
    const at = cursor.skipped ? null : await s.at?.();
    if (at) { await cursor.moveTo(at); await cursor.click(); }
    await s.act?.();
    if (s.after && !cursor.skipped) await wait(s.after);
  }
}

/** 화면 위 가상 커서. at = Element(가운데) | [x, y] */
export function createCursor(doc = document) {
  const el = doc.createElement("div");
  el.className = "ag-cursor";
  el.setAttribute("aria-hidden", "true");
  el.innerHTML = `<svg viewBox="0 0 24 24" class="ag-arrow"><path d="M4 2.5 19.5 13l-7 1.4 3.9 7.2-2.6 1.4-3.9-7.3L4 20.4z"/></svg><span class="ag-tag">하우니</span>`;
  let x = innerWidth * 0.7, y = innerHeight * 0.75;
  const c = {
    skipped: false,
    show() { if (!el.isConnected) doc.body.append(el); el.style.transform = `translate(${x}px,${y}px)`; el.classList.add("on"); },
    hide() { el.classList.remove("on"); setTimeout(() => el.remove(), 300); },
    skip() { c.skipped = true; el.classList.remove("on"); },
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

/** 대화 → 질문 → 커서로 놓기. deps는 remodel.js가 넘긴다:
 *  post, toast, openBot(open), alive(), spots(sku, replace) 자리·색,
 *  libTab() 목록 탭 단추, openCatalog(), searchBox(), search(text) 목록 거르기 → 이전 값, card(sku) 목록 카드,
 *  spotScreen(xz) 3D 자리의 화면 좌표(보이게 돌린 뒤), placed(id) 화면 좌표, remove(id), place(sku, spot) → 배치, batch(fn) 되돌리기 한 번,
 *  name(sku) 제품 이름.
 *  칠하기: finishTab()·openFinish() 벽지·바닥 탭, placeChip(id)·pickPlace(id) 칠할 곳, kindTab(kind)·showKind(kind) 벽지/바닥,
 *  swatch(finish, hex) 색 칩, paint(finish, hex, place) 칠하기(되돌리기 한 번) */
export function agentFlow(deps) {
  let acting = false, drop = null; // drop: 묻던 질문을 버린다 (답 안 하고 새로 말하면)
  const ask = (box, q, step, total) => new Promise((ok, no) => {
    const slot = document.createElement("div");
    slot.className = "ag-ask";
    slot.innerHTML = questionHtml(q, step, total);
    box.append(slot);
    deps.scroll?.();
    drop = () => { slot.innerHTML = '<p class="ag-a">새 요청으로 넘어갔어요.</p>'; no(new Error("cancelled")); };
    const done = (choice, auto) => {
      drop = null;
      slot.innerHTML = `<p class="ag-a"><span class="ag-step">${step}/${total}</span>${esc(q.question)} <b>${esc(choice.label)}</b></p>`;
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
        box.insertAdjacentHTML("beforeend", `<p class="ag-a"><span class="ag-step">${step}/${total}</span>${esc(q.question)} <b>${esc(picked[q.key].label)}</b>${q.choices.length === 1 ? ` · ${esc(q.one || "하나만 맞아요")}` : ""}</p>`);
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
    box.insertAdjacentHTML("beforeend", `<p class="ag-go">이제 ${esc(spot.label)}에 놓을게요. 화면을 누르면 바로 끝나요.</p>`);
    deps.scroll?.();
    acting = true;
    await act(sku, spot, replace);
    box.insertAdjacentHTML("beforeend", `<p>놓았어요. ${spot.verdict === "fit" ? "" : "설치 전에 자리를 한 번 확인해 주세요. "}되돌리기 한 번이면 원래대로 돌아가요.</p>`);
  }

  // 벽지·바닥 칠하기: 칠할 곳·색을 묻고, 커서가 벽지·바닥 탭 → 칠할 곳 → 벽지/바닥 → 색을 차례로 누른다
  async function paintRun(box, d) {
    const { picked, answer } = answerer(box);
    const total = d.questions.length;
    let n = 0;
    for (const q of d.questions) await answer(q, ++n, total);
    const place = picked.place, tone = picked.tone, what = d.kind === "floor" ? "바닥" : "벽지";
    box.insertAdjacentHTML("beforeend", `<p class="ag-go">이제 ${esc(place.label)} ${what}를 ${esc(tone.label)} 색으로 칠할게요. 화면을 누르면 바로 끝나요.</p>`);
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

  // 커서를 띄우고 fn(cursor)을 한다. 화면을 누르거나 Esc면 움직임을 건너뛰고 일만 마친다
  async function withCursor(fn) {
    const cursor = createCursor();
    const skip = (e) => { if (e.type === "pointerdown" || e.key === "Escape") cursor.skip(); };
    addEventListener("pointerdown", skip, true); addEventListener("keydown", skip, true);
    deps.openBot(false); // 휴대폰에서는 대화창이 3D를 가린다
    cursor.show();
    try { await fn(cursor); } finally {
      removeEventListener("pointerdown", skip, true); removeEventListener("keydown", skip, true);
      cursor.hide();
      deps.openBot(true);
    }
  }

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
