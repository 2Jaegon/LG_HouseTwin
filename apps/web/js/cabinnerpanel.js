// 맞춤장 사이드바의 정면 그림과 '안쪽' 탭 (지예 12-19): 칸을 누르고 칸 수와 너비·높이·깊이를 고친다.
// 맞춤장 판(kitchen.js)과 벽면 세트(wallrun.js)가 같이 쓴다. 계산은 cabinner.js, 여기는 그리기와 입력만.
// 보던 자리·고른 칸·저장 전 값은 부르는 쪽이 들고 있는 st {key, line, cell, draft}에 둔다 (판을 다시 그려도 그대로).
import { cells, evenly, linesOf, maxCount, maxDepth, maxSize, MIN_MM, regions, setCount, setDepth, setSize, withLines } from "./cabinner.js";
import { esc } from "./core.js";
import { origOf } from "./origval.js";

const n0 = (v) => Math.round(v).toLocaleString("ko-KR");
const REGION = { main: "안쪽", drawers: "서랍", niche: "오픈 칸", up: "위 칸", low: "아래 칸", l: "왼쪽", r: "오른쪽", u: "위 칸", m: "TV 아래", front: "앞쪽", back: "뒤쪽" };
const regionName = (key, rs) => (key === "main" && rs.niche ? "위 칸" : REGION[key] || key);
const MAX_W = 252, MAX_H = 250;

/** 저장 전 값(st.draft)이 있으면 그 칸으로 본 장 */
const withDraft = (cab, st) => (st?.draft ? { ...cab, parts: { ...cab.parts, inner: st.draft } } : cab);

/** 지금 보는 자리와 고른 칸. 없어진 칸을 고르고 있었으면 첫 칸. 나눌 수 없는 장이면 null */
export function innerSel(cab0, st = {}) {
  const cab = withDraft(cab0, st), rs = regions(cab), keys = Object.keys(rs);
  if (!keys.length) return null;
  const key = rs[st.key] ? st.key : keys[0], region = rs[key], lines = linesOf(cab, key, region);
  const ok = !!lines[st.line]?.cells[st.cell], line = ok ? st.line : 0, cell = ok ? st.cell : 0;
  return { cab, rs, keys, key, region, lines, line, cell, all: cells(region, lines) };
}

/** 고른 칸의 상자 (장 좌표 mm) [x0, y0, z0, x1, y1, z1]. 3D에서 어느 칸인지 보여 줄 때 */
export function innerBox(cab, st) {
  const s = innerSel(cab, st), c = s?.all.find((q) => q.line === s.line && q.cell === s.cell);
  if (!c) return null;
  const z1 = s.region.box[5], z0 = s.region.box[2], back = s.region.dir < 0, m = s.region.box[0] + s.region.box[3];
  return back ? [m - c.x1, c.y0, z0, m - c.x0, c.y1, z0 + c.d] : [c.x0, c.y0, z1 - c.d, c.x1, c.y1, z1];
}

/** 처음 값을 기억할 범위: 장·자리·칸마다 (origval.js) */
const origScope = (st, s) => `cab:${st?.id ?? "-"}:in:${s.key}:${s.line}-${s.cell}`;

/** 3D 축 손잡이로 고칠 수 있는 고른 칸의 치수 (지예 12-22: 장 안쪽은 X·Y·Z 축을 끌어서).
 *  {w, h, d}: 칸이 하나라 장을 따라가는 축은 null, 아니면 {mm 지금, min, max, orig 처음 값, dir 값이 커질 때 움직이는 쪽, at 손잡이 자리 (장 좌표 mm)}
 *  선반 칸은 위에서부터, 서랍 단도 위에서부터 쌓여 높이를 키우면 밑면이 내려가고, 너비는 왼쪽부터라 오른쪽 면이, 깊이는 앞에서부터라 뒷면이 움직인다 (뒤쪽 서랍은 거울) */
export function innerAxes(cab, st = {}) {
  const s = innerSel(cab, st), b = s && innerBox(cab, st);
  if (!b) return null;
  const c = s.all.find((q) => q.line === s.line && q.cell === s.cell), isShelf = s.region.type === "shelf", back = s.region.dir < 0;
  const n = { [isShelf ? "w" : "h"]: [s.lines.length, maxSize(s.region, s.lines)], [isShelf ? "h" : "w"]: [s.lines[s.line].cells.length, maxSize(s.region, s.lines, s.line)] };
  const cx = (b[0] + b[3]) / 2, cy = (b[1] + b[4]) / 2, zf = back ? b[2] : b[5], scope = origScope(st, s);
  const one = (a, max, dir, at) => { const mm = Math.round(c[a]); return { mm, min: MIN_MM, max: Math.floor(max), orig: origOf(scope, `ci-mm=${a}`) ?? mm, dir, at }; };
  return {
    w: n.w[0] < 2 ? null : one("w", n.w[1], [back ? -1 : 1, 0, 0], [back ? b[0] : b[3], cy, zf]),
    h: n.h[0] < 2 ? null : one("h", n.h[1], [0, -1, 0], [cx, b[1], zf]),
    d: one("d", maxDepth(s.region), [0, 0, back ? 1 : -1], [cx, cy, back ? b[5] : b[2]]),
  };
}

/** 고른 칸의 한 치수를 v mm로 바꾼 새 inner (숫자 칸과 같은 계산). 못 바꾸면 null */
function cellEdit(cab, st, a, v) {
  const s = innerSel(cab, st), big = (s.region.type === "shelf") === (a === "w");
  const lines = a === "d" ? setDepth(s.region, s.lines, v, s.line, s.cell) : big ? setSize(s.region, s.lines, v, s.line) : setSize(s.region, s.lines, v, s.cell, s.line);
  return lines ? withLines(s.cab, s.key, lines) : null;
}

/** 3D 축 끌기: 범위 밖이면 끝 값에 붙인다. 장을 따라가는 축이면 null */
export function innerAxisEdit(cab, st, a, v) {
  const ax = innerAxes(cab, st)?.[a];
  return ax ? cellEdit(cab, st, a, Math.min(ax.max, Math.max(ax.min, Math.round(v)))) : null;
}

// 장 정면 그림 (크기 비율 그대로). sel이 있으면 그 자리의 칸을 누를 수 있다
function frontSvg(cab, sel = null) {
  const { w, h } = cab.outer_mm, k = Math.min(MAX_W / w, MAX_H / h), W = w * k, H = h * k;
  const X = (v) => +((v + w / 2) * k).toFixed(1), Y = (v) => +((h - v) * k).toFixed(1);
  const rect = (b, cls, more = "") => `<rect class="${cls}" x="${X(b.x0)}" y="${Y(b.y1)}" width="${Math.max(0, X(b.x1) - X(b.x0)).toFixed(1)}" height="${Math.max(0, Y(b.y0) - Y(b.y1)).toFixed(1)}"${more}/>`;
  const rs = sel?.rs || regions(cab);
  const others = Object.entries(rs).filter(([key]) => key !== sel?.key && key !== "back" && !(key === "front" && sel)).map(([key, r]) => cells(r, linesOf(cab, key, r))
    .map((c) => rect(c, "ci-cell off", sel ? ` data-ci-go="${key}"` : "")).join("")).join("");
  const mine = !sel ? "" : sel.all.map((c) => {
    const on = c.line === sel.line && c.cell === sel.cell, pw = c.w * k, ph = c.h * k, x = (X(c.x0) + X(c.x1)) / 2, y = (Y(c.y0) + Y(c.y1)) / 2;
    const size = `${n0(c.w)}×${n0(c.h)}`, shallow = c.d < maxDepth(sel.region);
    const fits = (t, room) => room > t.length * 6.6 + 4, tall = !fits(size, pw) && pw > 13 && fits(size, ph); // 좁고 긴 칸은 글을 세워 쓴다
    const text = tall ? size : ph < 13 ? "" : fits(size, pw) ? size : fits(n0(c.h), pw) ? n0(c.h) : "";
    return `<g class="ci-g${on ? " on" : ""}" role="button" tabindex="0" data-ci-cell="${c.line}-${c.cell}" aria-pressed="${on}" aria-label="너비 ${n0(c.w)}, 높이 ${n0(c.h)}, 깊이 ${n0(c.d)} mm 칸">${rect(c, `ci-cell${shallow ? " shallow" : ""}`)}${text
      ? tall ? `<text x="${x}" y="${y + 4}" transform="rotate(-90 ${x} ${y})">${text}</text>` : `<text x="${x}" y="${y + (shallow && ph > 32 ? -3 : 4)}">${text}</text>${shallow && ph > 32 && pw > 58 ? `<text class="sub" x="${x}" y="${y + 12}">깊이 ${n0(c.d)}</text>` : ""}` : ""}</g>`;
  }).join("");
  return `<svg class="ci-svg" viewBox="-1 -1 ${(W + 2).toFixed(1)} ${(H + 2).toFixed(1)}" width="${(W + 2).toFixed(0)}" height="${(H + 2).toFixed(0)}"${sel ? ' role="group" aria-label="장 정면. 칸을 눌러 고르세요"' : ' aria-hidden="true"'}>
    <rect class="ci-box" x="0" y="0" width="${W.toFixed(1)}" height="${H.toFixed(1)}"/>${others}${mine}</svg>`;
}

/** '치수' 탭 맨 위: 정면 그림 둘레에 너비·높이·깊이 (창·문 고치기와 같은 모양). attr(축) = 저장을 잇는 쪽이 쓰는 속성 (kitchen.js는 data-ow·oh·od, wallrun.js는 id) */
export function outerFigHtml(cab, attr = (a) => `data-o${a}`) {
  const f = (a, label) => `<label class="ci-f">${label}<input type="number" inputmode="numeric" min="10" step="10" data-fig="${a}" ${attr(a)} value="${cab.outer_mm[a]}" aria-label="장 ${label} (mm)"></label>`;
  return `<section class="ci-fig outer" aria-label="장 바깥 크기">${f("w", "너비")}<div class="ci-draw">${frontSvg(cab)}</div><div class="ci-side">${f("h", "높이")}${f("d", "깊이")}</div><p class="ci-unit">단위 mm</p></section>`;
}

/** 숫자를 치는 동안 그림이 따라 바뀐다. 저장은 값을 다 넣었을 때 (kitchen.js·wallrun.js의 change) */
export function wireOuterFig(box, cab) {
  const fig = box.querySelector(".ci-fig.outer");
  fig?.addEventListener("input", () => {
    const o = { ...cab.outer_mm };
    for (const a of "whd") { const v = Number(fig.querySelector(`[data-fig="${a}"]`)?.value); if (v >= 100 && v <= 6000) o[a] = v; }
    fig.querySelector(".ci-draw").innerHTML = frontSvg({ ...cab, outer_mm: o });
  });
}

const FOCUS = ["data-ci-mm", "data-ci-step", "data-ci-cell", "data-ci-region", "data-fig"];
/** 판을 다시 그리기 전에 부르고, 그린 뒤 돌려받은 함수를 부르면 초점과 치던 값이 그대로다 (저장이 끝나 판이 통째로 바뀌어도) */
export function holdFocus(box) {
  const a = box.contains(document.activeElement) ? document.activeElement : null;
  const key = a && FOCUS.find((k) => a.hasAttribute(k));
  if (!key) return () => {};
  const at = `[${key}="${a.getAttribute(key)}"]`, typed = a.tagName === "INPUT" && a.value !== a.defaultValue ? a.value : null;
  return () => {
    const el = box.querySelector(at);
    if (!el) return;
    el.focus({ preventScroll: true });
    if (typed == null) { el.select?.(); return; }
    el.value = typed; // 코드로 넣은 값은 그대로 나가면 change가 안 난다. 나갈 때 직접 알린다
    el.addEventListener("blur", () => { if (el.isConnected && el.value !== el.defaultValue) el.dispatchEvent(new Event("change", { bubbles: true })); }, { once: true });
  };
}

/** '안쪽' 탭 */
export function cabInnerHtml(cab, st = {}) {
  const s = innerSel(cab, st);
  if (!s) return "";
  const isShelf = s.region.type === "shelf", c = s.all.find((q) => q.line === s.line && q.cell === s.cell);
  const ln = s.lines[s.line], it = ln.cells[s.cell], many = s.lines.length > 1;
  const step = (kind, label, n, max, tip) => `<div class="ci-step" role="group" aria-label="${label}" title="${esc(tip)}"><span>${label}</span>
      <button type="button" data-ci-step="${kind}:-1" aria-label="${label} 줄이기"${n <= 1 ? " disabled" : ""}>−</button><b aria-live="polite">${n}</b><button type="button" data-ci-step="${kind}:1" aria-label="${label} 늘리기"${n >= max ? " disabled" : ""}>+</button></div>`;
  // 큰 칸(line)과 작은 칸(cell)이 각각 어느 치수인지: 선반 자리는 너비·높이, 서랍 자리는 높이·너비
  const own = { [isShelf ? "w" : "h"]: { mm: ln.mm, n: s.lines.length, max: maxSize(s.region, s.lines) }, [isShelf ? "h" : "w"]: { mm: it.mm, n: ln.cells.length, max: maxSize(s.region, s.lines, s.line) } };
  const field = (a, label) => {
    const o = own[a], lock = o && o.n < 2, fixed = o ? o.mm != null : it.d != null, max = o ? o.max : Math.ceil(maxDepth(s.region));
    const tip = lock ? `칸이 하나라 장 ${label}를 따라가요. 칸 수를 늘리면 정할 수 있어요` : `${MIN_MM}~${n0(max)} mm. ${fixed ? "비우면 다시 자동으로 맞춰요" : o ? "지금은 남는 만큼 자동이에요" : "지금은 끝까지 써요"}`;
    return `<label class="ci-f${fixed ? " fixed" : ""}" title="${esc(tip)}">${label}<input type="number" inputmode="numeric" min="${MIN_MM}" max="${max}" step="1" data-ci-mm="${a}" value="${+c[a].toFixed(1)}" aria-label="칸 ${label} (mm)"${lock ? " disabled" : ""}></label>`;
  };
  const b = s.region.box;
  return `<div class="ci">
    ${s.keys.length > 1 ? `<div class="seg2 ci-regions" role="group" aria-label="고칠 자리" style="--n:${s.keys.length}">${s.keys.map((k) => `<button type="button" data-ci-region="${k}" class="${k === s.key ? "on" : ""}" aria-pressed="${k === s.key}">${regionName(k, s.rs)}</button>`).join("")}</div>` : ""}
    <section class="ci-fig" aria-label="안쪽 칸"><div class="ci-draw">${frontSvg(s.cab, s)}</div>
      <p class="ci-unit" title="${esc(`${regionName(s.key, s.rs)} 전체의 너비 × 높이 × 깊이. 장 바깥 크기를 바꾸면 따라가요`)}">안쪽 전체 ${n0(b[3] - b[0])} × ${n0(b[4] - b[1])} × ${n0(b[5] - b[2])} mm</p></section>
    <div class="ci-steps">${isShelf
      ? step("line", "가로 칸", s.lines.length, maxCount(s.region, s.lines), "세로판을 세워 옆으로 나눠요") + step("cell", many ? `${s.line + 1}번째 줄 세로 칸` : "세로 칸", ln.cells.length, maxCount(s.region, s.lines, s.line), "선반을 놓아 위아래로 나눠요")
      : step("line", "서랍 단", s.lines.length, maxCount(s.region, s.lines), "서랍을 위아래로 나눠요") + step("cell", many ? `${s.line + 1}번째 단 좌우 칸` : "좌우 칸", ln.cells.length, maxCount(s.region, s.lines, s.line), "이 단을 옆으로 나눠요")}</div>
    <div class="ci-fields" role="group" aria-label="고른 칸 치수" data-orig="${esc(origScope(st, s))}">${field("w", "너비")}${field("h", "높이")}${field("d", "깊이")}</div>
    <div class="ci-acts"><button type="button" class="ghost small" data-ci-even title="칸 수는 두고 모든 칸을 같은 크기로 맞춰요">고르게 나누기</button><button type="button" class="ghost small" data-ci-reset title="이 장의 기본 칸으로 되돌려요"${s.cab.parts?.inner?.[s.key] ? "" : " disabled"}>처음대로</button></div>
  </div>`;
}

/** '안쪽' 탭 잇기. slot = 탭 내용이 들어가는 요소. on: {save(inner): 저장 (Promise면 끝날 때까지 새 값을 보여 준다), toast(글, 오류), view(): 고른 칸이 바뀜} */
export function wireCabInner(slot, cab, st, on) {
  if (!slot || !innerSel(cab, st)) return;
  const draw = () => { // 치던 칸을 잃지 않게 같은 자리에 다시 초점을 둔다
    if (!slot.isConnected) return;
    const back = holdFocus(slot);
    slot.innerHTML = cabInnerHtml(cab, st);
    wire();
    back();
  };
  const save = (inner) => {
    st.draft = inner;
    draw(); on.view?.();
    clearTimeout(st.timer);
    const send = async () => { // 단추를 잇달아 누르면 마지막 것만 보낸다
      const sent = st.draft;
      clearTimeout(st.timer); st.flush = null;
      try { await on.save(sent); } finally { if (st.draft === sent) { st.draft = null; on.done?.(); } }
    };
    st.flush = send; // 벽면 세트의 '저장'처럼 곧바로 내보낼 때
    st.timer = setTimeout(send, 250);
  };
  const edit = (fn) => {
    const s = innerSel(cab, st), lines = fn(s);
    if (lines) save(withLines(s.cab, s.key, lines)); else draw();
    return !!lines;
  };
  const pick = (patch) => { Object.assign(st, patch); draw(); on.view?.(); };
  const wire = () => {
    slot.querySelectorAll("[data-ci-region]").forEach((b) => (b.onclick = () => pick({ key: b.dataset.ciRegion, line: 0, cell: 0 })));
    slot.querySelectorAll("[data-ci-go]").forEach((b) => (b.onclick = () => pick({ key: b.dataset.ciGo, line: 0, cell: 0 })));
    slot.querySelectorAll("[data-ci-cell]").forEach((g) => {
      const go = () => { const [line, cell] = g.dataset.ciCell.split("-").map(Number); pick({ line, cell }); };
      g.onclick = go;
      g.onkeydown = (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); e.stopPropagation(); go(); } };
    });
    slot.querySelectorAll("[data-ci-step]").forEach((b) => (b.onclick = () => edit((s) => {
      const [kind, d] = b.dataset.ciStep.split(":"), line = kind === "line" ? null : s.line;
      const now = line == null ? s.lines.length : s.lines[line].cells.length;
      return setCount(s.region, s.lines, now + Number(d), line);
    })));
    slot.querySelectorAll("[data-ci-mm]").forEach((el) => (el.onchange = () => setTimeout(() => { // 다음 칸으로 초점이 옮겨 간 뒤에 다시 그린다
      if (!el.isConnected) return; // 판이 다시 그려지며 떨어져 나온 칸. 치던 값은 새 칸이 이어받았다
      const a = el.dataset.ciMm, inner = cellEdit(cab, st, a, el.value === "" ? null : Number(el.value));
      if (inner) save(inner); else draw();
      if (!inner) { const f = slot.querySelector(`[data-ci-mm="${a}"]`); if (f) f.value = f.defaultValue; on.toast(`${MIN_MM}~${el.max} mm 사이로 넣어 주세요`, true); }
    })));
    const even = slot.querySelector("[data-ci-even]"), reset = slot.querySelector("[data-ci-reset]");
    if (even) even.onclick = () => edit((s) => evenly(s.region, s.lines));
    if (reset) reset.onclick = () => { const s = innerSel(cab, st); save(withLines(s.cab, s.key, null)); };
  };
  // 3D 축 손잡이 (viewer.setCabInside의 onAxis): 끄는 동안은 그림만, 놓으면 저장
  st.axis = (a, v, done) => {
    const inner = innerAxisEdit(cab, st, a, v);
    if (!inner) return;
    if (done) { save(inner); return; }
    clearTimeout(st.timer);
    st.draft = inner; draw(); on.view?.();
  };
  wire();
}
