// 벽 개구부에 다는 문 판정 (docs/specs/doors.md). three.js 없이 평면 계산만 한다 → tests/web/doorfit.test.mjs
//
// 좌표
//  - 평면 (x, z) = 3D (x, z), m. 벽은 start→end 가운데 선 ± 두께/2 (collide.js wallBody와 같다).
//  - face: 문을 다는 벽면. 벽 start→end를 따라 서서 left·right (Opening.swing과 같은 기준). 여닫이는 이 면 쪽 방으로 열린다.
//  - 문 틀(door frame) = GLB 규약 housetwin-door-v1: 원점 = 개구부 가운데·설치 면, X = 모델의 +x(거울이면 벽에서 반대 방향),
//    Z = 설치 면 쪽 방, Y = 위. 모델을 원래 모양대로 놓고 보는 좌표라 카탈로그 상자(mm)를 그대로 쓰고, 장애물을 이 좌표로 옮겨 견준다.
//  - 슬라이딩 문짝은 +X로 간다 (벽면형: 벽 앞, 포켓형: 벽 속). 여닫이는 힌지축(Y)을 돌아 +Z로 열린다.
// 판정
//  - 화면에 그린 외곽(문짝·손잡이·행거·레일)과 벽·걸레받이·문선·창틀·가구·스캔 가구·다른 문·천장/보를 견준다. 맞닿음은 충돌이 아니다.
//  - 중간에 걸리면 거기서 멈춘다 (통과해 끝까지 열지 않는다). 처음부터 겹치면 0. 여닫이는 연속한 두 자세의 볼록 껍질로 쓸고 지나간 자리를 본다.
//  - 숫자는 공간 판정값이다. 제품 최대 이동거리·최대 각도는 사진으로 알 수 없어 '미확인'으로 둔다. 업계 공통값을 쓰지 않는다.
import { body as placementBody } from "./collide.js";
import { josa } from "./josa.js";
import { confirmedPocket } from "./doors-state.js";

export const EPS = 1e-4;
const MM = 0.001;
export const BASEBOARD = { h: 0.08, proj: 0.012 }; // room3d.js 걸레받이: 높이 0.08, 벽 두께 + 0.024
export const CASING = { w: 0.05, proj: 0.02 }; // room3d.js 문·창틀: FRAME_W 0.05, 깊이 = 벽 두께 + 0.04
export const FLAT_SKUS = new Set(["decor:rug"]);
export const OP_KO = { wall_slide: "벽면형 슬라이딩", pocket: "포켓형 슬라이딩", swing: "여닫이" };
const PART_KO = { Leaf_Body: "문짝", Leaf_Glass: "문짝 유리", Leaf_Handle: "손잡이", Leaf_HandlePost: "손잡이 받침", Leaf_Hanger: "행거",
  Leaf_Pull: "매입 손잡이", rail: "상부 레일" };
export const partKo = (n) => PART_KO[n] || n;
const ROOM_H = 100; // 벽 높이 끝까지

const sub = (a, b) => [a[0] - b[0], a[1] - b[1]];
const dot = (a, b) => a[0] * b[0] + a[1] * b[1];

export function wallAxes(wall) {
  const v = sub(wall.end, wall.start), L = Math.hypot(v[0], v[1]), d = [v[0] / L, v[1] / L];
  return { d, L, left: [d[1], -d[0]], T: Number(wall.thickness_m || 0.1) };
}

/** 문 틀. install = {face, operation, open_to(start|end, 슬라이딩) | hinge(start|end, 여닫이)}, model = 카탈로그 항목 */
export function frameOf(wall, opening, install, model) {
  const { d, L, left, T } = wallAxes(wall);
  const n = install.face === "right" ? [-left[0], -left[1]] : left;
  const uc = Number(opening.offset_m) + Number(opening.width_m) / 2;
  const origin = [wall.start[0] + d[0] * uc + n[0] * T / 2, wall.start[1] + d[1] * uc + n[1] * T / 2];
  const r = [n[1], -n[0]]; // GLB +x = 설치 면에서 벽을 볼 때 오른쪽
  let k; // 모델 +x가 가야 할 벽 방향 (+1 = 벽 end 쪽)
  if (install.operation === "swing") k = (model.swing.hinge_side === "+x" ? 1 : -1) * (install.hinge === "end" ? 1 : -1);
  else k = install.open_to === "start" ? -1 : 1;
  const mirror = dot(r, d) * k < 0;
  const ex = mirror ? [-r[0], -r[1]] : r;
  return { wall, opening, face: install.face, d, L, T, n, ex, ez: n, origin, uc, mirror,
    yaw: Math.atan2(n[0], n[1]), sill: Number(opening.sill_m || 0), xd: dot(ex, d) };
}
export const toLocal = (F, p) => { const q = sub(p, F.origin); return [dot(q, F.ex), dot(q, F.ez)]; };
export const toWorld = (F, [X, Z]) => [F.origin[0] + F.ex[0] * X + F.ez[0] * Z, F.origin[1] + F.ex[1] * X + F.ez[1] * Z];

/** 개구부 크기에 맞춘 문 (m, 문 틀 좌표, 닫힘). 카탈로그 mm 상자를 늘리고 옮긴다. 웹 3D(door3d.js)도 이 값으로 노드를 맞춘다 */
export function fitDoor(model, opening, operation, wallT) {
  const W = opening.width_m / MM, H = opening.height_m / MM, nom = model.nominal, lf = model.leaf, pv = model.pivot;
  const nativeTop = lf.floor_gap + lf.h, out = { operation, W: W * MM, H: H * MM };
  let sx, sy, leafPos, move;
  if (operation === "wall_slide") {
    const ws = model.wall_slide, leafW = W + 2 * ws.ovl, top = H + ws.ovl_top;
    sx = leafW / lf.w; sy = top / nativeTop;
    leafPos = [pv[0], 0, pv[2]];
    move = (b) => ({ x: [pv[0] + (b.x[0] - pv[0]) * sx, pv[0] + (b.x[1] - pv[0]) * sx], y: [b.y[0] * sy, b.y[1] * sy], z: b.z });
    const travel = W + ws.ovl, railY = top + (ws.rail.y0 - nativeTop), rb = ws.rail_box;
    out.travel = travel * MM;
    out.passage = [-W / 2 * MM, W / 2 * MM];
    out.rail = { x0: (-leafW / 2 - ws.rail.pre) * MM, y0: railY * MM, pre: ws.rail.pre * MM, ext: ws.rail.ext * MM, nativeLen: ws.rail.len * MM,
      y: [(railY + rb.y[0] - ws.rail.y0) * MM, (railY + rb.y[1] - ws.rail.y0) * MM], z: [rb.z[0] * MM, rb.z[1] * MM] };
    out.leafRight = leafW / 2 * MM;
  } else if (operation === "pocket") {
    const pk = model.pocket, lw = W - 2 * pk.frame_t + pk.lap, x0 = -W / 2 + pk.frame_t, top = H + pk.head_in, zc = -wallT / MM / 2;
    sx = lw / lf.w; sy = top / nativeTop;
    leafPos = [x0 + lw / 2, 0, zc];
    move = (b) => ({ x: [leafPos[0] + (b.x[0] - pv[0]) * sx, leafPos[0] + (b.x[1] - pv[0]) * sx], y: [b.y[0] * sy, b.y[1] * sy],
      z: [zc + b.z[0] - pv[2], zc + b.z[1] - pv[2]] });
    out.travel = (W - 2 * pk.frame_t) * MM;
    out.passage = [x0 * MM, (W / 2 - pk.frame_t) * MM];
    out.pocket = { slot: pk.slot_w * MM, entry: (W / 2 - pk.frame_t) * MM, edge: W / 2 * MM, leafZ: [(zc - lf.t / 2) * MM, (zc + lf.t / 2) * MM],
      needLen: (pk.lap - pk.frame_t + W - 2 * pk.frame_t) * MM };
    out.leafRight = (x0 + lw) * MM;
    out.frameScale = [W / nom.op_w, H / nom.op_h, wallT / MM / nom.wall_t];
  } else {
    const sw = model.swing;
    sx = W / nom.op_w; sy = H / nom.op_h;
    leafPos = [sw.hinge_x * sx, 0, 0];
    move = (b) => ({ x: [leafPos[0] + (b.x[0] - sw.hinge_x) * sx, leafPos[0] + (b.x[1] - sw.hinge_x) * sx], y: [b.y[0] * sy, b.y[1] * sy], z: b.z });
    out.hinge = [leafPos[0] * MM, 0];
    out.lambda = sw.hinge_side === "-x" ? 1 : -1; // 문짝이 힌지에서 뻗는 쪽
    out.passage = sw.passage.map((v) => v * sx * MM);
    out.frameScale = [sx, sy, wallT / MM / nom.wall_t];
    out.travel = Math.PI; // 공간 판정은 180°까지. 제품 최대 각도는 미확인
  }
  out.moving = model.moving.map((b) => { const m = move(b); return { name: b.name, x: m.x.map((v) => v * MM), y: m.y.map((v) => v * MM), z: m.z.map((v) => v * MM) }; });
  out.leafPos = leafPos.map((v) => v * MM);
  out.leafScale = [sx, sy, 1];
  const [w0, w1] = model.fit_range.w, [h0, h1] = model.fit_range.h;
  out.fits = sx >= w0 - 1e-9 && sx <= w1 + 1e-9 && sy >= h0 - 1e-9 && sy <= h1 + 1e-9;
  if (!out.fits) out.reason = `이 문 모델은 개구부 ${Math.round(W)}×${Math.round(H)} mm에 맞출 수 없어요 (폭 비율 ${sx.toFixed(2)}·높이 비율 ${sy.toFixed(2)}, 맞춤 허용 폭 ${w0}~${w1}·높이 ${h0}~${h1})`;
  return out;
}

// ---------- 볼록 다각형 ----------
function clipHalf(poly, f) { // f(p) >= 0 쪽만 남긴다 (f는 1차식)
  const out = [];
  for (let i = 0; i < poly.length; i++) {
    const a = poly[i], b = poly[(i + 1) % poly.length], fa = f(a), fb = f(b);
    if (fa >= 0) out.push(a);
    if ((fa >= 0) !== (fb >= 0)) { const t = fa / (fa - fb); out.push([a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t]); }
  }
  return out;
}
/** 다각형 ∩ {z0 ≤ Z ≤ z1}의 X 범위. 띠와 면으로 겹치지 않으면 null */
export function bandExtent(poly, z0, z1) {
  let zl = Infinity, zh = -Infinity;
  for (const p of poly) { zl = Math.min(zl, p[1]); zh = Math.max(zh, p[1]); }
  if (Math.min(zh, z1) - Math.max(zl, z0) <= EPS) return null;
  const pts = clipHalf(clipHalf(poly, (p) => p[1] - z0), (p) => z1 - p[1]);
  if (pts.length < 3) return null;
  let a = Infinity, b = -Infinity;
  for (const p of pts) { a = Math.min(a, p[0]); b = Math.max(b, p[0]); }
  return b - a > EPS ? [a, b] : null;
}
function hull(pts) {
  const p = [...pts].sort((a, b) => a[0] - b[0] || a[1] - b[1]);
  if (p.length < 3) return p;
  const cross = (o, a, b) => (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0]);
  const lo = [], up = [];
  for (const q of p) { while (lo.length >= 2 && cross(lo[lo.length - 2], lo[lo.length - 1], q) <= 0) lo.pop(); lo.push(q); }
  for (const q of p.reverse()) { while (up.length >= 2 && cross(up[up.length - 2], up[up.length - 1], q) <= 0) up.pop(); up.push(q); }
  return lo.slice(0, -1).concat(up.slice(0, -1));
}
/** 두 볼록 다각형이 EPS보다 깊이 겹치는지 (맞닿음은 아님) */
export function overlaps(A, B) {
  for (const P of [A, B]) for (let i = 0; i < P.length; i++) {
    const a = P[i], b = P[(i + 1) % P.length], ax = [b[1] - a[1], a[0] - b[0]], L = Math.hypot(ax[0], ax[1]);
    if (L < 1e-12) continue;
    let a0 = Infinity, a1 = -Infinity, b0 = Infinity, b1 = -Infinity;
    for (const q of A) { const v = dot(q, ax) / L; a0 = Math.min(a0, v); a1 = Math.max(a1, v); }
    for (const q of B) { const v = dot(q, ax) / L; b0 = Math.min(b0, v); b1 = Math.max(b1, v); }
    if (Math.min(a1, b1) - Math.max(a0, b0) <= EPS) return false;
  }
  return true;
}
const yOverlap = (a, b) => Math.min(a[1], b[1]) - Math.max(a[0], b[0]) > EPS;
const obb = (c, yaw, w, d) => {
  const u = [Math.sin(yaw) * w / 2, -Math.cos(yaw) * w / 2], v = [Math.cos(yaw) * d / 2, Math.sin(yaw) * d / 2];
  return [[c[0] - u[0] - v[0], c[1] - u[1] - v[1]], [c[0] + u[0] - v[0], c[1] + u[1] - v[1]], [c[0] + u[0] + v[0], c[1] + u[1] + v[1]], [c[0] - u[0] + v[0], c[1] - u[1] + v[1]]];
};
const rectAlong = (wall, u0, u1, n0, n1) => { // 벽 start에서 u0~u1, 가운데 선 왼쪽으로 n0~n1 (m)
  const { d, left } = wallAxes(wall), s = wall.start, P = (u, n) => [s[0] + d[0] * u + left[0] * n, s[1] + d[1] * u + left[1] * n];
  return [P(u0, n0), P(u1, n0), P(u1, n1), P(u0, n1)];
};

// ---------- 장애물 ----------
const floorReaching = (o) => o.type === "door" || o.type === "opening" || Number(o.sill_m || 0) < BASEBOARD.h + 0.02;
/** 벽에서 바닥까지 내려오는 개구부를 뺀 구간들 (벽 몸통·걸레받이가 있는 곳) */
function runs(wall, openings) {
  const { L } = wallAxes(wall);
  const cuts = openings.filter((o) => o.wall_id === wall.wall_id && floorReaching(o))
    .map((o) => [Number(o.offset_m), Number(o.offset_m) + Number(o.width_m)]).sort((a, b) => a[0] - b[0]);
  const out = [];
  let cur = 0;
  for (const [a, b] of cuts) { if (a > cur + EPS) out.push([cur, Math.min(a, L)]); cur = Math.max(cur, b); }
  if (L > cur + EPS) out.push([cur, L]);
  return out;
}
/** 같은 줄(평행·가운데 선 1 cm 안·같은 두께)인 벽: 레일·포켓이 이어질 수 있는 벽면 */
export function collinear(F, w) {
  if (w.wall_id === F.wall.wall_id) return true;
  const a = wallAxes(w);
  if (Math.abs(a.d[0] * F.d[1] - a.d[1] * F.d[0]) > 0.01 || Math.abs(a.T - F.T) > 0.01) return false;
  const off = (p) => Math.abs(dot(sub(p, F.wall.start), wallAxes(F.wall).left));
  return off(w.start) < 0.01 && off(w.end) < 0.01;
}
const wallTop = (w) => Number(w.measured?.height_m ?? w.scanned?.height_m ?? 0) || null;

/** 이 문을 열 때 부딪힐 수 있는 것 (문 틀 좌표). scene = {placements, hidden, hiddenOpenings, flat, ceiling, doorShapes, labelOf} */
export function obstacles(F, room, scene = {}) {
  const out = [], hidden = new Set(scene.hidden || []), shut = new Set(scene.hiddenOpenings || []);
  const loc = (pts) => pts.map((p) => toLocal(F, p));
  const add = (id, kind, label, poly, y0, y1, local = false) => out.push({ id, kind, label, poly: local ? poly : loc(poly), y: [y0, y1] });
  const ops = (room.openings || []).filter((o) => !shut.has(o.opening_id));
  for (const w of room.walls || []) {
    if (hidden.has(w.wall_id)) continue;
    const { T } = wallAxes(w), own = w.wall_id === F.wall.wall_id;
    for (const [a, b] of runs(w, ops)) {
      add(`${w.wall_id}:${a.toFixed(3)}`, "wall", own ? "벽 (문 옆)" : "벽", rectAlong(w, a, b, -T / 2, T / 2), 0, ROOM_H);
      add(`${w.wall_id}:bb:${a.toFixed(3)}`, "baseboard", "걸레받이", rectAlong(w, a, b, -T / 2 - BASEBOARD.proj, T / 2 + BASEBOARD.proj), 0, BASEBOARD.h);
    }
  }
  for (const o of ops) {
    if (o.opening_id === F.opening.opening_id) continue;
    const w = (room.walls || []).find((x) => x.wall_id === o.wall_id);
    if (!w || hidden.has(w.wall_id)) continue;
    const { T } = wallAxes(w), u0 = Number(o.offset_m), u1 = u0 + Number(o.width_m), s0 = Number(o.sill_m || 0), s1 = s0 + Number(o.height_m);
    const cw = o.type === "opening" ? 0 : CASING.w;
    if (collinear(F, w)) {
      add(`${o.opening_id}:hole`, "hole", o.type === "window" ? "창 (벽 속)" : "다른 출입구 (벽 속)", rectAlong(w, u0, u1, -T / 2, T / 2), s0, s1);
      if (o.type === "window") add(`${o.opening_id}:casing`, "casing", "창틀", rectAlong(w, u0 - cw, u1 + cw, -T / 2 - CASING.proj, T / 2 + CASING.proj), s0 - cw, s1 + cw);
      else add(`${o.opening_id}:doorway`, "doorway", "다른 출입구 (문선 포함)", rectAlong(w, u0 - cw, u1 + cw, -T / 2 - 0.3, T / 2 + 0.3), 0, s1 + cw);
    } else if (o.type !== "opening") { // 다른 벽의 문선·창틀 (코너 근처에서 걸릴 수 있다)
      add(`${o.opening_id}:casing`, "casing", o.type === "window" ? "창틀" : "문선", rectAlong(w, u0 - cw, u1 + cw, -T / 2 - CASING.proj, T / 2 + CASING.proj), s0 - cw, s1 + cw);
    }
  }
  const flat = new Set([...FLAT_SKUS, ...(scene.flat || [])]);
  for (const x of scene.placements || []) {
    if (!x.size_m || flat.has(x.sku) || x.in_cab || hidden.has(x.placement_id)) continue;
    const b = placementBody(x);
    add(x.placement_id, "placement", scene.labelOf?.(x) || x.label || x.name || x.sku || "가구", obb(b.xz, b.yaw, b.w, b.d), b.y0, b.y1);
  }
  for (const o of room.objects || []) {
    if (hidden.has(o.object_id)) continue;
    const bb = o.bbox_m, p = o.position;
    add(o.object_id, "object", scene.labelOf?.(o) || `스캔 가구 (${o.category})`, obb([p[0], p[2]], Number(o.yaw_rad || 0) + Math.PI / 2, bb.w, bb.d),
      p[1] - bb.h / 2, p[1] + bb.h / 2);
  }
  for (const d of scene.doorShapes || []) for (const s of d.parts) add(`${d.id}:${s.name}`, "door", `다른 문 (${d.label})`, s.poly, s.y[0], s.y[1]);
  for (const b of room.beams || []) {
    if (hidden.has(b.beam_id)) continue;
    const length = Math.hypot(b.end[0]-b.start[0],b.end[1]-b.start[1]);
    if (length>EPS) add(b.beam_id,'beam','보',rectAlong(b,0,length,-b.thickness_m/2,b.thickness_m/2),b.bottom_m,b.top_m);
  }
  // 천장·보: 확인한 천장 데이터가 있으면 그걸, 없으면 문 단 벽의 높이(스캔값)만 본다
  const c = scene.ceiling, big = [[-50, -50], [50, -50], [50, 50], [-50, 50]];
  if (c?.height_m) add("ceiling", "ceiling", "천장", big, c.height_m, ROOM_H, true);
  else if (wallTop(F.wall)) add("ceiling", "ceiling", `천장 (벽 높이 스캔값 ${Math.round(wallTop(F.wall) * 1000)} mm 기준)`, big, wallTop(F.wall), ROOM_H, true);
  for (const z of c?.zones || []) {
    if (!z.polygon_m?.length || !(z.height_m > 0)) continue;
    if (z.kind === "beam") add(`ceil:${z.id}`, "beam", z.label || "보", z.polygon_m, z.height_m, ROOM_H);
    else if (z.kind === "ceiling") add(`ceil:${z.id}`, "ceiling", z.label || "단차 천장", z.polygon_m, z.height_m, ROOM_H);
  }
  return out;
}

/** 레일을 걸 수 있는 벽면 (문 틀 X 구간들). 같은 줄 벽을 잇는다. 벽 끝은 가운데 선 끝점 기준 (바깥 모서리는 조금 짧게 본다) */
export function mounts(F, room) {
  const ivs = (room.walls || []).filter((w) => collinear(F, w)).map((w) => [toLocal(F, w.start)[0], toLocal(F, w.end)[0]].sort((a, b) => a - b));
  ivs.sort((a, b) => a[0] - b[0]);
  const out = [];
  for (const iv of ivs) { const last = out[out.length - 1]; if (last && iv[0] <= last[1] + 0.02) last[1] = Math.max(last[1], iv[1]); else out.push([...iv]); }
  return out;
}

// ---------- 슬라이딩 ----------
/** 상자(parts, 문 틀 좌표)를 +X로 maxS까지 밀 때 처음 닿는 거리 */
export function sweepSlide(parts, obs, maxS) {
  let best = maxS, hit = null;
  for (const p of parts) for (const o of obs) {
    if (!yOverlap(p.y, o.y)) continue;
    const e = bandExtent(o.poly, p.z[0], p.z[1]);
    if (!e) continue;
    let s;
    if (e[0] < p.x[1] - EPS && e[1] > p.x[0] + EPS) s = 0;
    else if (e[0] >= p.x[1] - EPS) s = Math.max(0, e[0] - p.x[1]);
    else continue;
    if (s < best - 1e-9) { best = s; hit = { part: p.name, id: o.id, kind: o.kind, label: o.label }; }
  }
  return { limit: best, hit };
}
/** 통로에서 가장 넓게 빈 폭 (m). intervals = 통로를 가리는 부품의 X 구간 */
export function freeWidth(passage, intervals) {
  const iv = intervals.map(([a, b]) => [Math.max(a, passage[0]), Math.min(b, passage[1])]).filter(([a, b]) => b > a).sort((p, q) => p[0] - q[0]);
  let best = 0, cur = passage[0];
  for (const [a, b] of iv) { if (a > cur) best = Math.max(best, a - cur); cur = Math.max(cur, b); }
  return Math.max(best, passage[1] - cur);
}
const blocksPassage = (fit) => fit.moving.filter((p) => p.y[0] < fit.H - EPS);
const slideClear = (fit, s) => freeWidth(fit.passage, blocksPassage(fit).map((p) => [p.x[0] + s, p.x[1] + s]));

function wallSlide(F, fit, obs, room) {
  const r = fit.rail, parts = fit.moving.map((p) => ({ ...p }));
  parts.push({ name: "rail", x: [r.x0, fit.leafRight + r.ext], y: r.y, z: r.z }); // 레일은 문짝 앞끝 + ext까지 필요하다
  let { limit, hit } = sweepSlide(parts, obs, fit.travel);
  const iv = mounts(F, room).find(([a, b]) => a <= r.x0 + EPS && b >= fit.leafRight + r.ext - EPS);
  if (!iv) { limit = 0; hit = { part: "rail", id: "mount", kind: "wall_end", label: "레일을 걸 벽면 없음 (벽 끝)" }; }
  else if (iv[1] - (fit.leafRight + r.ext) < limit - 1e-9) {
    limit = Math.max(0, iv[1] - (fit.leafRight + r.ext));
    hit = { part: "rail", id: "mount", kind: "wall_end", label: "벽 끝 (레일을 더 걸 벽면 없음)" };
  }
  const warns = [];
  for (const o of obs) if (o.kind === "hole" && o.label.startsWith("창")) {
    const e = bandExtent(o.poly, -F.T, 0);
    if (e && e[1] > -fit.leafRight && e[0] < fit.leafRight + limit && yOverlap([0, fit.H + 0.1], o.y)) warns.push(`문짝이 창(${o.id.split(":")[0]}) 앞을 지나가요`);
  }
  return { limit, hit, warns, railLen: r.pre + fit.leafRight * 2 + limit + r.ext };
}

function pocketSlide(F, fit, obs, pocket) {
  const pk = fit.pocket;
  if (!confirmedPocket(pocket)) return { hold: true, limit: 0, hit: null, warns: [] };
  const lead = Math.max(...fit.moving.map((p) => p.x[1]));
  let limit = fit.travel, hit = null;
  const lim = (s, h) => { if (s < limit - 1e-9) { limit = Math.max(0, s); hit = h; } };
  const len = Number(pocket.length_mm) * MM, dep = Number(pocket.depth_mm) * MM;
  if (!(dep >= pk.slot - EPS)) lim(0, { part: "Leaf_Body", id: "pocket", kind: "pocket_depth", label: `포켓 안쪽 폭 ${Math.round(dep / MM)} mm가 문짝 길 ${Math.round(pk.slot / MM)} mm보다 좁음` });
  lim(pk.edge + len - lead, { part: "Leaf_Body", id: "pocket", kind: "pocket_len", label: `포켓 길이 ${Math.round(len / MM)} mm (확인한 값)` });
  const hostEnd = Math.max(toLocal(F, F.wall.start)[0], toLocal(F, F.wall.end)[0]);
  lim(hostEnd - lead, { part: "Leaf_Body", id: "wall_end", kind: "wall_end", label: "벽 끝 (포켓을 둘 벽 길이 모자람)" });
  const yl = [0, Math.max(...fit.moving.map((p) => p.y[1]))];
  for (const o of obs) {
    if (!["wall", "hole", "doorway"].includes(o.kind) || o.id.startsWith(`${F.wall.wall_id}:`) || !yOverlap(yl, o.y)) continue;
    const e = bandExtent(o.poly, -F.T + EPS, -EPS);
    if (e && e[1] > pk.edge + EPS) lim(Math.max(0, e[0] - lead), { part: "Leaf_Body", id: o.id, kind: o.kind, label: o.kind === "wall" ? "포켓 구간 안 벽 접합부" : `포켓 구간 안 ${o.label}` });
  }
  for (const p of fit.moving) { // 문짝 두께 밖으로 나온 손잡이는 포켓에 못 들어간다
    if (p.z[0] < pk.leafZ[0] - 0.0005 || p.z[1] > pk.leafZ[1] + 0.0005) lim(pk.entry - p.x[1], { part: p.name, id: "pocket_entry", kind: "pocket_entry", label: "포켓 입구 (손잡이가 문짝 밖으로 나와 있음)" });
  }
  return { limit, hit, warns: [] };
}

// ---------- 여닫이 ----------
/** 힌지 기준 상자를 a(rad)만큼 연 자세의 평면 다각형 (문 틀 좌표). three.js Leaf.rotation.y = -lambda·a */
export function swingPoly(fit, p, a) {
  const [hx, hz] = fit.hinge, t = fit.lambda * a, c = Math.cos(t), s = Math.sin(t);
  const pts = [];
  for (const x of p.x) for (const z of p.z) { const lx = x - hx, lz = z - hz; pts.push([hx + lx * c - lz * s, hz + lx * s + lz * c]); }
  return hull(pts);
}
function swingHit(fit, obs, a0, a1) {
  for (const p of fit.moving) {
    const A = swingPoly(fit, p, a0), H = a1 === a0 ? A : hull([...A, ...swingPoly(fit, p, a1)]);
    for (const o of obs) if (yOverlap(p.y, o.y) && overlaps(H, o.poly)) return { part: p.name, id: o.id, kind: o.kind, label: o.label };
  }
  return null;
}
/** 1° 간격으로 쓸어 보다 걸리면 그 칸을 반으로 나눠 0.0001°까지 좁힌다 */
export function sweepSwing(fit, obs, maxA = Math.PI, step = Math.PI / 180) {
  const h0 = swingHit(fit, obs, 0, 0);
  if (h0) return { limit: 0, hit: h0 };
  for (let a = 0; a < maxA - 1e-12;) {
    const b = Math.min(maxA, a + step);
    if (swingHit(fit, obs, a, b)) {
      let lo = a, hi = b;
      for (let k = 0; k < 24; k++) { const mid = (lo + hi) / 2; if (swingHit(fit, obs, lo, mid)) hi = mid; else lo = mid; }
      return { limit: lo, hit: swingHit(fit, obs, lo, hi) || swingHit(fit, obs, hi, hi) };
    }
    a = b;
  }
  return { limit: maxA, hit: null };
}
const swingClear = (fit, a) => freeWidth(fit.passage, blocksPassage(fit).map((p) => {
  const P = swingPoly(fit, p, a);
  return [Math.min(...P.map((q) => q[0])), Math.max(...P.map((q) => q[0]))];
}));

// ---------- 한 번에 ----------
const hash = (s) => { let h = 5381; for (let i = 0; i < s.length; i++) h = ((h << 5) + h + s.charCodeAt(i)) | 0; return (h >>> 0).toString(36); };
const r3 = (v) => Math.round(v * 1000);

/**
 * 문 하나를 그 개구부·설치 면·방향으로 달았을 때의 판정.
 * install = {install_id?, door_id, opening_id, face, operation, open_to | hinge, pocket?}
 * status: invalid(못 닮) · hold(포켓 미확인 — 설치 보류) · blocked(0에서 막힘) · partial(중간에서 멈춤) · full(모델링 끝까지)
 * limit·design·clear: 슬라이딩 mm, 여닫이 °(clear는 mm). 내림해서 한계를 넘지 않는다.
 */
export function evaluate(model, install, room, scene = {}) {
  const opening = (room.openings || []).find((o) => o.opening_id === install.opening_id);
  const base = { door_id: model.id, operation: install.operation, unit: install.operation === "swing" ? "deg" : "mm" };
  if (!opening) return { ...base, status: "invalid", reason: "개구부를 찾을 수 없어요" };
  if (opening.type !== "door" && opening.type !== "opening") return { ...base, status: "invalid", reason: "문은 문·트인 곳 자리에만 달 수 있어요 (창 자리는 안 돼요)" };
  const wall = (room.walls || []).find((w) => w.wall_id === opening.wall_id);
  if (!wall) return { ...base, status: "invalid", reason: "개구부가 걸린 벽을 찾을 수 없어요" };
  if (scene.hiddenOpenings?.includes(opening.opening_id) || scene.hidden?.includes(wall.wall_id)) return { ...base, status: "invalid", reason: "숨긴 벽·개구부의 문은 표시하지 않아요" };
  if (!install.operation) return { ...base, status: "invalid", reason: '작동 방식을 선택하고 확인 근거를 입력해 주세요' };
  if (!model.operations.includes(install.operation)) return { ...base, status: "invalid", reason: `이 모델은 ${OP_KO[install.operation] || install.operation}으로 만들지 않았어요` };
  const F = frameOf(wall, opening, install, model);
  const fit = fitDoor(model, opening, install.operation, F.T);
  if (!fit.fits) return { ...base, status: "invalid", reason: fit.reason, F, fit };
  const obs = obstacles(F, room, scene);
  const notes = [];
  if (!model.operation_confirmed?.[install.operation]) notes.push(`형식 확인 필요 — ${OP_KO[install.operation]}은 사용자가 고른 값이에요`);
  if (!scene.ceiling?.height_m) notes.push("천장·보 데이터 없음 — 레일·문짝 위쪽은 벽 높이(스캔값)로만 봤어요. 보·상부 마감은 현장 확인");
  else if (!scene.ceiling.confirmed) notes.push(`천장 ${scene.ceiling.source || '출처 미확인'} 값 · 높이와 보·상부 마감 현장 확인 필요`);
  let res;
  if (install.operation === "swing") res = { ...sweepSwing(fit, obs), design: Math.PI, warns: [] };
  else if (install.operation === "pocket") res = { ...pocketSlide(F, fit, obs, install.pocket), design: fit.travel };
  else res = { ...wallSlide(F, fit, obs, {...room,walls:(room.walls || []).filter(w=>!scene.hidden?.includes(w.wall_id))}), design: fit.travel };
  const deg = install.operation === "swing";
  const toU = (v) => (deg ? Math.floor(v * 180 / Math.PI * 10 + 1e-6) / 10 : Math.floor(v / MM + 1e-6));
  const out = { ...base, F, fit, obstacles: obs, notes, warns: res.warns || [], hit: res.hit,
    limit: toU(res.limit), design: toU(res.design), railLen: res.railLen ? Math.round(res.railLen / MM) : null };
  if (res.hold) return { ...out, status: "hold", limit: 0, reason: "포켓 공간 확인 필요 — 벽 속 빈 공간·길이·깊이·벽 내부 설비를 확인하기 전에는 설치하지 않아요" };
  if (!model.operation_confirmed?.[install.operation] && !String(install.operation_evidence || '').trim()) return {...out,status:'hold',limit:0,reason:'작동 방식 확인 근거를 입력해 주세요. 사진만으로 방식을 확정하지 않아요'};
  out.status = res.limit <= EPS ? "blocked" : res.limit >= res.design - 1e-6 ? "full" : "partial";
  out.clearAt = (v) => Math.floor((deg ? swingClear(fit, v * Math.PI / 180) : slideClear(fit, v * MM)) / MM + 1e-6);
  out.clear = out.clearAt(out.limit);
  out.basis = hash(JSON.stringify([model.id, install.operation, install.face, install.open_to || install.hinge, install.pocket || null,
    r3(fit.W), r3(fit.H), r3(F.T), obs.map((o) => [o.id, o.y.map(r3), o.poly.map((p) => p.map(r3))])]));
  return out;
}

/** 화면 문장: [현재 공간에서 가능한 범위] 한 줄 */
export function spaceText(res) {
  if (res.status === "invalid" || res.status === "hold") return res.reason;
  const who = res.hit ? partKo(res.hit.part) : "", by = res.hit ? `${who}${josa(who, "이")} ${res.hit.label}에` : "";
  if (res.status === "blocked") return `${by} 처음부터 걸려 열 수 없어요`;
  if (res.unit === "deg") {
    if (res.status === "full") return `180°까지 공간에 걸리는 것 없음 · 90°에서 통과 폭 ${res.clearAt(90)} mm — 제품 최대 각도는 미확인`;
    return `${by} ${res.limit}°에서 닿아요 → 최대 ${res.limit}° · 그때 통과 폭 ${res.clear} mm`;
  }
  if (res.status === "full") return `모델링 이동거리 ${res.design} mm 끝까지 열림 · 통과 폭 ${res.clear} mm`;
  return `${by} 걸려 ${res.limit} mm에서 멈춰요 (모델링 ${res.design} mm) · 통과 폭 ${res.clear} mm — 완전 개방 아님`;
}

/** three.js 값: 루트 자리·돌림·거울, Leaf 자리(state)와 회전. door3d.js가 쓴다 */
export function pose(res, state) {
  const { F, fit } = res;
  const leaf = [...fit.leafPos];
  let rotY = 0;
  if (fit.operation === "swing") rotY = -fit.lambda * (Number(state) || 0) * Math.PI / 180;
  else leaf[0] += (Number(state) || 0) * MM;
  return { root: { x: F.origin[0], y: F.sill, z: F.origin[1], yaw: F.yaw, mirror: F.mirror }, leaf, rotY, leafScale: fit.leafScale };
}

/** 저장된 다른 문들을 장애물로 쓰려고 평면 모양을 만든다 (그 문의 현재 열림 상태, 세계 좌표). obstacles(scene.doorShapes)로 넘긴다 */
export function doorShapes(installs, models, room, skipId) {
  const out = [];
  for (const it of installs || []) {
    if (it.install_id === skipId || it.status !== "installed") continue;
    const m = models.find((x) => x.id === it.door_id), op = (room.openings || []).find((o) => o.opening_id === it.opening_id);
    const w = op && (room.walls || []).find((x) => x.wall_id === op.wall_id);
    if (!m || !w || !['door','opening'].includes(op.type) || !m.operations.includes(it.operation)) continue;
    const F = frameOf(w, op, it, m), fit = fitDoor(m, op, it.operation, F.T), v = Number(it.state?.value || 0), parts = [];
    for (const p of fit.moving) {
      const poly = it.operation === "swing" ? swingPoly(fit, p, v * Math.PI / 180)
        : [[p.x[0] + v * MM, p.z[0]], [p.x[1] + v * MM, p.z[0]], [p.x[1] + v * MM, p.z[1]], [p.x[0] + v * MM, p.z[1]]];
      parts.push({ name: p.name, poly: poly.map((q) => toWorld(F, q)), y: p.y });
    }
    if (it.operation === "wall_slide") {
      const r = fit.rail, x1 = fit.leafRight + r.ext + Number(it.limit?.value || 0) * MM;
      parts.push({ name: "rail", poly: [[r.x0, r.z[0]], [x1, r.z[0]], [x1, r.z[1]], [r.x0, r.z[1]]].map((q) => toWorld(F, q)), y: r.y });
    }
    out.push({ id: it.install_id, label: m.name, parts });
  }
  return out;
}
