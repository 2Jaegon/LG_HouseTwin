// 벽걸이 제품(벽걸이 TV·에어컨)을 벽에 건다. 마우스가 가리키는 벽 자리를 따라가고, 높이도 같이 따라온다.
// three.js 없이 배열만 쓴다. 판정과 저장할 때의 높이 맞추기는 서버(recommender/mount.py)가 같은 규칙으로 한다.
// 좌표: 평면 (x, y) = 3D (x, z), 높이 = 3D y. yaw = 정면 방향.
// walls: [{id, start, end, t(두께), h(높이), both}] · both = 양쪽 면 다 걸 수 있는 가벽. 스캔 벽은 방 안쪽 면에만 건다.
const TV_EYE_M = 1.1, AC_DROP_M = 0.15; // 서버 mount.py와 같은 값
const HOOD_BASE_M = 1.6; // 인덕션 없이 벽에 거는 후드의 밑면 높이 (서버 pose.py와 같은 값)
const STANDOFF_M = 0.0005; // 벽면에서 아주 조금 띄운다 (계산 오차로 벽에 박힌 것으로 보이지 않게)

const frame = (w, center) => {
  const dx = w.end[0] - w.start[0], dz = w.end[1] - w.start[1], L = Math.hypot(dx, dz);
  if (L < 1e-6) return null;
  const u = [dx / L, dz / L];
  let n = [-u[1], u[0]];
  const mid = [(w.start[0] + w.end[0]) / 2, (w.start[1] + w.end[1]) / 2];
  if (n[0] * (center[0] - mid[0]) + n[1] * (center[1] - mid[1]) < 0) n = [-n[0], -n[1]];
  return { u, n, L, mid };
};
const clamp = (v, lo, hi) => (hi < lo ? (lo + hi) / 2 : Math.min(Math.max(v, lo), hi));
const pose = (w, f, n, along, item) => {
  const a = clamp(along, item.w / 2 + w.t / 2, f.L - item.w / 2 - w.t / 2); // 모서리 옆 벽 두께만큼은 비운다
  const off = w.t / 2 + item.d / 2 + STANDOFF_M;
  return { xz: [w.start[0] + f.u[0] * a + n[0] * off, w.start[1] + f.u[1] * a + n[1] * off], yaw: Math.atan2(n[1], n[0]), wall: w.id };
};

// 스캔한 벽은 모서리가 딱 맞지 않는다: 건 자리가 옆 벽에 걸리면 벽을 따라 걸리지 않는 가장 가까운 자리로 민다
const SLIDE_M = 0.6, SLIDE_STEP_M = 0.02;
const box = (c, u, hw, hd) => ({ c, u, v: [-u[1], u[0]], hw, hd });
const apart = (a, b) => { // 두 사각형이 떨어져 있나 (맞닿기만 한 것도 떨어진 것)
  for (const ax of [a.u, a.v, b.u, b.v]) {
    const r = (q) => q.hw * Math.abs(q.u[0] * ax[0] + q.u[1] * ax[1]) + q.hd * Math.abs(q.v[0] * ax[0] + q.v[1] * ax[1]);
    if (Math.abs((b.c[0] - a.c[0]) * ax[0] + (b.c[1] - a.c[1]) * ax[1]) >= r(a) + r(b) - 1e-6) return true;
  }
  return false;
};
const settle = (r, walls, item) => {
  if (!r) return r;
  const u = [Math.sin(r.yaw), -Math.cos(r.yaw)];
  const rest = walls.filter((w) => w.id !== r.wall).map((w) => {
    const dx = w.end[0] - w.start[0], dz = w.end[1] - w.start[1], L = Math.hypot(dx, dz) || 1e-9;
    return box([(w.start[0] + w.end[0]) / 2, (w.start[1] + w.end[1]) / 2], [dx / L, dz / L], L / 2, w.t / 2);
  });
  for (let k = 0; k <= SLIDE_M / SLIDE_STEP_M; k++) {
    for (const s of k ? [k * SLIDE_STEP_M, -k * SLIDE_STEP_M] : [0]) {
      const c = [r.xz[0] + u[0] * s, r.xz[1] + u[1] * s];
      if (rest.every((b) => apart(box(c, u, item.w / 2, item.d / 2), b))) return { ...r, xz: c };
    }
  }
  return r;
};

export const clampBase = (base, h, ceiling) => Math.max(0, Math.min(base, ceiling - h));
/** 처음 걸 때의 밑면 높이 */
export const defaultBase = (category, h, ceiling) =>
  clampBase(category === "hood" ? HOOD_BASE_M : category === "air_conditioner" ? ceiling - AC_DROP_M - h : TV_EYE_M - h / 2, h, ceiling);

/** 걸린 것을 잡은 자리: 앞면에서 누른 점과 가운데의 차이 {s 옆(정면에서 본 벽 방향), y 높이, face 앞면까지 깊이}. 끌어도 그 점이 커서에 붙어 있다 */
export function hangGrab(o, d, at, item) {
  const n = [Math.cos(at.yaw), Math.sin(at.yaw)], k = d[0] * n[0] + d[2] * n[1];
  if (k > -1e-6) return null;
  const t = ((at.xz[0] + (n[0] * item.d) / 2 - o[0]) * n[0] + (at.xz[1] + (n[1] * item.d) / 2 - o[2]) * n[1]) / k;
  const p = [o[0] + d[0] * t, o[1] + d[1] * t, o[2] + d[2] * t];
  return { s: (at.xz[0] - p[0]) * -n[1] + (at.xz[1] - p[2]) * n[0], y: at.base + item.h / 2 - p[1], face: item.d };
}

/** 광선(o 출발, d 방향)이 가리키는 벽 자리. item {w, h, d}, grab은 hangGrab. 벽을 안 가리키면 null */
export function hangAtRay(o, d, walls, item, center, grab = null) {
  let best = null;
  for (const w of walls) {
    const f = frame(w, center);
    if (!f) continue;
    for (const n of w.both ? [f.n, [-f.n[0], -f.n[1]]] : [f.n]) {
      const facing = d[0] * n[0] + d[2] * n[1];
      if (facing > -1e-6) continue; // 등을 돌린 면
      const face = w.t / 2 + (grab?.face || 0), p0 = [f.mid[0] + n[0] * face, f.mid[1] + n[1] * face];
      const t = ((p0[0] - o[0]) * n[0] + (p0[1] - o[2]) * n[1]) / facing;
      if (t <= 0 || (best && t >= best.t)) continue;
      const hit = [o[0] + d[0] * t, o[1] + d[1] * t, o[2] + d[2] * t];
      const along = (hit[0] - w.start[0]) * f.u[0] + (hit[2] - w.start[1]) * f.u[1];
      if (along < 0 || along > f.L || hit[1] < 0 || hit[1] > w.h + 0.3) continue;
      if (f.L < item.w + w.t) continue; // 제품보다 짧은 벽(기둥 옆)에는 걸지 않는다
      const shift = (grab?.s || 0) * (f.u[0] * -n[1] + f.u[1] * n[0]);
      best = { t, ...pose(w, f, n, along + shift, item), h: w.h, base: clampBase(hit[1] + (grab?.y || 0) - item.h / 2, item.h, w.h) };
    }
  }
  if (!best) return null;
  const { t, ...out } = best;
  return settle(out, walls, item);
}

/** 바닥 점에서 가장 가까운 벽에 건다 (높이는 부르는 쪽이 정한다). 벽이 없으면 null */
export function hangNear(xz, walls, item, center) {
  let best = null;
  const fits = (w) => Math.hypot(w.end[0] - w.start[0], w.end[1] - w.start[1]) >= item.w + w.t;
  const wide = walls.filter(fits); // 제품이 다 걸리는 벽부터. 하나도 없으면 가까운 벽
  for (const w of wide.length ? wide : walls) {
    const f = frame(w, center);
    if (!f) continue;
    const px = xz[0] - w.start[0], pz = xz[1] - w.start[1];
    const along = px * f.u[0] + pz * f.u[1], a = clamp(along, 0, f.L);
    const dist = Math.hypot(px - f.u[0] * a, pz - f.u[1] * a);
    if (best && dist >= best.dist) continue;
    const side = px * f.n[0] + pz * f.n[1];
    const n = w.both && side < 0 ? [-f.n[0], -f.n[1]] : f.n;
    best = { dist, ...pose(w, f, n, along, item), h: w.h };
  }
  if (!best) return null;
  const { dist, ...out } = best;
  return settle(out, walls, item);
}

// ---- 벽에 거는 장의 줄 맞추기 (지예 12-19: 상부장 여러 개의 높이 행, 상·하부장 깊이) ----
// 같은 규칙이 서버 recommender/cabrow.py에 있다 (높이를 안 보내는 길). docs/specs/fit-rules.md '벽에 거는 장 줄 맞추기'
const ROW_REACH_M = 0.08, SIDE_REACH_M = 0.04; // 이 안이면 옆 장 높이 · 옆 장 끝에 붙는다
const ROW_PLANE_M = 0.25, NEXT_M = 1;          // 등이 이 안이면 같은 벽 · 깊이를 따를 옆 장까지 거리
const BACK_M = 0.05; // 옆 장 뒷면이 벽에서 이만큼까지 떨어져 있으면 그 뒷면 줄에 맞춘다
const SLIP_M = 0.02;                           // 제 높이가 옆 줄과 이만큼 어긋난 것이면 옆 줄이 이긴다

/** 높이 후보 중 가장 가까운 줄에 맞춘 밑면. others: [{y0, y1, hung}] 같은 벽의 장. own 원래 밑면 → {base, y: 맞은 선 높이 또는 null, with: 맞은 장} */
export function rowBase(base, h, others, { hang, own = null, ceiling = Infinity, reach = ROW_REACH_M, step = 0.01 } = {}) {
  const lines = others.flatMap((c) => [{ b: c.y1 - h, y: c.y1, with: c }, ...(c.hung ? [{ b: c.y0, y: c.y0, with: c }] : [])]);
  if (own != null && !lines.some((l) => Math.abs(l.b - own) <= SLIP_M)) lines.push({ b: own, y: null });
  const pick = (list) => {
    let best = null;
    for (const l of list) {
      const gap = Math.abs(l.b - base);
      if (gap <= reach && l.b >= 0 && l.b <= ceiling - h + 1e-6 && (!best || gap < best.gap - 1e-6)) best = { ...l, gap };
    }
    return best;
  };
  const best = pick(lines) || (hang != null ? pick([{ b: hang, y: null }]) : null); // 기본 높이는 가까운 줄이 없을 때만
  return best ? { base: best.b, y: best.y, with: best.with || null } : { base: clampBase(Math.round(base / step) * step, h, ceiling), y: null, with: null };
}

/** 높이를 안 정했을 때: 같은 벽 상부장 중 가장 높은 위 끝에 맞춘다. 없으면 그 장의 기본 높이 */
export function rowDefault(h, others, { hang, band, ceiling = Infinity }) {
  const tops = others.filter((c) => c.hung && c.band === band).map((c) => c.y1);
  const b = tops.length ? Math.max(...tops) - h : hang;
  return clampBase(b >= hang / 2 ? b : hang, h, ceiling);
}

/** 벽에 건 장의 자리를 옆 장 줄에 맞춘다. r: hangAtRay·hangNear 결과 {xz, yaw, base(null이면 기본 높이), h 벽 높이}
 * cabs: 놓인 장 [{id, xz, yaw, w, h, d, y0, hang, band}] · follow: 새 장이면 깊이도 옆 상부장(없으면 아래 하부장)을 따른다
 * free: Alt. 안 붙는다 → {...r, base, d, line: 맞은 줄 {y, a, b} 또는 null} */
export function hangRow(r, item, cabs, walls, { hang, band, own = null, follow = false, free = false } = {}) {
  const n = [Math.cos(r.yaw), Math.sin(r.yaw)], u = [-n[1], n[0]], mm = (v) => Math.round(v * 1000) / 1000;
  const back = (c) => c.xz[0] * n[0] + c.xz[1] * n[1] - c.d / 2, here = back({ xz: r.xz, d: item.d });
  const row = cabs.filter((c) => Math.cos(c.yaw - r.yaw) > 0.996 && Math.abs(back(c) - here) < ROW_PLANE_M).map((c) => {
    const s = (c.xz[0] - r.xz[0]) * u[0] + (c.xz[1] - r.xz[1]) * u[1];
    return { ...c, hung: !!c.hang, s0: s - c.w / 2, s1: s + c.w / 2, y1: c.y0 + c.h };
  });
  const rows = row.filter((c) => c.hung || c.band === "tall"), opt = { hang, band, own, ceiling: r.h };
  const fit = r.base == null ? { base: rowDefault(item.h, rows, opt), y: null } : free ? { base: r.base, y: null } : rowBase(r.base, item.h, rows, opt);
  const base = mm(fit.base), half = item.w / 2, level = row.filter((c) => c.y0 < base + item.h - 1e-3 && c.y1 > base + 1e-3);
  let xz = r.xz;
  if (!free) { // 옆 장 끝에 붙인다. 옆 벽에 걸리는 자리면 그대로
    const gaps = level.flatMap((c) => [c.s1 + half, c.s0 - half]).filter((v) => Math.abs(v) <= SIDE_REACH_M).sort((a, b) => Math.abs(a) - Math.abs(b));
    for (const g of gaps) {
      const to = [r.xz[0] + u[0] * g, r.xz[1] + u[1] * g], s = settle({ ...r, xz: to }, walls, item);
      if (Math.hypot(s.xz[0] - to[0], s.xz[1] - to[1]) > 1e-9) continue;
      xz = to; break;
    }
  }
  let d = item.d;
  const gap = (c) => Math.max(0, c.s0 - half, -half - c.s1);
  const next = level.filter((c) => c.hung && c.band === band && gap(c) <= NEXT_M).sort((a, b) => gap(a) - gap(b))[0];
  const under = row.filter((c) => c.band === "base" && !c.hung && c.s0 < half - 1e-3 && c.s1 > -half + 1e-3).sort((a, b) => b.d - a.d)[0];
  const mate = band === "wall" && !free ? next || under : null;
  if (mate) {
    if (follow) d = mate.d;
    const off = back(mate) - here, out = (off > 0 && off <= BACK_M ? off : 0) + (d - item.d) / 2; // 벽에서 조금 뗀 장 옆이면 뒷면도 그 줄에
    xz = [xz[0] + n[0] * out, xz[1] + n[1] * out];
  }
  const m = fit.y == null ? null : fit.with, front = m && Math.max(d, m.d) - item.d / 2 + 0.01;
  const pt = (s) => [r.xz[0] + u[0] * s + n[0] * front, r.xz[1] + u[1] * s + n[1] * front];
  return { ...r, xz, base, d, line: m ? { y: fit.y, a: pt(Math.min(-half, m.s0)), b: pt(Math.max(half, m.s1)) } : null };
}
