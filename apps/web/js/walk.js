// 1인칭 둘러보기 순수 로직: 눈높이, 걷는 방향, 벽·가구·제품 충돌 (three.js 없이 계산만)
// 좌표: 평면 (x, y) = 3D (x, z). 카메라 yaw 0 = -z를 본다 (three.js 기본), 왼쪽으로 돌면 yaw가 커진다.
import { roomOutline } from "./symbols.js";

export const EYE_H = 1.6;     // 눈높이 (m)
export const RADIUS = 0.25;   // 몸 반지름 (m): 어깨 폭 절반쯤
export const WALK = 1.4;      // 걷는 빠르기 (m/s)
export const RUN = 2.6;       // Shift
const MAX_STEP = RADIUS / 3;  // 한 번에 이보다 길게 움직이면 잘게 나눈다 (벽 뚫기 방지)

// 천장 높이. 스캔은 벽마다 높이를 따로 재서 몇 cm씩 다르다. 가장 높은 벽에 천장을 대면 낮은 벽 위로 틈이 보이니
// 천장까지 닿는 벽(가장 높은 벽에서 FULL_M 안) 중 가장 낮은 높이에 둔다. 허리벽·난간은 천장까지 안 닿는 벽이라 뺀다.
const FULL_M = 0.3;
/** 벽 윗면 높이들(m) → 천장 높이(m) */
export function ceilingHeight(tops) {
  if (!tops.length) return 2.4;
  const top = Math.max(...tops);
  return Math.min(...tops.filter((h) => h >= top - FULL_M));
}

/** 지금 집 벽 높이 (새 벽 기본 높이): 벽마다 잰 높이가 먼저, 없으면 스캔·도면 높이. 천장 규칙은 ceilingHeight와 같다 */
export const houseHeight = (walls) => ceilingHeight(walls.map((w) => w.measured?.height_m || w.scanned?.height_m).filter((h) => h > 0));

/** 회전 상자: 가운데 c, 반폭 hw·반깊이 hd, 폭 축 u = (cos a, sin a). glb.py 회전 규칙과 같다. */
const obb = (c, w, d, a) => ({ c, hw: w / 2, hd: d / 2, u: [Math.cos(a), Math.sin(a)] });

// 걸어서 지나갈 수 있는 구멍: 문, 문짝 없이 뚫린 곳, 바닥까지 내려온 유리문(베란다). 허리 높이 창은 못 넘는다
const PASS_SILL_M = 0.1, PASS_H_M = 1.8;
export const passable = (o) => o.type !== "window" || ((o.sill_m || 0) <= PASS_SILL_M && o.height_m >= PASS_H_M);
const PASS_SKUS = new Set(["decor:door", "decor:glassdoor"]); // 꾸미기로 단 문: 벽에 길을 낸다
const FLAT_M = 0.05, BUILT_WALL = "decor:wall";
const MOUNT_GAP_M = 0.35; // 단 문이 벽에서 이만큼 안에 있어야 그 벽의 문으로 본다 (wifi/scene.js와 같다)

/** 벽 하나를 구멍 [u0, u1] (start에서 잰 거리)을 뺀 토막들로 나눈다 */
function cutWall(a, b, t, holes) {
  const L = Math.hypot(b[0] - a[0], b[1] - a[1]) || 1e-9;
  const at = (u) => [a[0] + ((b[0] - a[0]) * u) / L, a[1] + ((b[1] - a[1]) * u) / L];
  const out = [];
  let u = 0;
  for (const [h0, h1] of holes.map(([x, y]) => [Math.max(0, x), Math.min(L, y)]).filter(([x, y]) => y > x).sort((p, q) => p[0] - q[0])) {
    if (h0 > u + 1e-6) out.push({ a: at(u), b: at(h0), t });
    u = Math.max(u, h1);
  }
  if (L > u + 1e-6) out.push({ a: at(u), b: at(L), t });
  return out;
}

/** 꾸미기로 단 문을 가장 가까운 나란한 벽의 구멍 [wall_id, u0, u1]으로 바꾼다. 붙일 벽이 없으면 null */
function mountedHole(p, walls) {
  const ang = (p.yaw_rad || 0) - Math.PI / 2, w = p.size_m[0];
  let best = null;
  for (const v of walls) {
    const dx = v.end[0] - v.start[0], dz = v.end[1] - v.start[1], L = Math.hypot(dx, dz) || 1;
    if (Math.abs((Math.cos(ang) * dx) / L + (Math.sin(ang) * dz) / L) < 0.9) continue;
    const rx = p.center_xz[0] - v.start[0], rz = p.center_xz[1] - v.start[1];
    const u = (rx * dx + rz * dz) / L, off = Math.abs((-rx * dz + rz * dx) / L);
    if (u < -0.1 || u > L + 0.1 || off > MOUNT_GAP_M) continue;
    if (!best || off < best.off) best = { id: v.wall_id, u, off };
  }
  return best && [best.id, best.u - w / 2, best.u + w / 2];
}

const REPLACE_MIN_M = 0.05; // 단 문이 원래 문·창과 벽 따라 이만큼은 겹쳐야 바꾼 것으로 본다 (room3d.js cutWalls와 같다)

const REPLACERS = new Set(["decor:door", "decor:glassdoor", "decor:window", "decor:wall", "decor:partition"]); // 벽 줄에 다는 것·세우는 벽

/** 원래 문·창 자리에 새로 단 문·창·세운 벽이 있으면 새로 놓은 것이 그 자리를 차지한다: 원래 문·창은 바뀐 것이다 (지예, 2026-12-09).
 *  같은 벽에서 벽 따라·높이로 둘 다 REPLACE_MIN_M 넘게 겹치면 바꾼 것. 원래 것은 구멍도 문짝·유리도 없다 (새 문은 제 구멍을 낸다).
 *  떼거나 되돌리면 다시 생긴다. 반환: 바뀐 opening_id들 (서버 recommender/pose.py replaced_openings와 같은 규칙) */
export function replacedOpenings(room, placements = [], hiddenWalls = []) {
  const noWall = new Set(hiddenWalls || []), walls = (room.walls || []).filter((w) => !noWall.has(w.wall_id)), out = new Set();
  for (const p of placements || []) {
    if (!REPLACERS.has(p.sku) || !p.size_m || !p.center_xz) continue;
    const h = mountedHole(p, walls), base = p.base_m || 0, top = base + p.size_m[1];
    if (!h) continue;
    for (const o of room.openings || []) {
      const lo = o.sill_m || 0, hi = lo + (o.height_m || 0);
      if (o.wall_id !== h[0] || Math.min(top, hi) - Math.max(base, lo) <= REPLACE_MIN_M) continue;
      if (Math.min(h[2], o.offset_m + o.width_m) - Math.max(h[1], o.offset_m) > REPLACE_MIN_M) out.add(o.opening_id);
    }
  }
  return out;
}

export const LEAF_T_M = 0.04; // 문짝 두께

/** 문짝 다는 법 하나 (평면도 plan.js 문 기호와 같은 규칙. 걸어 보기 충돌과 3D room3d.js가 같이 쓴다).
 *  o = { hinge, swing }, p1·p2 = 문 양 끝 (벽 start→end 순서, 평면 좌표), centre = 집 가운데.
 *  경첩 끝(hinge start·end·both)은 아는 대로, 모르면 문 시작 쪽. 열리는 쪽(swing: 벽 start→end를 따라 서서 left·right)은
 *  아는 대로, 모르면(스캔한 문, 도면에서 못 읽은 문) 집 가운데 쪽. 양개문(both)은 양 끝 경첩에 반 폭 두 짝.
 *  반환 { ends: ["start"] | ["end"] | ["start", "end"], n: 열리는 쪽 단위 벡터 } */
export function doorHang(o, p1, p2, centre) {
  const dx = p2[0] - p1[0], dy = p2[1] - p1[1], L = Math.hypot(dx, dy) || 1;
  let nx = -dy / L, ny = dx / L; // 벽 왼쪽
  const away = () => (p1[0] + nx - centre[0]) ** 2 + (p1[1] + ny - centre[1]) ** 2 > (p1[0] - centre[0]) ** 2 + (p1[1] - centre[1]) ** 2;
  if (o.swing ? o.swing === "right" : away()) { nx = -nx; ny = -ny; }
  return { ends: o.hinge === "both" ? ["start", "end"] : [o.hinge === "end" ? "end" : "start"], n: [nx + 0, ny + 0] };
}

/** 벽들의 가운데 (평면 좌표, 벽 끝점 테두리 상자의 가운데). 문이 모르면 이쪽으로 열린다 */
function wallsCentre(room) {
  const pts = (room.walls || []).flatMap((w) => [w.start, w.end]);
  const cx = (Math.min(...pts.map((p) => p[0])) + Math.max(...pts.map((p) => p[0]))) / 2;
  const cy = (Math.min(...pts.map((p) => p[1])) + Math.max(...pts.map((p) => p[1]))) / 2;
  return [cx, cy];
}

/** 문이 지금 달린 모양 { hinge, swing }. 정해 두지 않은 값은 화면이 그리는 기본값(doorHang)으로 채운다. 벽이 없으면 null */
export function hangOf(room, o) {
  const w = (room.walls || []).find((v) => v.wall_id === o.wall_id);
  if (!w) return null;
  const dx = w.end[0] - w.start[0], dy = w.end[1] - w.start[1], L = Math.hypot(dx, dy) || 1;
  const at = (m) => [w.start[0] + (dx * m) / L, w.start[1] + (dy * m) / L];
  const { n } = doorHang(o, at(o.offset_m), at(o.offset_m + o.width_m), wallsCentre(room));
  const left = n[0] * -dy + n[1] * dx > 0;
  return { hinge: o.hinge || "start", swing: left ? "left" : "right" };
}

/** 안팎 바꾸기(what = "swing")·경첩 바꾸기("hinge"). 양여닫이는 경첩이 양쪽이라 경첩 바꾸기가 그대로다 */
export function flipHang(h, what) {
  if (what === "swing") return { ...h, swing: h.swing === "left" ? "right" : "left" };
  return { ...h, hinge: h.hinge === "both" ? "both" : h.hinge === "end" ? "start" : "end" };
}

/** 미닫이문: 도면에 열리는 호 없이 문짝만 그린 문 (room.json operation). 문짝이 벽 줄 안에서 옆으로 비켜나 방으로 열리는 자리가 없다 */
export const isSliding = (o) => o?.operation === "sliding";
/** 미닫이 문짝 한 장이 비켜나는 길이: 바라는 만큼(want), 그러나 그쪽(side = 벽 "start"·"end")에 남은 벽(glb.py slide_room)까지만.
 *  옆 벽보다 더 가면 문짝이 벽 끝을 지나 옆 벽 밖으로 나온다. 옆 벽 길이를 모르는 예전 집은 바라는 만큼 */
export const slideReach = (o, side, want) => Math.min(want, o?.slide_room?.[side === "end" ? 1 : 0] ?? want);
export const SLIDE_LAP_M = 0.04, SLIDE_TRACK_M = 0.02; // 닫힌 두 장이 가운데에서 겹치는 길이, 벽 가운데 줄에서 레일까지

/** 닫힌 미닫이 문짝 두 장 (평면 좌표 선분 [[시작, 끝], [시작, 끝]]). 문 양 끝에서 가운데를 조금 넘어 서로 겹치고,
 *  벽 가운데 줄 양쪽 레일에 한 장씩 놓인다. 평면도(plan.js)가 그리고 3D(room3d.js)가 같은 겹침·레일로 단다 */
export function slidePanels(p1, p2) {
  const dx = p2[0] - p1[0], dy = p2[1] - p1[1], L = Math.hypot(dx, dy) || 1, ux = dx / L, uy = dy / L;
  const half = Math.min(L, (L + SLIDE_LAP_M) / 2), tx = -uy * SLIDE_TRACK_M, ty = ux * SLIDE_TRACK_M;
  return [
    [[p1[0] + tx, p1[1] + ty], [p1[0] + ux * half + tx, p1[1] + uy * half + ty]],
    [[p2[0] - ux * half - tx, p2[1] - uy * half - ty], [p2[0] - tx, p2[1] - ty]],
  ];
}

/** 방문 문짝이 열린 자리 (doorHang 규칙으로 90° 연 자리). 양개문은 반 폭 문짝 두 장. 미닫이문은 열린 문짝이 없다.
 *  반환: [{id, hinge, tip, width}] (평면 좌표). 3D에서 걸어 갈 때 문을 이 자리로 연다 */
export function doorLeaves(room, hiddenOpenings = [], hiddenWalls = []) {
  const shut = new Set(hiddenOpenings || []), noWall = new Set(hiddenWalls || []);
  const walls = Object.fromEntries((room.walls || []).filter((w) => !noWall.has(w.wall_id)).map((w) => [w.wall_id, w]));
  const [cx, cy] = wallsCentre(room);
  const out = [];
  for (const o of room.openings || []) {
    const w = walls[o.wall_id];
    if (!w || o.type !== "door" || shut.has(o.opening_id) || isSliding(o)) continue;
    const dx = w.end[0] - w.start[0], dy = w.end[1] - w.start[1], L = Math.hypot(dx, dy) || 1;
    const at = (m) => [w.start[0] + (dx * m) / L, w.start[1] + (dy * m) / L];
    const p1 = at(o.offset_m), p2 = at(o.offset_m + o.width_m);
    const { ends, n } = doorHang(o, p1, p2, [cx, cy]), r = o.width_m / ends.length;
    for (const e of ends) { const h = e === "end" ? p2 : p1; out.push({ id: o.opening_id, hinge: h, tip: [h[0] + n[0] * r, h[1] + n[1] * r], width: r }); }
  }
  return out;
}

/** room.json + 놓은 제품 + 치운 가구 id → 충돌용 세계.
 *  ss(scene_state)를 주면 없앤 벽(hidden_walls)·없앤 문(hidden_openings)·옮긴 스캔 가구(object_poses)도 반영한다.
 *  문·뚫린 곳 자리는 벽을 잘라 길을 낸다 (방에서 방으로 걸어간다) */
export function buildWorld(room, placements = [], hidden = [], ss = {}) {
  const gone = new Set(hidden || []), noWall = new Set(ss.hidden_walls || []), shut = new Set(ss.hidden_openings || []);
  const poses = ss.object_poses || {};
  const standing = (room.walls || []).filter((w) => !noWall.has(w.wall_id));
  // 세운 벽(decor:wall)도 벽으로 본다: 거기에 단 문으로도 지나다닌다
  const built = (placements || []).filter((p) => p.sku === BUILT_WALL && p.size_m && p.center_xz).map((p) => {
    const a = (p.yaw_rad || 0) - Math.PI / 2, hx = (Math.cos(a) * p.size_m[0]) / 2, hz = (Math.sin(a) * p.size_m[0]) / 2;
    return { wall_id: p.placement_id, start: [p.center_xz[0] - hx, p.center_xz[1] - hz], end: [p.center_xz[0] + hx, p.center_xz[1] + hz], thickness_m: p.size_m[2] };
  });
  const allWalls = [...standing, ...built];
  const holes = new Map(allWalls.map((w) => [w.wall_id, []]));
  const swapped = replacedOpenings(room, placements, ss.hidden_walls); // 새로 단 문·창·벽으로 바뀐 원래 문: 구멍도 문짝도 없다
  for (const o of room.openings || []) {
    if (!o.wall_id || shut.has(o.opening_id) || swapped.has(o.opening_id) || !passable(o) || !holes.has(o.wall_id)) continue;
    holes.get(o.wall_id).push([o.offset_m, o.offset_m + o.width_m]);
  }
  const boxes = [];
  for (const p of placements || []) {
    if (!p.size_m || !p.center_xz) continue;
    if (PASS_SKUS.has(p.sku)) {
      const h = mountedHole(p, allWalls);
      if (h) { holes.get(h[0]).push([h[1], h[2]]); continue; } // 문짝은 열려 있는 셈: 상자로 막지 않는다
    }
    // 제품 yaw는 벽 안쪽 법선 방향 → 상자 회전은 yaw - 90° (glb.py와 같음)
    if (p.size_m[1] < FLAT_M || p.sku === BUILT_WALL) continue; // 러그처럼 납작한 것은 밟고 지나간다. 세운 벽은 아래에서 벽으로 넣는다
    boxes.push({ id: p.placement_id, h: p.size_m[1], ...obb(p.center_xz, p.size_m[0], p.size_m[2], (p.yaw_rad || 0) - Math.PI / 2) });
  }
  for (const o of room.objects || []) {
    if (gone.has(o.object_id)) continue;
    const q = poses[o.object_id];
    const c = q?.center_xz || [o.position[0], o.position[2]], yaw = q ? q.yaw_rad || 0 : o.yaw_rad || 0;
    boxes.push({ id: o.object_id, h: o.bbox_m.h, ...obb(c, o.bbox_m.w, o.bbox_m.d, yaw) });
  }
  const walls = allWalls.flatMap((w) => cutWall(w.start, w.end, w.thickness_m || 0.1, holes.get(w.wall_id)));
  // 연 문짝은 얇은 벽처럼 부딪히고(문 뒤로는 못 지나간다), 닫힌 문짝은 문 자리를 막는다. 어느 쪽이 켜질지는 setDoors가 정한다.
  // setDoors 전에는 다 열린 셈: 길 찾기·들를 곳은 문을 열고 지나가는 길로 본다
  for (const d of doorLeaves(room, [...(ss.hidden_openings || []), ...swapped], ss.hidden_walls)) walls.push({ a: d.hinge, b: d.tip, t: LEAF_T_M, leaf: d.id });
  const byId = new Map(standing.map((w) => [w.wall_id, w]));
  for (const o of room.openings || []) {
    const w = byId.get(o.wall_id);
    if (!w || o.type !== "door" || shut.has(o.opening_id) || swapped.has(o.opening_id)) continue;
    const dx = w.end[0] - w.start[0], dy = w.end[1] - w.start[1], L = Math.hypot(dx, dy) || 1;
    const at = (m) => [w.start[0] + (dx * m) / L, w.start[1] + (dy * m) / L];
    walls.push({ a: at(o.offset_m), b: at(o.offset_m + o.width_m), t: LEAF_T_M, shut: o.opening_id, off: true });
  }
  const xs = standing.flatMap((w) => [w.start[0], w.end[0]]), ys = standing.flatMap((w) => [w.start[1], w.end[1]]);
  const bounds = xs.length ? [Math.min(...xs), Math.min(...ys), Math.max(...xs), Math.max(...ys)] : [-5, -5, 5, 5];
  // 방이 여러 개여도 바깥벽을 한 바퀴 돈 외곽으로 집 밖에 나가지 않게 한다 (평면도·와이파이와 같은 규칙)
  // 스캔 바닥이 깔린 곳도 집 안이다: 벽을 다 못 찍어 테두리가 닫히지 않은 방(트인 통로 너머 거실)도 걸어 들어간다
  const floors = (room.floors?.length ? room.floors : room.floor ? [room.floor] : []).filter((r) => r?.length >= 3);
  return { walls, boxes, bounds, poly: roomOutline(standing), floors };
}

/** 걸어 보기에서 연 문(opening_id 모음)만 열고 나머지 문은 닫는다: 닫힌 문은 문 자리를 막고, 연 문은 문짝이 열린 자리에서 부딪힌다 */
export function setDoors(world, open) {
  for (const w of world.walls) {
    if (w.leaf) w.off = !open.has(w.leaf);
    else if (w.shut) w.off = open.has(w.shut);
  }
  return world;
}

function insidePoly([x, y], poly) {
  let c = false;
  for (let i = 0, j = poly.length - 1; i < poly.length; j = i++) {
    const [x1, y1] = poly[i], [x2, y2] = poly[j];
    if ((y1 > y) !== (y2 > y) && x < ((x2 - x1) * (y - y1)) / (y2 - y1) + x1) c = !c;
  }
  return c;
}

/** 벽(a → b, 두께 t)은 상자다: 옆면은 중심선에서 t/2, 끝은 a·b에서 끝난다 (문틀 면. 끝을 둥글게 치면 두꺼운 벽일수록 문이 좁아진다).
 *  점에서 벽 상자까지: [끝을 지나친 거리(벽 줄 방향, 부호 있음), 옆면까지 거리(벽 안이면 0), 중심선에서 옆으로(부호 있음), 벽 방향] */
const wallGap = ([px, py], w) => {
  const dx = w.b[0] - w.a[0], dy = w.b[1] - w.a[1], L = Math.hypot(dx, dy) || 1e-9, ux = dx / L, uy = dy / L;
  const u = (px - w.a[0]) * ux + (py - w.a[1]) * uy, v = -(px - w.a[0]) * uy + (py - w.a[1]) * ux;
  return [u < 0 ? u : Math.max(0, u - L), Math.max(0, Math.abs(v) - w.t / 2), v, [ux, uy]];
};

/** 상자 가장자리까지 거리 (안이면 0) */
const boxDist = ([px, py], b) => {
  const rx = px - b.c[0], ry = py - b.c[1];
  const lu = rx * b.u[0] + ry * b.u[1], lv = -rx * b.u[1] + ry * b.u[0];
  const ex = Math.max(0, Math.abs(lu) - b.hw), ey = Math.max(0, Math.abs(lv) - b.hd);
  return Math.hypot(ex, ey);
};

/** 그 자리에 서 있을 수 없으면 true: 벽·가구·제품과 몸 반지름 안, 또는 방 밖.
 *  minH를 주면 그보다 낮은 가구·제품은 없는 셈 친다 (시야를 가리는지 볼 때) */
export function isBlocked(p, world, r = RADIUS, minH = 0) {
  const [x0, y0, x1, y1] = world.bounds;
  if (p[0] < x0 || p[0] > x1 || p[1] < y0 || p[1] > y1) return true;
  if (world.poly && !insidePoly(p, world.poly) && !(world.floors || []).some((r) => insidePoly(p, r))) return true;
  for (const w of world.walls) { if (w.off) continue; const [past, side] = wallGap(p, w); if (Math.hypot(past, side) < r) return true; }
  for (const b of world.boxes) if ((b.h ?? Infinity) >= minH && boxDist(p, b) < r) return true;
  return false;
}

/** 보는 방향 yaw와 누른 키 {f, b, l, r} → 이번 프레임 이동 [dx, dz] (대각선도 같은 빠르기) */
export function moveVector(yaw, keys, speed, dt) {
  const fwd = (keys.f ? 1 : 0) - (keys.b ? 1 : 0), side = (keys.r ? 1 : 0) - (keys.l ? 1 : 0);
  if (!fwd && !side) return [0, 0];
  const f = [-Math.sin(yaw), -Math.cos(yaw)], s = [Math.cos(yaw), -Math.sin(yaw)];
  let x = f[0] * fwd + s[0] * side, z = f[1] * fwd + s[1] * side;
  const n = Math.hypot(x, z);
  x = (x / n) * speed * dt;
  z = (z / n) * speed * dt;
  return [x + 0, z + 0]; // -0 → 0
}

/** 벽·가구에 파고든 만큼 밖으로 밀어낸 자리. 빠져나올 수 없으면 null */
function pushOut(p, world) {
  let [x, y] = p;
  for (let k = 0; k < 4; k++) {
    let moved = false;
    for (const w of world.walls) {
      if (w.off) continue;
      const [past, side, v, [ux, uy]] = wallGap([x, y], w), sv = Math.sign(v);
      let nx, ny, dist, need;
      if (past) { // 벽 끝(문틀) 너머: 끝 면·모서리에서 몸 반지름
        nx = past * ux - sv * side * uy; ny = past * uy + sv * side * ux; dist = Math.hypot(past, side); need = RADIUS;
      } else { // 벽 옆: 중심선에서 두께 반 + 몸 반지름
        nx = -v * uy; ny = v * ux; dist = Math.abs(v); need = w.t / 2 + RADIUS;
      }
      if (dist >= need) continue;
      if (dist < 1e-6) return null;
      x += (nx / dist) * (need - dist + 1e-4); y += (ny / dist) * (need - dist + 1e-4); moved = true;
    }
    for (const b of world.boxes) {
      const rx = x - b.c[0], ry = y - b.c[1];
      const lu = rx * b.u[0] + ry * b.u[1], lv = -rx * b.u[1] + ry * b.u[0];
      const ex = Math.max(0, Math.abs(lu) - b.hw), ey = Math.max(0, Math.abs(lv) - b.hd), dist = Math.hypot(ex, ey);
      if (dist >= RADIUS) continue;
      if (dist < 1e-6) return null; // 상자 안
      const k2 = (RADIUS - dist + 1e-4) / dist, pu = Math.sign(lu) * ex * k2, pv = Math.sign(lv) * ey * k2;
      x += pu * b.u[0] - pv * b.u[1]; y += pu * b.u[1] + pv * b.u[0]; moved = true;
    }
    if (!moved) break;
  }
  return isBlocked([x, y], world) ? null : [x, y];
}

/** p에 서 있을 수 있으면 그대로, 막혔으면(닫은 문이 몸에 걸림 등) 가장 가까이 비켜 선 자리. 비킬 수 없으면 null */
export const freeSpot = (p, world) => (isBlocked(p, world) ? pushOut(p, world) : p);

/** p에서 d만큼 걷는다. 벽·가구에 닿으면 멈춰 서지 않고 그 면을 따라 미끄러진다 (비스듬한 벽, 문틀 모서리도). 길면 잘게 나눈다. */
export function step(p, d, world) {
  const n = Math.max(1, Math.ceil(Math.hypot(d[0], d[1]) / MAX_STEP));
  let [x, z] = p;
  const sx = d[0] / n, sz = d[1] / n;
  for (let i = 0; i < n; i++) {
    const to = [x + sx, z + sz];
    const q = isBlocked(to, world) ? pushOut(to, world) : to;
    if (q && Math.hypot(q[0] - x, q[1] - z) <= MAX_STEP * 1.5) { [x, z] = q; continue; }
    if (sx && !isBlocked([x + sx, z], world)) x += sx;
    else if (sz && !isBlocked([x, z + sz], world)) z += sz;
    else break; // 막다른 곳
  }
  return [x, z];
}

const ACCEL_TAU = 0.11, BRAKE_TAU = 0.07, STILL = 0.02; // 빨라지고 서는 데 걸리는 시간(초), 이보다 느리면 선 것으로

/** 걷는 빠르기 [vx, vz]를 원하는 빠르기 쪽으로 부드럽게. 화면이 느려도(dt가 커도) 같은 시간에 같은 만큼 변한다 */
export function easeVel(v, want, dt) {
  const stopping = !want[0] && !want[1];
  const k = 1 - Math.exp(-dt / (stopping ? BRAKE_TAU : ACCEL_TAU));
  const x = v[0] + (want[0] - v[0]) * k, z = v[1] + (want[1] - v[1]) * k;
  if (stopping && Math.hypot(x, z) < STILL) return [0, 0];
  return [x, z];
}

const ROOMY = [0.8, 0.5, RADIUS]; // 처음 설 때 둘레에 두고 싶은 빈 거리 (m): 넓은 곳부터 찾고, 없으면 좁혀 간다
const SPAWN_GRID = 0.2;

/** 처음 서는 자리: 둘레가 트인 곳 가운데 방 가운데에서 가장 가까운 곳 (가구·제품 코앞에 서지 않는다) */
export function spawnPoint(world) {
  const [x0, y0, x1, y1] = world.bounds;
  const c = [(x0 + x1) / 2, (y0 + y1) / 2];
  for (const r of ROOMY) {
    if (!isBlocked(c, world, r)) return c;
    let best = null, bd = Infinity;
    for (let x = x0 + SPAWN_GRID; x < x1; x += SPAWN_GRID) {
      for (let y = y0 + SPAWN_GRID; y < y1; y += SPAWN_GRID) {
        if (isBlocked([x, y], world, r)) continue;
        const d = Math.hypot(x - c[0], y - c[1]);
        if (d < bd) { bd = d; best = [x, y]; }
      }
    }
    if (best) return best;
  }
  return c;
}

/** 화면에 보이는 것보다 얼마나 천천히 돌지. 1이면 화면 높이만큼 끌 때 세로 시야각만큼 돈다. */
export const LOOK_RATIO = 0.4;
/** 둘러보기에서 화면을 끌 때 1픽셀에 도는 각도(rad). 화면 크기에 맞춰 정해서 큰 화면에서도 휙 돌지 않는다. */
export const lookRadPerPx = (fovDeg, heightPx) => (LOOK_RATIO * fovDeg * Math.PI) / 180 / Math.max(1, heightPx);

/** 화면을 누르고 뗀 사이 이만큼(px) 안에서만 움직였으면 끌기가 아니라 누르기로 본다 */
export const CLICK_PX = 5;
export const isClick = (down, up) => !!down && !!up && Math.hypot(up.x - down.x, up.y - down.y) <= CLICK_PX;
/** 마우스로 누른 것만 다시 고정한다. 터치 노트북에서 손가락으로 톡 눌러 고정되면 Esc 없이는 못 푼다 */
export const clickLocks = (down, up, pointerType) => pointerType === "mouse" && isClick(down, up);

/** 걸어 보기 위쪽 안내 글 (짧게). locked = 마우스가 화면에 고정돼 움직이는 대로 둘러보는 중 */
export function walkHint({ touch = false, locked = false } = {}) {
  if (touch) return "화면을 끌어서 둘러봐요 · 문·가전을 누르면 열려요";
  return locked ? "<b>W A S D</b> 걷기 · <b>클릭</b> 문·가전 열고 닫기 · <b>Esc</b> 마우스 풀기" : "<b>화면 누르기</b> 마우스로 둘러보기 · <b>W A S D</b> 걷기 · 문·가전을 누르면 열려요";
}
