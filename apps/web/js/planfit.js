// 도면에 맞추기: 스캔한 평면(빨간 선)을 집 전체 도면 위에 겹쳐 놓는다.
// 서버가 먼저 자리를 찾아 주고, 틀리면 끌어 옮기고 돌리고(어림한 도면이면 키우고) 다시 맞춘다.
// 치수가 적힌 도면은 서버가 못 정하면 후보를 번호로 보여 주고, 도면에서 스캔한 곳을 짚으면 그 둘레만 다시 찾는다 (docs/specs/plan-match.md).
// 화면은 자리(돌리기·배율·옮기기)만 정하고, 벽 길이를 바로잡는 계산은 서버(recommender/planfit.py)가 한다.
import { api, apiUrl, guard, post, put, toast } from "./core.js";
import { apply, hull, matrixOf, snapDeg, startPlace, turnAbout, viewPoint, viewScale } from "./planmath.js";
import { badgeSpots, canResize, canTap, dimsUnchecked, matchSay, matchState, missSentence, placeOf, shownCandidates, sizeNote, startPick, tapBody } from "./planmatch.js";

const NS = "http://www.w3.org/2000/svg";
const NUDGE_M = 0.01;   // 화살표 한 번 (Shift: 10배)
const TAP_SLOP_PX = 6;  // 짚기: 이보다 덜 움직였으면 끌기가 아니라 누른 것

const el = (name, attrs = {}, parent) => {
  const n = document.createElementNS(NS, name);
  for (const [k, v] of Object.entries(attrs)) n.setAttribute(k, v);
  if (parent) parent.appendChild(n);
  return n;
};

/** 같은 문장 규칙: 숫자 없이 한 문장 */
export function resultSentence(fp) {
  const a = fp?.applied;
  if (!a) return "";
  if (a.by === "plan") { // 도면 기준 구조: 집 전체 벽·문·창·바닥은 도면, 가구·디테일은 스캔
    const add = (a.added || []).length;
    return `벽은 도면, 가구는 스캔으로 맞췄어요${add ? `. 도면의 문·창 ${add}곳을 더했어요` : ""}${sizeNote(fp)}`;
  }
  if (a.by === "place") {
    if (fp.scale_from !== "dimensions") return "스캔한 자리를 도면에 맞췄어요. 이 도면은 치수가 없어서 벽과 문·창은 스캔 그대로예요";
    const parts = [];
    if (a.walls.length) parts.push(`벽 ${a.walls.length}곳`);
    const ops = (a.openings || []).length;
    if (ops) parts.push(`문·창 ${ops}곳`);
    const add = (a.added || []).length;
    if (!parts.length && !add) return "스캔한 자리를 도면에 맞췄어요. 벽과 문·창은 도면과 이미 같아요";
    const fixed = parts.length ? `${parts.join("과 ")}을 도면 치수로 바로잡${add ? "고" : "았어요"}` : "";
    return `스캔한 자리를 도면에 맞추고 ${fixed}${add ? `${fixed ? " " : ""}스캔에 없던 문·창 ${add}곳을 달았어요` : ""}`;
  }
  return missSentence(fp.match, dimsUnchecked(fp));
}

/** 맞추기 화면을 연다. onDone(project): 자리를 저장한 뒤. onClose(saved): 창이 닫힌 뒤 (다음 창을 차례로 열 때) */
export async function openPlanFit(pid, onDone, { onClose } = {}) {
  if (document.querySelector(".pf")) return null; // 이미 열려 있다
  const view = await api(`/api/projects/${pid}/floorplan/place`);
  const free = canResize(view); // 치수를 확인한 도면은 축척이 맞으니 키우기 손잡이를 감춘다
  const tap = canTap(view);
  let match = view.match || null;   // 서버가 찾은 결과: 상태와 후보 (치수가 적힌 도면만)
  let state = matchState(view);
  let picked = null, tapping = false, working = false, dirty = false;
  let pl;
  if (view.place?.found) { pl = { ...view.place }; picked = startPick(state, match); }   // 확인 필요인데 후보가 여럿이면 놓인 자리가 1번이다
  else if (match?.candidates?.length) { pl = placeOf(match.candidates[0]); picked = startPick(state, match); } // 못 정했으면 첫 후보를 먼저 보여 준다
  else pl = { ...startPlace(view.scan, view.plan.walls), auto: false };

  const root = document.createElement("div");
  root.className = "pf";
  root.setAttribute("role", "dialog");
  root.setAttribute("aria-modal", "true");
  root.setAttribute("aria-label", "도면에 맞추기");
  root.innerHTML = `
    <header class="pf-head">
      <div><b>도면에 맞추기</b><p class="pf-say" id="pfSay"></p></div>
      <button class="ghost small" id="pfClose">닫기</button>
    </header>
    <div class="pf-stage" id="pfStage"><svg id="pfSvg" aria-label="도면 위 스캔 평면"></svg>
      <div class="pf-legend"><span class="sw-scan"></span>스캔한 곳<span class="sw-plan"></span>도면 벽</div>
    </div>
    <div class="pf-cands" id="pfCands" hidden></div>
    <footer class="pf-foot">
      <button class="ghost small" id="pfAuto">자동으로 찾기</button>
      ${tap ? '<button class="ghost small" id="pfTap" aria-pressed="false">스캔한 곳 짚기</button>' : ""}
      <button class="ghost small" id="pfTurn">90° 돌리기</button>
      <span class="pf-keys">끌기 옮기기 · 둥근 손잡이 돌리기${free ? " · 네모 손잡이 크기" : ""} · 휠 확대</span>
      <span class="spacer"></span>
      <button class="ghost" id="pfCancel">취소</button>
      <button class="primary" id="pfSave">이 자리로 맞추기</button>
    </footer>`;
  document.body.appendChild(root);
  const say = root.querySelector("#pfSay");
  const svg = root.querySelector("#pfSvg");
  const stage = root.querySelector("#pfStage");

  const candBar = root.querySelector("#pfCands");
  const tapBtn = root.querySelector("#pfTap");

  const setSay = () => {
    say.textContent = matchSay({ state, n: match?.n_places || 0, shown: shownCandidates(match).length, tap, dirty, tapping, working, picked, unchecked: dimsUnchecked(view) });
  };
  setSay();

  // ---- 그리기 ----
  const all = [...view.plan.walls.flatMap((w) => [w.a, w.b])];
  const img = view.image;
  let vb; // [x, y, w, h] 도면 좌표 (m)
  const fitView = () => {
    const pts = [...all, ...view.scan.flatMap((w) => [apply(pl, w.a), apply(pl, w.b)])];
    const xs = pts.map((p) => p[0]), ys = pts.map((p) => p[1]);
    const pad = 0.8;
    vb = [Math.min(...xs) - pad, Math.min(...ys) - pad, Math.max(...xs) - Math.min(...xs) + 2 * pad, Math.max(...ys) - Math.min(...ys) + 2 * pad];
  };
  fitView();
  const base = el("g", {}, svg);
  if (img) {
    // 축마다 맞춘 자리(x·y: [px/m, 원점 px])가 있으면 벽 확인 화면과 같은 늘인 그림을 그 자리에 깐다
    const [kx, ox] = img.x || [img.px_per_m, img.ox], [ky, oy] = img.y || [img.px_per_m, img.oy];
    el("image", { href: apiUrl(`/api/projects/${pid}/files/floorplan${img.fit ? `?fit=${img.fit}` : ""}`), x: -ox / kx, y: -oy / ky,
      width: img.w / kx, height: img.h / ky, class: "pf-img", preserveAspectRatio: "none" }, base);
  }
  for (const w of view.plan.walls) el("line", { x1: w.a[0], y1: w.a[1], x2: w.b[0], y2: w.b[1], class: "pf-plan", "stroke-width": w.t || 0.1 }, base);
  // 도면 문·창: 벽을 끊고 얇은 선 (도면 그리는 방식)
  for (const o of view.plan.openings || []) {
    el("line", { x1: o.a[0], y1: o.a[1], x2: o.b[0], y2: o.b[1], class: "pf-gap" }, base);
    el("line", { x1: o.a[0], y1: o.a[1], x2: o.b[0], y2: o.b[1], class: `pf-op ${o.type}` }, base);
  }
  const tapG = el("g", { class: "pf-tap" }, svg); // 짚은 곳과 찾은 반경
  const tapRing = el("circle", { class: "pf-tapring" }, tapG), tapDot = el("circle", { class: "pf-tapdot" }, tapG);
  const scanG = el("g", { class: "pf-scan", tabindex: "0", role: "img", "aria-label": "스캔한 평면" }, svg);
  const hit = el("polygon", { class: "pf-hit" }, scanG); // 잡기 쉬운 면 (벽 둘레 볼록 껍질)
  for (const w of view.scan) el("line", { x1: w.a[0], y1: w.a[1], x2: w.b[0], y2: w.b[1] }, scanG);
  for (const o of view.scan_openings || []) el("line", { x1: o.a[0], y1: o.a[1], x2: o.b[0], y2: o.b[1], class: `pf-sop ${o.type}` }, scanG);
  const ui = el("g", { class: "pf-ui" }, svg);
  const frame = el("polygon", { class: "pf-frame" }, ui);
  const stem = el("line", { class: "pf-stem" }, ui);
  const rotH = el("circle", { class: "pf-rot", r: 1 }, ui);
  const sclH = free ? el("rect", { class: "pf-scl" }, ui) : null;
  const candG = el("g", {}, svg); // 후보 번호 (스캔 가운데가 놓일 곳)

  const scanPts = view.scan.flatMap((w) => [w.a, w.b]);
  const sx = scanPts.map((p) => p[0]), sy = scanPts.map((p) => p[1]);
  const box = [Math.min(...sx), Math.min(...sy), Math.max(...sx), Math.max(...sy)];
  const centre = [(box[0] + box[2]) / 2, (box[1] + box[3]) / 2];
  hit.setAttribute("points", hull(scanPts).map((p) => p.join(",")).join(" "));

  const unit = () => 1 / viewScale(vb, Math.max(stage.clientWidth, 1), Math.max(stage.clientHeight, 1)); // 화면 1px = 몇 m (도면은 비율을 지키며 가운데 놓인다)
  const draw = () => {
    svg.setAttribute("viewBox", vb.join(" "));
    scanG.setAttribute("transform", `matrix(${matrixOf(pl).join(" ")})`);
    const u = unit();
    const c4 = [[box[0], box[1]], [box[2], box[1]], [box[2], box[3]], [box[0], box[3]]].map((p) => apply(pl, p));
    frame.setAttribute("points", c4.map((p) => p.join(",")).join(" "));
    // 돌리기 손잡이: 위 변 가운데에서 바깥으로
    const top = apply(pl, [centre[0], box[1]]), c = apply(pl, centre);
    const dx = top[0] - c[0], dy = top[1] - c[1], L = Math.hypot(dx, dy) || 1;
    const hp = [top[0] + (dx / L) * 28 * u, top[1] + (dy / L) * 28 * u];
    stem.setAttribute("x1", top[0]); stem.setAttribute("y1", top[1]); stem.setAttribute("x2", hp[0]); stem.setAttribute("y2", hp[1]);
    rotH.setAttribute("cx", hp[0]); rotH.setAttribute("cy", hp[1]); rotH.setAttribute("r", 8 * u);
    if (sclH) { const s = 12 * u; sclH.setAttribute("x", c4[2][0] - s / 2); sclH.setAttribute("y", c4[2][1] - s / 2); sclH.setAttribute("width", s); sclH.setAttribute("height", s); }
    const spots = badgeSpots(shownCandidates(match), 26 * u);   // 겹치는 번호는 동그라미 지름 남짓씩 벌린다 (확대·축소해도 화면 크기는 같다)
    [...candG.children].forEach((g, i) => {
      const [x, y] = spots[i];
      g.firstChild.setAttribute("cx", x); g.firstChild.setAttribute("cy", y); g.firstChild.setAttribute("r", 11 * u);
      g.lastChild.setAttribute("x", x); g.lastChild.setAttribute("y", y); g.lastChild.setAttribute("font-size", 12 * u);
    });
    const at = match?.at;
    tapG.style.display = at ? "" : "none";
    if (at) {
      for (const c of [tapRing, tapDot]) { c.setAttribute("cx", at[0]); c.setAttribute("cy", at[1]); }
      tapRing.setAttribute("r", match.radius_m); tapDot.setAttribute("r", 4 * u);
    }
  };
  /** 후보 번호: 도면 위 동그라미와 아래 버튼 줄 */
  const renderCands = () => {
    const cs = shownCandidates(match);
    candG.replaceChildren();
    cs.forEach((c, i) => {
      const g = el("g", { class: `pf-cand${i === picked ? " on" : ""}`, "data-i": i }, candG);
      el("circle", {}, g);                       // 자리와 크기는 draw가 정한다 (겹치는 번호 벌리기)
      el("text", {}, g).textContent = String(i + 1);
    });
    candBar.hidden = !cs.length;
    candBar.innerHTML = cs.length ? `<span>후보</span>${cs.map((_, i) => `<button class="ghost small${i === picked ? " on" : ""}" data-i="${i}" aria-pressed="${i === picked}">${i + 1}번</button>`).join("")}` : "";
    draw();
  };
  const pick = (i) => {
    const c = shownCandidates(match)[i];
    if (!c) return;
    picked = i; pl = placeOf(c); dirty = true;
    setSay(); renderCands();
  };
  candBar.onclick = (e) => { const b = e.target.closest("button[data-i]"); if (b) pick(Number(b.dataset.i)); };
  renderCands();
  const ro = new ResizeObserver(draw);
  ro.observe(stage);

  // ---- 끌기 ----
  const toPlan = (e) => { const r = svg.getBoundingClientRect(); return viewPoint(vb, r.width, r.height, e.clientX - r.left, e.clientY - r.top); };
  let drag = null;
  const touch = () => { // 손으로 옮기면 고른 후보 표시는 푼다
    dirty = true; pl.auto = false; setSay();
    if (picked != null) { picked = null; renderCands(); } else draw();
  };
  svg.addEventListener("pointerdown", (e) => {
    const p = toPlan(e), t = e.target;
    const badge = tapping ? null : t.closest?.(".pf-cand");
    if (badge) { pick(Number(badge.dataset.i)); return; }
    const c = apply(pl, centre);
    if (tapping) drag = { kind: "pan", tap: p, p: [e.clientX, e.clientY], vb: [...vb] }; // 누르면 짚기, 끌면 도면 옮겨 보기
    else if (t === rotH) drag = { kind: "rot", start: Math.atan2(p[1] - c[1], p[0] - c[0]), from: { ...pl } };
    else if (t === sclH) drag = { kind: "scl", start: Math.hypot(p[0] - c[0], p[1] - c[1]), from: { ...pl } };
    else if (scanG.contains(t)) drag = { kind: "move", p, from: { ...pl } };
    else drag = { kind: "pan", p: [e.clientX, e.clientY], vb: [...vb] };
    svg.setPointerCapture(e.pointerId);
    root.classList.toggle("grabbing", drag.kind !== "pan");
  });
  svg.addEventListener("pointermove", (e) => {
    if (!drag) return;
    if (drag.kind === "pan") {
      const k = unit();
      vb[0] = drag.vb[0] - (e.clientX - drag.p[0]) * k; vb[1] = drag.vb[1] - (e.clientY - drag.p[1]) * k;
      draw(); return;
    }
    const p = toPlan(e), c = apply(drag.from, centre);
    if (drag.kind === "move") pl = { ...drag.from, tx: drag.from.tx + p[0] - drag.p[0], ty: drag.from.ty + p[1] - drag.p[1] };
    else if (drag.kind === "rot") {
      const a = Math.atan2(p[1] - c[1], p[0] - c[0]);
      pl = turnAbout(drag.from, centre, snapDeg(drag.from.rot_deg + ((a - drag.start) * 180) / Math.PI, e.altKey));
    } else {
      const k = Math.min(3, Math.max(0.3, drag.from.scale * (Math.hypot(p[0] - c[0], p[1] - c[1]) / (drag.start || 1))));
      pl = turnAbout(drag.from, centre, drag.from.rot_deg, k);
    }
    touch();
  });
  const end = () => { drag = null; root.classList.remove("grabbing"); };
  svg.addEventListener("pointerup", (e) => {
    const d = drag;
    end();
    if (d?.tap && Math.hypot(e.clientX - d.p[0], e.clientY - d.p[1]) < TAP_SLOP_PX) searchAt(d.tap);
  });
  svg.addEventListener("pointercancel", end);
  svg.addEventListener("wheel", (e) => {
    e.preventDefault();
    const p = toPlan(e), f = Math.exp(e.deltaY * 0.0015);
    const w = Math.min(Math.max(vb[2] * f, 1), 200), k = w / vb[2];
    vb = [p[0] - (p[0] - vb[0]) * k, p[1] - (p[1] - vb[1]) * k, w, vb[3] * k];
    draw();
  }, { passive: false });

  const turn90 = () => { pl = turnAbout(pl, centre, snapDeg(pl.rot_deg + 90)); touch(); };
  const onKey = (e) => {
    if (e.key === "Escape") { if (tapping) setTapping(false); else close(); return; }
    const step = (e.shiftKey ? 10 : 1) * NUDGE_M;
    const mv = { ArrowLeft: [-step, 0], ArrowRight: [step, 0], ArrowUp: [0, -step], ArrowDown: [0, step] }[e.key];
    if (mv) { e.preventDefault(); pl = { ...pl, tx: pl.tx + mv[0], ty: pl.ty + mv[1] }; touch(); }
    else if (e.key === "r" || e.key === "R") turn90();
  };
  document.addEventListener("keydown", onKey);
  let saved = false;
  const close = () => { ro.disconnect(); document.removeEventListener("keydown", onKey); root.remove(); onClose?.(saved); };

  root.querySelector("#pfTurn").onclick = turn90;
  root.querySelector("#pfClose").onclick = close;
  root.querySelector("#pfCancel").onclick = close;
  const busy = (b) => root.querySelectorAll("footer button, .pf-cands button").forEach((x) => { x.disabled = b; });
  const setTapping = (on) => { tapping = on; root.classList.toggle("tapping", on); tapBtn?.setAttribute("aria-pressed", String(on)); setSay(); };
  if (tapBtn) tapBtn.onclick = () => setTapping(!tapping);
  /** 서버가 다시 찾은 결과를 화면에 옮긴다. merged: 서버가 그 자리로 합쳤는가 (아니면 첫 후보를 보여 주기만 한다) */
  const adopt = (p, merged, miss) => {
    const fp = p.floorplan, cs = fp.match?.candidates || [];
    match = fp.match || null;
    state = match?.status || (fp.place?.found ? "found" : "none");
    picked = null; dirty = false;
    if (merged) { pl = { ...fp.place }; picked = startPick(state, match); onDone?.(p, false); toast(resultSentence(fp)); }
    else if (cs.length) { pl = placeOf(cs[0]); picked = startPick(state, match); }
    else toast(miss, true);
    fitView(); renderCands();
  };
  const searching = async (ask) => {
    working = true; setSay(); busy(true);
    try { await ask(); } finally { working = false; busy(false); setSay(); }
  };
  const searchAt = guard((p) => { // 도면에서 짚은 곳 둘레만 다시 찾는다
    setTapping(false);
    return searching(async () => {
      const got = await post(`/api/projects/${pid}/floorplan/search`, tapBody(p));
      adopt(got, got.floorplan.match?.status === "found", "짚은 곳 둘레에서는 찾지 못했어요. 다른 곳을 짚거나 빨간 평면을 끌어 놓아 주세요");
    });
  });
  root.querySelector("#pfAuto").onclick = guard(() => searching(async () => {
    const got = await put(`/api/projects/${pid}/floorplan/place`, { auto: true });
    adopt(got, !!got.floorplan.place?.found, "도면에서 스캔한 곳을 찾지 못했어요. 끌어서 직접 놓아 주세요");
  }));
  root.querySelector("#pfSave").onclick = guard(async () => {
    busy(true);
    try {
      const p = await put(`/api/projects/${pid}/floorplan/place`, { rot_deg: pl.rot_deg, scale: pl.scale, tx: pl.tx, ty: pl.ty });
      toast(resultSentence(p.floorplan));
      saved = true;
      close();
      onDone?.(p, true);
    } finally { busy(false); }
  });
  root.querySelector("#pfSave").focus();
  return { close, root, get place() { return pl; }, get match() { return match; } };
}
