// 평면도 (SVG). 평면 좌표 (x, y) = 3D (x, z), 단위 m
import { esc, OBJ, PURPOSE } from "./core.js";
import { labelAt, zoneRings } from "./areas.js";
import { furnitureSymbol, hasSymbol, roomOutline } from "./symbols.js";
import { lookOf, isScanBox } from "./furncolors.js";
import { doorHang, isSliding, replacedOpenings, slidePanels } from "./walk.js";
import { isMainWall, roomNames, wallLength, wallNames, wallTitle, withZoneNames } from "./wallnames.js";
import { cornerGrow, endGrow, slab, slabOfPlacement } from "./wallcorner.js";

const inPoly = ([x, y], poly) => { let c = false; for (let i = 0, j = poly.length - 1; i < poly.length; j = i++) { const [ax, ay] = poly[i], [bx, by] = poly[j]; if ((ay > y) !== (by > y) && x < ax + ((y - ay) * (bx - ax)) / (by - ay)) c = !c; } return c; };
const WALL_MIN_PX = 5;   // 멀리서 봐도 벽이 이보다 가늘어지지 않게
const symbolAt = (kind, x, y, deg, w, d, extra = "", options) => `<g class="sym${extra}" transform="translate(${x} ${y}) rotate(${deg})">${furnitureSymbol(kind, w, d, options)}</g>`;
// 평면도 글자: 좌표가 m라 글자 크기가 1보다 작으면 Chrome이 자간을 크게 틀려 글자가 겹친다.
// TEXT_UP배 크게 쓰고 scale로 줄인다 (보이는 크기·자리는 같다). size = 보이는 글자 크기 (m)
const TEXT_UP = 1000;
// turn(°)을 주면 글자 자리 (x, y)를 두고 그만큼 돌린다 (돌려 그린 평면도 안에서 글자를 똑바로 세울 때)
export const svgText = (x, y, size, body, attrs = "", style = "", turn = 0) =>
  `<text transform="${turn ? `rotate(${turn} ${x} ${y}) ` : ""}scale(${1 / TEXT_UP})" x="${x * TEXT_UP}" y="${y * TEXT_UP}" ${attrs} style="font-size:${size * TEXT_UP}px${style ? ";" + style : ""}">${body}</text>`;

const EDGE_PX = 42;      // 바깥벽 밖에 두 줄 이름표(이름 / 길이)가 들어갈 여백
const KO = /[\u3131-\uD7A3]/;
/** 글자 폭 어림 (글자 크기 배): 한글은 한 칸, 영문·숫자는 0.6칸 */
const textW = (text, size) => [...text].reduce((a, c) => a + (KO.test(c) ? 1 : CHAR_EM), 0) * size;

/** opts.viewDeg(°): 집 좌표를 그만큼 돌려서 그린다 (화면 = R(viewDeg)·집). 스캔 + 도면 집을 올린 도면 방향으로 보여 줄 때 쓴다.
 *  room.json은 그대로이고 그림만 돈다: 글자·격자·나침반·축척은 똑바로, 누른 자리(toWorld)는 집 좌표로 돌아온다.
 *  opts.edgePx: 바깥 여백(화면 px). 치수줄을 덧그릴 때 넓힌다.
 *  opts.labelText(text, kind): 이 그림의 자동 방·벽 이름만 바꾼다. 원본·벽 치수와 다른 화면에는 영향 없음.
 *  돌렸을 때는 집 좌표로 그리는 것들이 <g id="planLayer"> 안에 있다. 뒤에 덧그릴 것은 반환한 layer에 넣는다 */
export function planView(svg, room, opts = {}) {
  room = withZoneNames(room, opts.zones); // 벽 이름의 방 번호를 영역 이름에 맞춘다
  const hidden = new Set(opts.hidden || []);
  const removedBuiltins = room.objects.filter(o => o.plan_builtin && hidden.has(o.object_id));
  if (removedBuiltins.length && room.labels?.length) {
    // 도면의 수납칸 이름은 원본에 남기고, 지운 가구 자리의 이름만 이 화면에서 뺀다.
    const labels = room.labels.filter(l => !removedBuiltins.some(o => {
      if (l.text.replace(/\s/g, '') !== o.plan_builtin.label.replace(/\s/g, '')) return false;
      const dx = l.at[0] - o.position[0], dz = l.at[1] - o.position[2], c = Math.cos(o.yaw_rad), s = Math.sin(o.yaw_rad);
      return Math.abs(dx * c + dz * s) <= o.bbox_m.w / 2 + .02 && Math.abs(-dx * s + dz * c) <= o.bbox_m.d / 2 + .02;
    }));
    room = { ...room, labels };
  }
  const deg = opts.viewDeg || 0, rad = (deg * Math.PI) / 180, cs = Math.cos(rad), sn = Math.sin(rad);
  const V = deg ? ([x, y]) => [cs * x - sn * y, sn * x + cs * y] : (p) => p; // 집 → 화면
  const W = deg ? ([x, y]) => [cs * x + sn * y, -sn * x + cs * y] : (p) => p; // 화면 → 집
  const box = (ps) => [Math.min(...ps.map((p) => p[0])), Math.min(...ps.map((p) => p[1])), Math.max(...ps.map((p) => p[0])), Math.max(...ps.map((p) => p[1]))];
  const ends = room.walls.flatMap((w) => [w.start, w.end]);
  const [minX, minY, maxX, maxY] = box(ends.map(V)), [wx0, wy0, wx1, wy1] = box(ends);
  const pad = Math.max(0.5, ((opts.edgePx || EDGE_PX) * (maxX - minX)) / 600); // 큰 집은 화면 1px이 길어서 여백도 넓혀야 바깥 이름표가 들어간다
  const view = [minX - pad, minY - pad, maxX + pad, maxY + pad];
  svg.setAttribute("viewBox", `${view[0]} ${view[1]} ${view[2] - view[0]} ${view[3] - view[1]}`);
  const across = maxX - minX + 2 * pad, down = maxY - minY + 2 * pad;
  const k = opts.size ? 1 / Math.min(opts.size[0] / across, opts.size[1] / down) : across / 600; // 화면 1px ≈ k m (opts.size = 그릴 칸 [가로, 세로] px)
  const sw = (px) => px * k;
  const T = (x, y, size, body, attrs, style) => svgText(x, y, size, body, attrs, style, -deg); // 집 좌표에 쓰는 글자: 똑바로 세운다
  const originals = wallNames(room, deg); // 방향 말(위·왼쪽…)은 돌려 그린 화면 기준
  const names = opts.labelText ? Object.fromEntries(Object.entries(originals).map(([id,n])=>[id,{...n,
    name:opts.labelText(n.name,'wall'),ends:n.ends.map(s=>s==null?s:opts.labelText(s,'wall'))}])) : originals;
  // 바닥: 벽이 이어져 방을 이루면 그 안을 밝게 칠해 방 모양이 먼저 보이게 한다
  const outline = roomOutline(room.walls);
  const floor = outline ? `<polygon class="floor" points="${outline.map((p) => p.join(",")).join(" ")}"/>` : "";
  let grid = `<g class="grid">`;  // 1 m 격자 (화면에 똑바로)
  for (let gx = Math.ceil(view[0]); gx <= view[2]; gx++) grid += `<line x1="${gx}" y1="${view[1]}" x2="${gx}" y2="${view[3]}" style="stroke-width:${sw(1)}px"/>`;
  for (let gy = Math.ceil(view[1]); gy <= view[3]; gy++) grid += `<line x1="${view[0]}" y1="${gy}" x2="${view[2]}" y2="${gy}" style="stroke-width:${sw(1)}px"/>`;
  grid += `</g>`;
  const busy = []; // 이미 쓴 글자 상자 (화면 좌표): 벽 이름표가 피해 간다
  const wrote = (x, y, size, text, up = 0) => { const c = V([x, y]); busy.push({ x: c[0], y: c[1] - up, w: textW(text, size), h: size }); };
  let html = "";
  const zoneNames = [];
  let zoneText = "";
  for (const z of opts.zones || []) {
    const cls = z.purpose in PURPOSE ? z.purpose : "other";
    const c = labelAt(z.polygon_m);
    const rings = zoneRings(z.polygon_m); // 구멍 있는 영역: 다리 줄 없이 바깥·구멍 테두리만
    html += rings.length === 1 && rings[0] === z.polygon_m
      ? `<polygon class="zone ${cls}" data-zone="${esc(z.zone_id)}" points="${z.polygon_m.map((p) => p.join(",")).join(" ")}" style="stroke-width:${sw(2)}px"/>`
      : `<path class="zone ${cls}" data-zone="${esc(z.zone_id)}" fill-rule="evenodd" d="${rings.map((r) => `M${r.map((p) => p.join(",")).join(" ")}Z`).join(" ")}" style="stroke-width:${sw(2)}px"/>`;
    const name = z.name || PURPOSE[z.purpose] || z.purpose;
    zoneText += T(c[0], c[1], sw(13), esc(name), `text-anchor="middle"`, `font-weight:700;pointer-events:none;stroke:#fff;paint-order:stroke;stroke-width:${sw(13) * 250}px`); // 가구 그림에 가리지 않게 맨 위에 (흰 테두리)
    wrote(c[0], c[1], sw(13), name, sw(13) * 0.35); // 글자 밑줄이 c에 온다: 상자는 그 위
    zoneNames.push(busy[busy.length - 1]);
  }
  html += `<g id="overlay">${opts.overlay || ""}</g>`;
  for (const o of room.objects) {
    if (o.plan_builtin && hidden.has(o.object_id)) continue;
    const [x, , zz] = o.position;
    const deg = (o.yaw_rad * 180) / Math.PI;
    const picked = opts.selectedObj === o.object_id || (opts.selectedMany || []).includes(o.object_id); // 여러 개 고른 스캔 가구도
    const cls = `obj${hidden.has(o.object_id) ? " gone" : ""}${picked ? " sel" : ""}`;
    const kind = isScanBox(o) ? "box" : lookOf(o.category, o.bbox_m.h), drawn = hasSymbol(kind) && !hidden.has(o.object_id);
    html += `<rect class="${cls}${drawn ? " has-sym" : ""}" data-obj="${esc(o.object_id)}" x="${x - o.bbox_m.w / 2}" y="${zz - o.bbox_m.d / 2}" width="${o.bbox_m.w}" height="${o.bbox_m.d}" transform="rotate(${deg} ${x} ${zz})" stroke-width="${sw(1)}"/>`;
    if (drawn) html += symbolAt(kind, x, zz, deg, o.bbox_m.w, o.bbox_m.d, picked ? " sel" : "", o.plan_builtin ? { doorCount: o.plan_builtin.door_count } : undefined);
    else if (!hidden.has(o.object_id)) {
      const name = OBJ[o.category] || o.category;
      html += T(x, zz, sw(10), esc(name), `text-anchor="middle" dominant-baseline="middle" fill="#6b6f76"`, "pointer-events:none");
      wrote(x, zz, sw(10), name);
    }
  }
  // 방 이름: 벽 이름이 "거실 …"로 시작하니 평면도에 방이 보여야 한다. 직접 정한 영역 이름이 있는 자리는 그것을 쓴다
  let roomText = zoneText;
  for (const saved of roomNames(room, deg)) {
    const r = opts.labelText ? {...saved,text:opts.labelText(saved.text,'room')} : saved;
    const c = V(r.at), size = sw(11), width = textW(r.text, size);
    if ((opts.zones || []).some((z) => inPoly(r.at, z.polygon_m))) continue; // 영역으로 정한 자리는 영역 이름이 대신한다 (영역을 지우면 다시 나온다)
    if (zoneNames.some((z) => Math.abs(z.x - c[0]) < (z.w + width) / 2 + sw(8) && Math.abs(z.y - c[1]) < size + sw(14))) continue;
    roomText += T(r.at[0], r.at[1], size, esc(r.text), `class="room-name" text-anchor="middle" dominant-baseline="middle"`, `pointer-events:none;stroke-width:${size * 250}px`);
    wrote(r.at[0], r.at[1], size, r.text);
  }
  const drawnHalf = (w) => Math.max(w.thickness_m || 0.1, sw(WALL_MIN_PX)) / 2; // 멀리서 굵게 그린 벽도 그 굵기로 꼭짓점을 채운다
  const wallSlabs = room.walls.map((w) => slab(w.wall_id, w.start, w.end, drawnHalf(w), w.measured?.height_m || w.scanned?.height_m || 0));
  const grow = cornerGrow(wallSlabs);
  for (const w of room.walls) {
    const sel = opts.selectedWall === w.wall_id ? " sel" : "";
    const [a, b] = wallSpan(w, grow[w.wall_id]);
    html += `<line class="wall${w.measured ? " measured" : ""}${sel}" data-wall="${w.wall_id}" x1="${a[0]}" y1="${a[1]}" x2="${b[0]}" y2="${b[1]}" style="stroke-width:${Math.max(w.thickness_m || 0.1, sw(WALL_MIN_PX))}px;stroke-linecap:butt;cursor:pointer"/>`;
  }
  for (const b of room.beams || []) { // 보: 천장 밑에 있는 것이라 벽 선이 아니라 양쪽 면 점선 두 줄 (밑은 통로)
    const dx = b.end[0] - b.start[0], dy = b.end[1] - b.start[1], L = Math.hypot(dx, dy) || 1, h = b.thickness_m / 2;
    for (const s of [h, -h]) {
      const ox = (-dy / L) * s, oy = (dx / L) * s;
      html += `<line class="beam" x1="${+(b.start[0] + ox).toFixed(4)}" y1="${+(b.start[1] + oy).toFixed(4)}" x2="${+(b.end[0] + ox).toFixed(4)}" y2="${+(b.end[1] + oy).toFixed(4)}" stroke-dasharray="${sw(6)} ${sw(4)}" style="stroke:#8a8f98;stroke-width:${sw(1.2)}px;fill:none;pointer-events:none"/>`;
    }
  }
  const walls = Object.fromEntries(room.walls.map((w) => [w.wall_id, w]));
  const lines = room.walls.map((w) => ({ a: V(w.start), b: V(w.end), half: Math.max(w.thickness_m || 0.1, sw(WALL_MIN_PX)) / 2 })); // 이름표가 피할 선
  let doors = "";
  const swapped = replacedOpenings(room, opts.placements, opts.hiddenWalls); // 새로 단 문·창·벽으로 바뀐 문·창은 안 그린다 (새 것은 놓은 제품으로 그린다)
  for (const o of room.openings) {
    const w = walls[o.wall_id];
    if (!w) continue;
    const dx = w.end[0] - w.start[0], dy = w.end[1] - w.start[1], L = Math.hypot(dx, dy) || 1;
    const a = o.offset_m / L, b = (o.offset_m + o.width_m) / L;
    if ((opts.hiddenOpenings || []).includes(o.opening_id) || swapped.has(o.opening_id)) continue;
    doors += doors ? `</g><g data-op="${esc(o.opening_id)}">` : `<g data-op="${esc(o.opening_id)}">`; // 문·창 하나 = 한 묶음: 눌러 고르고 끌어 옮긴다
    const p1 = [w.start[0] + dx * a, w.start[1] + dy * a], p2 = [w.start[0] + dx * b, w.start[1] + dy * b];
    const thick = Math.max(w.thickness_m || 0.1, sw(WALL_MIN_PX)) + sw(1);
    doors += `<line class="${o.type === "window" ? "window" : o.type === "opening" ? "door opening" : "door"}" x1="${p1[0]}" y1="${p1[1]}" x2="${p2[0]}" y2="${p2[1]}" style="stroke-width:${thick}px"/>`;
    if (o.type === "opening") continue; // 문 없이 트인 곳: 벽만 비운다 (문짝·여는 호 없음)
    if (o.type === "window") { // 창: 벽 두께만큼 비우고 가운데 유리 선
      doors += `<line class="glass" x1="${p1[0]}" y1="${p1[1]}" x2="${p2[0]}" y2="${p2[1]}"/>`;
    } else if (isSliding(o)) { // 미닫이문: 열리는 호 없이 벽 줄 위에 겹친 문짝 두 장
      for (const [a, b] of slidePanels(p1, p2)) doors += `<line class="swing slide" x1="${a[0]}" y1="${a[1]}" x2="${b[0]}" y2="${b[1]}"/>`;
    } else { // 문: 문짝과 열리는 호. 경첩 끝과 열리는 쪽은 walk.js doorHang (3D·걸어 보기와 같은 규칙):
      // 도면에서 읽은 값 그대로, 모르면(스캔한 문) 문 시작 쪽이 경첩이고 집 가운데 쪽으로
      const { ends: hinges, n } = doorHang(o, p1, p2, [(wx0 + wx1) / 2, (wy0 + wy1) / 2]), r = o.width_m / hinges.length;
      const sweep = n[0] * dy - n[1] * dx > 0 ? 1 : 0, mid = [(p1[0] + p2[0]) / 2, (p1[1] + p2[1]) / 2];
      for (const e of hinges) { // 양개문: 양 끝에 반 폭 문짝 둘
        const h = e === "end" ? p2 : p1, to = hinges.length === 2 ? mid : e === "end" ? p1 : p2, tip = [h[0] + n[0] * r, h[1] + n[1] * r];
        doors += `<path class="swing" d="M ${h[0]} ${h[1]} L ${tip[0]} ${tip[1]} A ${r} ${r} 0 0 ${e === "end" ? 1 - sweep : sweep} ${to[0]} ${to[1]}"/>`;
        lines.push({ a: V(h), b: V(tip), half: 0 }, { a: V(tip), b: V([to[0] + n[0] * r, to[1] + n[1] * r]), half: 0 }); // 문짝과 호가 지나는 네모
      }
    }
  }
  if (doors) doors += `</g>`;
  html += wallLabels(room.walls, { sw, V, W, deg, view, lines, busy, names }) + doors + roomText; // 방 이름은 선 위에 (흰 테두리)
  const drawn = (opts.placements || []).filter((p) => p.sku === "decor:wall" && p.size_m).map(slabOfPlacement).filter(Boolean);
  for (const p of opts.placements || []) {
    const own = p.sku === "decor:wall" && drawn.find((s) => s.id === p.placement_id);
    html += placedSvg(p, sw, opts.selectedPl === p.placement_id || (opts.selectedMany || []).includes(p.placement_id), false, own ? endGrow(own, [...wallSlabs, ...drawn]) : [0, 0]);
  }
  for (const c of opts.hoodCandidates || []) {  // 후드 후보 (미확정): 점선 테두리와 이름표만. 인덕션을 가리지 않게 속은 비운다
    const [w, , d] = c.size_m, [x, y] = c.center_xz, deg = ((c.yaw_rad - Math.PI / 2) * 180) / Math.PI;
    html += `<g class="hood-cand" data-cand="${esc(c.id)}"><rect transform="rotate(${deg} ${x} ${y})" x="${x - w / 2}" y="${y - d / 2}" width="${w}" height="${d}" rx="0.02" style="stroke-width:${sw(1.5)}px;stroke-dasharray:${sw(5)} ${sw(4)}"/>
      ${T(x, y - Math.max(w, d) / 2 - sw(5), sw(10), "후드 후보 · 미확정", `text-anchor="middle"`)}</g>`;
  }
  // 설비 핀(콘센트·급수·배수): 놓은 가전 위에 그려 가려지지 않게. 고치기는 영역·설비 창에서 한다 (여기선 누름을 막지 않는다)
  for (const p of opts.pins || []) {
    const [x, y] = p.xz, r = sw(7);
    html += `<g class="hp-pin k-${esc(p.kind)} s-${esc(p.status)}" data-pin="${esc(p.pin_id)}" style="pointer-events:none">
      <circle cx="${x}" cy="${y}" r="${r}" style="stroke-width:${sw(1.5)}px${p.status === "candidate" ? `;stroke-dasharray:${sw(3)} ${sw(2)}` : ""}"/>
      ${T(x, y, sw(8), { power: "콘", water: "급", drain: "배" }[p.kind] || "", `text-anchor="middle" dominant-baseline="central"`)}</g>`;
  }
  let corner = ""; // 나침반·축척: 화면 모서리에 똑바로
  if (opts.northDeg != null) {  // 나침반: 평면도 왼쪽 위 (북쪽은 집 좌표 각도라 화면을 돌린 만큼 같이 돈다). 끌어 돌리면 북쪽을 맞춘다
    // 오른쪽 위는 미니맵의 '크게' 단추가 가린다
    const r = sw(18), cx = view[0] + sw(26), cy = view[1] + sw(30);
    // 방위를 아직 모르면(도면 방위표도, 직접 맞춘 적도 없으면) 테두리를 점선으로
    corner += `<g class="compass${opts.northKnown === false ? " unknown" : ""}" data-cx="${cx}" data-cy="${cy}" data-view="${deg}" transform="rotate(${opts.northDeg + deg} ${cx} ${cy})"><circle cx="${cx}" cy="${cy}" r="${r}" style="stroke-width:${sw(1)}px${opts.northKnown === false ? `;stroke-dasharray:${sw(3)} ${sw(2)}` : ""}"/>
      <path d="M ${cx} ${cy - r * 0.85} L ${cx + r * 0.32} ${cy + r * 0.2} L ${cx} ${cy} L ${cx - r * 0.32} ${cy + r * 0.2} Z"/>
      ${svgText(cx, cy - r - sw(4), sw(11), "N", `text-anchor="middle"`, "font-weight:700")}</g>`;
  }
  {  // 축척 막대 1 m: 평면도 왼쪽 아래
    const x0 = view[0] + sw(14), y0 = view[3] - sw(14), t = sw(4);
    corner += `<g class="scale"><path d="M ${x0} ${y0 - t} V ${y0} H ${x0 + 1} V ${y0 - t}" style="stroke-width:${sw(1.5)}px"/>
      ${svgText(x0 + 0.5, y0 - sw(7), sw(10), "1 m", `text-anchor="middle"`)}</g>`;
  }
  const tip = (id) => (opts.tips !== false && walls[id] ? wallTip(walls[id], names[id], { sw, V, W, deg, view }) : "");
  const tail = `<g id="wallTip">${tip(opts.selectedWall)}</g><g id="ghost"></g><g id="draft"></g>`;
  const turn = `transform="rotate(${deg})"`;
  svg.innerHTML = deg
    ? `<g ${turn}>${floor}</g>${grid}<g id="planLayer" ${turn}>${html}${tail}</g>${corner}`
    : floor + grid + html + corner + tail;
  const layer = (deg && svg.querySelector?.("#planLayer")) || svg;
  wireWallTip(svg, tip, opts.selectedWall);
  const toWorld = (ev, step = 0.05) => {
    const pt = svg.createSVGPoint();
    pt.x = ev.clientX; pt.y = ev.clientY;
    const p = pt.matrixTransform(layer.getScreenCTM().inverse());
    const snap = (v) => Math.round(v / step) * step;
    return [snap(p.x), snap(p.y)];
  };
  // 집 좌표 → 화면 좌표(clientX/Y). 돌려 그린 평면도도 화면에 보이는 그대로 (드래그 사각형 고르기가 쓴다)
  const toScreen = ([x, y]) => {
    const pt = svg.createSVGPoint();
    pt.x = x; pt.y = y;
    const q = pt.matrixTransform(layer.getScreenCTM());
    return [q.x, q.y];
  };
  // worldBox: 집 좌표로 본 평면도 범위 [x, y, w, h] (3D 바닥에 겹쳐 그리는 그림이 쓴다)
  return { toWorld, toScreen, sw, layer, tip, worldBox: [wx0 - pad, wy0 - pad, wx1 - wx0 + 2 * pad, wy1 - wy0 + 2 * pad] };
}

/** 벽에 올리거나 누르면 그 벽의 이름·길이·양 끝을 띄운다. 평면도를 다시 그려도 듣는 것은 한 번만 붙이고,
 *  화면마다 따로 쓰는 svg.onpointer*는 건드리지 않는다 */
function wireWallTip(svg, tip, selected) {
  if (!svg.addEventListener) return;
  svg.wallTipNow = { tip, selected };
  if (svg.wallTipWired) return;
  svg.wallTipWired = true;
  const show = (id) => {
    const box = svg.querySelector("#wallTip");
    if (box) box.innerHTML = svg.wallTipNow.tip(id ?? svg.wallTipNow.selected);
  };
  svg.addEventListener("pointerover", (e) => { const id = e.target?.dataset?.wall; if (id) show(id); });
  svg.addEventListener("pointerdown", (e) => show(e.target?.dataset?.wall ?? null));
  svg.addEventListener("pointerout", (e) => { if (e.target?.dataset?.wall && e.pointerType !== "touch") show(null); });
}

/** 벽 선을 그릴 양 끝. 3D 벽 상자와 같다 (wallcorner.cornerGrow = worker/wall_gaps.corner_fill): 벽은 잰 끝에서 끝나고,
 *  ㄱ자 모서리는 한쪽 벽을 상대 벽 바깥 면까지 늘여 귀퉁이를 채운다. g = [start 쪽, end 쪽] 늘일 길이 */
function wallSpan(w, [g0, g1] = [0, 0]) {
  const dx = w.end[0] - w.start[0], dy = w.end[1] - w.start[1], L = Math.hypot(dx, dy) || 1, r = (v) => +v.toFixed(4);
  return [[r(w.start[0] - (dx / L) * g0), r(w.start[1] - (dy / L) * g0)], [r(w.end[0] + (dx / L) * g1), r(w.end[1] + (dy / L) * g1)]];
}

/** 벽 끝 눈금: 벽을 가로지르는 짧은 선 (집 좌표). reach = 벽 두께 밖으로 더 나가는 길이 */
function endMarks(w, sw, reach, attrs, width) {
  const dx = w.end[0] - w.start[0], dy = w.end[1] - w.start[1], L = Math.hypot(dx, dy) || 1;
  const h = Math.max(w.thickness_m || 0.1, sw(WALL_MIN_PX)) / 2 + sw(reach), nx = (-dy / L) * h, ny = (dx / L) * h;
  return [w.start, w.end].map(([x, y]) => `<line ${attrs} x1="${x - nx}" y1="${y - ny}" x2="${x + nx}" y2="${y + ny}" style="stroke-width:${sw(width)}px"/>`).join("");
}

/** 벽 이름표 "거실 왼쪽 바깥벽 (3,420)": 바깥벽과 긴 벽만 (나머지는 올리거나 누를 때). 세로벽은 벽을 따라 세워 쓰고,
 *  벽보다 길면 이름과 길이를 두 줄로 나눈다. 벽 바깥쪽(집 가운데 반대)에, 안 되면 안쪽에, 그래도 안 되면 벽을 따라 옆으로 옮겨 본다. 긴 벽부터 놓는다.
 *  벽 선·문 자리·문짝 호(lines), 이미 쓴 글자(busy: 방·가구 이름과 먼저 놓은 이름표)와 겹치거나 평면도(view) 밖으로 나가면 그 자리는 안 쓰고,
 *  놓을 자리가 없으면 뺀다 (뺀 벽도 올리거나 누르면 보인다). 자리는 화면 좌표(V)로 따지고 글자는 집 좌표(W)에 쓴다 */
const CHAR_EM = 0.6; // 이름표 글자 하나 폭 (글자 크기 배)
const LABEL_GAP_PX = 3, LABEL_ALONG = [0.5, 0.3, 0.7], LINE_EM = 1.2, LABEL_OVER = 1.15;
function wallLabels(walls, { sw, V, W, deg, view, lines, busy, names }) {
  const f = sw(10), gap = sw(LABEL_GAP_PX), cx = (view[0] + view[2]) / 2, cy = (view[1] + view[3]) / 2;
  const free = (b) => b.x - b.w / 2 >= view[0] && b.x + b.w / 2 <= view[2] && b.y - b.h / 2 >= view[1] && b.y + b.h / 2 <= view[3]
    && !busy.some((o) => Math.abs(o.x - b.x) < (o.w + b.w) / 2 + gap && Math.abs(o.y - b.y) < (o.h + b.h) / 2 + gap)
    && !lines.some((l) => crosses(l, b, gap));
  let out = "";
  for (const w of [...walls].sort((a, b) => wallLength(b) - wallLength(a))) {
    const { name, exterior } = names[w.wall_id], len = wallLength(w);
    if (!isMainWall(exterior, len)) continue;
    const a = V(w.start), b = V(w.end), dx = b[0] - a[0], dy = b[1] - a[1], L = Math.hypot(dx, dy) || 1;
    let nx = -dy / L, ny = dx / L;
    const mx = (a[0] + b[0]) / 2, my = (a[1] + b[1]) / 2;
    if ((mx + nx - cx) ** 2 + (my + ny - cy) ** 2 < (mx - cx) ** 2 + (my - cy) ** 2) { nx = -nx; ny = -ny; }
    const upright = Math.abs(dy) <= Math.abs(dx) * 3; // 거의 세로인 벽만 글자를 세운다
    let spot = null, rows = null;
    for (const text of [[wallTitle(name, len)], [name, wallTitle("", len).trim()]]) {
      const tw = Math.max(...text.map((t) => textW(t, f))), th = f * (1 + (text.length - 1) * LINE_EM);
      if (tw > L * LABEL_OVER) continue; // 벽보다 훨씬 긴 이름표는 어느 벽 것인지 알 수 없다
      const bw = upright ? tw : th, bh = upright ? th : tw;
      // 글자 상자가 벽 선에 닿지 않을 만큼 띄운다
      const off = Math.max(w.thickness_m || 0.1, sw(WALL_MIN_PX)) / 2 + 2 * gap + (Math.abs(nx) * bw + Math.abs(ny) * bh) / 2;
      for (const side of [1, -1]) for (const t of LABEL_ALONG) {
        const c = { x: a[0] + dx * t + nx * off * side, y: a[1] + dy * t + ny * off * side, w: bw, h: bh };
        if (!spot && free(c)) { spot = c; rows = text; }
      }
      if (spot) break;
    }
    if (!spot) continue;
    busy.push(spot);
    rows.forEach((text, i) => {
      const step = (i - (rows.length - 1) / 2) * f * LINE_EM;
      const at = W([spot.x + (upright ? 0 : step), spot.y + (upright ? step : 0)]);
      out += svgText(at[0], at[1], f, esc(text), `class="wl" data-for="${esc(w.wall_id)}" text-anchor="middle" dominant-baseline="middle"`,
        "pointer-events:none", (upright ? 0 : -90) - deg);
    });
    out += endMarks(w, sw, 3, `class="wall-tick" data-for="${esc(w.wall_id)}"`, 1.2);
  }
  return out;
}

/** 올리거나 누른 벽: 벽을 칠하고 양 끝을 표시한 뒤, 이름 (길이)와 어디부터 어디까지인지 적은 상자 */
function wallTip(w, { name, ends }, { sw, V, W, deg, view }) {
  const f = sw(11), line = f * 1.45, pad = sw(7);
  const rows = [wallTitle(name, wallLength(w)), `${ends[0] ?? "열린 끝"}부터`, `${ends[1] ?? "열린 끝"}까지`];
  const bw = Math.max(...rows.map((t) => textW(t, f))) + 2 * pad, bh = rows.length * line + pad;
  const a = V(w.start), b = V(w.end), dx = b[0] - a[0], dy = b[1] - a[1], L = Math.hypot(dx, dy) || 1;
  let nx = -dy / L, ny = dx / L;
  const mx = (a[0] + b[0]) / 2, my = (a[1] + b[1]) / 2;
  if (nx * ((view[0] + view[2]) / 2 - mx) + ny * ((view[1] + view[3]) / 2 - my) < 0) { nx = -nx; ny = -ny; } // 집 안쪽으로
  const off = sw(14) + (Math.abs(nx) * bw + Math.abs(ny) * bh) / 2;
  const inside = (v, lo, hi) => Math.min(Math.max(v, lo), Math.max(lo, hi));
  const x = inside(mx + nx * off, view[0] + bw / 2, view[2] - bw / 2), y = inside(my + ny * off, view[1] + bh / 2, view[3] - bh / 2);
  const [ox, oy] = W([x, y]);
  const box = `<rect class="tip-bg" x="${ox - bw / 2}" y="${oy - bh / 2}" width="${bw}" height="${bh}" rx="${sw(6)}"${deg ? ` transform="rotate(${-deg} ${ox} ${oy})"` : ""} style="stroke-width:${sw(1)}px"/>`;
  const texts = rows.map((t, i) => {
    const at = W([x, y + (i - (rows.length - 1) / 2) * line]);
    return svgText(at[0], at[1], f, esc(t), `text-anchor="middle" dominant-baseline="middle"`, i ? "" : "font-weight:700", -deg);
  }).join("");
  return `<line class="wall-hl" x1="${w.start[0]}" y1="${w.start[1]}" x2="${w.end[0]}" y2="${w.end[1]}" style="stroke-width:${Math.max(w.thickness_m || 0.1, sw(WALL_MIN_PX)) + sw(1)}px"/>`
    + endMarks(w, sw, 7, `class="wall-end"`, 2.5) + box + texts;
}

/** 선분 l(굵기 반 half)이 글자 상자 b에 gap 안으로 닿는지 */
function crosses(l, b, gap) {
  const m = l.half + gap, x0 = b.x - b.w / 2 - m, x1 = b.x + b.w / 2 + m, y0 = b.y - b.h / 2 - m, y1 = b.y + b.h / 2 + m;
  let lo = 0, hi = 1;
  for (const [p, d, min, max] of [[l.a[0], l.b[0] - l.a[0], x0, x1], [l.a[1], l.b[1] - l.a[1], y0, y1]]) {
    if (Math.abs(d) < 1e-12) { if (p <= min || p >= max) return false; continue; }
    const u = (min - p) / d, v = (max - p) / d;
    lo = Math.max(lo, Math.min(u, v)); hi = Math.min(hi, Math.max(u, v));
  }
  return lo < hi;
}

// 배치 제품 사각형 (yaw = 정면 방향, 폭 축 = yaw - 90°). 정면 쪽 변에 굵은 선
export function placedSvg(p, sw, selected = false, ghost = false, [g0, g1] = [0, 0]) { // g: 직접 그린 벽을 꼭짓점까지 늘일 길이 (wallcorner.endGrow)
  const [w_, , d_] = p.size_m;
  const deg = ((p.yaw_rad - Math.PI / 2) * 180) / Math.PI;
  const [x, y] = p.center_xz;
  const v = p.verdict || "unknown";
  const kind = String(p.sku || "").startsWith("decor:") ? p.sku.slice(6) : "";
  if (kind === "wall" || kind === "partition") // 세운 벽은 벽처럼 채워 그린다
    return `<g class="placed built v-${v}${selected ? " sel" : ""}${ghost ? " ghost" : ""}" ${p.placement_id ? `data-pl="${esc(p.placement_id)}"` : ""} transform="rotate(${deg} ${x} ${y})">
    <rect x="${x - w_ / 2 - g0}" y="${y - d_ / 2}" width="${w_ + g0 + g1}" height="${d_}" style="stroke-width:${sw(1)}px"/></g>`;
  if (hasSymbol(kind)) // 가구는 기호로, 판정 색은 바깥 테두리로만
    return `<g class="placed furn v-${v}${selected ? " sel" : ""}${ghost ? " ghost" : ""}" ${p.placement_id ? `data-pl="${esc(p.placement_id)}"` : ""} transform="rotate(${deg} ${x} ${y})">
    <rect x="${x - w_ / 2}" y="${y - d_ / 2}" width="${w_}" height="${d_}" rx="0.03" style="stroke-width:${sw(selected ? 2 : 1)}px"/>
    <g class="sym" transform="translate(${x} ${y})">${furnitureSymbol(kind, w_, d_)}</g></g>`;
  // 장 칸에 끼운 빌트인: 위로 상판이 이어지므로 상판을 먼저 깔고, 그 아래 제품은 점선으로 (도면에서 상판 밑 가전을 그리는 방식)
  const c = !ghost && p.slot;
  if (c) return `<g class="placed under v-${v}${selected ? " sel" : ""}" ${p.placement_id ? `data-pl="${esc(p.placement_id)}"` : ""} transform="rotate(${deg} ${x} ${y})">
    <rect class="counter" x="${x - w_ / 2 - c.left_m}" y="${y + c.off_m - c.depth_m / 2}" width="${w_ + c.left_m + c.right_m}" height="${c.depth_m}"/>
    <rect x="${x - w_ / 2}" y="${y - d_ / 2}" width="${w_}" height="${d_}" style="stroke-width:${sw(selected ? 2 : 1)}px"/>
    <line x1="${x - w_ / 2}" y1="${y + d_ / 2}" x2="${x + w_ / 2}" y2="${y + d_ / 2}" class="front" style="stroke-width:${sw(3)}px"/></g>`;
  return `<g class="placed v-${v}${selected ? " sel" : ""}${ghost ? " ghost" : ""}" ${p.placement_id ? `data-pl="${esc(p.placement_id)}"` : ""} transform="rotate(${deg} ${x} ${y})">
    <rect x="${x - w_ / 2}" y="${y - d_ / 2}" width="${w_}" height="${d_}" style="fill:${esc(p.hex || "#fff")};stroke-width:${sw(selected ? 3 : 2)}px"/>
    <line x1="${x - w_ / 2}" y1="${y + d_ / 2}" x2="${x + w_ / 2}" y2="${y + d_ / 2}" class="front" style="stroke-width:${sw(4)}px"/></g>`;
}

