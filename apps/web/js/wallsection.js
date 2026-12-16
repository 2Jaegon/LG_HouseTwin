// 고른 벽 단면: 벽을 방 안에서 앞으로 본 모습(가로 = 벽 시작에서 mm, 세로 = 바닥에서 mm).
// 벽 높이와 문·창 크기·자리는 슬라이더와 mm 칸으로 고치고, 이 그림이 바로 따라 바뀐다. 저장은 편집기(remodel.js)가 한다.
const HEAD_MM = 50;                // 문·창 위로 남기는 벽 (서버 wall_edit.HEAD_GAP)
const OP_MIN = { w: 400, h: 300 }; // 편집기 창 막대와 같다
const WALL_H = [100, 5000];        // 서버 set_wall_height 범위

const r1 = (v) => Math.round(v * 10) / 10;

export const wallHeightLimits = () => [...WALL_H];

/** 3D 한 점 [x, y, z](m)을 벽 시작에서 벽을 따라 잰 u, 바닥에서 높이 y (mm). 벽 앞뒤로 떨어진 거리는 안 본다 */
export function alongWallMm(w, [x, y, z]) {
  const L = Math.hypot(w.end[0] - w.start[0], w.end[1] - w.start[1]) || 1;
  return { u: Math.round((((x - w.start[0]) * (w.end[0] - w.start[0]) + (z - w.start[1]) * (w.end[1] - w.start[1])) / L) * 1000), y: Math.round(y * 1000) };
}

/** 문·창 슬라이더 범위 [min, max] mm. 문은 창 아래 높이(sill)가 없다 */
export function opLimits(op, wallHmm, lengthMm) {
  const w = Math.round(op.width_m * 1000), h = Math.round(op.height_m * 1000), sill = Math.round((op.sill_m || 0) * 1000);
  return {
    w: [OP_MIN.w, Math.max(OP_MIN.w, Math.round(lengthMm))],
    h: [OP_MIN.h, Math.max(OP_MIN.h, wallHmm - HEAD_MM - sill)],
    sill: op.type === "window" ? [0, Math.max(0, wallHmm - HEAD_MM - h)] : null,
    off: [0, Math.max(0, Math.round(lengthMm) - w)],
  };
}

/** 창·문 양 끝 mm: 왼쪽 l·오른쪽 r(벽 시작에서), 아래 b·위 t(바닥에서) */
export function opEnds(op) {
  const l = Math.round(op.offset_m * 1000), b = Math.round((op.sill_m || 0) * 1000);
  return { l, r: l + Math.round(op.width_m * 1000), b, t: b + Math.round(op.height_m * 1000) };
}

/** 한쪽 끝 k만 v로 (다른 끝은 그대로). lim: span 넓힐 수 있는 빈 칸 [a, b] mm, top 벽 높이 mm, door 문(아래 끝 바닥 고정) */
export function moveEnd(e, k, v, { span, top, door = false }) {
  const c = (x, lo, hi) => Math.min(Math.max(Math.round(x), lo), hi);
  if (k === "l") return { ...e, l: c(v, span[0], e.r - OP_MIN.w) };
  if (k === "r") return { ...e, r: c(v, e.l + OP_MIN.w, span[1]) };
  if (k === "b") return door ? e : { ...e, b: c(v, 0, e.t - OP_MIN.h) };
  if (k === "t") return { ...e, t: c(v, e.b + OP_MIN.h, top - HEAD_MM) };
  return e;
}

/** 양 끝을 저장할 값으로 (m) */
// 사이드바 창·문 그림 (px): 벽 높이를 그림 칸 높이 120px에 맞춘 한 비율로 그린다.
// 칸 높이를 고정하고 가로세로 비율만 주면 높이를 낮출 때 그림이 넓어져 폭이 는 것처럼 보였다 (지예 12-16)
export const OP_FIG = { H: 120, W: 170 };
export function opFigure(e, wallHmm) {
  const s = OP_FIG.H / Math.max(wallHmm, 1), px = (v) => Math.round(Math.max(v, 0) * s);
  return { w: Math.min(Math.max(px(e.r - e.l), 6), OP_FIG.W), h: Math.max(px(e.t - e.b), 6), b: px(e.b) }; // shortcut: 벽 높이의 약 1.4배 넘는 폭은 칸 끝에서 자른다
}
export const opFromEnds = (e) => ({ offset_m: e.l / 1000, width_m: (e.r - e.l) / 1000, sill_m: e.b / 1000, height_m: (e.t - e.b) / 1000 });

/** 단면 SVG. opts: heightMm(그릴 벽 높이), sel(고른 문·창 id), over({id: {w,h,sill,off} mm} 끄는 중인 값), W·H(그림 크기 px) */
// 그림 맞춤: 벽 길이 L mm를 W×H 안에 비율대로 (k px/mm, 왼쪽 x0 px)
function frame(w, openings, heightMm, W, H) {
  const L = Math.hypot(w.end[0] - w.start[0], w.end[1] - w.start[1]) * 1000;
  const top = Math.max(heightMm, ...openings.map((o) => ((o.sill_m || 0) + o.height_m) * 1000 + HEAD_MM), 2400);
  const pad = 6, k = Math.min((W - pad * 2) / L, (H - pad * 2) / top);
  return { L, k, x0: (W - L * k) / 2, y0: H - pad };
}

/** 단면 그림에서 벽 양옆 빈 자리 [왼쪽, 오른쪽] (그림 폭에 대한 비율). 좌우 슬라이더를 벽 양 끝에 맞출 때 쓴다 */
export function sectionInset(w, openings, { heightMm, W = 296, H = 150 } = {}) {
  const { x0 } = frame(w, openings, heightMm, W, H);
  return [x0 / W, x0 / W];
}

export function sectionSvg(w, openings, { heightMm, sel = null, over = {}, was = null, W = 296, H = 150 } = {}) {
  const { L, k, x0, y0 } = frame(w, openings, heightMm, W, H);
  const rect = (x, y, wd, ht, attrs, inner = "") => `<rect ${attrs} x="${r1(x0 + x * k)}" y="${r1(y0 - (y + ht) * k)}" width="${r1(wd * k)}" height="${r1(ht * k)}"${inner ? `>${inner}</rect>` : "/>"}`;
  // 끄는 중이면 원래 크기를 반투명하게 깔아 둔다 (지예: 기존 크기는 반투명하게)
  const ghost = (a, b) => Object.keys(a).some((k) => Math.abs(a[k] - b[k]) >= 1);
  const ops = openings.map((o) => {
    const o0 = { w: o.width_m * 1000, h: o.height_m * 1000, sill: (o.sill_m || 0) * 1000, off: o.offset_m * 1000 }, v = { ...o0, ...over[o.opening_id] };
    return rect(v.off, v.sill, v.w, v.h, `class="ws-op${o.opening_id === sel ? " on" : ""}" data-op="${o.opening_id}" rx="1.5"`, `<title>${o.type === "door" ? "문" : "창"}</title>`)
      + (ghost(o0, v) ? rect(o0.off, o0.sill, o0.w, o0.h, `class="ws-ghost" rx="1.5"`) : ""); // 새 크기 위에 점선으로 (가려지지 않게)
  }).join("");
  const h0 = (w.measured?.height_m || w.scanned?.height_m || 0) * 1000;
  return `<svg class="ws-svg" viewBox="0 0 ${W} ${H}" width="${W}" height="${H}" role="img" aria-label="고른 벽 단면">`
    + `<line class="ws-floor" x1="0" y1="${y0}" x2="${W}" y2="${y0}"/>`
    + rect(0, 0, L, heightMm, `class="ws-wall"`)
    + (was ? rect(was.x, 0, was.w, h0 || heightMm, `class="ws-ghost"`) : h0 && Math.abs(h0 - heightMm) >= 1 ? rect(0, 0, L, h0, `class="ws-ghost"`) : "") + ops + `</svg>`; // was: 길이를 바꾸기 전 벽 자리 (mm)
}

const pct = (v, [lo, hi]) => `${r1(((v - lo) / Math.max(hi - lo, 1)) * 1000) / 10}%`;

/** 양 끝 슬라이더 한 줄: 같은 띠 위에 손잡이 둘(왼쪽·오른쪽 또는 아래·위), 원래 자리는 반투명 띠로.
 *  track [lo, hi] mm, ends [a, b] mm. keys 손잡이 이름(data-end), only 한쪽만 움직일 때 그 키 */
export function endsHtml(id, label, track, [a, b], { keys = ["l", "r"], only = null, names = ["", ""], inset = null } = {}) {
  const thumb = (k, v, name) => `<input type="range" class="ws-thumb" data-end="${k}" min="${track[0]}" max="${track[1]}" step="1" value="${v}" aria-label="${name}">`;
  return `<div class="ws-ends" data-ends="${id}" data-lo="${track[0]}" data-hi="${track[1]}" style="${inset ? `--l0:${r1(inset[0] * 1000) / 10}%;--r0:${r1(inset[1] * 1000) / 10}%;` : ""}--ga:${pct(a, track)};--gb:${pct(b, track)};--a:${pct(a, track)};--b:${pct(b, track)}">`
    + (label ? `<span class="ws-ends-name">${label}</span>` : "") + `<div class="ws-ends-track"><i class="ws-ends-ghost"></i><i class="ws-ends-live"></i>`
    + (only !== keys[1] ? thumb(keys[0], a, names[0]) : "") + (only !== keys[0] ? thumb(keys[1], b, names[1]) : "") + `</div></div>`;
}

/** 양 끝 슬라이더 줄의 진한 띠를 a~b mm로 */
export function endsBand(row, a, b) {
  const track = [+row.dataset.lo, +row.dataset.hi];
  row.style.setProperty("--a", pct(a, track)); row.style.setProperty("--b", pct(b, track));
}

const OP_ROWS = '[data-ends="x"], [data-ends="y"]'; // 문·창 줄 (벽 길이 줄 data-ends="len"은 편집기가 따로 묶는다)

/** 양 끝 슬라이더와 mm 칸(data-endmm = w 폭 · h 높이 · s 창 아래)을 묶는다. 끄는 동안 onInput(ends), 놓거나 칸을 고치면 onCommit(ends) */
export function wireEnds(root, ends0, lim, { onInput = () => {}, onCommit = () => {} } = {}) {
  let e = { ...ends0 };
  const sync = () => {
    for (const row of root.querySelectorAll(OP_ROWS)) {
      const track = [+row.dataset.lo, +row.dataset.hi], ins = [...row.querySelectorAll("[data-end]")];
      const [k0, k1] = row.dataset.ends === "x" ? ["l", "r"] : ["b", "t"];
      endsBand(row, e[k0], e[k1]);
      for (const inp of ins) {
        inp.value = e[inp.dataset.end];
        // 두 손잡이가 겹치면 끝 쪽으로 간 손잡이가 위에 (안 그러면 못 잡는다)
        inp.style.zIndex = inp.dataset.end === k0 && e[k0] > (track[0] + track[1]) / 2 ? 3 : 2;
      }
    }
    const mmv = { w: e.r - e.l, h: e.t - e.b, s: e.b };
    for (const n of root.querySelectorAll("[data-endmm]")) n.value = mmv[n.dataset.endmm];
  };
  for (const inp of [...root.querySelectorAll(OP_ROWS)].flatMap((row) => [...row.querySelectorAll("[data-end]")])) {
    inp.oninput = () => { e = moveEnd(e, inp.dataset.end, +inp.value, lim); sync(); onInput(e); };
    inp.onchange = () => onCommit(e);
    inp.onkeydown = (ev) => ev.stopPropagation();       // 방향키는 이 손잡이만 (3D 창 옮기기·편집기 단축키 없음)
    inp.onpointerdown = (ev) => ev.stopPropagation();   // 끄는 동안 3D 카메라·고르기 없음
  }
  for (const n of root.querySelectorAll("[data-endmm]")) {
    n.onkeydown = (ev) => { ev.stopPropagation(); if (ev.key === "Enter") n.blur(); };
    n.onchange = () => {
      const v = Math.round(+n.value);
      if (!n.value || !Number.isFinite(v)) { sync(); return; }
      const k = n.dataset.endmm, h = e.t - e.b;
      if (k === "w") e = moveEnd(e, "r", e.l + v, lim);
      else if (k === "h") e = moveEnd(e, "t", e.b + v, lim);
      else if (!lim.door) { const b = Math.min(Math.max(v, 0), lim.top - HEAD_MM - h); e = { ...e, b, t: b + h }; } // 창 아래: 높이는 그대로 위아래로
      sync(); onCommit(e);
    };
  }
  sync();
  return { get: () => e };
}
