// 맞춤장 정면도 (지예 12-17): 고른 장이 등을 댄 벽을 정면에서 본 그림. 창·문 '위치 조정'처럼 사이드바에 그린다.
// 가로(벽 왼쪽 끝에서 mm)는 장을 끌어서, 높이(바닥에서 mm)는 거는 장만 바꾼다. 붙이기 탭의 장 단추를 끌어 놓으면 그 자리에 새 장.
// 왼쪽·오른쪽은 방 안에서 그 벽을 바라본 쪽이다 (wallrun.js wallAxes, 벽면 세트 정면도와 같은 기준).
import { wallAxes } from "./wallrun.js";
import { wallChains } from "./wallspan.js";
import { esc } from "./core.js";
import { rowBase } from "./wallmount.js";

const NEAR_M = 0.25; // 등이 벽 면에서 이만큼 안이면 그 벽에 붙은 것으로 본다
const FACING = 0.9; // 장 정면과 벽 면 방향의 cos: 벽에 꽂힌 짧은 토막 벽(수직)은 등을 댄 벽이 아니다
export const SNAP_MM = 30; // 끌다가 옆 장 끝에 이만큼 가까우면 딱 붙인다

const back = (x) => {
  const d = (x.size_m?.[2] || 0) / 2;
  return [x.center_xz[0] - Math.cos(x.yaw_rad) * d, x.center_xz[1] - Math.sin(x.yaw_rad) * d];
};
const heightOf = (w) => w.measured?.height_m || w.scanned?.height_m || 0;

// 벽 면들을 한 줄씩 묶는다 (지예 12-18). 도면 T자 이음·고친 벽·두께가 다른 벽으로 조각나 있어도
// 방 쪽 면이 한 줄로 이어지면 한 벽이다. 면은 벽 양쪽에 하나씩, 같은 쪽을 보는 면끼리만 잇는다(wallspan.js 허용 오차 그대로)
const TILT = [Math.cos(0.3), Math.sin(0.3)]; // 면 방향을 두 무리로 나누는 기준 (흔한 벽 방향과 안 겹치게 비스듬히)
function faceLines(room, hidden) {
  const groups = [[], []], src = {};
  for (const w of room.walls || []) {
    if (hidden.includes(w.wall_id)) continue;
    const dx = w.end[0] - w.start[0], dz = w.end[1] - w.start[1], L = Math.hypot(dx, dz);
    if (!L) continue;
    const t = (w.thickness_m || 0.1) / 2;
    for (const k of [1, -1]) {
      const n = [-dz / L * k, dx / L * k], id = `${w.wall_id}|${k}`;
      src[id] = { w, n };
      groups[n[0] * TILT[0] + n[1] * TILT[1] > 0 ? 0 : 1].push({ wall_id: id, thickness_m: 0.1,
        start: [w.start[0] + n[0] * t, w.start[1] + n[1] * t], end: [w.end[0] + n[0] * t, w.end[1] + n[1] * t] });
    }
  }
  return groups.flatMap((g) => wallChains(g)).map((c) => {
    const { n } = src[c.wall_id], walls = c.wall_ids.map((id) => src[id].w);
    const mid = [(c.start[0] + c.end[0]) / 2, (c.start[1] + c.end[1]) / 2];
    return { ...c, n, walls, ax: wallAxes(c, [mid[0] + n[0], mid[1] + n[1]]) }; // 면 방향 쪽에서 본 축
  });
}

// 장이 등을 댄 면 줄: 장 정면과 같은 쪽을 보고, 등이 면 앞 NEAR_M 안, 가로로 면 안(±0.2 m)
function backFace(lines, x) {
  if (!x?.size_m) return null;
  const f = [Math.cos(x.yaw_rad), Math.sin(x.yaw_rad)], p = back(x);
  let best = null;
  for (const c of lines) {
    if (c.n[0] * f[0] + c.n[1] * f[1] < FACING) continue;
    const s = c.ax.sOf(p) / 1000, d = (p[0] - c.start[0]) * c.n[0] + (p[1] - c.start[1]) * c.n[1];
    if (s < -0.2 || s > c.ax.L + 0.2 || d < -0.05 || d > NEAR_M) continue;
    if (!best || Math.abs(d) < best.d) best = { c, d: Math.abs(d) };
  }
  return best?.c || null;
}

/** 장이 등을 댄 벽 {w, ax, H(mm), ids}. 한 줄로 이어진 벽 조각은 한 벽. 벽에서 떨어진 장(아일랜드 등)은 null.
 * w는 그 면을 따라 그은 선(두께 0)이라 장 등은 ax.v 쪽으로 바로 붙는다. hidden: 숨긴 벽 id */
export function elevWall(room, x, hidden = []) {
  const lines = faceLines(room, hidden), c = backFace(lines, x);
  if (!c) return null;
  const p = back(x), gap = (w) => { // 등 가운데에서 그 조각 선분까지 거리: 장이 실제로 기댄 조각
    const dx = w.end[0] - w.start[0], dz = w.end[1] - w.start[1], t = Math.max(0, Math.min(1, ((p[0] - w.start[0]) * dx + (p[1] - w.start[1]) * dz) / (dx * dx + dz * dz || 1)));
    return Math.hypot(p[0] - w.start[0] - dx * t, p[1] - w.start[1] - dz * t);
  };
  const own = c.walls.reduce((a, w) => (gap(w) < gap(a) ? w : a));
  const H = Math.round((Math.max(...c.walls.map(heightOf)) || 2.4) * 1000);
  return { w: { wall_id: own.wall_id, start: c.start, end: c.end, thickness_m: 0 }, ax: c.ax, H, ids: c.walls.map((w) => w.wall_id), key: c.wall_id, lines };
}

/** 그 벽에 등을 댄 배치들 (mm, 왼쪽 끝 s0·오른쪽 끝 s1·밑 y0·위 y1) */
export function elevItems(room, pls, wall) {
  const out = [];
  for (const x of pls) {
    if (!x.size_m || x.in_cab || x.sku === "decor:rug") continue;
    if (backFace(wall.lines, x)?.wall_id !== wall.key) continue;
    const s = wall.ax.sOf(x.center_xz), half = x.size_m[0] * 500, y0 = Math.round((x.base_m || 0) * 1000);
    out.push({ id: x.placement_id, s0: Math.round(s - half), s1: Math.round(s + half), y0, y1: y0 + Math.round(x.size_m[1] * 1000), cab: x.cab || null });
  }
  return out;
}

/** 그 벽(이어진 조각 전부)의 창·문 (mm). offset_m은 제 벽 시작점에서 재니 세계 좌표로 바꿔 이 면 기준으로 잰다 */
export function elevOpenings(room, wall, hidden = []) {
  const by = Object.fromEntries((room.walls || []).map((w) => [w.wall_id, w]));
  return (room.openings || []).filter((o) => wall.ids.includes(o.wall_id) && !hidden.includes(o.opening_id)).map((o) => {
    const w = by[o.wall_id], L = Math.hypot(w.end[0] - w.start[0], w.end[1] - w.start[1]) || 1e-9;
    const at = (t) => wall.ax.sOf([w.start[0] + (w.end[0] - w.start[0]) * t / L, w.start[1] + (w.end[1] - w.start[1]) * t / L]);
    const [s0, s1] = [at(o.offset_m), at(o.offset_m + o.width_m)].sort((a, b) => a - b), y0 = (o.sill_m || 0) * 1000;
    return { type: o.type, s0: Math.round(s0), s1: Math.round(s1), y0: Math.round(y0), y1: Math.round(y0 + o.height_m * 1000) };
  });
}

/** 끈 만큼(ds mm) 옮긴 왼쪽 끝. 벽 안에서, 옆 장 끝에 SNAP_MM 안이면 딱 붙인다. moving: 같이 움직이는 것들(세트) */
export function slideTo(moving, others, ds, L) {
  const lo = Math.min(...moving.map((m) => m.s0)), hi = Math.max(...moving.map((m) => m.s1));
  const d = Math.min(Math.max(Math.round(ds), -lo), L - hi);
  let snap = null;
  for (const o of others) for (const k of [o.s1 - lo, o.s0 - hi]) {
    if (Math.abs(k - d) <= SNAP_MM && lo + k >= 0 && hi + k <= L && (snap === null || Math.abs(k - d) < Math.abs(snap - d))) snap = k;
  }
  return snap ?? d;
}

/** 끌어 놓은 새 장의 왼쪽 끝. s: 놓은 가운데, w·h: 장 폭·높이, y0: 밑면.
 * 같은 높이 구간의 장과 겹치면 가까운 쪽 끝에 붙이고, snap(기본 SNAP_MM) 안 틈은 붙인다. 벽 밖으로는 안 나간다 */
export function dropAt(items, s, w, y0, h, L, snap = SNAP_MM) {
  const clamp = (v) => Math.min(Math.max(Math.round(v), 0), Math.max(0, L - w));
  const s0 = clamp(s - w / 2), same = items.filter((m) => m.y0 < y0 + h && m.y1 > y0);
  const free = (v) => same.every((m) => v >= m.s1 - 1 || v + w <= m.s0 + 1);
  const end = same.flatMap((m) => [Math.round(m.s1), Math.round(m.s0 - w)]).filter((v) => v === clamp(v) && free(v)).sort((a, b) => Math.abs(a - s0) - Math.abs(b - s0))[0];
  return end != null && (!free(s0) || Math.abs(end - s0) <= snap) ? end : s0;
}

/** 거는 장 밑면 높이: 바닥과 벽 높이 안, 10 mm 단위 */
export const liftTo = (y0, h, dy, H) => Math.min(Math.max(Math.round((y0 + dy) / 10) * 10, 0), Math.max(0, H - h));

/** 끌어 올린 거는 장의 밑면: 옆 장 위·아래 끝이 reach 안이면 거기에 딱 맞춘다 (지예 12-19, 3D와 같은 wallmount.js rowBase).
 * others: 그 벽의 장 [{y0, y1, hung}] (키큰장은 위 끝만). own=false면 새 장이라 제 높이에 붙지 않는다 → {y0, y: 맞은 선 높이 또는 null} */
export function liftSnap(y0, h, dy, H, others, { hang = null, reach = SNAP_MM, own = true } = {}) {
  const r = rowBase((y0 + dy) / 1000, h / 1000, others.map((q) => ({ y0: q.y0 / 1000, y1: q.y1 / 1000, hung: q.hung })),
    { hang: hang == null ? null : hang / 1000, own: own ? y0 / 1000 : null, ceiling: H / 1000, reach: reach / 1000 });
  return { y0: Math.round(r.base * 1000), y: r.y == null ? null : Math.round(r.y * 1000) };
}

/** focus: 보여 줄 구간 [a, b] mm (긴 벽은 세트 둘레만 크게). 없으면 벽 전체 */
export function elevSvg({ wall, items, ops, sel, set = [], labels = {}, focus = null }) {
  const L = Math.round(wall.ax.L * 1000), H = wall.H, pad = 120;
  const [a, b] = focus ? [Math.max(0, focus[0]), Math.min(L, focus[1])] : [0, L], fs = Math.round(Math.max(80, (b - a) / 30));
  const op = ops.map((o) => `<g class="${o.type === "window" ? "el-win" : "el-door"}"><rect x="${o.s0}" y="${-o.y1}" width="${o.s1 - o.s0}" height="${o.y1 - o.y0}"/></g>`).join("");
  const box = items.map((m) => {
    const w = m.s1 - m.s0, h = m.y1 - m.y0, name = labels[m.id] || "";
    const cls = m.cab ? `el-mod${m.id === sel ? " on" : set.includes(m.id) ? " pend" : ""}` : "el-other";
    const txt = name && w > name.length * fs * 0.95 ? `<text x="${m.s0 + w / 2}" y="${-m.y0 - h / 2}">${esc(name)}</text>` : "";
    return `<g class="${cls}" data-eid="${esc(m.id)}"${m.cab ? ` tabindex="0" role="button" aria-label="${esc(name || "장")}"` : ""}><rect class="el-body" x="${m.s0}" y="${-m.y1}" width="${w}" height="${h}" rx="6"/>${txt}</g>`;
  }).join("");
  return `<svg class="el-svg cab-elev-svg" viewBox="${a - pad} ${-H - pad} ${b - a + 2 * pad} ${H + 2 * pad}" preserveAspectRatio="xMidYMid meet" aria-label="벽 정면도" style="font-size:${fs}px" data-l="${L}" data-h="${H}">
    <rect class="el-wall" x="0" y="${-H}" width="${L}" height="${H}"/>${op}${box}<path class="el-floor" d="M${-pad} 0H${L + pad}"/></svg>`;
}
