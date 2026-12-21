import { CATEGORY, catalogCategories, catalogMatches, catalogView, productCard } from "./catalogconversation.js";
import { usesFurnitureReview } from "./hauniguided.js";
import { josa } from "./wallbuild.js";
import { kitchenCheckHtml, kitchenQuestions, needsKitchenCheck } from "./kitchencheck.js";
import { skusOf as appsList } from "./planclient.js";
// 벽면 맞춤가구 패널의 시작 흐름: 범위 → 벽 → 가전 여러 개 → 배치안 미리보기 → 적용 (docs/builtin-layout/PROGRESS.md 2026-12-03)
// 사진은 디자인 방향만 고르고 배치·판정은 서버 규칙 엔진(/assembly/plans)이 계산한다. '이 배치안 적용'을 눌러야 저장.
// 여기는 상태 → HTML (순수 함수, node 테스트용)과 상태 바꾸기만. 서버 호출·3D는 wallrun.js가 한다.
import { editorHtml, zoneSummaryHtml, zonePickerHtml } from "./kitchenarea.js";
import { normalizeSite, siteHtml } from "./kitchensite.js";
import { referenceGalleryHtml, referenceResultHtml } from "./referencegallery.js";
import { rankedProducts, recommendationBadge, recommendationsHtml } from "./kitchenrecommendations.js";
import { areaChoiceHtml, spaceFlowHtml, areaFinishHtml, areaResultHtml } from './areadesign.js';

const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);

export const SCOPES = [
  ["kitchen", "주방 전체 꾸미기", "주방 영역을 고르고 여러 형태를 비교해요"],
  ["wall", "벽 한 면 꾸미기", "고른 벽에만 놓아요. 다른 벽과 그쪽 물건은 그대로예요"],
];
export const APP_CATS = Object.entries(CATEGORY);
const ROLE_KO = { tall: "냉장고장", sink: "싱크대", dishwasher: "식기세척기", cooktop: "인덕션" };
export const ISLAND_SHAPES = [["rectangle","직사각형"],["waterfall","워터폴형"],["l_return","ㄱ자 확장형"],["dining_recess","식사 자리 홈형"],["peninsula","연결 반도형"]];
const seatDefaults = (people,count) => Number.isInteger(count)&&count>=1&&count<=12 ? {dining_seats:Math.min(6,count),dining_seats_source:'profile',dining_minimum:1} : people === '4인 이상' ? {dining_seats:4,dining_seats_source:'minimum',dining_minimum:4} : /^[123]인$/.test(people || '') ? {dining_seats:Number(people[0]),dining_seats_source:'profile',dining_minimum:1} : {dining_seats:2,dining_seats_source:'temporary',dining_minimum:1};

/** 새 흐름 상태. 가전 목록(skus)은 범위·벽을 바꿔도 남는다 */
export function newFlow(pre = {}) { // pre: 온보딩에서 고른 구매 예정 가전 {skus, cat}
  // walls: 주방 전체에서 직접 고른 벽 (null = 자동), clear: 치우고 계산할 스캔 가구, area: 다시 계산하는 동안에도 보여 줄 마지막 벽·가구 목록
  return { scope: null, wall_id: null, skus: [...(pre.skus || [])], externalAppliances:pre.externalAppliances===true, cat: pre.cat || "refrigerator", q: "", plans: null, busy: false, error: null, previewId: null, requestSeq: 0,
    walls: null, clear: [], area: null, zones: undefined, zone: undefined, ka: null, status: null,
    wall_range_mm: null, wallOptions: [], site: undefined, siteDirty: false, siteSaving: false,
    island_functions: ["storage", "sink", "cooktop", "mixed"], island_seating: 0,
    // 집 스타일(project.style): 하우니와 같이 쓴다. 머리 '스타일: … [바꾸기]'에서 사진으로 바꾼다
    reference_id: pre.reference_id || null, style_label: pre.style_label || null, styleOpen: false, references: undefined, referenceImageFailures: [],
    dining_mode:'separate',...seatDefaults(pre.people,pre.people_count),dining_seats_edited:false,island_shapes:null,display_tall:'prefer',hood_style:'hidden',recommendations:[] };
}

export const invalidateFlow = (fs) => { fs.plans = null; fs.moreOpen = false; fs.previewId = null; fs.error = null; fs.busy = false; fs.reviewPreviewLoading = false; fs.status = null;fs.areaBusy=false;fs.areaPreview=null;fs.areaError=null; if (fs.photoDesign?.objectChanges) fs.photoDesign=null; fs.declinedClears = []; fs.requestSeq = (fs.requestSeq || 0) + 1; };
const reset = invalidateFlow;
/** 이전 화면에서 확정한 모델/수량만 교체한다. 설계 영역·조건과 취향은 보존한다. */
export function replaceAppliances(fs, skus) {
  if(!Array.isArray(skus)||!skus.length||skus.length>12||skus.some(s=>typeof s!=='string'||!s.trim()||s.length>40))return false;
  if(JSON.stringify(fs.skus)===JSON.stringify(skus))return false;
  fs.skus=[...skus];reset(fs);return true;
}
/** 범위·벽을 바꾸면 배치안만 지운다 (고른 가전은 그대로) */
export function setScope(fs, scope) {
  if (fs.scope === scope) return false;
  fs.scope = scope; fs.wall_id = null; fs.wall_range_mm = null; fs.walls = null; fs.clear = []; fs.area = null; fs.ka = null; reset(fs);
  return true;
}
export function setWall(fs, wid) {
  if (fs.scope !== "wall" || fs.wall_id === wid) return false;
  fs.wall_id = wid; fs.wall_range_mm = null; fs.walls = null; fs.area = null; fs.ka = null; reset(fs);
  return true;
}
export function setZone(fs, zone) {
  if (!zone?.zone_id || zone.polygon_m?.length < 3) return false;
  fs.zone = { ...zone, polygon_m: zone.polygon_m.map(p => [...p]) }; fs.wall_id = null;
  fs.walls = null; fs.clear = []; fs.area = null; fs.ka = null; reset(fs); return true;
}
export function setWallRange(fs, range) {
  if (fs.scope !== "wall" || !fs.wall_id || range?.length !== 2 || !range.every(Number.isFinite) || range[0] < 0 || range[1] <= range[0]) return false;
  fs.wall_range_mm = range.map(Math.round); reset(fs); return true;
}
export function setSite(fs, site) {
  const next = normalizeSite(site);
  if (JSON.stringify(next) === JSON.stringify(fs.site)) return false;
  fs.site = next; reset(fs); return true;
}
export function setIsland(fs, functions, seating = 0) {
  fs.island_functions = [...new Set(functions)].filter(x => ["storage","sink","cooktop","mixed"].includes(x));
  fs.island_seating = Math.min(6, Math.max(0, Math.round(Number(seating) || 0))); reset(fs);
}
export function setReference(fs, id) {
  const selected = id || null;
  if (fs.reference_id === selected && !fs.photoDesign) return false;
  fs.photoDesign = null;
  fs.reference_id = selected; reset(fs); return true;
}
export function setDining(fs,mode,seats=fs.dining_seats,edited=true) {
  if(!['separate','island','none'].includes(mode)||!Number.isFinite(Number(seats)))return false;
  fs.dining_mode=mode;fs.dining_seats=Math.min(6,Math.max(fs.dining_minimum||1,Math.round(Number(seats))));
  fs.island_seating=mode==='island'?fs.dining_seats:0;
  if(edited){fs.dining_seats_edited=true;fs.dining_seats_source='user';}reset(fs);return true;
}
export function setIslandShapes(fs,shapes) {
  fs.island_shapes=shapes===null?null:[...new Set(shapes)].filter(s=>ISLAND_SHAPES.some(([id])=>id===s));reset(fs);
}
export function setFurniturePreferences(fs,patch) {
  if(patch.display_tall!==undefined&&!['off','prefer'].includes(patch.display_tall)||patch.hood_style!==undefined&&!['hidden','chimney'].includes(patch.hood_style))return false;
  Object.assign(fs,patch);reset(fs);return true;
}
export function applyHouseholdContext(fs,context) {
  const h=context?.household;if(!h||fs.dining_seats_edited||usesFurnitureReview(fs))return false;
  const people=h.confirmed_count===true&&Number.isInteger(h.people_count)?`${Math.min(3,h.people_count)}인`:Number.isInteger(h.minimum_people)&&h.minimum_people>=4?'4인 이상':'unknown';
  const next=h.confirmed_count===true&&Number.isInteger(h.people_count)?{dining_seats:Math.min(6,Math.max(1,h.people_count)),dining_seats_source:'profile',dining_minimum:1}:seatDefaults(people);
  if(fs.dining_seats===next.dining_seats&&fs.dining_seats_source===next.dining_seats_source&&fs.dining_minimum===next.dining_minimum)return false;
  Object.assign(fs,next);if(fs.dining_mode==='island')fs.island_seating=fs.dining_seats;reset(fs);return true;
}
export const locationReady = fs => fs.scope === "kitchen"||fs.areaFirst&&fs.scope==='space' ? !!fs.zone?.zone_id : fs.scope === "wall" && !!fs.wall_id && !!fs.wall_range_mm;
/** 하우니와 설계하기: '설계 안에서 이동 허용'한 이미 놓은 가전 (designdraft.js). 배치안은 새로 살 가전 + 이 가전으로 만든다 */
export const reuseIds = fs => Object.entries(fs.existing || {})
  .filter(([id, entry]) => entry?.mode === "move" && !fs.photoDesign?.keepIds?.includes(id))
  .map(([id]) => id);
export function photoSkus(fs, changes = fs.photoDesign?.objectChanges) {
  const removals = [...(changes?.remove_skus || [])];
  return fs.skus.filter(sku => {
    const index = removals.indexOf(sku);
    if (index < 0) return true;
    removals.splice(index, 1);
    return false;
  });
}
export const planSkus = (fs, changes) => [...photoSkus(fs, changes), ...reuseIds(fs).map(id => fs.existing[id].sku)];
export const planReady = fs => !!locationReady(fs) && (!fs.areaFirst||!fs.needs_wall) && (planSkus(fs).length > 0 || !!fs.hauni && Object.keys(fs.existing || {}).length > 0 || needsKitchenCheck(fs)) && !fs.siteDirty && !fs.siteSaving && !fs.ka;
const areaOf = (fs) => fs.plans && fs.plans.scope === "kitchen"
  ? { auto: fs.plans.walls_auto || fs.plans.walls_allowed || [], allowed: fs.plans.walls_allowed || [], items: fs.plans.items || [] } : fs.area;
/** 주방 전체에서 쓸 벽 켜고 끄기. 시작 벽은 늘 쓴다. 바뀌면 배치안을 지운다 (부르는 쪽이 다시 계산) */
export function toggleWall(fs, wid) {
  if (fs.scope !== "kitchen" || !fs.zone?.zone_id) return false;
  const a = areaOf(fs);
  if (!a?.auto?.includes(wid)) return false;
  const cur = new Set(fs.walls || a.allowed || []);
  if (cur.has(wid)) cur.delete(wid); else cur.add(wid);
  fs.walls = [...cur].sort();
  fs.area = a && { ...a, allowed: fs.walls }; reset(fs);
  return true;
}
/** 벽 앞 스캔 가구 유지 ↔ 치우기. 치우기는 숨기기라 되돌릴 수 있다 */
export function toggleClear(fs, oid) {
  if (fs.scope !== "kitchen" || !oid) return false;
  const a = areaOf(fs);
  fs.clear = fs.clear.includes(oid) ? fs.clear.filter((x) => x !== oid) : [...fs.clear, oid].sort();
  fs.area = a && { ...a, items: a.items.map((i) => (i.id === oid ? { ...i, cleared: fs.clear.includes(oid), blocks: 0 } : i)) }; reset(fs);
  return true;
}
export function addSku(fs, sku) {
  if (!sku || fs.skus.length >= 12) return false;
  fs.skus = [...fs.skus, sku]; reset(fs);
  return true;
}
export function dropSku(fs, sku) {
  if (!fs.skus.includes(sku)) return false;
  const i = fs.skus.indexOf(sku); fs.skus = fs.skus.filter((_, n) => n !== i); reset(fs);
  return true;
}
/** 서버에 보낼 요청 (고른 SKU 전부, 고른 순서대로) */
export function planRequest(fs) {
  const req = { scope: fs.scope, ...(fs.scope === "wall" ? { wall_id: fs.wall_id, ...(fs.wall_range_mm ? { wall_range_mm: [...fs.wall_range_mm] } : {}) } : fs.zone?.zone_id ? { zone_id: fs.zone.zone_id } : {}), skus: planSkus(fs) };
  if (fs.hauni) req.reuse_ids = reuseIds(fs); // 고르지 않은 기존 가전은 옮기지 않는다 (서버 _asm_reuse_apps)
  if (fs.scope === "kitchen") {
    const review = usesFurnitureReview(fs);
    req.island_functions = [...fs.island_functions];
    const shapes = fs.island_shapes ?? ISLAND_SHAPES.map(([id])=>id);
    req.island_shapes = shapes.filter(id => (fs.island_shapes !== null && !review) ||
      id !== 'dining_recess' || (!review && fs.dining_mode === 'island'));
    if (review) {
      req.furniture_review = true;
      if (needsKitchenCheck(fs)) req.offer_appliance_replacement = true;
      req.dining_mode = 'none';
      const keepObjects = [...new Set([
        ...Object.entries(fs.existing || {}).filter(([, entry]) => entry.mode === 'keep').map(([id]) => id),
        ...(fs.photoDesign?.keepIds || []),
        ...(fs.keepFurniture || []),
      ])];
      if (keepObjects.length) req.keep_objects = keepObjects;
    } else {
      req.island_seating = fs.island_seating;
      req.dining_mode = fs.dining_mode;
      req.dining_seats = fs.dining_seats;
      if (fs.hauni && fs.areaFirst) req.dining_required = !!(fs.dining_mode_edited || fs.dining_seats_edited || fs.dining_mode === 'island');
    }
  }
  if (fs.scope !== "space") { req.display_tall=fs.display_tall;req.hood_style=fs.hood_style; }
  if (fs.scope === "kitchen" && fs.walls) req.walls = [...fs.walls];
  if (fs.scope === "kitchen" && fs.clear?.length) req.clear = fs.clear.filter(id => !fs.photoDesign?.keepIds?.includes(id));
  if (fs.photoDesign && fs.photoDesign.preview !== 'finishes' && fs.scope === "kitchen") {
    req.photo_mode = fs.photoDesign.mode;
    req.reference_analysis = fs.photoDesign.reference;
    if (Object.keys(fs.selected_finishes || {}).length) req.area_finishes = { ...fs.selected_finishes };
    if (fs.preserve_finishes?.length) req.preserve_finishes = [...fs.preserve_finishes];
  } else if (fs.reference_id) req.reference_id = fs.reference_id;
  if (fs.construction || fs.hauni&&fs.areaFirst&&fs.scope==='kitchen') req.construction = fs.construction || "keep";
  if (fs.priority) req.priority = fs.priority; // 먼저 볼 것: 동선 | 수납
  Object.defineProperty(req, "_context", { value: JSON.stringify([fs.zone?.polygon_m, fs.site,fs.areaFirst?fs.selected_finishes:null,fs.areaFirst?fs.design_profile_id:null]) });
  return req;
}
/** 주방 전체 재배치: 옮길 수 있는 일반 가구 하나를 '현재 자리 유지'로 고정하거나 풀기. 바뀌면 배치안을 다시 계산해야 한다 */
export function setFurnitureKeep(fs, id, keep) {
  if (!asList(fs.furnitureItems).some(x => x.id === id)) return false;
  const cur = new Set(fs.keepFurniture || []);
  if (cur.has(id) === !!keep) return false;
  if (keep) cur.add(id); else cur.delete(id);
  fs.keepFurniture = [...cur].sort(); reset(fs);
  return true;
}
/** 기존 물건 모두 현재 자리 유지: 옮길 수 있는 가구 전부와 설계에 쓰는 기존 가전 전부 */
export function keepAllExisting(fs) {
  const before = JSON.stringify([[...(fs.keepFurniture || [])].sort(), fs.existing || {}]);
  const furniture = [...new Set([...(fs.keepFurniture || []), ...asList(fs.furnitureItems).map(x => x.id)])].sort();
  const existing = Object.fromEntries(Object.entries(fs.existing || {}).map(([id, entry]) => [id, { ...entry, mode: "keep" }]));
  if (JSON.stringify([furniture, existing]) === before) return false;
  fs.keepFurniture = furniture; fs.existing = existing; reset(fs);
  return true;
}
/** '그대로 둘게요': 치워야만 되는 안을 접고 그 가구를 현재 자리 유지로 둔다. 저장 장면과 지금 결과는 바꾸지 않는다 */
export function declineClear(fs, id) {
  const c = asList(fs.plans?.clear_plans).find(x => x.id === id);
  if (!c) return false;
  fs.keepFurniture = [...new Set([...(fs.keepFurniture || []), ...asList(c.furniture_changes?.hide).map(x => x.object_id)])].sort();
  fs.declinedClears = [...new Set([...(fs.declinedClears || []), id])];
  return true;
}
const metres = n => Number.isFinite(n) ? `${(Math.round(n * 10) / 10).toFixed(1)} m` : "";
/** 새로 넣은 것: 가전은 하나씩, 새 맞춤장은 '새 맞춤장: 하부장 2개, 상부장'처럼 한 줄로 */
function addedLabels(added) {
  const cabs = asList(added).filter(x => x.kind === "built_in").map(x => x.label);
  return [...asList(added).filter(x => x.kind !== "built_in").map(x => x.label), ...(cabs.length ? [`새 맞춤장: ${countKo(cabs)}`] : [])];
}
/** 배치안 하나가 기존 물건을 어떻게 다루는지: 옮긴 것 / 제자리 / 새로 넣은 것 / 확인 필요 (서버 service_plans._review_summary) */
function rearrangementHtml(r) {
  if (!r) return "";
  const moved = asList(r.moved).map(x => x.kind === "furniture"
    ? [x.label, x.distance_m ? `${metres(x.distance_m)} 이동` : "", x.turned ? "방향 90° 바꿈" : ""].filter(Boolean).join(" · ")
    : `${x.label} · 같은 제품 그대로`);
  const kept = asList(r.kept).map(x => `${esc(x.label)}${x.reason ? ` <small>${esc(x.reason)}</small>` : ""}`);
  const row = (label, items, raw = false) => `<p><b>${label}</b> ${items.length ? items.map(x => raw ? x : esc(x)).join("<br>") : "없음"}</p>`;
  return `<div class="pfl-rearrange">${row("옮긴 기존 물건", moved)}${row("제자리에 둔 물건", kept, true)}${row("새로 넣은 가전·빌트인", addedLabels(r.added))}${asList(r.removed).length ? row("치우는 물건", r.removed.map(x => x.label)) : ""}${asList(r.checks).length ? row("확인 필요", r.checks) : ""}</div>`;
}
export const runLabel = (scope) => (scope === "wall" ? "이 벽 배치안 보기" : "주방 전체 배치안 보기");
export const samePlanRequest = (fs, req) => JSON.stringify(planRequest(fs)) === JSON.stringify(req) && planRequest(fs)._context === req._context;
/** ['수납장', '수납장', '거실장'] → '수납장 2개, 거실장' */
export function countKo(labels) {
  const n = new Map();
  for (const x of labels) n.set(x, (n.get(x) || 0) + 1);
  return [...n].map(([k, v]) => (v > 1 ? `${k} ${v}개` : k)).join(", ");
}

function hasAllSelected(fs, c) {
  if (c.spec?.replace_appliance) return fs.applianceChoice === "replace" &&
    c.id === fs.plans?.appliance_choice?.replacement?.candidate?.id;
  const available = appsList(c.apps || {});
  const retained = new Set(asList(c.rearrangement?.kept).filter(p => p.kind === 'appliance').map(p => p.id));
  const needed = [...photoSkus(fs), ...reuseIds(fs).filter(id => !retained.has(id)).map(id => fs.existing[id].sku)];
  for (const sku of needed) { const i=available.indexOf(sku); if (i < 0) return false; available.splice(i,1); }
  return true;
}
const checkText = x => typeof x === "string" ? x : [...new Set([x?.label, x?.reason || x?.why || x?.message].filter(Boolean))].join(": ") || "확인 필요";
const metric = (value, unit = "") => Number.isFinite(value) ? `${value.toLocaleString("ko-KR", {maximumFractionDigits:2})}${unit}` : "확인 필요";
const alignment = value => value === true ? "정렬됨" : value === false ? "어긋남" : "미확인";
const routeName = value => String(value ?? "작업 지점").replace(/\b(entry|fridge|sink|prep|cooktop|dishwasher)\b/g, k=>({entry:"출입구",fridge:"냉장고",sink:"싱크",prep:"손질대",cooktop:"인덕션",dishwasher:"식기세척기"}[k]));
const asList = value => Array.isArray(value) ? value : [];
function sourceLink(source) {
  const raw = typeof source === "string" ? source : source?.url || source?.source_url;
  const label = typeof source === "string" ? source : source?.label || source?.title || raw || "출처 확인 필요";
  try {
    const url = new URL(raw);
    if (["https:","http:"].includes(url.protocol)) return `<a href="${esc(url.href)}" target="_blank" rel="noopener noreferrer">${esc(label)}</a>`;
  } catch { /* 주소가 없는 출처도 이름은 보존한다. */ }
  return esc(label);
}
function furnitureHtml(furniture) {
  if (!asList(furniture).length) return "";
  return `<div class="pfl-furniture"><p><b>실제 가구 구성</b></p><ul class="pfl-apps">${furniture.map(item=>`<li>${esc(item.label || "가구")} ${Number.isInteger(item.count) && item.count >= 0 ? `${item.count.toLocaleString("ko-KR")}개` : "수량 확인 필요"}</li>`).join("")}</ul></div>`;
}
function compositionHtml(composition) {
  const reports = asList(composition);
  if (!reports.length) return "";
  const choices = {lower:{mixed:"서랍·여닫이 혼합",drawers:"서랍 중심 하부장",doors:"여닫이 하부장"},upper:{closed:"닫힌 상부장",glass_mixed:"유리·닫힌 상부장 혼합",open:"오픈 선반",none:"상부장 없음"},pantry:{prefer:"여유가 있으면 인출식 팬트리",off:"팬트리 추가 없음"}};
  const requested = [...new Set(reports.flatMap(r=>Object.entries(choices).map(([key,labels])=>labels[r.requested?.[key]]).filter(Boolean)))];
  const reasons = key => [...new Set(reports.flatMap(r=>asList(r[key]).map(checkText)))];
  const group = (label,items) => !items.length ? "" : `<p><b>${label}</b></p><ul class="pfl-checks">${items.map(x=>`<li>${esc(x)}</li>`).join("")}</ul>`;
  const sources = [...new Map(reports.flatMap(r=>asList(r.sources)).map(s=>[typeof s === "string" ? s : s?.url || s?.label || JSON.stringify(s),s])).values()];
  return `<details class="pfl-assessment pfl-composition"><summary>가구 구성 반영·디자인 참고</summary>${group("요청한 가구 구성",requested)}${group("반영한 구성",reasons("applied"))}${group("생략한 구성과 이유",reasons("skipped"))}${sources.length ? `<p><b>디자인 참고 자료</b></p><p class="hint-sm">가구 구성의 참고 자료예요. 제조사 설치 기준과 별도로 봐 주세요.</p><ul class="pfl-checks">${sources.map(s=>`<li>${sourceLink(s)}</li>`).join("")}</ul>` : ""}</details>`;
}
const OPERATION_REASONS = [
  ["개폐 간섭", ["appliance_motion_wall", "appliance_motion_obstacle"]],
  ["문 앞 개폐 공간 부족", ["front_blocked"]],
  ["앞 작업 공간 부족", ["appliance_work_space"]],
  ["열었을 때 통로 부족", ["appliance_open_passage", "passage_narrow"]],
  ["본체 설치 이격", ["appliance_clearance"]],
  ["개폐·사용 공간 확인 필요", ["appliance_motion_unconfirmed", "appliance_operation_unconfirmed"]],
];
const DIRECTIONS = {left:"왼쪽", right:"오른쪽", front:"앞쪽", rear:"뒤쪽", back:"뒤쪽", top:"위쪽", above:"위쪽", below:"아래쪽", side_any:"좌우 중 한쪽"};
const OBSTACLE_KINDS = {wall:"벽", cabinet:"장", appliance:"가전", island:"아일랜드", object:"가구", placement:"배치 물체"};
const operationExcluded = check => check?.status === "blocked" || check?.exclude_from_candidate === true;
const hasOperationExclusion = install => asList(install?.checks).some(check =>
  operationExcluded(check) && OPERATION_REASONS.some(([,codes]) => codes.includes(check.code)));
const installationExcluded = install => install?.status === "blocked"
  || asList(install?.checks).some(check => check?.exclude_from_candidate === true);

function operationReasonText(check) {
  const direction = DIRECTIONS[check.direction];
  const obstacle = check.obstacle_name || check.obstacle_label
    || check.obstacle_id || check.ref || OBSTACLE_KINDS[check.obstacle_kind];
  const numbers = [
    Number.isFinite(check.have_mm) ? `현재 ${metric(check.have_mm," mm")}` : null,
    Number.isFinite(check.need_mm) ? `필요 ${metric(check.need_mm," mm")}` : null,
    Number.isFinite(check.short_mm) && check.short_mm > 0 ? `${metric(check.short_mm," mm")} 부족` : null,
    Number.isFinite(check.overlap_mm) && check.overlap_mm > 0 ? `개폐 경로 최대 겹침 ${metric(check.overlap_mm," mm")}` : null,
  ].filter(Boolean);
  if (!direction && !obstacle && !check.part_label && !numbers.length) {
    const label = check.detail || checkText(check);
    return check.sku && !label.includes(check.sku) ? `${check.sku} · ${label}` : label;
  }
  return [check.sku, check.part_label, direction && `제품 기준 ${direction}`, obstacle,
    check.assumes_open && "완전 개방 가정", ...numbers].filter(Boolean).join(" · ");
}

function installationHtml(install) {
  if (!install) return "";
  const blocked = installationExcluded(install), checks = asList(install.checks);
  const failed = checks.filter(operationExcluded);
  const reasons = asList(install.blocked_reasons).length ? install.blocked_reasons : failed.map(checkText);
  const remaining = blocked && reasons.length ? checks.filter(check => !operationExcluded(check)) : checks;
  const pending = remaining.filter(x=>!["pass","ok","blocked"].includes(x?.status)).length;
  const held = failed.length > 0 && failed.every(check=>check.status !== "blocked");
  const state = blocked && !held ? "설치불가" : blocked || install.status === "check" ? "확인 필요" : "설치 조건 통과";
  const badge = `<p><span class="kit-tag ${state === "설치불가" ? "no" : state === "확인 필요" ? "check" : "ok"}">${state}</span></p>`;
  const classified = new Set();
  const list = (items, formatter) => items.length ? `<ul class="pfl-un">${items.map(x=>`<li>${esc(formatter(x))}</li>`).join("")}</ul>` : "";
  const sections = blocked ? OPERATION_REASONS.map(([title,codes]) => {
    const rows = failed.filter(check=>codes.includes(check.code));
    for (const row of rows) {
      for (const summary of [row.label, row.detail, checkText(row)]) if (summary) classified.add(summary);
    }
    const lines = [...new Set(rows.map(operationReasonText))];
    return lines.length ? `<p><b>${title}</b></p>${list(lines, x=>x)}` : "";
  }).join("") : "";
  const critical = blocked ? sections + list(reasons.filter(x=>!classified.has(checkText(x))), checkText) : "";
  const detail = `<details class="pfl-assessment pfl-install"><summary>설치 판정 상세 (확인 필요 ${pending}개)</summary>${remaining.length ? `<ul class="pfl-checks">${remaining.map(x=>`<li>${esc(checkText(x))}</li>`).join("")}</ul>` : `<p>${checks.length ? "나머지 확인 항목이 없어요" : install.status === "pass" ? "추가 확인 항목이 없어요" : "세부 확인 항목을 아직 받지 못했어요"}</p>`}</details>`;
  return badge + critical + detail;
}
function assessmentHtml(assessment) {
  if (!assessment) return "";
  const movement = assessment.movement, aesthetics = assessment.aesthetics;
  const checks = items => (items || []).length ? `<ul class="pfl-checks">${items.map(x=>`<li>${esc(checkText(x))}</li>`).join("")}</ul>` : "";
  const routes = (items, title) => !items?.length ? "" : `<p><b>${title}</b></p><ul class="pfl-routes">${items.map(r=>`<li><b>${esc(routeName(r.label))}</b><span${r.reachable === false ? ' class="pfl-un"' : ""}>${r.reachable === true ? "연결됨" : r.reachable === false ? "연결되지 않음" : "경로 확인 필요"} · ${Number.isFinite(r.length_m) ? metric(r.length_m," m") : "거리 확인 필요"} · ${Number.isFinite(r.min_width_m) ? `최소 통로 폭 ${metric(Math.round(r.min_width_m*1000)," mm")}` : "통로 폭 확인 필요"}</span>${r.mode === "door_open" && r.source ? `<small>문 열림 치수 출처: ${sourceLink(r.source)}</small>` : ""}</li>`).join("")}</ul>`;
  const operationLabels = {pass:"통행 가능",check:"확인 필요",blocked:"통행 불가",not_applicable:"해당 없음"};
  const operation = !movement?.operating_status && !movement?.operation_routes?.length ? "" : `<p><span class="kit-tag ${movement.operating_status === "pass" ? "ok" : movement.operating_status === "blocked" ? "no" : "check"}">문 열림 상태: ${operationLabels[movement.operating_status] || "확인 필요"}</span></p>${routes(movement.operation_routes,"식기세척기 문을 연 상태의 경로")}`;
  const moveHtml = !movement ? "" : `<details class="pfl-assessment"><summary>동선·사용 편의</summary><p>${movement.entrance_status === "known" ? "출입구 위치 확인" : "출입구 확인 필요"}${Number.isFinite(movement.unreachable) ? ` · 연결되지 않은 경로 ${movement.unreachable}개` : ""}${Number.isFinite(movement.narrow_count) ? ` · 좁은 경로 ${movement.narrow_count}개` : ""}</p>${Number.isFinite(movement.length_m) ? `<p>계산한 경로 길이 합계 ${metric(movement.length_m," m")}</p>` : ""}${routes(movement.entry_routes,"출입구에서 작업 지점까지")}${routes(movement.work_routes,"세척·손질·조리 작업 경로")}${operation}${checks(movement.checks)}${movement.assumptions?.length ? `<p><b>동선 계산 기준</b></p>${checks(movement.assumptions)}` : ""}</details>`;
  const aestheticHtml = !aesthetics ? "" : `<details class="pfl-assessment"><summary>미관 비교</summary><p>미관 점수 ${metric(aesthetics.score)} · 장 앞선: ${alignment(aesthetics.front_alignment)} · 장 높이: ${alignment(aesthetics.height_alignment)}</p><p>${aesthetics.materials_known === true ? "재질·마감 정보 확인됨" : "재질·마감 확인 필요"}</p><p class="hint-sm">수치는 비교용이에요. 설치·동선 조건이 같은 안끼리 미관을 비교해요.</p>${checks(aesthetics.checks)}</details>`;
  return moveHtml + aestheticHtml;
}

/** 왜 이 안인지(역할·까닭), 계산값, 권장보다 좁은 곳 안내, 이 안을 고르면 바뀌는 것. 모두 서버가 계산한 값이다 */
function pickHtml(c) {
  const f = c.facts, p = c.pick;
  const why = p?.why?.length ? `<ul class="pfl-why-list">${p.why.map(x=>`<li>${esc(x)}</li>`).join("")}</ul>` : "";
  const said = asList(p?.why).join(" · "); // 고른 까닭에 이미 적은 값은 다시 쓰지 않는다
  const line = keys => { const t = keys.map(k=>f?.[k]?.text).filter(x=>x && !said.includes(x)).map(esc).join(" · "); return t ? `<p class="pfl-facts">${t}</p>` : ""; };
  const numbers = !f ? "" : line(["walk_m","prep_mm","storage_l"]) + line(["narrow","unreachable","min_width_mm","island_aisle_mm"]);
  const advice = asList(c.advice).map(a=>`<p class="pfl-note pfl-advice">${esc(a.label)}</p>`).join("");
  const ch = c.changes;
  const group = (label, items) => `<li><b>${label}</b> ${asList(items).length ? asList(items).map(esc).join(", ") : "없음"}</li>`;
  const changes = !ch ? "" : `<details class="pfl-assessment pfl-changes"${p ? " open" : ""}><summary>이 안을 고르면 바뀌는 것</summary><ul class="pfl-checks">${group("옮기는 가전",ch.moved)}${group("새로 놓는 가전",ch.new)}${group("가구",ch.furniture)}${group("설비·공사",ch.utilities)}${asList(ch.kept).length ? group("그대로 두는 것",ch.kept) : ""}</ul>${f?.work?.text ? `<p class="hint-sm">${esc(f.work.text)}</p>` : ""}</details>`;
  return why + numbers + advice + changes;
}

function cardHtml(c, fs, h, partial) {
  c = {walls:[],apps:{},unplaced:[],replaces:[],notes:[],checks:[],...c};
  const on = fs.previewId === c.id;
  const install = c.assessment?.installation;
  const blocked = installationExcluded(install);
  const previewable = c.can_preview !== false && !blocked, applicable = c.can_apply !== false && !partial && !blocked && !c.unplaced?.length && hasAllSelected(fs,c);
  const walls = (c.walls || []).map((w) => `벽 ${h.wallNo(w.wall_id)}: ${(w.roles || []).map((r) => ROLE_KO[r]).join("·") || "수납장"}`).join(" / ")
    + (c.island ? (c.layout === "peninsula" ? " / 반도형 작업대" : " / 아일랜드") : "");
  const guided=fs.hauni&&fs.areaFirst&&fs.scope==="kitchen";
  const showExclusion = guided && hasOperationExclusion(install);
  const fitted=appsList(c.apps);
  const moved = asList(c.rearrangement?.moved || c.furniture_changes?.moves).map(x => x.label).filter(Boolean);
  const removed = asList(c.furniture_changes?.hide).map(x => x.label).filter(Boolean);
  const consent = usesFurnitureReview(fs) && removed.length > 0;
  const removalLabel = josa(countKo(removed), "을를");
  const furnitureChange = consent ? `${removalLabel} 치우면 선택한 가전 ${planSkus(fs).length}대를 모두 넣을 수 있어요.`
    : moved.length ? `${countKo(moved)} 이동` : "";
  const used = [...fitted, ...asList(c.rearrangement?.kept).filter(x => x.kind === 'appliance').map(x => x.sku)];
  const names=[...new Set(used)].map(sku=>`${h.nameOf(sku)} · ${used.filter(s=>s===sku).length}대`);
  const changed=[...asList(c.changes?.furniture),...asList(c.changes?.utilities),...c.replaces.map(x=>x.label),...c.notes];
  const verified=["pass","ok"].includes(install?.status) && !c.checks.length;
  const photo = !!c.spec?.photo_materials;
  const photoMaterials = asList(c.photo_match?.materials);
  const absentSurfaces = photoMaterials.filter(item => !asList(item.finishes).length).map(item => item.label);
  const omitted = c.notes.find(note=>typeof note==="string"&&/아일랜드.*생략/.test(note))
    || c.notes.find(note=>typeof note==="string"&&/생략|확보할 수 없어/.test(note));
  const photoFinishes = photo ? asList(c.reference_result?.applied).filter(note=>/^(하부장|상부장|키큰장|아일랜드|상판) · /.test(note)) : [];
  const photoChanges = photo ? [photoFinishes.slice(0,3).join(" / "), omitted || c.reference_result?.changed?.find(note=>note.startsWith("레이아웃:"))].filter(Boolean) : [];
  const dining=c.dining_reservation;
  const islandShape=c.island?.shape || c.spec?.island_shape;
  const actualSize=c.island?.actual_size_mm;
  const actualKnown=Array.isArray(actualSize)&&actualSize.length===2&&actualSize.every(n=>Number.isFinite(n)&&n>0);
  const islandSize=actualKnown?actualSize:c.spec?.island_size_mm;
  const roleLabels = {tall:"키큰장", sink:"싱크", dishwasher:"식기세척기", prep:"손질대", cooktop:"조리기기"};
  const workOrder = c.layout === "straight"
    ? asList(c.walls?.[0]?.modules).filter(m=>m.tier==="base" && roleLabels[m.role])
        .map(m=>roleLabels[m.role]).filter((label,i,items)=>label!==items[i-1]).join(" → ")
    : "";
  return `<article class="pfl-card${on ? " on" : ""}${partial ? " part" : ""}" ${previewable && !consent ? `data-pf-card="${esc(c.id)}" tabindex="0" role="button" aria-pressed="${on}"` : 'role="group"'}>
    <header>${c.pick ? `<span class="pfl-role"><span class="kit-tag ${c.pick.role === "main" ? "ok" : "check"}">${esc(c.pick.role_ko)}</span>${c.pick.verification === "conditional" ? '<small>조건부 · 설치 전 확인이 남았어요</small>' : c.pick.verification === "checked" && !c.checks.length ?  '<small>설치 조건 확인 완료</small>' : ""}</span>` : ""}<b>${esc(c.layout_ko)}</b><span class="pfl-walls">${esc(walls)}</span></header>
    ${workOrder ? `<p class="pfl-note"><b>가전·작업대 순서</b> ${esc(workOrder)}</p>` : ""}
    ${guided?`<div class="pfl-guided-card">
      <p><b>들어간 가전</b> ${photo&&!partial&&fitted.length?`선택한 가전 ${fitted.length}대 · `:""}${names.length ? names.map(esc).join(", ") : "새로 놓는 가전 없음"}</p>
      <p><b>달라지는 것</b> ${[furnitureChange,...(photoChanges.length ? photoChanges : [!furnitureChange && (changed[0] || c.layout_ko || "주방 구성"), omitted!==changed[0] ? omitted : null])].filter(Boolean).map(esc).join("<br>")}</p>
      <p><b>설치 전 확인할 것</b> ${blocked?"필수 설치 조건 위반":verified?"현재 확인된 기준 충족":"현장 정보 확인 필요"}${c.checks.length?` · ${c.checks.length}개`:""}</p>
      ${rearrangementHtml(c.rearrangement)}
    </div>${showExclusion ? installationHtml(install) : ""}<details class="pfl-assessment"><summary>배치·설치 상세</summary>`:""}
    ${pickHtml(c)}
    ${c.layout_reference ? `<p class="pfl-note"><b>참고 배치</b> ${esc(c.layout_reference.label)}</p>` : ""}
    ${islandShape ? `<p class="pfl-note">${esc(ISLAND_SHAPES.find(([id])=>id===islandShape)?.[1]||islandShape)} · ${{compact:'컴팩트',standard:'표준',generous:'여유형'}[c.spec?.island_variant]||'치수 확인 필요'}${islandSize?.length===2?` · ${actualKnown?'생성 치수':'설계 목표'} ${islandSize.map(n=>Number.isFinite(n)?n.toLocaleString('ko-KR'):'?').join(' × ')} mm`:''}</p>` : ''}
    ${dining&&['separate','island'].includes(dining.mode)?`<p class="pfl-note">${dining.mode==='island'?'식탁 겸용 아일랜드':'별도 식사 자리'}${Number.isInteger(dining.seats)?` · ${dining.seats}석`:''}${dining.dimensions_mm?.length===2?` · ${dining.dimensions_mm.map(n=>Number.isFinite(n)?n.toLocaleString('ko-KR'):'?').join(' × ')} mm`:''} · ${dining.confirmed===true?'확인한 예약 공간':'임시 예약 · 현장 확인 필요'}</p>`:''}
    ${furnitureHtml(c.furniture)}
    ${showExclusion ? "" : installationHtml(install)}
    ${c.assessment?.construction_review?.length ? `<p class="pfl-note">공사 검토: ${esc(c.assessment.construction_review.map(checkText).join(" · "))}</p>` : c.assessment?.construction_review === true ? '<p class="pfl-note">공사 검토가 필요해요</p>' : ""}
    ${assessmentHtml(c.assessment)}
    ${compositionHtml(c.composition)}
    ${referenceResultHtml(c.reference_result)}
    ${absentSurfaces.length ? `<p class="pfl-note">사진 속 마감 중 이 안에서 확인하지 못한 부위 · ${esc(absentSurfaces.join(", "))}</p>` : ""}
    <ul class="pfl-apps">${appsList(c.apps).map((s) => `<li>${esc(h.nameOf(s))}</li>`).join("")}</ul>
    ${c.unplaced.length ? `<ul class="pfl-un">${c.unplaced.map((u) => `<li><b>${esc(h.nameOf(u.sku))}</b> 빠짐 <small>${esc(u.why)}</small></li>`).join("")}</ul>` : ""}
    ${c.replaces.map((r) => `<p class="pfl-rep">${esc(r.label)}</p>`).join("")}
    ${c.notes.map((n) => `<p class="pfl-note">${esc(n)}</p>`).join("")}
    ${c.checks.length ? `<details><summary>확인 필요 ${c.checks.length}개</summary><ul class="pfl-checks">${c.checks.map((x) => `<li>${esc(checkText(x))}</li>`).join("")}</ul></details>` : `<p class="pfl-note">배치 기준을 비교한 안이에요. 실제 설치 조건은 별도 확인해 주세요</p>`}
    ${guided?"</details>":""}
    ${on ? `<div class="re-acts">${applicable ? `<button class="primary small" data-pf-apply="${esc(c.id)}">${consent ? `${esc(removalLabel)} 치우고 이 안 적용` : c.clears?.length ? `${esc(countKo(c.clears.map((x) => x.label)))} 치우고 이 안 적용` : fs.hauni ? "이 안 적용" : "이 배치안 적용"}</button>` : `<p class="pfl-note">${partial ? "선택한 가전이 모두 들어가지 않아 적용할 수 없어요" : "적용 전 추가 확인이 필요한 배치 초안이에요"}</p>`}<button class="ghost small" data-pf-off>미리보기 끄기</button></div>`
      : previewable && consent ? `<div class="re-acts"><button type="button" class="ghost small" data-pf-review-clear="${esc(c.id)}">치우는 안 보기</button><button type="button" class="ghost small" data-pf-review-keep="${esc(c.id)}">그대로 둘게요</button></div>`
        : previewable ? `<p class="pfl-tap">누르면 3D로 미리 봐요</p>` : ""}
  </article>`;
}

/** 흐름 전체 HTML. h: {nameOf(sku), wallNo(wall_id), products(cat) → [{sku,name,color}], product(sku)} */
/** 패널 머리: 지금 집 스타일 + 접힌 [바꾸기] 안에 사진 고르기 (설계할 곳을 고른 뒤에만 펼칠 사진이 있다) */
export function styleHeadHtml(fs) {
  if(fs.areaFirst&&fs.scope!=='kitchen')return '';
 if(fs.hauni&&fs.areaFirst&&!fs.pickMode)return '';
  const body = locationReady(fs) && !fs.ka ? referenceGalleryHtml(fs,{aiExamples:fs.hauni&&fs.areaFirst}) : '<p class="hint-sm">어디를 설계할지 고르면 사진으로 스타일을 바꿀 수 있어요.</p>';
  return `<details class="pfl-style" data-panel-section="reference"${fs.styleOpen ? " open" : ""}><summary>${fs.hauni&&fs.areaFirst?'배치 참고 사진':'스타일'}: <b>${esc(fs.style_label || "정하지 않음")}</b> <span class="pfl-style-change">바꾸기</span></summary>${body}</details>`;
}

export function flowHtml(fs, h) {
  const body=flowBody(fs,h), reference=styleHeadHtml(fs);
  if(fs.hauni&&fs.areaFirst&&fs.scope==='kitchen'&&fs.zone)
    return body.replace(/<\/div>$/,`${h.designStyle?.(reference)||""}${usesFurnitureReview(fs) ? furnitureReviewHtml(fs) : ""}${areaResultHtml(fs)}</div>`);
  const html=body.replace('<div class="pfl">',`<div class="pfl">${reference}`);
  return fs.areaFirst&&fs.scope==='kitchen'&&fs.pickMode?html.replace(/<\/div>$/,`${areaFinishHtml(fs,h)}${areaResultHtml(fs)}</div>`):html;
}

function flowBody(fs, h) {
  const applianceSummary=fs.externalAppliances?`<section class="pfl-step pfl-unnumbered" data-panel-section="appliances"><h4>선택한 가전 ${fs.skus.length}개</h4>${fs.skus.length?`<ul class="pfl-picked">${[...new Set(fs.skus)].map(s=>`<li><span>${esc(h.product(s)?.name||h.nameOf(s))}<small>${esc(s)} · ${fs.skus.filter(x=>x===s).length}대</small></span></li>`).join('')}</ul><p class="hint-sm">이 모델과 수량으로 배치와 맞춤가구를 설계해요.</p>`:'<p class="hint-sm">이전 화면에서 가전을 먼저 골라 주세요.</p>'}<button class="ghost small" data-pf-change-appliances>${fs.skus.length?'가전 변경':'가전 먼저 선택'}</button></section>`:'';
  if(fs.externalAppliances&&!fs.skus.length)return `<div class="pfl">${applianceSummary}</div>`;
  const scope = fs.areaFirst?areaChoiceHtml(fs):`<section class="pfl-step" data-panel-section="scope"><h4>어디까지 설계할까요?</h4><div class="pfl-scopes">${SCOPES.map(([v,t,d]) => `<button class="pfl-scope${fs.scope === v ? " on" : ""}" data-pf-scope="${v}" aria-pressed="${fs.scope === v}"><b>${t}</b><small>${d}</small></button>`).join("")}</div></section>`;
  if(fs.areaFirst&&!fs.zone)return `<div class="pfl">${scope}${fs.catalogComparison?h.designApps?.()||"":""}</div>`;
  if (fs.areaFirst && fs.scope === "space") {
    const apps = h.designApps?.(fs.pickMode === "manual" ? manualPicker(fs,h) : "") || "";
    const preview = planSkus(fs).length ? planResultsHtml(fs,h) : "";
    return `<div class="pfl">${scope}${apps}${preview}${spaceFlowHtml(fs,h)}</div>`;
  }
  if(fs.areaFirst&&fs.no_appliances)return `<div class="pfl">${scope}${h.designApps?.()||''}${h.designPrefs?.()||''}</div>`;
  if(fs.hauni&&fs.areaFirst&&fs.scope==='kitchen'&&(!fs.pickMode||fs.pickMode==='buy')&&!fs.catalogComparison)
    return `<div class="pfl">${scope}${h.designApps?.()||''}${fs.design_profile_id||fs.finish?.length?h.designPrefs?.()||'':''}</div>`;
  const manual = `<p class="pfl-manual"><button class="link" data-pf-manual>배치안 없이 벽 하나를 직접 고칠래요</button></p>`;
  // 하우니와 설계하기: 공간을 정하기 전에도 가전·원하는 구성을 고를 수 있다 (먼저 말한 것은 공간을 고를 때까지 남는다)
  const hd = (sel = "") => `<div class="pfl">${scope}${sel}${h.designApps?.(fs.pickMode === "manual" ? manualPicker(fs, h) : "") || ""}${h.designPrefs?.() || ""}</div>`;
  if (!fs.scope) return fs.hauni ? hd() : `<div class="pfl">${applianceSummary}${scope}${manual}</div>`;
  const room = h.room?.();
  const selection = fs.areaFirst?'':fs.scope === "kitchen" ? `<section class="pfl-step" data-panel-section="location"><h4>주방 영역 선택·편집</h4>${fs.zoneError ? `<p class="pfl-err" role="alert">주방 영역을 읽지 못했어요: ${esc(fs.zoneError)}</p><button class="ghost small" data-ka-retry>다시 읽기</button>` : fs.zones === undefined ? '<p class="hint-sm">주방 영역을 읽는 중…</p>' : zonePickerHtml(fs.zones, fs.zone, fs.busy)}${fs.ka && room ? editorHtml(fs.ka, room) : fs.zones !== undefined && !fs.zoneError ? zoneSummaryHtml(fs.zone, fs.busy, room) : ""}</section>`
    : `<section class="pfl-step" data-panel-section="location"><h4>벽과 사용할 구간 선택</h4>${fs.wall_id ? `<p>벽 ${h.wallNo(fs.wall_id)} · ${fs.wallRangeLoading ? "사용할 수 있는 구간을 확인하는 중…" : "정면도 왼쪽 끝을 기준으로 구간을 정해 주세요"}</p>${fs.wallRangeError ? `<p class="pfl-err">${esc(fs.wallRangeError)}</p><button class="ghost small" data-pf-range-retry>다시 확인</button>` : ""}${fs.wallOptions.filter(w=>w.wall_id===fs.wall_id).map(w=>`<p class="hint-sm">벽 전체 ${Math.round(w.length_mm).toLocaleString("ko-KR")} mm${w.ranges_mm?.length ? ` · 사용 가능한 구간 ${w.ranges_mm.map(r=>r.map(n=>Math.round(n).toLocaleString("ko-KR")).join("–")).join(", ")} mm` : ""}</p>`).join("")}<div class="ka-dims">${[[0,"시작"],[1,"끝"]].map(([i,t])=>`<label><span>${t}</span><input type="number" min="0" step="10" data-pf-range="${i}" value="${fs.wall_range_mm?.[i] ?? ""}" aria-label="벽 구간 ${t}"><small>mm</small></label>`).join("")}</div><p class="hint-sm">선택한 모든 가전을 이 구간에 넣어요. 부족하면 필요한 공간과 이유를 알려 드려요.</p>` : '<p>3D에서 꾸밀 벽을 눌러 주세요. 벽을 고르는 동안 장은 바뀌지 않아요.</p>'}</section>`;
  if (!locationReady(fs) || fs.ka) return fs.hauni ? hd(selection) : `<div class="pfl">${applianceSummary}${scope}${selection}${manual}</div>`;
  const list = rankedProducts(h.products(fs.cat),fs).filter(p=>!fs.q || `${p.name} ${p.sku}`.toLowerCase().includes(fs.q.toLowerCase()));
  const placed = h.placed?.() || [];
  const existing = placed.length && fs.scope === "wall" ? `<details class="pfl-catalog"><summary>이미 놓은 냉장고로 장 만들기</summary><ul class="pfl-list" data-panel-scroll="existing-appliances">${placed.map(p=>`<li><span><b>${esc(p.name)}</b><small>${esc(p.sku)} · 벽 ${p.wallNo} · 벽 기준 중심 ${Math.round(p.s).toLocaleString("ko-KR")} mm</small></span><button class="ghost small" data-pf-existing="${esc(p.id)}">이 제품으로 설계</button></li>`).join("")}</ul></details>` : "";
  const selected = [...new Set(fs.skus)];
  const categories = catalogCategories(h.allProducts?.() || [], fs.category_metadata || []);
  const tabs = categories.length ? categories.map(c => [c.id, c.label]) : APP_CATS;
  const apps = fs.hauni ? h.designApps?.(fs.pickMode === "manual" ? manualPicker(fs, h) : "") || "" : fs.externalAppliances?'':`<section class="pfl-step" data-panel-section="appliances"><h4>놓을 가전과 수량 선택</h4>${recommendationsHtml(fs)}<div class="re-chips" role="tablist">${tabs.map(([c,t])=>`<button class="re-chip${fs.cat === c ? " on" : ""}" data-pf-cat="${esc(c)}" role="tab" aria-selected="${fs.cat === c}">${esc(t)}</button>`).join("")}</div>
    <input type="search" class="pfl-q" id="pfQ" placeholder="모델명·모델 번호 검색" value="${esc(fs.q)}" aria-label="가전 모델 검색">
    <ul class="pfl-list" data-panel-scroll="model-picker">${list.slice(0,30).map(p=>`<li><span>${esc(p.name)}${(fs.recommendations || []).some(r=>r.sku===p.sku)?`<span class="kit-tag check">${esc(recommendationBadge(fs))}</span>`:""}<small>${esc(p.sku)}${p.color ? ` · ${esc(p.color)}` : ""}</small>${(fs.recommendations || []).find(r=>r.sku===p.sku)?.reasons?.length?`<small>${esc(fs.recommendations.find(r=>r.sku===p.sku).reasons.map(r=>typeof r==="string"?r:r.label||r.reason||"").filter(r=>/용량/.test(r)).join(" · "))}</small>`:""}</span><button class="primary small" data-pf-add="${esc(p.sku)}"${fs.skus.length >= 12 ? " disabled" : ""}>+ 1대 넣기</button></li>`).join("") || '<li class="pfl-empty">맞는 모델이 없어요</li>'}</ul>
    <div class="pfl-picked"><b>선택한 가전 ${fs.skus.length}개</b>${selected.length ? `<ul>${selected.map(s=>`<li><span>${esc(h.product(s)?.name || s)}<small>${esc(s)} · ${fs.skus.filter(x=>x===s).length}대</small></span><button class="ghost small" data-pf-drop="${esc(s)}" aria-label="${esc(s)} 한 대 빼기">− 1대</button><button class="ghost small" data-pf-add="${esc(s)}"${fs.skus.length >= 12 ? " disabled" : ""}>+ 1대</button></li>`).join("")}</ul>` : '<p class="hint-sm">설계에 넣을 가전을 골라 주세요.</p>'}</div>${existing}</section>`;
  if (usesFurnitureReview(fs)) {
    return `<div class="pfl">${scope}${apps}${h.designPrefs?.()||""}${planResultsHtml(fs,h)}</div>`;
  }
  const shapes=fs.island_shapes===null?ISLAND_SHAPES.map(([id])=>id).filter(id=>fs.dining_mode==='island'||id!=='dining_recess'):fs.island_shapes;
  const seatsNote=fs.dining_seats_source==='minimum'?`4인 이상 가구라 우선 ${fs.dining_seats}석으로 잡았어요`:fs.dining_seats_source==='temporary'?`가구원 수를 몰라 우선 ${fs.dining_seats}석으로 잡았어요`:fs.dining_seats_source==='user'?`직접 고른 ${fs.dining_seats}석으로 검토해요`:`가구원 수에 맞춰 ${fs.dining_seats}석이에요`;
  const dining = fs.scope === "kitchen" ? `<div class="pfl-dining"><p><b>${fs.externalAppliances?"식사는 어디서 하나요?":"식사 공간"}</b></p><div class="re-chips">${[['separate','별도 식사 자리'],['island','아일랜드를 식탁으로'],['none',fs.externalAppliances?'다른 공간에서 식사':'식사 자리 검토 안 함']].map(([id,label])=>`<button class="re-chip${fs.dining_mode===id?' on':''}" data-pf-dining-mode="${id}" aria-pressed="${fs.dining_mode===id}">${label}</button>`).join('')}</div>
    <label class="pfl-site-question"><span>식사 좌석 수</span><input type="number" min="${fs.dining_minimum||1}" max="6" step="1" data-pf-dining-seats value="${fs.dining_seats}"${fs.dining_mode==='none'?' disabled':''}></label><p class="hint-sm">${esc(seatsNote)}</p><p class="hint-sm">식사 자리는 테두리만 그려요. 식탁과 의자는 놓지 않아요.</p></div>` : "";
  const island = fs.scope === "kitchen" ? `<details class="pfl-site"><summary>아일랜드 기능·형태·식사 방식</summary><p class="hint-sm">벽과 통로에 맞는 크기로 여러 안을 만들어요.</p>${[["storage","작업·수납"],["sink","싱크 + 식기세척기"],["cooktop","인덕션"],["mixed","싱크 + 인덕션"]].map(([v,t])=>`<label class="pfl-island"><input type="checkbox" data-pf-island="${v}"${fs.island_functions.includes(v) ? " checked" : ""}>${t}</label>`).join("")}
    <p><b>검토할 아일랜드 형태</b></p><button class="ghost small" data-pf-shapes-auto aria-pressed="${fs.island_shapes===null}">자동으로 검토</button>${ISLAND_SHAPES.map(([id,label])=>`<label class="pfl-island"><input type="checkbox" data-pf-shape="${id}"${shapes.includes(id)?' checked':''}>${label}</label>`).join('')}
    ${fs.externalAppliances?"":dining}</details>` : "";
  const furniture=`<details class="pfl-site"><summary>유리 키큰장·후드 외형</summary><label class="pfl-island"><input type="checkbox" data-pf-display-tall${fs.display_tall==='prefer'?' checked':''}>여유가 있으면 프레임 유리 키큰장 검토</label><label class="pfl-site-question"><span>벽면 후드 외형</span><select data-pf-hood-style><option value="hidden"${fs.hood_style==='hidden'?' selected':''}>가구에 숨긴 후드</option><option value="chimney"${fs.hood_style==='chimney'?' selected':''}>노출 침니 후드</option></select></label><p class="hint-sm">고른 모양과 상관없이 설치 조건은 그대로 검사해요.</p></details>`;
  const a=areaOf(fs);
  const structure=fs.scope!=="kitchen"?"":(fs.externalAppliances||fs.hauni&&fs.areaFirst)&&a?`<details class="pfl-site" data-pf-conditions-summary><summary>기존 가구 유지 · ${(a.items||[]).filter(i=>!i.cleared).length}개 · 실제 벽 ${(fs.walls||a.allowed||[]).length}면</summary>${areaHtml(fs,h)}</details>`:areaHtml(fs,h);
  const unfold=html=>html.replace(/^<details\b[^>]*><summary>[\s\S]*?<\/summary>/,'').replace(/<\/details>$/,'');
  const preferences=fs.hauni&&fs.areaFirst&&!fs.plans?dining:fs.externalAppliances?`<details class="pfl-site" data-panel-section="preferences"><summary>세부 취향 조정 (선택)</summary><p class="hint-sm">기본값으로도 영역과 선택 가전에 맞는 여러 안을 추천해요.</p>${unfold(furniture)}${unfold(island)}</details>`:furniture+island;
  const context = `<section class="pfl-step" data-panel-section="site"><h4>${fs.hauni&&fs.areaFirst?"설계 조건":fs.externalAppliances?"배치 조건 확인":"기존 가구·설비 확인"}</h4>${fs.contextError ? `<p class="pfl-err">${esc(fs.contextError)}</p><button class="ghost small" data-pf-context-retry>기존 가구 다시 읽기</button>` : fs.contextLoading ? '<p class="hint-sm">영역의 벽과 기존 가구를 확인하는 중…</p>' : ""}${structure}${fs.externalAppliances?dining:""}${!fs.hauni||!fs.areaFirst||fs.plans?siteHtml(fs):''}${preferences}</section>`;
  const finishPreview = fs.hauni && fs.areaFirst && fs.scope === "kitchen" && fs.areaAction === "finishes"
    && (fs.areaPreview || fs.areaBusy || fs.areaError);
  const run = (fs.hauni ? h.designPrefs?.() || "" : "") + (finishPreview ? "" : planResultsHtml(fs,h));
  return fs.hauni ? `<div class="pfl">${scope}${selection}${apps}${context}${run}</div>` : `<div class="pfl">${applianceSummary}${scope}${selection}${context}${apps}${run}${manual}</div>`;
}

function furnitureReviewHtml(fs) {
  if (!fs.furniture_review_started) return "";
  const count = fs.clear?.length || 0;
  const items = asList(fs.furnitureItems).filter(x => !fs.clear?.includes(x.id));
  const keep = new Set(fs.keepFurniture || []);
  const places = items.length ? `<div class="pfl-keep" aria-label="기존 가구 자리"><p><b>기존 가구 자리</b> <small>옮겨도 되는 가구는 새 장과 함께 자리를 다시 잡아요</small></p><ul>${items.map(x => `<li><span>${esc(x.label)}</span><select data-pf-furniture-keep="${esc(x.id)}" aria-label="${esc(x.label)} 자리"><option value="move"${keep.has(x.id) ? "" : " selected"}>옮겨도 돼요</option><option value="keep"${keep.has(x.id) ? " selected" : ""}>현재 자리 유지</option></select></li>`).join("")}</ul><button type="button" class="link" data-pf-keep-all>기존 물건 모두 현재 자리 유지</button></div>` : "";
  return `<section class="pfl-step" data-panel-section="furniture-review" aria-label="기존 가구 확인">
    <p>옮길 수 있는 기존 가전과 가구를 함께 배치해요.</p>
    ${places}
    ${count ? `<div class="re-acts"><span>치울 가구 ${count}개</span><button type="button" class="link" data-hd-furniture-undo aria-label="마지막으로 고른 가구 되돌리기">되돌리기</button></div>` : ""}
    <button type="button" class="primary" data-hd-start-preview${!planReady(fs)||fs.busy ? " disabled" : ""}>미리보기</button>
    </section>`;
}

function planResultsHtml(fs,h) {
  const questions = kitchenQuestions(fs);
  if (usesFurnitureReview(fs)) {
    const pending = fs.busy || fs.reviewPreviewLoading ? '<p role="status">배치안을 계산하고 있어요.</p>' : "";
    const guidance = !pending && !fs.plans && !fs.error && !questions.length && !fs.areaPreview && !fs.areaBusy
      ? '<p class="hint-sm">설계 조건에서 미리보기를 누르면 배치안을 볼 수 있어요.</p>' : "";
    const exclusions = fs.photoDesign?.objectChanges?.remove_labels || [];
    const photoNotes = exclusions.length ? `<p class="pfl-note">이번 미리보기에서 제외 · ${esc(exclusions.join(' · '))}</p>` : '';
    return `<section class="pfl-step" data-panel-section="results"><h4>미리보기</h4>${pending}${photoNotes}${kitchenCheckHtml(questions)}${guidance}${fs.status ? statusHtml(fs.status,h) : ""}${plansHtml(fs,h)}</section>`;
  }
  return `<section class="pfl-step" data-panel-section="results"><h4>${fs.hauni ? "미리보기" : "배치안 보고 적용하기"}</h4><button class="primary" data-pf-run${!planReady(fs) || fs.busy || questions.length ? " disabled" : ""}>${fs.busy ? "만드는 중…" : fs.hauni ? "미리보기 만들기" : runLabel(fs.scope)}</button>${kitchenCheckHtml(questions)}${fs.hauni ? '<p class="hint-sm">미리보기는 집을 바꾸지 않아요. \'이 안 적용\'을 눌러야 바뀌어요.</p>' : ""}${!planReady(fs) && !planSkus(fs).length ? '<p class="hint-sm">가전을 선택하면 배치안을 만들 수 있어요.</p>' : ""}${fs.status ? statusHtml(fs.status,h) : ""}${plansHtml(fs,h)}</section>`;
}

/** 직접 고르기: 종류 칩 + 모델 검색 + 넣기 (예전 패널의 가전 목록 그대로) */
export function manualPicker(fs, h) {
  const all=(h.allProducts?.()||h.products(null)).filter(p=>!p.withdrawn), categories=catalogCategories(all,fs.category_metadata||[]);
  const list=catalogMatches(all,fs.q,fs.cat);
  const limit=fs.manualLimit||30;
  return `<section class="pfl-step pfl-manual-pick" data-panel-section="model-picker"><h4>모델 직접 고르기</h4><div class="hd-catalog-tools"><details data-hd-categories><summary>품목 · ${esc(categories.find(c=>c.id===fs.cat)?.label||"전체")} <small>변경</small></summary><div class="re-chips" role="tablist" aria-label="가전 품목"><button type="button" class="re-chip${!fs.cat?' on':''}" data-pf-cat="" role="tab" aria-selected="${!fs.cat}">전체</button>${categories.map(({id,label})=>`<button type="button" class="re-chip${fs.cat===id?' on':''}" data-pf-cat="${esc(id)}" role="tab" aria-selected="${fs.cat===id}">${esc(label)}</button>`).join('')}</div></details>
  <input type="search" class="pfl-q" id="pfQ" placeholder="전체 모델명·모델 번호 검색" value="${esc(fs.q)}" aria-label="가전 모델 검색"></div>
  <ul class="pfl-list hd-model-list">${list.slice(0,limit).map(p=>productCard(p,fs,h)).join('')||'<li class="pfl-empty">등록된 모델 중 검색어와 맞는 제품이 없어요.</li>'}</ul>${list.length>limit?`<button type="button" class="ghost" data-hd-model-more>더 보기 (${limit}/${list.length})</button>`:''}</section>`;
}

/** 주방 전체: 쓸 벽 칩 + 벽 앞 스캔 가구 유지/치우기. 배치안을 한 번 계산한 뒤부터 보인다 */
export function areaHtml(fs, h) {
  const a = areaOf(fs);
  if (!a) return "";
  const on = new Set(fs.walls || a.allowed);
  const all = a.auto || a.allowed || [];
  const chips = all.map((w) => {
    return `<button class="re-chip${on.has(w) ? " on" : ""}" data-pf-wall-toggle="${esc(w)}" aria-pressed="${on.has(w)}"${fs.busy ? " disabled" : ""}>벽 ${h.wallNo(w)}</button>`;
  }).join("");
  const picked = a.items.filter((i) => i.cleared).length;
  const items = a.items.map((i) => `<li><span>${esc(i.label)}<small>${i.cleared ? "치우기로 골랐어요" : i.blocks ? `배치안 ${i.blocks}개를 막아요` : "그대로 둬요"}</small></span>
    <button class="${i.cleared ? "ghost" : i.blocks ? "primary" : "ghost"} small" data-pf-clear="${esc(i.id)}" aria-pressed="${!!i.cleared}"${fs.busy ? " disabled" : ""}>${i.cleared ? "되돌리기" : "치우기"}</button></li>`).join("");
  return `<div class="pfl-area"><p class="pfl-sub"><b>영역에 겹치는 실제 벽</b> <small>열린 경계에는 벽 부착 장을 놓지 않아요</small></p><div class="re-chips">${chips}</div>
    ${a.items.length ? `<p class="pfl-sub"><b>벽 앞 가구${picked ? ` · 치우기로 고른 가구 ${picked}개` : ""}</b> <small>치우기는 지우지 않고 숨겨요. '가구 치우기'에서 다시 보이게 할 수 있어요</small></p><ul class="pfl-list pfl-items">${items}</ul>` : ""}</div>`;
}

function applianceChoiceHtml(fs, h, choice) {
  const selected = fs.applianceChoice;
  const keepCandidate = choice.keep.candidate, replacement = choice.replacement;
  const keep = installationExcluded(keepCandidate?.assessment?.installation) ? null : keepCandidate;
  const alternate = installationExcluded(replacement?.candidate?.assessment?.installation) ? null : replacement;
  const blocked = fs.busy || fs.reviewPreviewLoading ? " disabled" : "";
  const price = Number.isFinite(alternate?.price_krw) ? ` · ${alternate.price_krw.toLocaleString("ko-KR")}원` : "";
  return `<section class="pfl-conflict" aria-label="기존 가전 유지 또는 변경">
    <p>기존 가전 <b>${esc(choice.existing.label)}</b> 포함 시 선택한 가전을 모두 넣을 배치안을 찾지 못했어요.</p>
    <p>${esc(choice.reason)}</p>
    ${alternate ? `<p><b>대체 모델</b> ${esc(alternate.label)} (${esc(alternate.sku)})${price}<br>이 모델로 바꾼 배치안에는 선택한 가전이 모두 들어가요.</p>` : "<p>전체 가전을 넣을 수 있는 대체 모델을 찾지 못했어요.</p>"}
    <div class="re-acts">
      <button type="button" class="ghost small" data-pf-appliance-choice="keep" aria-pressed="${selected === "keep"}"${blocked}>기존 가전 유지</button>
      ${alternate ? `<button type="button" class="primary small" data-pf-appliance-choice="replace" aria-pressed="${selected === "replace"}"${blocked}>추천 모델로 변경</button>` : ""}
    </div>
    ${selected === "keep" && keep ? cardHtml(keep, fs, h, true) : ""}
    ${selected === "keep" && !keep ? "<p>기존 가전은 현재 자리에 있어요. 함께 설치할 수 있는 배치안을 찾지 못했어요.</p>" : ""}
    ${selected === "replace" && alternate ? cardHtml(alternate.candidate, fs, h, false) : ""}
  </section>`;
}

function rejectedPlansHtml(candidates, fs, h, open) {
  const unique = [...new Map(candidates.map(c=>[c.id || c, c])).values()];
  if (!unique.length) return "";
  const title = unique.some(c=>hasOperationExclusion(c.assessment?.installation)) ? "배치 조건으로 제외한 안" : "설치불가로 제외한 안";
  return `<details class="pfl-part"${open ? " open" : ""}><summary>${title} ${unique.length}개</summary>${unique.map(c=>cardHtml({...c,can_preview:false,can_apply:false},fs,h,false)).join("")}</details>`;
}

export function plansHtml(fs, h) {
  if (fs.error) return `<p class="pfl-err">${esc(fs.error)}</p>`;
  const r = fs.plans;
  if (!r) return "";
  if (r.appliance_choice) {
    const choice = r.appliance_choice;
    const failed = [choice.keep.candidate, choice.replacement?.candidate].filter(c=>installationExcluded(c?.assessment?.installation));
    return applianceChoiceHtml(fs,h,choice) + rejectedPlansHtml([...asList(r.rejected), ...failed],fs,h,true);
  }
  const np = r.not_placed.length ? `<div class="pfl-np"><b>배치하지 않은 모델</b><ul>${r.not_placed.map((x) => `<li>${esc(h.nameOf(x.sku))} <small>${esc(x.why)}</small></li>`).join("")}</ul></div>` : "";
  const k = r.conflicts;
  const conflict = !k ? "" : `<div class="pfl-conflict" role="status"><p class="pfl-msg">${esc(k.message)}</p><p class="pfl-sub"><b>함께 걸린 조건</b></p><ul class="pfl-checks">${asList(k.conditions).map(x=>`<li>${esc(x)}</li>`).join("")}</ul><p class="pfl-sub"><b>이 중 하나를 바꾸면 돼요</b></p><ul class="pfl-checks">${asList(k.relax).map(x=>`<li>${esc(x.label)} <small>${x.verified ? "계산해 본 방법" : "아직 계산하지 않은 제안"}</small></li>`).join("")}</ul></div>`;
  const note = r.note && !k ? `<p class="pfl-msg">${esc(r.note)}</p>` : "";
  const review = usesFurnitureReview(fs);
  const declined = asList(r.clear_plans).filter(c => asList(fs.declinedClears).includes(c.id));
  const cp = asList(r.clear_plans).filter(c => !declined.includes(c));
  const normal = r.candidates.filter(c=>!installationExcluded(c.assessment?.installation));
  const completeCount = normal.length + (review ? cp.length : 0);
  const exList = `<ul class="pfl-ex">${r.excluded.map((x) => `<li><b>${esc(x.layout_ko)}</b> ${esc(x.why)}</li>`).join("")}</ul>`;
  const oneWall = r.scope === "kitchen" && r.source === "legacy";
  const ex = !r.excluded.length ? "" : !completeCount || oneWall ? exList
    : `<details class="pfl-part pfl-exd"><summary>뺀 형태 ${r.excluded.length}개 <small>왜 안 되는지 보기</small></summary>${exList}</details>`;
  const draft = oneWall ? `<p class="pfl-draft"><span class="kit-tag check">주방 전체 검토 미완료 · 한 면 초안</span> 주방 전체 배치안을 계산하지 못해 벽 한 면에만 놓은 초안이에요. 다른 벽·형태는 아직 보지 않았어요.</p>` : r.scope === "kitchen" && r.source === "review" ? `<p class="pfl-draft"><span class="kit-tag check">주방 전체 검토 미완료 · 연결 확인 필요</span>계산 결과를 받지 못했어요. 연결을 확인한 뒤 다시 계산해 주세요. 아래 조정안은 실제로 생성된 배치가 아니에요.</p>` : "";
  const rejected = [...r.candidates.filter(c=>installationExcluded(c.assessment?.installation)), ...asList(r.rejected)];
  // 처음에는 가장 좋은 2~3개만 (서버 top_count). 나머지는 '더 보기'를 눌러야 펼친다. 미리 보는 안이 접힌 쪽에 있으면 펼쳐 둔다
  const first = Number.isInteger(r.top_count) ? normal.slice(0, r.top_count) : normal;
  const more = normal.slice(first.length);
  const open = fs.moreOpen || more.some(c => c.id === fs.previewId);
  const cards = first.map((c) => cardHtml(c, fs, h, false)).join("")
    + (more.length ? `<button class="ghost small pfl-more" data-pf-more aria-expanded="${open}">${open ? "다른 안 접기" : `다른 안 ${more.length}개 더 보기`}</button>${open ? more.map((c) => cardHtml(c, fs, h, false)).join("") : ""}` : "");
  const order = (r.conditions?.priority === "storage" ? "설치 → 통행 → 수납·작업대 → 동선" : "설치 → 통행 → 동선 → 수납·작업대") + " → 미관(앞선·높이 맞춤)";
  const part = r.partial.length ? `<details class="pfl-part"${r.candidates.length ? "" : " open"}><summary>일부 가전만 넣은 안 ${r.partial.length}개 <small>고른 가전이 다 들어가지 않아요</small></summary>${r.partial.map((c) => cardHtml(c, fs, h, true)).join("")}</details>` : "";
  const kept = declined.flatMap(c => asList(c.furniture_changes?.hide).map(x => x.label));
  const keptNote = review && kept.length ? `<p class="pfl-msg" role="status">${esc(josa(countKo([...new Set(kept)]), "을를"))} 그대로 두면 선택한 가전을 모두 넣는 완성안이 없어요. 아래 걸린 조건을 확인해 주세요. 미리보기는 집을 바꾸지 않았어요.</p>` : "";
  const clearPart = cp.length ? `<details class="pfl-part pfl-clear"${(review ? normal : r.candidates).length ? "" : " open"}><summary>치우면 되는 안 ${cp.length}개 <small>${review ? "치울 가구를 확인해 주세요" : "벽 앞 스캔 가구를 숨기고 놓아요"}</small></summary>${cp.map((c) => cardHtml(c, fs, h, false)).join("")}</details>` : "";
  const work = (r.work_plans || []).length ? `<details class="pfl-part"${r.candidates.length ? "" : " open"}><summary>공사 검토안 ${r.work_plans.length}개</summary>${r.work_plans.map(c => cardHtml({ ...c, can_apply: false }, fs, h, false)).join("")}</details>` : "";
  const dining = r.dining_alternatives?.length ? `<details class="pfl-part" open><summary>식사 자리를 바꾸면 가능한 안</summary>${r.dining_alternatives.map(c => cardHtml({...c,can_apply:false},fs,h,false)).join("")}<button type="button" class="ghost small" data-pf-dining-relax>식사 자리를 다른 공간으로 옮겨 다시 계산</button></details>` : "";
  const problems = r.appliance_problems?.length ? `<details class="pfl-part"><summary>가전 우선 탐색에서 걸린 조건</summary><ul>${r.appliance_problems.map(p=>`<li>벽 ${esc(p.walls.map(w=>h.wallNo(w)).join('·'))} · ${esc(p.skus.join(' · '))}<br>${esc(p.reason)}</li>`).join('')}</ul></details>` : "";
  const searchLimit = !completeCount && (r.appliance_search_limited || r.furniture_search_limited)
    ? '<p role="status">탐색 한도에 도달했어요. 아직 보지 못한 조합이 있어요.</p>' : '';
  const adjustments = (r.adjustments || []).map(c => `<article class="pfl-card part" role="group" aria-label="조건 조정안">
    <header><b>${esc(c.layout_ko)}</b><span class="kit-tag check">배치 위치 미확정 · 조정 필요</span></header>
    <p>선택한 제품을 유지한 검토안이에요. 실제 배치·설치 가능으로 판정한 결과가 아니에요.</p>
    <ol class="pfl-apps">${(c.requested_skus || []).map(s => `<li>${esc(h.nameOf(s))}</li>`).join("")}</ol>
    <ul class="pfl-un">${(c.blocking || []).map(s => `<li>${esc(s)}</li>`).join("")}</ul>
    <ol>${(c.actions || []).map(s => `<li>${esc(s)}</li>`).join("")}</ol></article>`).join("");
  const head = `<p class="pfl-count">배치안 ${completeCount}개${review && cp.length ? ` · 가구를 치우면 가능한 안 ${cp.length}개` : ""}${more.length ? ` · 먼저 ${first.length}개` : ""}${adjustments ? ` · 조정안 ${r.adjustments.length}개` : ""}${r.scope === "kitchen" ? ` · 쓸 수 있는 벽 ${r.walls_allowed.map((w) => h.wallNo(w)).join("·")}${r.walls_from === "zone" ? " (그린 주방 영역)" : r.walls_from === "picked" ? " (직접 고른 벽)" : ""}` : ""}</p>`;
  return `${head}<p class="hint-sm">${order} 순서로 비교해요. 필수 배치 조건을 충족하지 못한 안은 제외해요.${review ? " 비슷한 안이면 기존 물건을 덜 옮기는 안이 앞이에요." : ""}</p>${keptNote}${review ? clearPart : ""}${draft}${np}${conflict}${note}${searchLimit}${ex}<div class="pfl-cards">${cards}</div>${review ? "" : dining}${problems}${rejectedPlansHtml(rejected,fs,h,!normal.length)}${review ? "" : clearPart}${part}${work}${adjustments}`;
}

/** 카드 id로 카드 찾기 (전체·일부 둘 다) */
export function findPlan(fs, id) {
  const r = fs.plans;
  const choice = r?.appliance_choice;
  if (choice && fs.applianceChoice === "keep" && choice.keep.candidate?.id === id) {
    return installationExcluded(choice.keep.candidate.assessment?.installation) ? null : { ...choice.keep.candidate, can_apply: false };
  }
  if (choice && fs.applianceChoice === "replace" && choice.replacement?.candidate.id === id) {
    return installationExcluded(choice.replacement.candidate.assessment?.installation) ? null : choice.replacement.candidate;
  }
  const c = (r && [...r.candidates, ...(r.clear_plans || []), ...r.partial, ...(r.work_plans || []), ...(r.dining_alternatives || [])].find((c) => c.id === id)) || null;
  return c && ((r.work_plans || []).includes(c) || (r.partial || []).includes(c) || c.unplaced?.length || !hasAllSelected(fs,c) || installationExcluded(c.assessment?.installation))
    ? { ...c, can_apply: false, ...(installationExcluded(c.assessment?.installation) ? { can_preview: false } : {}) } : c;
}

const STATE_KO = {
  shown: ["3D 표시 완료", "ok"],
  loading: ["위치 계산 완료 · 3D 모델 불러오는 중", "check"],
  box: ["위치 계산 완료 · 3D 모델을 못 불러와 치수 상자로 표시", "check"],
  none: ["배치하지 못함", "no"],
};
/** 고른 가전마다 상태. placements = 미리보기 장면, missing = {sku: 못 놓은 까닭}, models = {sku: "ok"|"fail"|"loading"} */
export function productStatus(skus, placements, missing = {}, models = {}) {
  const remaining = new Map();
  for (const p of placements) if (p.sku && !p.cab) remaining.set(p.sku, (remaining.get(p.sku) || 0) + 1);
  return skus.map((sku) => {
    const placed = (remaining.get(sku) || 0) > 0;
    if (placed) remaining.set(sku, remaining.get(sku) - 1);
    if (!placed) return { sku, state: "none", why: missing[sku] || "이 배치안에 들어가지 않았어요" };
    const m = models[sku];
    return { sku, state: m === "ok" ? "shown" : m === "fail" ? "box" : "loading", why: null };
  });
}
export function statusHtml(list, h) {
  return `<div class="pfl-st" aria-live="polite"><p class="pfl-sub"><b>고른 가전 상태</b> <small>미리보기 기준</small></p><ul>${list.map((x) => {
    const [label, tone] = STATE_KO[x.state];
    return `<li class="st-${x.state}"><span>${esc(h.nameOf(x.sku))}<small>${esc(x.sku)}</small></span><span class="kit-tag ${tone}">${label}</span>${x.why ? `<small class="pfl-why">${esc(x.why)}</small>` : ""}</li>`;
  }).join("")}</ul></div>`;
}
