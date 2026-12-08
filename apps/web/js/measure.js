// 벽 길이 재기: 넣은 글자를 길이로 읽고, 입력 카드 자리를 잡는다. 화면을 건드리지 않는 계산만.

const UNITS = [0.001, 0.01, 1]; // mm, cm, m
const NEAR = 0.2;               // 스캔 길이와 이 비율 안이면 그 단위로 넣은 것으로 본다

/** 넣은 글자 → 길이(m). 칸은 mm지만 줄자 눈금대로 cm·m로 넣어도 스캔 길이에 가까운 단위로 읽는다. 못 읽으면 null */
export function readLength(text, scanM) {
  const t = String(text ?? "").replace(/[,\s]/g, "").replace(/(mm|cm|m)$/i, "");
  if (!/^\d+(\.\d+)?$/.test(t)) return null;
  const n = parseFloat(t);
  if (!(n > 0)) return null;
  const fits = UNITS.map((u) => n * u).filter((m) => Math.abs(m - scanM) <= NEAR * scanM);
  const m = fits.length ? fits.reduce((a, b) => (Math.abs(a - scanM) <= Math.abs(b - scanM) ? a : b)) : n * UNITS[0];
  return Math.round(m * 1000) / 1000;
}

export const fmtMm = (m) => Math.round(m * 1000).toLocaleString("ko-KR");

/** 벽 발치(화면 좌표, 3D 칸 기준) 바로 아래에 카드를 둔다. 아래가 모자라면 위로, 옆은 칸 안으로 */
export function cardSpot([x, y], stage, card, pad = 8, gap = 18) {
  const left = Math.round(Math.min(Math.max(x - card.width / 2, pad), stage.width - card.width - pad));
  const below = y + gap;
  const top = below + card.height <= stage.height - pad ? below : Math.max(pad, y - gap - card.height);
  return { left, top: Math.round(top) };
}

// ---------- 두 점 재기: 평면 좌표(m), 줄자를 대듯 벽 면과 모서리에 붙는다 ----------
export const distanceMm = (a, b) => Math.round(Math.hypot(b[0] - a[0], b[1] - a[1]) * 1000);

/** 점 p가 벽 몸통 속인가 (면 위는 속이 아니다) */
const buried = (p, w) => {
  const t = ((p[0] - w.a[0]) * w.u[0] + (p[1] - w.a[1]) * w.u[1]);
  const off = Math.abs((p[0] - w.a[0]) * -w.u[1] + (p[1] - w.a[1]) * w.u[0]);
  return t > -1e-6 && t < w.length + 1e-6 && off < w.half - 1e-6;
};

/** 벽 → 붙을 자리: 벽마다 두 면(선분)과, 두 면이 만나는 모서리·바깥으로 드러난 면 끝 */
export function snapGeometry(walls) {
  const bars = walls.map((w) => {
    const dx = w.end[0] - w.start[0], dy = w.end[1] - w.start[1], length = Math.hypot(dx, dy) || 1;
    return { id: w.wall_id, a: w.start, u: [dx / length, dy / length], length, half: (w.thickness_m || 0.1) / 2 };
  });
  const open = (p) => !bars.some((w) => buried(p, w)); // 다른 벽 속에 숨은 곳은 줄자가 못 닿는다
  const faces = [];
  for (const w of bars) for (const side of [1, -1]) {
    const a = [w.a[0] - w.u[1] * w.half * side, w.a[1] + w.u[0] * w.half * side];
    faces.push({ id: w.id, a, u: w.u, length: w.length, half: w.half });
  }
  const at = (f, t) => [f.a[0] + f.u[0] * t, f.a[1] + f.u[1] * t];
  const corners = [];
  for (const f of faces) for (const t of [0, f.length]) { const p = at(f, t); if (open(p)) corners.push({ p, id: f.id }); }
  for (let i = 0; i < faces.length; i++) for (let j = i + 1; j < faces.length; j++) {
    const f = faces[i], g = faces[j], cross = f.u[0] * g.u[1] - f.u[1] * g.u[0];
    if (Math.abs(cross) < 0.5) continue; // 나란하거나 거의 나란한 면은 모서리가 아니다
    const dx = g.a[0] - f.a[0], dy = g.a[1] - f.a[1];
    const t = (dx * g.u[1] - dy * g.u[0]) / cross, s = (dx * f.u[1] - dy * f.u[0]) / cross;
    const reach = (v, e, other) => v > -other - 1e-6 && v < e.length + other + 1e-6; // 상대 벽 반 두께만큼 늘여 만나는 것까지
    if (!reach(t, f, g.half) || !reach(s, g, f.half)) continue;
    const p = at(f, t);
    if (open(p)) corners.push({ p, id: f.id });
  }
  return { faces, corners, open };
}

/** p에서 tol(m) 안의 붙을 자리: 모서리 먼저, 다음 벽 면. from(첫 점)이 있으면 그 점에서 곧게 닿는 면 위 자리를 쓴다.
 *  → { point, wall_id, kind: "corner" | "face" | "free" } */
export function snapPoint(p, geo, tol, from = null) {
  const dist = (q) => Math.hypot(q[0] - p[0], q[1] - p[1]);
  const corner = geo.corners.filter((c) => dist(c.p) <= tol).sort((a, b) => dist(a.p) - dist(b.p))[0];
  if (corner) return { point: corner.p, wall_id: corner.id, kind: "corner" };
  let best = null;
  const offer = (q, id) => { if (dist(q) <= tol && geo.open(q) && (!best || dist(q) < dist(best.point))) best = { point: q, wall_id: id, kind: "face" }; };
  const foot = (f, q) => {
    const t = (q[0] - f.a[0]) * f.u[0] + (q[1] - f.a[1]) * f.u[1];
    return t < -1e-6 || t > f.length + 1e-6 ? null : [f.a[0] + f.u[0] * t, f.a[1] + f.u[1] * t];
  };
  for (const f of geo.faces) { const q = foot(f, p); if (q) offer(q, f.id); }
  if (!best) return { point: p, wall_id: null, kind: "free" };
  if (from) {
    const face = geo.faces.find((f) => f.id === best.wall_id && foot(f, best.point)
      && Math.hypot(...foot(f, best.point).map((v, i) => v - best.point[i])) < 1e-9);
    const straight = face && foot(face, from);
    if (straight && dist(straight) <= tol && geo.open(straight)) return { point: straight, wall_id: best.wall_id, kind: "face" };
  }
  return best;
}
