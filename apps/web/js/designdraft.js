import { CATEGORY, cloneNeeds, cloneValue, catalogCategories, categoryLabel, productCard, productColor, productImageHtml, catalogView, needsSummary } from "./catalogconversation.js";
// 하우니와 설계하기: 왼쪽 설계 패널과 하우니 채팅이 같이 고치는 설계 초안 하나 (planflow.js의 흐름 상태 fs에 붙인다).
// 공간 → 가전(기존·새로) → 원하는 구성(공사 범위·수납/동선·색) → 미리보기. 배치·판정·가격 계산은 서버와 기존 코드가 한다.
// 채팅 답이 늦게 오면, 그 사이 왼쪽에서 바꾼 항목은 덮지 않는다 (touch로 고친 시점을 적어 둔다).
// 여기는 상태 → HTML과 상태 바꾸기만 (순수 함수, node 테스트용). 서버 호출·3D는 wallrun.js·remodel.js가 한다.
import { addSku, invalidateFlow, locationReady, planSkus, reuseIds, setDining, setScope, setWall, setWallRange, setZone } from "./planflow.js";
import { recommendationsHtml } from "./kitchenrecommendations.js";
import { mergeApplianceSeeds } from "./applianceentry.js";
import { guidedKitchen, usesFurnitureReview, furnitureReviewStep, preparedChoices, surveyStep, nextRequested, hasKeptAppliances } from "./hauniguided.js";
import { areaDraftOf, restoreAreaDraft, selectDesignZone, clearDesignZone, designRegionToken, zoneMeasurements, zoneName, changeDesignFinish, areaFinishHtml, needsBaseWall } from './areadesign.js';
export { selectDesignZone, designRegionToken, designZoneAt, designWallOverlaps } from './areadesign.js';

export { planSkus, reuseIds };
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
const won = (n) => `${Math.round(n).toLocaleString("ko-KR")}원`;

export const DESIGN_CATS = Object.entries(CATEGORY);
const CAT_KO = CATEGORY;
// 카탈로그 가전만 재사용 대상으로 표시한다. 스캔에서만 찾은 물건은 모델 확인이 필요하다.
const APPLIANCES = new Set(Object.keys(CATEGORY));
const FREESTANDING_REUSE = new Set(["refrigerator", "kimchi_refrigerator", "freezer"]);
export const CONSTRUCTION = [["keep", "기존 설비 그대로"], ["furniture", "가구 변경만"], ["utilities", "전기·급배수 변경 검토"]];
export const PRIORITY = [["storage", "수납"], ["flow", "동선"]];
export const FINISHES = ["화이트", "우드", "그레이", "베이지", "블랙"];
const ASK_KO = { scope: "설계할 공간", appliances: "넣을 가전", construction: "공사 범위", priority: "수납·동선 우선", finish: "색·마감" };
const MODE_KO = { keep: "현재 자리 유지", move: "설계 안에서 이동 허용" };

/** 왼쪽에서 고친 항목과 그때의 초안 번호. 이보다 먼저 보낸 채팅의 답은 이 항목을 덮지 않는다 */
export function touch(fs, field) {
  fs.draftRev = (fs.draftRev || 0) + 1;
  fs.touched = { ...(fs.touched || {}), [field]: fs.draftRev };
  return fs.draftRev;
}

/** 이미 놓은 가전은 물건마다 선택한다. 주방 전체 설계는 이동 가능한 냉장·냉동고의 새 자리도 검토한다. */
export function setExisting(fs, item, on, mode) {
  const cur = { ...(fs.existing || {}) };
  if (!on) delete cur[item.id];
  else cur[item.id] = { sku: item.sku, mode: mode || cur[item.id]?.mode ||
    (usesFurnitureReview(fs) && item.canAutoMove ? "move" : "keep") };
  const changed = JSON.stringify(cur) !== JSON.stringify(fs.existing || {});
  fs.existing = cur;
  if (changed) invalidateFlow(fs);
  return changed;
}

const inPoly = ([x, y], poly) => { let c = false; for (let i = 0, j = poly.length - 1; i < poly.length; j = i++) { const [ax, ay] = poly[i], [bx, by] = poly[j]; if ((ay > y) !== (by > y) && x < ax + ((y - ay) * (bx - ax)) / (by - ay)) c = !c; } return c; };

/** 이미 놓은 가전: 설계 공간 안(target) 먼저, 다른 곳(other)은 따로. 스캔에서만 찾은 가전(모델 미확인)은 unverified.
 *  opts: {polygon?: 주방 영역, inside?(xz): 벽 한 면이면 그 벽 앞인지, category(sku)} */
export function existingAppliances(placements = [], objects = [], {
  polygon = null, inside = null, category = () => null, scene, zoneId,
} = {}) {
  const near = (xz) => Array.isArray(xz) && (inside ? inside(xz) : polygon?.length >= 3 ? inPoly(xz, polygon) : false);
  const locked = new Set(scene?.locked || []);
  const hidden = new Set(scene?.hidden_objects || []);
  const replacingRuns = new Set((scene?.kitchen_assembly?.runs || [])
    .filter(run => zoneId && (run.planning_zone_id || run.fill_spec?.zone_id) === zoneId)
    .map(run => run.run_id));
  const replacingHosts = new Set(placements.filter(p => p.cab && !p.locked && !locked.has(p.placement_id) &&
    (replacingRuns.has(p.cab.run) || (zoneId && p.island && p.planning_zone_id === zoneId)))
    .map(p => p.placement_id));
  const apps = placements.filter((p) => !p.cab && !hidden.has(p.placement_id) && typeof p.sku === "string" && !/^(decor|cab):/.test(p.sku) && APPLIANCES.has(category(p.sku)))
    .map((p) => ({
      id: p.placement_id, sku: p.sku, xz: p.center_xz, in_cab: !!p.in_cab,
      canAutoMove: FREESTANDING_REUSE.has(category(p.sku)) && !locked.has(p.placement_id) &&
        (!p.in_cab || replacingHosts.has(p.in_cab)) && ![p.locked, p.on, p.stack_on, p.hung, p.host_of].some(Boolean),
    }));
  return {
    target: apps.filter((a) => near(a.xz)),
    other: apps.filter((a) => !near(a.xz)),
    unverified: objects.filter((o) => APPLIANCES.has(o.category)).map((o) => ({ id: o.object_id, category: o.category })),
  };
}

/** 새로 살 가전 금액만 (이미 있는 가전은 재사용이라 넣지 않는다). 가격을 모르는 모델은 0원으로 치지 않고 따로 센다 */
export function priceSplit(fs, h) {
  let total = 0, unknown = 0;
  for (const s of fs.skus) { const p = h.price?.(s); if (Number.isFinite(p) && p > 0) total += p; else unknown++; }
  return { total, count: fs.skus.length, unknown, existing: Object.keys(fs.existing || {}).length };
}

/** 하우니에 보낼 지금 초안 요약 (아는 것은 다시 묻지 않게) */
export function displayedDesignSkus(root){
 return [...new Set([...root.querySelectorAll("[data-hd-product]")].filter(el=>!el.closest?.('details:not([open]),[hidden],[aria-hidden="true"]')).map(el=>el.dataset.hdProduct).filter(Boolean))].slice(0,80);
}
export function designSummary(fs,displayedSkus=[],people=null) {
  const guided = guidedKitchen(fs);
  return { ...(guided?{guided_kitchen:true,guide_survey:!!fs.guide_survey,guide_budget_done:!!fs.guide_budget_done,
    appliance_picker_open:!!fs.appliancePickerOpen,
    guide_fit:fs.guide_fit||null,guide_fit_done:!!fs.guide_fit_done,people_count:people||null,
    furniture_review_started:usesFurnitureReview(fs)&&!!fs.furniture_review_started}:{}),
    ...(fs.areaFirst?{area_first:true,zone_picker_3d:!!fs.hauni,zone_id:fs.zone?.zone_id||null,zone_name:fs.zone?zoneName(fs.zone):null,zone_purpose:fs.zone?.purpose||null,zones:(fs.zones||[]).map(z=>({zone_id:z.zone_id,name:z.name||'',purpose:z.purpose})),no_appliances:!!fs.no_appliances,appliance_mode:fs.catalogComparison?"recommend":fs.pickMode||null,needs_wall:!!fs.needs_wall,interests:[...(fs.interests||[])]}:{}),scope: fs.scope || null, skus: [...fs.skus], existing: Object.keys(fs.existing || {}).length, categories: [...(fs.wanted || [])],
    ...(fs.needs ? { needs: cloneNeeds(fs.needs) } : {}), displayed_skus:[...new Set(displayedSkus)].slice(0,80), ...(fs.viewed_skus?.length?{viewed_skus:[...fs.viewed_skus].slice(-80)}:{}), ...(fs.preserve_finishes?.length?{preserve_finishes:[...fs.preserve_finishes]}:{}),
    construction: fs.construction || null, priority: fs.priority || null, finish: fs.finish?.length?[...fs.finish]:Object.values(fs.selected_finishes||{}).map(v=>v.tone).filter(Boolean), skipped: [...(fs.skipped || [])], asked: fs.asked || null };
}

/** 추천·직접 선택은 표시 모드다. 선택한 가전과 기존 가전은 유지한다. */
export function chooseApplianceMode(fs, mode) {
  if (!['recommend','manual'].includes(mode)) return false;
  const changed=fs.pickMode!==mode||fs.no_appliances;
  fs.pickMode=mode;fs.no_appliances=false;
  return !!changed;
}

/** 명시적인 추가만 수량을 바꾸며, 기존 가전의 keep/move는 유지한다. */
export function addDesignSku(fs, sku) {
  if(!addSku(fs,sku))return false;
  chooseApplianceMode(fs,fs.pickMode==='manual'?'manual':'recommend');
  touch(fs,'skus');touch(fs,'no_appliances');return true;
}

export function recommendedExisting(fs, h, sku) {
  if (!guidedKitchen(fs) || fs.pickMode !== "recommend" || fs.catalogComparison || fs.skus.includes(sku) ||
      Object.values(fs.existing || {}).some(item => item.sku === sku)) return null;
  return h.existingList?.().target.find(item => item.sku === sku && item.canAutoMove) || null;
}

function resetDraft(fs) {
  setScope(fs, null);
  if(fs.hauni){fs.areaFirst=true;fs.legacyWall=false;}
  Object.assign(fs, { skus: [], existing: {}, wanted: [], needs: null, construction: null, priority: null, finish: [], skipped: [], budget_krw: null,
    detail: null, pickMode: null, keepExisting: null, asked: null, appliancePickerOpen:false, zone: undefined,areaDrafts:{},kitchenCheckAnswers:{},kitchenCheckPrompt:null,kitchenCheckSelection:null,kitchenCheckStarted:false,recommendationFocus:null,regionEpoch:(fs.regionEpoch||0)+1,design_profile_id:null,design_profile_label:null,designProfiles:[],designProfilesKey:null,designProfilesLoading:false,designProfilesError:null,designProfilesNotes:[],designProfilesScopeStatus:null,designProfileError:null,designProfileNote:null });
  fs.kitchen_finish_only=false;fs.kitchen_photo_finishes=null;fs.aiKitchenStyle=null;
  invalidateFlow(fs);
}

/** 하우니가 읽은 조건(patch)을 초안에 넣는다. sentRev 뒤에 왼쪽에서 고친 항목은 그대로 둔다 (kept).
 *  돌려줌 {changed:[항목], kept:[항목], actions:['preview'|'recommend']} */
export function applyPatch(fs, patch = {}, sentRev = 0, h = {}) {
  const changed = [], kept = [], actions = [];
  if(["lookup","compare","hypothetical"].includes(h.intent))return {changed,kept,actions};
  if(h.sentRegion!==undefined&&h.sentRegion!==designRegionToken(fs))return {changed,kept:['zone'],actions};
  const stale = (f) => (fs.touched?.[f] || 0) > sentRev;
  const set = (f, v) => { if (stale(f)) kept.push(f); else if (JSON.stringify(fs[f] ?? null) !== JSON.stringify(v)) { fs[f] = v; changed.push(f); } };
  if (patch.reset) {
    if (Object.values(fs.touched || {}).some((r) => r > sentRev)) kept.push("reset");
    else { resetDraft(fs); changed.push("reset"); }
  }
  if(fs.areaFirst&&Object.hasOwn(patch,'zone_id')){const zone=(h.zones?.()||fs.zones||[]).find(z=>z.zone_id===patch.zone_id);if(stale('zone'))kept.push('zone');else if(patch.zone_id===null){clearDesignZone(fs);changed.push('zone');}else if(zone&&selectDesignZone(fs,zone))changed.push('zone');}
  if (patch.scope&&!fs.areaFirst) { if (stale("scope")) kept.push("scope"); else if (setScope(fs, patch.scope)) changed.push("scope"); }
  const confirmingScope = furnitureReviewStep(fs) === "construction" && CONSTRUCTION.some(([key]) => key === patch.construction);
  if(fs.areaFirst&&patch.no_appliances!==undefined&&!confirmingScope){
    if(stale('no_appliances')||stale('pickMode'))kept.push('no_appliances');
    else{set('no_appliances',!!patch.no_appliances);if(patch.no_appliances&&!stale('skus')){fs.skus=[];fs.pickMode='none';changed.push('skus');}else if(!patch.no_appliances&&fs.pickMode==='none')fs.pickMode='recommend';}
  }
  if(fs.areaFirst&&patch.keep_existing){
    if(stale('existing')||stale('pickMode')||stale('no_appliances'))kept.push('existing');
    else{for(const a of h.existingList?.().target||[])setExisting(fs,a,true,'keep');if(fs.no_appliances)fs.pickMode='keep';changed.push('existing');}
  }
  if(fs.areaFirst&&patch.interests)set('interests',[...patch.interests]);
  if(fs.areaFirst&&patch.needs_wall!==undefined){
    set('needs_wall',!!patch.needs_wall);
    if(fs.needs_wall&&changed.includes('needs_wall'))invalidateFlow(fs);
  }
  for(const key of ['guide_budget_done','guide_fit','guide_fit_done']){
    if(patch[key]!==undefined)set(key,patch[key]);
  }
  if(guidedKitchen(fs)&&patch.dining_seats&&!stale('dining_seats')){
    setDining(fs,'separate',patch.dining_seats);fs.dining_mode_edited=true;changed.push('dining_seats');
  }
  if (patch.needs) { // 대화가 합친 전체 조건으로 바꾼다 (품목 순서·이미 있는 품목·예산). 서버 core/appliance_needs.merge_needs
    if (stale("needs")) kept.push("needs");
    else {
      const n = patch.needs;
      const previousBudget=fs.needs&&Object.hasOwn(fs.needs,'budget_krw')?fs.needs.budget_krw:fs.budget_krw??null;
      fs.needs = cloneNeeds(Object.hasOwn(n,'budget_krw')?n:{...n,budget_krw:previousBudget});
      if(Object.hasOwn(n,'budget_krw')){if(stale('budget_krw')){kept.push('budget_krw');fs.needs.budget_krw=fs.budget_krw??null;}else set('budget_krw',n.budget_krw??null);}
      fs.catalogComparison=null;
      fs.wanted = [...fs.needs.wanted];
      if (!stale("cat") && fs.wanted[0]) fs.cat = fs.wanted[0];
      if (!fs.pickMode) fs.pickMode = "recommend";
      changed.push("needs");
    }
  } else if (patch.categories?.length) {
    fs.wanted = [...new Set([...(fs.wanted || []), ...patch.categories.filter((c) => typeof c==="string"&&c)])];
    if (!stale("cat") && patch.categories[0]) fs.cat = patch.categories[0];
    if (!fs.pickMode) fs.pickMode = "recommend";
    changed.push("categories");
  }
  if(patch.sku_quantities&&typeof patch.sku_quantities==='object'){
    if(stale('skus'))kept.push('skus');
    else{
      const entries=Object.entries(patch.sku_quantities),valid=entries.every(([sku,n])=>h.product?.(sku)&&Number.isInteger(n)&&n>=1&&n<=12);
      const target=new Map(entries),next=fs.skus.filter(s=>!target.has(s));for(const [sku,n] of entries)if(Number.isInteger(n)&&n>=1&&n<=12)next.push(...Array(n).fill(sku));
      if(!valid||next.length>12)kept.push('skus');else if(JSON.stringify(next)!==JSON.stringify(fs.skus)){fs.skus=next;invalidateFlow(fs);changed.push('skus');}
    }
  }else if (patch.skus?.length) {
    if (stale("skus")) kept.push("skus");
    else for (const s of patch.skus) if (h.product?.(s) && !fs.skus.includes(s) && addSku(fs, s)) changed.push("skus");
  }
  for (const f of ["construction", "priority", "budget_krw"]) if (patch[f] != null && !(f==="budget_krw"&&patch.needs&&Object.hasOwn(patch.needs,"budget_krw"))) set(f, patch[f]);
  if (fs.plans && changed.some((f) => f === "construction" || f === "priority")) invalidateFlow(fs); // 순서와 앞 3개가 달라지니 다시 만든다
  if (confirmingScope && !stale("construction")) {
    fs.furniture_review_step = "finish";
    fs.skipped = (fs.skipped || []).filter(key => key !== "construction");
    changed.push("furniture_review_step");
    actions.push("review-finishes");
  }
  if(patch.preserve_finishes&&!stale("finish"))set("preserve_finishes",[...patch.preserve_finishes]);
  if (patch.finish?.length) { if(stale('finish'))kept.push('finish');else if(changeDesignFinish(fs,patch.finish))changed.push('finish'); }
  if (patch.skipped?.length) fs.skipped = [...new Set([...(fs.skipped || []), ...patch.skipped])];
  if (patch.recommend || patch.manual) {
    if(stale('pickMode')||stale('no_appliances'))kept.push('pickMode');
    else { const mode=patch.manual?'manual':'recommend';if(chooseApplianceMode(fs,mode))changed.push('pickMode');actions.push(mode); }
  }
  if (patch.finish_only && fs.areaFirst && !stale('finish')) actions.push('finishes');
  if (patch.move_existing?.length && fs.areaFirst && !stale('existing') && !stale('no_appliances')) {
    const targets = h.existingList?.().target || [];
    const matches = patch.move_existing.map(category => targets.filter(item => h.product?.(item.sku)?.category === category));
    if (matches.every(items => items.length === 1)) {
      for (const [item] of matches) setExisting(fs, item, true, 'move');
      set('no_appliances', false);
      if (fs.pickMode === 'none') fs.pickMode = null;
      changed.push('existing');
    } else actions.push('choose-existing');
  }
  if (patch.preview && !patch.finish_only && (!patch.move_existing || changed.includes('existing'))) actions.push("preview");
  if (changed.length) fs.draftRev = (fs.draftRev || 0) + 1;
  return { changed: [...new Set(changed)], kept, actions };
}

/** Catalog lookup/comparison is transient. Only adoption changes the persisted needs. */
export function applyCatalogResponse(fs,out,sentRev=0,h={}){
 if(h.sentRegion!==undefined&&h.sentRegion!==designRegionToken(fs))return {changed:[],kept:['zone'],actions:[]};
 const late=Object.values(fs.touched||{}).some(r=>r>sentRev),readonly=['lookup','compare','hypothetical'].includes(out.intent);
 const patch={...(out.patch||{})};if(readonly)for(const key of ['needs','categories','skus','sku_quantities','budget_krw','people_count','reset'])delete patch[key];
 const r=applyPatch(fs,patch,sentRev,h);
 if(out.catalog_result&&!late){
  const result=cloneValue(out.catalog_result);
  if(!Array.isArray(result.recommendations)||!Array.isArray(result.groups)){fs.recommendationError='추천 응답을 확인하지 못했어요. 다시 시도해 주세요.';return {...r,actions:['recommend']};}
  fs.recommendation_seq=(fs.recommendation_seq||0)+1;
  if(readonly)fs.catalogComparison={intent:out.intent,needs:cloneNeeds(out.candidate_needs||fs.needs),people_count:out.candidate_people_count||null,result};
  else{fs.catalogComparison=null;Object.assign(fs,{recommendations:result.recommendations,recommendation_groups:result.groups,planning_context:result.planning_context,category_metadata:result.category_metadata||[],combination:result.combination||null,recommendationsLoading:false,recommendationError:null});fs.pickMode='recommend';}
  r.actions=[...new Set([...r.actions,'catalog'])];
 }else if(out.catalog_result&&late)r.kept.push('needs');
 return r;
}
export function adoptCatalogComparison(fs){
 const c=fs.catalogComparison;if(!c)return false;
 fs.needs=cloneNeeds(c.needs);fs.budget_krw=fs.needs?.budget_krw??null;fs.wanted=[...(fs.needs?.wanted||[])];fs.cat=fs.wanted[0]||fs.cat;fs.pickMode='recommend';fs.catalogComparison=null;fs.recommendation_key=null;touch(fs,'needs');return true;
}
export function closeProductDetail(fs){fs.detail=null;}

/** 저장할 초안 (프로젝트마다 하나. 명시적으로 '처음부터'를 누를 때만 지운다) */
export function draftOf(fs) {
  if(fs.areaFirst)return areaDraftOf(fs);
  return { v: 1, scope: fs.scope || null, zone_id: fs.zone?.zone_id || null, wall_id: fs.wall_id || null, wall_range_mm: fs.wall_range_mm || null,
    skus: [...fs.skus], existing: { ...(fs.existing || {}) }, wanted: [...(fs.wanted || [])], needs:cloneNeeds(fs.needs), viewed_skus:[...(fs.viewed_skus||[])], preserve_finishes:[...(fs.preserve_finishes||[])], construction: fs.construction || null,
    priority: fs.priority || null, finish: [...(fs.finish || [])], skipped: [...(fs.skipped || [])], budget_krw: fs.budget_krw || null, pickMode: fs.pickMode || null };
}

/** 저장한 초안 되살리기. zones: 주방 영역들 (저장한 영역만 고른다, 추측하지 않는다). alive(id): 아직 놓여 있는 가전인지 */
export function restoreDraft(fs, saved, { zones = [], alive = () => true } = {}) {
  if(saved?.v===2){const ok=restoreAreaDraft(fs,saved,zones);fs.existing=Object.fromEntries(Object.entries(fs.existing||{}).filter(([id])=>alive(id)));return ok;}
  if (!saved || saved.v !== 1) return false;
  if(saved.scope==='wall'){fs.areaFirst=false;fs.legacyWall=true;}
  if (["kitchen", "wall"].includes(saved.scope)) setScope(fs, saved.scope);
  if (saved.scope === "kitchen" && saved.zone_id) { const z = zones.find((x) => x.zone_id === saved.zone_id); if (z) setZone(fs, z); }
  if (saved.scope === "wall" && saved.wall_id) { setWall(fs, saved.wall_id); if (saved.wall_range_mm) setWallRange(fs, saved.wall_range_mm); }
  fs.skus = (saved.skus || []).filter((s) => typeof s === "string" && s && s.length <= 40).slice(0, 12);
  fs.existing = Object.fromEntries(Object.entries(saved.existing || {}).filter(([id, e]) => alive(id) && e?.sku && ["keep", "move"].includes(e.mode)));
  Object.assign(fs, { wanted: saved.wanted || [], needs:cloneNeeds(saved.needs), viewed_skus:[...(saved.viewed_skus||[])], preserve_finishes:[...(saved.preserve_finishes||[])], construction: saved.construction || null, priority: saved.priority || null,
    finish: saved.finish || [], skipped: saved.skipped || [], budget_krw: saved.budget_krw || null, pickMode: saved.pickMode || null });
  invalidateFlow(fs);
  return true;
}

/** 아직 정하지 않았거나 현장에서 확인할 것 */
function checks(fs) {
  const out = [];
  if(fs.areaFirst){if(fs.construction==='utilities'&&fs.zone?.purpose==='kitchen')out.push('전기·급배수 변경은 현장 확인이 필요해요');return out;}
  if (!fs.scope) out.push("설계할 공간을 골라 주세요");
  else if (fs.scope === "kitchen" && !fs.zone?.zone_id) out.push("주방 영역을 골라 주세요");
  else if (fs.scope === "wall" && !fs.wall_id) out.push("꾸밀 벽을 3D에서 눌러 주세요");
  if (!fs.skus.length && !Object.keys(fs.existing || {}).length) out.push("넣을 가전을 골라 주세요");
  if (fs.construction === "utilities") out.push("전기·급배수 변경은 현장 확인이 필요해요");
  if (!fs.construction && !(fs.skipped || []).includes("construction")) out.push("공사 범위를 알려 주세요");
  for (const k of fs.skipped || []) out.push(`${ASK_KO[k] || k}: 나중에 확인`);
  return out;
}

function placeText(fs, h) {
  if(fs.areaFirst)return fs.zone?`${esc(zoneName(fs.zone))} · ${esc(zoneMeasurements(fs.zone))}`:'아직 정하지 않았어요';
  if (!fs.scope) return "아직 정하지 않았어요";
  if (fs.scope === "kitchen") return `주방 전체${fs.zone?.zone_id ? ` · ${esc(zoneName(fs.zone))}` : ""}`;
  return `벽 한 면${fs.wall_id ? ` · 벽 ${h.wallNo?.(fs.wall_id) || "?"}` : ""}${fs.wall_range_mm ? ` · ${fs.wall_range_mm.map((n) => Math.round(n).toLocaleString("ko-KR")).join("–")} mm` : ""}`;
}

/** '내 설계' 요약 (늘 맨 위) + 열려 있으면 가전 상세. 상세를 열어도 요약은 남는다 */
export function designPanelHtml(fs, h) {
  const ex = Object.entries(fs.existing || {});
  const registered = guidedKitchen(fs) ? h.registeredOwned?.() || [] : [];
  const price = priceSplit(fs, h);
  const news = [...new Set(fs.skus)];
  const totalText=price.unknown?`${price.total>0?`확인된 금액 소계 ${won(price.total)} · `:""}전체 합계 확인 필요 · 가격 확인 필요 ${price.unknown}대`:`합계 ${won(price.total)}`;
  // 정한 것만 줄로 보이고, 아직 안 정한 것은 맨 아래 한 줄로 모은다 (docs/ui-rules.md 3장)
  const open = [];
  const row = (t, v) => { if (v === "정하지 않음" || v === "없음" || v === "아직 정하지 않았어요") { open.push(t); return ""; } return `<div><dt>${t}</dt><dd>${v}</dd></div>`; };
  const cs = checks(fs);
  const kitchen=!fs.areaFirst||fs.zone?.purpose==='kitchen';
  const furniture=(h.areaExisting?.()||[]).filter(item=>!usesFurnitureReview(fs)||!fs.clear?.includes(item.id));
  const people = guidedKitchen(fs) ? h.peopleCount?.() : null;
  const savedNeeds = fs.needs ? needsSummary(fs.needs,c=>categoryLabel(c,fs,h)) : '';
  const peopleEditor = people ? `<details class="hd-people-editor" data-hd-people-editor>
    <summary data-hd-people-edit aria-label="가구원 수 수정, 현재 ${esc(people)}명">${esc(people)}명 <span>수정</span></summary>
    <form class="hd-people-form" data-hd-people-form>
      <input type="number" min="1" max="12" step="1" inputmode="numeric" aria-label="가구원 수" data-hd-people-count value="${esc(people)}" required>
      <span aria-hidden="true">명</span><button type="submit" class="chip">확인</button>
      <button type="reset" class="link">취소</button>
    </form>
  </details>` : '';
  const wallRequest = needsBaseWall(fs) ? `<div class="hd-check">
    <p>${fs.pickingBaseWall ? '도면에서 선택 영역에 닿은 벽을 눌러 주세요.' : '요청하신 위치에 사용할 벽을 골라 주세요.'}</p>
    <div class="chips">
      ${fs.pickingBaseWall ? '' : '<button type="button" class="chip" data-hd-wall-pick>도면에서 벽 고르기</button>'}
      <button type="button" class="chip" data-hd-wall-auto>벽 자동으로 검토하기</button>
    </div>
  </div>` : '';
  const mine = `<section class="hd-mine" aria-label="내 설계"><header><b>내 설계</b><button type="button" class="link" data-hd-reset>처음부터</button></header><dl>
    ${row("공간", placeText(fs, h))}
    ${peopleEditor ? row("가구원 수", peopleEditor) : ""}
    ${fs.wanted?.length ? row("찾는 가전", esc(fs.wanted.map((c) => categoryLabel(c,fs,h)).join(" · "))) : ""}
    ${ex.length || registered.length ? row("유지할 가전", `<ul>${ex.map(([, e]) => `<li>${esc(h.nameOf?.(e.sku) || e.sku)} <small>${MODE_KO[e.mode]}</small></li>`).join("")}${registered.map(o => ownedApplianceRow(o, fs, h)).join("")}</ul><small>구매 금액에서 제외돼요.</small>`) : ""}
    ${furniture.length&&(!guidedKitchen(fs)||fs.furniture_review_started)?row('기존 가전·가구',`${furniture.length}개`):''}
    ${fs.interests?.length?row('추가·변경할 항목',esc(fs.interests.map(k=>({sofa:'소파',tv_storage:'TV장',storage:'수납',lighting:'조명',finishes:'마감',bed:'침대',desk:'책상',wardrobe:'옷장'}[k]||k)).join(' · '))):''}
    ${row("새로 살 가전", news.length ? `<ul>${news.map((s) => `<li>${esc(h.nameOf?.(s) || s)} <small>${esc(s)}${productColor(h.info?.(s)||h.product?.(s))?` · ${esc(productColor(h.info?.(s)||h.product?.(s)))}`:""}</small> ${fs.skus.filter((x) => x === s).length}대${Number.isFinite(h.price?.(s)) && h.price(s)>0 ? ` <small>${won(h.price(s))}</small>` : " <small>가격 확인 필요</small>"}</li>`).join("")}</ul><small>${totalText}</small>` : "없음")}
    ${kitchen?row("공사 범위", fs.construction ? CONSTRUCTION.find(([k]) => k === fs.construction)[1] : "정하지 않음"):''}
    ${!usesFurnitureReview(fs)||fs.priority ? row(guidedKitchen(fs)?"배치 우선순위":"먼저 볼 것", PRIORITY.find(([k]) => k === fs.priority)?.[1] || "정하지 않음") : ""}
    ${row("색·마감", fs.design_profile_label?esc(fs.design_profile_label):fs.finish?.length ? esc(fs.finish.join(" · ")) : Object.keys(fs.selected_finishes||{}).length?esc(Object.entries(fs.selected_finishes).map(([kind,v])=>`${kind==='wall'?'벽지':'바닥'} ${h.areaFinishes?.().find(f=>f.id===v.id)?.tones?.find(t=>t.hex===v.tone)?.name||v.tone}`).join(' · ')):"정하지 않음")}
    ${savedNeeds?row("추천 조건",esc(savedNeeds)):fs.budget_krw ? row("예산", won(fs.budget_krw)) : ""}${fs.preserve_finishes?.length?row("그대로 유지",esc(fs.preserve_finishes.map(k=>({countertop:"상판",wall:"벽",floor:"바닥",cabinet:"가구장"}[k]||k)).join(" · "))):""}
  </dl>${wallRequest}${open.length && fs.zone?.zone_id ? `<p class="hd-open">아직 안 정함: ${open.join(" · ")}</p>` : ""}${cs.length ? `<div class="hd-check"><b>확인 필요</b><ul>${cs.map((x) => `<li>${esc(x)}</li>`).join("")}</ul></div>` : ""}</section>`;
  return mine + (fs.detail ? detailHtml(fs, h, fs.detail) : "");
}

/** 가전 상세: 보기만. '이 가전 선택'을 눌러야 설계에 담고, 실제 3D 배치는 미리보기·적용에서 */
function detailHtml(fs, h, sku) {
  const p = h.info?.(sku) || h.product?.(sku) || { sku, name: sku };
  const rec = (fs.recommendations || []).find((r) => r.sku === sku);
  const install = { built_in: "빌트인", built_in_look: "빌트인 핏", freestanding: "일반 설치" }[p.install_type] || "확인 필요";
  const reason = (rec?.reasons || []).map((r) => (typeof r === "string" ? r : r.label || r.reason || "")).filter(Boolean).join(" · ");
  const status = rec?.installation_status || rec?.status;
  const statusText = ["no_fit", "blocked", "not_installable"].includes(status) ? "이 공간에는 설치가 어려워요" : status === "fit" || status === "pass" ? "치수 기준 설치 가능 (현장 확인 필요)" : "설치 조건 확인 필요";
  const color = productColor(p);
  const n = fs.skus.filter((s) => s === sku).length;
  const existing = recommendedExisting(fs, h, sku);
  return `<section class="hd-detail" aria-label="가전 상세" style="scroll-margin-top:80px"><header><b>가전 상세</b><button type="button" class="ghost small" data-hd-detail-close>닫기</button></header>
    <div class="hd-detail-img">${productImageHtml(p,h)}</div>
    <h3>${esc(p.name)}</h3><p class="hint-sm">${esc(sku)}${color ? ` · ${esc(color)}` : ""}</p>
    <dl><div><dt>치수</dt><dd>${productSize(p)}</dd></div>
      <div><dt>설치 방식</dt><dd>${install}</dd></div>
      <div><dt>가격</dt><dd>${Number.isFinite(p.price_krw) && p.price_krw>0 ? won(p.price_krw) : "가격 확인 필요"}</dd></div>
      ${reason ? `<div><dt>추천 이유</dt><dd>${esc(reason)}</dd></div>` : ""}
      <div><dt>설치 조건</dt><dd>${statusText}</dd></div>${installationFacts(p)}</dl>
    <button type="button" class="primary" data-hd-pick="${esc(sku)}"${!existing && (fs.skus.length >= 12 || p.purchase_eligible===false || p.listed===false) ? " disabled" : ""}>${existing ? "이미 놓은 가전 사용" : n ? `선택됨 ${n}대 · 1대 더` : "이번 설계에 추가"}</button></section>`;
}

const recLine = (r) => (r.reasons || []).map((x) => (typeof x === "string" ? x : x.label || x.reason || "")).find(Boolean) || r.label || "";
/** 카드 한 줄 이유: 그 모델의 실제 값 두 개까지 (맨 끝 공통 안내는 빼고 상세에서) */
const recWhy = (r) => (r.reasons || []).map((x) => (typeof x === "string" ? x : x.label || x.reason || "")).filter((x) => x && !x.startsWith("전원·급배수")).slice(0, 2).join(" · ") || r.label || "";
/** 추천 품목 묶음: 서버 groups(요청 품목 순서 → 나머지). 예전 응답이면 요청 품목·고른 품목부터 만든다 */
function recGroups(fs, h) {
  const recs = fs.recommendations || [];
  if (Array.isArray(fs.recommendation_groups) && fs.recommendation_groups.length)
    return fs.recommendation_groups.filter((g) => g.category).map((g) => ({ ...g, skus: (g.skus || []).filter((s) => recs.some((r) => r.sku === s)) }));
  const wanted = (fs.needs?.wanted?.length ? fs.needs.wanted : fs.cat ? [fs.cat, ...(fs.wanted || [])] : fs.wanted || []).filter((c, i, a) => typeof c==="string" && a.indexOf(c) === i);
  const order = [...wanted, ...catalogCategories(h.allProducts?.()||[],fs.category_metadata||[]).map(m=>m.id).filter((c) => !wanted.includes(c))];
  return order.map((c) => ({ category: c, requested: !wanted.length || wanted.includes(c), empty: null,
    skus: recs.filter((r) => (r.category || h.category?.(r.sku)) === c).sort((a, b) => (a.rank ?? 99) - (b.rank ?? 99)).map((r) => r.sku) }));
}
const productSize=p=>p?.product_dims_mm&&['w','h','d'].some(k=>Number.isFinite(p.product_dims_mm[k])&&p.product_dims_mm[k]>0)
  ? ['w','h','d'].map(k=>Number.isFinite(p.product_dims_mm[k])&&p.product_dims_mm[k]>0?Math.round(p.product_dims_mm[k]).toLocaleString('ko-KR'):'?').join(' × ')+' mm' : '치수 확인 필요';
const installationFacts=p=>{
  const facts=(obj,labels,zero=false)=>Object.entries(labels).filter(([k])=>Number.isFinite(obj?.[k])&&(obj[k]>0||zero&&obj[k]===0)).map(([k,label])=>`${label} ${obj[k].toLocaleString('ko-KR')} mm`).join(' · ');
  const needed=facts(p.required_space_mm,{w:'폭',h:'높이',d:'깊이'}),clear=facts(p.clearance_mm,{side:'한쪽 옆',side_total:'양옆 합계',back:'뒤',top:'위'},true),cut=facts(p.cutout_mm,{w:'폭',d:'깊이'});
  return [[needed,'등록된 설치 공간'],[clear,'등록된 이격'],[cut,'등록된 타공 치수'],[p.needs_drain===true?'배수 연결 필요':'','급배수']].filter(([v])=>v).map(([v,label])=>`<div><dt>${label}</dt><dd>${esc(v)}</dd></div>`).join('');
};

/** 가전 단계: 이미 놓은 가전 고르기(유지·이동) + 추천받기 / 직접 고르기 + 담은 가전. h.existingList() → existingAppliances 결과 */
function ownedApplianceRow(owned, fs, h) {
  const dimensions = owned.dims_known && owned.size_m?.length === 3 ? owned.size_m.map(m=>Math.round(m*1000)).join(' × ') + ' mm · ' : '';
  return `<li>${esc(categoryLabel(owned.category,fs,h))} ${esc(owned.sku||owned.model||'')} <small>${dimensions}${owned.place?'현재 자리 유지':'위치 확인 필요'}</small></li>`;
}

export function designAppsHtml(fs, h, manual = "") {
  fs=catalogView(fs);
  const guided=guidedKitchen(fs),summary=guided?designSummary(fs,[],h.peopleCount?.()):null;
  // 설문 중에도 가전 탭을 유지한다. 답한 조건은 위 내 설계에 표시한다.
  if (surveyStep(summary)) return '<div data-panel-section="appliances"></div>';
  const chooseAgain = '<button type="button" class="link" data-hd-prepare="reset">가전 준비 방법 변경</button>';
  if(guided&&(!fs.pickMode||fs.pickMode==='buy')&&!fs.catalogComparison){
    const buying = fs.pickMode==='buy';
    return `<section class="pfl-step" data-panel-section="appliances" data-hd-appliance-prep><h4>${buying?'새로 살 가전을 어떻게 고를까요?':'가전을 어떻게 준비할까요?'}</h4>
      <div class="pfl-scopes">${preparedChoices(fs.pickMode).map(c=>`<button type="button" class="pfl-scope" data-hd-prepare="${c.mode}"><b>${c.label}</b></button>`).join('')}</div>${buying?chooseAgain:''}</section>`;
  }
  const list = h.existingList?.() || { target: [], other: [], unverified: [] };
  if(fs.areaFirst)list.other=[];
  const exItem = (a) => {
    const on = fs.existing?.[a.id];
    return `<li><label><input type="checkbox" data-hd-existing="${esc(a.id)}" data-sku="${esc(a.sku)}"${on ? " checked" : ""}> ${esc(h.nameOf?.(a.sku) || a.sku)} <small>${esc(a.sku)}${a.in_cab ? " · 장 안" : ""}</small></label>${on ? `<select data-hd-move="${esc(a.id)}" aria-label="${esc(a.sku)} 자리">${Object.entries(MODE_KO).map(([k, t]) => `<option value="${k}"${on.mode === k ? " selected" : ""}>${t}</option>`).join("")}</select>` : ""}</li>`;
  };
  const existing = list.target.length || list.other.length || list.unverified.length ? `<div class="hd-existing"><p><b>이미 놓은 가전</b> <small>설계에 쓸 것만 고르세요. 고르지 않은 가전과 가구는 그 자리 그대로 둬요</small></p>
    ${list.target.length ? `<ul>${list.target.map(exItem).join("")}</ul>` : '<p class="hint-sm">이 공간에 놓은 가전은 없어요</p>'}
    ${list.other.length ? `<details><summary>다른 공간의 가전 ${list.other.length}개</summary><ul>${list.other.map(exItem).join("")}</ul></details>` : ""}
    ${list.unverified.length ? `<p class="hint-sm">스캔에서 찾은 가전 ${list.unverified.length}개 (${esc([...new Set(list.unverified.map((u) => CAT_KO[u.category] || "가전"))].join("·"))})는 모델을 확인하지 못해 설계에 쓰지 않아요.</p>` : ""}</div>` : "";
  const modes = `<div class="hd-modes" role="group" aria-label="가전 고르는 방법">${[...(fs.areaFirst?[["keep","기존 가전 유지"]]:[]),["recommend", "우리 집에 맞는 가전 추천"], ["manual", "내가 직접 모델 고르기"],...(fs.areaFirst?[["none","가전 없이 가구·마감만"]]:[])].map(([k, t]) => `<button type="button" class="${fs.pickMode === k ? "primary" : "ghost"} small" data-hd-pickmode="${k}" aria-pressed="${fs.pickMode === k}">${t}</button>`).join("")}</div>`;
  const finishSelection = '<button type="button" class="primary small" data-hd-complete>가전 선택 완료</button>';
  if(guided&&fs.pickMode==='keep'){
    const registered=h.registeredOwned?.()||[], inputs=fs.guideOwnedForm||{};
    const hasKept=hasKeptAppliances(fs,registered);
    const saved=registered.length?`<ul>${registered.map(o=>ownedApplianceRow(o,fs,h)).join('')}</ul>`:'';
    return `<section class="pfl-step" data-panel-section="appliances"><h4>유지할 가전</h4>${existing}${saved}
      <details class="hd-needs-controls" ${fs.guideOwnedError||!hasKept?'open':''}><summary>가전 모델명이나 크기 입력</summary>
      <form data-hd-owned-form><label>가전 종류<select name="category">${DESIGN_CATS.map(([id,label])=>`<option value="${esc(id)}"${inputs.category===id?' selected':''}>${esc(label)}</option>`).join('')}</select></label>
      <label>모델명<input name="model" value="${esc(inputs.model||'')}" maxlength="100" placeholder="모르면 아래 치수를 입력해 주세요"></label>
      <div class="ka-dims">${[['w','가로'],['h','높이'],['d','깊이']].map(([id,label])=>`<label>${label} (mm)<input name="${id}" value="${esc(inputs[id]||'')}" type="number" min="1" max="10000"></label>`).join('')}</div>
      ${fs.guideOwnedError?`<p role="alert">${esc(fs.guideOwnedError)}</p>`:''}<button type="submit" class="ghost small"${fs.guideOwnedBusy?' disabled':''}>기존 가전 등록</button></form></details>
      <div class="re-chips">${hasKept?`<button type="button" class="primary small" data-hd-prepare="buy">새로 살 가전도 있어요</button><button type="button" class="ghost small" data-hd-complete>유지할 가전만 쓸래요</button>`:''}${chooseAgain}</div></section>`;
  }
  if(guided&&fs.pickMode==='none')return `<section class="pfl-step" data-panel-section="appliances"><h4>가구·마감만 바꾸기</h4><p>기존 가전은 현재 자리에 유지해요.</p><div class="re-chips"><button type="button" class="ghost small" data-hd-browse="builtin">가구 고르기</button><button type="button" class="ghost small" data-hd-show-finishes>색·마감 고르기</button>${chooseAgain}</div></section>`;
  const direct='<button type="button" class="ghost small" data-hd-pickmode="manual">직접 모델 고르기</button>';
  const measurement=fs.guide_fit==='cutout'?['cooktop','기존 상판 타공']:fs.guide_fit==='cabinet'?['refrigerator','기존 냉장고장 안쪽']:null;
  const needsMeasurement=guided&&measurement&&fs.guide_fit_done&&!fs.needs?.dimensions?.[measurement[0]]?.length
    ? `<p role="status">${measurement[1]} 치수 실측 필요</p>` : '';
  const groups = recGroups(fs, h), requested = groups.filter((g) => g.requested), others = groups.filter((g) => !g.requested);
  const kinds=`<div class="re-chips" role="group" aria-label="추천 가전 품목">${requested.map((g)=>`<button type="button" class="re-chip${fs.cat===g.category?' on':''}" data-hd-category="${g.category}" aria-pressed="${fs.cat===g.category}">${esc(categoryLabel(g.category,fs,h))}${g.requested?'':' <small>다른 가전</small>'}</button>`).join('')}</div>`;
  const add = (sku) => `<button type="button" class="ghost small" data-pf-add="${esc(sku)}"${fs.skus.length >= 12 ? " disabled" : ""}>이번 설계에 추가</button>`;
  const row = (r, cat) => productCard({...h.product?.(r.sku),...h.info?.(r.sku),...r,sku:r.sku,name:h.nameOf?.(r.sku)||r.sku,price_krw:r.price_krw??h.price?.(r.sku)},fs,h,recWhy(r),cat?categoryLabel(cat,fs,h):'');
  const empty = (g) => `<li class="hd-empty"><span><em class="hd-cat">${esc(categoryLabel(g.category,fs,h))}</em><b>${esc(g.empty?.why || "선택 영역과 현재 카탈로그에서 추천할 모델을 찾지 못했어요.")}</b>${(g.empty?.adjust || []).map((a) => `<small>${esc(a)}</small>`).join("")}</span></li>`;
  const byCat = (g) => g.skus.map((s) => (fs.recommendations || []).find((r) => r.sku === s)).filter(Boolean);
  const top = requested.length ? `<div class="hd-rec hd-top" data-hd-top aria-label="품목별 1순위"><b>${fs.needs?.wanted?.length ? "말씀하신 품목의 1순위" : "품목별 1순위"}</b><ul>${requested.map((g) => { const rs = byCat(g); return `<li class="hd-group" data-hd-rec-category="${g.category}"><ul>${rs.length ? row(rs[0], g.category) : empty(g)}</ul></li>`; }).join("")}</ul></div>` : "";
  const more = requested.filter((g) => byCat(g).length > 1).map((g) => { const rs = byCat(g).slice(1); return `<details class="hd-rec hd-more" data-hd-more="${g.category}"${fs.cat === g.category && fs.touched?.cat ? " open" : ""}><summary>${esc(categoryLabel(g.category,fs,h))} 더 보기 <small>${rs.length}개 · ${fs.needs?.sort === "price_asc" ? "가격 낮은 순" : fs.needs?.sort === "price_desc" ? "가격 높은 순" : "적합도 순"}</small></summary><ul>${rs.map((r) => row(r)).join("")}</ul></details>`; }).join("");
  const rest = others.length ? `<details class="hd-rec hd-others" data-hd-others${others.some((g) => g.category === fs.cat && fs.touched?.cat) ? " open" : ""}><summary>다른 가전 보기 <small>${others.length}개 품목</small></summary>${others.map((g) => { const rs = byCat(g).slice(0, 3); return `<div data-hd-rec-category="${g.category}"><b>${esc(categoryLabel(g.category,fs,h))}</b>${rs.length ? `<ul>${rs.map((r) => row(r)).join("")}</ul>` : `<p class="hint-sm">${esc(g.empty?.why || "추천할 모델을 찾지 못했어요")}</p>`}</div>`; }).join("")}</details>` : "";
  const nothing = !(fs.recommendations || []).length && !groups.some((g) => g.requested && g.empty);
  const recs = fs.pickMode !== "recommend" ? "" : `${kinds}${fs.recommendationsLoading || fs.recommendationError ? recommendationsHtml(fs,{retryLabel:'다시 시도'}) : nothing ? '<p class="hint-sm">선택 영역과 현재 카탈로그에서 추천할 모델을 찾지 못했어요.</p>' : top + more + rest}${direct}${!fs.recommendationsLoading&&!fs.recommendationError?`<details class="hd-rec-criteria"><summary>추천 기준</summary>${needsMeasurement}${recommendationsHtml(fs,{retryLabel:'다시 시도'})}${guided?'<button type="button" class="ghost small" data-hd-show-survey>하우니에게 기준 수정 요청</button>':''}</details>`:""}`;
  const picked = fs.skus.length ? `<div class="pfl-picked"><b>새로 살 가전 ${fs.skus.length}대</b><ul>${[...new Set(fs.skus)].map((s) => `<li><span><button type="button" class="link" data-hd-detail="${esc(s)}">${esc(h.nameOf?.(s) || s)}</button><small>${esc(s)} · ${fs.skus.filter((x) => x === s).length}대</small></span><button class="ghost small" data-pf-drop="${esc(s)}" aria-label="${esc(s)} 한 대 빼기">− 1대</button><button class="ghost small" data-pf-add="${esc(s)}"${fs.skus.length >= 12 ? " disabled" : ""}>+ 1대</button></li>`).join("")}</ul></div>` : "";
  const prev = mergeApplianceSeeds(fs.skus, h.previous?.() || []).slice(fs.skus.length);
  const previous = prev.length ? `<p class="hint-sm hd-prev">이전 선택: ${esc([...new Set(prev)].map((s) => h.nameOf?.(s) || s).join(", "))} <small>(아직 놓은 가전이 아니에요)</small> <button type="button" class="link" data-hd-prev>설계에 담기</button></p>` : "";
  const n=fs.needs||{}, controls=`<details class="hd-needs-controls"><summary>추천 조건 변경</summary><label>예산 (원)<input type="number" min="0" step="10000" data-hd-needs-budget value="${n.budget_krw||''}"></label><label>예산 범위<select data-hd-needs-scope><option value="each"${n.budget_scope!=='total'?' selected':''}>품목별</option><option value="total"${n.budget_scope==='total'?' selected':''}>전체 합산</option></select></label><label>정렬<select data-hd-needs-sort>${[['','추천 순'],['price_asc','싼 순'],['price_desc','비싼 순'],['size_asc','작은 것부터'],['size_desc','큰 것부터']].map(([v,t])=>`<option value="${v}"${(n.sort||'')===v?' selected':''}>${t}</option>`).join('')}</select></label>${(n.wanted||[]).map(c=>`<div><b>${esc(categoryLabel(c,fs,h))}</b><label>수량<input type="number" min="1" max="12" data-hd-needs-quantity="${esc(c)}" value="${n.quantities?.[c]||1}"></label><label>품목 예산 (원)<input type="number" min="0" data-hd-needs-cap="${esc(c)}" value="${n.caps?.[c]||''}"></label><label>한 대당 예산 (원)<input type="number" min="0" data-hd-needs-unit="${esc(c)}" value="${n.unit_caps?.[c]||''}"></label></div>`).join('')}</details>`;
  const comparison=fs.catalogComparison;
  const compare=comparison?`<section class="hd-comparison"><b>${comparison.intent==='lookup'?'제품 조회':'비교안'}</b>${comparison.intent==='lookup'?'':`<p>${esc(needsSummary(fs.needs,c=>categoryLabel(c,fs,h)))}</p>`}${comparison.people_count?`<p>가구원 ${comparison.people_count}명은 비교용 · 집 정보는 유지해요.</p>`:''}${comparison.intent!=='lookup'?`<button type="button" class="primary small" data-hd-adopt>${comparison.people_count?'가전 조건만 사용':'이 비교 조건 사용'}</button>`:''}<button type="button" class="ghost small" data-hd-comparison-close>현재 추천으로 돌아가기</button></section>`:'';
  const combo=fs.combination,complete=combo?.price_complete!==false&&Number.isFinite(combo?.total_krw)&&combo.total_krw>0;
  const totalLabel=complete?`조합 합계 ${won(combo.total_krw)}`:Number.isFinite(combo?.minimum_total_krw)&&combo.minimum_total_krw>0?`최소 합계 ${won(combo.minimum_total_krw)}`:'합계 확인 필요';
  const combination=combo?`<p class="hd-combination">${totalLabel}${complete&&Number.isFinite(combo.remaining_krw)?` · 남은 예산 ${won(combo.remaining_krw)}`:''}${combo.deficit_krw>0?` · ${won(combo.deficit_krw)} 부족`:''}</p>`:'';

  const selected = [...fs.skus, ...Object.values(fs.existing || {}).map(item => item.sku)];
  const next=guided&&fs.pickMode==='recommend'?nextRequested(fs.needs,selected,sku=>h.product?.(sku)?.category):null;
  const actions=guided?`<div class="re-chips">${next?`<button type="button" class="ghost small" data-hd-category="${esc(next)}">다음 품목 · ${esc(categoryLabel(next,fs,h))}</button>`:''}${selected.length?finishSelection:''}${chooseAgain}</div>`:'';
  return `<section class="pfl-step" data-panel-section="appliances" style="scroll-margin-top:80px"><h4>넣을 가전</h4>${compare}${recs}${combination}${guided?(fs.pickMode==='recommend'?controls:''):fs.catalogComparison?`<details><summary>기존 가전·선택 방법</summary>${existing}${modes}</details>`:`${controls}${existing}${modes}`}${manual}${picked}${previous}${actions}</section>`;
}

const choiceChip = (attr, key, label, on) => `<button type="button" class="re-chip${on ? " on" : ""}" ${attr}="${esc(key)}" aria-pressed="${on}">${esc(label)}</button>`;
const laterChoice = (fs, key) => choiceChip("data-hd-later", key, "나중에", (fs.skipped || []).includes(key));

function finishChoices(fs, choices) {
  return `<div class="re-chips" role="group" aria-label="색·마감 취향">${choices.map(t => choiceChip("data-hd-finish", t, t, (fs.finish || []).includes(t))).join("")}${laterChoice(fs,"finish")}</div>`;
}

export function designStyleHtml(fs, h, profiles, reference) {
  const step = furnitureReviewStep(fs);
  if (step === "furniture" || step === "construction") return "";
  const choices = [...new Set(["모던", ...FINISHES, "네이비", "내추럴", ...(fs.finish || [])])];
  const changed = fs.generated_design || fs.design_profile_id || Object.keys(fs.selected_finishes || {}).length > 0;
  return `<section class="pfl-step hd-styling" data-panel-section="design-style"><h4>스타일·마감</h4>
    ${finishChoices(fs,choices)}${profiles || ""}${guidedKitchen(fs)?"":reference || ""}${areaFinishHtml(fs,h,{compact:true})}
    ${changed&&(!usesFurnitureReview(fs)||!fs.furniture_review_started||step==="finish"||fs.asked==='finish_profiles')?`<button type="button" class="primary small" data-hd-style-preview${fs.areaBusy||fs.busy?" disabled":""}>마감 미리보기</button>`:""}
  </section>`;
}

/** 주방 전체 안내에서는 공사 범위만 직접 고른다. */
export function designPrefsHtml(fs) {
  const guided = guidedKitchen(fs);
  if ((guided && fs.no_appliances) || furnitureReviewStep(fs) === "furniture") return "";
  return `<section class="pfl-step" data-panel-section="wishes"><h4>${guided?"배치 조건":"원하는 구성"}</h4>
    ${fs.areaFirst&&fs.no_appliances?'':`<p class="pfl-sub"><b>공사 범위</b></p><div class="re-chips" role="group" aria-label="공사 범위">${CONSTRUCTION.map(([k, t]) => choiceChip("data-hd-construction", k, t, fs.construction === k)).join("")}</div>
    ${usesFurnitureReview(fs)?"":`<p class="pfl-sub"><b>${guided?"배치 우선순위":"먼저 볼 것"}</b></p><div class="re-chips">${PRIORITY.map(([k, t]) => choiceChip("data-hd-priority", k, t, fs.priority === k)).join("")}${laterChoice(fs,"priority")}</div>`}`}
    ${guided?"":`<p class="pfl-sub"><b>색·마감</b></p>${finishChoices(fs,FINISHES)}
    <p class="hint-sm">비교 순서는 설치 제약 → 동선·사용 편의 → 색·마감이에요. 모르는 것은 '확인 필요'로 남겨요.</p>`}
    </section>`;
}
