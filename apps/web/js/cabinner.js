// 맞춤장 안쪽 칸 나누기 (docs/specs/builtin-kitchen.md '안쪽 칸'). 서버 recommender/cab_inner.py와 같은 계산이고, 숫자가 같은지 테스트가 견준다.
// 자리(region)를 큰 칸(line)으로, 큰 칸을 작은 칸(cell)으로 나눈다.
// - 선반 자리(shelf): line = 세로 줄 (왼쪽부터, mm = 너비), cell = 선반으로 나눈 칸 (위부터, mm = 높이)
// - 서랍 자리(drawer): line = 서랍 단 (위부터, mm = 앞판 높이), cell = 좌우로 나눈 서랍 (왼쪽부터, mm = 너비)
// mm가 null이면 남는 치수를 똑같이 나눠 갖는다. d는 칸 깊이 (앞에서부터). 장 바깥 크기는 여기서 바꾸지 않는다.

const PANEL = 18, DOOR = 18, GAP = 2, OVERHANG = 20, BACK = 9;
export const MIN_MM = 50, MAX_LINES = 6, MAX_CELLS = 9;
const RAILS = new Set(["hanger", "hanger2", "rail", "rail2"]), HAT_MM = 300, ROD_DROP = 51, ROD = 24, ROD_MIN = 600, ROD2_MIN = 1000;
const BOWL_DEEP = 200;
const NONE = new Set(["dishwasher", "hood_cab", "counter", "filler", "end_panel"]);
const COUNTER = new Set(["base", "cooktop_base", "corner", "sink", "drawer", "island_storage"]);

const even = (n) => Array.from({ length: n }, () => ({ mm: null }));
const shelf = (box, n = 0, pre = "") => ({ type: "shelf", box, pre, lines: [{ mm: null, cells: even(n + 1) }] });
// 맨 위 서랍은 낮게 (두 단이면 40%, 셋부터 24%)
const drawer = (box, zf, n, { pre = "", cols = 1, two = 0.4, dir = 1, byCol = false } = {}) => {
  const first = n > 1 ? (box[4] - box[1]) * (n >= 3 ? 0.24 : two) : null;
  return { type: "drawer", box, pre, zf, dir, byCol, lines: Array.from({ length: n }, (_, i) => ({ mm: i === 0 ? first : null, cells: even(cols) })) };
};

/** 그 장에서 나눌 수 있는 자리들 (장 좌표 mm). 가전이 들어가는 칸·후드장·마감판에는 없다 */
export function regions(cab) {
  const kind = cab.kind, p = cab.parts || {}, { w, h, d } = cab.outer_mm;
  if (NONE.has(kind)) return {};
  const v = (k) => p[k] ?? 0, zb = -d / 2, back = v("back");
  const xl = -w / 2 + v("filler_l") + v("end_l") + v("side_l"), xr = w / 2 - v("filler_r") - v("end_r") - v("side_r");
  const fx0 = -w / 2 + v("filler_l") + v("end_l") + 1, fx1 = w / 2 - v("filler_r") - v("end_r") - 1;
  if (kind === "fridge" || kind === "appliance_tall" || kind === "furniture") {
    const uh = v("upper_h");
    return uh > 2 * PANEL ? { up: shelf([xl, h - uh + PANEL, zb + BACK, xr, h - PANEL, d / 2 - DOOR - 4], 0, "upper_") } : {};
  }
  const counter = COUNTER.has(kind), top = h - (counter ? v("counter") : 0);
  if (kind === "island_storage") {
    const st = p.storage || "front", oh = v("overhang"), dr = p.drawers || 3;
    const zf0 = zb + (st === "front" ? oh : OVERHANG), zf1 = d / 2 - (st === "back" ? oh : OVERHANG);
    const x0 = -w / 2 + (p.attach_wall ? 20 : 0), x1 = w / 2, cols = Math.max(1, Math.round((x1 - x0) / 600));
    const box = [x0 + PANEL + 1, v("toe_kick") + GAP, zf0 + DOOR, x1 - PANEL - 1, top - GAP, zf1 - DOOR], out = {}, fb = [...box], bb = [...box];
    if (st === "both") fb[2] = bb[5] = (box[2] + box[5]) / 2; // 앞뒤 서랍이 속에서 부딪히지 않게 가운데에서 나눈다
    if (st !== "back") out.front = drawer(fb, zf1, dr, { pre: "f", cols, byCol: true });
    if (st !== "front") out.back = drawer(bb, zf0, dr, { pre: "b", cols, dir: -1, byCol: true });
    return out;
  }
  if (kind === "tvwall") {
    const sw = v("side_w"), mh = v("media_h"), uh = v("upper_h"), n = v("shelves"), cx0 = -w / 2 + sw, cx1 = w / 2 - sw;
    const z0 = zb + back, z1 = d / 2 - DOOR - 4, out = {}, sides = sw >= 2 * PANEL + 10;
    if (sides) out.l = shelf([-w / 2 + PANEL, PANEL, z0, cx0 - PANEL, h - PANEL, z1], n, "l_");
    if (uh > 2 * PANEL) out.u = shelf([cx0 + PANEL, h - uh + PANEL, z0, cx1 - PANEL, h - PANEL, z1], 0, "u_");
    if (mh > 2 * GAP) out.m = drawer([cx0 + 1, GAP, z0, cx1 - 1, mh - GAP, d / 2 - DOOR], d / 2, 1, { pre: "m_" });
    if (sides) out.r = shelf([cx1 + PANEL, PANEL, z0, w / 2 - PANEL, h - PANEL, z1], n, "r_");
    return out;
  }
  const tk = kind === "wall" || kind === "glass_wall" || kind === "low_wall" ? 0 : v("toe_kick");
  const zf = d / 2 - (counter ? OVERHANG : 0), n = v("shelves"), dr = v("drawers");
  const y0 = tk + PANEL, y1 = top - (counter ? 0 : PANEL), z0 = zb + back, z1 = zf - DOOR - 4;
  const fronts = [fx0, tk + GAP, z0, fx1, top - GAP, zf - DOOR];
  if (kind === "corner") { // 이 벽 쪽 칸만. 꺾인 쪽 속은 문이 닿지 않는 자리라 나누지 않는다
    const a = -w / 2 + PANEL, b = w / 2 - d - PANEL;
    return { main: shelf(p.corner === "l" ? [-b, y0, z0, -a, y1, z1] : [a, y0, z0, b, y1, z1], n, "a_") };
  }
  if (kind === "sink") return { main: shelf([xl, y0, z0, xr, p.bowl ? h - BOWL_DEEP : y1, z1]) };
  if (kind === "drawer") return { drawers: drawer(fronts, zf, dr || 3, { two: 0.24 }) };
  if (kind === "cooktop_base") return { drawers: drawer(fronts, zf, dr || 2) };
  const style = kind === "glass_tall" || kind === "glass_wall" || kind === "pantry" ? "door" : p.style || (kind === "low_wall" ? "drawer" : "door");
  if (style === "drawer") return { drawers: drawer(fronts, zf, dr || 3) };
  let nh = v("niche_h");
  if (kind === "wall" && style === "niche" && nh > 0 && top - nh - 54 >= 120) {
    const niche = shelf([xl, PANEL, z0, xr, PANEL + nh, zf - DOOR], 0, "niche_");
    niche.lines = Array.from({ length: v("niche_dividers") + 1 }, () => ({ mm: null, cells: even(1) }));
    return { main: shelf([xl, nh + 2 * PANEL, z0, xr, y1, z1], n, "upper_"), niche };
  }
  if (kind === "oven_tall" || style === "homecafe") {
    const ny = Math.max(tk + PANEL, v("niche_y")), out = {};
    nh = Math.min(nh, top - PANEL - ny);
    if (top - PANEL - (ny + nh + PANEL) > 60) out.up = shelf([xl, ny + nh + PANEL, z0, xr, y1, z1], 1, "up_");
    if (kind === "oven_tall") out.low = drawer([fx0, tk + GAP, z0, fx1, ny - PANEL - GAP, zf - DOOR], zf, dr || 2, { pre: "low_" });
    else {
      out.niche = shelf([xl, ny, z0, xr, ny + nh, z1], 0, "niche_");
      out.low = shelf([xl, y0, z0, xr, ny - PANEL, z1], 1, "low_");
    }
    return Object.fromEntries(Object.entries(out).filter(([, r]) => r.box[4] - r.box[1] > 0));
  }
  const r = shelf([xl, y0, z0, xr, y1, z1], n);
  if (kind === "tall" && RAILS.has(style)) {
    r.rods = style === "hanger2" || style === "rail2" ? 2 : 1;
    r.lines = [{ mm: null, cells: n > 0 ? [{ mm: HAT_MM - PANEL / 2 }, { mm: null }] : even(1) }];
  }
  return { main: r };
}

/** 칸 치수 풀기: 정한 값은 그대로, 나머지는 똑같이. 안 들어가면 정한 값들을 같은 비율로 줄이고, 모두 정했으면 꽉 차게 맞춘다 */
export function split(total, sizes, gap) {
  const avail = Math.max(0, total - gap * (sizes.length - 1));
  const fixed = sizes.reduce((a, s) => a + (s ?? 0), 0), autos = sizes.filter((s) => s == null).length;
  const floor = Math.min(MIN_MM, avail / sizes.length);
  let k = 1, rest = autos ? (avail - fixed) / autos : floor;
  if (!autos || fixed > avail - floor * autos) { k = fixed ? (avail - floor * autos) / fixed : 0; rest = floor; }
  return sizes.map((s) => (s == null ? rest : s * k));
}

/** 직접 나눈 칸, 없으면 장 종류의 기본 칸 */
export const linesOf = (cab, key, region) => { const own = cab.parts?.inner?.[key]; return own?.length ? own : region.lines; };

/** 칸마다 {line, cell, x0, y0, x1, y1, w, h, d} */
export function cells(region, lines) {
  const [x0, y0, z0, x1, y1, z1] = region.box, isShelf = region.type === "shelf", full = z1 - z0, gap = isShelf ? PANEL : 0, out = [];
  const big = split(isShelf ? x1 - x0 : y1 - y0, lines.map((q) => q.mm), gap);
  let at = isShelf ? x0 : y1;
  lines.forEach((ln, i) => {
    let pos = isShelf ? y1 : x0;
    split(isShelf ? y1 - y0 : x1 - x0, ln.cells.map((c) => c.mm), gap).forEach((small, j) => {
      const b = isShelf ? [at, pos - small, at + big[i], pos] : [pos, at - big[i], pos + small, at], depth = ln.cells[j].d;
      out.push({ line: i, cell: j, x0: b[0], y0: b[1], x1: b[2], y1: b[3], w: b[2] - b[0], h: b[3] - b[1], d: depth != null && depth < full - BACK ? depth : full });
      pos += isShelf ? -(small + gap) : small + gap;
    });
    at += isShelf ? big[i] + gap : -big[i];
  });
  return out;
}

/** 선반 자리에 넣을 판: 세로판 → 선반(줄마다 아래부터) → 얕은 칸 뒤판 → 옷봉 */
export function boards(cab, key, region = regions(cab)[key]) {
  if (region.type !== "shelf") return [];
  const lines = linesOf(cab, key, region), pre = region.pre, [, by0, z0, , by1, z1] = region.box, got = cells(region, lines), out = [];
  for (let i = 1; i < lines.length; i++) {
    const x = got.find((c) => c.line === i).x0;
    out.push({ name: `${pre}divider${i}`, role: "body", box: [x - PANEL, by0, z0, x, by1, z1] });
  }
  let n = 0;
  lines.forEach((_, i) => got.filter((c) => c.line === i).slice(0, -1).reverse().forEach((c) => {
    out.push({ name: `${pre}shelf${++n}`, role: "shelf", box: [c.x0, c.y0 - PANEL, z0, c.x1, c.y0, z1] });
  }));
  for (const c of got) {
    if (c.d < z1 - z0) out.push({ name: `${pre}cellback${c.line + 1}_${c.cell + 1}`, role: "body", box: [c.x0, c.y0, z1 - c.d - BACK, c.x1, c.y1, z1 - c.d] });
  }
  const own = lines !== region.lines;
  let k = 0;
  if (region.rods) for (const c of got) {
    if (own ? c.h < ROD_MIN : c.cell < lines[c.line].cells.length - 1) continue;
    const zc = (z1 - c.d + z1) / 2, ys = [c.y1 - ROD_DROP];
    if (region.rods === 2 && (!own || c.h >= ROD2_MIN)) ys.push(c.y0 + c.h / 2 - ROD_DROP);
    for (const y of ys) out.push({ name: `${pre}rod${++k}`, role: "rod", box: [c.x0, y - ROD / 2, zc - ROD / 2, c.x1, y + ROD / 2, zc + ROD / 2] });
  }
  return out;
}

/** 서랍 자리의 앞판들: {name, box, h, d}. 서랍 사이 틈은 2 mm. 뒤쪽 수납은 뒤에서 본 왼쪽부터라 좌우를 뒤집는다 */
export function drawerFronts(cab, key, region = regions(cab)[key]) {
  const lines = linesOf(cab, key, region), { zf, dir, pre, byCol, box } = region;
  const [za, zb] = dir > 0 ? [zf - DOOR, zf] : [zf, zf + DOOR];
  return cells(region, lines).map((c) => {
    const n = lines[c.line].cells.length, a = c.x0 + (c.cell > 0 ? GAP / 2 : 0), b = c.x1 - (c.cell < n - 1 ? GAP / 2 : 0), m = box[0] + box[3];
    const name = byCol ? `${pre}${c.cell + 1}_drawer${c.line + 1}` : `${pre}drawer${c.line + 1}${n > 1 ? `_${c.cell + 1}` : ""}`;
    return { name, box: [dir > 0 ? a : m - b, c.y0 + GAP / 2, za, dir > 0 ? b : m - a, c.y1 - GAP / 2, zb], h: c.h, d: c.d };
  });
}

// ---------- 고치기 (화면에서 쓴다). 모두 새 lines를 돌려주고 받은 것은 그대로 둔다 ----------
const r1 = (v) => Math.round(v * 10) / 10;
const copy = (lines) => lines.map((q) => ({ mm: q.mm ?? null, cells: q.cells.map((c) => ({ mm: c.mm ?? null, ...(c.d != null ? { d: c.d } : {}) })) }));
const axis = (region, lines, line = null) => { // 나누는 방향 하나: 전체 길이·칸들·사이 판
  const [x0, y0, , x1, y1] = region.box, isShelf = region.type === "shelf", across = (line == null) === isShelf;
  return { total: across ? x1 - x0 : y1 - y0, items: line == null ? lines : lines[line].cells, gap: isShelf ? PANEL : 0, dim: across ? "w" : "h" };
};
const misfit = (ax) => { // 정한 값이 그대로 안 들어가거나 너무 좁은 칸이 있다
  const got = split(ax.total, ax.items.map((q) => q.mm), ax.gap);
  return ax.items.some((q, i) => q.mm != null && Math.abs(q.mm - got[i]) > 0.5) || (got.length > 1 && got.some((g) => g < MIN_MM - 0.5));
};
// 장 크기가 바뀌어 줄여 그리던 칸은, 고치기 시작할 때 지금 보이는 치수로 굳힌다 (서버 검사는 그대로 들어가는 값만 받는다)
const settle = (region, lines) => {
  const out = copy(lines), full = region.box[5] - region.box[2];
  const fix = (line) => {
    const max = maxCount(region, out, line), { items } = axis(region, out, line);
    while (items.length > max) items.pop();
    const ax = axis(region, out, line);
    if (!misfit(ax)) return;
    const got = split(ax.total, ax.items.map((q) => q.mm), ax.gap), all = ax.items.every((q) => q.mm != null);
    ax.items.forEach((q, i) => { if (q.mm != null) q.mm = all && i === ax.items.length - 1 ? null : Math.floor(got[i] * 10) / 10; });
    if (misfit(ax)) ax.items.forEach((q) => { q.mm = null; });
  };
  fix(null);
  out.forEach((q, i) => { fix(i); for (const c of q.cells) if (c.d != null && c.d >= full - BACK) delete c.d; });
  return out;
};

/** 그 방향으로 나눌 수 있는 가장 많은 칸 수. line이 없으면 큰 칸(줄·단) */
export function maxCount(region, lines, line = null) {
  const { total, gap } = axis(region, lines, line);
  return Math.max(1, Math.min(line == null || region.type === "drawer" ? MAX_LINES : MAX_CELLS, Math.floor((total + gap) / (MIN_MM + gap))));
}

/** 칸 수 바꾸기. 늘리면 고르게 나눌 칸을 끝에 더하고, 줄이면 끝에서 뺀다 */
export function setCount(region, lines, n, line = null) {
  const out = settle(region, lines), ax = axis(region, out, line), want = Math.max(1, Math.min(maxCount(region, lines, line), Math.round(n) || 1));
  while (ax.items.length > want) ax.items.pop();
  while (ax.items.length < want) ax.items.push(line == null ? { mm: null, cells: copy([ax.items.at(-1)])[0].cells } : { mm: null });
  if (misfit(ax)) ax.items.forEach((q) => { q.mm = null; }); // 정한 값이 안 들어가면 그 방향을 모두 고르게
  return out;
}

/** 칸 수는 두고 모두 같은 크기로. 장이 작아져 다 못 들어가는 칸은 지금 보이는 수만큼만 */
export const evenly = (region, lines) => settle(region, lines).map((q) => ({ mm: null, cells: q.cells.map(() => ({ mm: null })) }));

/** 고른 칸에 넣을 수 있는 가장 큰 치수 (나머지 칸은 50 mm까지 줄어든다) */
export function maxSize(region, lines, line = null) {
  const { total, gap, items } = axis(region, lines, line);
  return Math.floor(total - (gap + MIN_MM) * (items.length - 1));
}

/** 칸 치수 바꾸기 (mm = null이면 다시 고르게). 남는 칸이 없으면 다음 칸이 나머지를 받는다. 크기가 안 맞으면 null */
export function setSize(region, lines, mm, i, line = null) {
  const out = settle(region, lines), ax = axis(region, out, line), n = ax.items.length;
  if (mm != null && (!Number.isFinite(mm) || mm < MIN_MM || mm > maxSize(region, lines, line) || n < 2)) return null;
  ax.items[i].mm = mm == null ? null : r1(mm);
  for (let step = 1; misfit(ax) && step < n; step++) ax.items[(i + step) % n].mm = null; // 옆 칸부터 차례로 푼다
  return out;
}

/** 칸 깊이에 넣을 수 있는 가장 큰 값. 그보다 깊으면 끝까지 쓰는 칸(null) */
export const maxDepth = (region) => region.box[5] - region.box[2];

/** 칸 깊이 바꾸기. 끝까지면 값을 지운다. 크기가 안 맞으면 null */
export function setDepth(region, lines, mm, line, cell) {
  const out = settle(region, lines), c = out[line].cells[cell], full = maxDepth(region);
  if (mm != null && (!Number.isFinite(mm) || mm < MIN_MM || mm > Math.ceil(full))) return null;
  delete c.d;
  if (mm != null && mm < full - BACK) c.d = r1(mm);
  return out;
}

/** 저장할 parts.inner: 그 자리만 바꾸고 나머지 자리는 그대로. lines가 null이면 그 자리를 기본 칸으로 */
export function withLines(cab, key, lines) {
  const inner = { ...(cab.parts?.inner || {}) };
  if (lines) inner[key] = copy(lines); else delete inner[key];
  return inner;
}

const flat = (v) => JSON.stringify(v, (_, x) => (x && typeof x === "object" && !Array.isArray(x) ? Object.fromEntries(Object.entries(x).sort(([p], [q]) => (p < q ? -1 : 1))) : x));

/** 예전 장 설정 was로 돌아가려면 지금 저장된 now에 무엇을 덮어야 하나. row는 그때 이미 고쳐 둔 값(먼저다).
 *  서버는 보낸 부재만 덮으니 그때 없던 안쪽 칸은 비운 값으로 적는다 */
export function cfgDiff(was, now, keys, row = {}) {
  const out = {};
  for (const k of keys) {
    const one = k === "parts", w = one ? { inner: {}, ...was[k] } : was[k];
    if (w === undefined || flat(w) === flat(one ? { inner: {}, ...now?.[k] } : now?.[k])) continue;
    out[k] = w && typeof w === "object" ? { ...w, ...row[k] } : row[k] ?? w;
  }
  return out;
}
