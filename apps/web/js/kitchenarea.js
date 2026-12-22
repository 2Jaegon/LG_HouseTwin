// 주방 영역 편집기: 평면 위 반투명 사각형을 끌어 옮기고, 모서리로 크기를 바꾸고, 숫자로도 맞춘다.
// 영역은 통로까지 포함한 설계 범위다. 서버가 다시 검사하고(방 밖·너무 좁음 거절) 배치 계산에 쓴다.
// 좌표는 평면 m (x, y = 3D x, z). 숫자 칸은 mm, 위치는 방 왼쪽·위쪽 끝에서 잰다.
import { zoneName } from "./areas.js";
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);

export const MIN_M = 0.5;       // 서버 MIN_AREA_M2(0.25 m²)와 맞춘 한 변 최소 길이
const DEFAULT_DEPTH_M = 2.4;    // 기본 영역: 시작 벽에서 방 안쪽으로 (장 깊이 + 통로 + 아일랜드 자리)
const NUDGE_M = 0.05, NUDGE_BIG_M = 0.5;

const r3 = (v) => Math.round(v * 1000) / 1000;
// SVG는 mm 단위로 그린다. m 단위(글자 0.3)로 그리면 크롬이 작은 글자 간격을 뭉개 겹쳐 보인다
const U = 1000;
const u = (v) => Math.round(v * U * 10) / 10;
const mm = (m) => Math.round(m * 1000).toLocaleString("ko-KR");
const clamp = (v, a, b) => Math.min(Math.max(v, a), b);
const tidy = (r) => ({ x: r3(r.x), y: r3(r.y), w: r3(r.w), d: r3(r.d) });

/** 방 바닥 테두리 사각형 {x0, y0, x1, y1}: 스캔 바닥 → 바닥 하나 → 벽 끝점 (서버 room_outlines와 같은 순서) */
export function roomBox(room) {
  const pts = room.floors?.length ? room.floors.flat() : room.floor?.length >= 3 ? room.floor : room.walls.flatMap((w) => [w.start, w.end]);
  const xs = pts.map((p) => p[0]), ys = pts.map((p) => p[1]);
  return { x0: Math.min(...xs), y0: Math.min(...ys), x1: Math.max(...xs), y1: Math.max(...ys) };
}

export function rectOfPoly(poly) {
  const xs = poly.map((p) => p[0]), ys = poly.map((p) => p[1]);
  const x = Math.min(...xs), y = Math.min(...ys);
  return tidy({ x, y, w: Math.max(...xs) - x, d: Math.max(...ys) - y });
}

export function rectPoly(r) {
  const { x, y, w, d } = tidy(r);
  return [[x, y], [r3(x + w), y], [r3(x + w), r3(y + d)], [x, r3(y + d)]];
}

/** 방 안으로 밀어 넣고 한 변을 0.5 m 이상, 방 크기 이하로 */
export function clampRect(r, box) {
  const w = clamp(r.w, MIN_M, box.x1 - box.x0), d = clamp(r.d, MIN_M, box.y1 - box.y0);
  return tidy({ x: clamp(r.x, box.x0, box.x1 - w), y: clamp(r.y, box.y0, box.y1 - d), w, d });
}

export function moveRect(r, dx, dy, box) {
  return clampRect({ ...r, x: r.x + dx, y: r.y + dy }, box);
}

/** corner: n(위)·s(아래) + w(왼쪽)·e(오른쪽). 맞은편 모서리는 그대로 둔다 */
export function resizeRect(r, corner, dx, dy, box) {
  let l = r.x, rt = r.x + r.w, t = r.y, b = r.y + r.d;
  if (corner.includes("w")) l = clamp(l + dx, box.x0, rt - MIN_M);
  if (corner.includes("e")) rt = clamp(rt + dx, l + MIN_M, box.x1);
  if (corner.includes("n")) t = clamp(t + dy, box.y0, b - MIN_M);
  if (corner.includes("s")) b = clamp(b + dy, t + MIN_M, box.y1);
  return tidy({ x: l, y: t, w: rt - l, d: b - t });
}

/** 숫자 칸 하나 (mm). 숫자가 아니면 null */
export function setDim(r, key, value, box) {
  const v = typeof value === "number" ? value : String(value ?? "").trim() === "" ? NaN : Number(value);
  if (!Number.isFinite(v)) return null;
  const m = v / 1000;
  const next = { ...r, ...(key === "x" ? { x: box.x0 + m } : key === "y" ? { y: box.y0 + m } : { [key]: m }) };
  return clampRect(next, box);
}

/** 시작 벽 전체 길이, 방 안쪽으로 2.4 m */
export function defaultRect(room, wallId) {
  const box = roomBox(room);
  const w = room.walls.find((q) => q.wall_id === wallId);
  if (!w) return clampRect({ x: box.x0, y: box.y0, w: box.x1 - box.x0, d: box.y1 - box.y0 }, box);
  const [a, b] = [w.start, w.end];
  const across = Math.abs(b[0] - a[0]) >= Math.abs(b[1] - a[1]); // 가로 벽이면 세로로 넓힌다
  const lo = (i) => Math.min(a[i], b[i]), hi = (i) => Math.max(a[i], b[i]);
  const x0 = across ? lo(0) : lo(0) - DEFAULT_DEPTH_M, x1 = across ? hi(0) : hi(0) + DEFAULT_DEPTH_M;
  const y0 = across ? lo(1) - DEFAULT_DEPTH_M : lo(1), y1 = across ? hi(1) + DEFAULT_DEPTH_M : hi(1);
  const l = Math.max(x0, box.x0), t = Math.max(y0, box.y0);
  return clampRect({ x: l, y: t, w: Math.min(x1, box.x1) - l, d: Math.min(y1, box.y1) - t }, box);
}

export function kitchenZone(zones, id) {
  const valid = (zones || []).filter(z => z.purpose === "kitchen" && z.polygon_m?.length >= 3);
  return id ? valid.find(z => z.zone_id === id) || null : valid.length === 1 ? valid[0] : null;
}

/** 편집 시작: 저장한 주방 영역이 있으면 그 사각형, 없으면 시작 벽 기본 영역 */
export function openEdit(room, zones, wallId, zoneId) {
  const z = kitchenZone(zones, zoneId);
  const rect = z ? clampRect(rectOfPoly(z.polygon_m), roomBox(room)) : defaultRect(room, wallId);
  const corners = rectPoly(rect);
  const rectangular = z?.polygon_m.length === 4 && z.polygon_m.every(p => corners.some(q=>Math.abs(p[0]-q[0])<0.001 && Math.abs(p[1]-q[1])<0.001));
  return { rect, start: rect, polygon: z && !rectangular ? z.polygon_m.map(p=>[...p]) : null,
    zone_id: z?.zone_id || null, wall_id: wallId, error: null, saving: false };
}
export const editPolygon = ed => ed.polygon ? ed.polygon.map(p=>[...p]) : rectPoly(ed.rect);
export function setVertex(ed, index, axis, value, box) {
  const n = Number(value) / 1000;
  if (!ed.polygon?.[index] || ![0,1].includes(axis) || !Number.isFinite(n) || String(value).trim() === "") return false;
  ed.polygon = ed.polygon.map(p=>[...p]);
  ed.polygon[index][axis] = r3(clamp(n, axis === 0 ? box.x0 : box.y0, axis === 0 ? box.x1 : box.y1));
  ed.rect = rectOfPoly(ed.polygon); ed.error = null; return true;
}
function polygonSvg(ed, box) {
  const s = Math.max(box.x1-box.x0,box.y1-box.y0)/26;
  return `<polygon class="ka-rect" data-ka-move tabindex="0" aria-label="선택한 주방 경계" points="${ed.polygon.map(p=>p.map(u).join(",")).join(" ")}"/>${ed.polygon.map((p,i)=>`<g class="ka-hg" data-ka-vertex="${i}"><title>꼭짓점 ${i+1} 옮기기</title><circle class="ka-hit" cx="${u(p[0])}" cy="${u(p[1])}" r="${u(s*1.8)}"/><circle class="ka-h" cx="${u(p[0])}" cy="${u(p[1])}" r="${u(s*0.7)}"/></g>`).join("")}`;
}
export function zonePickerHtml(zones, selected, busy) {
  const valid = (zones || []).filter(z=>z.purpose === "kitchen" && z.polygon_m?.length>=3);
  return `<p class="hint-sm">한 영역을 골라 주세요. 선택한 경계 안에서만 설계해요.</p><div class="re-chips">${valid.map(z=>{const r=rectOfPoly(z.polygon_m);return `<button class="re-chip${selected?.zone_id===z.zone_id ? " on" : ""}" data-pf-zone="${esc(z.zone_id)}" aria-pressed="${selected?.zone_id===z.zone_id}"${busy ? " disabled" : ""}>${esc(zoneName(z))} · ${mm(r.w)} × ${mm(r.d)} mm</button>`;}).join("")}</div><button class="ghost small" data-ka-new${busy ? " disabled" : ""}>새 주방 영역 그리기</button>`;
}

/** 사각형·손잡이·치수 (끄는 동안 이 부분만 다시 그린다) */
export function rectSvg(r, box) {
  const s = Math.max(box.x1 - box.x0, box.y1 - box.y0) / 26; // 글자·손잡이 크기 (방 크기에 비례)
  const corners = { nw: [r.x, r.y], ne: [r.x + r.w, r.y], se: [r.x + r.w, r.y + r.d], sw: [r.x, r.y + r.d] };
  return `<rect class="ka-rect" data-ka-move tabindex="0" role="slider" aria-label="주방 영역 (화살표로 옮기기)" aria-valuetext="가로 ${mm(r.w)} mm, 세로 ${mm(r.d)} mm"
      x="${u(r.x)}" y="${u(r.y)}" width="${u(r.w)}" height="${u(r.d)}"/>
    <text class="ka-dim" x="${u(r.x + r.w / 2)}" y="${u(r.y + r.d / 2 - s * 0.3)}" font-size="${u(s)}" text-anchor="middle">가로 ${mm(r.w)} mm</text>
    <text class="ka-dim" x="${u(r.x + r.w / 2)}" y="${u(r.y + r.d / 2 + s * 1.0)}" font-size="${u(s)}" text-anchor="middle">세로 ${mm(r.d)} mm</text>
    ${Object.entries(corners).map(([k, [x, y]]) => `<g class="ka-hg" data-ka-corner="${k}"><title>모서리를 끌어 크기 바꾸기</title>
      <circle class="ka-hit" cx="${u(x)}" cy="${u(y)}" r="${u(s * 1.8)}"/><circle class="ka-h" cx="${u(x)}" cy="${u(y)}" r="${u(s * 0.7)}"/></g>`).join("")}`;
}

const DIMS = [["x", "왼쪽 끝에서"], ["y", "위쪽 끝에서"], ["w", "가로"], ["d", "세로"]];
const dimMm = (r, box, k) => Math.round((k === "x" ? r.x - box.x0 : k === "y" ? r.y - box.y0 : r[k]) * 1000);

export function editorHtml(ed, room) {
  const box = roomBox(room), pad = Math.max(box.x1 - box.x0, box.y1 - box.y0) * 0.08;
  const vb = [box.x0 - pad, box.y0 - pad, box.x1 - box.x0 + 2 * pad, box.y1 - box.y0 + 2 * pad].map(u).join(" ");
  const floors = (room.floors?.length ? room.floors : [[[box.x0, box.y0], [box.x1, box.y0], [box.x1, box.y1], [box.x0, box.y1]]])
    .map((f) => `<polygon class="ka-floor" points="${f.map((p) => `${u(p[0])},${u(p[1])}`).join(" ")}"/>`).join("");
  const walls = room.walls.map((w) => `<line class="ka-wall${w.wall_id === ed.wall_id ? " start" : ""}" x1="${u(w.start[0])}" y1="${u(w.start[1])}" x2="${u(w.end[0])}" y2="${u(w.end[1])}"/>`).join("");
  const off = ed.saving ? " disabled" : "";
  return `<div class="ka" role="group" aria-label="주방 영역 편집">
    <p class="pfl-sub"><b>주방 영역</b> <small>${ed.polygon ? "기존 경계를 그대로 편집해요. 꼭짓점을 옮겨 실제 모양에 맞춰 주세요" : "사각형을 끌어 옮기고 모서리를 끌어 크기를 바꿔요. 통로까지 넉넉히 잡아 주세요"}</small></p>
    <svg class="ka-plan" data-ka-svg viewBox="${vb}" preserveAspectRatio="xMidYMid meet" style="touch-action: none">${floors}${walls}<g data-ka-g>${ed.polygon ? polygonSvg(ed,box) : rectSvg(ed.rect, box)}</g></svg>
    <p class="hint-sm">3D 바닥의 분홍색 면과 테두리가 지금 지정한 범위예요. 이동·크기 변경이 바로 반영돼요.</p>
    ${ed.polygon ? `<p>선택 범위 가로 ${mm(ed.rect.w)} × 세로 ${mm(ed.rect.d)} mm</p><div class="ka-dims" data-orig="ka">${ed.polygon.map((p,i)=>p.map((n,j)=>`<label><span>점 ${i+1} ${j===0 ? "가로" : "세로"} 위치</span><input type="number" step="10" data-ka-point="${i},${j}" value="${Math.round(n*1000)}"${off}><small>mm</small></label>`).join("")).join("")}</div>` : `<div class="ka-dims" data-orig="ka">${DIMS.map(([k, t]) => `<label><span>${t}</span><input type="number" inputmode="numeric" step="10" data-ka-dim="${k}" value="${dimMm(ed.rect, box, k)}"${off}><small>mm</small></label>`).join("")}</div>`}
    <p class="hint-sm">영역에 닿은 실제 벽에만 장을 놓고, 장·가전 바닥 전체가 영역 안에 있어야 해요. 영역을 모두 장으로 채우지는 않아요.</p>
    ${ed.error ? `<p class="pfl-err" role="alert">${esc(ed.error)}</p>` : ""}
    <div class="re-acts"><button class="primary small" data-ka-ok${off}>${ed.saving ? "저장하는 중…" : "영역 확정"}</button>
      ${ed.polygon ? "" : `<button class="ghost small" data-ka-reset${off}>초기화</button>`}<button class="ghost small" data-ka-cancel${off}>취소</button></div></div>`;
}

export function zoneSummaryHtml(zone, busy, room) {
  const off = busy ? " disabled" : "";
  if (!zone) return `<div class="ka-sum"><p class="pfl-sub"><b>주방 영역</b> <small>기존 영역을 고르거나 새로 그려 주세요. 벽 선택 없이 시작해요</small></p>
    <button class="ghost small" data-ka-open${off}>주방 영역 그리기</button></div>`;
  const r = rectOfPoly(zone.polygon_m);
  const box = room && roomBox(room), pad = box ? Math.max(box.x1-box.x0,box.y1-box.y0)*0.05 : 0;
  const plan = !room ? "" : `<svg class="ka-plan" viewBox="${[box.x0-pad,box.y0-pad,box.x1-box.x0+2*pad,box.y1-box.y0+2*pad].map(u).join(" ")}" aria-label="선택한 주방 영역과 실제 벽"><polygon class="ka-rect" points="${zone.polygon_m.map(p=>p.map(u).join(",")).join(" ")}"/>${room.walls.map(w=>`<line class="ka-wall" x1="${u(w.start[0])}" y1="${u(w.start[1])}" x2="${u(w.end[0])}" y2="${u(w.end[1])}"/>`).join("")}</svg>`;
  return `<div class="ka-sum"><p class="pfl-sub"><b>${esc(zoneName(zone))} ${mm(r.w)} × ${mm(r.d)} mm</b> <small>이 영역 안에서만 배치안을 만들어요. 치수는 경계의 최대 가로·세로예요</small></p>${plan}
    <button class="ghost small" data-ka-open${off}>영역 고치기</button></div>`;
}

/** 화면 연결: 끌기(마우스·터치·펜 같은 포인터 이벤트), 화살표 키, 숫자 칸, 초기화. 취소·확정은 부르는 쪽이 한다 */
export function wireEditor(root, ed, room, { changed } = {}) {
  const svg = root.querySelector("[data-ka-svg]"), g = root.querySelector("[data-ka-g]");
  if (!svg || !g) return;
  const box = roomBox(room);
  const show = (typing = false) => {
    g.innerHTML = ed.polygon ? polygonSvg(ed,box) : rectSvg(ed.rect, box);
    root.querySelectorAll("[data-ka-dim]").forEach((i) => { if (!typing || i !== document.activeElement) i.value = dimMm(ed.rect, box, i.dataset.kaDim); });
    root.querySelectorAll("[data-ka-point]").forEach(i=>{if(!typing || i !== document.activeElement){const [n,a]=i.dataset.kaPoint.split(",").map(Number);i.value=Math.round(ed.polygon[n][a]*1000);}});
    changed?.();
  };
  const at = (e) => { const p = new DOMPoint(e.clientX, e.clientY).matrixTransform(svg.getScreenCTM().inverse()); return [p.x / U, p.y / U]; };
  let drag = null;
  svg.addEventListener("pointerdown", (e) => {
    if (ed.saving) return;
    const corner = e.target.closest("[data-ka-corner]")?.dataset.kaCorner;
    const vertex = e.target.closest("[data-ka-vertex]")?.dataset.kaVertex;
    if (!corner && vertex === undefined && !e.target.closest("[data-ka-move]")) return;
    e.preventDefault();
    try { svg.setPointerCapture(e.pointerId); } catch { /* 포인터가 이미 끝났으면 잡지 않고 이어서 받는다 */ }
    drag = { id: e.pointerId, corner, vertex, from: at(e), r0: ed.rect, p0: ed.polygon?.map(p=>[...p]) };
  });
  svg.addEventListener("pointermove", (e) => {
    if (!drag || e.pointerId !== drag.id) return;
    const [x, y] = at(e), dx = x - drag.from[0], dy = y - drag.from[1];
    if (drag.p0) {
      if (drag.vertex !== undefined) {
        ed.polygon = drag.p0.map(p=>[...p]); const i=Number(drag.vertex);
        ed.polygon[i]=[r3(clamp(drag.p0[i][0]+dx,box.x0,box.x1)),r3(clamp(drag.p0[i][1]+dy,box.y0,box.y1))];
        ed.rect=rectOfPoly(ed.polygon);
      } else { const r=moveRect(drag.r0,dx,dy,box); ed.polygon=drag.p0.map(p=>[r3(p[0]+r.x-drag.r0.x),r3(p[1]+r.y-drag.r0.y)]); ed.rect=r; }
    } else ed.rect = drag.corner ? resizeRect(drag.r0, drag.corner, dx, dy, box) : moveRect(drag.r0, dx, dy, box);
    ed.error = null;
    show();
  });
  const end = (e) => { if (drag && e.pointerId === drag.id) drag = null; };
  svg.addEventListener("pointerup", end);
  svg.addEventListener("pointercancel", end);
  svg.addEventListener("keydown", (e) => {
    const k = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] }[e.key];
    if (!k || !e.target.closest("[data-ka-move]") || ed.saving) return;
    e.preventDefault();
    const step = e.shiftKey ? NUDGE_BIG_M : NUDGE_M;
    const old=ed.rect; ed.rect = moveRect(ed.rect, k[0] * step, k[1] * step, box);
    if(ed.polygon) ed.polygon=ed.polygon.map(p=>[r3(p[0]+ed.rect.x-old.x),r3(p[1]+ed.rect.y-old.y)]);
    show();
    svg.querySelector("[data-ka-move]")?.focus();
  });
  root.querySelectorAll("[data-ka-dim]").forEach((i) => {
    const update = commit => {
      if (ed.saving) return;
      const next = setDim(ed.rect, i.dataset.kaDim, i.value, box);
      if (!next) { if (commit) i.value = dimMm(ed.rect, box, i.dataset.kaDim); return; }
      ed.rect = next; ed.error = null;
      if (commit) i.value = dimMm(ed.rect, box, i.dataset.kaDim);
      show(!commit);
    };
    i.addEventListener("input", () => update(false));
    i.addEventListener("change", () => update(true));
  });
  root.querySelectorAll("[data-ka-point]").forEach(i=>{
    const update=commit=>{if(ed.saving)return;const [n,a]=i.dataset.kaPoint.split(",").map(Number);if(setVertex(ed,n,a,i.value,box))show(!commit);};
    i.addEventListener("input",()=>update(false));i.addEventListener("change",()=>update(true));
  });
  root.querySelector("[data-ka-reset]")?.addEventListener("click", () => { ed.rect = defaultRect(room, ed.wall_id); ed.error = null; show(); });
}
