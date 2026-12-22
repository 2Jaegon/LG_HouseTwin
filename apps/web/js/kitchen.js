// 빌트인 주방 화면: 라이브러리 타일, 오른쪽 맞춤장 패널(공식 기준 판정 · 3D 문 열림 근사 · 치수·부재 · 마감).
// 판정 숫자는 서버(cab_check)가 낸 값만 보여 준다. 문 열림 근사는 cabinet.js doorCheck가 계산한다.
import { paneTabs, paneAttr, wirePaneTabs } from "./panetabs.js";
import { boxObstacle, cabObstacles, doorCheck, doorsOf, leafCorners, KIND_LABEL, OPEN_DEG, STEP_DEG } from "./cabinet.js";
import { bayCardHtml } from "./baycard.js";
import { span } from "./collide.js";
import { esc } from "./core.js";
import { appListHtml, wirePickList } from "./cabpick.js";
import { cabinetSection } from "./catalogsections.js";
import { regions } from "./cabinner.js";
import { cabInnerHtml, outerFigHtml, wireCabInner, wireOuterFig } from "./cabinnerpanel.js";

export const CAB_PREFIX = "decor:cab_";
export const cabKindOf = (sku) => (typeof sku === "string" && sku.startsWith(CAB_PREFIX) ? sku.slice(CAB_PREFIX.length) : null);
// 본체·장 비교는 공식 설치 규칙으로 승격하지 않는다. 상세 수치와 출처는 서버 값을 그대로 쓴다.
export const cabinetCheckLabel = (check) => check?.rule_id ? "LG 공식 기준" : "본체·장 치수 비교";
// 장 본체가 바닥에 들어가도 내부 가전의 설치 불가·미확인을 초록 배너로 덮지 않는다.
export function cabinetBadgeReview(placement, bodyVerdict) {
  const order = {fit:0, conditional:1, unknown:2, no_fit:3}, check = placement?.cab_check;
  const result = {verdict:bodyVerdict, summary:null};
  if (!placement?.cab || !check || !(check.verdict in order)) return result;
  return order[check.verdict] > order[bodyVerdict]
    ? {verdict:check.verdict, summary:check.summary || null} : result;
}
// 기존 장 검토에서는 일반 냉장고도 비교한다. 새 장은 빌트인 모델이 있는 제품군(냉장고·식기세척기·인덕션)은 빌트인만,
// 빌트인 모델이 없는 제품군(세탁기·스타일러·오븐·전자레인지·TV)은 일반 모델도 넣는다 (장 크기는 몸체 + 설치 여유로 잡는다)
const BUILT_IN = ["built_in", "built_in_look"];
export function cabinetCandidates(catalog, hosts, mode, ruleSkus) {
  const live = (p) => hosts.includes(p.category) && p.listed !== false && ["ACTIVE", "SOLD_OUT"].includes(p.sale_status) && p.product_dims_mm?.w;
  const hasBuiltIn = new Set(catalog.filter((p) => live(p) && BUILT_IN.includes(p.install_type)).map((p) => p.category));
  return catalog.filter(p => live(p)
    && (BUILT_IN.includes(p.install_type) || !hasBuiltIn.has(p.category)
      || (mode === "existing" && ["refrigerator", "kimchi_refrigerator", "freezer"].includes(p.category))))
    .map(p => ({sku:p.sku, name:p.name, rule:ruleSkus.has(p.sku), dims:p.product_dims_mm}))
    .sort((a,b) => b.rule-a.rule || a.name.localeCompare(b.name, "ko"));
}
const HOST_KINDS = new Set(["fridge", "dishwasher", "oven_tall", "cooktop_base", "tvwall", "appliance_tall", "furniture"]);
const VERDICT_KO = { fit: "적합", conditional: "조건부", no_fit: "불가", unknown: "판정 불가" };
const MARK = { fit: "✓", conditional: "!", no_fit: "✕", unknown: "?" };
const CHECK_KO = { ok: "맞음", blocked: "불가", check: "확인 필요", site: "현장 확인", none: "공식 자료 없음" };
const SRC_KO = { designed: "설계값", measured: "실측값", scanned: "스캔값" };
const mm = (v) => (v == null ? "–" : `${Math.round(v).toLocaleString("ko-KR")}`);

// 정면에서 본 선 그림 (라이브러리 타일)
const ICON = {
  fridge: `<rect x="9" y="4" width="30" height="40" rx="1"/><path d="M13 14h22v28H13zM24 14v28M13 8h22"/>`,
  dishwasher: `<path d="M6 16h36M8 16v26M40 16v26"/><rect x="13" y="20" width="22" height="22" rx="1"/><path d="M17 24h14"/>`,
  sink: `<path d="M6 18h36M8 18v24h32V18M24 18v24"/><path d="M18 18v-3a6 6 0 0 1 12 0"/><path d="M28 31v3M20 31v3"/>`,
  drawer: `<path d="M6 16h36"/><rect x="9" y="18" width="30" height="24" rx="1"/><path d="M9 25h30M9 33h30M21 21.5h6M21 29h6M21 37h6"/>`,
  wall: `<rect x="7" y="10" width="34" height="20" rx="1"/><path d="M24 10v20M20 26v-3M28 26v-3"/>`,
  pantry: `<rect x="14" y="4" width="20" height="40" rx="1"/><path d="M14 40h20M30 20v8"/>`,
  glass_wall: `<rect x="7" y="10" width="34" height="20" rx="1"/><path d="M24 10v20M11 14h9v12h-9zM28 14h9v12h-9zM11 20h9M28 20h9"/>`,
  counter: `<path d="M4 20h40v5H4z"/><path d="M8 25v16M40 25v16"/>`,
  filler: `<path d="M20 6v36M28 6v36M20 6h8M20 42h8"/>`,
  end_panel: `<path d="M18 6h4v36h-4zM22 6l8 4v30l-8 2"/>`,
  base: `<path d="M6 16h36"/><rect x="9" y="18" width="30" height="22" rx="1"/><path d="M24 18v22M20 24v4M28 24v4M9 40v2M39 40v2"/>`,
  tall: `<rect x="14" y="4" width="20" height="40" rx="1"/><path d="M14 22h20M30 12v5M30 27v5"/>`,
  glass_tall: `<rect x="14" y="4" width="20" height="40" rx="1"/><path d="M17 7h14v34H17zM17 16h14M17 26h14"/>`,
  low: `<rect x="5" y="26" width="38" height="14" rx="1"/><path d="M24 26v14M20 31h0M7 40v2M41 40v2"/><rect x="14" y="10" width="20" height="13" rx="1"/>`,
  low_wall: `<rect x="5" y="24" width="38" height="12" rx="1"/><path d="M5 30h38M21 27h6M21 33h6"/><rect x="14" y="8" width="20" height="12" rx="1"/>`,
  corner: `<path d="M6 16h36v16H24v12H6z"/><path d="M6 20h18v20M24 20v12"/>`,
  island_storage: `<path d="M4 18h40v4H4z"/><rect x="8" y="22" width="32" height="18" rx="1"/><path d="M8 28h32M8 34h32"/>`,
  tvwall: `<rect x="3" y="6" width="42" height="36" rx="1"/><path d="M12 6v36M36 6v36M12 14h24M12 32h24"/><rect x="15" y="17" width="18" height="12" rx="1"/>`,
  oven_tall: `<rect x="14" y="4" width="20" height="40" rx="1"/><path d="M14 16h20M14 30h20M17 19h14v8H17zM14 37h20"/>`,
  cooktop_base: `<path d="M6 16h36"/><rect x="9" y="18" width="30" height="22" rx="1"/><circle cx="18" cy="14" r="2.5"/><circle cx="30" cy="14" r="2.5"/><path d="M9 29h30"/>`,
  hood_cab: `<rect x="12" y="6" width="24" height="12" rx="1"/><path d="M16 18h16l6 10H10z"/>`,
  furniture: `<rect x="10" y="4" width="28" height="40" rx="1"/><path d="M10 13h28M24 4v9M21 8.5h-1M28 8.5h-1"/>`,
};
export function kitchenLibHtml(kinds, section = "all") {
  const tile = (k) => `<button class="dtile cab-tile" data-decor="${CAB_PREFIX}${k.kind}" title="${esc(k.label)} 놓기">
      <span class="dimg"><svg viewBox="0 0 48 48" aria-hidden="true">${ICON[k.kind] || (k.kind === "appliance_tall" ? ICON.oven_tall : "")}</svg></span><span>${esc(k.label)}</span></button>`;
  const one = kinds.filter((k) => k.stage === 1);
  const sec = (title, list, note = "") => `<section class="dsec"><h3>${title}</h3>${note}<div class="dgrid">${list.map(tile).join("")}</div></section>`;
  const next = kinds.filter((k) => k.stage === 2).map((k) => k.label).join(" · ");
  return (section === "all" || section === "cabinets" ? sec("가전 맞춤장", one.filter(k => cabinetSection(k) === "cabinets")) : "")
    + (section === "all" || section === "furniture" ? sec("빌트인 가구", one.filter(k => cabinetSection(k) === "furniture")) : "")
    + (next ? `<p class="hint-sm cab-next">다음 단계: ${esc(next)}</p>` : "");
}

/** 3D 문 열림 근사 검사. 장 안 가전의 문을 3°마다 90°까지 열어 보고 측판·옆 장·손잡이·걸레받이·아일랜드·벽에 걸리는지 본다 */
export function doorReport({ cab, app, product, placements, room, hidden = {} }) {
  if (!cab || !app || !product) return null;
  const a = { xz: app.center_xz, yaw: app.yaw_rad, base: app.base_m || 0, w: app.size_m[0] * 1000, h: app.size_m[1] * 1000, d: app.size_m[2] * 1000,
    category: product.category, bottomMm: cab.cab_check?.door_bottom_mm };
  if (!doorsOf(a).length) return null;
  const obs = [...cabObstacles(cab, { host: true })];
  for (const q of placements) {
    if (q.placement_id === app.placement_id || q.placement_id === cab.placement_id || !q.size_m) continue;
    if (q.sku === "decor:rug" || q.sku === "decor:window") continue;
    if (q.cab) { obs.push(...cabObstacles(q)); continue; }
    const label = q.sku === "decor:island" || q.sku === "decor:islandtable" ? "아일랜드" : q.label || "옆 가구";
    obs.push(boxObstacle(q.placement_id, label, q.center_xz, q.yaw_rad, q.size_m[0], q.size_m[2], ...span(q))); // 판정 상자와 같은 높이
  }
  const goneWalls = new Set(hidden.walls || []), goneObj = new Set(hidden.objects || []);
  for (const w of room?.walls || []) {
    if (goneWalls.has(w.wall_id)) continue;
    const dx = w.end[0] - w.start[0], dz = w.end[1] - w.start[1], L = Math.hypot(dx, dz);
    if (L < 1e-3) continue;
    obs.push(boxObstacle(w.wall_id, "벽", [(w.start[0] + w.end[0]) / 2, (w.start[1] + w.end[1]) / 2], Math.atan2(dz, dx) + Math.PI / 2, L, w.thickness_m || 0.1, 0, 3));
  }
  for (const o of room?.objects || []) {
    if (goneObj.has(o.object_id)) continue;
    obs.push(boxObstacle(o.object_id, "스캔한 가구", [o.position[0], o.position[2]], o.yaw_rad, o.bbox_m.w, o.bbox_m.d, o.position[1] - o.bbox_m.h / 2, o.position[1] + o.bbox_m.h / 2));
  }
  const res = doorCheck(a, obs);
  const ds = doorsOf(a);
  // 3D 경고: 걸린 문짝은 처음 걸린 각도의 모습을 빨갛게
  const warn = res.hits.map((h) => ({ corners: leafCorners(a, ds[h.door], h.fromDeg), hit: true }));
  return { ...res, warn, show: ds.map((d) => ({ corners: leafCorners(a, d, OPEN_DEG), hit: false })) };
}

/** 아일랜드 서랍을 끝까지 뺐을 때 앞(수납 쪽)으로 남는 통로 (3D 근사). 통로 600 mm는 fit-rules의 일반 통행 기준 */
export const PASSAGE_MM = 600;
export function islandPassage(x, placements, room, hidden = {}) {
  if (!x?.cab || x.cab.kind !== "island_storage") return null;
  const c = x.cab, W = c.outer_mm.w, D = c.outer_mm.d, st = c.parts?.storage || "front", oh = c.parts?.overhang || 0;
  const body = D - (st === "both" ? 40 : oh + 20);
  const pull = Math.min(500, Math.round((st === "both" ? body / 2 : body) * 0.85));
  const yaw = x.yaw_rad, f = [Math.cos(yaw), Math.sin(yaw)], u = [Math.cos(yaw - Math.PI / 2), Math.sin(yaw - Math.PI / 2)];
  const segs = [];
  const goneW = new Set(hidden.walls || []), goneO = new Set(hidden.objects || []);
  for (const w of room?.walls || []) if (!goneW.has(w.wall_id)) segs.push([w.start, w.end]);
  const box = (cx, cz, yw, w, d) => {
    const a = [Math.cos(yw - Math.PI / 2), Math.sin(yw - Math.PI / 2)], b = [Math.cos(yw), Math.sin(yw)];
    const P = (s, t) => [cx + a[0] * s + b[0] * t, cz + a[1] * s + b[1] * t];
    const q = [P(-w / 2, -d / 2), P(w / 2, -d / 2), P(w / 2, d / 2), P(-w / 2, d / 2)];
    for (let i = 0; i < 4; i++) segs.push([q[i], q[(i + 1) % 4]]);
  };
  for (const q of placements) if (q.placement_id !== x.placement_id && q.size_m && !q.hung && q.sku !== "decor:rug" && q.in_cab !== x.placement_id) box(q.center_xz[0], q.center_xz[1], q.yaw_rad, q.size_m[0], q.size_m[2]);
  for (const o of room?.objects || []) if (!goneO.has(o.object_id)) box(o.position[0], o.position[2], o.yaw_rad, o.bbox_m.w, o.bbox_m.d);
  const ray = (p, d) => { // 가장 가까운 선분까지 (m)
    let best = Infinity;
    for (const [a, b] of segs) {
      const e = [b[0] - a[0], b[1] - a[1]], den = d[0] * e[1] - d[1] * e[0];
      if (Math.abs(den) < 1e-9) continue;
      const t = ((a[0] - p[0]) * e[1] - (a[1] - p[1]) * e[0]) / den, s2 = ((a[0] - p[0]) * d[1] - (a[1] - p[1]) * d[0]) / den;
      if (t > 1e-4 && s2 >= 0 && s2 <= 1) best = Math.min(best, t);
    }
    return best;
  };
  const sides = st === "both" ? [1, -1] : st === "front" ? [1] : [-1];
  let worst = Infinity;
  for (const sg of sides) {
    const face = sg > 0 ? D / 2 - (st === "front" ? 20 : 20) : -D / 2 + 20;
    for (const k of [-0.4, 0, 0.4]) {
      const p = [x.center_xz[0] + u[0] * k * W / 1000 + f[0] * sg * face / 1000, x.center_xz[1] + u[1] * k * W / 1000 + f[1] * sg * face / 1000];
      worst = Math.min(worst, ray(p, [f[0] * sg, f[1] * sg]) * 1000 - pull);
    }
  }
  if (!Number.isFinite(worst)) return { ok: true, gap_mm: null, need_mm: PASSAGE_MM, text: "서랍 앞으로 막는 것이 없어요" };
  const gap = Math.round(worst);
  const ok = gap >= PASSAGE_MM;
  return { ok, gap_mm: gap, need_mm: PASSAGE_MM, pull_mm: pull,
    text: gap < 0 ? "서랍을 끝까지 열면 벽이나 가구에 닿아요" : ok ? `서랍을 끝까지 열어도 앞으로 ${gap.toLocaleString("ko-KR")} mm 남아 지나갈 수 있어요` : `서랍을 끝까지 열면 앞으로 ${gap.toLocaleString("ko-KR")} mm만 남아 지나가기 좁아요` };
}

// ---------- 오른쪽 패널 ----------
const PART_ROWS = [
  ["side_l", "왼쪽 측판"], ["side_r", "오른쪽 측판"], ["upper_h", "위 수납장 높이"], ["counter", "상판 두께"], ["back", "뒷판 (0 = 없음)"],
  ["toe_kick", "걸레받이 높이"], ["toe_recess", "걸레받이 들임"], ["filler_l", "왼쪽 틈막이판"], ["filler_r", "오른쪽 틈막이판"],
  ["end_l", "왼쪽 측면 마감판"], ["end_r", "오른쪽 측면 마감판"],
  ["leg_b", "꺾인 쪽 길이"], ["overhang", "상판 돌출 (앉는 쪽)"], ["side_w", "좌우 수납 폭"], ["media_h", "아래 미디어장 높이"],
  ["niche_y", "가운데 칸 밑 높이"], ["niche_h", "가운데 칸 높이"], ["vent", "통풍 여유"], ["cutout_w", "상판 타공 폭 (공식 값)"], ["cutout_d", "상판 타공 깊이 (공식 값)"],
];
const ENUM_ROWS = [
  ["style", "문짝", { door: "여닫이", drawer: "서랍", open: "오픈", pullout: "인출", flap: "플랩", homecafe: "홈카페 칸" }],
  ["hinge", "경첩", { r: "오른쪽", l: "왼쪽" }], ["corner", "꺾이는 쪽", { r: "오른쪽", l: "왼쪽" }],
  ["door_leg", "문 달린 쪽", { a: "이 벽 쪽", b: "꺾인 쪽" }], ["storage", "수납 방향", { front: "앞", back: "뒤", both: "양쪽" }],
];
const COUNT_ROWS = [["shelves", "선반"], ["drawers", "서랍"], ["doors", "문짝"]];
const TOGGLES = [["kick_across", "걸레받이를 식기세척기 앞까지 잇기"], ["bowl", "싱크볼·수전"], ["attach_wall", "한쪽을 벽에 붙이기 (반도형)"], ["cable", "TV 뒤 배선 통로"]];
const FIN_ROWS = [["front", "도어·서랍 앞판", "panel"], ["body", "몸통·측면 마감판", "panel"], ["top", "상판", "top"], ["handle", "손잡이·프레임", "handle"]];
const STONE_KINDS = new Set(["sink", "drawer", "dishwasher", "counter", "base", "corner", "cooktop_base", "island_storage"]);

const swatch = (f, on, part) => `<button class="cab-sw k-${esc(f.kind)}${on ? " on" : ""}" data-fpart="${part}" data-fin="${esc(f.id)}" role="radio" aria-checked="${on}"
  title="${esc(f.label)}" aria-label="${esc(f.label)}" style="--sw:${esc(f.hex || "transparent")}"><i></i></button>`;

function verdictHtml(chk, kind) {
  if (chk.review) return bayCardHtml(chk.review, kind); // 가전 기준 맞춤장: 항목별 검토 카드
  const v = chk.verdict;
  const label = cabinetCheckLabel(chk);
  const rows = chk.axes.map((a) => `<tr class="v-${a.verdict}"><th scope="row">${esc(a.label)}</th><td>${esc(a.need_text)}</td>
      <td>${mm(a.have_mm)}<small>${esc(SRC_KO[a.source] || "")}</small></td>
      <td>${a.short_mm ? `<b>${mm(a.short_mm)}</b>` : a.over_mm ? `<b>+${mm(a.over_mm)}</b>` : a.verdict === "unknown" ? "?" : "–"}</td></tr>`).join("");
  const outline = !chk.axes.length ? `<table class="cab-tbl"><thead><tr><th></th><th>제품 외형</th><th>장 안쪽</th><th></th></tr></thead><tbody>${
    ["w", "h", "d"].map((k) => { const o = chk.outline[k]; return `<tr class="v-${o.fits === false ? "no_fit" : "unknown"}"><th scope="row">${{ w: "폭", h: "높이", d: "깊이" }[k]}</th><td>${mm(o.product_mm)}</td><td>${mm(o.have_mm)}</td><td>${o.fits === false ? "<b>작음</b>" : o.fits ? "들어감" : "?"}</td></tr>`; }).join("")}</tbody></table>` : "";
  const front = chk.front ? `<p class="cab-front">정면: ${chk.front.state === "flush" ? "장 앞면과 <b>맞아요</b>"
    : chk.front.state === "protrudes" ? `장 앞면보다 <b>${mm(chk.front.offset_mm)} mm 돌출</b>돼요` : `장 앞면보다 <b>${mm(-chk.front.offset_mm)} mm 들어가요</b>`}</p>` : "";
  const checks = chk.checks.length ? `<ul class="cab-checks">${chk.checks.map((c) => c.status === "ok" ? `<li class="s-ok" title="${esc(c.detail)}"><span>${esc(c.label)}</span><b>${CHECK_KO.ok}</b></li>` : `<li class="s-${c.status}"><span>${esc(c.label)}<small>${esc(c.detail)}</small></span><b>${CHECK_KO[c.status]}</b></li>`).join("")}</ul>` : "";
  const basis = chk.axes.length ? `<details class="cab-basis"><summary>근거</summary><ul>${chk.axes.map((a) => `<li><b>${esc(a.label)}</b> ${esc(a.basis)}${a.note ? ` · ${esc(a.note)}` : ""}</li>`).join("")}</ul>
      <p><a href="${esc(chk.source_url)}" target="_blank" rel="noopener">${esc(chk.source_title)} ↗</a> <span class="muted">${esc(chk.checked_at || "")} 확인</span></p></details>` : "";
  return `<section class="cab-verdict v-${v}" aria-label="${label} 판정" title="${esc(chk.scope)}. ‘적합’은 검사한 범위 기준이에요.">
    <header><span class="mark" aria-hidden="true">${MARK[v]}</span><div title="${esc(chk.summary)}"><h3>${label} · ${VERDICT_KO[v]}</h3>${v === "fit" ? "" : `<p>${esc(chk.summary)}</p>`}</div></header>
    ${front}
    ${chk.axes.length ? `<table class="cab-tbl"><thead><tr><th></th><th>필요</th><th>확보</th><th>부족</th></tr></thead><tbody>${rows}</tbody></table>` : outline}
    ${checks}
    ${basis}
  </section>`;
}

// 판정 카드를 접고 펴는 칸으로: 머리줄만 summary로 (지예 12-17: 적합이면 접어 두고 제품 탭 맨 밑에)
const foldVerdict = (html, open) => html.replace(/^<section class="cab-verdict/, `<details${open ? " open" : ""} class="cab-verdict cab-fold`)
  .replace(/<header>([\s\S]*?)<\/header>/, "<summary><header>$1</header></summary>").replace(/<\/section>\s*$/, "</details>");

function doorHtml(r) {
  if (!r) return "";
  if (r.rigSweep) return ""; // 같은 장의 실제 모델 검사 카드를 문 패널에서 보여 준다
  const what = r.hits.map((h) => `<li><span>${esc(h.label)}</span><b>${h.fromDeg}°부터</b></li>`).join("");
  const why = `문을 ${r.openDeg}°까지 ${r.stepDeg}°마다 열어 봤어요. 문짝을 두께 60 mm 판으로 본 3D 근사예요. LG 공식 판정과 따로 봐요${r.assumed ? ". 문 밑 높이는 기준이 없어 150 mm로 봤어요" : ""}`;
  return `<section class="cab-door ${r.clear ? "ok" : "bad"}" aria-label="3D 문 열림 근사 검사" title="${esc(why)}">
    <h3>3D 문 열림 근사 검사 <span>${r.clear ? "걸림 없음" : "걸림"}</span></h3>
    ${what ? `<ul>${what}</ul>` : ""}
  </section>`;
}

// 붙이기 탭에서 옆에 붙일 수 있는 장 (한 세트로 묶인다, 지예 12-17)
export const ATTACH_OPEN = [["base:open", "오픈 하부장"], ["wall:open", "오픈 상부장"], ["tall:open", "오픈 키큰장"]]; // 문 없는 칸 (지예 12-17)
export const ATTACH_KINDS = [["drawer", "서랍장"], ["sink", "싱크장"], ["base", "하부장"], ["tall", "키큰장"], ["pantry", "팬트리장"], ["glass_tall", "유리장"], ["wall", "상부장"]];
// 빌트인 가전 장: 빈 장으로 붙이고, 제품 탭에서 넣을 제품을 고른다
export const ATTACH_BUILT = [["fridge", "냉장고장"], ["dishwasher", "식기세척기장"], ["oven_tall", "오븐장"], ["appliance_tall", "세탁·가전장"], ["cooktop_base", "인덕션장"], ["hood_cab", "후드장"], ["furniture", "일반 가구장"]]; // 후드장: 인덕션장 위에 (지예 12-17)
const CAB_TABS = [["product", "제품"], ["size", "치수"], ["inner", "안쪽"], ["finish", "마감"], ["set", "붙이기"]];

/** 맞춤장 패널. x = 장 배치, app = 안에 넣은 가전 배치, product = 그 가전 카탈로그, kind = 종류 정보,
 *  finishes = 마감 목록, candidates = 넣을 수 있는 가전 [{sku, name, rule}], others = 다른 맞춤장 [{id, label}], report = doorReport 결과,
 *  page = 보여 줄 탭 (product·size·inner·finish·set), inner = 안쪽 탭에서 고른 칸 (cabinnerpanel.js). 설명 글은 title 툴팁으로 두고 화면에는 숫자와 판정만 */
export function cabPanelHtml({ x, app, product, kind, finishes, candidates = [], others = [], report = null, pick = [], page = null, side = 1, inner = {} }) {
  const c = x.cab, host = HOST_KINDS.has(c.kind), existing = c.mode === "existing";
  const parts = PART_ROWS.filter(([k]) => k in c.parts);
  const divides = Object.keys(regions(c)).length > 0;
  const counts = COUNT_ROWS.filter(([k]) => k in c.parts && !(divides && k !== "doors")); // 선반·서랍 개수는 안쪽 탭에서
  const toggles = TOGGLES.filter(([k]) => k in c.parts);
  const enums = ENUM_ROWS.filter(([k]) => k in c.parts).map(([k, l, o]) => [k, l, k === "style" && kind?.styles?.length ? Object.fromEntries(kind.styles.map((v) => [v, o[v]])) : o]);
  const inside = x.cab_check?.inside_mm;
  const numIn = (name, v, label, opt = "") => `<label class="cab-num"><span>${label}</span><input type="number" inputmode="numeric" min="0" step="1" data-${name} value="${v ?? ""}" ${opt}><i>mm</i></label>`;
  const rule = (s) => candidates.find((q) => q.sku === s)?.rule;
  const appRow = host ? (app ? `<div class="cab-app" title="${esc(app.sku)} · ${rule(app.sku) ? "LG 공식 설치 기준 있음" : "공식 기준 없음 (외형만 비교)"}"><div><b>${esc(product?.name || app.sku)}</b></div>
        <span class="cab-app-act"><button class="ghost small" id="cabOut" title="장은 두고 제품만 빼요. 빈 장에 다른 제품을 넣어 볼 수 있어요">제품 빼기</button><button class="ghost small" id="cabOnly" title="장만 지우고 제품은 그 자리에 둬요">장만 지우기</button></span></div>` : `<p class="cab-empty">빈 장</p>`) : "";
  const picker = host ? `<p class="cab-sub">${app ? "다른 제품으로 바꾸기" : "넣을 제품"}</p>${appListHtml(candidates, app?.sku)}` : "";
  const finRows = FIN_ROWS.filter(([p]) => p !== "top" || STONE_KINDS.has(c.kind)).filter(([p]) => !(c.kind === "counter" && p !== "top"));
  const fin = finRows.map(([part, label, group]) => `<div class="cab-finrow"><span>${label}</span><div class="cab-sws" role="radiogroup" aria-label="${label}">
      ${(finishes[group] || []).map((f) => swatch(f, c.finish[part] === f.id, part)).join("")}</div></div>`).join("")
    + (c.glass ? `<div class="cab-finrow"><span>유리</span><div class="cab-sws" role="radiogroup" aria-label="유리">${(finishes.glass || []).map((f) => swatch(f, c.glass === f.id, "glass")).join("")}</div></div>` : "");
  const many = others.length ? `<div class="cab-many"><span>같이 바꿀 장</span>${others.map((o) => `<label class="chip"><input type="checkbox" data-also="${esc(o.id)}" ${pick.includes(o.id) ? "checked" : ""}>${esc(o.label)}</label>`).join("")}</div>` : "";
  const tabs = CAB_TABS.filter(([k]) => (k !== "product" || host) && (k !== "inner" || divides));
  const on = tabs.some(([k]) => k === page) ? page : tabs[0][0];
  const pg = (k, body) => tabs.some(([t]) => t === k) ? `<div class="cab-page" role="tabpanel" ${paneAttr(k, on)}>${body}</div>` : "";
  const modeSeg = host ? `<div class="seg2 cab-mode" role="group" aria-label="만드는 방법" title="${existing ? "줄자로 잰 장 안쪽 치수를 그대로 써요. 가전을 바꿔도 장 크기는 그대로예요" : "공식 기준이 있는 가전은 안쪽 권장 치수로 장을 맞춰요. 숫자는 설계값이에요"}"><button data-mode="new" aria-pressed="${!existing}" class="${existing ? "" : "on"}">새 장 설계</button><button data-mode="existing" aria-pressed="${existing}" class="${existing ? "on" : ""}">기존 장에 넣기</button></div>` : "";
  const sizePage = `${modeSeg}
      ${outerFigHtml(c)}
      ${host && (existing || app) ? `<p class="cab-sub" title="줄자로 잰 장 안쪽 폭·높이·깊이 셋을 다 넣으면 잰 치수로 최종 판정해요${existing ? "" : ". 넣으면 기존 장으로 바뀌어요"}">장 안쪽 실측</p><form class="cab-measure"><div class="cab-grid">${["w", "h", "d"].map((a) => numIn(`m${a}`, c.measured_mm?.[a], `안쪽 ${{ w: "폭", h: "높이", d: "깊이" }[a]}`, !existing && inside?.[a] != null ? `placeholder="${Math.round(inside[a])}"` : "")).join("")}</div><button class="small" type="submit">잰 값 넣기</button></form>` : ""}
      ${host && !existing && inside ? `<p class="cab-sub" title="가전이 들어가는 칸의 안쪽이에요. 바꾸면 겉 크기(또는 그 칸 높이)가 판재만큼 따라가요">가전 칸 안쪽</p><div class="cab-grid cab-inside">${["w", "h", "d"].map((a) => numIn(`i${a}`, inside[a] ? Math.round(inside[a]) : "", `안쪽 ${{ w: "폭", h: "높이", d: "깊이" }[a]}`)).join("")}</div>` : ""}
      ${host && !existing && app && !kind?.fixed ? `<button class="ghost small cab-fitbtn" id="cabSuggest" title="${rule(app.sku) ? "LG 공식 권장 안쪽 치수로" : "제품 몸체와 설치 여유로"} 장 크기를 다시 잡아요">이 제품에 맞추기</button>` : ""}
      ${"base_mm" in c && c.kind !== "counter" ? `<div class="cab-grid">${numIn("base", c.base_mm, "바닥에서 밑면까지")}</div>` : ""}
      ${parts.length || counts.length || enums.length || toggles.length ? `<details class="cab-sec"><summary>부재·구성</summary>
      ${parts.length ? `<div class="cab-grid parts">${parts.map(([k, l]) => numIn(`p-${k}`, c.parts[k], l)).join("")}</div>` : ""}
      ${counts.length ? `<div class="cab-grid parts">${counts.map(([k, l]) => `<label class="cab-num"><span>${l}</span><input type="number" min="0" max="8" step="1" data-p-${k} value="${c.parts[k]}"><i>개</i></label>`).join("")}</div>` : ""}
      ${enums.length ? `<div class="cab-grid parts">${enums.map(([k, l, o]) => `<label class="cab-num"><span>${l}</span><select data-e-${k}>${Object.entries(o).map(([v, t]) => `<option value="${v}" ${c.parts[k] === v ? "selected" : ""}>${t}</option>`).join("")}</select></label>`).join("")}</div>` : ""}
      ${toggles.map(([k, l]) => `<label class="cab-tog"><input type="checkbox" data-t-${k} ${c.parts[k] ? "checked" : ""}><span>${l}</span></label>`).join("")}</details>` : ""}`;
  const setPage = `<div class="seg2 cab-side" role="group" aria-label="붙일 쪽"><button data-attach-side="-1" class="${side < 0 ? "on" : ""}" aria-pressed="${side < 0}">왼쪽</button><button data-attach-side="1" class="${side > 0 ? "on" : ""}" aria-pressed="${side > 0}">오른쪽</button></div>
      <p class="cab-sub">수납장</p><div class="cab-attach" title="고른 쪽에 붙여 한 세트로 묶어요. 하나를 끌면 같이 움직여요">${ATTACH_KINDS.map(([k, l]) => `<button class="ghost small" data-attach="${k}">${l}</button>`).join("")}</div>
      <p class="cab-sub">문 없는 오픈 칸</p><div class="cab-attach open" title="문 없이 깊이만 있는 칸이에요">${ATTACH_OPEN.map(([k, l]) => `<button class="ghost small" data-attach="${k}">${l}</button>`).join("")}</div>
      <p class="cab-sub">빌트인 가전 장</p><div class="cab-attach built" title="넣을 제품부터 고르면 그 설치 규격대로 장 크기를 정해요">${ATTACH_BUILT.map(([k, l]) => `<button class="ghost small" data-attach="${k}">${l}</button>`).join("")}</div>`;
  return `<div class="cab-panel" data-orig="cab:${esc(x.placement_id)}">
    <div class="cab-head"><div><span class="cab-kicker">맞춤장</span><h2 class="insp-name">${esc(kind?.label || KIND_LABEL[c.kind])}</h2></div>
      <button class="ghost small insp-close" id="inspClose" aria-label="선택 풀기">닫기</button></div>
    ${paneTabs("맞춤장 편집", tabs, on)}
    ${pg("product", `${appRow}${picker}${doorHtml(report)}${x.cab_check ? foldVerdict(verdictHtml(x.cab_check, c.kind), x.cab_check.verdict !== "fit") : ""}`)}
    ${pg("size", sizePage)}
    ${pg("inner", `<div data-ci-slot>${divides ? cabInnerHtml(c, inner) : ""}</div>`)}
    ${pg("finish", `${fin}${many}`)}
    ${pg("set", setPage)}
  </div>`;
}

/** 패널 버튼·입력 연결. on: {close, patch(body), appliance(sku|null, resize), cabOnly(), finish(part, id), also(ids), inner: {st, save, toast, view, done} (cabinnerpanel.js wireCabInner)}
 *  새 장에 다른 제품을 고르면 그 제품 설치 규격대로 장 크기를 다시 잡는다 (지예 12-17 저녁: 장이 제품 규격을 따라야). 기존 장(실측)은 그대로 */
export function wireCabPanel(box, x, on) {
  box.querySelector("#inspClose")?.addEventListener("click", on.close);
  wirePaneTabs(box, (k) => on.page?.(k)); // 다시 그리지 않고 칸만 바꾼다 (보던 탭은 화면이 기억)
  box.querySelectorAll("[data-attach-side]").forEach((b) => b.addEventListener("click", () => on.side?.(Number(b.dataset.attachSide))));
  box.querySelectorAll("[data-attach]").forEach((b) => b.addEventListener("click", () => on.attach?.(b.dataset.attach, Number(box.querySelector("[data-attach-side].on")?.dataset.attachSide || 1), b)));
  box.querySelectorAll(".cab-mode [data-mode]").forEach((b) => b.addEventListener("click", () => {
    if (b.dataset.mode === x.cab.mode) return;
    on.patch(b.dataset.mode === "existing"
      ? { mode: "existing", measured_mm: { w: null, h: null, d: null } } // 설계값은 실측이 아니다: 줄자로 잰 값만 넣는다
      : { mode: "new" });
  }));
  const apps = box.querySelector(".cab-apps");
  if (apps) wirePickList(apps, (sku) => on.appliance(sku, x.cab.mode !== "existing"));
  box.querySelector("#cabOut")?.addEventListener("click", () => on.appliance(null, false));
  box.querySelector("#cabOnly")?.addEventListener("click", () => on.cabOnly?.());
  box.querySelector("#cabSuggest")?.addEventListener("click", () => on.appliance(on.appSku(), true));
  const num = (el) => (el.value === "" ? null : Number(el.value));
  const bind = (sel, make) => box.querySelectorAll(sel).forEach((el) => el.addEventListener("change", () => {
    const v = num(el);
    if (v !== null && (!Number.isFinite(v) || v < 0)) { el.value = ""; return; }
    on.patch(make(el, v));
  }));
  wireOuterFig(box, x.cab);
  if (on.inner) wireCabInner(box.querySelector("[data-ci-slot]"), x.cab, on.inner.st, on.inner);
  bind("[data-ow],[data-oh],[data-od]", (el, v) => ({ outer_mm: { [el.hasAttribute("data-ow") ? "w" : el.hasAttribute("data-oh") ? "h" : "d"]: v } }));
  bind("[data-iw],[data-ih],[data-id]", (el, v) => ({ inside_mm: { [el.hasAttribute("data-iw") ? "w" : el.hasAttribute("data-ih") ? "h" : "d"]: v } })); // 가전 칸 안쪽 (지예 12-17)
  // 장 안쪽 실측은 셋을 한 번에 (칸마다 보내면 느린 서버에서 앞 값이 덮이거나, 다시 그리며 치던 칸이 지워진다)
  box.querySelector(".cab-measure")?.addEventListener("submit", (e) => {
    e.preventDefault();
    const m = {};
    for (const a of "whd") {
      const el = box.querySelector(".cab-measure").querySelector(`[data-m${a}]`), v = num(el);
      if (v !== null && (!Number.isFinite(v) || v <= 0)) { el.value = ""; return; }
      m[a] = v;
    }
    on.patch({ ...(x.cab.mode === "existing" ? {} : { mode: "existing" }), measured_mm: m });
  });
  bind("[data-base]", (_el, v) => ({ base_mm: v }));
  box.querySelectorAll("input[type=number]").forEach((el) => {
    const key = [...el.attributes].map((a) => a.name).find((n) => n.startsWith("data-p-"));
    if (key) el.addEventListener("change", () => { const v = num(el); if (v !== null && v >= 0) on.patch({ parts: { [key.slice(7)]: v } }); });
  });
  box.querySelectorAll("select").forEach((el) => {
    const key = [...el.attributes].map((a) => a.name).find((n) => n.startsWith("data-e-"));
    if (key) el.addEventListener("change", () => on.patch({ parts: { [key.slice(7)]: el.value } }));
  });
  box.querySelectorAll("input[type=checkbox]").forEach((el) => {
    const key = [...el.attributes].map((a) => a.name).find((n) => n.startsWith("data-t-"));
    if (key) el.addEventListener("change", () => on.patch({ parts: { [key.slice(7)]: el.checked } }));
  });
  box.querySelectorAll("[data-fin]").forEach((b) => b.addEventListener("click", () => on.finish(b.dataset.fpart, b.dataset.fin)));
  box.querySelectorAll("[data-also]").forEach((el) => el.addEventListener("change", () => on.also([...box.querySelectorAll("[data-also]:checked")].map((q) => q.dataset.also))));
}

export { STEP_DEG };
