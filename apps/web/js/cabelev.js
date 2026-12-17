// 맞춤장 정면도 (지예 12-17): 고른 장이 등을 댄 벽을 정면에서 본 그림. 창·문 '위치 조정'처럼 사이드바에 그린다.
// 가로(벽 왼쪽 끝에서 mm)는 장을 끌어서, 높이(바닥에서 mm)는 거는 장만 바꾼다. 붙이기 탭의 장 단추를 끌어 놓으면 그 자리에 새 장.
// 왼쪽·오른쪽은 방 안에서 그 벽을 바라본 쪽이다 (wallrun.js wallAxes, 벽면 세트 정면도와 같은 기준).
import { nearestWall } from "./wallrun.js";
import { esc } from "./core.js";

const NEAR_M = 0.25; // 등이 벽에서 이만큼 안이면 그 벽에 붙은 것으로 본다
export const SNAP_MM = 30; // 끌다가 옆 장 끝에 이만큼 가까우면 딱 붙인다

const back = (x) => {
  const d = (x.size_m?.[2] || 0) / 2;
  return [x.center_xz[0] - Math.cos(x.yaw_rad) * d, x.center_xz[1] - Math.sin(x.yaw_rad) * d];
};

/** 장이 등을 댄 벽 {w, ax, H(mm)}. 벽에서 떨어진 장(아일랜드 등)은 null */
export function elevWall(room, x) {
  if (!x?.size_m) return null;
  const hit = nearestWall(room, back(x));
  if (!hit || hit.d > NEAR_M) return null;
  const H = Math.round(((hit.w.measured?.height_m || hit.w.scanned?.height_m) || 2.4) * 1000);
  return { w: hit.w, ax: hit.ax, H };
}

/** 그 벽에 등을 댄 배치들 (mm, 왼쪽 끝 s0·오른쪽 끝 s1·밑 y0·위 y1) */
export function elevItems(room, pls, wall) {
  const out = [];
  for (const x of pls) {
    if (!x.size_m || x.in_cab || x.sku === "decor:rug") continue;
    const hit = nearestWall(room, back(x));
    if (!hit || hit.w.wall_id !== wall.w.wall_id || hit.d > NEAR_M) continue;
    const s = wall.ax.sOf(x.center_xz), half = x.size_m[0] * 500, y0 = Math.round((x.base_m || 0) * 1000);
    out.push({ id: x.placement_id, s0: Math.round(s - half), s1: Math.round(s + half), y0, y1: y0 + Math.round(x.size_m[1] * 1000), cab: x.cab || null });
  }
  return out;
}

/** 그 벽의 창·문 (mm). offset_m은 벽 시작점에서 재니, 벽을 뒤집어 본 쪽이면 반대로 */
export function elevOpenings(room, wall, hidden = []) {
  const L = wall.ax.L * 1000;
  return (room.openings || []).filter((o) => o.wall_id === wall.w.wall_id && !hidden.includes(o.opening_id)).map((o) => {
    const a = o.offset_m * 1000, b = a + o.width_m * 1000, y0 = (o.sill_m || 0) * 1000;
    return { type: o.type, s0: Math.round(wall.ax.flip ? L - b : a), s1: Math.round(wall.ax.flip ? L - a : b), y0: Math.round(y0), y1: Math.round(y0 + o.height_m * 1000) };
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
  let s0 = clamp(s - w / 2);
  const same = items.filter((m) => m.y0 < y0 + h && m.y1 > y0);
  for (const m of same) {
    if (s0 < m.s1 && s0 + w > m.s0) s0 = clamp(s < (m.s0 + m.s1) / 2 ? m.s0 - w : m.s1);
    else if (Math.abs(s0 - m.s1) <= snap) s0 = clamp(m.s1);
    else if (Math.abs(s0 + w - m.s0) <= snap) s0 = clamp(m.s0 - w);
  }
  return s0;
}

/** 거는 장 밑면 높이: 바닥과 벽 높이 안, 10 mm 단위 */
export const liftTo = (y0, h, dy, H) => Math.min(Math.max(Math.round((y0 + dy) / 10) * 10, 0), Math.max(0, H - h));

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
