// 도면 벽 확인 화면: 3D를 만들기 전에 잘못 읽힌 벽·문·창은 '제거하기'로 눌러 빼고, 빠진 벽은 두 점을 찍어 그린다.
// 밑에 올린 도면을 깔아 견줘 본다. 계산(고르기·스냅·되돌리기)은 walledit.js, 저장은 PUT /api/projects/{pid}/walls.
import { api, apiUrl, esc, toast } from "./core.js";
import { snapPoint, createEdit, viewBox, zoomBox, hitWall, hitOpening, openingEnds } from "./walledit.js";

const TAP_PX = 8;    // 이보다 많이 움직이면 누르기가 아니라 끌기
const REACH_PX = 16; // 손가락·마우스가 벽에 닿았다고 보는 거리 (화면 px)
const LOW_M = 1.8;   // 이보다 낮으면 난간·턱
const HINT = {
  erase: "뺄 벽이나 문·창을 누르세요. 뺀 것을 다시 누르면 살아나요.",
  draw: "벽이 시작하는 곳과 끝나는 곳을 차례로 누르세요. 벽 끝과 직각에 맞춰 붙어요.",
  second: "끝나는 곳을 누르세요. 그만두려면 Esc를 누르거나 시작점을 다시 누르세요.",
  door: "문을 넣을 벽 자리를 누르세요 (폭 900 mm). 창 자리에 넣으면 창이 문으로 바뀌고, 문을 다시 누르면 빠져요. 크기는 3D에서 바꿀 수 있어요.",
  window: "창을 넣을 벽 자리를 누르세요 (폭 1,200 mm). 문 자리에 넣으면 문이 창으로 바뀌고, 창을 다시 누르면 빠져요. 크기는 3D에서 바꿀 수 있어요.",
};
const PUT = { door: "문", window: "창" };
// 도구 라인 아이콘 (24 칸, 선 1.6). 벽 그리기는 두 점 잇기, 문·창은 평면도 기호 그대로
const icon = (d) => `<svg class="wc-ic" viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round">${d}</svg>`;
export const IC = {
  erase: icon('<path d="M14.5 4.5l5 5-8.5 8.5H6l-2-2a1.5 1.5 0 0 1 0-2.1z"/><path d="M9 10l5 5"/><path d="M13 20h7"/>'),
  draw: icon('<circle cx="5.5" cy="18.5" r="2"/><circle cx="18.5" cy="5.5" r="2"/><path d="M7 17l10-10"/>'),
  door: icon('<path d="M4 20h16"/><path d="M6 20V6"/><path d="M6 6a14 14 0 0 1 14 14"/>'),
  window: icon('<rect x="3" y="9" width="18" height="6" rx="1"/><path d="M3 12h18"/>'),
  undo: icon('<path d="M9 5L4 10l5 5"/><path d="M4 10h10a5 5 0 0 1 0 10h-3"/>'),
  plus: icon('<path d="M12 5v14M5 12h14"/>'),
  minus: icon('<path d="M5 12h14"/>'),
  fit: icon('<path d="M4 9V4h5M20 9V4h-5M4 15v5h5M20 15v5h-5"/>'),
};
const mmText = (a, b) => `${Math.round(Math.hypot(b[0] - a[0], b[1] - a[1]) * 1000).toLocaleString("ko-KR")} mm`;

/** 벽이 도면에서 온 집이면 확인 화면을 열고, '이대로 만들기'까지 기다린다.
 *  again: 집을 만든 뒤 편집기에서 다시 여는 것 (닫기가 있고 저장하면 3D를 다시 그린다).
 *  → "done"(확인함) | "saved"(고쳐서 저장함) | "skip"(볼 벽이 없음) | "left"(다른 화면으로 나감) | "closed"(닫음) */
export async function openWallCheck({ pid, token, again = false }) {
  const data = await api(`/api/projects/${pid}/walls/check`).catch(() => null); // 서버가 아직 예전이면 건너뛴다
  if (!data?.needed || !data.walls.length) return "skip";
  return new Promise((resolve) => mount(pid, token, data, resolve, again));
}

function mount(pid, token, data, resolve, again) {
  const edit = createEdit(data.walls);
  // 읽힌 문·창 (id가 없는 예전 서버는 빼기만 못 한다)
  const read = data.openings.map((o) => ({ ...o, wall: o.wall_id }));
  const deg = data.turn_deg || 0;
  const home = viewBox(data.walls, deg);
  let view = [...home], mode = "erase", from = null, hover = null, saving = false;

  const el = document.createElement("section");
  el.className = "wc";
  el.setAttribute("role", "dialog");
  el.setAttribute("aria-modal", "true");
  el.setAttribute("aria-labelledby", "wcTitle");
  el.innerHTML = `
    <header class="wc-head">
      ${again
        ? `<div><h2 id="wcTitle">벽·문·창 고치기</h2><p>도면과 다른 곳을 고치고 저장하면 3D를 다시 그려요.</p></div>
      <div class="wc-acts"><button type="button" class="ghost" id="wcClose">닫기</button><button type="button" class="primary" id="wcDone">저장</button></div>`
        : `<div><h2 id="wcTitle">벽을 확인해 주세요</h2><p>도면과 다른 곳만 고치면 돼요. 맞으면 바로 만드세요.</p></div>
      <button type="button" class="primary" id="wcDone">이대로 만들기</button>`}
    </header>
    <div class="wc-bar" role="toolbar" aria-label="벽 고치기">
      <div class="seg" role="group" aria-label="하는 일">
        <button type="button" data-mode="erase">${IC.erase}<span>제거하기</span></button><button type="button" data-mode="draw">${IC.draw}<span>벽 그리기</span></button><button type="button" data-mode="door">${IC.door}<span>문 넣기</span></button><button type="button" data-mode="window">${IC.window}<span>창 넣기</span></button>
      </div>
      <button type="button" class="ghost" id="wcUndo" title="되돌리기 (Ctrl+Z)">${IC.undo}<span>되돌리기</span></button>
      <span class="wc-count" id="wcCount" aria-live="polite"></span>
      <span class="spacer"></span>
      ${data.image ? `<label class="wc-under"><input type="checkbox" id="wcImg" checked> 도면 같이 보기</label>` : ""}
    </div>
    <div class="wc-stage"><svg id="wcSvg" preserveAspectRatio="xMidYMid meet" aria-label="우리 집 평면">
      <g id="wcPlan" transform="rotate(${deg})">
        ${data.image ? `<image id="wcImage" href="${esc(apiUrl(`/api/projects/${pid}/files/floorplan`))}" width="${data.image.w}" height="${data.image.h}" transform="matrix(${data.image.matrix.join(" ")})" preserveAspectRatio="none"/>` : ""}
        <g id="wcWalls"></g><g id="wcOpenings"></g><g id="wcLabels"></g><g id="wcDraft"></g>
      </g></svg>
      <div class="wc-zoom" role="group" aria-label="크게·작게">
        <button type="button" data-zoom="0.8" aria-label="크게 보기" title="크게 보기">${IC.plus}</button>
        <button type="button" data-zoom="1.25" aria-label="작게 보기" title="작게 보기">${IC.minus}</button>
        <button type="button" data-zoom="fit" aria-label="집 전체 보기" title="집 전체 보기">${IC.fit}</button>
      </div></div>
    <p class="wc-hint" id="wcHint" aria-live="polite"></p>`;
  document.body.append(el);
  const $ = (id) => el.querySelector(`#${id}`);
  const svg = $("wcSvg"), plan = $("wcPlan");

  const line = (a, b, cls, width, extra = "") => `<line class="${cls}" x1="${a[0]}" y1="${a[1]}" x2="${b[0]}" y2="${b[1]}" stroke-width="${width}"${extra}/>`;
  // 글자는 크게 쓰고 줄인다 (SVG 글자 크기를 m로 주면 Chrome이 잘못 잰다). 도면을 돌려 보여도 글자는 바로 선다
  const text = (at, str, cls, size) => `<text class="${cls}" transform="translate(${at[0]} ${at[1]}) rotate(${-deg}) scale(${size / 100})" font-size="100" text-anchor="middle" dominant-baseline="middle">${esc(str)}</text>`;

  const drawWalls = () => {
    const all = [...data.walls, ...edit.added()];
    $("wcWalls").innerHTML = all.map((w) => {
      const gone = edit.removed.has(w.id), isNew = w.id.startsWith("new");
      const cls = gone ? "wc-wall gone" : isNew ? "wc-wall new" : (w.height_m ?? 2.4) < LOW_M ? "wc-wall low" : "wc-wall";
      const label = `${isNew ? "새로 그린 벽" : "벽"} ${mmText(w.start, w.end)}. ${gone ? "지움. 누르면 살리기" : "누르면 지우기"}`;
      return line(w.start, w.end, cls, gone ? 0.05 : Math.max(w.thickness_m || 0.1, 0.07),
        ` data-wall="${esc(w.id)}" tabindex="0" role="button" aria-label="${esc(label)}"`);
    }).join("");
    // 문·창 자리 (벽을 지우면 같이 없어진다). 뺀 것은 흐리게 남겨 다시 누르면 살린다
    const byId = Object.fromEntries(edit.standing().map((w) => [w.id, w]));
    const mark = (o, cls) => {
      const w = byId[o.wall];
      if (!w) return "";
      const [a, b] = openingEnds(o, w), name = o.type === "window" ? "창" : "문";
      const label = `${name} ${Math.round(o.width_m * 1000).toLocaleString("ko-KR")} mm`;
      return line(a, b, `wc-op ${o.type}${cls}`, (w.thickness_m || 0.1) * 0.7, ` role="img" aria-label="${esc(label)}"`);
    };
    $("wcOpenings").innerHTML = [...read.map((o) => mark(o, edit.gone.has(o.id) ? " gone" : "")),
      ...edit.openings().map((o) => mark(o, " new"))].join("");
  };

  $("wcLabels").innerHTML = data.labels.map((x) => text(x.at, x.text, "wc-label", 0.26)).join("");

  const drawDraft = () => {
    if (mode !== "draw" || !hover && !from) { $("wcDraft").innerHTML = ""; return; }
    const px = 1 / scale();
    const dot = (p, cls) => `<circle class="${cls}" cx="${p[0]}" cy="${p[1]}" r="${6 * px}" stroke-width="${2 * px}"/>`;
    let out = from ? dot(from, "wc-dot") : "";
    if (hover) {
      if (from) {
        const mid = [(from[0] + hover.point[0]) / 2, (from[1] + hover.point[1]) / 2];
        out += line(from, hover.point, "wc-draft", 0.1) + text(mid, mmText(from, hover.point), "wc-len", 15 * px);
      }
      out += dot(hover.point, hover.kind === "free" ? "wc-dot" : "wc-dot snap");
    }
    $("wcDraft").innerHTML = out;
  };

  const render = () => {
    drawWalls();
    drawDraft();
    el.querySelectorAll("[data-mode]").forEach((b) => { const on = b.dataset.mode === mode; b.classList.toggle("on", on); b.setAttribute("aria-pressed", on); });
    el.dataset.mode = mode;
    $("wcUndo").disabled = !edit.canUndo() || saving;
    $("wcDone").disabled = saving;
    const n = edit.removed.size, m = edit.added().length, k = edit.openings().length, g = edit.gone.size;
    $("wcCount").textContent = [n && `지운 벽 ${n}`, m && `새 벽 ${m}`, k && `넣은 문·창 ${k}`, g && `뺀 문·창 ${g}`].filter(Boolean).join(" · ");
    $("wcHint").textContent = HINT[mode === "draw" && from ? "second" : mode];
  };

  const setView = (v) => { view = v; svg.setAttribute("viewBox", v.join(" ")); };
  const scale = () => Math.hypot(plan.getScreenCTM()?.a || 1, plan.getScreenCTM()?.b || 0); // 화면 px / m
  const toPlan = (e) => { const p = new DOMPoint(e.clientX, e.clientY).matrixTransform(plan.getScreenCTM().inverse()); return [p.x, p.y]; };
  const toBox = (x, y) => new DOMPoint(x, y).matrixTransform(svg.getScreenCTM().inverse());
  const zoom = (k, at = null) => { setView(zoomBox(view, home, k, at)); drawDraft(); };

  const toggle = (id) => { edit.toggle(id); render(); };
  const undo = () => { if (!saving) { edit.undo(); from = null; render(); } };
  const setMode = (m) => { mode = m; from = null; hover = null; render(); };
  const tap = (e) => {
    if (saving) return;
    const p = toPlan(e), tol = REACH_PX / scale();
    const ops = () => hitOpening(p, [...edit.openings(), ...read.filter((x) => x.id)], edit.standing(), tol);
    if (mode === "erase") { // 문·창을 누르면 그 문·창만, 아니면 벽을 뺀다
      const o = ops();
      if (o) { edit.toggleOpening(o.id); render(); return; }
      const w = hitWall(p, [...edit.added(), ...data.walls], tol);
      if (w) toggle(w.id);
      return;
    }
    if (PUT[mode]) {
      const standing = edit.standing();
      const o = ops();
      if (o && o.type === mode) { edit.toggleOpening(o.id); render(); return; } // 같은 것을 다시 누르면 빠진다. 다른 것이면 새로 넣는 것으로 바꾼다
      const w = hitWall(p, standing, tol);
      if (!w) return;
      if (!edit.putOpening(w, mode, p, read)) toast(`이 벽은 짧아서 ${PUT[mode]}이 들어가지 않아요`, true);
      render();
      return;
    }
    const s = snapPoint(p, edit.standing(), { from, tol: Math.max(tol, 0.2) });
    if (!from) from = s.point;
    else if (Math.hypot(s.point[0] - from[0], s.point[1] - from[1]) < tol) from = null;
    else if (edit.add(from, s.point)) from = null;
    else toast("벽이 너무 짧아요. 조금 더 멀리 눌러 주세요", true);
    hover = null;
    render();
  };

  // 누르기 · 끌어서 옮기기 · 두 손가락 확대
  const touches = new Map();
  let down = null, pinch = 0;
  svg.addEventListener("pointerdown", (e) => {
    if (e.button) return;
    svg.setPointerCapture(e.pointerId);
    touches.set(e.pointerId, [e.clientX, e.clientY]);
    down = touches.size === 1 ? { x: e.clientX, y: e.clientY, last: [e.clientX, e.clientY], moved: false } : null;
    pinch = 0;
  });
  svg.addEventListener("pointermove", (e) => {
    if (touches.has(e.pointerId)) touches.set(e.pointerId, [e.clientX, e.clientY]);
    if (touches.size === 2) {
      const [a, b] = [...touches.values()], d = Math.hypot(a[0] - b[0], a[1] - b[1]);
      if (pinch && d) zoom(pinch / d, toBox((a[0] + b[0]) / 2, (a[1] + b[1]) / 2));
      pinch = d;
      return;
    }
    if (down) {
      if (Math.hypot(e.clientX - down.x, e.clientY - down.y) > TAP_PX) down.moved = true;
      if (down.moved) {
        const was = toBox(...down.last), now = toBox(e.clientX, e.clientY);
        setView([view[0] - (now.x - was.x), view[1] - (now.y - was.y), view[2], view[3]]);
        down.last = [e.clientX, e.clientY];
      }
      return;
    }
    if (mode === "draw" && !saving) { hover = snapPoint(toPlan(e), edit.standing(), { from, tol: Math.max(REACH_PX / scale(), 0.2) }); drawDraft(); }
  });
  const lift = (e, tapped) => {
    touches.delete(e.pointerId);
    if (tapped && down && !down.moved) tap(e);
    down = null;
    pinch = 0;
  };
  svg.addEventListener("pointerup", (e) => lift(e, true));
  svg.addEventListener("pointercancel", (e) => lift(e, false));
  svg.addEventListener("wheel", (e) => { e.preventDefault(); zoom(e.deltaY > 0 ? 1.15 : 1 / 1.15, toBox(e.clientX, e.clientY)); }, { passive: false });
  // 키보드: 벽에 초점을 두고 Enter·Space로 지우기
  svg.addEventListener("keydown", (e) => {
    const id = e.target.dataset?.wall;
    if (!id || (e.key !== "Enter" && e.key !== " ")) return;
    e.preventDefault();
    toggle(id);
    el.querySelector(`[data-wall="${CSS.escape(id)}"]`)?.focus();
  });
  el.querySelectorAll("[data-mode]").forEach((b) => (b.onclick = () => setMode(b.dataset.mode)));
  el.querySelectorAll("[data-zoom]").forEach((b) => (b.onclick = () => (b.dataset.zoom === "fit" ? (setView([...home]), drawDraft()) : zoom(+b.dataset.zoom))));
  $("wcUndo").onclick = undo;
  // 방 이름은 도면에 이미 적혀 있다: 도면을 끄면 보여 준다
  const img = $("wcImg");
  const showImage = () => { const on = !!img?.checked; if (img) $("wcImage").style.display = on ? "" : "none"; $("wcLabels").style.display = on ? "none" : ""; };
  if (img) img.onchange = showImage;
  showImage();

  const onKey = (e) => {
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "z") { e.preventDefault(); undo(); }
    else if (e.key === "Escape" && from) { from = null; hover = null; render(); }
    else if (e.key === "Escape" && again && !saving) close("closed");
  };
  const close = (result) => {
    document.removeEventListener("keydown", onKey);
    window.removeEventListener("hashchange", onLeave);
    el.remove();
    resolve(result);
  };
  const onLeave = () => close("left");
  document.addEventListener("keydown", onKey);
  window.addEventListener("hashchange", onLeave);

  if (again) $("wcClose").onclick = () => close("closed");
  const label = again ? "저장" : "이대로 만들기";
  $("wcDone").onclick = async () => {
    if (!edit.dirty()) return close(again ? "closed" : "done");
    saving = true;
    from = null;
    $("wcDone").textContent = again ? "3D 다시 그리는 중…" : "고친 벽으로 만드는 중…";
    render();
    try {
      const headers = token ? { "x-share-token": token } : {};
      await api(`/api/projects/${pid}/walls`, { method: "PUT", body: JSON.stringify(edit.payload()), headers });
      close(again ? "saved" : "done");
    } catch (e) {
      saving = false;
      $("wcDone").textContent = label;
      render();
      toast(e.message, true);
    }
  };

  setView(view);
  render();
  $("wcDone").focus({ preventScroll: true });
}
