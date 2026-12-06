// 평면도 (SVG). 평면 좌표 (x, y) = 3D (x, z), 단위 m
import { esc, OBJ, PURPOSE } from "./core.js";
import { furnitureSymbol, hasSymbol, roomOutline } from "./symbols.js";
import { lookOf } from "./furncolors.js";

const WALL_MIN_PX = 5;   // 멀리서 봐도 벽이 이보다 가늘어지지 않게
const symbolAt = (kind, x, y, deg, w, d, extra = "") => `<g class="sym${extra}" transform="translate(${x} ${y}) rotate(${deg})">${furnitureSymbol(kind, w, d)}</g>`;
// 평면도 글자: 좌표가 m라 글자 크기가 1보다 작으면 Chrome이 자간을 크게 틀려 글자가 겹친다.
// TEXT_UP배 크게 쓰고 scale로 줄인다 (보이는 크기·자리는 같다). size = 보이는 글자 크기 (m)
const TEXT_UP = 1000;
export const svgText = (x, y, size, body, attrs = "", style = "") =>
  `<text transform="scale(${1 / TEXT_UP})" x="${x * TEXT_UP}" y="${y * TEXT_UP}" ${attrs} style="font-size:${size * TEXT_UP}px${style ? ";" + style : ""}">${body}</text>`;

export function planView(svg, room, opts = {}) {
  const pts = room.walls.flatMap((w) => [w.start, w.end]);
  const minX = Math.min(...pts.map((p) => p[0])), maxX = Math.max(...pts.map((p) => p[0]));
  const minY = Math.min(...pts.map((p) => p[1])), maxY = Math.max(...pts.map((p) => p[1]));
  const pad = 0.5;
  svg.setAttribute("viewBox", `${minX - pad} ${minY - pad} ${maxX - minX + 2 * pad} ${maxY - minY + 2 * pad}`);
  const k = (maxX - minX + 2 * pad) / 600; // 화면 1px ≈ k m
  const sw = (px) => px * k;
  const wallLen = (w) => (w.measured?.length_m ?? w.scanned.length_m);
  // 바닥: 벽이 이어져 방을 이루면 그 안을 밝게 칠해 방 모양이 먼저 보이게 한다
  const outline = roomOutline(room.walls);
  let html = outline ? `<polygon class="floor" points="${outline.map((p) => p.join(",")).join(" ")}"/>` : "";
  html += `<g class="grid">`;  // 1 m 격자
  for (let gx = Math.ceil(minX - pad); gx <= maxX + pad; gx++) html += `<line x1="${gx}" y1="${minY - pad}" x2="${gx}" y2="${maxY + pad}" style="stroke-width:${sw(1)}px"/>`;
  for (let gy = Math.ceil(minY - pad); gy <= maxY + pad; gy++) html += `<line x1="${minX - pad}" y1="${gy}" x2="${maxX + pad}" y2="${gy}" style="stroke-width:${sw(1)}px"/>`;
  html += `</g>`;
  for (const z of opts.zones || []) {
    const cls = z.purpose in { kitchen: 1, living: 1 } ? z.purpose : "other";
    const c = z.polygon_m.reduce((a, p) => [a[0] + p[0] / z.polygon_m.length, a[1] + p[1] / z.polygon_m.length], [0, 0]);
    html += `<polygon class="zone ${cls}" data-zone="${esc(z.zone_id)}" points="${z.polygon_m.map((p) => p.join(",")).join(" ")}" style="stroke-width:${sw(2)}px"/>`;
    html += svgText(c[0], c[1], sw(13), esc(z.name || PURPOSE[z.purpose] || z.purpose), `text-anchor="middle"`, "font-weight:700");
  }
  html += `<g id="overlay">${opts.overlay || ""}</g>`;
  const hidden = new Set(opts.hidden || []);
  for (const o of room.objects) {
    const [x, , zz] = o.position;
    const deg = (o.yaw_rad * 180) / Math.PI;
    const cls = `obj${hidden.has(o.object_id) ? " gone" : ""}${opts.selectedObj === o.object_id ? " sel" : ""}`;
    const kind = lookOf(o.category, o.bbox_m.h), drawn = hasSymbol(kind) && !hidden.has(o.object_id);
    html += `<rect class="${cls}${drawn ? " has-sym" : ""}" data-obj="${esc(o.object_id)}" x="${x - o.bbox_m.w / 2}" y="${zz - o.bbox_m.d / 2}" width="${o.bbox_m.w}" height="${o.bbox_m.d}" transform="rotate(${deg} ${x} ${zz})" stroke-width="${sw(1)}"/>`;
    if (drawn) html += symbolAt(kind, x, zz, deg, o.bbox_m.w, o.bbox_m.d, opts.selectedObj === o.object_id ? " sel" : "");
    else if (!hidden.has(o.object_id)) html += svgText(x, zz, sw(10), esc(OBJ[o.category] || o.category), `text-anchor="middle" dominant-baseline="middle" fill="#6b6f76"`, "pointer-events:none");
  }
  for (const w of room.walls) {
    const sel = opts.selectedWall === w.wall_id ? " sel" : "";
    html += `<line class="wall${w.measured ? " measured" : ""}${sel}" data-wall="${w.wall_id}" x1="${w.start[0]}" y1="${w.start[1]}" x2="${w.end[0]}" y2="${w.end[1]}" style="stroke-width:${Math.max(w.thickness_m || 0.1, sw(WALL_MIN_PX))}px;cursor:pointer"/>`;
  }
  html += wallLabels(room.walls, sw, (minX + maxX) / 2, (minY + maxY) / 2, wallLen);
  const walls = Object.fromEntries(room.walls.map((w) => [w.wall_id, w]));
  for (const o of room.openings) {
    const w = walls[o.wall_id];
    if (!w) continue;
    const dx = w.end[0] - w.start[0], dy = w.end[1] - w.start[1], L = Math.hypot(dx, dy) || 1;
    const a = o.offset_m / L, b = (o.offset_m + o.width_m) / L;
    if ((opts.hiddenOpenings || []).includes(o.opening_id)) continue;
    const p1 = [w.start[0] + dx * a, w.start[1] + dy * a], p2 = [w.start[0] + dx * b, w.start[1] + dy * b];
    const thick = Math.max(w.thickness_m || 0.1, sw(WALL_MIN_PX)) + sw(1);
    html += `<line class="${o.type === "window" ? "window" : o.type === "opening" ? "door opening" : "door"}" x1="${p1[0]}" y1="${p1[1]}" x2="${p2[0]}" y2="${p2[1]}" style="stroke-width:${thick}px"/>`;
    if (o.type === "opening") continue; // 문 없이 트인 곳: 벽만 비운다 (문짝·여는 호 없음)
    if (o.type === "window") { // 창: 벽 두께만큼 비우고 가운데 유리 선
      html += `<line class="glass" x1="${p1[0]}" y1="${p1[1]}" x2="${p2[0]}" y2="${p2[1]}"/>`;
    } else { // 문: 문짝과 열리는 호. 도면에서 읽은 문은 열리는 쪽(swing: 벽 start→end를 따라 서서 left·right)과 경첩 끝(hinge) 그대로,
      // 모르면(스캔한 문) 집 가운데 쪽으로, 문 시작 쪽이 경첩
      let nx = -dy / L, ny = dx / L;
      const cx = (minX + maxX) / 2, cy = (minY + maxY) / 2;
      if (o.swing) { if (o.swing === "right") { nx = -nx; ny = -ny; } }
      else if ((p1[0] + nx - cx) ** 2 + (p1[1] + ny - cy) ** 2 > (p1[0] - cx) ** 2 + (p1[1] - cy) ** 2) { nx = -nx; ny = -ny; }
      const sweep = nx * dy - ny * dx > 0 ? 1 : 0;
      const leaf = (h, r, to, sw) => `<path class="swing" d="M ${h[0]} ${h[1]} L ${h[0] + nx * r} ${h[1] + ny * r} A ${r} ${r} 0 0 ${sw} ${to[0]} ${to[1]}"/>`;
      if (o.hinge === "both") { // 양개문: 양 끝에 반 폭 문짝 둘
        const mid = [(p1[0] + p2[0]) / 2, (p1[1] + p2[1]) / 2];
        html += leaf(p1, o.width_m / 2, mid, sweep) + leaf(p2, o.width_m / 2, mid, 1 - sweep);
      } else if (o.hinge === "end") html += leaf(p2, o.width_m, p1, 1 - sweep);
      else html += leaf(p1, o.width_m, p2, sweep);
    }
  }
  for (const p of opts.placements || []) html += placedSvg(p, sw, opts.selectedPl === p.placement_id || (opts.selectedMany || []).includes(p.placement_id));
  for (const c of opts.hoodCandidates || []) {  // 후드 후보 (미확정): 점선 테두리와 이름표만. 인덕션을 가리지 않게 속은 비운다
    const [w, , d] = c.size_m, [x, y] = c.center_xz, deg = ((c.yaw_rad - Math.PI / 2) * 180) / Math.PI;
    html += `<g class="hood-cand" data-cand="${esc(c.id)}"><rect transform="rotate(${deg} ${x} ${y})" x="${x - w / 2}" y="${y - d / 2}" width="${w}" height="${d}" rx="0.02" style="stroke-width:${sw(1.5)}px;stroke-dasharray:${sw(5)} ${sw(4)}"/>
      ${svgText(x, y - Math.max(w, d) / 2 - sw(5), sw(10), "후드 후보 · 미확정", `text-anchor="middle"`)}</g>`;
  }
  if (opts.northDeg != null) {  // 나침반: 평면도 오른쪽 위
    const r = sw(18), cx = maxX + pad - sw(26), cy = minY - pad + sw(26);
    html += `<g class="compass" transform="rotate(${opts.northDeg} ${cx} ${cy})"><circle cx="${cx}" cy="${cy}" r="${r}" style="stroke-width:${sw(1)}px"/>
      <path d="M ${cx} ${cy - r * 0.85} L ${cx + r * 0.32} ${cy + r * 0.2} L ${cx} ${cy} L ${cx - r * 0.32} ${cy + r * 0.2} Z"/>
      ${svgText(cx, cy - r - sw(4), sw(11), "N", `text-anchor="middle"`, "font-weight:700")}</g>`;
  }
  {  // 축척 막대 1 m: 평면도 왼쪽 아래
    const x0 = minX - pad + sw(14), y0 = maxY + pad - sw(14), t = sw(4);
    html += `<g class="scale"><path d="M ${x0} ${y0 - t} V ${y0} H ${x0 + 1} V ${y0 - t}" style="stroke-width:${sw(1.5)}px"/>
      ${svgText(x0 + 0.5, y0 - sw(7), sw(10), "1 m", `text-anchor="middle"`)}</g>`;
  }
  html += `<g id="ghost"></g><g id="draft"></g>`;
  svg.innerHTML = html;
  const toWorld = (ev) => {
    const pt = svg.createSVGPoint();
    pt.x = ev.clientX; pt.y = ev.clientY;
    const p = pt.matrixTransform(svg.getScreenCTM().inverse());
    const snap = (v) => Math.round(v / 0.05) * 0.05;
    return [snap(p.x), snap(p.y)];
  };
  return { toWorld, sw };
}

/** 벽 이름표: 벽 바깥쪽(집 가운데 반대)에. 긴 벽부터 놓고, 이미 놓은 이름표와 겹치는 것은 뺀다
 *  (짧은 벽·가까운 나란한 벽 이름표가 겹쳐 읽을 수 없었다. 뺀 벽도 눌러 고르면 길이가 보인다) */
const CHAR_EM = 0.6; // 이름표 글자 하나 폭 (글자 크기 배)
function wallLabels(walls, sw, cx, cy, wallLen) {
  const placed = [], f = sw(11);
  let out = "";
  for (const w of [...walls].sort((a, b) => wallLen(b) - wallLen(a))) {
    const mx = (w.start[0] + w.end[0]) / 2, my = (w.start[1] + w.end[1]) / 2;
    const dx = w.end[0] - w.start[0], dy = w.end[1] - w.start[1], L = Math.hypot(dx, dy) || 1;
    let nx = -dy / L, ny = dx / L;
    if ((mx + nx - cx) ** 2 + (my + ny - cy) ** 2 < (mx - cx) ** 2 + (my - cy) ** 2) { nx = -nx; ny = -ny; }
    const text = `${w.wall_id} ${wallLen(w).toFixed(3)}m`;
    const box = { x: mx + nx * sw(22), y: my + ny * sw(22), w: text.length * CHAR_EM * f, h: f };
    if (placed.some((b) => Math.abs(b.x - box.x) < (b.w + box.w) / 2 && Math.abs(b.y - box.y) < (b.h + box.h) / 2)) continue;
    placed.push(box);
    out += svgText(box.x, box.y, f, text, `text-anchor="middle" dominant-baseline="middle"`);
  }
  return out;
}

// 배치 제품 사각형 (yaw = 정면 방향, 폭 축 = yaw - 90°). 정면 쪽 변에 굵은 선
export function placedSvg(p, sw, selected = false, ghost = false) {
  const [w_, , d_] = p.size_m;
  const deg = ((p.yaw_rad - Math.PI / 2) * 180) / Math.PI;
  const [x, y] = p.center_xz;
  const v = p.verdict || "unknown";
  const kind = String(p.sku || "").startsWith("decor:") ? p.sku.slice(6) : "";
  if (kind === "wall" || kind === "partition") // 세운 벽은 벽처럼 채워 그린다
    return `<g class="placed built v-${v}${selected ? " sel" : ""}${ghost ? " ghost" : ""}" ${p.placement_id ? `data-pl="${esc(p.placement_id)}"` : ""} transform="rotate(${deg} ${x} ${y})">
    <rect x="${x - w_ / 2}" y="${y - d_ / 2}" width="${w_}" height="${d_}" style="stroke-width:${sw(1)}px"/></g>`;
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

