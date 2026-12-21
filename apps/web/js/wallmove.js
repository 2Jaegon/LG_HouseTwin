// 발코니 확장: 고른 벽을 수직으로 끌 때의 화면 계산. 좌표는 room.json과 같은 [x, z] m.
// 옮긴 뒤 닿은 벽이 늘고 주는 것·새시와 합치기·저장은 서버(worker/wall_edit.move_wall)가 한다.
export const SNAP_M = 0.1;  // 나란한 벽 줄·면에서 이 안이면 붙는다
export const GRID_M = 0.01; // 아니면 10 mm 단위
const PARALLEL_SIN = 0.09;  // 서버와 같다 (약 5°)
const MIN_OVERLAP_M = 0.1;

const unit = (w) => {
  const dx = w.end[0] - w.start[0], dz = w.end[1] - w.start[1], L = Math.hypot(dx, dz) || 1;
  return [dx / L, dz / L];
};

/** 나란한 벽 s가 w와 길이 방향으로 겹친 길이 m (서버 _overlap과 같다) */
function overlap(w, s) {
  const [ux, uz] = unit(w), L = Math.hypot(w.end[0] - w.start[0], w.end[1] - w.start[1]);
  const a = (s.start[0] - w.start[0]) * ux + (s.start[1] - w.start[1]) * uz, b = (s.end[0] - w.start[0]) * ux + (s.end[1] - w.start[1]) * uz;
  return Math.min(L, Math.max(a, b)) - Math.max(0, Math.min(a, b));
}

/** 벽에 수직이고 집 가운데(모든 벽 끝점의 평균)에서 멀어지는 쪽. 서버 wall_edit.outward와 같은 식 */
export function outward(w, walls) {
  const [ux, uz] = unit(w), n = [-uz, ux];
  const pts = walls.flatMap((x) => [x.start, x.end]);
  const cx = pts.reduce((s, p) => s + p[0], 0) / pts.length, cz = pts.reduce((s, p) => s + p[1], 0) / pts.length;
  const mx = (w.start[0] + w.end[0]) / 2, mz = (w.start[1] + w.end[1]) / 2;
  return (mx - cx) * n[0] + (mz - cz) * n[1] >= 0 ? n : [-n[0], -n[1]];
}

/** 점 p가 벽 줄에서 바깥쪽으로 얼마나 (m, 안쪽은 -) */
export function pullDistance(w, p, walls) {
  const n = outward(w, walls);
  return (p[0] - w.start[0]) * n[0] + (p[1] - w.start[1]) * n[1];
}

/** 끌다가 멈출 곳: 나란하고 길이가 겹치는 다른 벽의 가운데 줄(합치기)과 맞닿는 면. [{d, kind: "line" | "face", wall_id}] */
export function moveStops(w, walls) {
  const [ux, uz] = unit(w), n = outward(w, walls);
  const out = [], outer = [];
  for (const x of walls) {
    if (x.wall_id === w.wall_id) continue;
    const [vx, vz] = unit(x);
    if (Math.abs(ux * vz - uz * vx) > PARALLEL_SIN) continue;
    if (overlap(w, x) < MIN_OVERLAP_M) continue;
    const mid = [(x.start[0] + x.end[0]) / 2, (x.start[1] + x.end[1]) / 2];
    const d = (mid[0] - w.start[0]) * n[0] + (mid[1] - w.start[1]) * n[1];
    const gap = ((w.thickness_m || 0.1) + (x.thickness_m || 0.1)) / 2;
    out.push({ d, kind: "line", wall_id: x.wall_id });
    if (!isOuterWall(w, x, d, walls)) out.push({ d: d - Math.sign(d) * gap, kind: "face", wall_id: x.wall_id });
    else if (Math.abs(d) > gap) { outer.push({ d, gap }); Object.defineProperty(out[out.length - 1], "reach", { value: gap + MERGE_M }); } // 바깥벽은 줄에서만 멈추고, 면 앞까지면 줄로 붙는다
  }
  // 바깥벽(새시) 면 앞(두께 반 + 5 cm 안)은 서버 move_wall이 그 줄로 합친다. 그 앞에서 멈추는 면은 빼서 미리보기와 맞춘다
  // (지예 12-15: 새시 면·새시 줄에 이어진 덕트 벽 면에 붙어 창만 따라가고 새시가 남았다)
  return out.filter((s) => s.kind !== "face" || !outer.some((o) => s.d * o.d > 0 && Math.abs(o.d) - Math.abs(s.d) > 0 && Math.abs(o.d) - Math.abs(s.d) <= o.gap + MERGE_M));
}

/** 끈 거리 d를 붙일 자리. free(Alt)면 붙지 않고 1 mm 단위 → {d, stop} */
export function snapMove(w, d, walls, { free = false, tol = SNAP_M } = {}) {
  if (free) return { d: Math.round(d * 1000) / 1000, stop: null };
  let stop = null;
  const pulls = (s) => s.reach && s.d * d > 0 && Math.abs(s.d) >= Math.abs(d) && Math.abs(s.d) - Math.abs(d) <= s.reach; // 서버 move_wall과 같다
  for (const s of moveStops(w, walls)) if ((Math.abs(s.d - d) <= tol || pulls(s)) && (!stop || Math.abs(s.d - d) < Math.abs(stop.d - d))) stop = s;
  return stop ? { d: Math.round(stop.d * 1000) / 1000, stop: { ...stop, d: Math.round(stop.d * 1000) / 1000 } } : { d: Math.round(d / GRID_M) * GRID_M, stop: null };
}

/** 새시까지: 바깥쪽으로 가장 가까운 나란한 벽의 가운데 줄까지 거리 (없으면 null) */
export function sashDistance(w, walls) {
  const ds = moveStops(w, walls).filter((s) => s.kind === "line" && s.d > 0.05).map((s) => s.d);
  return ds.length ? Math.round(Math.min(...ds) * 1000) / 1000 : null;
}

/** 바깥쪽으로 d 옮긴 벽 자리 {start, end} */
export function movedSeg(w, d, walls) {
  const [nx, nz] = outward(w, walls), r = (v) => Math.round(v * 1000) / 1000;
  return { start: [r(w.start[0] + nx * d), r(w.start[1] + nz * d)], end: [r(w.end[0] + nx * d), r(w.end[1] + nz * d)] };
}

// 서버 wall_edit.move_wall과 같은 값: 닿았다고 보는 거리, 없어지는 길이, 한 번에 옮길 수 있는 거리
const TOUCH_M = 0.05, GONE_M = 0.05, MAX_MOVE_M = 6, DEFAULT_T = 0.1, MERGE_M = 0.05;
const parallel = (a, b) => { const [ax, az] = unit(a), [bx, bz] = unit(b); return Math.abs(ax * bz - az * bx) <= PARALLEL_SIN; };
const near = (p, w) => { // 서버 _near: 점이 벽 면(두께 반 + 5 cm) 안에 있나
  const L = Math.hypot(w.end[0] - w.start[0], w.end[1] - w.start[1]), [ux, uz] = unit(w);
  const dx = p[0] - w.start[0], dz = p[1] - w.start[1], t = dx * ux + dz * uz, off = Math.abs(-dx * uz + dz * ux);
  const reach = (w.thickness_m || DEFAULT_T) / 2 + TOUCH_M;
  return off <= reach && t >= -reach && t <= L + reach;
};
/** w를 옮길 때 따라 늘고 줄는 옆 벽과 그 벽의 움직이는 끝 [{x, move: "start" | "end" | "both"}] (서버 move_wall과 같은 규칙) */
function followers(w, walls) {
  const others = walls.filter((x) => x.wall_id !== w.wall_id), stays = others.filter((x) => parallel(x, w));
  const follow = (p) => near(p, w) && !stays.some((s) => near(p, s));
  return others.filter((x) => !stays.includes(x)).map((x) => {
    const a = follow(x.start), b = follow(x.end);
    return a || b ? { x, move: a && b ? "both" : a ? "start" : "end" } : null;
  }).filter(Boolean);
}

const BEYOND_MIN_M = 0.3, BEYOND_MAX_M = 30; // 너머를 볼 때 몇 cm 어긋나 겹친 벽(스캔·도면)은 건너뛴다
/** 나란한 벽 s(w에서 바깥쪽으로 c m)를 지나면 집 밖인가: 겹친 구간 가운데에서 더 나아가 만나는 벽이 없으면 바깥벽(새시).
 *  만나는 벽이 있으면 집 안 벽이라 지나갈 수 있다 (지예: 바로 옆 나란한 벽에서 막혀 일정 거리 이상 안 끌렸다). 서버 _outer_wall과 같다 */
export function isOuterWall(w, s, c, walls) {
  const [ux, uz] = unit(w), n = outward(w, walls), L = Math.hypot(w.end[0] - w.start[0], w.end[1] - w.start[1]);
  const along = (p) => (p[0] - w.start[0]) * ux + (p[1] - w.start[1]) * uz;
  const a = along(s.start), b = along(s.end), t = (Math.max(0, Math.min(a, b)) + Math.min(L, Math.max(a, b))) / 2, k = Math.sign(c);
  const P = [w.start[0] + ux * t + n[0] * c, w.start[1] + uz * t + n[1] * c], D = [n[0] * k, n[1] * k];
  return !walls.some((x) => {
    if (x.wall_id === w.wall_id || x.wall_id === s.wall_id) return false;
    const ex = x.end[0] - x.start[0], ez = x.end[1] - x.start[1], den = D[0] * ez - D[1] * ex;
    if (Math.abs(den) < 1e-9) return false;
    const qx = x.start[0] - P[0], qz = x.start[1] - P[1];
    const r = (qx * ez - qz * ex) / den, v = (qx * D[1] - qz * D[0]) / den; // 반직선 위 거리, 벽 위 비율
    return r > BEYOND_MIN_M && r <= BEYOND_MAX_M && v >= 0 && v <= 1;
  });
}

const SAME_LINE_M = 0.15; // 서버와 같다: 이만큼 안이면 같은 줄·같은 벽
/** 나란한 벽 x가 w를 길이 방향으로 다 덮는가 (그 줄까지 밀면 w가 x에 합쳐진다. 서버 move_wall merged) */
function covers(w, x) {
  const [ux, uz] = unit(w), L = Math.hypot(w.end[0] - w.start[0], w.end[1] - w.start[1]);
  const a = (x.start[0] - w.start[0]) * ux + (x.start[1] - w.start[1]) * uz, b = (x.end[0] - w.start[0]) * ux + (x.end[1] - w.start[1]) * uz;
  return Math.min(a, b) <= SAME_LINE_M && Math.max(a, b) >= L - SAME_LINE_M;
}

// 집의 처음 바깥 테두리 [[x, z], ...] (벽 가운데 줄, 서버 room.outline). 벽 옮기기는 이 밖으로 못 나간다 (지예 12-16)
let OUTLINE = null;
export const setOutline = (ring) => { OUTLINE = Array.isArray(ring) && ring.length >= 3 ? ring : null; };
const OUTLINE_EDGE_M = 0.05, OUTLINE_STEP_M = 0.25, OUTLINE_END_M = 0.01;
const inside = (ring, p) => {
  let out = false;
  for (let i = 0; i < ring.length; i++) {
    const a = ring[i], b = ring[(i + 1) % ring.length];
    if ((a[1] > p[1]) !== (b[1] > p[1]) && p[0] < a[0] + (p[1] - a[1]) * (b[0] - a[0]) / (b[1] - a[1])) out = !out;
  }
  return out;
};
/** 벽 w를 n 쪽으로 옮길 때 테두리 ring을 넘지 않는 거리 m. 벽을 따라 여러 점에서 재어 가장 짧은 것, 테두리 위에서 바로 앞이 밖이면 0.
 *  서버 wall_edit.outline_reach와 같다 */
export function outlineReach(ring, w, n) {
  const L = Math.hypot(w.end[0] - w.start[0], w.end[1] - w.start[1]), [ux, uz] = unit(w);
  const hits = (px, pz) => {
    const out = [];
    for (let j = 0; j < ring.length; j++) {
      const a = ring[j], b = ring[(j + 1) % ring.length], ex = b[0] - a[0], ez = b[1] - a[1], den = n[0] * ez - n[1] * ex;
      if (Math.abs(den) < 1e-12) continue;
      const qx = a[0] - px, qz = a[1] - pz, r = (qx * ez - qz * ex) / den, v = (qx * n[1] - qz * n[0]) / den;
      if (r > OUTLINE_EDGE_M && v >= -1e-9 && v <= 1 + 1e-9) out.push(r);
    }
    return out.sort((x, y) => x - y);
  };
  // 재는 점: 양 끝 1 cm 안쪽, 25 cm 간격, 벽 앞으로 들어온 테두리 꼭짓점 자리 (지예 12-16: 점 사이로 들어온 홈·끝의 꺾임을 놓쳤다)
  const inset = Math.min(OUTLINE_END_M, L / 4), k = Math.max(2, Math.ceil((L - 2 * inset) / OUTLINE_STEP_M) + 1);
  const ts = new Set();
  for (let i = 0; i < k; i++) ts.add(inset + (L - 2 * inset) * i / (k - 1));
  for (const q of ring) {
    const t = (q[0] - w.start[0]) * ux + (q[1] - w.start[1]) * uz;
    if (t > inset && t < L - inset) ts.add(t);
  }
  let best = Infinity, isIn = false, away = Infinity;
  for (const t of [...ts].sort((x, y) => x - y)) {
    const px = w.start[0] + ux * t, pz = w.start[1] + uz * t;
    if (!inside(ring, [px + n[0] * OUTLINE_EDGE_M, pz + n[1] * OUTLINE_EDGE_M])) {
      if (inside(ring, [px - n[0] * OUTLINE_EDGE_M, pz - n[1] * OUTLINE_EDGE_M])) return 0;
      // 테두리 밖으로 삐져나온 곳(스캔 벽 끝)의 점은 보지 않는다. 벽이 통째로 밖이면(예전에 밖으로 민 벽) 안으로 돌아오는 쪽으로만
      const h = hits(px, pz);
      away = Math.min(away, h.length > 1 ? h[1] : (h.length ? Infinity : 0));
      continue;
    }
    isIn = true;
    const h = hits(px, pz);
    if (h.length) best = Math.min(best, h[0]);
  }
  return isIn ? best : away;
}

/** 옮길 수 있는 범위 m (+ 바깥쪽). 닿은 옆 벽이 0이 되는 곳까지, 비스듬해 0이 안 되면 끝을 넘기 1 mm 전까지.
 *  집 안의 나란한 벽은 지나간다 (가까우면 snapMove가 붙여 준다). 나란히 겹친 바깥벽(새시)은 그 줄까지 (다 덮으면 합친다).
 *  집의 처음 바깥 테두리(setOutline)는 넘지 못한다 (지예 12-16: 새시째 밖으로 미는 것은 뺐다. 서버 "outside").
 *  → {min, max, minBy, maxBy: 그 끝을 정한 벽 id (없으면 null)} */
export function moveRange(w, walls) {
  const n = outward(w, walls);
  const ends = { 1: [], [-1]: [] }; // 쪽마다 {v, by, kind: "follow" | "line"}
  for (const { x, move } of followers(w, walls)) {
    if (move === "both") continue;
    const p = move === "start" ? x.start : x.end;
    let q = move === "start" ? x.end : x.start, vx = q[0] - p[0], vz = q[1] - p[1], c = vx * n[0] + vz * n[1];
    if (Math.abs(c) < 1e-9) continue;
    let t0 = (vx * vx + vz * vz) / c, left = Math.hypot(vx - n[0] * t0, vz - n[1] * t0);
    // 옆 벽이 같은 줄로 이어지면(옆 발코니 벽이 닿는 자리에서 토막 난 옆 벽) 벽 끝은 그 줄 끝까지 간다 (서버 move_wall onward와 같다)
    for (let prev = x, seen = [x.wall_id]; left < GONE_M;) {
      // 안쪽으로 가다 이음매에 나란한 벽이 붙어 있으면 거기까지 (지나가면 그 벽이 집 밖에 남는다. 서버와 같다)
      if (c < 0 && walls.some((s) => s.wall_id !== w.wall_id && parallel(s, w) && near(q, s) && overlap(w, s) >= MIN_OVERLAP_M)) break;
      const nx = walls.filter((y) => y.wall_id !== w.wall_id && !seen.includes(y.wall_id) && !parallel(y, w) && parallel(y, prev))
        .flatMap((y) => [[y, y.start, y.end], [y, y.end, y.start]])
        .find(([y, e, f]) => Math.hypot(e[0] - q[0], e[1] - q[1]) <= SAME_LINE_M && (f[0] - q[0]) * (q[0] - p[0]) + (f[1] - q[1]) * (q[1] - p[1]) > 0
          && Math.abs(-(p[0] - y.start[0]) * unit(y)[1] + (p[1] - y.start[1]) * unit(y)[0]) <= SAME_LINE_M);
      if (!nx) break;
      [prev, , q] = nx; seen.push(prev.wall_id);
      vx = q[0] - p[0]; vz = q[1] - p[1]; c = vx * n[0] + vz * n[1];
      t0 = (vx * vx + vz * vz) / c; left = Math.hypot(vx - n[0] * t0, vz - n[1] * t0);
    }
    const lim = left < GONE_M ? t0 : t0 - Math.sign(t0) * 0.001; // 0이 되면 그 벽은 없어지고, 아니면 넘기 전에 멈춘다
    const mm = (c > 0 ? Math.floor : Math.ceil)(Math.round(lim * 1e6) / 1e3) / 1000; // 덜 옮기는 쪽으로 mm
    ends[Math.sign(c)].push({ v: mm, by: x.wall_id, kind: "follow" });
  }
  for (const s of moveStops(w, walls)) {
    const x = walls.find((q) => q.wall_id === s.wall_id);
    if (s.kind !== "line" || Math.abs(s.d) <= ((w.thickness_m || DEFAULT_T) + (x.thickness_m || DEFAULT_T)) / 2) continue; // 몇 cm 어긋나 겹친 벽(스캔·도면)은 막지 않는다
    if (!isOuterWall(w, x, s.d, walls)) continue;
    const k = Math.sign(s.d), mm = (k > 0 ? Math.floor : Math.ceil)(Math.round(s.d * 1e6) / 1e3) / 1000;
    ends[k].push({ v: mm, by: s.wall_id, kind: "line" });
  }
  const r = { min: -MAX_MOVE_M, max: MAX_MOVE_M, minBy: null, maxBy: null };
  for (const k of [1, -1]) {
    const key = k > 0 ? "max" : "min", by = k > 0 ? "maxBy" : "minBy";
    // 같은 자리면 나란한 벽 줄(합치기)로 본다: follow → line 순서로 '<='
    for (const kind of ["follow", "line"]) for (const e of ends[k].filter((q) => q.kind === kind)) {
      if (kind === "follow" ? k * e.v < k * r[key] : k * e.v <= k * r[key]) { r[key] = e.v; r[by] = e.by; }
    }
    if (k * r[key] >= MAX_MOVE_M) { r[key] = k * MAX_MOVE_M; r[by] = null; }
    if (OUTLINE) { // 처음 바깥 테두리 너머로는 못 간다: 그 자리가 나란한 벽 줄이면 그 벽에서 합친다
      const lim = Math.floor(Math.round(outlineReach(OUTLINE, w, [n[0] * k, n[1] * k]) * 1e6) / 1e3) / 1000;
      if (lim < k * r[key]) { r[key] = k * lim || 0; r[by] = ends[k].find((e) => e.kind === "line" && Math.abs(Math.abs(e.v) - lim) <= 0.002)?.by ?? null; }
    }
  }
  return r;
}

/** 끈 거리 d를 옮길 수 있는 범위 안으로. 끝을 넘으면 그 끝에서 멈춘다 → {d, stop: 그대로 또는 {kind: "limit", end: "min" | "max"}} */
export function fitMove(w, d, walls, stop = null) {
  const r = moveRange(w, walls), k = d > r.max ? "max" : d < r.min ? "min" : null;
  if (!k) return { d, stop };
  const line = moveStops(w, walls).find((s) => s.kind === "line" && s.wall_id === r[`${k}By`]); // 나란한 벽 줄에서 멈췄으면 합치는 자리
  return { d: r[k], stop: line ? { ...line, d: r[k] } : { kind: "limit", end: k } };
}

/** 고른 벽 w를 누른 벽 x의 줄에 맞추기 (지예: 벽 확장 때 원하는 벽을 누르면 그 벽에 맞춰 옮기기).
 *  나란히 겹친 벽이면 그 줄에서 합치고(line), 길이가 안 겹치면 줄만 맞춘다(align). 범위를 넘으면 끝에서 멈춘다.
 *  나란하지 않거나 같은 벽이면 null (그 벽을 고른다) → {d, stop} */
export function alignMove(w, x, walls) {
  if (!x || x.wall_id === w.wall_id) return null;
  const [ux, uz] = unit(w), [vx, vz] = unit(x);
  if (Math.abs(ux * vz - uz * vx) > PARALLEL_SIN) return null;
  const line = moveStops(w, walls).find((s) => s.kind === "line" && s.wall_id === x.wall_id);
  const n = outward(w, walls), mid = [(x.start[0] + x.end[0]) / 2, (x.start[1] + x.end[1]) / 2];
  const d = Math.round(((mid[0] - w.start[0]) * n[0] + (mid[1] - w.start[1]) * n[1]) * 1000) / 1000;
  return fitMove(w, d, walls, { d, kind: line ? "line" : "align", wall_id: x.wall_id });
}

/** 고른 벽 w를 옮길 자리 (지예: 옮길 벽을 고른 뒤 어디로 옮길지 누르면 그리로). 마우스를 올린 곳·누른 곳이 같은 답을 낸다.
 *  {wall}: 나란한 벽이면 그 줄까지 → {act: "move", d, stop}, 나란하지 않거나 같은 줄이면 그 벽을 고른다 → {act: "pick", wall_id}
 *  {point}: 바닥 자리까지 (가까운 벽 줄·면엔 붙는다) → {act: "move", d, stop}. 고른 벽 자신이나 제자리면 null */
export function moveTarget(w, { wall = null, point = null } = {}, walls) {
  if (wall) {
    if (wall.wall_id === w.wall_id) return null;
    const a = alignMove(w, wall, walls);
    return a && Math.abs(a.d) >= 0.001 ? { act: "move", ...a } : { act: "pick", wall_id: wall.wall_id };
  }
  if (!point) return null;
  const s = snapMove(w, pullDistance(w, point, walls), walls), r = fitMove(w, s.d, walls, s.stop);
  return Math.abs(r.d) >= 0.001 ? { act: "move", d: Math.round(r.d * 1000) / 1000, stop: r.stop } : null;
}

/** 바깥쪽으로 d 옮긴 벽과 따라 늘고 준 옆 벽 [{wall_id, start, end, gone, moved}] (3D 미리 보기) */
export function movedWalls(w, d, walls) {
  const [nx, nz] = outward(w, walls), r = (v) => Math.round(v * 1000) / 1000;
  const shift = (p) => [r(p[0] + nx * d), r(p[1] + nz * d)];
  const out = [{ ...movedSeg(w, d, walls), wall_id: w.wall_id, moved: true, gone: false }];
  for (const { x, move } of followers(w, walls)) {
    const start = move === "end" ? x.start : shift(x.start), end = move === "start" ? x.end : shift(x.end);
    out.push({ wall_id: x.wall_id, start, end, moved: false, gone: Math.hypot(end[0] - start[0], end[1] - start[1]) < GONE_M });
  }
  return out;
}

// 창·문을 벽 따라 옮길 자리 (서버 worker/tidy.resize_opening offset_m과 같은 규칙): 벽 끝·닿은 벽 면·옆 문·창에서 5 cm 띄운다
const OP_GAP_M = 0.05;
const touchAt = (w, o) => { // 서버 tidy._touches: 벽 o가 벽 w에 닿거나 가로지르는 자리 (w 시작에서 m)
  const L = Math.hypot(w.end[0] - w.start[0], w.end[1] - w.start[1]);
  if (L < 1e-6) return [];
  const [ux, uz] = unit(w), tol = ((w.thickness_m || DEFAULT_T) + (o.thickness_m || DEFAULT_T)) / 2 + 0.02;
  const uv = (p) => { const dx = p[0] - w.start[0], dz = p[1] - w.start[1]; return [dx * ux + dz * uz, -dx * uz + dz * ux]; };
  const [[u1, v1], [u2, v2]] = [uv(o.start), uv(o.end)];
  if (Math.abs(v1) <= tol && Math.abs(v2) <= tol) return [];
  const out = Math.abs(v1) <= tol ? [u1] : Math.abs(v2) <= tol ? [u2] : v1 * v2 < 0 ? [u1 + (u2 - u1) * (-v1) / (v2 - v1)] : [];
  return out.filter((u) => u >= -tol && u <= L + tol);
};

// 창·문 op가 들어갈 수 있는 빈 칸들 [a, b] m (벽 끝·닿은 벽·옆 문·창에서 5 cm 앞까지. 서버 tidy._free와 같다)
function freeSpans(op, walls, openings) {
  const w = walls.find((x) => x.wall_id === op.wall_id);
  if (!w) return null;
  const L = Math.hypot(w.end[0] - w.start[0], w.end[1] - w.start[1]), blocked = [];
  for (const o of walls) if (o.wall_id !== w.wall_id) for (const u of touchAt(w, o)) { const h = (o.thickness_m || DEFAULT_T) / 2; blocked.push([u - h - OP_GAP_M, u + h + OP_GAP_M]); }
  for (const q of openings) if (q.wall_id === w.wall_id && q.opening_id !== op.opening_id) blocked.push([q.offset_m - OP_GAP_M, q.offset_m + q.width_m + OP_GAP_M]);
  const free = [];
  let cur = 0;
  for (const [a, b] of blocked.sort((p, q) => p[0] - q[0] || p[1] - q[1])) {
    if (a > cur) free.push([cur, Math.min(a, L)]);
    cur = Math.max(cur, b);
    if (cur >= L) break;
  }
  if (cur < L) free.push([cur, L]);
  return free;
}

/** 화면에 있는 문·창만: 지운 것(hidden_openings)은 벽으로 메운 자리라 넣고 옮길 자리를 셀 때 빈 칸으로 본다 (서버 hidden_aside와 같다) */
export function shownOpenings(openings, hidden) {
  const gone = new Set(hidden || []);
  return gone.size ? openings.filter((o) => !gone.has(o.opening_id)) : openings;
}

/** 창·문이 지금 있는 빈 칸 [a, b] m: 양 끝을 넓힐 수 있는 끝 (옆 문·창을 건너뛰지 않는다) */
export function openingSpan(op, walls, openings) {
  const free = freeSpans(op, walls, openings), mid = op.offset_m + op.width_m / 2;
  if (!free?.length) return null;
  return free.find(([a, b]) => a <= mid && mid <= b) || free.reduce((p, q) => (Math.min(Math.abs(q[0] - mid), Math.abs(q[1] - mid)) < Math.min(Math.abs(p[0] - mid), Math.abs(p[1] - mid)) ? q : p));
}

/** 창·문 op(offset_m·width_m)을 벽 따라 시작 자리 off로 옮길 때 실제로 갈 자리 (가장 가까운 빈자리, 없으면 null) */
export function slideOpening(op, off, walls, openings) {
  const free = freeSpans(op, walls, openings);
  if (!free) return null;
  let best = null;
  for (const [a, b] of free) {
    if (b - a <= 1e-6 || b - a + 1e-6 < op.width_m) continue;
    const at = Math.min(Math.max(off, a), b - op.width_m);
    if (best === null || Math.abs(at - off) < Math.abs(best - off)) best = at;
  }
  return best === null ? null : Math.round(best * 1000) / 1000;
}

/** 창·문 모드에서 새로 넣을 창·문 자리 (벽 시작에서 왼쪽 끝 m). 시선(o, d: 3D [x, y, z])이 벽 가운데 면과 만나는 곳을
 *  가운데로 두고, 벽 끝·옆 창·문은 slideOpening처럼 비켜선다. 벽과 나란히 보거나 들어갈 칸이 없으면 null */
export function newOpeningAt(w, o, d, width, walls, openings) {
  const L = Math.hypot(w.end[0] - w.start[0], w.end[1] - w.start[1]) || 1, u = [(w.end[0] - w.start[0]) / L, (w.end[1] - w.start[1]) / L], n = [-u[1], u[0]];
  const den = d[0] * n[0] + d[2] * n[1];
  if (Math.abs(den) < 1e-6) return null;
  const t = ((w.start[0] - o[0]) * n[0] + (w.start[1] - o[2]) * n[1]) / den;
  if (t <= 0) return null;
  const along = (o[0] + d[0] * t - w.start[0]) * u[0] + (o[2] + d[2] * t - w.start[1]) * u[1];
  return slideOpening({ opening_id: null, wall_id: w.wall_id, width_m: width }, along - width / 2, walls, openings);
}

const mmText = (v) => Math.round(v).toLocaleString("ko-KR");

/** 벽 옮기기 응답(서버 move_wall)에서 합친 것 안내. 합치지 않았으면 null (편집기·벽 확인 화면 같이 씀) */
export function mergedText(r) {
  // 바깥 테두리에 온 문은 서버가 없앤다 (지예 12-17: 도면 최외곽 벽엔 현관 말고 문이 있을 수 없다)
  const n = r?.dropped_doors?.length || 0, gone = n ? ` 바깥 벽이 된 자리의 문 ${n}개는 없앴어요 (현관문은 그대로)` : "";
  if (r?.absorbed?.length) return `벽을 나란한 벽 자리까지 옮겨 하나로 합쳤어요 (발코니 확장). 겹쳤던 벽의 ${n ? "창" : "문·창"}은 옮긴 벽에 남겼어요.${gone}`;
  if (r?.merged) return `벽을 나란한 벽까지 밀어 하나로 합쳤어요 (발코니 확장). 그 벽의 ${n ? "창" : "문·창"}은 새시로 옮겼어요.${gone}`;
  return n ? `벽을 옮겼어요.${gone}` : null;
}

/** 옮기기 안내 한 줄 (편집기·벽 확인 화면 같이 씀). d m, + 바깥쪽. stop = snapMove가 붙인 자리 */
export function moveNote(w, d, stop, walls) {
  if (Math.abs(d) < 0.001) return "";
  const head = `${d > 0 ? "바깥쪽" : "안쪽"}으로 ${mmText(Math.abs(d) * 1000)} mm`;
  if (stop?.kind === "line") {
    const x = walls.find((q) => q.wall_id === stop.wall_id);
    if (x && !covers(w, x)) return `${head} · 나란한 벽과 겹치는 자리는 이 벽 하나로 합쳐요. 그 벽의 문·창은 이 벽으로 와요`; // 서버 move_wall absorbed와 같다
    return `${head} · 나란한 벽과 겹쳐 하나로 합쳐요. 이 벽의 문·창은 그 벽으로 옮겨 가요`;
  }
  if (stop?.kind === "face") return `${head} · 나란한 벽에 맞닿아요`;
  if (stop?.kind === "align") return `${head} · 누른 벽과 줄을 맞춰요`;
  if (stop?.kind === "limit") return `${head} · 여기가 끝이에요 (더 옮기면 ${OUTLINE && stop.end === "max" && d > 0 && Math.abs(d - outlineReach(OUTLINE, w, outward(w, walls))) < 0.003 ? "집 바깥 벽을 넘어가요" : "옆 벽 끝을 넘어가요"})`;
  return head;
}

// 창 종류와 추천 묶음 (창 아래·높이 mm, top = 벽 위에서 50 mm 남긴 높이). 크기대로 = 폭·높이로 2짝·4짝을 고른다
export const WIN_STYLES = [["auto", "크기대로"], ["fixed", "고정·통창"], ["sliding2", "미닫이 2짝"], ["sliding4", "미닫이 4짝"]];
export const WIN_PRESETS = [
  { label: "거실 통창", style: "fixed", sill: 0, h: "top", w: 2400 },
  { label: "발코니 새시", style: "sliding4", sill: 0, h: "top", w: 3000 },
  { label: "일반 창", style: "sliding2", sill: 900, h: 1200, w: 1500 },
  { label: "작은 창", style: "sliding2", sill: 1200, h: 600, w: 600 },
];
/** 창이 올라갈 수 있는 높이 mm. room.json 벽(measured·scanned)이나 벽 확인 화면 벽(height_m) */
export const wallTopMm = (w) => Math.round(((w?.measured?.height_m || w?.scanned?.height_m || w?.height_m || 2.4) - 0.05) * 1000);
export const presetMm = (x, top) => ({ sill: x.sill, h: x.h === "top" ? top - x.sill : Math.min(x.h, top - x.sill) });
export const presetTitle = (x, top) => { const v = presetMm(x, top); return `창 아래 ${mmText(v.sill)} · 높이 ${mmText(v.h)} mm`; };

const MIN_LEN_MM = 300;

/** 벽 길이 양 끝: 끝마다 붙은 수직 벽 하나와, 그 벽을 옮겨 이 끝이 갈 수 있는 범위 (mm, 벽 시작에서).
 *  {a: 시작 끝, b: 끝 끝}. 끝마다 {wall_id, s: 그 벽 바깥쪽과 이 벽 방향의 부호, lo, hi}. 붙은 수직 벽이 없거나 둘 이상이면 null.
 *  끝은 이 벽의 문·창 5 cm 앞까지만, 벽은 300 mm는 남긴다 */
export function lengthEnds(w, walls, openings = []) {
  const L = Math.round(Math.hypot(w.end[0] - w.start[0], w.end[1] - w.start[1]) * 1000), u = unit(w);
  const ops = openings.filter((o) => o.wall_id === w.wall_id);
  const opLo = ops.length ? Math.round(Math.min(...ops.map((o) => o.offset_m)) * 1000) - OP_GAP_M * 1000 : L - MIN_LEN_MM;
  const opHi = ops.length ? Math.round(Math.max(...ops.map((o) => o.offset_m + o.width_m)) * 1000) + OP_GAP_M * 1000 : MIN_LEN_MM;
  const end = (at) => {
    const tol = (w.thickness_m || DEFAULT_T) + 0.05;
    const qs = walls.filter((q) => q.wall_id !== w.wall_id && Math.abs(unit(q)[0] * u[0] + unit(q)[1] * u[1]) < 0.3
      && touchAt(w, q).some((x) => Math.abs(x * 1000 - at) <= tol * 1000));
    if (qs.length !== 1) return null;
    const q = qs[0], n = outward(q, walls), s = Math.sign(n[0] * u[0] + n[1] * u[1]) || 1, r = moveRange(q, walls);
    const a = at + r.min * s * 1000, b = at + r.max * s * 1000;
    return { wall_id: q.wall_id, s, at, lo: Math.round(Math.min(a, b)), hi: Math.round(Math.max(a, b)) };
  };
  const a = end(0), b = end(L);
  if (a) a.hi = Math.min(a.hi, opLo, L - MIN_LEN_MM);
  if (b) b.lo = Math.max(b.lo, opHi, MIN_LEN_MM);
  return { a, b };
}

/** 끝 e(lengthEnds의 a 또는 b)를 벽 시작에서 pos mm 자리로: 옮길 벽과 거리(m, + 그 벽 바깥쪽) */
export const lengthMove = (w, e, pos) => ({ wall_id: e.wall_id, d: Math.round((pos - e.at) * e.s) / 1000 });
