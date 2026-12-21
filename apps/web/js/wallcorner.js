// 벽 꼭짓점 메우기. 서버 worker/wall_gaps.py corner_fill·end_grow와 같은 규칙 (순수 계산, 단위 m).
// 벽은 가운데 줄 + 두께라 ㄱ자로 만나면 바깥 귀퉁이가 비어 보인다. 한쪽 벽을 상대 벽 바깥 면까지 늘여 그린다 (저장한 벽 길이는 그대로).
const TOUCH_M = 0.001, SQUARE = 0.5, MEET_M = 0.005;

/** 위에서 본 벽 한 장: 시작점, 방향, 길이, 두께 반, 높이 */
export function slab(id, a, b, half, height = 0) {
  const L = Math.hypot(b[0] - a[0], b[1] - a[1]);
  return L < 1e-9 ? null : { id, x: a[0], y: a[1], ux: (b[0] - a[0]) / L, uy: (b[1] - a[1]) / L, length: L, half, height };
}

/** 직접 그린 벽 배치(decor:wall): center_xz, yaw_rad(벽 방향 + 90°), size_m [길이, 높이, 두께] */
export function slabOfPlacement(p) {
  const [L, H, T] = p.size_m, a = p.yaw_rad - Math.PI / 2, ux = Math.cos(a), uy = Math.sin(a), [cx, cy] = p.center_xz;
  return slab(p.placement_id, [cx - (ux * L) / 2, cy - (uy * L) / 2], [cx + (ux * L) / 2, cy + (uy * L) / 2], T / 2, H);
}

const local = (s, p) => { const dx = p[0] - s.x, dy = p[1] - s.y; return [dx * s.ux + dy * s.uy, -dx * s.uy + dy * s.ux]; };
const dist = (s, p) => { const [u, v] = local(s, p); return Math.hypot(Math.max(-u, 0, u - s.length), Math.max(Math.abs(v) - s.half, 0)); };
const endOf = (s, i) => (i ? [s.x + s.ux * s.length, s.y + s.uy * s.length] : [s.x, s.y]);
const sliver = (a, b) => a.length < 2 * b.half || b.length < 2 * a.half;

/** ㄱ자로 만나는 두 벽 끝: [a, a 끝, b, b 끝, 바깥 귀퉁이, ta, tb, k] (wall_gaps._corners) */
function* corners(slabs) {
  for (let n = 0; n < slabs.length; n++) for (let m = n + 1; m < slabs.length; m++) {
    const a = slabs[n], b = slabs[m], sin = a.ux * b.uy - a.uy * b.ux;
    if (Math.abs(sin) < SQUARE) continue;
    for (const i of [0, 1]) for (const j of [0, 1]) {
      const pa = endOf(a, i), pb = endOf(b, j);
      const da = i ? [a.ux, a.uy] : [-a.ux, -a.uy], db = j ? [b.ux, b.uy] : [-b.ux, -b.uy];
      const det = da[0] * -db[1] + db[0] * da[1], rx = pb[0] - pa[0], ry = pb[1] - pa[1];
      const ta = (rx * -db[1] + db[0] * ry) / det, tb = (da[0] * ry - da[1] * rx) / det, k = 1 / Math.abs(sin);
      if (!(-b.half * k - TOUCH_M <= ta && ta <= b.half * k + TOUCH_M && -a.half * k - TOUCH_M <= tb && tb <= a.half * k + TOUCH_M)) continue;
      const c = [pa[0] + da[0] * ta, pa[1] + da[1] * ta];
      const x = [c[0] + da[0] * b.half * k + db[0] * a.half * k, c[1] + da[1] * b.half * k + db[1] * a.half * k];
      yield [a, i, b, j, x, ta, tb, k];
    }
  }
}

/** 빈 귀퉁이마다 한쪽 벽을 상대 벽 바깥 면까지: {벽 id: [start 쪽, end 쪽]} (wall_gaps.corner_fill) */
export function cornerGrow(slabs) {
  slabs = slabs.filter(Boolean);
  const grow = {};
  for (const [a, i, b, j, x, ta, tb, k] of corners(slabs)) {
    if (Math.min(...slabs.map((o) => dist(o, x))) <= TOUCH_M) continue;
    const ea = ta + b.half * k, eb = tb + a.half * k;
    let first;
    if (Math.abs(ta) <= MEET_M && Math.abs(tb) <= MEET_M) first = a.height > b.height || (a.height === b.height && a.half >= b.half);
    else if (sliver(a, b)) continue;
    else first = ea < eb || (ea === eb && a.half >= b.half);
    const [s, e, more] = first ? [a, i, ea] : [b, j, eb];
    if (more <= TOUCH_M) continue;
    const g = (grow[s.id] ??= [0, 0]);
    g[e] = Math.max(g[e], more);
  }
  return grow;
}

/** 직접 그린 벽 끝이 다른 벽 몸 안(ㄱ·T자)이면 그 벽 먼 쪽 면까지 늘일 길이 [start 쪽, end 쪽] (wall_gaps.end_grow) */
export function endGrow(s, others) {
  const out = [0, 0];
  for (const e of [0, 1]) {
    const p = endOf(s, e), d = e ? [s.ux, s.uy] : [-s.ux, -s.uy];
    for (const o of others) {
      if (!o || o.id === s.id) continue;
      const nd = -o.uy * d[0] + o.ux * d[1];
      if (Math.abs(nd) < SQUARE || dist(o, p) > TOUCH_M) continue;
      out[e] = Math.max(out[e], (Math.sign(nd) * o.half - local(o, p)[1]) / nd);
    }
  }
  return out;
}
