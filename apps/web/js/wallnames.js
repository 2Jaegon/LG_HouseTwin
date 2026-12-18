// 벽 이름: 방 이름 + 방향/역할 ("거실 위쪽 바깥벽", "거실·침실 사이 벽"). 화면을 건드리지 않는 계산만.
// 방향(위·아래·왼쪽·오른쪽)은 평면도에 그린 대로다 (viewDeg만큼 돌린 화면). 방 이름은 room.labels.
import { fmtMm } from "./measure.js";

const CELL = 0.1;                 // 방을 나누는 격자 한 칸 (m)
const BLOCK = 0.075;              // 벽이 칸을 막는 최소 반 두께: 격자 대각선으로 새지 않게
const SAMPLES = [0.15, 0.3, 0.5, 0.7, 0.85];
const DEEPER = [0.3, 0.6];        // 바깥벽 바로 안이 이름 없는 좁은 띠(발코니 창 밖 턱)면 이만큼 더 들어가 본다
const OUT = -1, WALL = -2, NONE = 0; // 칸 주인: 집 밖, 벽, 아무도. 1부터는 방 번호 + 1
const END_REACH = 0.08;           // 벽 끝이 다른 벽 면에서 이만큼 안이면 만난 것

export const wallLength = (w) => w.measured?.length_m ?? w.scanned.length_m;
export const wallTitle = (name, m) => `${name} (${fmtMm(m)})`;
/** 벽 이름 정보(wallNames의 한 칸) → "A부터 B까지". 끝에 만나는 벽이 없으면 열린 끝 */
export const wallSpan = ({ ends }) => `${ends[0] ?? "열린 끝"}부터 ${ends[1] ?? "열린 끝"}까지`;
/** 평면도에 처음부터 이름을 보이는 벽: 1.2 m 넘는 바깥벽과 3 m 넘는 긴 벽. 나머지는 올리거나 누를 때만 */
export const isMainWall = (exterior, lengthM) => (exterior && lengthM >= 1.2) || lengthM >= 3;

const turner = (deg) => {
  if (!deg) return (p) => p;
  const r = (deg * Math.PI) / 180, c = Math.cos(r), s = Math.sin(r);
  return ([x, y]) => [c * x - s * y, s * x + c * y];
};
// 위에서 아래, 왼쪽에서 오른쪽 (30 cm 안의 높이 차이는 같은 줄)
const reading = (a, b) => (Math.abs(a[1] - b[1]) > 0.3 ? a[1] - b[1] : a[0] - b[0]);

/** room.labels에 번호를 붙인다: 같은 이름이 여럿이면 화면 위·왼쪽부터 "침실 1", "침실 2". 영역 이름을 입은 이름표(withZoneNames)는 그대로 */
export function roomNames(room, viewDeg = 0) {
  const V = turner(viewDeg), labels = (room.labels || []).map((l) => ({ text: l.base ?? l.text, at: l.at, v: V(l.at), zoned: !!l.zoned }));
  const out = (room.labels || []).map((l) => ({ text: l.text, at: l.at }));
  const taken = new Set(out.filter((_, i) => labels[i].zoned).map((l) => l.text));
  for (const text of new Set(labels.map((l) => l.text))) {
    const same = labels.map((l, i) => i).filter((i) => labels[i].text === text);
    if (same.length < 2) continue;
    // 번호는 원래 이름표끼리 읽는 순서대로. 영역 이름을 입은 칸은 번호만 차지하고, 그 번호를 영역이 이미 쓰면 빈 번호로
    same.sort((a, b) => reading(labels[a].v, labels[b].v)).forEach((i, n) => {
      if (labels[i].zoned) return;
      let k = taken.has(`${text} ${n + 1}`) ? 1 : n + 1;
      while (taken.has(`${text} ${k}`)) k++;
      taken.add((out[i].text = `${text} ${k}`));
    });
  }
  return out;
}

const inside = ([x, y], poly) => { let c = false; for (let i = 0, j = poly.length - 1; i < poly.length; j = i++) { const [ax, ay] = poly[i], [bx, by] = poly[j]; if ((ay > y) !== (by > y) && x < ax + ((y - ay) * (bx - ax)) / (by - ay)) c = !c; } return c; };
const zoneMemo = new WeakMap(); // room → { 영역 모양·이름 열쇠: 입힌 room }

/** 영역 이름을 방 이름표에 입힌다. 서버가 영역을 만들 때 붙인 번호(오른쪽 위부터)와 이 파일의 번호(왼쪽 위부터)가 달라
 *  같은 방이 영역 창에선 '침실 2', 치수 재기에선 '침실 4'였다 (12-19 점검). 영역이 이름표 하나만 품으면 그 이름표를,
 *  여럿 품으면 영역 이름에서 번호를 뗀 것과 같은 이름표만 바꾼다. 같은 집·같은 영역이면 같은 객체를 돌려줘 wallNames 캐시가 산다 */
export function withZoneNames(room, zones) {
  const list = (zones || []).filter((z) => z?.name && (z.polygon_m || []).length >= 3);
  if (!list.length || !room.labels?.length) return room;
  const key = JSON.stringify(list.map((z) => [z.name, z.polygon_m]));
  const memo = zoneMemo.get(room) || new Map();
  if (memo.has(key)) return memo.get(key);
  const labels = room.labels.map((l) => {
    const z = list.find((z) => inside(l.at, z.polygon_m)
      && (room.labels.filter((m) => inside(m.at, z.polygon_m)).length === 1 || z.name.replace(/\s*\d+$/, "") === l.text));
    return z ? { ...l, text: z.name, base: l.text, zoned: true } : l;
  });
  const out = { ...room, labels };
  memo.set(key, out);
  zoneMemo.set(room, memo);
  return out;
}

/** 격자에서 벽을 막고, 방 이름 자리와 집 밖(테두리)에서 함께 번져 칸마다 주인을 정한다 */
function ownership(walls, seeds) {
  const xs = walls.flatMap((w) => [w.a[0], w.b[0]]), ys = walls.flatMap((w) => [w.a[1], w.b[1]]);
  const x0 = Math.min(...xs) - 0.6, y0 = Math.min(...ys) - 0.6;
  const nx = Math.ceil((Math.max(...xs) + 0.6 - x0) / CELL) + 1, ny = Math.ceil((Math.max(...ys) + 0.6 - y0) / CELL) + 1;
  const grid = new Int16Array(nx * ny);
  const index = ([x, y]) => {
    const i = Math.floor((x - x0) / CELL), j = Math.floor((y - y0) / CELL);
    return i >= 0 && j >= 0 && i < nx && j < ny ? j * nx + i : -1;
  };
  for (const w of walls) {
    const half = Math.max(w.half, BLOCK), dx = w.b[0] - w.a[0], dy = w.b[1] - w.a[1], L2 = dx * dx + dy * dy || 1;
    const i0 = Math.floor((Math.min(w.a[0], w.b[0]) - half - x0) / CELL), i1 = Math.ceil((Math.max(w.a[0], w.b[0]) + half - x0) / CELL);
    const j0 = Math.floor((Math.min(w.a[1], w.b[1]) - half - y0) / CELL), j1 = Math.ceil((Math.max(w.a[1], w.b[1]) + half - y0) / CELL);
    for (let j = Math.max(0, j0); j <= Math.min(ny - 1, j1); j++) for (let i = Math.max(0, i0); i <= Math.min(nx - 1, i1); i++) {
      const px = x0 + (i + 0.5) * CELL, py = y0 + (j + 0.5) * CELL;
      const t = Math.max(0, Math.min(1, ((px - w.a[0]) * dx + (py - w.a[1]) * dy) / L2));
      if (Math.hypot(px - w.a[0] - dx * t, py - w.a[1] - dy * t) <= half) grid[j * nx + i] = WALL;
    }
  }
  let front = [];
  const claim = (k, who) => { if (k >= 0 && grid[k] === NONE) { grid[k] = who; front.push(k); } };
  for (let i = 0; i < nx; i++) { claim(i, OUT); claim((ny - 1) * nx + i, OUT); }
  for (let j = 0; j < ny; j++) { claim(j * nx, OUT); claim(j * nx + nx - 1, OUT); }
  seeds.forEach((p, n) => claim(index(p), n + 1));
  while (front.length) {
    const next = [];
    for (const k of front) {
      const i = k % nx;
      for (const m of [i > 0 ? k - 1 : -1, i < nx - 1 ? k + 1 : -1, k - nx, k + nx]) {
        if (m >= 0 && m < nx * ny && grid[m] === NONE) { grid[m] = grid[k]; next.push(m); }
      }
    }
    front = next;
  }
  return (p) => { const k = index(p); return k < 0 ? OUT : grid[k]; };
}

const majority = (list) => {
  const count = new Map();
  for (const v of list) if (v !== NONE && v !== WALL) count.set(v, (count.get(v) || 0) + 1);
  return [...count].sort((a, b) => b[1] - a[1])[0]?.[0] ?? NONE;
};
const dirKo = ([x, y]) => (Math.abs(x) > Math.abs(y) ? (x > 0 ? "오른쪽" : "왼쪽") : y > 0 ? "아래쪽" : "위쪽");

const cache = new WeakMap(); // room → { 각도: 이름 }

/** {wall_id: { name, exterior, rooms: [맞닿은 방], ends: [왼쪽(위) 끝에서 만나는 벽 이름, 오른쪽(아래) 끝] }} */
export function wallNames(room, viewDeg = 0) {
  const made = cache.get(room) || {};
  if (made[viewDeg]) return made[viewDeg];
  const V = turner(viewDeg), rooms = roomNames(room, viewDeg);
  const walls = room.walls.map((w) => ({ id: w.wall_id, a: V(w.start), b: V(w.end), half: (w.thickness_m || 0.1) / 2 }));
  const owner = walls.length ? ownership(walls, rooms.map((r) => V(r.at))) : () => NONE;
  const found = walls.map((w) => {
    const dx = w.b[0] - w.a[0], dy = w.b[1] - w.a[1], L = Math.hypot(dx, dy) || 1;
    let n = [-dy / L, dx / L];
    if (n[1] < -1e-6 || (Math.abs(n[1]) <= 1e-6 && n[0] < 0)) n = [-n[0], -n[1]]; // n은 늘 아래(또는 오른쪽): 그린 방향과 상관없게
    const off = Math.max(w.half, BLOCK) + CELL;
    const side = (s, d = off) => majority(SAMPLES.map((t) => owner([w.a[0] + dx * t + n[0] * d * s, w.a[1] + dy * t + n[1] * d * s])));
    let first = side(-1), second = side(1); // 위(왼쪽) 쪽, 아래(오른쪽) 쪽
    const exterior = first === OUT || second === OUT;
    if (exterior && first <= 0 && second <= 0) {
      for (const d of DEEPER) {
        if (first === NONE) first = Math.max(side(-1, off + d), NONE);
        if (second === NONE) second = Math.max(side(1, off + d), NONE);
      }
    }
    const named = [[first, n], [second, [-n[0], -n[1]]]].filter(([who]) => who > 0) // [방, 그 방에서 본 벽 쪽]
      .map(([who, toWall]) => ({ room: rooms[who - 1].text, dir: dirKo(toWall) }));
    let base;
    if (!named.length) base = exterior ? "바깥벽" : "안쪽 벽";
    else if (exterior) base = `${named[0].room} ${named[0].dir} 바깥벽`;
    else if (named.length === 1) base = `${named[0].room} ${named[0].dir} 벽`;
    else base = named[0].room === named[1].room ? `${named[0].room} 안 칸막이` : `${named[0].room}·${named[1].room} 사이 벽`;
    const beside = [...new Set(named.map((x) => x.room))];
    return { ...w, base, plain: !named.length, exterior, rooms: beside, mid: [(w.a[0] + w.b[0]) / 2, (w.a[1] + w.b[1]) / 2] };
  });
  const out = {};
  for (const base of new Set(found.map((f) => f.base))) {
    const same = found.filter((f) => f.base === base).sort((a, b) => reading(a.mid, b.mid));
    same.forEach((f, n) => (out[f.id] = { name: same.length > 1 || f.plain ? `${base} ${n + 1}` : base, exterior: f.exterior, rooms: f.rooms }));
  }
  for (const w of found) {
    const ends = reading(w.a, w.b) <= 0 ? [w.a, w.b] : [w.b, w.a];
    out[w.id].ends = ends.map((p) => meets(p, w, found, out));
  }
  cache.set(room, { ...made, [viewDeg]: out });
  return out;
}

/** 끝점 p에서 만나는 다른 벽의 이름: 가로지르는 벽을 먼저, 없으면 이어지는 벽 */
function meets(p, self, walls, names) {
  const near = [];
  const ux = self.b[0] - self.a[0], uy = self.b[1] - self.a[1], U = Math.hypot(ux, uy) || 1;
  for (const w of walls) {
    if (w === self) continue;
    const dx = w.b[0] - w.a[0], dy = w.b[1] - w.a[1], L2 = dx * dx + dy * dy || 1;
    const t = Math.max(0, Math.min(1, ((p[0] - w.a[0]) * dx + (p[1] - w.a[1]) * dy) / L2));
    const d = Math.hypot(p[0] - w.a[0] - dx * t, p[1] - w.a[1] - dy * t);
    if (d > w.half + END_REACH) continue;
    const across = Math.abs(ux * dy - uy * dx) / (U * Math.sqrt(L2)); // 1 = 직각
    near.push({ id: w.id, across: across > 0.5, d, length: Math.sqrt(L2) });
  }
  near.sort((a, b) => b.across - a.across || a.d - b.d || b.length - a.length);
  return near.length ? names[near[0].id].name : null;
}
