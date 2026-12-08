// 도면 벽 확인 화면의 계산 (화면은 wallcheck.js). 좌표는 room.json과 같은 [x, z] m.
// 스냅: 벽 끝·모서리가 먼저, 그다음 벽 위. 둘째 점은 기존 벽과 나란하거나 직각으로 반듯하게(wallsnap.js).
import { straighten, snapStart } from "./wallsnap.js";

export const MIN_WALL_M = 0.2; // 서버(service_walls.py)와 같다
const SAME_M = 0.05;
const SLANT = 0.18; // 약 10°. 이보다 크게 벗어난 벽 끝을 누르면 비스듬한 벽을 그리려는 것

const dist = (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1]);
const mm = ([x, z]) => [Math.round(x * 1000) / 1000, Math.round(z * 1000) / 1000];

/** 점에서 벽 가운데 줄까지 거리 */
function wallDist(q, w) {
  const ex = w.end[0] - w.start[0], ez = w.end[1] - w.start[1], l2 = ex * ex + ez * ez || 1;
  const t = Math.max(0, Math.min(1, ((q[0] - w.start[0]) * ex + (q[1] - w.start[1]) * ez) / l2));
  return dist(q, [w.start[0] + ex * t, w.start[1] + ez * t]);
}

/** 누른 자리에서 tol(m) 안에 있는 가장 가까운 벽 (없으면 null) */
export function hitWall(p, walls, tol) {
  let best = null, gap = Infinity;
  for (const w of walls) {
    const d = wallDist(p, w);
    if (d <= Math.max(tol, (w.thickness_m || 0) / 2) && d < gap) { best = w; gap = d; }
  }
  return best;
}

/** 가리킨 점 p를 붙일 자리. from이 있으면 벽의 둘째 점. tol은 붙는 거리(m).
 *  → { point, kind: "end"(벽 끝) | "line"(벽 위) | "align"(다른 끝과 줄 맞춤) | "free" } */
export function snapPoint(p, walls, { from = null, tol = 0.25 } = {}) {
  const ends = walls.flatMap((w) => [w.start, w.end]).filter((e) => !from || dist(e, from) > SAME_M);
  let end = null;
  for (const e of ends) if (dist(p, e) <= tol && (!end || dist(p, e) < dist(p, end))) end = e;
  const atEnd = () => ({ point: [end[0], end[1]], kind: "end" });
  if (!from) {
    if (end) return atEnd();
    const q = snapStart(p, walls, tol);
    return { point: q, kind: q === p ? "free" : "line" };
  }
  const q = straighten(from, p, walls);
  const len = dist(from, q);
  if (len < 1e-6) return end ? atEnd() : { point: q, kind: "free" };
  const u = [(q[0] - from[0]) / len, (q[1] - from[1]) / len];
  const along = (e) => (e[0] - from[0]) * u[0] + (e[1] - from[1]) * u[1];
  const aside = (e) => Math.abs((e[0] - from[0]) * -u[1] + (e[1] - from[1]) * u[0]);
  // 벽 끝을 눌렀을 때: 반듯한 줄 위(몇 cm 안)이거나 일부러 비스듬히 간 것이면 그 끝으로. 살짝 어긋난 것은 직각을 지킨다
  if (end && (aside(end) <= SAME_M || aside(end) > Math.abs(along(end)) * SLANT)) return atEnd();
  if (walls.some((w) => wallDist(q, w) < 0.005)) return { point: q, kind: "line" };
  const want = along(p);
  let best = null;
  for (const e of ends) {
    const t = along(e);
    if (t > SAME_M && Math.abs(t - want) <= tol && (best === null || Math.abs(t - want) < Math.abs(best - want))) best = t;
  }
  return best === null ? { point: q, kind: "free" } : { point: [from[0] + u[0] * best, from[1] + u[1] * best], kind: "align" };
}

/** 지우기·그리기·되돌리기. 원래 벽은 그대로 두고 지울 것과 새로 그린 것만 모은다. */
export function createEdit(walls) {
  const removed = new Set(), history = [];
  let added = [], seq = 0;
  return {
    removed,
    added: () => added,
    /** 지금 서 있는 벽 (남긴 원래 벽 + 그린 벽) */
    standing: () => [...walls.filter((w) => !removed.has(w.id)), ...added],
    toggle(id) {
      const i = added.findIndex((w) => w.id === id);
      if (i >= 0) {
        const [w] = added.splice(i, 1);
        history.push(() => added.splice(i, 0, w));
      } else if (removed.delete(id)) history.push(() => removed.add(id));
      else {
        removed.add(id);
        history.push(() => removed.delete(id));
      }
    },
    /** 새 벽의 id. 너무 짧으면 null */
    add(a, b) {
      const start = mm(a), end = mm(b);
      if (dist(start, end) < MIN_WALL_M) return null;
      const w = { id: `new${++seq}`, start, end, thickness_m: 0.1 };
      added.push(w);
      history.push(() => { added = added.filter((x) => x !== w); });
      return w.id;
    },
    undo: () => history.pop()?.(),
    canUndo: () => history.length > 0,
    payload: () => ({ remove: [...removed], add: added.map((w) => ({ start: w.start, end: w.end })) }),
    dirty: () => removed.size > 0 || added.length > 0,
  };
}

/** 집 전체가 보이는 SVG viewBox. deg만큼 돌려 보여 줄 때의 테두리 (화면 = R(deg)·집) */
export function viewBox(walls, deg = 0, pad = 0.6) {
  const r = (deg * Math.PI) / 180, c = Math.cos(r), s = Math.sin(r);
  const pts = walls.flatMap((w) => [w.start, w.end]).map(([x, z]) => [c * x - s * z, s * x + c * z]);
  const xs = pts.map((p) => p[0]), zs = pts.map((p) => p[1]);
  const x0 = Math.min(...xs) - pad, z0 = Math.min(...zs) - pad;
  return [x0, z0, Math.max(...xs) + pad - x0, Math.max(...zs) + pad - z0];
}
