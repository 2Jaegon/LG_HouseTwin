// 영역(주방·거실·베란다…) 화면용 작은 도움 함수. 규칙은 서버(recommender/areas.py)가 정하고 여기서는 글자만 고른다.

// 화면에 나오는 차례 그대로. 방·드레스룸은 침실처럼, 식당은 주방처럼, 세탁실은 다용도실처럼 자리를 찾는다 (서버 PARENT)
export const PURPOSE = { kitchen: "주방", dining: "식당", living: "거실", bedroom: "침실", room: "방", dressroom: "드레스룸", bathroom: "욕실",
  utility: "다용도실", laundry: "세탁실", entrance: "현관", veranda: "베란다", other: "기타" };
/** 용도별 영역 색. 평면도(style.css .plan .zone.*)와 같은 값이라 3D 바닥과 평면도 색이 맞는다 */
export const ZONE_HEX = { kitchen: "#a50034", dining: "#c0573a", living: "#2a6fb0", bedroom: "#8a6bb8", room: "#a88fd6", dressroom: "#b0608f", bathroom: "#3aa3c2",
  utility: "#3f8f8a", laundry: "#2c6e66", entrance: "#b07a3a", veranda: "#8c8a84", other: "#5d8a3a" };
const PARENT = { room: "bedroom", dressroom: "bedroom", dining: "kitchen", laundry: "utility" };
/** 추천·비교에서 보는 큰 용도 (방 → 침실, 세탁실 → 다용도실). 서버 recommender/areas.py kind_of와 같다 */
export const kindOf = (p) => PARENT[p] || p;

/** 영역 이름: 따로 붙인 이름이 없으면(서버가 용도 키를 이름으로 넣어 둔다) 용도 이름 */
/** 용도를 바꿀 때 보낼 새 이름. 이름이 용도 그대로(주방·주방 2·kitchen)면 새 용도로 (번호는 두고), 직접 붙인 이름이면 null(그대로) */
export function nameForPurpose(z, next) {
  const [, base, n] = (z.name || "").match(/^(.*?)\s*(\d+)?$/);
  if (z.name && z.name !== z.purpose && base !== PURPOSE[z.purpose]) return null;
  return n ? `${PURPOSE[next] || next} ${n}` : next;
}
export const zoneName = (z) => (!z.name || z.name === z.purpose ? PURPOSE[z.purpose] || z.purpose : z.name);

/** 배치하기 결과 알림 한 줄. what = '냉장고를', area = auto-place 응답의 {kind, name, missed}. 예전 서버(area 없음)는 예전 문구 */
export function placedText(what, area) {
  const tail = "위에 뜬 메뉴로 옮기거나 돌릴 수 있어요";
  if (area?.kind === "in" && area.name) return `${area.name}에 놓았어요. ${tail}`;
  if (area?.missed) return `${area.missed} 영역에 자리가 없어 다른 곳에 놓았어요`;
  return `${what} 공간에 놓았어요. ${tail}`;
}

/** 배치하기 미리 보기 한 줄: 어디에 어떻게 놓일지. area = auto-spot 응답의 {kind, name, missed}, how = 응답의 how */
const HOW = { hang: "벽에 걸게요", top: "상판 위에 놓을게요", bay: "장 줄 안에 넣을게요", wall: "벽 쪽에 놓을게요", free: "빈 곳에 놓을게요" };
export function spotText(area, how) {
  const what = HOW[how];
  if (!what) return "놓을 자리를 찾았어요";
  if (area?.kind === "in" && area.name) return `${area.name} ${what}`;
  if (area?.missed) return `${area.missed} 영역에 자리가 없어 다른 ${what}`;
  return what;
}

/** 방·영역을 눌렀을 때 고를 것. 다른 것은 그것, 이미 고른 것이나 빈 곳(id 없음)은 풀기(null) */
export const pickAgain = (cur, id) => (id && id !== cur ? id : null);

/** 다각형 가운데(꼭짓점 평균). 이름표 자리 */
export function centroid(poly) {
  const n = poly.length || 1;
  return [poly.reduce((a, p) => a + p[0], 0) / n, poly.reduce((a, p) => a + p[1], 0) / n];
}

/** 영역 이름표 자리. 가운데가 영역 밖(ㄷ·ㄱ자처럼 오목한 곳)이면 가운데 높이의 가로줄에서 영역 안 가장 긴 구간 가운데 */
export function labelAt(poly) {
  const c = centroid(poly);
  if (inPoly(c, poly)) return c;
  const xs = [];
  poly.forEach(([ax, ay], i) => { const [bx, by] = poly[(i + 1) % poly.length]; if ((ay > c[1]) !== (by > c[1])) xs.push(ax + ((c[1] - ay) * (bx - ax)) / (by - ay)); });
  xs.sort((a, b) => a - b);
  let best = null;
  for (let i = 0; i + 1 < xs.length; i += 2) if (!best || xs[i + 1] - xs[i] > best[1] - best[0]) best = [xs[i], xs[i + 1]];
  return best ? [(best[0] + best[1]) / 2, c[1]] : c;
}

/** 가운데가 빠진 영역은 서버가 바깥 테두리와 구멍을 폭 없는 다리(같은 줄을 갔다 오는 두 변)로 이어 한 고리로 준다.
 *  그릴 때는 다리를 빼고 테두리 고리들로 나눈다 (fill-rule evenodd). 다리가 없으면 [poly] 그대로 */
export function zoneRings(poly) {
  const key = (p) => `${p[0]},${p[1]}`;
  const edges = poly.map((p, i) => [p, poly[(i + 1) % poly.length]]).filter(([a, b]) => key(a) !== key(b));
  const all = new Set(edges.map(([a, b]) => `${key(a)}>${key(b)}`));
  const keep = edges.filter(([a, b]) => !all.has(`${key(b)}>${key(a)}`));
  if (keep.length === edges.length) return [poly];
  const from = new Map();
  for (const e of keep) from.set(key(e[0]), [...(from.get(key(e[0])) || []), e]);
  const rings = [];
  for (const start of keep) {
    if (start.used) continue;
    const ring = [];
    for (let e = start; e && !e.used; e = (from.get(key(e[1])) || []).find((n) => !n.used)) { e.used = true; ring.push(e[0]); }
    if (ring.length >= 3) rings.push(ring);
  }
  return rings;
}

/** 점을 찍는 중인 영역: 첫 점 가까이(tol m)나 마지막 점 바로 위(lastTol m)를 다시 누르면 닫는다. 꼭짓점 3개 이상일 때만 */
export const closesAt = (pts, at, tol = 0.3, lastTol = 0) => {
  if (pts.length < 3) return false;
  const near = (p, t) => Math.hypot(at[0] - p[0], at[1] - p[1]) <= t;
  return near(pts[0], tol) || near(pts[pts.length - 1], lastTol);
};

/** 영역 꼭짓점 찍기 도움. p = 누른 자리 [x, y] m. 먼저 맞는 것 하나:
 *  벽 끝·다른 영역 꼭짓점(end) > 앞 점·첫 점과 수평·수직(align, 안내선 guides) > 벽 위(line) > 10 cm 격자(grid).
 *  free(Alt를 누른 채)면 그대로. tol = 붙는 거리(m) */
export function snapZonePoint(p, { walls = [], zones = [], draft = [], tol = 0.2, free = false, step = 0.1 } = {}) {
  const r3 = (v) => +v.toFixed(3), grid = (v) => r3(Math.round(v / step) * step);
  if (free) return { point: p, kind: "free", guides: [] };
  const d = (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1]);
  let end = null;
  for (const e of [...walls.flatMap((w) => [w.start, w.end]), ...zones.flatMap((z) => z.polygon_m || [])]) {
    if (d(p, e) <= tol && (!end || d(p, e) < d(p, end))) end = e;
  }
  if (end) return { point: [end[0], end[1]], kind: "end", guides: [] };
  const refs = draft.length ? [draft[draft.length - 1], draft[0]] : [];
  const guides = [];
  const lock = (i, axis) => {
    let best = null;
    for (const r of refs) if (Math.abs(p[i] - r[i]) <= tol && (!best || Math.abs(p[i] - r[i]) < Math.abs(p[i] - best[i]))) best = r;
    if (best) guides.push({ axis, value: best[i], from: best });
    return best ? best[i] : null;
  };
  const x = lock(0, "x"), y = lock(1, "y");
  if (x !== null || y !== null) return { point: [x ?? grid(p[0]), y ?? grid(p[1])], kind: "align", guides };
  let wall = null, foot = null;
  for (const w of walls) {
    const ex = w.end[0] - w.start[0], ez = w.end[1] - w.start[1], l2 = ex * ex + ez * ez || 1;
    const t = Math.max(0, Math.min(1, ((p[0] - w.start[0]) * ex + (p[1] - w.start[1]) * ez) / l2));
    const q = [w.start[0] + ex * t, w.start[1] + ez * t];
    if (d(p, q) <= tol && (!foot || d(p, q) < d(p, foot))) { wall = w; foot = q; }
  }
  if (wall) {
    const flat = Math.abs(wall.end[1] - wall.start[1]) < 1e-6, upright = Math.abs(wall.end[0] - wall.start[0]) < 1e-6;
    return { point: [flat ? grid(foot[0]) : r3(foot[0]), upright ? grid(foot[1]) : r3(foot[1])], kind: "line", guides: [] };
  }
  return { point: [grid(p[0]), grid(p[1])], kind: "grid", guides: [] };
}

/** 영역 꺾이는 곳 직각 보정 (서버 core/zone_square.py와 같은 규칙). 집 벽 방향(가장 많은 벽 방향과 그 직각)에서
 *  tolDeg 안쪽으로 어긋난 변만 그 방향으로 펴고, 꼭짓점은 이웃 두 변이 만나는 점으로 다시 구한다. 많이 기운 변은 그대로.
 *  고칠 변이 없으면 받은 배열을 그대로 돌려준다 */
export function squareZone(poly, walls = [], tolDeg = 3) {
  const n = poly.length;
  if (n < 3) return poly;
  let s = 0, c = 0;
  for (const w of walls) {
    const dx = w.end[0] - w.start[0], dy = w.end[1] - w.start[1], L = Math.hypot(dx, dy), t = 4 * Math.atan2(dy, dx);
    s += L * Math.sin(t); c += L * Math.cos(t);
  }
  const base = s || c ? Math.atan2(s, c) / 4 : 0, Q = Math.PI / 2, tol = (tolDeg * Math.PI) / 180;
  const off = (phi) => ((((phi - base + Q / 2) % Q) + Q) % Q) - Q / 2;
  let edges = poly.map((a, i) => {
    const b = poly[(i + 1) % n], phi = Math.atan2(b[1] - a[1], b[0] - a[0]), d = off(phi);
    return { a, b, th: Math.abs(d) <= tol ? phi - d : null, moving: Math.abs(d) > 1e-9 && Math.abs(d) <= tol };
  });
  if (!edges.some((e) => e.moving)) return poly;
  for (let merged = true; merged && edges.length > 3;) { // 같은 축으로 펴는 이웃 변 둘은 한 변으로
    merged = false;
    for (let i = 0; i < edges.length; i++) {
      const e = edges[i], j = (i + 1) % edges.length, f = edges[j];
      if (e.th !== null && f.th !== null && Math.abs(Math.sin(e.th - f.th)) < 1e-9) {
        edges[i] = { ...e, b: f.b, moving: e.moving || f.moving };
        edges = edges.filter((_, k) => k !== j);
        merged = true;
        break;
      }
    }
  }
  const m = edges.length;
  const lines = edges.map((e, i) => {
    if (e.th === null) return [e.a, [e.b[0] - e.a[0], e.b[1] - e.a[1]]];
    const prevStill = !edges[(i - 1 + m) % m].moving, nextStill = !edges[(i + 1) % m].moving;
    const at = prevStill ? e.a : nextStill ? e.b : [(e.a[0] + e.b[0]) / 2, (e.a[1] + e.b[1]) / 2];
    return [at, [Math.cos(e.th), Math.sin(e.th)]];
  });
  const r6 = (v) => Math.round(v * 1e6) / 1e6 + 0;
  return edges.map((e, i) => {
    const [p, u] = lines[(i - 1 + m) % m], [q, v] = lines[i], den = u[0] * v[1] - u[1] * v[0];
    if (Math.abs(den) < 1e-12) return [r6(e.a[0]), r6(e.a[1])];
    const t = ((q[0] - p[0]) * v[1] - (q[1] - p[1]) * v[0]) / den;
    return [r6(p[0] + u[0] * t), r6(p[1] + u[1] * t)];
  });
}

const inPoly = ([x, y], poly) => { let c = false; for (let i = 0, j = poly.length - 1; i < poly.length; j = i++) { const [ax, ay] = poly[i], [bx, by] = poly[j]; if ((ay > y) !== (by > y) && x < ax + ((y - ay) * (bx - ax)) / (by - ay)) c = !c; } return c; };
const polyArea = (poly) => Math.abs(poly.reduce((s, [x, y], i) => { const [nx, ny] = poly[(i + 1) % poly.length]; return s + x * ny - nx * y; }, 0)) / 2;
/** 바닥 누른 자리 p의 영역: 그린 영역(겹치면 작은 것)이 먼저, 없으면 벽으로 닫힌 방. { key, name, polygon } 또는 null */
export function areaAt(p, zones = [], rooms = []) {
  if (!p) return null;
  const z = zones.filter((q) => inPoly(p, q.polygon_m)).sort((a, b) => polyArea(a.polygon_m) - polyArea(b.polygon_m))[0];
  if (z) return { key: `zone:${z.zone_id}`, name: zoneName(z), polygon: z.polygon_m };
  const r = rooms.filter((q) => inPoly(p, q.polygon)).sort((a, b) => a.area_m2 - b.area_m2)[0];
  return r ? { key: `room:${r.room_id}`, name: r.name, polygon: r.polygon } : null;
}

/** 벽지·바닥 탭에서 p를 눌렀을 때 칠할 곳 (3D·평면도 공통): 그 자리가 든 곳 전체(겹치면 작은 것), 이미 고른 곳이면 푼다(null).
 *  밖을 누르면 고른 게 있을 때 null(풀기), 없으면 undefined(할 일 없음) */
export function paintPickAt(p, places = [], cur = null) {
  const r = p && places.filter((q) => inPoly(p, q.polygon)).sort((a, b) => a.area_m2 - b.area_m2)[0];
  if (r) return pickAgain(cur, r.room_id);
  return cur ? null : undefined;
}

/** 벽지·바닥을 칠할 곳. 영역을 그렸으면 그린 영역 그대로(벽면은 zone_sides), 없으면 벽으로 닫힌 방(GET /rooms의 rooms·sides).
 *  돌려줌 { places: [{room_id, name, polygon, area_m2, purpose?}], sides, zoned } (영역이면 room_id = zone_id) */
export function paintPlaces(rs = {}, zones = []) {
  const ok = zones.filter((z) => z.polygon_m?.length >= 3);
  if (!ok.length) return { places: rs.rooms || [], sides: rs.sides || {}, zoned: false };
  const places = ok.map((z) => ({ room_id: z.zone_id, name: zoneName(z), purpose: z.purpose, polygon: z.polygon_m, area_m2: polyArea(z.polygon_m) }));
  return { places: places.filter((p) => covered(p, places) < 0.5), sides: rs.zone_sides || {}, zoned: true };
}

/** 3D에 넘길 벽지·바닥·벽 색·문 톤 (viewer.setFinishes). 고객 편집기와 기사 화면이 같이 쓴다.
 *  scene = scene_state, fin = GET /api/finishes, rs = GET /rooms, zones = 그린 영역 */
export function finishLook(scene, fin = [], rs = {}, zones = []) {
  const byId = (id) => fin.find((f) => f.id === id);
  const out = Object.fromEntries(["wall", "floor"].map((k) => [k, byId(scene?.finish_ids?.[k]?.id)]).filter(([, f]) => f));
  if (scene?.wall_colors) out.wallColors = scene.wall_colors;
  if (scene?.materials?.door) out.doorTone = scene.materials.door;
  if (out.wall) out.wallTone = scene.finish_ids.wall.tone;
  if (out.floor) out.floorTone = scene.finish_ids.floor.tone;
  const { places, sides } = paintPlaces(rs, zones), shape = (rid) => places.find((q) => q.room_id === rid)?.polygon;
  const looks = (m) => Object.entries(m).map(([rid, v]) => [rid, byId(v.id) ? { finish: byId(v.id), tone: v.tone } : null]).filter(([rid, v]) => v && shape(rid));
  const rooms = Object.fromEntries(looks(scene?.room_finishes || {}).map(([rid, v]) => [rid, { ...v, polygon: shape(rid) }])); // 모양: 보는 들어 있는 방 벽지
  if (Object.keys(rooms).length) Object.assign(out, { rooms, sides });
  const floors = Object.fromEntries(looks(scene?.room_floors || {}).map(([rid, v]) => [rid, { ...v, polygon: shape(rid) }]));
  if (Object.keys(floors).length) out.floors = floors;
  return out;
}

/** 영역 p 넓이 가운데 그보다 작은 다른 영역들이 덮은 몫 (0~1). 20 cm 격자로 센다. 도면 이름으로 미리 만든 큰 영역 안에 주방·거실을 따로 그리면 큰 것은 칠할 곳에서 뺀다 */
function covered(p, all) {
  const others = all.filter((q) => q !== p && q.area_m2 < p.area_m2);
  if (!others.length) return 0;
  const xs = p.polygon.map((v) => v[0]), ys = p.polygon.map((v) => v[1]);
  let n = 0, hit = 0;
  for (let x = Math.min(...xs) + 0.1; x < Math.max(...xs); x += 0.2)
    for (let y = Math.min(...ys) + 0.1; y < Math.max(...ys); y += 0.2) {
      if (!inPoly([x, y], p.polygon)) continue;
      n += 1;
      if (others.some((q) => inPoly([x, y], q.polygon))) hit += 1;
    }
  return n ? hit / n : 0;
}

/** 벽지 칠할 방(GET /rooms)을 종류별로 묶는다. 방 대신 영역(paintPlaces, purpose가 있음)을 주면 그 용도로 묶는다. 영역을 지정한 방은 영역 이름·용도를 쓰고, 없으면 도면 이름(번호 뗀 것)으로.
 *  돌려줌 [{key, label, items: [{room_id, name, short}]}], 묶음은 PURPOSE 차례. short = 묶음 안에서 보일 짧은 이름 */
export function roomGroups(rooms, zones = []) {
  const inside = ([x, y], poly) => { let c = false; for (let i = 0, j = poly.length - 1; i < poly.length; j = i++) { const [ax, ay] = poly[i], [bx, by] = poly[j]; if ((ay > y) !== (by > y) && x < ax + ((y - ay) * (bx - ax)) / (by - ay)) c = !c; } return c; };
  const ok = zones.filter((z) => z.polygon_m?.length >= 3);
  const byLabel = Object.fromEntries(Object.entries(PURPOSE).map(([k, l]) => [l, k]));
  const groups = new Map();
  for (const r of rooms) {
    const c = centroid(r.polygon);
    const z = r.purpose ? null : ok.find((q) => inside(c, q.polygon_m)) || ok.find((q) => inside(centroid(q.polygon_m), r.polygon));
    const name = z ? zoneName(z) : r.name, base = name.replace(/\s*\d+$/, "");
    const key = byLabel[base] || (z ? z.purpose : r.purpose || base); // 이름이 용도 이름이면(예전에 '기타'로 만든 욕실 등) 이름 쪽으로
    if (!groups.has(key)) groups.set(key, { key, label: PURPOSE[key] || base, items: [] });
    groups.get(key).items.push({ room_id: r.room_id, name });
  }
  const order = Object.keys(PURPOSE), rank = (k) => (order.includes(k) ? order.indexOf(k) : order.length);
  return [...groups.values()].sort((a, b) => rank(a.key) - rank(b.key)).map((g) => {
    const same = g.items.length > 1 && g.items.every((i) => i.name.startsWith(g.label) && /^\s*\d+$/.test(i.name.slice(g.label.length)));
    return { ...g, items: g.items.map((i) => ({ ...i, short: same ? i.name.slice(g.label.length).trim() : i.name })) };
  });
}

/** 평면도에서 p 가까이(벽 면에서 tol m 안) 있는 벽 id, 없으면 null. 평면도 벽 선은 얇아서 벽 옆을 누르면 옆 영역이 골라졌다 (하우니 포인터, 12-21) */
export function wallNear(walls = [], p, tol) {
  let best = null, bd = Infinity;
  for (const w of walls) {
    const [ax, ay] = w.start, [bx, by] = w.end, dx = bx - ax, dy = by - ay, L2 = dx * dx + dy * dy || 1;
    const t = Math.max(0, Math.min(1, ((p[0] - ax) * dx + (p[1] - ay) * dy) / L2));
    const d = Math.hypot(p[0] - ax - t * dx, p[1] - ay - t * dy) - (w.thickness_m || 0.1) / 2;
    if (d <= tol && d < bd) { bd = d; best = w.wall_id; }
  }
  return best;
}
