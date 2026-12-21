// 도면 벽 확인 화면: 3D를 만들기 전에 잘못 읽힌 벽·문·창은 '제거하기'로 눌러 빼고, 빠진 벽은 두 점을 찍어 그린다.
// 밑에 올린 도면을 깔아 견줘 본다. 계산(고르기·스냅·되돌리기)은 walledit.js, 저장은 PUT /api/projects/{pid}/walls.
// 확장(벽 옮기기·높이·이 벽에 창·창 종류)은 편집기와 같은 서버 API를 바로 부른다. 그 전에 고친 것을 먼저 저장한다.
import { api, apiUrl, esc, toast } from "./core.js";
import { snapPoint, createEdit, viewBox, zoomBox, hitWall, pickWall, openingEnds, openingSymbol } from "./walledit.js";
import { askRemove, removeItems } from "./rmchoice.js";
import { pullDistance, snapMove, sashDistance, movedSeg, moveNote, mergedText, fitMove, setOutline, WIN_STYLES, WIN_PRESETS, wallTopMm, presetMm, presetTitle } from "./wallmove.js";

const TAP_PX = 8;    // 이보다 많이 움직이면 누르기가 아니라 끌기
const REACH_PX = 16; // 손가락·마우스가 벽에 닿았다고 보는 거리 (화면 px)
const LOW_M = 1.8;   // 이보다 낮으면 난간·턱
const HINT = {
  erase: "뺄 벽을 누르세요. 문·창이 달린 벽은 벽과 문·창 중 지울 것을 골라요. 뺀 벽을 다시 누르면 살아나요.",
  draw: "벽이 시작하는 곳과 끝나는 곳을 차례로 누르세요. 벽 끝과 직각에 맞춰 붙어요.",
  second: "끝나는 곳을 누르세요. 그만두려면 Esc를 누르거나 시작점을 다시 누르세요.",
  door: "문을 넣을 벽 자리를 누르세요 (폭 900 mm). 원래 문·창 자리에 넣으면 새 문으로 바뀌어요. 크기는 3D에서 바꿀 수 있어요.",
  window: "창을 넣을 벽 자리를 누르세요 (폭 1,200 mm). 원래 문·창 자리에 넣으면 새 창으로 바뀌어요. 크기·종류는 확장·높이에서 바꿀 수 있어요.",
  expand: "옮기거나 높이를 바꿀 벽을 누르세요. 창·문 자리를 눌러도 그 벽이에요. 고른 벽은 누른 채 끌어도 돼요 (Alt 누르면 안 붙음).",
};
const PUT = { door: "문", window: "창" };
// 도구 라인 아이콘 (24 칸, 선 1.6). 벽 그리기는 두 점 잇기, 문·창은 평면도 기호 그대로
const icon = (d) => `<svg class="wc-ic" viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round">${d}</svg>`;
export const IC = {
  erase: icon('<path d="M14.5 4.5l5 5-8.5 8.5H6l-2-2a1.5 1.5 0 0 1 0-2.1z"/><path d="M9 10l5 5"/><path d="M13 20h7"/>'),
  draw: icon('<circle cx="5.5" cy="18.5" r="2"/><circle cx="18.5" cy="5.5" r="2"/><path d="M7 17l10-10"/>'),
  door: icon('<path d="M4 20h16"/><path d="M6 20V6"/><path d="M6 6a14 14 0 0 1 14 14"/>'),
  window: icon('<rect x="3" y="9" width="18" height="6" rx="1"/><path d="M3 12h18"/>'),
  expand: icon('<path d="M4 7h16" stroke-dasharray="2 2.5"/><path d="M4 13h16" stroke-width="2.6"/><path d="M12 16v5M9.5 18.5L12 21l2.5-2.5"/>'),
  undo: icon('<path d="M9 5L4 10l5 5"/><path d="M4 10h10a5 5 0 0 1 0 10h-3"/>'),
  plus: icon('<path d="M12 5v14M5 12h14"/>'),
  minus: icon('<path d="M5 12h14"/>'),
  fit: icon('<path d="M4 9V4h5M20 9V4h-5M4 15v5h5M20 15v5h-5"/>'),
};
const mmText = (a, b) => `${Math.round(Math.hypot(b[0] - a[0], b[1] - a[1]) * 1000).toLocaleString("ko-KR")} mm`;
const mmN = (v) => Math.round(v).toLocaleString("ko-KR");
const asMove = (w) => ({ ...w, wall_id: w.id }); // wallmove.js는 room.json처럼 wall_id를 쓴다

/** 벽이 도면에서 온 집이면 확인 화면을 열고, '이대로 만들기'까지 기다린다.
 *  again: 집을 만든 뒤 편집기에서 다시 여는 것 (닫기가 있고 저장하면 3D를 다시 그린다).
 *  → "done"(확인함) | "saved"(고쳐서 저장함) | "skip"(볼 벽이 없음) | "left"(다른 화면으로 나감) | "closed"(닫음) */
export async function openWallCheck({ pid, token, again = false }) {
  const data = await api(`/api/projects/${pid}/walls/check`).catch(() => null); // 서버가 아직 예전이면 건너뛴다
  if (!data?.needed || !data.walls.length) return "skip";
  return new Promise((resolve) => mount(pid, token, data, resolve, again));
}

function mount(pid, token, data, resolve, again) {
  setOutline(data.outline); // 확장은 집의 처음 바깥 테두리까지만 (서버 move_wall과 같다)
  let edit = createEdit(data.walls);
  // 읽힌 문·창 (id가 없는 예전 서버는 빼기만 못 한다)
  let read = data.openings.map((o) => ({ ...o, wall: o.wall_id }));
  // 확장: sel = 고른 벽·창 {kind, id}, mv = 끄는 중인 거리, steps = 되돌릴 서버 일, changed = 서버에 바로 저장한 것이 있다
  let sel = null, mv = { d: 0, stop: null }, wallDrag = null, busy = false, changed = false;
  const steps = [];
  const headers = token ? { "x-share-token": token } : {};
  const deg = data.turn_deg || 0;
  const home = viewBox(data.walls, deg);
  let view = [...home], mode = "erase", from = null, hover = null, saving = false, hot = null; // hot: 마우스가 가리킨, 누르면 고를 벽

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
        <button type="button" data-mode="erase">${IC.erase}<span>제거하기</span></button><button type="button" data-mode="draw">${IC.draw}<span>벽 그리기</span></button><button type="button" data-mode="door">${IC.door}<span>문 넣기</span></button><button type="button" data-mode="window">${IC.window}<span>창 넣기</span></button><button type="button" data-mode="expand" title="벽 옮기기(발코니 확장)·벽 높이">${IC.expand}<span>확장·높이</span></button>
      </div>
      <button type="button" class="ghost" id="wcUndo" title="되돌리기 (Ctrl+Z)">${IC.undo}<span>되돌리기</span></button>
      <span class="wc-count" id="wcCount" aria-live="polite"></span>
      <span class="spacer"></span>
      ${data.image ? `<label class="wc-under"><input type="checkbox" id="wcImg" checked> 도면 같이 보기</label>` : ""}
    </div>
    <div class="wc-stage"><svg id="wcSvg" preserveAspectRatio="xMidYMid meet" aria-label="우리 집 평면">
      <g id="wcPlan" transform="rotate(${deg})">
        ${data.image ? `<image id="wcImage" href="${esc(apiUrl(`/api/projects/${pid}/files/floorplan${data.image.fit ? `?fit=${data.image.fit}` : ""}`))}" width="${data.image.w}" height="${data.image.h}" transform="matrix(${data.image.matrix.join(" ")})" preserveAspectRatio="none"/>` : ""}
        <g id="wcWalls"></g><g id="wcOpenings"></g><g id="wcLabels"></g><g id="wcDraft"></g>
      </g></svg>
      <div class="wc-zoom" role="group" aria-label="크게·작게">
        <button type="button" data-zoom="0.8" aria-label="크게 보기" title="크게 보기">${IC.plus}</button>
        <button type="button" data-zoom="1.25" aria-label="작게 보기" title="작게 보기">${IC.minus}</button>
        <button type="button" data-zoom="fit" aria-label="집 전체 보기" title="집 전체 보기">${IC.fit}</button>
      </div>
      <aside class="wc-card" id="wcCard" hidden aria-label="고른 벽·창"></aside></div>
    <p class="wc-hint" id="wcHint" aria-live="polite"></p>`;
  document.body.append(el);
  const $ = (id) => el.querySelector(`#${id}`);
  const svg = $("wcSvg"), plan = $("wcPlan");

  const line = (a, b, cls, width, extra = "") => `<line class="${cls}" x1="${a[0]}" y1="${a[1]}" x2="${b[0]}" y2="${b[1]}" stroke-width="${width}"${extra}/>`;
  // 글자는 크게 쓰고 줄인다 (SVG 글자 크기를 m로 주면 Chrome이 잘못 잰다). 도면을 돌려 보여도 글자는 바로 선다
  const text = (at, str, cls, size) => `<text class="${cls}" transform="translate(${at[0]} ${at[1]}) rotate(${-deg}) scale(${size / 100})" font-size="100" text-anchor="middle" dominant-baseline="middle">${esc(str)}</text>`;

  // 집 가운데: 문이 열리는 쪽을 모를 때 이쪽으로 (그린 문짝과 누르는 자리가 같게)
  const centreOf = () => {
    const all = [...data.walls, ...edit.added()], xs = all.flatMap((w) => [w.start[0], w.end[0]]), ys = all.flatMap((w) => [w.start[1], w.end[1]]);
    return [(Math.min(...xs) + Math.max(...xs)) / 2, (Math.min(...ys) + Math.max(...ys)) / 2];
  };
  // 벽을 고르는 곳(제거하기·확장): 그려진 문짝·여는 호를 눌러도 그 문이 달린 벽 (지예 12-16: 옆 벽이 빠지거나 아무 일 없었다)
  const shownOps = () => {
    const up = new Set(edit.standing().map((w) => w.id));
    return [...read.filter((o) => !edit.gone.has(o.id)), ...edit.openings()].filter((o) => up.has(o.wall));
  };
  const wallAt = (p, walls, tol) => pickWall(p, walls, tol, { ops: shownOps(), centre: centreOf() });
  const pickable = () => (mode === "expand" ? edit.standing() : [...edit.added(), ...data.walls]);

  const drawWalls = () => {
    const all = [...data.walls, ...edit.added()];
    $("wcWalls").innerHTML = all.map((w) => {
      const gone = edit.removed.has(w.id), isNew = w.id.startsWith("new");
      const cls = (gone ? "wc-wall gone" : isNew ? "wc-wall new" : (w.height_m ?? 2.4) < LOW_M ? "wc-wall low" : "wc-wall")
        + (sel?.kind === "wall" && sel.id === w.id ? " sel" : "") + (hot === w.id ? " hot" : "");
      const label = `${isNew ? "새로 그린 벽" : "벽"} ${mmText(w.start, w.end)}. ${gone ? "지움. 누르면 살리기" : "누르면 지우기"}`;
      return line(w.start, w.end, cls, gone ? 0.05 : Math.max(w.thickness_m || 0.1, 0.07),
        ` data-wall="${esc(w.id)}" tabindex="0" role="button" aria-label="${esc(label)}"`);
    }).join("");
    // 문·창 자리 (벽을 지우면 같이 없어진다). 예전에 뺀 것은 흐리게 남는다
    const byId = Object.fromEntries(edit.standing().map((w) => [w.id, w]));
    const mark = (o, cls) => {
      const w = byId[o.wall];
      if (!w) return "";
      const [a, b] = openingEnds(o, w), name = o.type === "window" ? "창" : "문";
      const label = `${name} ${Math.round(o.width_m * 1000).toLocaleString("ko-KR")} mm`;
      const on = sel?.kind === "opening" && sel.id === o.id ? " sel" : "";
      // 문은 문짝·호, 창은 유리 선도 (지예 12-15: 벽을 비운 빈칸뿐이라 문·창이 안 보였다). 뺀 것은 빈칸만
      return line(a, b, `wc-op ${o.type}${cls}${on}`, (w.thickness_m || 0.1) * 0.7, ` data-op="${esc(o.id)}" role="img" aria-label="${esc(label)}"`)
        + (cls.includes("gone") ? "" : openingSymbol(o, w, centre));
    };
    const centre = centreOf();
    $("wcOpenings").innerHTML = [...read.map((o) => mark(o, edit.gone.has(o.id) ? " gone" : "")),
      ...edit.openings().map((o) => mark(o, " new"))].join("");
  };

  $("wcLabels").innerHTML = data.labels.map((x) => text(x.at, x.text, "wc-label", 0.26)).join("");

  const drawDraft = () => {
    if (mode === "expand") { $("wcDraft").innerHTML = movePreview(); return; }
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
    $("wcUndo").disabled = !(edit.canUndo() || steps.length) || saving || busy;
    $("wcDone").disabled = saving || busy;
    const n = edit.removed.size, m = edit.added().length, k = edit.openings().length, g = edit.gone.size;
    $("wcCount").textContent = [n && `지운 벽 ${n}`, m && `새 벽 ${m}`, k && `넣은 문·창 ${k}`, g && `뺀 문·창 ${g}`].filter(Boolean).join(" · ");
    $("wcHint").textContent = HINT[mode === "draw" && from ? "second" : mode];
    renderCard();
  };

  const setView = (v) => { view = v; svg.setAttribute("viewBox", v.join(" ")); };
  const scale = () => Math.hypot(plan.getScreenCTM()?.a || 1, plan.getScreenCTM()?.b || 0); // 화면 px / m
  const toPlan = (e) => { const p = new DOMPoint(e.clientX, e.clientY).matrixTransform(plan.getScreenCTM().inverse()); return [p.x, p.y]; };
  const toBox = (x, y) => new DOMPoint(x, y).matrixTransform(svg.getScreenCTM().inverse());
  const zoom = (k, at = null) => { setView(zoomBox(view, home, k, at)); drawDraft(); };

  // ---- 확장: 벽 옮기기·높이·이 벽에 창·창 크기와 종류 (편집기 확장 카드와 같은 서버 API) ----
  const movable = () => edit.standing().map(asMove);
  const selWall = () => (sel?.kind === "wall" ? movable().find((w) => w.wall_id === sel.id) : null);
  const selOpening = () => (sel?.kind === "opening" ? read.find((o) => o.id === sel.id) : null);
  const reload = async () => {
    data = await api(`/api/projects/${pid}/walls/check`);
    setOutline(data.outline);
    edit = createEdit(data.walls);
    read = data.openings.map((o) => ({ ...o, wall: o.wall_id }));
    if (sel?.kind === "wall" && !data.walls.some((w) => w.id === sel.id)) sel = null;
    if (sel?.kind === "opening" && !read.some((o) => o.id === sel.id)) sel = null;
    mv = { d: 0, stop: null };
  };
  // 서버에 바로 저장하는 일 앞에서: 아직 저장 안 한 지우기·그리기를 먼저 저장한다 (안 그러면 다시 읽을 때 사라진다)
  const flush = async () => {
    if (!edit.dirty()) return;
    await api(`/api/projects/${pid}/walls`, { method: "PUT", body: JSON.stringify(edit.payload()), headers });
    changed = true;
    steps.length = 0; // 저장한 지우기·그리기는 서버 되돌리기로 돌아가지 않는다. 그 앞 일을 되돌리면 이것도 같이 사라져 헷갈린다
    await reload();
    toast("고친 벽을 먼저 저장했어요");
  };
  const serverDo = async (fn, step) => {
    if (busy || saving) return null;
    busy = true; render();
    try {
      await flush();
      const r = await fn();
      if (step) steps.push(step);
      changed = true;
      await reload();
      return r;
    } catch (e) { toast(e.message, true); return null; }
    finally { busy = false; render(); }
  };
  const wallApi = (path, body, method = "POST") =>
    api(`/api/projects/${pid}/walls/${path}`, { method, body: JSON.stringify(body), headers });
  const moveBy = async (d) => {
    const w = selWall();
    if (!w) return;
    d = fitMove(w, Math.round(d * 1000) / 1000, movable()).d; // 옮길 수 있는 범위 끝까지만
    if (Math.abs(d) < 0.001) { toast("옮길 거리를 mm로 적어 주세요", true); return; }
    const r = await serverDo(() => wallApi(`${w.wall_id}/move`, { distance_m: d }), { kind: "wall" });
    if (r) toast(mergedText(r) || `벽을 ${d > 0 ? "바깥쪽" : "안쪽"}으로 ${mmN(Math.abs(d) * 1000)} mm 옮겼어요${r.removed?.length ? ` · 짧아져 없어진 벽 ${r.removed.length}개` : ""}`);
  };
  const setHeight = async (hmm) => {
    const w = selWall();
    if (!w || !(hmm >= 100 && hmm <= 5000)) { toast("높이는 100 ~ 5,000 mm로 적어 주세요", true); return; }
    const r = await serverDo(() => wallApi(`${w.wall_id}/height`, { height_m: hmm / 1000 }, "PUT"), { kind: "wall" });
    if (r) toast(`벽 높이를 ${mmN(hmm)} mm로 바꿨어요${r.removed_openings?.length ? ` · 들어가지 않는 문·창 ${r.removed_openings.length}개를 뺐어요` : ""}`);
  };
  const addWindow = async (x) => {
    const w = selWall();
    if (!w) return;
    const L = Math.hypot(w.end[0] - w.start[0], w.end[1] - w.start[1]), v = presetMm(x, wallTopMm(w));
    const width = Math.min(x.w, Math.floor((L - 0.3) * 100) * 10);
    if (width < 400) { toast("이 벽은 짧아서 창이 들어가지 않아요", true); return; }
    const r = await serverDo(() => wallApi(`${w.wall_id}/openings`, { type: "window", width_m: width / 1000, height_m: v.h / 1000, sill_m: v.sill / 1000, style: x.style }), { kind: "wall" });
    if (r) { sel = { kind: "opening", id: r.opening_id }; toast(`${x.label}을 넣었어요. 크기·종류를 바로 바꿀 수 있어요`); render(); }
  };
  const sizeBody = (o) => ({ width_m: o.width_m, height_m: o.height_m, sill_m: o.sill_m || 0, style: o.style || "auto" });
  const resize = async (o, v) => {
    const before = sizeBody(o);
    const r = await serverDo(() => api(`/api/projects/${pid}/openings/${o.id}/size`, { method: "PUT", body: JSON.stringify(v), headers }),
      { kind: "size", id: o.id, body: before });
    if (r) toast("문·창 크기를 바꿨어요");
  };
  const undoServer = async () => {
    const step = steps.pop();
    if (!step) return;
    busy = true; render();
    try {
      if (step.kind === "size") await api(`/api/projects/${pid}/openings/${step.id}/size`, { method: "PUT", body: JSON.stringify(step.body), headers });
      else await api(`/api/projects/${pid}/walls/undo`, { method: "POST", body: "{}", headers });
      await reload();
      toast("되돌렸어요");
    } catch (e) { toast(e.message, true); }
    finally { busy = false; render(); }
  };
  const movePreview = () => {
    const w = selWall();
    if (!w || Math.abs(mv.d) < 0.001) return "";
    const q = movedSeg(w, mv.d, movable()), mid = [(q.start[0] + q.end[0]) / 2, (q.start[1] + q.end[1]) / 2];
    return line(q.start, q.end, "wc-ghost", Math.max(w.thickness_m || 0.1, 0.07))
      + text(mid, `${mv.d > 0 ? "바깥쪽" : "안쪽"} ${mmN(Math.abs(mv.d) * 1000)} mm`, "wc-len", 15 / scale());
  };
  const showMove = () => {
    drawDraft();
    const inp = $("wcD"), note = $("wcNote"), w = selWall();
    if (inp && document.activeElement !== inp) inp.value = Math.round(mv.d * 1000);
    if (note && w) note.textContent = moveNote(w, mv.d, mv.stop, movable());
  };
  const chips = (items) => `<div class="wc-chips">${items.join("")}</div>`;
  const field = (id, label, value) => `<label class="wc-f"><span>${label}</span><input id="${id}" type="number" inputmode="numeric" step="10" value="${value}"></label>`;
  const renderCard = () => {
    const card = $("wcCard");
    const w = mode === "expand" && selWall(), o = mode === "expand" && selOpening();
    card.hidden = !w && !o; card.dataset.orig = w ? `wc:${w.id}` : o ? `wco:${o.id}` : "-"; // 처음 값 기억 범위 (origval.js)
    if (!w && !o) { card.innerHTML = ""; return; }
    if (w) {
      const ws = movable(), L = Math.hypot(w.end[0] - w.start[0], w.end[1] - w.start[1]);
      const top = Math.round(Math.max(...data.walls.map((x) => x.height_m || 2.4)) * 1000); // 천장 = 가장 높은 벽
      const sash = sashDistance(w, ws);
      card.innerHTML = `
        <div class="wc-card-head"><h3>벽 고치기</h3><button type="button" class="ghost small" id="wcCardX">닫기</button></div>
        <p class="wc-meta">길이 ${mmN(L * 1000)} · 높이 ${mmN((w.height_m || 2.4) * 1000)} · 두께 ${mmN((w.thickness_m || 0.1) * 1000)} mm</p>
        <section><h4>옮기기</h4>
          <div class="wc-row">${field("wcD", "바깥쪽으로", Math.round(mv.d * 1000))}<span class="wc-unit">mm</span><button type="button" class="primary small" id="wcGo">옮기기</button></div>
          ${chips([`<button type="button" class="chip" data-step="-100">안쪽 100</button>`, `<button type="button" class="chip" data-step="100">바깥쪽 100</button>`,
            sash ? `<button type="button" class="chip" id="wcSash" title="나란한 바깥 벽까지 밀어 하나로 합쳐요">새시까지 ${mmN(sash * 1000)}</button>` : ""])}
          <p class="wc-note" id="wcNote" aria-live="polite"></p></section>
        <section><h4>높이</h4>
          <div class="wc-row">${field("wcH", "높이", Math.round((w.height_m || 2.4) * 1000))}<span class="wc-unit">mm</span><button type="button" class="ghost small" id="wcHGo">바꾸기</button></div>
          ${chips([`<button type="button" class="chip" data-h="900">난간벽 900</button>`, `<button type="button" class="chip" data-h="1200">허리벽 1,200</button>`, `<button type="button" class="chip" data-h="${top}">천장까지 ${mmN(top)}</button>`])}</section>
        <section><h4>이 벽에 창 넣기</h4>
          ${chips(WIN_PRESETS.map((x, i) => `<button type="button" class="chip" data-win="${i}" title="${esc(presetTitle(x, wallTopMm(w)))}">${x.label}</button>`))}</section>
        <p class="wc-warn">실제 공사 전에 꼭 확인하세요. 내력벽은 옮기거나 없앨 수 없고, 발코니 확장은 관리주체 동의와 행위 신고가 필요할 수 있어요.</p>`;
      const go = () => moveBy((+$("wcD").value || 0) / 1000);
      $("wcGo").onclick = go;
      $("wcD").onkeydown = (e) => { if (e.key === "Enter") go(); };
      $("wcD").oninput = () => { mv = fitMove(w, (+$("wcD").value || 0) / 1000, movable()); showMove(); };
      card.querySelectorAll("[data-step]").forEach((b) => (b.onclick = () => { mv = fitMove(w, Math.round(mv.d * 1000 + +b.dataset.step) / 1000, movable()); showMove(); }));
      if (sash) $("wcSash").onclick = () => moveBy(sash);
      $("wcHGo").onclick = () => setHeight(+$("wcH").value);
      $("wcH").onkeydown = (e) => { if (e.key === "Enter") setHeight(+$("wcH").value); };
      card.querySelectorAll("[data-h]").forEach((b) => (b.onclick = () => setHeight(+b.dataset.h)));
      card.querySelectorAll("[data-win]").forEach((b) => (b.onclick = () => addWindow(WIN_PRESETS[+b.dataset.win])));
      showMove();
    } else {
      const win = o.type === "window", host = data.walls.find((x) => x.id === o.wall_id), top = wallTopMm(host);
      const style = o.style || "auto";
      card.innerHTML = `
        <div class="wc-card-head"><h3>${win ? "창" : "문"}</h3><button type="button" class="ghost small" id="wcCardX">닫기</button></div>
        <button type="button" class="chip wc-host" id="wcHost" title="창이 벽을 다 덮어 벽을 누르기 어려울 때">이 벽 옮기기·높이</button>
        ${win ? `<section><h4>종류</h4>${chips(WIN_STYLES.map(([k, t]) => `<button type="button" class="chip${k === style ? " on" : ""}" data-style="${k}" aria-pressed="${k === style}">${t}</button>`))}</section>` : ""}
        <section><h4>크기</h4>
          <div class="wc-row">${field("wcW", "폭", Math.round(o.width_m * 1000))}${field("wcOH", "높이", Math.round((o.height_m || 2.1) * 1000))}${win ? field("wcS", "창 아래", Math.round((o.sill_m || 0) * 1000)) : ""}</div>
          <button type="button" class="ghost small" id="wcSize">바꾸기</button></section>
        ${win ? `<section><h4>쓰임새대로</h4>${chips(WIN_PRESETS.map((x, i) => `<button type="button" class="chip" data-win="${i}" title="${esc(presetTitle(x, top))}">${x.label}</button>`))}</section>` : ""}`;
      const now = () => ({ width_m: (+$("wcW").value || 0) / 1000, height_m: (+$("wcOH").value || 0) / 1000,
        ...(win ? { sill_m: (+$("wcS").value || 0) / 1000, style } : {}) });
      $("wcSize").onclick = () => resize(o, now());
      $("wcHost").onclick = () => { sel = { kind: "wall", id: o.wall_id }; mv = { d: 0, stop: null }; render(); };
      card.querySelectorAll("[data-style]").forEach((b) => (b.onclick = () => resize(o, { ...now(), style: b.dataset.style })));
      card.querySelectorAll("[data-win]").forEach((b) => (b.onclick = () => {
        const x = WIN_PRESETS[+b.dataset.win], v = presetMm(x, top);
        resize(o, { width_m: o.width_m, height_m: v.h / 1000, sill_m: v.sill / 1000, style: x.style });
      }));
    }
    $("wcCardX").onclick = () => { sel = null; mv = { d: 0, stop: null }; render(); };
    card.querySelectorAll("button, input").forEach((x) => { if (busy) x.disabled = true; });
  };
  // 벽을 고르는 곳: 문·창 자리를 눌러도 그 벽 (문·창은 창·문 모드에서 고친다, 지예 12-16)
  const pickExpand = (p, tol) => {
    const w = wallAt(p, edit.standing(), tol);
    sel = w ? { kind: "wall", id: w.id } : null;
    mv = { d: 0, stop: null };
    render();
  };

  const toggle = (id) => { edit.toggle(id); render(); };
  const undo = () => { if (saving || busy) return; if (edit.canUndo()) { edit.undo(); from = null; render(); } else undoServer(); };
  const setMode = (m) => {
    mode = m; from = null; hover = null; hot = null;
    if (m !== "expand") { sel = null; mv = { d: 0, stop: null }; }
    render();
    if (m === "expand" && edit.dirty()) serverDo(async () => null); // 확장은 서버 벽 id로 일한다: 그린 벽부터 저장
  };
  const tap = (e) => {
    if (saving) return;
    const p = toPlan(e), tol = REACH_PX / scale();
    if (mode === "expand") { pickExpand(p, tol); return; }
    if (mode === "erase") { // 문·창이 달린 벽은 어디를 눌러도 벽 / 창 1 / 문 1 … 중 지울 것을 고른다 (지예 12-16). 벽을 빼면 문·창도 같이
      const w = wallAt(p, pickable(), tol);
      if (!w) return;
      const ops = shownOps().filter((o) => o.wall === w.id);
      if (!ops.length) { toggle(w.id); return; } // 문·창 없는 벽, 뺀 벽 살리기
      const markOp = (id) => document.querySelectorAll("#wcOpenings .wc-op").forEach((l) => l.classList.toggle("hot", l.dataset.op === id));
      markHot(w.id);
      askRemove({ x: e.clientX, y: e.clientY, items: removeItems(ops), onHover: markOp }).then((k) => {
        if (k === "wall") toggle(w.id);
        else if (k) { edit.toggleOpening(k); render(); }
      });
      return;
    }
    if (PUT[mode]) {
      const standing = edit.standing();
      // 원래 문·창(미닫이 포함)을 눌러도 새로 넣는 것이 그 자리를 차지한다. 빼기는 '제거하기'로만 (지예, 2026-12-09)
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
    const w = mode === "expand" && touches.size === 1 && !busy && selWall();
    if (w && hitWall(toPlan(e), [w], REACH_PX / scale())) { wallDrag = { x: e.clientX, y: e.clientY, moved: false }; down = null; return; }
    down = touches.size === 1 ? { x: e.clientX, y: e.clientY, last: [e.clientX, e.clientY], moved: false } : null;
    pinch = 0;
  });
  svg.addEventListener("pointermove", (e) => {
    if (touches.has(e.pointerId)) touches.set(e.pointerId, [e.clientX, e.clientY]);
    if (wallDrag) {
      if (Math.hypot(e.clientX - wallDrag.x, e.clientY - wallDrag.y) > TAP_PX) wallDrag.moved = true;
      const w = selWall();
      if (wallDrag.moved && w) { const s0 = snapMove(w, pullDistance(w, toPlan(e), movable()), movable(), { free: e.altKey }); mv = fitMove(w, s0.d, movable(), s0.stop); showMove(); }
      return;
    }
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
    if (mode === "erase" || mode === "expand") markHot(wallAt(toPlan(e), pickable(), REACH_PX / scale())?.id || null);
    if (mode === "draw" && !saving) { hover = snapPoint(toPlan(e), edit.standing(), { from, tol: Math.max(REACH_PX / scale(), 0.2) }); drawDraft(); }
  });
  // 누르면 고를 벽을 미리 칠한다 (문짝·호 위에서도 그 벽). 다시 그리지 않고 class만
  const markHot = (id) => {
    if (id === hot) return;
    for (const x of [hot, id]) if (x) el.querySelector(`[data-wall="${CSS.escape(x)}"]`)?.classList.toggle("hot", x === id);
    hot = id;
  };
  svg.addEventListener("pointerleave", () => markHot(null));
  const lift = (e, tapped) => {
    touches.delete(e.pointerId);
    if (wallDrag) { const g = wallDrag; wallDrag = null; if (g.moved && tapped) moveBy(mv.d); else if (!g.moved) { mv = { d: 0, stop: null }; showMove(); } return; }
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
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "z" && e.target?.tagName !== "INPUT") { e.preventDefault(); undo(); }
    else if (e.key === "Escape" && from) { from = null; hover = null; render(); }
    else if (e.key === "Escape" && sel) { sel = null; mv = { d: 0, stop: null }; render(); }
    else if (e.key === "Escape" && again && !saving) close("closed");
  };
  const close = (result) => {
    if (result === "closed" && changed) result = "saved"; // 확장은 서버에 바로 저장했다: 닫아도 3D를 다시 그린다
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
    if (busy) return;
    if (!edit.dirty()) return close(again ? (changed ? "saved" : "closed") : "done");
    saving = true;
    from = null;
    $("wcDone").textContent = again ? "3D 다시 그리는 중…" : "고친 벽으로 만드는 중…";
    render();
    try {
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
