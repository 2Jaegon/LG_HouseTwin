// 벽·가전 옆에 착 붙이기. 화면에서 바로 계산해서 들고 다니는 동안 끊기지 않게 한다 (판정은 서버가 따로 한다).
// 좌표: 평면 (x, y) = 3D (x, z). yaw = 정면 방향, 폭 축 = yaw - 90°.
//  - 벽: 벽 가까이 오면 어떻게 돌려 두었든 정면을 방 안으로 돌리고 등을 벽에 붙인다 (가전은 뒤 여유 backOff만큼 띄운다)
//    다른 방향은 붙인 뒤 회전으로 바꾼다 (12-15 지예: 예전에는 직접 돌린 방향을 지켜 옆면이 붙기도 했다)
//  - 옆: 나란히 선 가전·장·옆 벽에 가까이 가면 옆면을 맞댄다. 가전이 요구하는 옆 여유(side)는 남긴다
//  - 벽에 붙은 자리가 옆의 것과 겹치면 가장 가까운 들어갈 자리로 비켜 준다 (장 사이·벽 사이 빈자리에 넣기, 지예 12-19)
//  - 방 가운데: 옆 가구와 방향이 비슷하면 방향과 등 선(안 되면 앞 선)을 맞춘다
import { CONTACT_M, penetration } from "./collide.js";
export const SNAP_WALL_M = 0.2, SNAP_SIDE_M = 0.12, SNAP_YAW = (20 * Math.PI) / 180;
const SQUARE = (5 * Math.PI) / 180;
const GAP_REACH_M = 0.3; // 빈자리에서 이만큼 비뚤게 대도 그 자리로 넣는다
// 제자리: 붙박이장은 멀리서도, 소파·의자는 바짝 왔을 때만 (조금만 옮기려는 것을 도로 끌어가지 않게)
export const HOME_SNAP_M = 0.5, HOME_NEAR_M = 0.12;

/** 꺼낸 가구를 처음 자리 근처로 끌면 그 자리·방향 {xz, yaw, home}. far = 끄는 동안 기억해 두는 것(가장 멀리 간 거리).
 *  꺼내는 동안에는 붙잡지 않게, 멀리 갔던 거리의 절반 안으로 돌아와야 들어간다 */
export function homeSnap(home, xz, far, reach = HOME_SNAP_M) {
  const d = Math.hypot(xz[0] - home.xz[0], xz[1] - home.xz[1]);
  far.m = Math.max(far.m || 0, d);
  return far.m > 0.01 && d <= Math.min(reach, far.m / 2) ? { xz: [...home.xz], yaw: home.yaw, home: true } : null;
}

/** 등을 댈 수 있는 벽 토막 [{start, end, t}]. 가구가 드나드는 구멍(붙박이장 앞)은 뺀다 */
export function wallPieces(walls, holes = []) {
  return walls.flatMap((w) => {
    const L = Math.hypot(w.end[0] - w.start[0], w.end[1] - w.start[1]), out = [];
    const at = (u) => [w.start[0] + ((w.end[0] - w.start[0]) * u) / L, w.start[1] + ((w.end[1] - w.start[1]) * u) / L];
    const add = (a, b) => { if (b - a > 1e-6) out.push({ start: at(a), end: at(b), t: w.thickness_m || 0.1 }); };
    let u = 0;
    for (const h of holes.filter((o) => o.wall_id === w.wall_id).sort((a, b) => a.offset_m - b.offset_m)) {
      add(u, Math.min(L, h.offset_m));
      u = Math.max(u, h.offset_m + h.width_m);
    }
    add(u, L);
    return out;
  });
}

// 방향을 정하기 전 스냅은 큰 쪽을 확보하고, 실제 좌우 판정은 서버가 제품 방향으로 검사한다.
export function lateralPadding(gaps = {}) {
  const left = gaps.left ?? gaps.side, right = gaps.right ?? gaps.side;
  return Math.max(0, ...[left, right].filter(x => Number.isFinite(x))) / 1000;
}

const axes = (yaw) => ({ u: [Math.sin(yaw), -Math.cos(yaw)], v: [Math.cos(yaw), Math.sin(yaw)] });
const angDiff = (a, b) => Math.abs(Math.atan2(Math.sin(a - b), Math.cos(a - b)));
const corners = (c, ux, hw, hd) => {
  const vx = [-ux[1], ux[0]];
  return [[-hw, -hd], [hw, -hd], [hw, hd], [-hw, hd]].map(([a, b]) => [c[0] + ux[0] * a + vx[0] * b, c[1] + ux[1] * a + vx[1] * b]);
};

/** item {xz, yaw, w, d, side, backOff, reach(벽에 끌려가는 거리, 없으면 SNAP_WALL_M)} · walls [{start, end, t}] · others [{xz, yaw, w, d, side, solid}] (solid: false = 높이가 달라 겹쳐도 되는 것) · center = 벽의 어느 쪽에 붙일지 정하는 점
 *  item.solids [{xz, yaw, w, d}] = 옆면을 맞대지는 않지만 겹치면 비켜야 하는 것 (스캔·도면 가구) */
export function snapPose(item, walls = [], others = [], center = [0, 0]) {
  let [x, y] = item.xz, yaw = item.yaw;
  const { w, d } = item, side = item.side || 0, backOff = item.backOff || 0;
  const reach = item.reach ?? SNAP_WALL_M;
  let wall = false, sideHit = false;

  // 1) 벽
  let best = null;
  for (const wl of walls) {
    const dx = wl.end[0] - wl.start[0], dy = wl.end[1] - wl.start[1], L = Math.hypot(dx, dy);
    if (L < 1e-6) continue;
    const ux = [dx / L, dy / L];
    let n = [-ux[1], ux[0]];
    const mid = [(wl.start[0] + wl.end[0]) / 2, (wl.start[1] + wl.end[1]) / 2];
    if (n[0] * (center[0] - mid[0]) + n[1] * (center[1] - mid[1]) < 0) n = [-n[0], -n[1]];
    const along = (x - wl.start[0]) * ux[0] + (y - wl.start[1]) * ux[1];
    if (along < 0 || along > L) continue;
    const dist = (x - wl.start[0]) * n[0] + (y - wl.start[1]) * n[1];
    const half = d / 2, gap = dist - wl.t / 2 - half - backOff;
    if (dist <= 0 || gap > reach) continue;
    if (!best || gap < best.gap) best = { gap, n, face: Math.atan2(n[1], n[0]), off: wl.t / 2 + backOff + half, foot: [wl.start[0] + ux[0] * along, wl.start[1] + ux[1] * along] };
  }
  if (best) {
    x = best.foot[0] + best.n[0] * best.off; y = best.foot[1] + best.n[1] * best.off;
    yaw = best.face;
    wall = true;
  }

  // 2) 방 가운데: 가까운 가구의 방향과 등 선
  if (!wall) {
    const mate = others
      .filter((o) => angDiff(o.yaw, yaw) < SNAP_YAW && Math.hypot(o.xz[0] - x, o.xz[1] - y) < Math.max(w, d) / 2 + Math.max(o.w, o.d) / 2 + 0.3)
      .sort((a, b) => Math.hypot(a.xz[0] - x, a.xz[1] - y) - Math.hypot(b.xz[0] - x, b.xz[1] - y))[0];
    if (mate) {
      yaw = mate.yaw;
      const { v } = axes(yaw);
      const rel = (mate.xz[0] - x) * v[0] + (mate.xz[1] - y) * v[1]; // 내 기준 앞뒤로 그 가구 가운데까지
      const back = rel - mate.d / 2 + d / 2, front = rel + mate.d / 2 - d / 2;
      const sh = Math.abs(back) <= SNAP_SIDE_M ? back : Math.abs(front) <= SNAP_SIDE_M ? front : 0;
      x += v[0] * sh; y += v[1] * sh;
    }
  }

  // 3) 옆: 나란한 것들(벽 포함)의 옆면
  const { u, v } = axes(yaw);
  const boxes = [
    ...walls.map((wl) => {
      const dx = wl.end[0] - wl.start[0], dy = wl.end[1] - wl.start[1], L = Math.hypot(dx, dy) || 1e-9;
      return { at: { xz: [(wl.start[0] + wl.end[0]) / 2, (wl.start[1] + wl.end[1]) / 2], yaw: Math.atan2(dy, dx) + Math.PI / 2, w: L, d: wl.t }, ang: Math.atan2(dy, dx), pts: corners([(wl.start[0] + wl.end[0]) / 2, (wl.start[1] + wl.end[1]) / 2], [dx / L, dy / L], L / 2, wl.t / 2), need: side };
    }),
    ...others.map((o) => ({ at: o, ang: o.yaw - Math.PI / 2, pts: corners(o.xz, axes(o.yaw).u, o.w / 2, o.d / 2), need: Math.max(side, o.side || 0) })),
  ];
  const mine = yaw - Math.PI / 2;
  let shift = null;
  for (const b of boxes) {
    const q = angDiff(b.ang * 2, mine * 2) / 2; // 90° 단위로 나란한지
    if (Math.min(q, Math.PI / 2 - q) > SQUARE) continue;
    const lu = b.pts.map((p) => (p[0] - x) * u[0] + (p[1] - y) * u[1]), lv = b.pts.map((p) => (p[0] - x) * v[0] + (p[1] - y) * v[1]);
    const minU = Math.min(...lu), maxU = Math.max(...lu), minV = Math.min(...lv), maxV = Math.max(...lv);
    if (maxV < -d / 2 + 0.01 || minV > d / 2 - 0.01) continue; // 앞뒤로 비켜 있다
    const cu = (minU + maxU) / 2;
    const s = cu > 0 ? minU - w / 2 - b.need : maxU + w / 2 + b.need; // 이만큼 옮기면 딱 붙는다
    if (Math.abs(s) <= SNAP_SIDE_M && (shift === null || Math.abs(s) < Math.abs(shift))) shift = s;
  }
  if (shift !== null) { x += u[0] * shift; y += u[1] * shift; sideHit = true; }

  // 4) 벽에 붙은 자리가 옆의 것과 겹치면 가까운 빈자리로. 옆 여유를 남길 수 있으면 남기고, 안 되면 딱 맞게라도
  if (wall) {
    const all = [...boxes.filter((b) => b.at.solid !== false), ...(item.solids || []).map((o) => ({ at: o, pts: corners(o.xz, axes(o.yaw).u, o.w / 2, o.d / 2), need: side }))];
    const flat = (o) => ({ xz: o.xz, yaw: o.yaw, w: o.w, d: o.d, y0: 0, y1: 1 }), me = flat({ xz: [x, y], yaw, w, d });
    const beside = all.filter((b) => { // 앞뒤로 1 cm까지 걸친 것(두께가 조금 다른 이은 벽 등)은 옆으로 비켜 풀 일이 아니다
      const lv = b.pts.map((p) => (p[0] - x) * v[0] + (p[1] - y) * v[1]);
      return Math.max(...lv) >= -d / 2 + 0.01 && Math.min(...lv) <= d / 2 - 0.01;
    });
    const clash = beside.some((b) => penetration(me, flat(b.at))[0] > CONTACT_M); // 비스듬한 벽은 둘러싼 상자로 보면 안 닿아도 겹쳐 보인다
    if (clash) for (const k of [1, 0]) {
      const taken = [];
      for (const b of beside) {
        const lu = b.pts.map((p) => (p[0] - x) * u[0] + (p[1] - y) * u[1]);
        const lo = Math.min(...lu) - w / 2, hi = Math.max(...lu) + w / 2;
        taken.push([lo - b.need * k, hi + b.need * k]);
      }
      const inside = (s, list) => list.some(([a, b]) => s > a + CONTACT_M && s < b - CONTACT_M);
      const s = taken.flat().filter((q) => Math.abs(q) <= GAP_REACH_M && !inside(q, taken)).sort((a, b) => Math.abs(a) - Math.abs(b))[0];
      if (s !== undefined) { x += u[0] * s; y += u[1] * s; sideHit = true; break; }
    }
  }
  return { xz: [x, y], yaw, wall, side: sideHit };
}
