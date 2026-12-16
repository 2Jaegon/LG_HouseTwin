// 도면 벽 확인 화면의 계산 (화면은 wallcheck.js). 좌표는 room.json과 같은 [x, z] m.
// 스냅: 벽 끝·모서리가 먼저, 그다음 벽 위. 둘째 점은 기존 벽과 나란하거나 직각으로 반듯하게(wallsnap.js).
import { straighten, snapStart } from "./wallsnap.js";
import { doorHang, isSliding } from "./walk.js";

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

export const OPENING_W = { door: 0.9, window: 1.2 }; // 넣을 때 폭 (m). 크기는 3D에서 바꾼다

const wallLen = (w) => dist(w.start, w.end);

/** 문·창이 벽 위에서 차지하는 두 끝 */
const REPLACE_M = 0.05; // 새로 넣은 문·창과 이만큼 넘게 겹친 원래 문·창은 바꾼다 (서버 wall_edit.py와 같다)

export function openingEnds(o, w) {
  const L = wallLen(w) || 1, at = (t) => [w.start[0] + ((w.end[0] - w.start[0]) * t) / L, w.start[1] + ((w.end[1] - w.start[1]) * t) / L];
  return [at(o.offset_m), at(o.offset_m + o.width_m)];
}

/** 벽 확인 화면에 문·창을 알아보게 더 그릴 것 (SVG): 여닫이문은 문짝과 열리는 호, 창은 가운데 유리 선. 트인 곳·미닫이는 없음.
 *  경첩·여는 쪽은 편집기 평면도(plan.js)와 같은 walk.doorHang (모르면 문 시작 쪽 경첩, 집 가운데 centre 쪽으로) */
export function openingSymbol(o, w, centre) {
  const [p1, p2] = openingEnds(o, w);
  if (o.type === "window") return `<line class="wc-glass" x1="${p1[0]}" y1="${p1[1]}" x2="${p2[0]}" y2="${p2[1]}"/>`;
  if (o.type !== "door" || isSliding(o)) return "";
  const { ends, n } = doorHang(o, p1, p2, centre), r = o.width_m / ends.length, dx = p2[0] - p1[0], dy = p2[1] - p1[1];
  const sweep = n[0] * dy - n[1] * dx > 0 ? 1 : 0, mid = [(p1[0] + p2[0]) / 2, (p1[1] + p2[1]) / 2];
  return ends.map((e) => {
    const h = e === "end" ? p2 : p1, to = ends.length === 2 ? mid : e === "end" ? p1 : p2, tip = [h[0] + n[0] * r, h[1] + n[1] * r];
    return `<path class="wc-swing" d="M ${h[0]} ${h[1]} L ${tip[0]} ${tip[1]} A ${r} ${r} 0 0 ${e === "end" ? 1 - sweep : sweep} ${to[0]} ${to[1]}"/>`;
  }).join("");
}

/** 문짝·여는 호(경첩에서 문 폭만큼의 부채꼴) 안을 누른 문. 그린 호 선 바깥을 살짝 눌러도 (SWING_PAD) */
const SWING_PAD = 0.05;
function hitSwing(p, ops, walls, centre) {
  const byId = Object.fromEntries(walls.map((w) => [w.id, w]));
  for (const o of ops) {
    const w = byId[o.wall];
    if (!w || o.type !== "door" || isSliding(o)) continue;
    const [p1, p2] = openingEnds(o, w), { ends, n } = doorHang(o, p1, p2, centre), r = o.width_m / ends.length;
    const mid = [(p1[0] + p2[0]) / 2, (p1[1] + p2[1]) / 2];
    for (const e of ends) {
      const h = e === "end" ? p2 : p1, to = ends.length === 2 ? mid : e === "end" ? p1 : p2, v = [p[0] - h[0], p[1] - h[1]];
      // 문짝 선 위를 눌러도 (선이 부채꼴 가장자리라 SWING_PAD만큼 넓게)
      if (Math.hypot(...v) <= r + SWING_PAD && v[0] * n[0] + v[1] * n[1] >= -SWING_PAD && v[0] * (to[0] - h[0]) + v[1] * (to[1] - h[1]) >= -SWING_PAD * r) return o;
    }
  }
  return null;
}

/** 벽을 고르는 곳(제거·확장)에서 누른 벽: 그린 벽을 바로 누르면 그 벽, 문짝·여는 호 안이면 그 문이 달린 벽,
 *  아니면 tol 안 가장 가까운 벽. ops는 화면에 그린 문·창(wall = 벽 id), centre는 문이 모르면 열리는 쪽 (openingSymbol과 같게) */
export function pickWall(p, walls, tol, { ops = [], centre = [0, 0] } = {}) {
  const on = hitWall(p, walls, 0);
  if (on) return on;
  const o = hitSwing(p, ops, walls, centre);
  return (o && walls.find((w) => w.id === o.wall)) || hitWall(p, walls, tol);
}

/** 누른 자리의 문·창: 빈칸(tol 안) 위거나 문짝·여는 호 안. 제거하기에서 벽/문/창 중 고르게 한다 (지예 12-16) */
export function pickOpening(p, ops, walls, tol, centre = [0, 0]) {
  return hitOpening(p, ops, walls, tol) || hitSwing(p, ops, walls, centre);
}

/** 누른 자리에서 tol(m) 안에 있는 가장 가까운 문·창. ops: {wall(벽 id), offset_m, width_m} */
export function hitOpening(p, ops, walls, tol) {
  const byId = Object.fromEntries(walls.map((w) => [w.id, w]));
  let best = null, gap = Infinity;
  for (const o of ops) {
    const w = byId[o.wall];
    if (!w) continue;
    const [a, b] = openingEnds(o, w);
    const d = wallDist(p, { start: a, end: b });
    if (d <= tol && d < gap) { best = o; gap = d; }
  }
  return best;
}

/** 지우기·그리기·문·창 넣고 빼기·되돌리기. 원래 벽·문은 그대로 두고 바꾼 것만 모은다. */
export function createEdit(walls) {
  const removed = new Set(), gone = new Set(), history = [];
  let added = [], ops = [], seq = 0, opSeq = 0;
  const standing = () => [...walls.filter((w) => !removed.has(w.id)), ...added];
  return {
    removed,
    gone,
    added: () => added,
    /** 지금 서 있는 벽 (남긴 원래 벽 + 그린 벽) */
    standing,
    /** 넣은 문·창 가운데 벽이 남아 있는 것 */
    openings: () => { const ids = new Set(standing().map((w) => w.id)); return ops.filter((o) => ids.has(o.wall)); },
    /** 벽 w의 점 p를 가운데로 문·창을 넣는다. 벽 끝을 넘으면 안으로 들인다. 벽이 짧으면 null.
     *  read(읽힌 문·창)나 넣은 문·창이 그 자리에 있으면 새로 넣은 것이 차지한다: 벽 따라 REPLACE_M 넘게 겹친 것은 뺀다 (지예, 2026-12-09).
     *  되돌리기 한 번에 원래대로 */
    putOpening(w, type, p, read = []) {
      const L = wallLen(w), width = OPENING_W[type];
      if (!width || L < width + 0.1) return null;
      const t = ((p[0] - w.start[0]) * (w.end[0] - w.start[0]) + (p[1] - w.start[1]) * (w.end[1] - w.start[1])) / (L || 1);
      const offset_m = Math.round(Math.min(Math.max(t - width / 2, 0), L - width) * 1000) / 1000;
      const o = { id: `op${++opSeq}`, wall: w.id, type, offset_m, width_m: width };
      const hit = (q) => q.wall === w.id && Math.min(q.offset_m + q.width_m, offset_m + width) - Math.max(q.offset_m, offset_m) > REPLACE_M;
      const was = ops, out = read.filter((q) => q.id && !gone.has(q.id) && hit(q)).map((q) => q.id);
      ops = [...ops.filter((q) => !hit(q)), o];
      out.forEach((id) => gone.add(id));
      history.push(() => { ops = was; out.forEach((id) => gone.delete(id)); });
      return o.id;
    },
    /** 넣은 문·창은 빼고, 읽힌 문·창은 빼기 ↔ 살리기 */
    toggleOpening(id) {
      const o = ops.find((x) => x.id === id);
      if (o) {
        ops = ops.filter((x) => x !== o);
        history.push(() => ops.push(o));
      } else if (gone.delete(id)) history.push(() => gone.add(id));
      else {
        gone.add(id);
        history.push(() => gone.delete(id));
      }
    },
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
    payload() {
      const live = this.openings(), body = (o) => ({ type: o.type, offset_m: o.offset_m, width_m: o.width_m });
      const mine = new Set(added.map((w) => w.id));
      const out = {
        remove: [...removed],
        add: added.map((w) => {
          const on = live.filter((o) => o.wall === w.id).map(body);
          return on.length ? { start: w.start, end: w.end, openings: on } : { start: w.start, end: w.end };
        }),
      };
      const onOld = live.filter((o) => !mine.has(o.wall)).map((o) => ({ wall_id: o.wall, ...body(o) }));
      if (onOld.length) out.openings = onOld;
      if (gone.size) out.remove_openings = [...gone];
      return out;
    },
    dirty() { return removed.size > 0 || added.length > 0 || gone.size > 0 || this.openings().length > 0; },
  };
}

/** 집 전체가 보이는 SVG viewBox. deg만큼 돌려 보여 줄 때의 테두리 (화면 = R(deg)·집) */
/** 평면 확대·축소: viewBox [x, y, w, h]를 k배로 (k < 1이면 크게). at(같은 좌표계)은 화면에서 제자리에 남는다.
 *  home(집 전체 보기)의 1/8 ~ 1.6배 폭 사이로만 */
export function zoomBox(view, home, k, at = null) {
  const [x, y, w, h] = view, c = at || { x: x + w / 2, y: y + h / 2 };
  const z = Math.min(Math.max(k, home[2] / 8 / w), (home[2] * 1.6) / w);
  return [c.x - (c.x - x) * z, c.y - (c.y - y) * z, w * z, h * z];
}

export function viewBox(walls, deg = 0, pad = 0.6) {
  const r = (deg * Math.PI) / 180, c = Math.cos(r), s = Math.sin(r);
  const pts = walls.flatMap((w) => [w.start, w.end]).map(([x, z]) => [c * x - s * z, s * x + c * z]);
  const xs = pts.map((p) => p[0]), zs = pts.map((p) => p[1]);
  const x0 = Math.min(...xs) - pad, z0 = Math.min(...zs) - pad;
  return [x0, z0, Math.max(...xs) + pad - x0, Math.max(...zs) + pad - z0];
}
