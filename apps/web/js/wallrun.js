import { bindProductImages, cloneNeeds, cloneValue, catalogView } from "./catalogconversation.js";
// 벽면 맞춤가구 편집기: 벽을 고르면 그 벽만 정하고, 장은 하나씩 골라 '미리보기 → 여기에 놓기'로 넣는다 (docs/specs/wall-run.md).
// 고칠 때마다 서버 미리보기(/runs/preview)를 받아 3D에 그대로 보여 준다. 장을 놓거나 '저장'을 눌러야 저장된다.
// 자리·사용 폭·문제·판정·필수 구성은 서버가 계산한다. 여기서는 그리고, 고친 값을 모아 보낸다.
import { bayCardHtml } from "./baycard.js";
import { appListHtml, wirePickList } from "./cabpick.js";
import { CATEGORY, esc } from "./core.js";
import { cfgDiff } from "./cabinner.js";
import { cabInnerHtml, innerAxes, innerBox, innerSel, outerFigHtml, wireCabInner, wireOuterFig } from "./cabinnerpanel.js";
import { openEdit, editPolygon, wireEditor } from "./kitchenarea.js";
import { addSku, applyHouseholdContext, dropSku, findPlan, flowHtml, invalidateFlow, locationReady, needsRemovalSelection, newFlow, planFailure, planReady, planRequest, planSkus, photoSkus, productStatus, replaceAppliances, samePlanRequest, setDining, setFurniturePreferences, setIsland, setIslandShapes, setReference, setScope, setSite, setWall, setWallRange, setZone, toggleClear, toggleWall } from "./planflow.js";
import { capturePanelState, restorePanelState } from "./panelstate.js";
import { hauniPanes } from "./hdpanes.js";
import { revealPane } from "./panetabs.js";
import { CEIL_TIP } from "./ceiling.js";
import { mergeApplianceSeeds } from "./applianceentry.js";
import { CONSTRUCTION, applyPatch, applyCatalogResponse, adoptCatalogComparison, designAppsHtml, designPanelHtml, designPrefsHtml, designStyleHtml, designSummary, displayedDesignSkus, draftOf, existingAppliances, restoreDraft, setExisting, touch, selectDesignZone, designZoneAt, designRegionToken, chooseApplianceMode, addDesignSku, recommendedExisting } from "./designdraft.js";
import { loadRecommendations, recommendationKey } from "./kitchenrecommendations.js";
import { guidedKitchen, usesFurnitureReview, furnitureReviewStep, surveyStep, ownedSubmission, hasKeptAppliances, safeHandoffStage } from "./hauniguided.js";
import { acceptKitchenAnswer, kitchenCheckRequest, kitchenQuestions, syncKitchenCheck, wireKitchenCheck } from "./kitchencheck.js";
import { floorZones, designWallOverlaps, needsBaseWall, candidateDesignSpec, designProfileRequest, designProfileKey, changeDesignFinish, chooseDesignProfile, designProfileForZone, clearKitchenStyleSuggestion } from './areadesign.js';
import { wireReferenceGallery } from "./referencegallery.js";
import { paletteCardsHtml, wirePalettePicker, profileCardsHtml, profilePartsHtml } from "./palettepicker.js";
import { siteAnswer } from "./kitchensite.js";
import { requestPlans } from "./planclient.js";
import { installBlock, josa, moveOutLabel, nextState, optionNames, placeable, placementErrors, setRows, snapS, swapKinds } from "./wallbuild.js";

const TIERS = ["base", "wall"];
const TIER_KO = { base: "하부·키큰장", wall: "상부장" };
const LEVEL_MARK = { no: "✕", check: "!", info: "i" };
const VERDICT_KO = { fit: "적합", conditional: "조건부", no_fit: "불가", unknown: "확인 필요" };
const STATUS_KO = { ok: "맞음", check: "확인 필요", site: "현장 확인", blocked: "불가", none: "공식 자료 없음" };
const STYLE_KO = { door: "여닫이", drawer: "서랍", open: "오픈", pullout: "인출", flap: "플랩", homecafe: "홈카페 칸" };
const ROOM_KO = { kitchen: "주방", living: "거실", bedroom: "침실", entrance: "현관", utility: "세탁실" };
const n0 = (v) => Math.round(v).toLocaleString("ko-KR");
let uidSeq = 0;
const uid = () => `m${++uidSeq}`;

/** 정면도 왼쪽 끝 기준 s(mm) ↔ 세계 좌표. 서버 runs.wall_axes와 같은 규칙 */
// 고른 장 지우기: asmMod가 st.sel로 지울 장을 찾으므로 보낸 다음에 선택을 푼다
export function deleteSelectedCab(st, asmMod, mode) {
  asmMod("delete", { mode });
  st.sel = null;
}

export function wallAxes(w, center) {
  const dx = w.end[0] - w.start[0], dz = w.end[1] - w.start[1], L = Math.hypot(dx, dz) || 1e-9;
  const u = [dx / L, dz / L];
  let v = [-u[1], u[0]];
  const mid = [w.start[0] + dx / 2, w.start[1] + dz / 2];
  if (v[0] * (center[0] - mid[0]) + v[1] * (center[1] - mid[1]) < 0) v = [-v[0], -v[1]];
  const r = [v[1], -v[0]];
  const flip = u[0] * r[0] + u[1] * r[1] < 0;
  const origin = flip ? w.end : w.start;
  return { origin, r, v, L, flip, sOf: (p) => ((p[0] - origin[0]) * r[0] + (p[1] - origin[1]) * r[1]) * 1000,
    dist: (p) => Math.abs((p[0] - origin[0]) * v[0] + (p[1] - origin[1]) * v[1]) };
}
export function roomCenter(room) {
  const m = room.walls.map((w) => [(w.start[0] + w.end[0]) / 2, (w.start[1] + w.end[1]) / 2]);
  return [m.reduce((a, p) => a + p[0], 0) / m.length, m.reduce((a, p) => a + p[1], 0) / m.length];
}
/** 그 자리에서 가장 가까운 벽 (놓인 가전을 장으로 감쌀 때) */
export function nearestWall(room, xz) {
  const c = roomCenter(room);
  let best = null;
  for (const w of room.walls) {
    const ax = wallAxes(w, c), s = ax.sOf(xz) / 1000;
    if (s < -0.2 || s > ax.L + 0.2) continue;
    const d = ax.dist(xz);
    if (!best || d < best.d) best = { w, d, ax };
  }
  return best;
}

/** 그 자리 가까이(0.8 m 안) 있는 벽들, 가까운 순서 */
export function nearWalls(room, xz, within = 0.8) {
  const c = roomCenter(room), out = [];
  for (const w of room.walls) {
    const ax = wallAxes(w, c), s = ax.sOf(xz) / 1000;
    if (s < -0.2 || s > ax.L + 0.2) continue;
    const d = ax.dist(xz);
    if (d <= within) out.push({ w, d, ax });
  }
  return out.sort((a, b) => a.d - b.d);
}

/** 프리셋 → 정면도 모듈(보낼 값). over: 고친 값 */
export function moduleFrom(preset, over = {}) {
  return { uid: uid(), preset: preset.id, gap_mm: 0, ...over };
}

// ---------- 정면도 ----------
const WALL_GAP = 5; // 장 등과 벽 면 사이 (서버 runs.WALL_GAP_MM)
/** 공통 천장 마감 부재를 정면도로 투영한다. 통풍을 위한 부재 사이 빈 공간을 보존한다. */
export function ceilingFinishSvg(m, color, bodyTop, ceiling) {
  if (m.ceiling_finish) {
    return (m.ceiling_finish.parts || []).map(p => {
      const b=p.box;
      if (!Array.isArray(b) || b.length !== 6 || !b.every(Number.isFinite) || b[3] <= b[0] || b[4] <= b[1]) return "";
      const x=m.s0+(m.s1-m.s0)/2+b[0], y=-(m.y0+b[4]), w=b[3]-b[0], h=b[4]-b[1];
      const attrs=`x="${x}" y="${y}" width="${w}" height="${h}"`;
      return m.ceiling_finish.ceiling?.confirmed === false ? `<rect class="el-fill-wait" ${attrs}/>`
        : `<rect class="el-fill" ${attrs} style="fill:${esc(color)}"/><rect class="el-fill-hatch" ${attrs}/>`;
    }).join("");
  }
  return m.top_fill_mm > 0 ? `<rect class="el-fill" x="${m.s0}" y="${-bodyTop-m.top_fill_mm}" width="${m.s1-m.s0}" height="${m.top_fill_mm}" style="fill:${esc(color)}"/><rect class="el-fill-hatch" x="${m.s0}" y="${-bodyTop-m.top_fill_mm}" width="${m.s1-m.s0}" height="${m.top_fill_mm}"/>`
    : m.fill_state === "need_ceiling" && ceiling > bodyTop ? `<rect class="el-fill-wait" x="${m.s0}" y="${-ceiling}" width="${m.s1-m.s0}" height="${ceiling-bodyTop}"/>` : "";
}
function elevationSvg(rep, st, cabs, palette, H, ceil) {
  const L = rep.wall.length_mm, pad = 120;
  const fs = Math.round(Math.max(80, L / 58)); // 글자 크기 (정면도 mm 단위). 긴 벽도 읽히게
  const hexOf = (id) => palette.panel?.find((f) => f.id === id)?.hex || "#eee";
  const bad = new Set(rep.issues.filter((i) => i.level === "no").map((i) => i.id));
  const selMod = st.sel?.type === "mod" ? st.rows.base.concat(st.rows.wall).find((m) => m.uid === st.sel.uid)?._pid : null;
  const pend = st.pending ? st.rows.base.concat(st.rows.wall).find((m) => m.uid === st.pending)?._pid : null;
  const ops = rep.openings.map((o) => {
    const w = o.s1 - o.s0, h = o.y1 - o.y0;
    if (o.type === "window") return `<g class="el-win"><rect x="${o.s0}" y="${-o.y1}" width="${w}" height="${h}"/><path d="M${o.s0 + w / 2} ${-o.y1}v${h}M${o.s0} ${-o.y0 - h / 2}h${w}"/><text x="${o.s0 + w / 2}" y="${-o.y1 - 30}">창</text></g>`;
    return `<g class="el-door"><rect x="${o.s0}" y="${-o.y1}" width="${w}" height="${h}"/><path d="M${o.s0} 0 A ${w} ${w} 0 0 1 ${o.s0 + w} ${-w}"/><text x="${o.s0 + w / 2}" y="${-o.y1 - 30}">${o.type === "door" ? "문" : "통로"}</text></g>`;
  }).join("");
  // 놓을 수 있는 구간: 빈 벽이거나 장을 고르는 중일 때만 (바닥 띠 = 하부·키큰장, 위 띠 = 상부장)
  const showFree = !rep.modules.length || st.adding || st.pending;
  const free = showFree ? [["base", -40], ["wall", -1500]].flatMap(([b, y]) => placeable(rep, b).map(([a, c]) =>
    `<g class="el-free"><path d="M${a + 12} ${y}H${c - 12}"/></g>`)).join("") : "";
  const others = (rep.others || []).filter((x) => x.kind !== "fridge").map((x) => `<g class="el-other"><rect x="${x.s0}" y="${-x.y1}" width="${x.s1 - x.s0}" height="${x.y1 - x.y0}" rx="6"/>${x.s1 - x.s0 > 6 * fs ? `<text x="${(x.s0 + x.s1) / 2}" y="${-x.y1 + Math.min(260, (x.y1 - x.y0) / 2)}">${esc(x.label)}</text>` : ""}</g>`).join("");
  const mods = rep.modules.map((m) => {
    const c = cabs[m.id];
    if (!c) return "";
    const w = m.s1 - m.s0, h = c.outer_mm.h, y = -(m.y0 + h);
    const isGlass = !!c.glass;
    const open = c.parts?.style === "open";
    const name = m.label.replace(/ (\d+)$/, "");
    const txt = w > (name.length * 0.95 + 0.6) * fs ? `<text x="${m.s0 + w / 2}" y="${y + Math.min(h / 2, 260)}">${esc(name)}</text>` : "";
    const top = m.kind === "dishwasher" ? (c.parts.counter || 0) : (c.parts.upper_h || 0);
    const cav = ["fridge", "dishwasher", "appliance_tall"].includes(m.kind) ? `<rect class="el-cav" x="${m.s0 + 24}" y="${y + top}" width="${w - 48}" height="${h - top}"/>` : "";
    const tvCav = m.kind === "tvwall" ? `<rect class="el-cav" x="${m.s0 + c.parts.side_w}" y="${y + c.parts.upper_h}" width="${w - 2 * c.parts.side_w}" height="${h - c.parts.upper_h - c.parts.media_h}"/>` : "";
    // 천장 마감판: 몸체와 따로, 결이 다른 판으로. 천장을 확인하기 전에는 점선으로 자리만
    const fill = ceilingFinishSvg(m,hexOf(c.finish?.front),-y,ceil);
    const cls = `${m.id === selMod ? " on" : ""}${m.id === pend ? " pend" : ""}${bad.has(m.id) ? " bad" : ""}`;
    return `<g class="el-mod${cls}" data-mid="${esc(m.id)}" tabindex="0" role="button" aria-label="${esc(m.label)}">
      ${fill}<rect class="el-body" x="${m.s0}" y="${y}" width="${w}" height="${h}" rx="6" style="fill:${isGlass ? "#dfeaf0" : open ? "#f7f4ee" : hexOf(c.finish?.front)}"/>${cav}${tvCav}${txt}</g>`;
  }).join("");
  const fridges = (rep.fridges || []).map((f) => {
    const on = st.sel?.type === "fridge" && st.sel.id === f.id;
    const v = f.check?.verdict;
    return `<g class="el-fr${on ? " on" : ""}${v === "no_fit" ? " bad" : ""}" data-fid="${esc(f.id)}" tabindex="0" role="button" aria-label="${esc(f.label)}">
      <rect x="${f.s0}" y="${-f.h}" width="${f.s1 - f.s0}" height="${f.h}" rx="10"/><path d="M${(f.s0 + f.s1) / 2} ${-f.h + 40}V-60"/>
      ${f.s1 - f.s0 > 5 * fs ? `<text x="${(f.s0 + f.s1) / 2}" y="${-f.h / 2}">냉장고</text>` : ""}</g>`;
  }).join("");
  const ceilLine = `<g class="el-ceil${st.ceilOk ? "" : " unsure"}"><path d="M${-pad} ${-ceil}H${L + pad}"/></g>`;
  return `<svg class="el-svg" id="elSvg" viewBox="${-pad} ${-ceil - pad - fs} ${L + 2 * pad} ${ceil + 2 * pad + 2.4 * fs + fs}" preserveAspectRatio="xMidYMid meet" aria-label="벽 정면도" style="font-size:${fs}px">
    <defs><pattern id="elHatch" width="60" height="60" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><path d="M0 0V60" class="el-hatch"/></pattern></defs>
    <rect class="el-wall" x="0" y="${-ceil}" width="${L}" height="${ceil}"/>
    ${ops}${free}${others}${fridges}${mods}${ceilLine}
    <path class="el-floor" d="M${-pad} 0H${L + pad}"/>
    <g class="el-dim"><path d="M0 ${0.6 * fs}v${0.8 * fs}M${L} ${0.6 * fs}v${0.8 * fs}M0 ${fs}H${L}"/></g>
  </svg>`;
}

// ---------- 편집기 ----------
/**
 * mount: 편집기를 그릴 곳. ctx: {
 *   pid, room, presets, finishes, kinds, api(path, opt), placed(): 지금 저장된 배치, runs(): 저장된 세트,
 *   preview(scene_state), restore(end), saved(resp): 하나 놓거나 저장한 뒤, confirmed(resp, msg): 닫기,
 *   doors(scene_state) → [{id, label, clear, hits}], candidates(kind) → [{sku,name,rule}], toast(msg, bad), wallPick(on), lookWall(wid), look(xz) }
 * start: {run?: 저장된 세트, wall_id?, room?, rows?: 처음 놓아 볼 모듈(상세의 '맞춤장 만들기'), note?}
 */
export function openRunEditor(mount, ctx, start = {}) {
  const P = ctx.presets, byId = Object.fromEntries(P.presets.map((p) => [p.id, p]));
  const externalAppliances = typeof ctx.selectedSkus === "function" && typeof ctx.changeAppliances === "function";
  let selectedSkus = externalAppliances ? [...ctx.selectedSkus()] : null;
  // 하우니와 설계하기 (ctx.hauni): 왼쪽 패널과 채팅이 같은 초안 하나를 고친다 (designdraft.js). 프로젝트마다 저장해 두고 다시 열면 이어 간다
  const hauni = ctx.hauni || null;
  const kitchenZones = () => (ctx.zones?.() || []).filter(z => (hauni||z.purpose === "kitchen") && z.zone_id && z.polygon_m?.length >= 3);
  const newSelectedFlow = () => {
    const flow=newFlow({ ...ctx.planned?.(), ...(externalAppliances ? {skus:[...selectedSkus],externalAppliances:true} : {}), ...(ctx.hauni ? {skus:[],externalAppliances:false} : {}) });
    if (ctx.hauni) {
      flow.hauni = true; flow.areaFirst=true;flow.existing = {}; flow.pickMode = null;flow.zones=kitchenZones();
      if(!flow.zones.length&&ctx.readZones)flow.zones=undefined; // 영역·설비를 안 거친 새 집: 열면서 읽고(없으면 채우고) 그동안 '읽는 중'을 보인다
      const live = new Set(ctx.placed().map(p => p.placement_id));
      restoreDraft(flow, ctx.hauni.load?.(), { zones: kitchenZones(), alive: id => live.has(id) });
      return flow;
    }
    const zone=ctx.initialZone?.();
    if(zone?.purpose==='kitchen'&&zone.zone_id&&zone.polygon_m?.length>=3){setScope(flow,'kitchen');setZone(flow,zone);}
    return flow;
  };
  let previewEpoch = 0, selectionChange = null, lastPreviewScene = null;
  const showPreview = scene => { lastPreviewScene = scene; ctx.preview(scene); };
  const currentPreview = epoch => !closed && !selectionChange && epoch === previewEpoch;
  const st = {
    run_id: null, wall_id: null, room: start.room || start.run?.room || null, rows: { base: [], wall: [] },
    pending: null, sel: null, moves: {}, kitchen: {}, rep: null, cabs: {}, busy: false, seq: 0, picking: false,
    adding: false, palRoom: ROOM_KO[start.room] ? start.room : "kitchen", set: null, inward: null, note: start.note || "", dirty: false, savedAny: false,
    leaving: false, ceilOk: false, folded: false, targetId: null, checking: false, previewError: null,
    // 범위 → 벽 → 가전 → 배치안 (planflow.js). 패널을 그냥 열면 여기서 시작한다. 특정 벽·장으로 열면(제품 상세 '맞춤장 만들기' 등) 바로 편집기
    flow: start.wall_id || start.run || start.rows ? null : newSelectedFlow(), flowKeep: null,
    writing:false, selectionNeedsRecheck:false, loadingWall:false,
    toward: null, // 벽을 누른 쪽 점 [x, z]: 주방·방이 같이 쓰는 벽은 누른 쪽 영역에 장을 짠다 (지예 12-21)
  };
  let first = start.rows ? TIERS.flatMap((t) => (start.rows[t] || []).map((m) => ({ t, m }))) : [];
  let firstPlan = start.plan || null; // 하우니가 짠 맞춤장 (service_cabagent.cab_plan): 처음 벽을 열 때 저장 안 한 채로 놓는다
  const panelMemory={};
  const all = () => TIERS.flatMap((t) => st.rows[t].map((m, i) => ({ m, t, i })));
  const find = (u) => all().find((q) => q.m.uid === u);
  const modOf = (mid) => all().find((q) => q.m.id === mid || q.m._pid === mid);
  const fridgeOf = (id) => st.rep?.fridges?.find((f) => f.id === id);
  const selectFridge = (id) => {
    if (!fridgeOf(id)) return;
    if (st.pending) { ctx.toast("미리보는 장을 적용하거나 취소한 뒤 기준 제품을 바꿔 주세요"); return; }
    st.targetId = id; st.sel = { type: "fridge", id }; st.adding = false; render();
  };
  const labelOf = (m) => byId[m.preset || st.cabs[m._pid]?.preset]?.label || ctx.kinds[st.cabs[m._pid]?.kind]?.label || "장";
  const spec = () => ({
    ...(st.run_id ? { run_id: st.run_id } : {}), wall_id: st.wall_id, absolute: true, ...(st.room ? { room: st.room } : {}),
    ...(st.inward && !st.run_id ? { inward_xz: st.inward } : {}), // 방 세트: 장 정면은 영역 쪽 (저장하면 세트에 남는다)
    ...(st.face && !st.run_id ? { toward_xz: st.face } : {}), // 새 세트: 누른 쪽 벽면만 (주방 벽이 발코니 토막까지 이어지지 않게, 지예 12-22)
    ...(Object.keys(st.kitchen).length ? { kitchen: st.kitchen } : {}),
    moves: Object.entries(st.moves).map(([id, s]) => ({ id, s_mm: s })),
    rows: Object.fromEntries(TIERS.map((t) => [t, st.rows[t].map(({ uid: _u, _pid, ...m }) => m)])),
  });

  // 미리보기: 고칠 때마다 (0.15초 모아서)
  let timer = null, lookPending = null;
  const refresh = () => { clearTimeout(timer); ++st.seq; st.checking = !!st.wall_id; st.previewError = null; if (!selectionChange) timer = setTimeout(run, 150); };
  const run = async () => {
    if (selectionChange || closed) return;
    if (!st.wall_id) { st.rep = null; st.checking = false; ctx.restore(); render(); return; }
    const seq = st.seq, epoch = previewEpoch;
    try {
      const r = await ctx.api(`/api/projects/${ctx.pid}/runs/preview`, { method: "POST", body: JSON.stringify(spec()) });
      if (seq !== st.seq || !currentPreview(epoch)) return;
      st.rep = r;
      if (lookPending === st.wall_id) {
        lookPending = null;
        if (r.wall.start && r.wall.end && ctx.look) ctx.look([(r.wall.start[0] + r.wall.end[0]) / 2, (r.wall.start[1] + r.wall.end[1]) / 2]);
        else ctx.lookWall?.(st.wall_id);
      }
      if (!st.targetId && r.fridges?.length === 1) st.targetId = r.fridges[0].id;
      if (st.targetId && !st.sel && r.fridges?.some((f) => f.id === st.targetId)) st.sel = { type: "fridge", id: st.targetId };
      for (const t of TIERS) st.rows[t].forEach((m, i) => {
        const q = r.modules.find((x) => x.tier === t && x.idx === i);
        if (!q) return;
        m._pid = q.id;
        if (m.s_mm == null) m.s_mm = q.s0; // 서버가 제안한 빈 자리 (놓기 전까지는 미리보기)
      });
      st.cabs = Object.fromEntries(r.scene_state.placements.filter((x) => x.cab).map((x) => [x.placement_id, x.cab]));
      st.ceilOk = !!r.kitchen?.ceiling?.ok;
      showPreview(r.scene_state);
      st.doors = ctx.doors(r.scene_state) || [];
      st.checking = false;
      if (externalAppliances && st.selectionNeedsRecheck) {
        const actual = r.modules.map(m=>m.app?.sku).filter(Boolean).sort();
        st.selectionNeedsRecheck = JSON.stringify(actual) !== JSON.stringify([...selectedSkus].sort());
      }
    } catch (e) {
      if (seq !== st.seq || !currentPreview(epoch)) return;
      st.checking = false; st.previewError = e.message || "미리보기를 다시 확인해 주세요";
      ctx.toast(e.message || "미리보기를 못 했어요", true);
      if (st.pending) { dropPending(); return; } // 놓을 수 없는 모듈(냉장고 위 공간 부족 등)은 넣지 않는다
    }
    render();
    mount.dataset.ver = String(seq); // 미리보기를 받아 다시 그린 횟수 (브라우저 점검이 기다린다)
  };

  // ---------- 되돌리기 (이 벽 편집 전체, 50번까지) ----------
  // 고치기 전 모습을 쌓아 둔다. 미리보기 중인 장은 아직 놓은 것이 아니라 넣지 않는다.
  // 되돌린 모습이 마지막 저장과 다르면 '저장 안 됨'이 되고, 저장을 눌러야 반영된다
  const HIST_MAX = 50;
  const hist = { past: [], future: [], saved: "" };
  const core = (o) => JSON.stringify({ rows: o.rows, moves: o.moves, kitchen: o.kitchen });
  const CFG_KEYS = ["preset", "kind", "outer_mm", "parts", "finish", "glass", "base_mm", "mode", "measured_mm"];
  const snap = () => {
    const rows = {}, cfg = {};
    for (const t of TIERS) {
      rows[t] = st.rows[t].filter((m) => m.uid !== st.pending).map(({ _pid, uid: _u, ...m }) => m);
      // 지운 뒤 저장한 장을 되살릴 때 쓸 설정 (그 번호의 장이 이미 없으면 이 값으로 새로 만든다)
      for (const m of st.rows[t]) { const c = m.id && st.cabs[m._pid]; if (c) cfg[m.id] = Object.fromEntries(CFG_KEYS.filter((k) => c[k] != null).map((k) => [k, c[k]])); }
    }
    return JSON.stringify({ rows, moves: st.moves, kitchen: st.kitchen, cfg });
  };
  const histSync = () => ctx.onHist?.();
  const remember = () => {
    const now = snap();
    if (hist.past[hist.past.length - 1] === now) return;
    hist.past.push(now);
    if (hist.past.length > HIST_MAX) hist.past.shift();
    hist.future.length = 0;
    histSync();
  };
  const histReset = () => { hist.past.length = 0; hist.future.length = 0; hist.saved = core(JSON.parse(snap())); histSync(); };
  const restoreSnap = (txt) => {
    const o = JSON.parse(txt);
    const live = new Map(ctx.placed().map((x) => [x.placement_id, x.cab]));
    const back = (m) => {
      const was = m.id && o.cfg?.[m.id];
      if (was && !live.has(m.id)) return { ...was, ...m, id: undefined, uid: uid() };
      // 저장한 뒤 되돌리면 그때와 달라진 설정을 적어 보낸다 (안 적은 것은 서버가 지금 저장된 값을 그대로 쓴다)
      return { ...m, ...(was ? cfgDiff(was, live.get(m.id), CFG_KEYS, m) : {}), uid: uid() };
    };
    st.rows = { base: (o.rows.base || []).map(back), wall: (o.rows.wall || []).map(back) };
    st.moves = o.moves || {}; st.kitchen = o.kitchen || {};
    st.pending = null; st.sel = null; st.adding = false; st.leaving = false;
    st.dirty = core(JSON.parse(snap())) !== hist.saved;
    if (st.set && !all().length) st.set.id = null; // 되돌려 빈 벽이 되면 '빈 벽' 칩이 눌린다
    refresh(); render(); histSync();
  };
  const travel = (from, to, msg) => {
    if (st.busy || !st.wall_id) return;
    if (st.pending && from === hist.past) { dropPending(); ctx.toast("미리보기를 취소했어요"); return; }
    const txt = from.pop();
    if (txt == null) { histSync(); return; }
    if (st.pending) dropPending(false);
    to.push(snap());
    if (to.length > HIST_MAX) to.shift();
    restoreSnap(txt);
    ctx.toast(st.dirty ? `${msg}. 저장을 눌러야 반영돼요` : msg);
  };

  // ---------- 바꾸기 ----------
  const change = (fn, dirty = true) => { if (dirty) remember(); fn(); if (dirty) st.dirty = true; refresh(); render(); };
  const tierOf = (p) => (ctx.kinds[p.kind]?.band === "wall" ? "wall" : "base");
  /** 카탈로그에서 고른 모듈을 미리보기로만 넣는다 (취소하면 아무것도 안 남음) */
  const startAdd = (pid, extra = {}) => {
    const p = byId[pid];
    if (!p) return;
    if (st.pending) dropPending(false);
    if (externalAppliances && ctx.kinds[p.kind]?.host?.length) {
      const remaining=[...selectedSkus];
      for (const {m} of all()) {
        const sku=m.app?.sku || ctx.placed().find(x=>x.placement_id===m.app?.id)?.sku || st.rep?.modules.find(x=>x.id===m._pid)?.app?.sku;
        const i=remaining.indexOf(sku);if(i>=0)remaining.splice(i,1);
      }
      const explicit=extra.app?.sku || ctx.placed().find(x=>x.placement_id===extra.app?.id)?.sku;
      if (extra.app && (!explicit || !remaining.includes(explicit))) {ctx.toast("선택한 모델과 수량 안에서만 장에 넣을 수 있어요. 가전 선택 화면에서 변경해 주세요",true);return;}
      const matches=remaining.filter(s=>ctx.kinds[p.kind].host.includes(ctx.category(s)));
      if (!extra.app && new Set(matches).size===1) extra={...extra,app:{sku:matches[0]}};
    }
    const m = { uid: uid(), preset: p.id, s_mm: null, fill: true, ...extra };
    st.rows[tierOf(p)].push(m);
    st.pending = m.uid; st.sel = { type: "mod", uid: m.uid }; st.adding = false;
    if (!st.room && p.room) st.room = p.room;
    refresh(); render(); ctx.onHist?.();
  };
  const dropPending = (redo = true) => {
    const q = st.pending && find(st.pending);
    if (q) st.rows[q.t].splice(q.i, 1);
    st.pending = null; st.sel = null;
    if (redo) { refresh(); render(); }
    ctx.onHist?.();
  };
  const patch = (u, fn) => change(() => { const q = find(u); if (q) fn(q.m, q); });
  const cfgOf = (m) => st.cabs[m._pid] || null;
  // 안쪽 칸은 방금 고친 값(m.parts.inner)이 먼저다. 미리보기 응답을 기다리는 동안에도 그림이 되돌아가지 않게
  const innerCab = (m, c) => (m.parts?.inner ? { ...c, parts: { ...c.parts, inner: m.parts.inner } } : c);
  const innerSt = (m) => (st.inner?.id === m.uid ? st.inner : (st.inner = { id: m.uid }));
  const saveErrors = () => selectionChange ? ["가전을 선택하는 중이에요"] : st.selectionNeedsRecheck ? ["가전 선택이 바뀌었어요. 선택한 모델과 수량을 모두 배치하고 다시 검증해 주세요"] : st.checking ? ["치수와 설치 조건을 확인하고 있어요"] : st.previewError ? [st.previewError] : placementErrors(st.rep, st.cabs);

  // ---------- 저장 ----------
  const save = async (msg) => {
    if (st.busy || !st.wall_id) return null;
    st.inner?.flush?.(); // 방금 고친 안쪽 칸도 같이
    const errors = saveErrors();
    if (errors.length) { ctx.toast(errors[0], true); return null; }
    st.busy = true; st.writing = true; render();
    const placing = st.pending && find(st.pending);
    const before = snap();
    try {
      const r = await ctx.api(`/api/projects/${ctx.pid}/runs`, { method: "POST", body: JSON.stringify(spec()) });
      const run = r.run.run;
      st.run_id = r.run.modules.length ? run.run_id : null;
      const keep = placing ? { t: placing.t, i: placing.i } : st.sel?.type === "mod" ? find(st.sel.uid) : null;
      for (const t of TIERS) st.rows[t] = (run.rows[t] || []).map((x) => ({ uid: uid(), id: x.id, s_mm: x.s_mm, fill: x.fill }));
      st.pending = null; st.moves = {}; st.kitchen = {}; st.dirty = false; st.savedAny = true;
      if (placing) { // 놓기도 되돌릴 수 있게: 놓기 전 모습을 쌓는다
        hist.past.push(before); if (hist.past.length > HIST_MAX) hist.past.shift(); hist.future.length = 0;
      }
      // 저장 뒤 장 번호가 생긴다: 쌓아 둔 모습의 같은 자리 장에도 그 번호를 붙여 되돌릴 때 새로 만들지 않게
      hist.saved = core(JSON.parse(snap())); histSync();
      if (keep && st.rows[keep.t][keep.i]) st.sel = { type: "mod", uid: st.rows[keep.t][keep.i].uid };
      else if (st.sel?.type === "mod") st.sel = null;
      ctx.saved(r);
      if (msg) ctx.toast(msg);
      return r;
    } catch (e) { ctx.toast(e.message, true); return null; }
    finally { st.busy = false; st.writing = false; refresh(); render(); histSync(); } // 저장하는 동안 잠근 되돌리기 단추를 다시 연다
  };

  // ---------- 그리기 ----------
  const li = (i) => `<li class="lv-${i.level}" data-goto="${esc(i.id || "")}"><b aria-hidden="true">${LEVEL_MARK[i.level]}</b><span>${esc(i.label)}${i.sub ? `<small>${esc(i.sub)}</small>` : ""}</span></li>`;
  // 막는 문제는 바로, 마감판·틈막이 같은 안내는 접어 둔다. 같은 까닭(창문을 가려요 등)은 한 줄로 묶는다
  const BLOCK_KO = { blocks_window: "창문을 가려요", blocks_door: "문을 막아요" };
  const grouped = (hard) => {
    const out = [], seen = {};
    for (const i of hard) {
      let what = BLOCK_KO[i.code] || (i.code?.startsWith("blocks_") ? "열린 통로를 막아요" : null), nm;
      if (what) nm = i.label.endsWith(what) ? i.label.slice(0, -what.length).replace(/[이가]\s*$/, "").trim() : i.label;
      else { out.push(i); continue; }
      const key = `${i.code}|${what}`;
      const g = seen[key] || (seen[key] = out[out.push({ ...i, what, names: [] }) - 1]);
      g.names.push(nm);
    }
    return out.map((g) => (g.names?.length > 1 ? { ...g, label: `장 ${g.names.length}개가 ${g.what}`, sub: g.names.join(" · ") } : g));
  };
  const issueHtml = (list, notes = []) => {
    const hard = grouped(list.filter((i) => i.level !== "info" && i.code !== "ceiling_unknown")),
      soft = [...list.filter((i) => i.level === "info"), ...notes.map((n) => ({ level: "info", label: n }))];
    const top = hard.slice(0, 2), more = hard.slice(2);
    if (!hard.length && !soft.length) return st.rep.modules.length ? `<p class="re-ok">겹치거나 막는 곳이 없어요</p>` : "";
    return `${top.length ? `<ul class="re-issues">${top.map(li).join("")}</ul>` : ""}
      ${more.length || soft.length ? `<details class="re-more"><summary>${more.length ? `문제 ${more.length}개 더` : ""}${more.length && soft.length ? " · " : ""}${soft.length ? `안내 ${soft.length}개` : ""}</summary><ul class="re-issues">${[...more, ...soft].map(li).join("")}</ul></details>` : ""}`;
  };
  /** 주방이 아닌 방(침실·현관·세탁실·거실) 벽: 주방용 필수 구성·자동 채우기를 보이지 않는다 */
  const roomWall = () => !!(st.room && st.room !== "kitchen");
  const usageText = (rep) => {
    const u = rep.usage, L = rep.wall.length_mm;
    if (!rep.modules.length) return `벽 ${n0(L)} mm · 아직 놓은 장이 없어요`;
    if (roomWall()) return `벽 ${n0(L)} mm 중 ${n0(u.base.used_mm)} mm 사용`; // 방 세트는 키큰장 한 줄이라 하부·상부로 나누지 않는다
    const one = (t) => `${TIER_KO[t]} ${n0(u[t].used_mm)} mm 사용`;
    return `벽 ${n0(L)} mm 중 ${one("base")}${u.wall.used_mm ? ` · ${one("wall")}` : ""}`;
  };
  const sourceText = (rep) => (rep.simulation && rep.modules.length ? `<p class="re-src">스캔 길이와 기본 크기로 본 배치예요. 만들기 전에 현장 실측이 필요해요</p>` : "");
  const NEED_KO = { required: "필수", conditional: "조건부 필수" };
  // 상단 고정: 아직 배치하지 않은 필수 구성 (설계 범위에 따라)
  // 미리보기 중인 장은 아직 놓은 것이 아니다: 서버는 미리보기 장면으로 세니, 그 장 하나뿐이면 '아직 없음'으로 되돌린다
  const required = (rep) => {
    const q = st.pending && find(st.pending);
    const pre = q?.m.preset;
    if (!pre) return rep.required;
    const items = rep.required.items.map((i) => (i.preset === pre && i.count === 1 && i.state !== "kept" ? { ...i, state: "missing", pending: true } : i));
    return { ...rep.required, items, missing: items.filter((i) => i.state === "missing" && i.need !== "optional") };
  };
  const reqHtml = (rep) => {
    const req = required(rep), k = rep.kitchen;
    const scope = st.kitchen.scope || k.scope;
    const keep = st.kitchen.keep_sink ?? k.keep_sink;
    // 범위는 패널 처음(배치안 흐름)에서 정한다. 여기서는 보여 주기만 (예전 '기존 주방 수정'·'냉장고장만'으로 저장된 집도 그대로 읽는다)
    const seg = `<span class="re-scope-t">${esc(k.scope_ko || "")}</span>`;
    const sinkKeep = scope === "edit" && (req.missing.some((i) => i.id === "sink") || keep)
      ? `<label class="re-keep"><input type="checkbox" id="reKeepSink" ${keep ? "checked" : ""}> 다른 벽이나 아일랜드의 기존 싱크대를 그대로 써요</label>` : "";
    const miss = req.missing.filter((i) => !i.pending); // 지금 미리보는 장은 3D에 보이니 빼고 센다
    const chips = miss.map((i) => `<span class="re-need"><i class="re-badge ${i.need}">${NEED_KO[i.need]}</i><b>${esc(i.label)}</b><button class="re-add-s" data-need="${esc(i.preset)}">+ 추가</button></span>`).join("");
    return `<div class="re-req" role="region" aria-label="아직 배치하지 않은 필수 구성">
      <div class="re-req-l"><span class="re-req-t">${miss.length ? "아직 배치하지 않은 필수 구성" : "빠진 필수 구성이 없어요"}</span>${chips}${sinkKeep}</div>${seg}</div>`;
  };
  const ceilHtml = (rep) => {
    const c = rep.kitchen.ceiling;
    // 천장까지 마감할 장이 있을 때만 알린다 (싱크대만 있는 벽에서는 안 띄운다). 스캔 높이로 먼저 마감했으면 확인 전이라고만
    // 천장 높이는 벽 고치기에서만 고친다 (지예 12-22). 여기는 숫자와 바꾸러 가는 단추만
    const scanOnly = c.ok && c.confirmed === false && rep.modules.some((m) => m.fill_state === "on");
    if (!scanOnly && (c.ok || !rep.modules.some((m) => m.fill_state === "need_ceiling"))) return "";
    return `<div class="re-ceil" role="group" aria-label="천장 높이" title="${esc(CEIL_TIP)}">
      <span>${c.ok ? `천장 ${n0(c.mm)} mm · 스캔 (확인 전)` : "천장 높이 모름 · 천장 마감 없음"}</span>
      <button class="ghost small" id="reCeilGo">${c.ok ? "천장 높이 확인" : "천장 높이 넣기"}</button></div>`;
  };
  const resultHtml = (rep) => {
    const frs = (rep.fridges || []).map((f) => `<li class="v-${f.check.verdict}" data-gofr="${esc(f.id)}"><span>${esc(f.label)} 자리<small>${esc(f.check.summary)}</small></span><b>${VERDICT_KO[f.check.verdict] || f.check.verdict_ko}</b></li>`);
    const fit = [...rep.fit.map((f) => `<li class="v-${f.verdict}"${f.verdict === "unknown" ? ` title="${esc(f.summary)}"` : ""}><span>${esc(f.label)}${f.verdict === "unknown" ? "" : `<small>${esc(f.summary)}</small>`}</span><b>${VERDICT_KO[f.verdict] || f.verdict_ko}</b></li>`), ...frs].join("")
      || `<li class="v-none"><span>가전을 넣는 장이 없어요</span></li>`;
    const doors = st.doors?.length ? st.doors.map((d) => `<li class="${d.clear ? "v-fit" : "v-no_fit"}"><span>${esc(d.label)}<small>${d.clear ? "끝까지 열어도 걸리는 것이 없어요" : esc(d.hits.map((h) => `${h.label} (${h.fromDeg}°부터)`).join(", "))}</small></span><b>${d.clear ? "열려요" : "걸려요"}</b></li>`).join("")
      : `<li class="v-none"><span>열어 볼 가전 문이 없어요</span></li>`;
    const util = rep.utilities.length ? rep.utilities.map((u) => `<li class="s-${u.status}"><span>${esc(u.label)}<small>${esc(u.detail)}</small></span><b>${STATUS_KO[u.status] || u.status}</b></li>`).join("")
      : `<li class="v-none"><span>전기·물을 쓰는 장이 없어요</span></li>`;
    const parts = required(rep).items.filter((i) => i.need !== "optional" || i.state !== "missing").map((i) => `<li class="st-${i.state}"><span>${esc(i.label)}<small>${NEED_KO[i.need] || "선택"}</small></span><b>${nextState(i.state)}</b></li>`).join("");
    return `<div class="re-results">
      <section><h4>구성</h4><ul>${parts || `<li class="v-none"><span>이 범위에서 꼭 넣을 장이 없어요</span></li>`}</ul></section>
      <section><h4>들어가요?</h4><ul>${fit}</ul></section>
      <section><h4>문·서랍이 열려요?</h4><ul>${doors}</ul></section>
      <section><h4>전기·급배수·방열</h4><ul>${util}</ul></section></div>`;
  };
  const palette = () => {
    const room = st.palRoom;
    const groups = {};
    for (const p of P.presets) if (p.room === room) (groups[p.group] ||= []).push(p);
    return `<div class="re-pal" id="rePal">
      <div class="re-palhead"><div class="seg2 re-palroom" role="group" aria-label="가구 종류">${Object.entries(ROOM_KO).map(([k, v]) => `<button data-palroom="${k}" class="${room === k ? "on" : ""}" aria-pressed="${room === k}">${v}</button>`).join("")}</div>
        <button class="ghost small" id="rePalClose">닫기</button></div>
      ${Object.entries(groups).map(([g, list]) => `<div class="re-pgrp"><span>${esc(g)}</span><div>${list.map((p) => `<button class="re-chip" data-add="${esc(p.id)}" title="${esc(p.label)}${P.sources[p.source]?.label ? ` · ${esc(P.sources[p.source].label)}` : ""}">${esc(p.label)}</button>`).join("")}</div></div>`).join("")}
    </div>`;
  };
  const pendHtml = () => {
    const q = st.pending && find(st.pending);
    if (!q) return "";
    return `<div class="re-pend" role="group" aria-label="놓을 자리 미리보기" data-orig="mod:${esc(q.m.uid)}">
      ${posHtml(q.m.s_mm, "rePos")}
      <button class="primary small" id="rePlace" ${st.busy || q.m.s_mm == null || saveErrors().length ? "disabled" : ""}>${st.checking ? "치수 확인 중…" : "이 장 적용"}</button>
      <button class="ghost small" id="rePendCancel">취소</button>
      ${saveErrors().length ? `<p class="re-validation" role="status">${esc(saveErrors()[0])}</p>` : ""}</div>`;
  };
  const posHtml = (s, id) => `<span class="re-pos"><button class="icon-btn sm" data-nudge="-50" title="왼쪽으로 50 mm" aria-label="왼쪽으로 50 mm">‹</button>
    <label class="cab-num"><span>왼쪽 벽에서</span><input type="number" inputmode="numeric" step="10" id="${id}" value="${s == null ? "" : Math.round(s)}"><i>mm</i></label>
    <button class="icon-btn sm" data-nudge="50" title="오른쪽으로 50 mm" aria-label="오른쪽으로 50 mm">›</button></span>`;
  const fridgeHtml = () => {
    const f = st.sel?.type === "fridge" && fridgeOf(st.sel.id);
    if (!f) return "";
    const s = st.moves[f.id] ?? f.s0;
    const above = st.rep.modules.some((m) => m.y0 >= f.h - 50 && Math.min(m.s1, f.s1) - Math.max(m.s0, f.s0) > 100);
    const items = (f.check.items || []).map((i) => `<li class="v-${i.verdict}"><span>${esc(i.label)}<small>${esc(i.note || "")}${i.action ? ` · ${esc(i.action)}` : ""}</small></span><b>${i.have_mm != null ? `${n0(i.have_mm)} mm · ` : ""}${VERDICT_KO[i.verdict] || i.verdict_ko}</b></li>`).join("");
    return `<div class="re-props" data-orig="fr:${esc(f.id)}"><div class="re-ph"><div><span class="cab-kicker">${f.in_cab ? "냉장고장 안 냉장고" : "벽에 둔 냉장고"}</span><h3>${esc(f.label)}</h3>
      <small>냉장고만 옮겨요. 장과 위 수납장은 그대로 두고 여유·문 결과만 다시 봐요</small></div></div>
      <div class="re-row"><span>위치</span>${posHtml(s, "reFrPos")}</div>
      <div class="re-results"><ul>${items}</ul></div>
      ${f.in_cab ? "" : above ? `<p class="hint-sm">위에 수납장이 있어요</p>` : `<button class="ghost small" id="reOverAdd">냉장고 위 수납장 추가</button>`}
      ${f.check.rule_id ? "" : `<p class="hint-sm">이 모델은 LG 공식 설치 여유를 확인하지 못했어요. 숫자는 보여 주지만 판정은 확인 필요예요</p>`}</div>`;
  };
  const targetHtml = (rep) => {
    const fs = rep.fridges || [];
    if (!fs.length) return "";
    const f = fridgeOf(st.targetId);
    const over = f && rep.modules.some((m) => m.y0 >= f.h - 50 && Math.min(m.s1, f.s1) - Math.max(m.s0, f.s0) > 100);
    return `<section class="re-target" aria-label="장을 맞출 기준 냉장고"><label for="reTarget"><b>어느 냉장고에 맞출까요?</b></label>
      <select id="reTarget"><option value="">기준 냉장고 선택 (${fs.length}대)</option>${fs.map((x, i) => `<option value="${esc(x.id)}"${x.id === st.targetId ? " selected" : ""}>${i + 1}. ${esc(x.label)} · 왼쪽 ${n0(x.s0)} mm</option>`).join("")}</select>
      ${f ? `<p>${esc(f.label)} · 제품 폭 ${n0(f.s1 - f.s0)} × 높이 ${n0(f.h)} mm</p><div class="re-target-acts">
      ${!f.in_cab && P.presets.some((p) => p.kind === "fridge") ? `<button class="primary small" id="reTargetCab"${st.pending || st.busy || st.checking ? " disabled" : ""}>이 냉장고에 맞는 장</button>` : ""}
      ${!f.in_cab && !over && byId.over_fridge ? `<button class="ghost small" id="reTargetOver"${st.pending || st.busy || st.checking ? " disabled" : ""}>위 수납장만 추가</button>` : ""}
      <button class="ghost small" id="reTargetInspect"${st.pending ? " disabled" : ""}>냉장고 위치·여유</button></div>
      <small>제품 치수와 설치 여유를 따로 확인해요. 공식 자료가 없는 항목은 확인 필요로 남아요.</small>` : `<p>같은 모델도 놓인 위치별로 골라요. 제품을 선택하면 만들 장을 고를 수 있어요.</p>`}</section>`;
  };
  const propsHtml = () => {
    const q = st.sel?.type === "mod" && find(st.sel.uid);
    if (!q) return "";
    const { m } = q, c = cfgOf(m), pr = byId[m.preset || c?.preset] || null;
    if (!c) return `<div class="re-props"><p>불러오는 중…</p></div>`;
    const k = ctx.kinds[c.kind] || {};
    const label = pr?.label || k.label || c.kind;
    const opts = pr?.options || {};
    const mod = st.rep?.modules.find((x) => x.id === m._pid);
    const chips = (name, list, cur, unit = "") => list?.length ? `<div class="re-chips" role="group" aria-label="${name}">${list.map((v) => `<button data-${name}="${v}" class="${Math.round(cur) === v ? "on" : ""}">${n0(v)}${unit}</button>`).join("")}</div>` : "";
    const finPart = st.finPart || "front";
    const sw = (part) => `<div class="cab-sws" role="radiogroup" aria-label="${part === "front" ? "도어 색" : "몸통 색"}">${(ctx.finishes.panel || []).map((f) => `<button class="cab-sw k-${esc(f.kind)}${c.finish?.[part] === f.id ? " on" : ""}" data-sw="${part}" data-fin="${esc(f.id)}" title="${esc(f.label)}" aria-label="${esc(f.label)}" style="--sw:${esc(f.hex)}"><i></i></button>`).join("")}</div>`;
    const styles = k.styles?.length ? `<label class="re-sel"><span>문짝</span><select id="reStyle">${k.styles.map((s) => `<option value="${s}" ${c.parts.style === s ? "selected" : ""}>${STYLE_KO[s]}</option>`).join("")}</select></label>` : "";
    const hinge = "hinge" in c.parts && (c.parts.style || "door") === "door" && (c.parts.doors || 1) === 1 ? `<label class="re-sel"><span>여는 쪽</span><select id="reHinge"><option value="r" ${c.parts.hinge === "r" ? "selected" : ""}>오른쪽 경첩</option><option value="l" ${c.parts.hinge === "l" ? "selected" : ""}>왼쪽 경첩</option></select></label>` : "";
    const canMould = k.door_profiles?.length && !["drawer", "open", "pullout", "flap", "rail", "rail2"].includes(c.parts.style);
    const moulded = c.parts.door_profile === "shaker";
    const profile = canMould ? `<label class="re-sel"><span>도어 형태</span><select id="reDoorProfile"><option value="flat" ${!moulded ? "selected" : ""}>${c.glass ? "유리" : "평면"}</option><option value="shaker" ${moulded ? "selected" : ""}>몰딩</option></select></label>` : "";
    const mouldedHandles = canMould && moulded ? `<label class="re-sel"><span>몰딩 도어 손잡이</span><select id="reMouldHandle">${[["steel","스틸"],["black","블랙"],["brass","브라스"]].map(([id,label])=>`<option value="${id}" ${c.finish?.handle===id ? "selected" : ""}>${label}</option>`).join("")}</select></label>` : "";
    const glass = c.glass && !moulded ? `<label class="re-sel"><span>유리</span><select id="reGlass">${(ctx.finishes.glass || []).map((g) => `<option value="${esc(g.id)}" ${c.glass === g.id ? "selected" : ""}>${esc(g.label)}</option>`).join("")}</select></label>` : "";
    const hung = q.t === "wall" || "base_mm" in c;
    const app = k.host?.length ? appPicker(m, c, k) + bayHtml(m, c) : "";
    const num = (id, v, lab) => `<label class="cab-num"><span>${lab}</span><input type="number" inputmode="numeric" min="0" step="10" id="${id}" value="${v ?? ""}"><i>mm</i></label>`;
    const fillable = mod && mod.fill_state !== "none";
    const fillNote = { on: `장 위 ${n0(mod?.top_fill_mm || 0)} mm는 마감판이에요 (수납 아님)`, need_ceiling: "천장 높이를 확인하면 마감판을 그려요",
      blocked_opening: "위에 창·문이 있어 마감판을 두지 않았어요", above_ceiling: "장이 천장보다 높아요", off: "장 위를 비워 둬요" }[mod?.fill_state] || "";
    const isNew = st.pending === m.uid;
    const divides = !!innerSel(c), inPane = divides && st.modPane === "inner";
    const paneSeg = divides ? `<div class="seg2 re-modpane" role="group" aria-label="고칠 것">${[["size", "치수·마감"], ["inner", "안쪽"]].map(([k, v]) => `<button data-modpane="${k}" class="${(k === "inner") === inPane ? "on" : ""}" aria-pressed="${(k === "inner") === inPane}">${v}</button>`).join("")}</div>` : "";
    return `<div class="re-props" data-orig="mod:${esc(m.uid)}">
      <div class="re-ph"><div><span class="cab-kicker">${esc(TIER_KO[q.t])}${isNew ? " · 미리보기" : ""}</span><h3>${esc(label)}</h3>
        <small>${pr ? (P.sources[pr.source]?.url ? esc(P.sources[pr.source].label || "") : "") : "직접 만든 장"}</small></div>
        ${isNew ? "" : `<div class="re-acts" role="group" aria-label="장 다루기"><button class="ghost small" data-act="snapl">왼쪽에 붙이기</button><button class="ghost small" data-act="snapr">오른쪽에 붙이기</button><button class="ghost small" data-act="front">옆 장과 앞면 맞추기</button><button class="ghost small danger" data-act="del">삭제</button></div>`}</div>
      ${paneSeg}
      ${inPane ? `<div data-ci-slot>${cabInnerHtml(innerCab(m, c), innerSt(m))}</div></div>` : `
      ${isNew ? "" : `<div class="re-row"><span>위치</span>${posHtml(m.s_mm, "rePosSel")}</div>`}
      ${app}
      ${opts.w?.length ? `<div class="re-row"><span>폭</span>${chips("w", opts.w, c.outer_mm.w)}</div>` : ""}
      ${outerFigHtml(innerCab(m, c), (a) => `id="re${a.toUpperCase()}"`)}
      <div class="re-grid re-dims">${hung ? num("reBase", c.base_mm, "바닥에서 밑면") : ""}</div>
      ${fillable ? `<label class="re-tog"><input type="checkbox" id="reFill" ${m.fill !== false ? "checked" : ""}> 천장까지 마감 <small>${esc(fillNote)}</small></label>` : ""}
      <div class="re-grid">${styles}${profile}${hinge}${glass}${mouldedHandles}</div>
      <div class="re-fin"><div class="seg2 re-finpart" role="group" aria-label="색 입힐 곳">${[["front", "도어"], ["body", "몸통"]].map(([k, v]) => `<button data-finpart="${k}" class="${finPart === k ? "on" : ""}" aria-pressed="${finPart === k}">${v}</button>`).join("")}</div>
        ${sw(finPart)}
        <div class="re-finnow"><span>${esc((ctx.finishes.panel || []).find((f) => f.id === c.finish?.[finPart])?.label || "")}</span><button class="ghost small" id="reFinAll">이 색을 이 벽 장 전체에</button></div></div>
    </div>`}`;
  };
  // 가전 기준 맞춤장: 새 장 설계 / 기존 장에 맞추기 + 검토 카드 (규칙이 있는 모델만)
  const bayHtml = (m, c) => {
    const mod = st.rep?.modules.find((q) => q.id === m._pid);
    if (!mod?.app) return "";
    const ex = c.mode === "existing", ms = c.measured_mm || {};
    const inp = (a, lab) => `<label class="cab-num"><span>${lab}</span><input type="number" inputmode="numeric" min="0" step="1" data-bm="${a}" value="${ms[a] ?? ""}" placeholder="?"><i>mm</i></label>`;
    const role = { proposal: "공식 조건으로 잡은 제안 치수예요 (배치 검토용)", measured: "줄자로 잰 기존 장 값을 그대로 써요. 가전을 바꿔도 바꾸지 않아요", user: "직접 넣은 치수예요" }[mod.dims_role] || "";
    return `<div class="re-bay">
      <div class="seg2 cab-mode" role="group" aria-label="장 만드는 방법"><button data-bmode="new" class="${ex ? "" : "on"}" aria-pressed="${!ex}">새 장 설계</button><button data-bmode="existing" class="${ex ? "on" : ""}" aria-pressed="${ex}">기존 장에 맞추기</button></div>
      ${role ? `<p class="hint-sm">${esc(role)}</p>` : ""}
      ${ex ? `<p class="cab-sub">기존 장 안쪽 실측 <span class="muted">비워 두면 판정 불가 (0으로 채우지 않아요)</span></p><div class="re-grid">${inp("w", "안쪽 폭")}${inp("h", "안쪽 높이")}${inp("d", "안쪽 깊이")}</div>` : ""}
      ${mod.bay ? bayCardHtml(mod.bay, c.kind, { align: true }) : ""}
      <button class="ghost small" data-selfr="${esc(mod.app.id)}">${moveOutLabel(CATEGORY[ctx.category(mod.app.sku)])}</button></div>`;
  };
  const appPicker = (m, c, k) => {
    if (externalAppliances) return `<div class="re-app"><span>선택한 가전</span><b>${esc(st.rep?.modules.find(q=>q.id===m._pid)?.app?.sku ? ctx.nameOf(st.rep.modules.find(q=>q.id===m._pid).app.sku) : "아직 배정되지 않은 가전장")}</b><small>모델·수량은 외부 가전 선택 화면에서 변경해요</small><button class="ghost small" data-pf-change-appliances>선택 변경</button></div>`;
    const placed = ctx.placed().filter((x) => !x.cab && !String(x.sku).startsWith("decor:") && k.host.includes(ctx.category(x.sku)));
    const cand = ctx.candidates(c.kind);
    const curId = m.app?.id, curSku = m.app?.sku;
    const inCab = st.rep?.modules.find((q) => q.id === m._pid)?.app;
    const label = inCab ? ctx.nameOf(inCab.sku) : null;
    return `<div class="re-app"><span>넣을 가전</span>
      ${label ? `<b>${esc(label)}</b><small>${inCab.cab_made === false ? "이미 놓은 가전을 연결했어요" : "이 장과 같이 놓아요"}</small>` : `<small>가전을 고르지 않으면 빈 공간 치수로만 보고, 설치 기준은 확인 필요로 나와요</small>`}
      ${label ? `<button class="ghost small" data-app-out>가전 빼기</button>` : ""}
      ${appListHtml([...placed.map((x) => ({ ...(ctx.photo?.(x.sku) || {}), sku: x.sku, name: ctx.nameOf(x.sku), pick: `id:${x.placement_id}`, group: "이미 놓은 가전 연결", note: "이미 놓은 가전" })),
        ...cand.map((q) => ({ ...q, pick: `sku:${q.sku}` }))], curId ? `id:${curId}` : curSku ? `sku:${curSku}` : null, `id="reApp" aria-label="넣을 가전 고르기"`)}</div>`; // 사이드바 사진 목록 (지예 12-17)
  };
  // 벽은 3D에서 누른다 (커서를 올린 벽이 옅게 물든다). 영역이 있는 빈 벽은 방 세트를 미리 놓는다 (저장 전까지 저장 안 됨)
  const wallStep = () => `<div class="re-step"><h3>어느 벽을 직접 고칠까요?</h3><p>3D에서 벽을 누르세요</p>
    <p class="pfl-manual"><button class="link" id="reToPlans">가전을 골라 배치안부터 볼래요</button></p></div>`;
  // ---------- 범위 → 벽 → 가전 → 배치안 (planflow.js) ----------
  const flowH = {
    nameOf: (s) => ctx.nameOf(s), wallNo: (w) => ctx.room.walls.findIndex((q) => q.wall_id === w) + 1,
    allWalls: () => ctx.room.walls.map((w) => w.wall_id), room: () => ctx.room,
    products: (cat) => ctx.planProducts?.(cat?[cat]:null) || [], allProducts:()=>ctx.planProducts?.(null)||[], categoryLabel:cat=>ctx.categoryLabel?.(cat), product: (s) => (ctx.planProducts?.(null) || []).find((p) => p.sku === s) || ctx.productOf?.(s),
    // 하우니와 설계하기: 내 설계 요약·가전 상세·기존 가전 고르기·원하는 구성
    category: (s) => ctx.category(s), price: (s) => hauni?.info?.(s)?.price_krw ?? null, info: (s) => hauni?.info?.(s) || null, photo: (s) => hauni?.photo?.(s) || null, thumb: (s) => hauni?.thumb?.(s) || null,
    previous: () => hauni?.previous?.() || [],
    zones:()=>st.flow?.zones||kitchenZones(),
    areaFinishes:()=>ctx.areaFinishes?.()||[],
    areaExisting:()=>ctx.areaExisting?.(st.flow?.zone)||[],
    existingList: () => {
      const fs = st.flow, wall = fs?.scope === "wall" && fs.wall_id;
      return existingAppliances(ctx.placed(), ctx.room.objects || [], {
        category: ctx.category, polygon: wall ? null : fs?.zone?.polygon_m,
        scene: ctx.currentScene?.({original:true}), zoneId: wall ? null : fs?.zone?.zone_id,
        inside: wall ? (xz) => nearWalls(ctx.room, xz).some((n) => n.w.wall_id === wall && n.d < 0.9) : null,
      });
    },
    peopleCount: () => {
      const prof=ctx.homeProfile?.();
      return Number(prof?.people_count || String(prof?.people||'').match(/\d+/)?.[0]) || null;
    },
    registeredOwned: () => st.flow?.keepExisting===false ? [] : (ctx.homeOwned?.() || []).filter(o => o.keep!==false && (o.place?.zone_id || o.confirmed_zone_id) === st.flow?.zone?.zone_id),
    designApps: (manual) => st.flow ? designAppsHtml(st.flow, flowH, manual) : "",
    designPrefs: () => st.flow ? designPrefsHtml(st.flow) : "",
    designStyle: reference => st.flow ? designStyleHtml(st.flow,flowH,designProfilesHtml(st.flow),reference) : "",
    placed: () => ctx.placed().filter((p) => !p.cab && ["refrigerator", "kimchi_refrigerator", "freezer"].includes(ctx.category(p.sku))).map((p) => {
      const xz = p.center_xz;
      const near = Array.isArray(xz) && nearWalls(ctx.room, xz)[0];
      return near ? { id: p.placement_id, sku: p.sku, name: ctx.nameOf(p.sku), wall_id: near.w.wall_id, wallNo: ctx.room.walls.indexOf(near.w) + 1, s: near.ax.sOf(xz) } : null;
    }).filter(Boolean),
  };
  const flowOff = () => { if (st.flow) st.flow.status = null; if (st.flow?.previewId||st.flow?.areaPreview) { st.flow.previewId = null;st.flow.areaPreview=null;ctx.restore(); } };
  const cabinetPhotoState = () => {
    const fs = st.flow;
    if (fs?.areaAction !== 'cabinet_finishes' || !fs.photoDesign ||
        !(fs.areaBusy || fs.areaPreview || fs.areaError)) return null;
    return { preview: fs.areaPreview, busy: fs.areaBusy, writing: st.writing, error: fs.areaError };
  };
  const pickingDesignZone = () => !!(st.flow?.hauni && st.flow.areaFirst && st.flow.scope !== 'wall' && (!st.flow.zone || st.hdTab === 'space'));
  const markArea = () => { const f = floorZones(st.flow, pickingDesignZone()); ctx.markZones?.(f.zones, f.picking); ctx.markKitchenArea?.(!cabinetPhotoState() && (st.flow?.scope === "kitchen"||st.flow?.areaFirst)
    ? st.flow.ka ? editPolygon(st.flow.ka) : st.flow.zone?.polygon_m || null : null); };
  let reviewOverlayKey = JSON.stringify([null, false]);
  const furnitureReviewStage = () => !!(st.flow && usesFurnitureReview(st.flow) && st.flow.furniture_review_started
    && (st.hdTab === "wish" || st.hdTab === "preview"));
  const furnitureReviewActive = () => !!(furnitureReviewStage() && furnitureReviewStep(st.flow) === "furniture"
    && st.hdTab === "wish" && !closed && !selectionChange
    && !st.flow.pickingBaseWall && !st.flow.busy && !st.flow.areaBusy && !st.busy && !st.writing && !st.folded);
  const canFinishFurnitureReview = () => furnitureReviewActive() && planReady(st.flow);
  const updateFurnitureReviewScene = () => {
    const selecting = furnitureReviewActive();
    const reviewingConditions = furnitureReviewStage() && furnitureReviewStep(st.flow) !== "furniture" && st.hdTab === "wish";
    const waitingForPreview = furnitureReviewStage() && (reviewingConditions || st.hdTab === "preview") && !closed && !selectionChange
      && !st.flow.previewId && !st.flow.areaPreview;
    const ids = (selecting || waitingForPreview && !st.flow.kitchen_finish_only) ? st.flow.clear : null;
    const key = JSON.stringify([ids, selecting]);
    if (key === reviewOverlayKey) return;
    reviewOverlayKey = key;
    ctx.markReviewFurniture?.(ids, selecting);
  };
  const setReviewFurniture = ids => {
    const fs = st.flow;
    flowOff();
    invalidateFlow(fs);
    fs.clear = ids;
    touch(fs,'clear');
    render();
  };
  const pickReviewFurniture = objectId => {
    if (!furnitureReviewActive()) return false;
    const fs = st.flow;
    if (fs.clear.includes(objectId)) return false;
    if (!ctx.reviewableFurniture?.(fs.zone)?.some(item => item.id === objectId)) return false;
    setReviewFurniture([...fs.clear, objectId]);
    return true;
  };
  const undoReviewFurniture = () => {
    if (!furnitureReviewActive() || !st.flow.clear.length) return false;
    setReviewFurniture(st.flow.clear.slice(0, -1));
    return true;
  };
  const flowRun = async () => {
    const fs = st.flow;
    if (!fs || (fs.kitchen_finish_only && guidedKitchen(fs)) || !planReady(fs) || fs.busy) return;
    flowOff();
    const seq = fs.requestSeq = (fs.requestSeq || 0) + 1;
    fs.busy = true; fs.error = null;
    fs.applianceChoice = null;
    if (usesFurnitureReview(fs)) fs.plans = null;
    render();
    const req = planRequest(fs);
    const reviewKitchenCheck = () => kitchenCheckRequest(fs, photoSkus(fs), usesFurnitureReview(fs)
      ? flowH.existingList().target.filter(item => ['refrigerator', 'kimchi_refrigerator', 'freezer', 'dishwasher', 'cooktop'].includes(ctx.category(item.sku)))
      : []);
    const kitchenCheck = reviewKitchenCheck();
    let first = null;
    if (kitchenCheck) fs.kitchenCheckStarted = true;
    try {
      const body = kitchenCheck ? { ...req, kitchen_check: kitchenCheck } : req;
      const r = await requestPlans(ctx.api, ctx.pid, body, { product: sku => ({ ...flowH.product(sku), category: ctx.category(sku) }) });
      if (closed || st.flow !== fs || fs.requestSeq !== seq || !samePlanRequest(fs, req)
          || JSON.stringify(reviewKitchenCheck()) !== JSON.stringify(kitchenCheck)) return;
      if (kitchenCheck) {
        fs.kitchenCheckAnswers = r.kitchen_check.answers || {};
        fs.kitchenCheckPrompt = r.kitchen_check.missing;
        if (fs.kitchenCheckPrompt.length) {
          fs.plans = null;
          st.hdTab = 'preview';
          return;
        }
      }
      fs.plans = r; fs.moreOpen = false;
      if((guidedKitchen(fs)||fs.photoDesign)&&fs.guide_auto_create){
        fs.guide_auto_create=false;
        first=r.candidates.find(c=>c.can_preview!==false&&c.assessment?.installation?.status!=='blocked')?.id||null;
      }
      fs.area = { auto: r.walls_auto || r.walls_allowed || [], allowed: r.walls_allowed || [], items: r.items || [] };
      console.info("[배치안]", `전체 ${r.candidates.length}개 · 일부 ${r.partial.length}개 · 시도 ${r.tried}개`, r.excluded);
    } catch (e) {
      if (st.flow === fs && fs.requestSeq === seq) fs.error = [401, 403].includes(e.status)
        ? "집 정보를 볼 수 있는 로그인·공유 권한을 확인해 주세요" : `선택 조건을 확인해 주세요: ${e.message || e}`;
    }
    finally { if (fs.requestSeq === seq) fs.busy = false; render(); }
    if(first&&!closed&&st.flow===fs&&fs.requestSeq===seq&&(!usesFurnitureReview(fs)||st.hdTab==='preview')){
      await flowPreview(first);
      if(!closed&&st.flow===fs&&fs.previewId===first)mount.querySelector('.pfl-card.on')?.scrollIntoView?.({block:'nearest'});
    }
  };
  const flowPreview = async (id, acceptRemoval = false) => {
    const fs = st.flow, c = findPlan(fs, id);
    if (!c || fs.busy || c.can_preview === false || (!acceptRemoval && needsRemovalSelection(fs, c))) return;
    if (fs.previewId === id) return;
    const seq = ++fs.requestSeq, req = planRequest(fs);
    flowOff();
    const review = usesFurnitureReview(fs);
    if (review) { fs.reviewPreviewLoading = true; render(); }
    try {
      const r = await ctx.api(`/api/projects/${ctx.pid}/assembly/candidates/preview`, { method: "POST", body: JSON.stringify({ spec: candidateDesignSpec(fs,c), apps: c.apps }) });
      if (st.flow !== fs || fs.requestSeq !== seq || !samePlanRequest(fs, req) || (review && st.hdTab !== 'preview')) return;
      if (!r.ok) { flowOff(); invalidateFlow(fs); fs.error = (r.issues || [])[0]?.label || "조건이 바뀌었어요. 배치안을 다시 만들어 주세요"; render(); return; }
      fs.reviewPreviewLoading = false;
      fs.previewId = id; fs.finishPlanId = id; showPreview(r.scene_state);
      flowStatus(fs, id, c, r.scene_state.placements);
    } catch (e) { if(st.flow === fs && fs.requestSeq === seq){flowOff();invalidateFlow(fs);fs.error=e.message || "미리보기를 다시 확인해 주세요";render();} }
    finally {
      if (st.flow === fs && fs.requestSeq === seq && fs.reviewPreviewLoading) { fs.reviewPreviewLoading = false; render(); }
    }
  };
  // 고른 가전마다: 장면에 자리가 있는지(위치 계산) → 3D 모델을 실제로 그렸는지 (못 불러오면 치수 상자)
  const flowStatus = (fs, id, c, placements, previous = []) => {
    const epoch = previewEpoch, seq = fs.requestSeq;
    const missing = Object.fromEntries([...(fs.plans?.not_placed || []), ...(c.unplaced || [])].map((u) => [u.sku, u.why]));
    const models = Object.fromEntries(previous.filter(x=>["shown","box"].includes(x.state)).map(x=>[x.sku,x.state === "shown" ? "ok" : "fail"]));
    const skus = fs.plans?.appliance_choice
      ? [...c.spec.requested_skus, ...(c.unplaced || []).map(x => x.sku)] : planSkus(fs);
    const show = () => { if (currentPreview(epoch) && st.flow === fs && fs.requestSeq === seq && fs.previewId === id) { fs.status = productStatus(skus, placements, missing, models); render(); } };
    show();
    skus.filter((sku) => placements.some((p) => p.sku === sku && !p.cab))
      .forEach((sku) => ctx.modelShown?.(sku).then((m) => { models[sku] = m; show(); }));
  };
  // ---------- 주방 영역 (kitchenarea.js): 그리기·고치기 → 서버 저장(서버도 방 밖·너무 좁음 검사) → 배치안 다시 계산 ----------
  let zoneJob = null; // 지금 읽는 중인 영역 (하우니가 첫 말을 보내기 전에 기다린다)
  const zoneLoad = (fs) => {
    if (fs.zones !== undefined || fs.zoneLoading) return;
    zoneJob = readFlowZones(fs);
  };
  const readFlowZones = async (fs) => {
    fs.zoneLoading = true; fs.zoneError = null;
    // 못 읽었을 때 '영역 없음'으로 보면 새로 그린 영역을 또 만든다 (영역 두 개). 까닭을 보이고 다시 읽게 한다
    try { fs.zones = (await (ctx.readZones ? ctx.readZones() : ctx.api(`/api/projects/${ctx.pid}/zones`))).filter(z=>(fs.areaFirst||z.purpose === "kitchen") && z.polygon_m?.length >= 3); fs.zone ??= null; } catch (e) { fs.zoneError = e.message || "연결을 확인해 주세요"; }
    finally { fs.zoneLoading = false; }
    if (st.flow === fs) render();
  };
  const siteLoad = async fs => {
    if (fs.site !== undefined || fs.siteLoading) return;
    fs.siteLoading = true; fs.siteError = null;
    try {
      const r = await ctx.api(`/api/projects/${ctx.pid}/assembly/context`);
      if (st.flow !== fs) return;
      setSite(fs,r); fs.wallOptions = r.wall_options || fs.wallOptions;
    } catch(e) { fs.siteError = e.message || "연결을 확인해 주세요"; }
    finally { fs.siteLoading = false; if (st.flow === fs) render(); }
  };
  const referenceLoad = async fs => {
    if (fs.references !== undefined || fs.referencesLoading) return;
    fs.referencesLoading = true; fs.referenceError = null;
    try {
      const r = await ctx.api('/api/references');
      if (st.flow === fs) fs.references = Array.isArray(r.references) ? r.references : [];
    } catch(e) { if (st.flow === fs) fs.referenceError = e.message || '사진 목록을 읽지 못했어요'; }
    finally { fs.referencesLoading = false; if (st.flow === fs) render(); }
  };
  const siteSave = async fs => {
    if (!fs.siteDirty || fs.siteSaving) return;
    flowOff(); invalidateFlow(fs); fs.siteSaving = true; fs.siteError = null; render();
    const submitted = JSON.stringify(fs.site);
    try {
      const r = await ctx.api(`/api/projects/${ctx.pid}/assembly/context`, {method:"PATCH",body:submitted});
      if (st.flow !== fs || JSON.stringify(fs.site) !== submitted) return;
      setSite(fs,r); fs.siteDirty = false; fs.contextKey = null;
      document.dispatchEvent(new Event("lgb:changed"));
      ctx.toast("설비 정보를 저장했어요. 최신 조건으로 배치안을 다시 만들어 주세요");
    } catch(e) { fs.siteError = e.message || "설비 정보를 저장하지 못했어요"; }
    finally { fs.siteSaving = false; if (st.flow === fs) render(); }
  };
  const contextLoad = async fs => {
    if (fs.scope !== "kitchen" || !fs.zone?.zone_id || fs.contextLoading || fs.siteDirty || fs.siteLoading) return;
    const snapshot = planRequest(fs), key = JSON.stringify([snapshot.zone_id,fs.zone.polygon_m,fs.site]);
    if (fs.contextKey === key) return;
    fs.contextLoading = true; fs.contextKey = key;
    try {
      const r = await requestPlans(ctx.api, ctx.pid, {...snapshot,skus:[]});
      if (st.flow !== fs || !samePlanRequest(fs,snapshot)) { fs.contextKey = null; return; }
      fs.area = {auto:r.walls_auto || r.walls_allowed || [],allowed:r.walls_allowed || [],items:r.items || []};
      fs.wallOptions = r.wall_options || fs.wallOptions;
    } catch(e) { fs.contextError = e.message || "기존 가구 정보를 읽지 못했어요"; }
    finally { fs.contextLoading = false; if (st.flow === fs) render(); }
  };
  const wallRangeLoad = async fs => {
    if (fs.scope !== "wall" || !fs.wall_id || fs.wall_range_mm || fs.wallRangeLoading) return;
    const wid = fs.wall_id; fs.wallRangeLoading = true; fs.wallRangeError = null;
    try {
      let option = fs.wallOptions.find(w=>w.wall_id === wid);
      if (!option) {
        const r = await ctx.api(`/api/projects/${ctx.pid}/runs/preview`, {method:"POST",body:JSON.stringify({wall_id:wid,absolute:true,rows:{base:[],wall:[]}})});
        option = {wall_id:wid,length_mm:r.wall.length_mm,ranges_mm:r.usage?.base?.free || []};
      }
      if(st.flow !== fs || fs.wall_id !== wid || fs.scope !== "wall")return;
      fs.wallOptions = [...fs.wallOptions.filter(w=>w.wall_id !== wid),option];
      if(!Number.isFinite(option.length_mm) || option.length_mm <= 0)throw Error("벽 길이를 확인하지 못했어요");
      setWallRange(fs,[0,option.length_mm]);
    } catch(e) {fs.wallRangeError=e.message || "벽 구간을 읽지 못했어요";}
    finally {fs.wallRangeLoading=false;if(st.flow===fs)render();}
  };
  const zoneSave = async (fs) => {
    const ka = fs.ka;
    if (!ka || ka.saving) return;
    ka.saving = true; ka.error = null; render();
    const polygon_m = editPolygon(ka);
    try {
      const z = ka.zone_id
        ? await ctx.api(`/api/projects/${ctx.pid}/zones/${ka.zone_id}`, { method: "PATCH", body: JSON.stringify({ polygon_m }) })
        : await ctx.api(`/api/projects/${ctx.pid}/zones`, { method: "POST", body: JSON.stringify({ purpose: "kitchen", polygon_m, name: "주방" }) });
      if (st.flow !== fs) return;
      fs.zones = [...(fs.zones || []).filter(x=>x.zone_id !== z.zone_id),z];
      if (fs.ka !== ka || fs.scope !== "kitchen") { render(); return; } // 저장하는 동안 벽·범위를 바꿨으면 다시 계산하지 않는다
      flowOff(); setZone(fs,z); fs.contextKey = null;
      document.dispatchEvent(new Event("lgb:changed"));
      ctx.toast("주방 영역을 저장했어요. 이 영역으로 배치안을 다시 만들어요");
      render();
    } catch (e) {
      if (fs.ka === ka) { ka.saving = false; ka.error = e.message || "영역을 저장하지 못했어요"; render(); }
    }
  };
  const flowApply = async (id) => {
    const fs = st.flow, c = findPlan(fs, id);
    if (!c || c.can_apply === false || fs.busy || st.busy || fs.previewId !== id || needsRemovalSelection(fs, c)) return;
    const seq = fs.requestSeq, req = planRequest(fs);
    st.busy = true; st.writing = true; render();
    try {
      const r = await ctx.api(`/api/projects/${ctx.pid}/assembly/candidates/apply`, { method: "POST", body: JSON.stringify({ spec: candidateDesignSpec(fs,c), apps: c.apps }) });
      if (st.flow !== fs || fs.requestSeq !== seq || !samePlanRequest(fs,req)) { ctx.restore(); return; }
      if (r.ok === false) { flowOff(); invalidateFlow(fs); fs.error=(r.issues || [])[0]?.label || "조건이 바뀌었어요. 배치안을 다시 만들어 주세요"; return; }
      const photo = fs.photoDesign;
      ctx.saved(r); st.savedAny = true; st.selectionNeedsRecheck=false;
      if (photo) savePhotoSelection(fs, photo);
      fs.previewId = null; fs.plans = null;
      if (usesFurnitureReview(fs)) fs.clear = [];
      if (photo || usesFurnitureReview(fs)) hauni?.save?.(draftOf(fs));
      st.flowKeep = fs; st.flow = null; ctx.markWall?.(null);
      if (fs.hauni) { ctx.applied?.(); ctx.toast(`${c.layout_ko} 안을 적용했어요. 되돌리기 한 번이면 적용 전으로 돌아가요`); close(); return; } // 설계 초안은 남는다
      ctx.toast(`${c.layout_ko} 배치안을 적용했어요. 이제 장·가전을 하나씩 고칠 수 있어요`);
      if (fs.scope === "kitchen") { close(); return; }
      await loadWall(fs.wall_id);
    } catch (e) { flowOff(); invalidateFlow(fs); fs.error=e.message || "최신 조건으로 배치안을 다시 만들어 주세요"; ctx.toast(fs.error,true); }
    finally { st.busy = false; st.writing=false; if (!closed) render(); }
  };
  let pendingAreaHandoff = null;
  const chooseZone = id => {
    const fs=st.flow;if(!fs?.areaFirst||st.writing)return false;
    const zone=(fs.zones||kitchenZones()).find(z=>z.zone_id===id);if(!zone)return false;
    const next={...fs};
    const changed=selectDesignZone(next,zone);
    if(!changed&&!pickingDesignZone())return false;
    if(changed){flowOff();st.flow=next;ctx.markWall?.(null);}
    if(changed)next.appliancePickerOpen=false;
    if(fs.hauni){
      st.hdZone=zone.zone_id;
      st.hdTab=zone.purpose==='kitchen'?'apps':'wish';
      ctx.showDesignPanel?.();
    }
    st.flow.zonePickError=null;
    if (pendingAreaHandoff) {
      const { patch, shared } = pendingAreaHandoff;
      pendingAreaHandoff = null;
      return !!resumeDesignHandoff({ zone_id: id, stage: 'area', patch }, shared);
    }
    render();return true;
  };
  const focusAppliances = () => {
    const fs=st.flow,zone=fs?.zone?.zone_id,epoch=fs?.regionEpoch;
    const focus=()=>{
      if(st.flow!==fs||closed||fs?.zone?.zone_id!==zone||fs?.regionEpoch!==epoch)return;
      revealPane(mount.querySelector('[data-panel-section="appliances"]'));
      const target=mount.querySelector('[data-hd-top]')||mount.querySelector('[data-hd-product]')||mount.querySelector('[data-panel-section="appliances"]');
      target?.scrollIntoView?.({block:'start'});
    };
    if(globalThis.requestAnimationFrame)requestAnimationFrame(focus);else focus();
  };
  const openAppliances = (mode='recommend', category=null, { continueSurvey = false } = {}) => {
    const fs=st.flow;
    if(!fs?.hauni||closed||st.writing||!locationReady(fs)||!['recommend','manual'].includes(mode))return false;
    if(fs.guideOwnedBusy)return false;
    fs.appliancePickerOpen=!continueSurvey;
    flowOff();if(mode==='manual'){fs.catalogComparison=null;fs.guide_survey=false;}
    chooseApplianceMode(fs,mode);fs.detail=null;st.folded=false;st.hdZone=fs.zone?.zone_id || null;st.hdTab='apps';touch(fs,'pickMode');touch(fs,'no_appliances');
    fs.recommendationFocus = category;
    if (category) {
      fs.catalogComparison = null;
      fs.cat = category;
      fs.recommendations = [];
      fs.recommendation_groups = null;
      fs.recommendationsLoading = true;
      fs.recommendation_key = null;
    }
    if(mode==='recommend'&&fs.recommendationError)fs.recommendation_key=null;
    render();focusAppliances();return true;
  };
  const prepareAppliances = async mode => {
    const fs=st.flow;
    if(!guidedKitchen(fs||{})||closed||st.writing||fs.busy||fs.guideOwnedBusy)return false;
    if(!['keep','buy','recommend','manual','none','reset'].includes(mode))return false;
    if(mode==='buy'&&fs.pickMode==='keep'&&!hasKeptAppliances(fs,flowH.registeredOwned()))return false;
    if (mode==='buy' && !fs.pickMode) {
      flowOff();
      st.writing=true;
      render();
      try {
        const result=await ctx.api(`/api/projects/${ctx.pid}/objects/scanned-appliances/clear`,{method:'POST'});
        if (result.scene_state && (result.removed || result.version!==ctx.version?.())) ctx.saved(result);
        if (result.removed) {
          ctx.applied?.();
          ctx.toast(`스캔 가전 ${result.removed}개를 치웠어요. 되돌릴 수 있어요.`);
        }
      } catch (error) {
        ctx.toast(error.message || '스캔 가전을 치우지 못했어요. 다시 시도해 주세요.',true);
        return false;
      } finally {
        st.writing=false;
        if(!closed)render();
      }
      if(closed||st.flow!==fs)return false;
    }
    flowOff();
    invalidateFlow(fs);
    fs.appliancePickerOpen=false;
    fs.guide_survey=mode==='recommend';
    fs.asked=null;
    if(mode==='recommend'||mode==='manual'){
      if(mode==='manual'&&(!fs.pickMode||fs.pickMode==='buy'))fs.cat='';
      const opened=openAppliances(mode,null,{continueSurvey:mode==='recommend'});
      if(opened&&mode==='recommend'&&surveyStep(designSummary(fs,[],flowH.peopleCount())))ctx.showDesignChat?.();
      else if(opened)ctx.showDesignPanel?.();
      return opened;
    }
    const previousMode=fs.pickMode;
    fs.pickMode=mode==='reset'?null:mode;
    fs.no_appliances=mode==='none';
    if(mode==='keep'){
      if(fs.keepExisting!==true&&!Object.keys(fs.existing||{}).length)
        for (const item of flowH.existingList().target) setExisting(fs, item, true);
      fs.keepExisting=true;
    }else if(mode==='buy'&&!previousMode){
      fs.keepExisting=false;
      fs.existing={};
    }
    touch(fs,'pickMode');touch(fs,'no_appliances');touch(fs,'existing');
    st.hdTab='apps';
    render();
    ctx.showDesignPanel?.();
    return true;
  };
  const completeAppliances = () => {
    const fs=st.flow;
    if(!fs||!usesFurnitureReview(fs)||fs.busy||st.writing||fs.guideOwnedBusy)return;
    if(!planReady(fs)){
      if(fs.pickMode==='keep'&&flowH.registeredOwned().length){
        fs.pickMode='none';
        fs.no_appliances=true;
        touch(fs,'pickMode');touch(fs,'no_appliances');
        showDesignFinishes();
      }
      return;
    }
    flowOff();
    st.hdTab='wish';
    fs.asked = null;
    fs.furniture_review_step = null;
    if (!fs.furniture_review_started) {
      fs.furniture_review_started = true;
      touch(fs,'furniture_review_started');
    }
    render();
    ctx.showDesignPanel?.();
    ctx.showDesign3D?.();
  };
  const startFurniturePreview = () => {
    const fs = st.flow;
    if (!fs || fs.kitchen_finish_only || !usesFurnitureReview(fs) || !planReady(fs) || fs.busy || st.writing) return;
    const step = furnitureReviewStep(fs);
    if (step === "furniture" || step === "construction") {
      showReviewSection(step === "construction" ? "wishes" : "furniture-review");
      return;
    }
    st.hdTab = 'preview';
    fs.guide_auto_create = true;
    updateFurnitureReviewScene();
    void flowRun();
  };
  const finishFurnitureReview = () => {
    if (!furnitureReviewActive() || !planReady(st.flow)) return false;
    st.flow.furniture_review_step = "construction";
    touch(st.flow, "construction");
    showReviewSection("wishes");
    return true;
  };
  const showReviewSection = (section, showPanel = true) => {
    if(!st.flow?.hauni||closed)return;
    st.hdTab='wish';
    render();
    if (showPanel) ctx.showDesignPanel?.();
    mount.querySelector(`[data-panel-section="${section}"]`)?.scrollIntoView?.({block:'start'});
  };
  const showDesignFinishes = (showPanel = true) => showReviewSection("design-style", showPanel);
  const showAreaSelection = () => {
    if (!st.flow?.hauni || !st.flow.areaFirst || st.writing) return;
    st.hdTab = 'space';
    ctx.showDesign3D?.();
    ctx.showDesignPanel?.();
    render();
  };
  const resumeDesignHandoff = ({ zone_id, stage, patch = {}, select_new_area = false }, shared) => {
    if (!st.flow?.hauni || closed || st.writing) return false;
    if (zone_id && st.flow.zone?.zone_id !== zone_id && !chooseZone(zone_id)) return false;
    const fs = st.flow;
    if (!fs.zone || (select_new_area && !zone_id && stage === 'area')) {
      pendingAreaHandoff = Object.keys(patch).length ? { patch, shared } : null;
      showAreaSelection();
      return 'area';
    }
    const fromShared = zone_id && shared?.zone_id === fs.zone.zone_id && guidedKitchen(fs) && shared.skus.every(flowH.product)
      && !fs.no_appliances && fs.pickMode !== 'keep' && !Object.keys(fs.existing || {}).length
      && (!fs.skus.length || JSON.stringify([...fs.skus].sort()) === JSON.stringify([...shared.skus].sort()));
    if (fromShared && !fs.skus.length) {
      for (const sku of shared.skus) addSku(fs, sku);
      if (fs.skus.length) { fs.pickMode ||= 'manual'; touch(fs, 'skus'); touch(fs, 'pickMode'); }
    }
    applyPatch(fs, { construction: patch.construction, priority: patch.priority, finish: patch.finish }, fs.draftRev, flowH);
    const ready = planReady(fs);
    const registered = fs.pickMode === 'keep' ? flowH.registeredOwned() : [];
    const kept = fs.keepExisting && (registered.length || flowH.existingList().target.some(item => fs.existing?.[item.id]));
    if (guidedKitchen(fs) && kept && registered.length && !ready && !fs.needs_wall && !fs.no_appliances) {
      completeAppliances();
      return 'finish';
    }
    const confirmed = fs.furniture_review_started || kept || (fromShared && fs.skus.length === shared.skus.length);
    const next = safeHandoffStage(fs, stage, ready, confirmed);
    st.hdZone = fs.zone.zone_id;
    if (next === 'wall') startBaseWallPick();
    else if (next === 'appliances') { st.hdTab = 'apps'; render(); ctx.showDesignPanel?.(); }
    else if (next === 'furniture' && guidedKitchen(fs) && !fs.furniture_review_started) completeAppliances();
    else if (next === 'furniture') showReviewSection(guidedKitchen(fs) ? 'furniture-review' : 'interests');
    else if (next === 'construction') showReviewSection('wishes');
    else if (next === 'preview') startFurniturePreview();
    else if (guidedKitchen(fs)) showDesignFinishes();
    else showReviewSection('area-finishes');
    return next;
  };
  const kitchenStyleActive = () => Boolean(st.flow && guidedKitchen(st.flow)
    && (furnitureReviewStep(st.flow) === 'finish' || st.flow.pickMode === 'none' || st.flow.no_appliances)
    && (st.hdTab === 'wish' || st.hdTab === 'preview'));
  const requestKitchenStyle=async(prompt,image=null,isCurrent=()=>true)=>{
    const fs=st.flow;
    if(!kitchenStyleActive()||fs.busy||fs.areaBusy||st.writing){
      return {status:'retry',message:'현재 미리보기를 마친 뒤 다시 요청해 주세요.'};
    }
    const zoneId=fs.zone.zone_id,region=designRegionToken(fs),rev=fs.draftRev,seq=fs.requestSeq,version=ctx.version?.();
    const referenceImage=image||fs.aiKitchenStyle?.image;
    const r=await ctx.api(`/api/projects/${ctx.pid}/assembly/ai-style`,{
      method:'POST',body:JSON.stringify({zone_id:zoneId,prompt,generate_design:true,...(referenceImage?{image:referenceImage}:{})}),
    });
    if(closed||st.flow!==fs||!kitchenStyleActive()||st.writing||!isCurrent()
       ||designRegionToken(fs)!==region||fs.draftRev!==rev||fs.requestSeq!==seq||ctx.version?.()!==version){
      return {status:'stale',message:'설계 조건이 바뀌었어요. 현재 마감에서 다시 요청해 주세요.'};
    }
    const generated=r?.generated_design&&typeof r.generated_design.label==='string'&&r.generated_design.groups&&r.generated_design.composition?r.generated_design:null;
    if((!generated&&(typeof r?.profile_id!=='string'||!r.profile_id))||(r.status&&r.status!=='ready')||(r.zone_id&&r.zone_id!==zoneId)){
      return {status:'retry',message:r?.message||'마감 조합을 고르지 못했어요. 다르게 설명하거나 직접 골라 주세요.'};
    }
    const finishOnly=r.design_intent==='finish_only';
    if(finishOnly&&fs.previewId){
      return {status:'needs_layout_apply',message:'지금 보고 있는 배치안에 마감만 바꾸려면 먼저 3D 미리보기에서 이 안을 적용해 주세요.'};
    }
    flowOff();
    invalidateFlow(fs);
    fs.photoDesign=null;
    const words=Array.isArray(r.words)?r.words.filter(word=>typeof word==='string'&&word.trim()).slice(0,8):[];
    if(words.length)changeDesignFinish(fs,words);
    fs.generated_design=generated;
    fs.design_profile_id=generated?null:r.profile_id;
    fs.design_profile_label=r.label||'하우니가 고른 마감';
    fs.kitchen_finish_only=finishOnly;
    const materialKeys=['base_front_id','base_top_id','island_front_id','island_top_id','photo_finish_samples'];
    fs.kitchen_photo_finishes=finishOnly?Object.fromEntries(materialKeys
      .filter(key=>r.reference_analysis?.[key]).map(key=>[key,r.reference_analysis[key]])):null;
    fs.aiKitchenStyle={
      ...(prompt?{prompt}:{}),
      ...(referenceImage?{image:referenceImage}:{}),
      ...(r.reference_analysis?{reference_analysis:r.reference_analysis}:{}),
    };
    touch(fs,'finish');
    touch(fs,'design_profile_id');
    touch(fs,'generated_design');
    if(finishOnly){
      const label=fs.design_profile_label;
      const result=await previewArea('finishes');
      if(!result)return {status:'stale',message:'설계 조건이 바뀌었어요. 현재 마감에서 다시 요청해 주세요.'};
      if(result.ok)ctx.showDesign3D?.();
      return {status:'ready',label,generated:!!generated,rationale:generated?.rationale,design_intent:'finish_only',preview:result.ok,message:result.message};
    }
    if(referenceImage&&usesFurnitureReview(fs)&&planReady(fs)){
      startFurniturePreview();
      return {status:'ready',label:fs.design_profile_label,generated:!!generated,rationale:generated?.rationale,preview:true};
    }
    showDesignFinishes();
    return {status:'ready',label:fs.design_profile_label,generated:!!generated,rationale:generated?.rationale};
  };
  const chooseReviewConstruction = (key, showPanel = true) => {
    const fs = st.flow;
    const step = fs && furnitureReviewStep(fs);
    if (closed || st.writing || (step !== "construction" && step !== "finish")
        || !CONSTRUCTION.some(([value]) => value === key)) return false;
    flowOff();
    applyPatch(fs, { construction: key }, touch(fs, "construction"));
    showDesignFinishes(showPanel);
    return true;
  };
  const registerExistingAppliance = async form => {
    const fs=st.flow;
    if(!guidedKitchen(fs||{})||fs.pickMode!=='keep'||fs.guideOwnedBusy||st.writing||st.peopleSaving||closed)return;
    const token=designRegionToken(fs);
    try{
      const body=ownedSubmission({...Object.fromEntries(new FormData(form)),zone_id:fs.zone.zone_id});
      fs.guideOwnedError=null;fs.guideOwnedBusy=true;st.writing=true;
      form.querySelector('[type="submit"]').disabled=true;
      const home=await ctx.api(`/api/projects/${ctx.pid}/owned`,{method:'POST',body:JSON.stringify(body)});
      ctx.homeChanged?.(home);
      if(st.flow===fs&&designRegionToken(fs)===token){fs.guideOwnedForm=null;invalidateFlow(fs);}
    }catch(e){if(st.flow===fs)fs.guideOwnedError=e.message;}
    finally{fs.guideOwnedBusy=false;st.writing=false;if(st.flow===fs&&!closed)render();}
  };
  const answerKitchenCheck = (key, action) => {
    const fs = st.flow;
    if (!fs || fs.busy || closed) return;
    const item = kitchenQuestions(fs).find(q => q.key === key);
    if (!item) return;
    if (action === 'recommend') {
      if (openAppliances('recommend', item.category)) ctx.showDesignPanel?.();
      return;
    }
    if (!acceptKitchenAnswer(fs, key, action)) return;
    render(); // Persist the answer even if the following plan request fails.
    if (!kitchenQuestions(fs).length) flowRun();
  };
  const savePhotoSelection = (fs, photo) => {
    const changes = photo.objectChanges;
    if (changes?.remove_skus?.length) {
      fs.skus = photoSkus(fs, changes);
      touch(fs, 'skus');
    }
    if (changes?.remove_ids?.length) {
      const removed = new Set(changes.remove_ids);
      fs.existing = Object.fromEntries(Object.entries(fs.existing || {}).filter(([id]) => !removed.has(id)));
      fs.clear = (fs.clear || []).filter(id => !removed.has(id));
      touch(fs, 'existing');
      touch(fs, 'clear');
    }
    fs.photoDesign = null;
  };
  const areaRequest=(fs, photo, changesToken)=>{
    const action=fs.areaAction||'finishes', styling=(guidedKitchen(fs)||photo)&&action==='finishes';
    const profileId=styling&&!photo&&fs.designProfilesScopeStatus!=='check'?fs.design_profile_id:null;
    if (action === 'cabinet_finishes') return {zone_id:fs.zone?.zone_id, action, photo_materials:photo?.materialPreferences,
      ...(fs.preserve_finishes?.length ? {preserve_finishes:fs.preserve_finishes} : {})};
    return {zone_id:fs.zone?.zone_id,action,
      ...(!styling&&fs.reference_id?{reference_id:fs.reference_id}:{}),
      ...(fs.generated_design&&styling&&!photo?{generated_design:fs.generated_design}:profileId?{design_profile_id:profileId}:{}),
      ...((profileId||fs.generated_design)&&fs.kitchen_finish_only?fs.kitchen_photo_finishes:{}),
      ...(styling&&fs.preserve_finishes?.length?{preserve_finishes:fs.preserve_finishes}:{}),
      ...(photo?{photo_materials:photo.materialPreferences,photo_floor_kind:photo.detailPreferences?.floor_kind}:{}),
      ...(changesToken ? { photo_changes_token: changesToken } : {}),
      ...(Object.keys(fs.selected_finishes||{}).length?{finishes:fs.selected_finishes}:{})};
  };
  const previewArea=async (action, photo, changesToken)=>{
    const fs=st.flow;if(!fs?.areaFirst||!fs.zone||st.writing)return;
    flowOff();
    if (!photo) fs.photoDesign = null;
    fs.areaAction=action;fs.areaError=null;fs.areaBusy=true;
    if(guidedKitchen(fs))st.hdTab='preview';
    const token=designRegionToken(fs),seq=++fs.requestSeq,version=ctx.version?.(),req=areaRequest(fs,photo,changesToken);render();
    const current=()=>st.flow===fs&&!closed&&fs.requestSeq===seq&&designRegionToken(fs)===token&&ctx.version?.()===version;
    try{
      const r=await ctx.api(`/api/projects/${ctx.pid}/design/area/preview`,{method:'POST',body:JSON.stringify(req)});
      if(!current())return;
      if(!r.ok){
        fs.areaError=(r.issues||[]).map(x=>x.label).join(' · ')||(action==='finishes'?'이 영역에 마감을 적용할 수 없어요':'이 영역에 배치할 수 없어요');
        return {ok:false,message:fs.areaError};
      }
      fs.areaPreview=r;fs.areaRequest=req;showPreview(r.scene_state);
      return {ok:true};
    }catch(e){
      if(!current())return;
      fs.areaError=e.message||'미리보기를 확인해 주세요';
      return {ok:false,message:fs.areaError};
    }
    finally{if(st.flow===fs&&fs.requestSeq===seq){fs.areaBusy=false;render();}}
  };
  const previewPhoto = response => {
    const fs = st.flow;
    if (!fs?.areaFirst || fs.zone?.zone_id !== response.zone_id || st.writing) return false;
    const objectChanges = response.object_changes;
    const changesToken = response.photo_changes_token;
    if ((objectChanges?.remove_ids?.length || objectChanges?.remove_skus?.length) && !changesToken) return false;
    const cabinetOnly = response.area_action === 'cabinet_finishes';
    const finish = response.mode === 'finish' && !changesToken && !cabinetOnly;
    const active = finish && fs.previewId ? findPlan(fs, fs.previewId) : null;
    const exactCandidate = active?.spec?.zone_id === fs.zone?.zone_id ? active : null;
    const usePlans = !cabinetOnly && response.preview === 'plans' && fs.scope === 'kitchen' && !fs.no_appliances
      && (planSkus(fs, objectChanges).length || Object.keys(fs.existing || {}).length);
    const photo = { mode: response.mode, reference: response.reference, preview: usePlans || exactCandidate ? 'plans' : 'finishes',
      objectChanges, changesToken, keepIds: response.keep_ids || [] };
    if (!exactCandidate && usePlans && (objectChanges?.remove_ids?.length || !planReady({ ...fs, photoDesign: photo }))) return false;
    const previousPlans = fs.plans;
    flowOff();
    invalidateFlow(fs);
    fs.photoDesign = photo;
    fs.kitchenCheckPrompt = null;
    st.hdTab = 'preview';
    if (exactCandidate) {
      const spec = { ...exactCandidate.spec, photo_materials: response.reference.materialPreferences,
        photo_floor_kind: response.reference.detailPreferences?.floor_kind, area_finishes: { ...fs.selected_finishes } };
      delete spec.design_profile_id;
      fs.plans = { ...previousPlans, candidates:[{ ...exactCandidate, spec }], top_count:1,
        clear_plans:[], partial:[], work_plans:[], dining_alternatives:[], rejected:[], adjustments:[] };
      void flowPreview(exactCandidate.id, true);
    } else if (usePlans) {
      fs.guide_auto_create = true;
      void flowRun();
    } else {
      void previewArea(cabinetOnly ? 'cabinet_finishes' : 'finishes', response.reference, changesToken);
    }
    return photo.preview;
  };
  const previewStyle=async(recheck=true)=>{
    const fs=st.flow;
    if(!fs||fs.areaBusy||fs.busy||st.writing)return;
    if(fs.kitchen_finish_only)return previewArea('finishes');
    if(fs.furniture_review_step==='finish'&&usesFurnitureReview(fs)){
      startFurniturePreview();
      return;
    }
    if(fs.generated_design&&guidedKitchen(fs)&&fs.pickMode==='none'&&!fs.kitchen_finish_only&&planReady(fs)){
      st.hdTab='preview';fs.guide_auto_create=true;return flowRun();
    }
    if(fs.design_profile_id&&fs.designProfilesScopeStatus==='check'){
      const options=(fs.plans?.candidates||[]).filter(c=>c.can_preview!==false&&c.assessment?.installation?.status!=='blocked');
      const candidate=options.find(c=>c.id===fs.finishPlanId)||options[0];
      if(!candidate&&recheck){
        // 프로필을 받은 뒤에 장을 놓았을 수 있다: 장이 있는지 서버에 다시 묻고 판단한다
        fs.designProfilesKey=null;await loadDesignProfiles();
        if(st.flow!==fs||closed)return;
        if(fs.designProfilesScopeStatus!=='check')return previewStyle(false);
      }
      if(!candidate){
        fs.designProfileNote='장 마감까지 함께 보려면 먼저 배치안을 만들거나 영역에 장을 놓아 주세요.';
        if(Object.keys(fs.selected_finishes||{}).length)void previewArea('finishes'); // 고른 벽지·바닥은 장이 없어도 보여 준다
        else render();
        return;
      }
      st.hdTab='preview';render();
      void flowPreview(candidate.id);
      return;
    }
    void previewArea('finishes');
  };
  const applyArea=async()=>{
    const fs=st.flow,p=fs?.areaPreview;if(!p||p.can_apply===false||fs.areaBusy||st.writing)return;
    const request = fs.areaRequest, token = designRegionToken(fs);
    const photo = fs.photoDesign?.preview === 'finishes' && fs.photoDesign.changesToken === request.photo_changes_token ? fs.photoDesign : null;
    fs.areaBusy=true;st.writing=true;render();
    try{
      const r=await ctx.api(`/api/projects/${ctx.pid}/design/area/apply`,{method:'POST',body:JSON.stringify({...request,expected_fingerprint:p.fingerprint})});
      if(st.flow!==fs||closed||designRegionToken(fs)!==token)return;
      if(!r.ok){flowOff();fs.areaError=(r.issues||[]).map(x=>x.label).join(' · ')||'조건이 바뀌었어요. 다시 미리 봐 주세요';return;}
      fs.areaPreview=null;ctx.saved(r);st.savedAny=true;
      if(photo)savePhotoSelection(fs,photo);
      ctx.applied?.();
      if(request.action==='cabinet_finishes')close('사진 마감을 적용했어요');
      else {
        ctx.toast('선택 영역의 설계를 적용했어요. 되돌리기로 복원할 수 있어요');
        if(guidedKitchen(fs)&&request.action==='finishes')st.hdTab='wish';
        else close();
      }
    }catch(e){flowOff();fs.areaError=e.message||'최신 조건으로 다시 미리 봐 주세요';}
    finally{st.writing=false;fs.areaBusy=false;if(!closed)render();}
  };
  // 배치안과 색·마감 프로필은 별도 목록이다. 추천 응답만으로 선택하거나 저장하지 않는다.
  const designProfilesHtml=fs=>{
    const list=fs.designProfiles||[], selected=list.find(p=>p.profile_id===fs.design_profile_id);
    const history=ctx.assemblyHistory?.()||{};
    const notes=(fs.designProfilesNotes||[]).map(n=>`<p class="hint-sm">${esc(n)}</p>`).join('');
    const profiles=!fs.generated_design&&designProfileRequest(fs)?`<div data-hd-style-profiles><h5>추천 스타일</h5>${fs.designProfilesLoading?'<p role="status">마감 조합을 찾는 중…</p>':''}${fs.designProfilesError?'<p role="alert">추천을 불러오지 못했어요.</p><button class="ghost small" data-hd-profile-retry>다시 찾기</button>':''}${!fs.designProfilesLoading&&!fs.designProfilesError&&!list.length?'<p class="hint-sm">조건에 맞는 조합이 없어요. 다른 색이나 재질을 골라 보세요.</p>':''}${profileCardsHtml(list,fs.design_profile_id,ctx.finishes)}${notes}</div>`:'';
    const picked=fs.design_profile_id?`<div class="hd-style-selection"><b>${esc(fs.design_profile_label||'저장한 마감')}</b>${profilePartsHtml(selected,ctx.finishes,fs.preserve_finishes,fs.designProfileMembers)}<button type="button" class="ghost small" data-hd-profile-clear>장 마감 선택 해제</button></div>`:'';
    const generated=fs.generated_design?`<div class="hd-style-selection"><b>${esc(fs.generated_design.label)}</b><p>${esc(fs.generated_design.rationale)}</p><small>요청에 맞춘 새 조합 · 배치 미리보기에서 설치 조건을 확인해요.</small></div>`:"";
    return generated+profiles+picked+(history.undo?'<button type="button" class="ghost small" data-hd-profile-undo>적용 되돌리기</button>':'')+
      (history.redo?'<button type="button" class="ghost small" data-hd-profile-redo>다시 적용</button>':'')+
      (fs.designProfileError?`<p class="pfl-err" role="alert">${esc(fs.designProfileError)}</p>`:'')+
      (fs.designProfileNote?`<p role="status">${esc(fs.designProfileNote)}</p>`:'');
  };
  const loadDesignProfiles=async()=>{
    const fs=st.flow,req=fs&&designProfileRequest(fs),key=fs&&designProfileKey(fs);
    if(!req||closed||st.writing||fs.designProfilesKey===key)return;
    const seq=fs.designProfilesSeq=(fs.designProfilesSeq||0)+1;
    fs.designProfilesKey=key;fs.designProfilesLoading=true;fs.designProfilesError=null;fs.designProfiles=[];fs.designProfilesNotes=[];fs.designProfilesScopeStatus=null;fs.designProfileMembers=[];
    render();
    try{
      const r=await ctx.api(`/api/projects/${ctx.pid}/design-profiles`,{method:'POST',body:JSON.stringify(req)});
      if(closed||st.flow!==fs||designProfileKey(fs)!==key||fs.designProfilesKey!==key||fs.designProfilesSeq!==seq)return;
      if(r.zone_id!==req.zone_id)throw new Error('선택 영역이 바뀌었어요');
      fs.designProfiles=(r.profiles||[]).filter(p=>p?.profile_id&&p.ready_for_preview!==false);
      fs.designProfilesNotes=(r.notes||[]).map(n=>typeof n==='string'?n:n.label).filter(Boolean);
      fs.designProfilesScopeStatus=r.scope_status||null;
      fs.designProfileMembers=Array.isArray(r.visible_groups)?r.visible_groups:[];
    }catch(e){if(!closed&&st.flow===fs&&designProfileKey(fs)===key&&fs.designProfilesKey===key&&fs.designProfilesSeq===seq)fs.designProfilesError='마감 조합을 불러오지 못했어요. 다시 시도해 주세요';}
    finally{if(!closed&&st.flow===fs&&designProfileKey(fs)===key&&fs.designProfilesKey===key&&fs.designProfilesSeq===seq){fs.designProfilesLoading=false;render();}}
  };
  const selectDesignProfile=id=>{
    const fs=st.flow;if(!fs||st.writing||st.busy||closed)return;
    const p=(fs.designProfiles||[]).find(p=>p.profile_id===id&&p.ready_for_preview!==false);
    if(!p||fs.design_profile_id===id)return;
    flowOff();if(chooseDesignProfile(fs,id)){touch(fs,'design_profile_id');touch(fs,'finish');render();}
  };
  const travelDesignProfile=async redo=>{
    const fs=st.flow;if(!fs?.hauni||st.writing||st.busy||closed||!ctx.assemblyTravel)return;
    flowOff();fs.requestSeq=(fs.requestSeq||0)+1;fs.busy=false;st.writing=true;render();
    try{await ctx.assemblyTravel(redo);}
    catch(e){if(st.flow===fs&&!closed)fs.designProfileError=e.message||'적용 전 상태를 다시 확인해 주세요';}
    finally{st.writing=false;if(!closed)render();ctx.onHist?.();}
  };
  const closePeopleEditor = () => {
    const editor = mount.querySelector('[data-hd-people-editor]');
    if (!editor) return;
    const hadFocus = editor.contains(mount.ownerDocument.activeElement);
    editor.open = false;
    if (hadFocus) editor.querySelector('summary')?.focus({preventScroll:true});
  };
  const saveDesignPeople = async (form) => {
    const fs = st.flow;
    const input = form.querySelector('[data-hd-people-count]');
    const people = input.valueAsNumber;
    if (st.peopleSaving || !form.reportValidity() || !Number.isInteger(people) || people < 1 || people > 12) return;
    st.peopleSaving = true;
    const buttons = [...form.querySelectorAll('button')];
    input.readOnly = true;
    buttons.forEach(button => { button.disabled = true; });
    try {
      const home = await ctx.api(`/api/projects/${ctx.pid}/home/profile`, {method:'PUT', body:JSON.stringify({people_count:people})});
      ctx.homeChanged?.(home);
      if (st.flow === fs) closePeopleEditor();
      render();
    } catch (error) {
      if (!closed) ctx.toast?.(error.message || '가구원 수를 저장하지 못했어요', true);
    } finally {
      st.peopleSaving = false;
      input.readOnly = false;
      buttons.forEach(button => { button.disabled = false; });
    }
  };
  const startBaseWallPick = () => {
    if (!needsBaseWall(st.flow) || st.busy || st.writing) return;
    st.flow.pickingBaseWall = true;
    ctx.showDesignPanel?.();
    render();
  };
  const chooseBaseWall = (wallId) => {
    const fs = st.flow;
    if (!needsBaseWall(fs) || st.busy || st.writing) return;
    flowOff();
    invalidateFlow(fs);
    fs.walls = wallId ? [wallId] : null;
    fs.pickingBaseWall = false;
    fs.needs_wall = false;
    touch(fs,'walls');
    touch(fs,'needs_wall');
    ctx.markWall?.(wallId);
    render();
  };
  const flowWire = () => {
    const fs = st.flow;
    mount.querySelector("#reCancel")?.addEventListener("click",askClose); // 만드는 중에도 닫을 수 있게
    if (st.busy) return;
    mount.querySelector("#reFold")?.addEventListener("click",e=>{e.stopPropagation();st.folded=true;render();ctx.resized?.();});
    if ((fs.areaFirst||fs.scope === "kitchen") && !fs.zoneError) zoneLoad(fs);
    const review = usesFurnitureReview(fs);
    if (!review && (fs.scope==='kitchen'||fs.scope==='wall') && !fs.no_appliances && !fs.siteError) siteLoad(fs);
    if (fs.scope === "wall" && fs.wall_id && !fs.wallRangeError) wallRangeLoad(fs);
    if (!review && fs.scope === "kitchen" && fs.zone?.zone_id && !fs.no_appliances && !fs.contextError) contextLoad(fs);
    if (!guidedKitchen(fs) && locationReady(fs) && fs.scope!=='space' && !fs.referenceError) referenceLoad(fs);
    if(locationReady(fs)&&!fs.catalogComparison&&!fs.no_appliances&&(fs.scope!=='space'||fs.pickMode)
      &&(!guidedKitchen(fs)||fs.pickMode==='recommend'&&!surveyStep(designSummary(fs,[],flowH.peopleCount()))))loadRecommendations(fs,ctx.api,ctx.pid,{
      profile:ctx.homeProfile?.(),current:()=>st.flow===fs&&!closed&&fs.recommendation_key===recommendationKey(fs,ctx.homeProfile?.()),
      context:value=>{const preview=!!fs.previewId;if(applyHouseholdContext(fs,value)&&preview)ctx.restore();},
      changed:()=>{if(st.flow===fs)render();},
    });
    mount.querySelector('[data-pf-recommendations-retry]')?.addEventListener('click',()=>{fs.recommendation_key=null;render();});
    mount.querySelector(".pfl-style")?.addEventListener("toggle",e=>{fs.styleOpen=e.target.open;});
    wireReferenceGallery(mount,{
      // 고른 사진은 집 스타일이 된다 (하우니도 같은 것을 쓴다). 기본 구성은 스타일을 바꾸지 않는다
      select:id=>{if(id===fs.reference_id || !id && !fs.reference_id)return;flowOff();setReference(fs,id);fs.styleOpen=false;render();
        if(fs.areaFirst){fs.style_label=fs.references?.find(r=>r.id===id)?.label||null;render();return;}
        if(id)ctx.api(`/api/projects/${ctx.pid}/design/style`,{method:"PUT",body:JSON.stringify({reference_id:id})})
          .then(r=>{ctx.styleChanged?.(r.style);if(st.flow===fs&&fs.reference_id===id){fs.style_label=r.style?.label||fs.style_label;render();}})
          .catch(e=>ctx.toast?.(e.message||"스타일을 저장하지 못했어요",true));},
      imageFailed:id=>{if(!fs.referenceImageFailures.includes(id))fs.referenceImageFailures.push(id);},
      retry:()=>{fs.referenceError=null;referenceLoad(fs);},
    });
    mount.querySelector("[data-ka-retry]")?.addEventListener("click", () => { fs.zoneError = null; zoneLoad(fs); });
    mount.querySelectorAll('[data-hd-zone]').forEach(b=>b.addEventListener('click',()=>chooseZone(b.dataset.hdZone)));
    mount.querySelectorAll('[data-hd-prepare]').forEach(b=>b.addEventListener('click',()=>prepareAppliances(b.dataset.hdPrepare)));
    mount.querySelector('[data-hd-complete]')?.addEventListener('click',completeAppliances);
    mount.querySelector('[data-hd-start-preview]')?.addEventListener('click',startFurniturePreview);
    mount.querySelector('[data-hd-show-survey]')?.addEventListener('click',()=>ctx.showDesignChat?.());
    const peopleForm = mount.querySelector('[data-hd-people-form]');
    peopleForm?.addEventListener('submit', e => { e.preventDefault(); void saveDesignPeople(e.currentTarget); });
    peopleForm?.addEventListener('reset', closePeopleEditor);
    mount.querySelector('[data-hd-show-finishes]')?.addEventListener('click',showDesignFinishes);
    const ownedForm=mount.querySelector('[data-hd-owned-form]');
    ownedForm?.addEventListener('input',()=>{fs.guideOwnedForm=Object.fromEntries(new FormData(ownedForm));});
    ownedForm?.addEventListener('submit',e=>{e.preventDefault();void registerExistingAppliance(e.currentTarget);});
    mount.querySelector('[data-hd-mark-area]')?.addEventListener('click',()=>ctx.markAreas?.());
    mount.querySelector('[data-hd-wall-pick]')?.addEventListener('click',startBaseWallPick);
    mount.querySelector('[data-hd-wall-auto]')?.addEventListener('click',()=>chooseBaseWall(null));
    mount.querySelectorAll('[data-hd-interest]').forEach(b=>b.addEventListener('click',()=>{flowOff();invalidateFlow(fs);const id=b.dataset.hdInterest;fs.interests=(fs.interests||[]).includes(id)?fs.interests.filter(x=>x!==id):[...(fs.interests||[]),id];touch(fs,'interests');render();}));
    mount.querySelectorAll('[data-hd-browse]').forEach(b=>b.addEventListener('click',()=>ctx.browseArea?.(b.dataset.hdBrowse,fs.zone)));
    mount.querySelectorAll('[data-hd-area-finish]').forEach(b=>b.addEventListener('click',()=>{
      if(st.writing)return;
      flowOff();
      if(guidedKitchen(fs)){ fs.requestSeq++;fs.busy=false;fs.areaBusy=false;fs.areaError=null; }
      else invalidateFlow(fs);
      const finishes={...(fs.selected_finishes||{})}, kind=b.dataset.kind;
      if(b.dataset.hdAreaFinish)finishes[kind]={id:b.dataset.hdAreaFinish,tone:b.dataset.tone};
      else delete finishes[kind];
      fs.selected_finishes=finishes;
      touch(fs,'selected_finishes');render();
    }));
    mount.querySelector('[data-hd-style-preview]')?.addEventListener('click',previewStyle);
    mount.querySelectorAll('[data-hd-area-preview]').forEach(b=>b.addEventListener('click',()=>previewArea(b.dataset.hdAreaPreview)));
    mount.querySelector('[data-hd-area-apply]')?.addEventListener('click',applyArea);
    mount.querySelector('[data-hd-area-cancel]')?.addEventListener('click',()=>{
      flowOff();
      if(fs.photoDesign) { invalidateFlow(fs); fs.photoDesign=null; st.hdTab='wish'; }
      else if(guidedKitchen(fs)){fs.requestSeq++;fs.areaError=null;st.hdTab='wish';}
      else invalidateFlow(fs);
      render();
    });
    mount.querySelector("[data-ka-open]")?.addEventListener("click", () => {
      if (fs.busy) return;
      flowOff(); invalidateFlow(fs); fs.ka = openEdit(ctx.room, fs.zone ? [fs.zone] : [], null, fs.zone?.zone_id); render();
    });
    mount.querySelector("[data-ka-new]")?.addEventListener("click",()=>{if(fs.busy)return;flowOff();invalidateFlow(fs);fs.ka=openEdit(ctx.room,[],null);render();});
    mount.querySelectorAll("[data-pf-zone]").forEach(b=>b.addEventListener("click",()=>{const z=fs.zones?.find(z=>z.zone_id===b.dataset.pfZone);if(z){flowOff();setZone(fs,z);fs.contextKey=null;fs.contextError=null;render();}}));
    mount.querySelectorAll("[data-pf-range]").forEach(i=>i.addEventListener("change",()=>{const range=[...(fs.wall_range_mm || [0,0])];range[Number(i.dataset.pfRange)]=Number(i.value);flowOff();if(!setWallRange(fs,range)){invalidateFlow(fs);fs.wall_range_mm=null;fs.wallRangeError="시작보다 큰 끝 위치를 입력해 주세요";}render();}));
    mount.querySelector("[data-pf-range-retry]")?.addEventListener("click",()=>{fs.wallRangeError=null;wallRangeLoad(fs);});
    mount.querySelector("[data-pf-site-retry]")?.addEventListener("click",()=>{fs.siteError=null;siteLoad(fs);});
    mount.querySelector("[data-pf-site-save]")?.addEventListener("click",()=>siteSave(fs));
    mount.querySelector("[data-pf-context-retry]")?.addEventListener("click",()=>{fs.contextError=null;fs.contextKey=null;contextLoad(fs);});
    mount.querySelectorAll("[data-pf-site]").forEach(i=>i.addEventListener("change",()=>{flowOff();setSite(fs,siteAnswer(fs.site,i.dataset.pfSite,i.value));fs.siteDirty=true;render();}));
    mount.querySelectorAll("[data-pf-site-field]").forEach(i=>i.addEventListener("change",()=>{
      flowOff(); const key=i.dataset.pfSiteField; const value=key === "hood_height_mm" ? i.value.trim() === "" ? null : Number(i.value) : i.value;
      setSite(fs,{...fs.site,[key]:value,...(key === "hood_height_mm" ? {hood_height_origin:"reported"} : {})});fs.siteDirty=true;render();
    }));
    mount.querySelectorAll("[data-pf-island]").forEach(i=>i.addEventListener("change",()=>{flowOff();const funcs=fs.island_functions.filter(x=>x!==i.dataset.pfIsland);if(i.checked)funcs.push(i.dataset.pfIsland);setIsland(fs,funcs,fs.island_seating);render();}));
    mount.querySelector("[data-pf-seating]")?.addEventListener("change",e=>{flowOff();setIsland(fs,fs.island_functions,e.target.value);render();});
    mount.querySelectorAll('[data-pf-shape]').forEach(i=>i.addEventListener('change',()=>{flowOff();const shapes=planRequest(fs).island_shapes.filter(x=>x!==i.dataset.pfShape);if(i.checked)shapes.push(i.dataset.pfShape);setIslandShapes(fs,shapes);render();}));
    mount.querySelector('[data-pf-shapes-auto]')?.addEventListener('click',()=>{flowOff();setIslandShapes(fs,null);render();});
    mount.querySelectorAll('[data-pf-dining-mode]').forEach(b=>b.addEventListener('click',()=>{flowOff();fs.dining_mode_edited=true;setDining(fs,b.dataset.pfDiningMode,fs.dining_seats,false);render();}));
    mount.querySelector('[data-pf-dining-relax]')?.addEventListener('click',()=>{flowOff();fs.dining_mode_edited=true;setDining(fs,'none',fs.dining_seats,false);flowRun();});
    mount.querySelector('[data-pf-dining-seats]')?.addEventListener('input',()=>{fs.dining_seats_edited=true;fs.dining_seats_source='user';});
    mount.querySelector('[data-pf-dining-seats]')?.addEventListener('change',e=>{flowOff();setDining(fs,fs.dining_mode,e.target.value);e.target.value=String(fs.dining_seats);render();});
    mount.querySelector('[data-pf-display-tall]')?.addEventListener('change',e=>{flowOff();setFurniturePreferences(fs,{display_tall:e.target.checked?'prefer':'off'});render();});
    mount.querySelector('[data-pf-hood-style]')?.addEventListener('change',e=>{flowOff();setFurniturePreferences(fs,{hood_style:e.target.value});render();});
    const ka = mount.querySelector(".ka");
    if (ka && fs.ka) {
      wireEditor(ka, fs.ka, ctx.room, { changed: markArea });
      ka.querySelector("[data-ka-cancel]")?.addEventListener("click", () => { fs.ka = null; render(); });
      ka.querySelector("[data-ka-ok]")?.addEventListener("click", () => zoneSave(fs));
    }
    mount.querySelectorAll("[data-pf-existing]").forEach((b) => b.addEventListener("click", async () => {
      const p = flowH.placed().find((x) => x.id === b.dataset.pfExisting);
      if (!p || fs.busy) return;
      flowOff(); st.flowKeep = fs; st.flow = null; ctx.markWall?.(null);
      await loadWall(p.wall_id, p.id);
    }));
    mount.querySelectorAll("[data-pf-scope]").forEach((b) => b.addEventListener("click", () => { flowOff(); if (setScope(fs, b.dataset.pfScope)) render(); }));
    mount.querySelectorAll("[data-pf-cat]").forEach((b) => b.addEventListener("click", () => { fs.cat = b.dataset.pfCat; fs.manualLimit=30;const chooser=b.closest('[data-hd-categories]');if(chooser)chooser.open=false;if(fs.hauni)touch(fs,'needs');render(); }));
    mount.querySelector("#pfQ")?.addEventListener("input", (e) => {
      fs.q = e.target.value;fs.manualLimit=30;if(fs.hauni)touch(fs,'needs');
      const pos = e.target.selectionStart;
      render();
      const el = mount.querySelector("#pfQ"); el?.focus(); el?.setSelectionRange(pos, pos);
    });
    mount.querySelectorAll("[data-pf-add]").forEach((b) => b.addEventListener("click", (e) => { if(e.detail>1||b.disabled)return;b.disabled=true;flowOff(); if ((fs.hauni?addDesignSku:addSku)(fs, b.dataset.pfAdd)) { ctx.picked?.(fs.skus); render(); } }));
    mount.querySelectorAll("[data-pf-drop]").forEach((b) => b.addEventListener("click", () => { flowOff(); if (dropSku(fs, b.dataset.pfDrop)) { ctx.picked?.(fs.skus); render(); } }));
    mount.querySelectorAll("[data-pf-change-appliances]").forEach(b=>b.addEventListener("click",changeAppliances));
    mount.querySelector("[data-pf-run]")?.addEventListener("click", flowRun);
    wireKitchenCheck(mount, answerKitchenCheck);
    // 주방 전체: 쓸 벽·벽 앞 가구를 바꾸면 바로 다시 계산한다 (치우기는 적용할 때 숨기기로 저장)
    const recalculate = () => {
      if (!kitchenCheckRequest(fs) || fs.kitchenCheckStarted) flowRun();
      else render();
    };
    mount.querySelectorAll("[data-pf-wall-toggle]").forEach((b) => b.addEventListener("click", () => { flowOff(); if (toggleWall(fs, b.dataset.pfWallToggle)) recalculate(); }));
    mount.querySelectorAll("[data-pf-clear]").forEach((b) => b.addEventListener("click", () => { flowOff(); if (toggleClear(fs, b.dataset.pfClear)) recalculate(); }));
    mount.querySelectorAll("[data-pf-card]").forEach((el) => {
      el.addEventListener("click", (e) => { if (e.target.closest("button, summary, a")) return; flowPreview(el.dataset.pfCard); });
      el.addEventListener("keydown", (e) => { if ((e.key === "Enter" || e.key === " ") && e.target === el) { e.preventDefault(); flowPreview(el.dataset.pfCard); } });
    });
    mount.querySelectorAll("[data-pf-apply]").forEach((b) => b.addEventListener("click", () => flowApply(b.dataset.pfApply)));
    mount.querySelectorAll("[data-pf-appliance-choice]").forEach(b => b.addEventListener("click", () => {
      const choice = fs.plans?.appliance_choice, selected = b.dataset.pfApplianceChoice;
      if (!choice || fs.busy || fs.reviewPreviewLoading || st.busy) return;
      fs.applianceChoice = selected;
      const candidate = selected === "keep" ? choice.keep.candidate : choice.replacement?.candidate;
      if (candidate && candidate.id !== fs.previewId) flowPreview(candidate.id);
      else if (!candidate) { flowOff(); render(); }
    }));
    mount.querySelectorAll("[data-pf-review-clear]").forEach(b=>b.addEventListener("click",()=>flowPreview(b.dataset.pfReviewClear,true)));
    mount.querySelectorAll("[data-pf-select-furniture]").forEach(b=>b.addEventListener("click",()=>{
      if (st.writing || fs.busy) return;
      const candidate = findPlan(fs, b.dataset.pfSelectFurniture);
      if (!candidate || !needsRemovalSelection(fs, candidate)) return;
      if (fs.reviewPreviewLoading) { ++fs.requestSeq; fs.reviewPreviewLoading = false; }
      flowOff();
      fs.furniture_review_step = null;
      st.hdTab = "wish";
      ctx.showDesign3D?.();
      ctx.showDesignPanel?.();
      render();
    }));
    mount.querySelector("[data-pf-off]")?.addEventListener("click", () => {
      flowOff();
      if (fs.photoDesign?.objectChanges) invalidateFlow(fs);
      render();
    });
    mount.querySelector("[data-pf-more]")?.addEventListener("click", () => { fs.moreOpen = !fs.moreOpen; render(); });
    mount.querySelector("[data-pf-manual]")?.addEventListener("click", () => { flowOff(); st.flowKeep = fs; st.flow = null; ctx.markWall?.(null); render(); });
    if (fs.hauni) hauniWire(fs);
  };
  // 하우니와 설계하기: 왼쪽에서 고친 것은 touch로 적어 늦게 온 채팅 답이 덮지 않게 한다
  const restoreDetail=()=>{const fs=st.flow;if(!fs?.detail)return;const state=fs.detailReturn;fs.detail=null;fs.detailReturn=null;render();restorePanelState(mount,state);};
  const closeDetail=()=>{if(globalThis.history?.state?.hdProductDetail===ctx.pid)globalThis.history?.back?.();else restoreDetail();};
  const detailBack=()=>{if(globalThis.history?.state?.hdProductDetail!==ctx.pid)restoreDetail();};
  window.addEventListener?.('popstate',detailBack);
  const detailEscape=e=>{if(e.key==='Escape'&&st.flow?.detail){e.preventDefault();e.stopPropagation();closeDetail();}};
  mount.addEventListener?.('keydown',detailEscape);
  const hauniWire = (fs) => {
    const on = (sel, ev, fn) => mount.querySelectorAll(sel).forEach((el) => el.addEventListener(ev, (e) => fn(el, e)));
    on("[data-hd-detail]", "click", (el) => { if(!fs.detail){fs.detailReturn=capturePanelState(mount);globalThis.history?.pushState?.({...globalThis.history?.state,hdProductDetail:ctx.pid},"",globalThis.location?.href);} fs.detail = el.dataset.hdDetail;fs.viewed_skus=[...(fs.viewed_skus||[]).filter(s=>s!==fs.detail),fs.detail].slice(-80);render(); mount.querySelector(".hd-detail")?.scrollIntoView?.({ block: "nearest" });mount.querySelector("[data-hd-detail-close]")?.focus({preventScroll:true}); });
    on("[data-hd-detail-close]", "click", ()=>closeDetail());
    on("[data-hd-model-more]","click",()=>{fs.manualLimit=(fs.manualLimit||30)+30;render();});
    on("[data-hd-adopt]","click",()=>{if(adoptCatalogComparison(fs))render();});
    on("[data-hd-comparison-close]","click",()=>{fs.catalogComparison=null;render();});
    bindProductImages(mount);
    on("[data-hd-pick]", "click", (el,e) => {
      if(e.detail>1||el.disabled)return;
      el.disabled=true;flowOff();
      const existing = recommendedExisting(fs, flowH, el.dataset.hdPick);
      if (existing) {
        setExisting(fs, existing, true, "move");
        touch(fs, "existing");
        fs.detail = null;
        render();
      } else if (addDesignSku(fs, el.dataset.hdPick)) render();
    });
    on("[data-hd-pickmode]", "click", (el) => {if(['recommend','manual'].includes(el.dataset.hdPickmode)){openAppliances(el.dataset.hdPickmode);return;}flowOff();invalidateFlow(fs); fs.pickMode = el.dataset.hdPickmode;fs.no_appliances=['none','keep'].includes(fs.pickMode);touch(fs,'no_appliances');if(fs.no_appliances){fs.skus=[];touch(fs,'skus');}if(fs.pickMode==='keep'){for(const a of flowH.existingList().target)setExisting(fs,a,true,'keep');touch(fs,'existing');} touch(fs, "pickMode"); render(); });
    on('[data-hd-category]','click',el=>{fs.cat=el.dataset.hdCategory;touch(fs,'cat');render();mount.querySelector(`[data-hd-rec-category="${fs.cat}"]`)?.scrollIntoView?.({block:'nearest'});});
    const updateNeeds=change=>{fs.catalogComparison=null;fs.needs=cloneNeeds(fs.needs||{});change(fs.needs);fs.budget_krw=fs.needs.budget_krw??null;touch(fs,'needs');fs.recommendation_key=null;render();};
    on('[data-hd-needs-budget]','change',el=>updateNeeds(n=>{n.budget_krw=Number(el.value)>0?Number(el.value):null;}));
    on('[data-hd-needs-scope]','change',el=>updateNeeds(n=>{n.budget_scope=el.value;}));
    on('[data-hd-needs-sort]','change',el=>updateNeeds(n=>{n.sort=el.value||null;}));
    for(const [attr,key] of [['quantity','quantities'],['cap','caps'],['unit','unit_caps']])on(`[data-hd-needs-${attr}]`,'change',el=>updateNeeds(n=>{n[key]||={};const cat=el.getAttribute(`data-hd-needs-${attr}`),v=Number(el.value);if(v>0)n[key][cat]=Math.min(key==='quantities'?12:1000000000,v);else delete n[key][cat];}));
    on("[data-hd-existing]", "change", (el) => {
      const item = flowH.existingList().target.find(a => a.id === el.dataset.hdExisting);
      if (!item) return;
      flowOff(); touch(fs, "existing"); setExisting(fs, item, el.checked); render();
    });
    on("[data-hd-move]", "change", (el) => { flowOff(); touch(fs, "existing"); const e = fs.existing[el.dataset.hdMove]; if (e) setExisting(fs, { id: el.dataset.hdMove, sku: e.sku }, true, el.value); render(); });
    // 공사 범위·먼저 볼 것은 배치안 순서와 앞 3개를 바꾼다: 이미 만든 미리보기는 지우고 다시 만들게 한다
    const pick = (field, value) => { touch(fs, field); fs[field] = fs[field] === value ? null : value; fs.skipped = (fs.skipped || []).filter((k) => k !== field); if (fs.plans && ["construction", "priority"].includes(field)) { flowOff(); invalidateFlow(fs); } render(); };
    on("[data-hd-construction]", "click", (el) => {
      const key = el.dataset.hdConstruction;
      if (furnitureReviewStep(fs)) chooseReviewConstruction(key);
      else pick("construction", key);
    });
    on("[data-hd-priority]", "click", (el) => pick("priority", el.dataset.hdPriority));
    on("[data-hd-finish]", "click", (el) => { if(st.writing)return;flowOff();touch(fs, "finish"); const f = el.dataset.hdFinish, cur = fs.finish || []; changeDesignFinish(fs,cur.includes(f) ? cur.filter((x) => x !== f) : [...cur, f]); fs.skipped = (fs.skipped || []).filter((k) => k !== "finish"); render(); });
    on('[data-design-profile]','click',el=>selectDesignProfile(el.dataset.designProfile));
    on('[data-hd-profile-clear]','click',()=>{
      if(st.writing)return;
      flowOff();fs.requestSeq++;fs.areaBusy=false;fs.busy=false;fs.design_profile_id=null;fs.design_profile_label=null;fs.designProfileNote=null;fs.areaError=null;
      clearKitchenStyleSuggestion(fs);
      touch(fs,'design_profile_id');touch(fs,'finish');render();
    });
    on('[data-hd-profile-undo]','click',()=>travelDesignProfile(false));
    on('[data-hd-profile-redo]','click',()=>travelDesignProfile(true));
    on('[data-hd-profile-retry]','click',()=>{if(st.writing)return;fs.designProfilesKey=null;loadDesignProfiles();});
    on("[data-hd-later]", "click", (el) => { const k = el.dataset.hdLater, cur = fs.skipped || []; touch(fs, k); fs.skipped = cur.includes(k) ? cur.filter((x) => x !== k) : [...cur, k]; render(); });
    on("[data-hd-prev]", "click", () => {
      const previous=mergeApplianceSeeds(fs.skus,hauni?.previous?.()||[]);
      if(previous.length>12){ctx.toast("이전 선택을 함께 담으려면 전체 가전을 12대 이내로 조정해 주세요",true);return;}
      const missing=previous.slice(fs.skus.length);
      if(!missing.length)return;
      flowOff();touch(fs,"skus");for(const s of missing)addDesignSku(fs,s);render();
    });
    on("[data-hd-reset]", "click", async button => {
      if (st.writing || st.peopleSaving || ctx.hauniPending?.()) {
        ctx.toast?.("진행 중인 작업이 끝나면 다시 눌러 주세요");
        return;
      }
      const profile = ctx.homeProfile?.();
      if (profile?.people_count != null || (profile?.people && profile.people !== "unknown")) {
        st.writing = true;
        button.disabled = true;
        try {
          const home = await ctx.api(`/api/projects/${ctx.pid}/home/profile`, {
            method: "PUT", body: JSON.stringify({ people: "unknown", people_count: null }),
          });
          ctx.homeChanged?.(home);
        } catch (error) {
          if (!closed) ctx.toast?.(error.message || "가구원 수를 초기화하지 못했어요", true);
          return;
        } finally {
          st.writing = false;
          button.disabled = false;
        }
      }
      if (closed || st.flow !== fs) return;
      flowOff();
      applyPatch(fs, { reset: true }, fs.draftRev || 0, flowH);
      touch(fs, "reset");
      ctx.markWall?.(null);
      render();
      hauni?.reset?.();
    });
  };
  // 왼쪽에서 범위·영역·가전·카테고리를 바꾸면 그 항목을 touch로 적는다 (planflow의 기존 버튼들)
  if (hauni) mount.addEventListener("click", (e) => {
    const fs = st.flow; if (!fs?.hauni) return;
    const el = e.target.closest?.("[data-pf-scope],[data-pf-zone],[data-pf-add],[data-pf-drop],[data-pf-cat],[data-ka-ok]");
    if (!el) return;
    touch(fs, el.matches("[data-pf-add],[data-pf-drop]") ? "skus" : el.matches("[data-pf-cat]") ? "cat" : "scope");
  }, true);
  const leaveHtml = () => (st.leaving ? `<div class="re-leave" role="alertdialog" aria-label="저장하지 않은 변경"><span>저장하지 않은 변경이 있어요</span>
    <button class="primary small" id="reLeaveSave">저장하고 닫기</button><button class="ghost small" id="reLeaveDrop">저장하지 않고 닫기</button><button class="ghost small" id="reLeaveBack">계속 고치기</button></div>` : "");

  // ---------- 이 벽 자동 채우기 (빌트인 설계안, docs/builtin-layout/PLAN.md) ----------
  // 미리보기(저장 안 함) → 적용하면 그 벽 세트를 설계안대로 바꾼다. 가전은 고른 게 없으면 카탈로그 후보(추천 표시)
  const asmRun = () => (ctx.assembly?.()?.runs || []).find((r) => r.run_id === st.run_id && r.wall_id === st.wall_id) || null;
  const selectedPlans = () => {
    st.flow = st.flow || st.flowKeep || newSelectedFlow(); st.flowKeep = null;
    if (externalAppliances) replaceAppliances(st.flow,selectedSkus);
    if (!st.flow.scope && st.wall_id) {
      setScope(st.flow,"wall");setWall(st.flow,st.wall_id);
      if (st.rep?.wall.length_mm>0) setWallRange(st.flow,[0,st.rep.wall.length_mm]);
    }
  };
  const selectedApps = () => {
    const apps={fridges:[],dishwasher:null,cooktop:null};
    if (!selectedSkus.length) return null;
    for (const sku of selectedSkus) {
      const cat=ctx.category(sku);
      if (["refrigerator","kimchi_refrigerator","freezer"].includes(cat)) apps.fridges.push({sku});
      else if (cat==="dishwasher" && !apps.dishwasher) apps.dishwasher={sku};
      else if (cat==="cooktop" && !apps.cooktop) apps.cooktop={sku};
      else return null;
    }
    return apps;
  };
  const autoPreview = async (body) => {
    if (st.busy) return;
    if (st.dirty) { ctx.toast("저장하지 않은 변경이 있어요. 저장하거나 되돌린 뒤 자동 채우기를 해 주세요", true); return; }
    if (externalAppliances) {
      const apps=selectedApps();
      if (!apps) {ctx.toast("선택한 종류·수량을 자동 채우기로 모두 표현할 수 없어요. 모델을 빼지 않고 배치안에서 수량을 검토해 주세요",true);selectedPlans();render();return;}
      body={...body,apps};
    }
    const epoch=previewEpoch;
    st.busy = true; render();
    try {
      const r = await ctx.api(`/api/projects/${ctx.pid}/assembly/autofill/preview`, { method: "POST", body: JSON.stringify({ wall_id: st.wall_id, ...body }) });
      if (!currentPreview(epoch)) return;
      if (!r.ok) { ctx.toast((r.plan.issues[0] || {}).label || "이 벽은 자동으로 채울 수 없어요", true); return; }
      st.auto = { body: { ...body, tall_side: r.plan.tall_side, apps: r.apps }, res: r };
      st.swap = null; st.sel = null; st.adding = false;
      showPreview(r.scene_state);
    } catch (e) { if(currentPreview(epoch))ctx.toast(e.message, true); }
    finally { if(currentPreview(epoch)){st.busy = false; render();} }
  };
  const afterSave = async (r, msg) => {
    st.auto = null; st.swap = null; st.savedAny = true; st.selectionNeedsRecheck=false;
    ctx.saved(r);
    ctx.toast(msg);
    st.busy = false;
    await loadWall(st.wall_id);
  };
  const autoApply = async () => {
    if (!st.auto || st.busy) return;
    st.busy = true; st.writing=true; render();
    try {
      const r = await ctx.api(`/api/projects/${ctx.pid}/assembly/autofill`, { method: "POST", body: JSON.stringify({ wall_id: st.wall_id, ...st.auto.body }) });
      await afterSave(r, "이 벽을 빌트인 조합으로 채웠어요");
    } catch (e) { ctx.toast(e.message, true); }
    finally { st.busy = false; st.writing=false; render(); }
  };
  const autoCancel = () => { st.auto = null; st.swap = null; ctx.restore(); refresh(); render(); };
  const swapPreview = async (slot, sku) => {
    const ar = asmRun();
    if (!ar || st.busy) return;
    const epoch=previewEpoch;
    st.busy = true; render();
    try {
      const body = { run_id: ar.run_id, slot_id: slot, sku };
      const r = await ctx.api(`/api/projects/${ctx.pid}/assembly/swap/preview`, { method: "POST", body: JSON.stringify(body) });
      if (!currentPreview(epoch)) return;
      if (!r.ok) {
        ctx.toast(`${(r.plan.issues[0] || {}).label || "이 모델로는 지금 조합을 맞출 수 없어요"}${r.alternative ? " · 키큰장을 반대쪽에 두면 들어가요" : ""}. 지금 설계는 그대로 둬요`, true);
        return;
      }
      st.swap = { body, res: r };
      showPreview(r.scene_state);
    } catch (e) { if(currentPreview(epoch))ctx.toast(e.message, true); }
    finally { if(currentPreview(epoch)){st.busy = false; render();} }
  };
  const swapApply = async () => {
    if (!st.swap || st.busy) return;
    st.busy = true; st.writing=true; render();
    try {
      const r = await ctx.api(`/api/projects/${ctx.pid}/assembly/swap`, { method: "POST", body: JSON.stringify(st.swap.body) });
      await afterSave(r, "가전을 바꾸고 옆 장과 상판을 다시 맞췄어요");
    } catch (e) { ctx.toast(e.message, true); }
    finally { st.busy = false; st.writing=false; render(); }
  };
  const ROLE_KO = { tall: "키큰장", storage: "수납장", prep: "손질 작업대", sink: "싱크", dishwasher: "식기세척기", cooktop: "인덕션",
    upper: "상부장", hood: "후드장", filler: "틈막이판" };
  const SLOT_KO = { fridge: "냉장고", dishwasher: "식기세척기", cooktop_base: "인덕션" };
  const autoHtml = () => {
    const a = st.auto, p = a.res.plan, f = p.finishes, apps = a.res.apps || {};
    const app = (x, what) => (x?.sku ? `<li>${esc(what)}: <b>${esc(ctx.nameOf(x.sku))}</b> ${x.recommended ? `<span class="re-badge">추천 제품 · 바꿀 수 있어요</span>` : ""}</li>` : "");
    const base = p.modules.filter((m) => m.tier === "base").sort((x, y) => x.s0 - y.s0).map((m) => `${ROLE_KO[m.role] || m.role} ${n0(m.w)}`).join(" · ");
    const cut = f.countertops.flatMap((c) => c.cutouts).filter((c) => c.state !== "ok").length;
    const joints = f.countertops.reduce((s, c) => s + c.joints.length, 0);
    return `<div class="re-auto" role="region" aria-label="자동 채우기 미리보기"><h3>자동 채우기 미리보기 <small>아직 저장 안 됨</small></h3>
      <ul class="re-auto-list">${(apps.fridges || []).map((x) => app(x, "냉장고")).join("")}${app(apps.dishwasher, "식기세척기")}${app(apps.cooktop, "인덕션")}</ul>
      <p class="re-auto-row">하부 (mm): ${esc(base)}</p>
      <p class="re-auto-row">연속 상판 ${f.countertops.length}개${joints ? ` (이음부 ${joints}곳)` : ""} · 걸레받이 ${f.plinths.length}구간 · 틈막이판 ${f.fillers.length}개 · 채움률 ${Math.round((p.fill_rate?.base || 0) * 100)}%</p>
      <p class="re-auto-row">${p.ceiling.state === "ok" ? `천장 ${n0(p.ceiling.mm)} mm까지 마감` : "천장 높이를 확인하지 않아 가설계예요 (천장 마감은 확인한 뒤에)"}${cut ? ` · 상판 타공 ${cut}곳 확인 필요` : ""}</p>
      ${p.issues.filter((i) => i.code !== "ceiling_unknown").length ? `<ul class="re-auto-issues">${p.issues.filter((i) => i.code !== "ceiling_unknown").map((i) => `<li class="lv-${esc(i.level)}">${esc(i.label)}</li>`).join("")}</ul>` : ""}
      <div class="re-acts"><button class="primary small" id="reAutoOk" ${st.busy ? "disabled" : ""}>이대로 적용</button>
        <button class="ghost small" id="reAutoFlip" ${st.busy ? "disabled" : ""}>키큰장을 ${p.tall_side === "l" ? "오른쪽" : "왼쪽"}으로</button>
        <button class="ghost small" id="reAutoCancel">취소</button></div></div>`;
  };
  const asmHtml = () => {
    const ar = asmRun();
    if (!ar) return "";
    if (st.refit) {
      const r = st.refit, wn = (w) => ctx.room.walls.findIndex((q) => q.wall_id === w) + 1;
      return `<div class="re-auto" role="region" aria-label="새 규칙으로 다시 맞추기 미리보기"><h3>새 규칙으로 다시 맞추기 <small>아직 저장 안 됨</small></h3>
        ${r.changed.length ? `<ul class="re-auto-list">${r.changed.map((c) => `<li>벽 ${wn(c.wall_id)}: ${esc(c.what.join(", "))}</li>`).join("")}</ul>` : `<p class="re-auto-row">지금 규칙으로 다시 맞춰도 바뀌는 곳이 없어요</p>`}
        ${r.kept.length ? `<p class="re-auto-row">그대로 두는 벽</p><ul class="re-auto-issues">${r.kept.map((k) => `<li class="lv-warn">벽 ${wn(k.wall_id)}: ${esc(k.reason)}</li>`).join("")}</ul>` : ""}
        <div class="re-acts"><button class="primary small" id="reRefitOk" ${st.busy || !r.changed.length ? "disabled" : ""}>적용</button><button class="ghost small" id="reRefitCancel">취소</button></div>
        <p class="hint-sm">적용한 뒤에도 '설계안 되돌리기'로 예전 설계안으로 돌아갈 수 있어요</p></div>`;
    }
    if (st.swap) {
      const ch = (st.swap.res.changed || []).map((k) => ar.cabinets.find((c) => c.module_id === k)).filter(Boolean);
      return `<div class="re-auto" role="region" aria-label="가전 바꾸기 미리보기"><h3>가전 바꾸기 미리보기 <small>아직 저장 안 됨</small></h3>
        <p class="re-auto-row">${esc(ctx.nameOf(st.swap.body.sku))}로 바꾸면 폭이 바뀌는 장: ${ch.length ? esc(Object.entries(ch.reduce((o, c) => { const k = ROLE_KO[c.type] || c.type; o[k] = (o[k] || 0) + 1; return o; }, {})).map(([k, n]) => (n > 1 ? `${k} ${n}개` : k)).join(", ")) : "없음"}</p>
        <div class="re-acts"><button class="primary small" id="reSwapOk" ${st.busy ? "disabled" : ""}>적용</button><button class="ghost small" id="reAutoCancel">취소</button></div></div>`;
    }
    const rows = ar.slots.map((s) => {
      if (externalAppliances) return `<li><span>${esc(SLOT_KO[s.appliance] || s.appliance)}</span><b>${esc(ctx.nameOf(s.sku))}</b></li>`;
      const cand = ctx.candidates(s.appliance) || [];
      return `<li><span>${esc(SLOT_KO[s.appliance] || s.appliance)}</span>
        <details class="re-swap"><summary>${s.sku ? `${esc(ctx.nameOf(s.sku))} · 바꾸기` : "모델 고르기"}</summary>${appListHtml(cand, s.sku, `data-swap="${esc(s.slot_id)}" aria-label="${esc(SLOT_KO[s.appliance] || "가전")} 바꾸기"`)}</details></li>`;
    }).join("");
    const q = st.sel?.type === "mod" && find(st.sel.uid);
    const cab = q && ar.cabinets.find((c) => c.placement_id === q.m._pid);
    const host = cab && ["fridge", "dishwasher", "cooktop_base", "oven_tall"].includes(cab.kind);
    const kinds = cab && swapKinds(P.presets, ctx.kinds, cab); // 키큰장은 키큰장끼리(팬트리 ↔ 유리장), 하부장은 하부장끼리
    const mod = !cab ? "" : cab.type === "filler" ? `<p class="hint-sm">틈막이판은 옆 장·벽에 맞춰 자동으로 정해져요</p>` : `<div class="re-asm-mod" data-orig="asm:${esc(cab.placement_id)}"><h4>고른 장 <small>${esc(ROLE_KO[cab.type] || cab.type)} · ${n0(cab.w)} mm${cab.locked ? " · 잠김" : ""}</small></h4>
      ${host ? `<p class="hint-sm">가전 장 폭은 가전 모델 기준으로 정해져요. 위에서 가전을 바꿔 주세요</p>` : `
      <label class="re-sel"><span>폭 (mm)</span><input type="number" id="reAsmW" value="${Math.round(cab.w)}" min="${Math.round(cab.min_w)}" max="${Math.round(cab.max_w)}" step="10" ${cab.locked ? "disabled" : ""}><button class="ghost small" id="reAsmWOk" ${cab.locked ? "disabled" : ""}>폭 바꾸기</button></label>
      <label class="re-sel"><span>종류</span><select id="reAsmKind" ${cab.locked ? "disabled" : ""}><option value="">바꿀 종류 고르기</option>${kinds.filter((p) => p.id !== cab.preset).map((p) => `<option value="${esc(p.id)}">${esc(p.label)}</option>`).join("")}</select></label>
      <div class="re-acts" role="group" aria-label="장 지우기"><span class="hint-sm">지우기:</span><button class="ghost small" data-asm-del="gap" ${cab.locked ? "disabled" : ""}>비워 두기</button><button class="ghost small" data-asm-del="expand" ${cab.locked ? "disabled" : ""}>옆 장 넓히기</button><button class="ghost small" data-asm-del="storage" ${cab.locked ? "disabled" : ""}>수납장으로</button></div>`}
      <button class="ghost small" id="reAsmLock">${cab.locked ? "잠금 풀기" : "이 장 잠그기"}</button></div>`;
    const pals = ctx.palettes || [];
    const fin = `${pals.length ? `<div class="re-asm-pal"><h4>마감 조합 <small>사진에서 본 부위별 마감을 한 번에</small></h4>${paletteCardsHtml(pals, ctx.assembly?.()?.palette_id, ctx.finishes)}</div>` : ""}<div class="re-asm-fin"><h4>설계안 전체 색 <small>장 하나씩 고르지 않아도 돼요</small></h4>
      <div class="cab-sws" role="radiogroup" aria-label="전체 도어 색">${(ctx.finishes.panel || []).map((f) => `<button class="cab-sw k-${esc(f.kind)}" data-asm-fin="front" data-fin="${esc(f.id)}" title="도어 ${esc(f.label)}" aria-label="도어 ${esc(f.label)}" style="--sw:${esc(f.hex)}"><i></i></button>`).join("")}</div>
      <label class="re-sel"><span>상판</span><select id="reAsmTop"><option value="">상판 재질 고르기</option>${(ctx.finishes.top || []).map((f) => `<option value="${esc(f.id)}">${esc(f.label)}</option>`).join("")}</select></label></div>`;
    return `<div class="re-asm"><h4>빌트인 조합 가전 <small>바꾸면 옆 장·상판을 다시 맞춰요</small></h4><ul>${rows}</ul>${externalAppliances?'<button class="ghost small" data-pf-change-appliances>가전 선택 변경</button>':""}
      ${mod}${fin}
      <div class="re-acts"><button class="ghost small" id="reRefit" ${st.busy ? "disabled" : ""} title="천장 마감·식기세척기 다리 같은 지금 규칙으로 저장한 설계안을 다시 맞춰요">새 규칙으로 다시 맞추기</button><button class="ghost small" id="reAsmUndo" ${st.busy ? "disabled" : ""}>설계안 되돌리기</button><button class="ghost small" id="reAsmRedo" ${st.busy ? "disabled" : ""}>다시 하기</button></div></div>`;
  };
  // 예전 규칙으로 만든 설계안 → 지금 규칙으로 다시 채우기 (미리보기 → 적용, 적용 전 상태는 되돌리기로)
  const refitPreview = async () => {
    if (st.busy) return;
    st.busy = true; render();
    const wid = st.wall_id, epoch=previewEpoch;
    try {
      const r = await ctx.api(`/api/projects/${ctx.pid}/assembly/refit/preview`, { method: "POST", body: "{}" });
      if (st.wall_id !== wid || !currentPreview(epoch)) return;
      st.refit = r; showPreview(r.scene_state);
    } catch (e) { if(currentPreview(epoch))ctx.toast(e.message, true); }
    finally { if(currentPreview(epoch)){st.busy = false; render();} }
  };
  const refitCancel = () => { st.refit = null; ctx.restore(); render(); };
  const refitApply = async () => {
    if (!st.refit || st.busy || st.selectionNeedsRecheck) return;
    st.busy = true; st.writing=true; render();
    try {
      const r = await ctx.api(`/api/projects/${ctx.pid}/assembly/refit/apply`, { method: "POST", body: "{}" });
      st.refit = null;
      await afterSave(r, `새 규칙으로 벽 ${r.changed.length}곳을 다시 맞췄어요${r.kept.length ? ` (그대로 둔 벽 ${r.kept.length}곳)` : ""}`);
    } catch (e) { ctx.toast(e.message, true); }
    finally { st.busy = false; st.writing=false; render(); }
  };
  const asmPost = async (path, body, msg) => {
    if (st.busy) return;
    if(st.selectionNeedsRecheck){ctx.toast("가전 선택이 바뀌었어요. 배치안을 다시 검증한 뒤 저장해 주세요",true);return;}
    st.busy = true; st.writing=true; render();
    try {
      const r = await ctx.api(`/api/projects/${ctx.pid}/assembly/${path}`, { method: "POST", body: JSON.stringify(body || {}) });
      if (r.ok === false) { ctx.toast((r.issues || [])[0] || "바꾸지 못했어요", true); return; }
      await afterSave(r, (r.assembly_result?.notes || [])[0] || msg);
    } catch (e) { ctx.toast(e.message, true); }
    finally { st.busy = false; st.writing=false; render(); }
  };
  const asmMod = (action, extra = {}) => {
    const ar = asmRun(), q = st.sel?.type === "mod" && find(st.sel.uid);
    if (!ar || !q) return;
    asmPost("module", { run_id: ar.run_id, placement_id: q.m._pid, action, ...extra }, "바꿨어요");
  };

  // 접기 화살표는 판이 붙은 쪽을 가리킨다: 하우니와 설계하기는 왼쪽 판, 맞춤가구는 오른쪽 판
  const FOLD_IC = (open) => { const toRight = !open; /* 설계 판은 하우니든 아니든 왼쪽 칸: 접기 ‹, 펼치기 › (docs/ui-rules.md 2) */ return `<svg class="ic" viewBox="0 0 24 24" aria-hidden="true"><path d="${toRight ? "m9 6 6 6-6 6" : "m15 6-6 6 6 6"}"/></svg>`; };
  const panelName = () => (st.flow?.hauni ? "하우니와 설계하기" : "벽면 맞춤가구");
  const selectedSummary = () => externalAppliances ? `<section class="re-app" aria-label="선택한 가전 요약"><b>선택한 가전 ${selectedSkus.length}대</b><ul>${[...new Set(selectedSkus)].map(s=>`<li>${esc(ctx.nameOf(s))} · ${esc(s)} · ${selectedSkus.filter(x=>x===s).length}대</li>`).join("")}</ul><button class="ghost small" data-pf-change-appliances>가전 선택 변경</button></section>` : "";
  const syncInside = () => { // '안쪽'을 보는 동안만 3D에서 그 장의 문을 떼고 고른 칸을 칠한다
    const q = !st.flow && st.modPane === "inner" && st.sel?.type === "mod" && find(st.sel.uid), c = q && cfgOf(q.m);
    const box = c ? innerBox(innerCab(q.m, c), innerSt(q.m)) : null;
    const ist = box && innerSt(q.m);
    ctx.inside?.(box ? q.m._pid : null, box, box ? innerAxes(innerCab(q.m, c), ist) : null, (a, v, done) => ist?.axis?.(a, v, done)); // 축 손잡이를 끌면 안쪽 탭이 고친다
  };
  const render = () => {
    if (closed) return;
    if (selectionChange) {updateFurnitureReviewScene();mount.hidden=true;return;}
    syncInside();
    if (st.flow?.hauni) syncKitchenCheck(st.flow);
    const panelState=capturePanelState(mount,panelMemory);
    markArea();
    const rep = st.rep;
    mount.hidden = false;
    mount.classList.toggle("compact", !st.wall_id && !st.flow);
    mount.classList.toggle("folded", !!st.folded);
    const pickOn = st.flow ? st.flow.areaFirst?!!st.flow.pickingBaseWall:st.flow.scope === "wall" : !st.wall_id;
    if (pickOn !== st.picking) { st.picking = pickOn; ctx.wallPick(pickOn); }
    const wn = st.wall_id ? ctx.room.walls.findIndex((w) => w.wall_id === st.wall_id) + 1 : 0;
    if (st.folded) { // 접은 패널: 3D를 넓게 보고, 띠를 누르면 다시 펼친다
      mount.innerHTML = `<button class="ghost re-fold" id="reUnfold" aria-expanded="false" aria-label="${panelName()} 펼치기" title="펼치기">${FOLD_IC(false)}</button>
        <span class="re-flabel">${panelName()}${st.flow?.hauni ? "" : `<small> · ${st.flow ? "배치안" : st.wall_id ? `벽 ${wn}${st.dirty ? " · 저장 안 됨" : ""}` : "벽 고르기"}</small>`}</span>`;
      updateFurnitureReviewScene();
      mount.onclick = () => { st.folded = false; mount.onclick = null; render(); ctx.resized?.(); };
      return;
    }
    mount.onclick = null;
    const empty = rep && !rep.modules.length && !st.pending;
    const ceil = rep ? (rep.kitchen.ceiling.mm || rep.kitchen.ceiling.suggest_mm || 2400) : 2400;
    // 머리 한 줄은 판 이름 + 닫기·접기만. 이 벽에서 하는 일(배치안·다른 벽·천장·저장)은 그 아래 한 줄 (docs/ui-rules.md 3)
    mount.innerHTML = `<div class="re-head"><div><h2>${st.flow?.hauni ? "하우니와 설계하기" : st.flow ? (st.flow?.areaFirst ? "공간 설계" : "배치안 만들기") : st.wall_id ? `벽면 맞춤가구 · 벽 ${wn}` : "벽면 맞춤가구"}${st.dirty ? ` <small class="re-dirty">저장 안 됨</small>` : ""}</h2></div>
        <div class="re-headbtn"><button class="ghost re-fold" id="reFold" aria-expanded="true" aria-label="패널 접기" title="패널 접기 (3D를 넓게)">${FOLD_IC(true)}</button><button class="ghost small" id="reCancel" aria-label="${panelName()} 닫기" title="닫기">닫기</button></div></div>
        ${st.wall_id && !st.flow ? `<div class="re-wallbar">${`<button class="ghost small" id="rePlans">배치안</button><button class="ghost small" id="reWall">다른 벽</button>`}${rep ? `<button class="ghost small" id="reCeilEdit" title="${esc(CEIL_TIP)}">${rep.kitchen.ceiling.ok ? `천장 ${n0(rep.kitchen.ceiling.mm)} mm` : "천장 높이"}</button>` : ""}<button class="${st.pending ? "ghost" : "primary"} small" id="reOk" ${!st.dirty || st.pending || st.busy || saveErrors().length ? "disabled" : ""}>변경 저장</button></div>` : ""}
      ${leaveHtml()}
      ${!st.flow && st.wall_id ? setHtml() : ""}
      ${!st.flow ? selectedSummary() : ""}
      ${st.flow?.hauni ? designPanelHtml(st.flow, flowH) : ""}
      ${st.flow ? flowHtml(st.flow, flowH) : !st.wall_id ? wallStep() : `
      ${rep ? (roomWall() ? "" : reqHtml(rep)) + ceilHtml(rep) : ""}
      <div class="re-body">
        ${rep ? targetHtml(rep) : ""}
        <div class="re-main">
          ${st.auto ? autoHtml() : asmHtml()}
          <div class="re-tools">${st.auto || st.swap || roomWall() ? "" : `<button class="${empty ? "primary" : "ghost"} small" id="reAuto" ${st.busy ? "disabled" : ""}>이 벽 자동 채우기</button>`}<button class="${empty ? "primary" : "ghost"} small" id="reAddBtn" aria-expanded="${st.adding}">+ 가구 추가</button></div>
          ${pendHtml()}
          <div class="re-el">${rep ? elevationSvg(rep, st, st.cabs, ctx.finishes, H(), ceil) + `<p class="re-usage">${usageText(rep)}</p>` : `<p class="re-wait">불러오는 중…</p>`}
            ${empty && !st.adding && !rep.fridges?.length ? `<div class="re-empty"><p>넣을 장을 하나씩 골라요</p><button class="primary" id="reAddBig">+ 가구 추가</button></div>` : ""}</div>
        </div>
        <div class="re-side" data-panel-scroll="manual-properties">
          ${propsHtml()}${fridgeHtml()}
          ${st.adding ? palette() : ""}
          ${rep ? issueHtml(rep.issues, rep.notes || []) + sourceText(rep) + `<details class="re-checks"><summary>설치 조건 자세히 확인</summary>${resultHtml(rep)}</details>` : ""}
        </div>
      </div>`}`;
    if (st.busy||st.writing) mount.querySelectorAll("input, select, button").forEach((el) => { el.disabled = true; });
    wire();
    if (st.flow?.hauni) hauniPanes(mount, st, tab=>{
      if(tab==='space')ctx.showDesign3D?.();
      markArea();
      if (tab !== 'preview' && st.flow.photoDesign?.objectChanges) {
        flowOff();
        invalidateFlow(st.flow);
        render();
        return;
      }
      if (tab === 'wish' && furnitureReviewActive() && (st.flow.previewId || st.flow.areaPreview || st.flow.reviewPreviewLoading)) {
        if (st.flow.reviewPreviewLoading) { ++st.flow.requestSeq; st.flow.reviewPreviewLoading = false; }
        flowOff();
        render();
        return;
      }
      updateFurnitureReviewScene();
      ctx.drafted?.();
    });
    updateFurnitureReviewScene();
    restorePanelState(mount,panelState);
    if (st.flow?.hauni) hauni?.save?.(draftOf(st.flow));
    ctx.drafted?.();
    if(st.flow?.hauni)loadDesignProfiles();
  };
  const H = () => 2400;

  // ---------- 연결 ----------
  const wire = () => {
    const $ = (s) => mount.querySelector(s);
    const num = (el) => (el.value === "" ? null : Number(el.value));
    if (st.flow) { flowWire(); return; }
    mount.querySelectorAll("[data-pf-change-appliances]").forEach(b=>b.addEventListener("click",changeAppliances));
    $("#reTarget")?.addEventListener("change", (e) => {
      if (st.pending) { ctx.toast("미리보는 장을 적용하거나 취소한 뒤 기준 제품을 바꿔 주세요"); render(); return; }
      st.targetId = e.target.value || null; st.sel = st.targetId ? { type: "fridge", id: st.targetId } : null; st.adding = false; render();
    });
    $("#reTargetInspect")?.addEventListener("click", () => { st.sel = { type: "fridge", id: st.targetId }; st.adding = false; render(); });
    $("#reTargetOver")?.addEventListener("click", () => startAdd("over_fridge", { over: st.targetId }));
    $("#reTargetCab")?.addEventListener("click", () => { const p = P.presets.find((x) => x.kind === "fridge"); if (p && fridgeOf(st.targetId) && !st.pending) startAdd(p.id, { app: { id: st.targetId } }); });
    $("#reToPlans")?.addEventListener("click", () => { selectedPlans(); if (st.flow.wall_id) ctx.markWall?.(st.flow.wall_id); render(); });
    $("#rePlans")?.addEventListener("click", async () => {
      if (st.pending) dropPending(false);
      if (st.dirty && !onlyProposal() && !st.selectionNeedsRecheck && !(await save("변경을 저장했어요"))) return;
      selectedPlans();
      st.wall_id = null; st.run_id = null; st.rows = { base: [], wall: [] }; st.sel = null; st.rep = null; st.adding = false;
      if (st.flow.wall_id) ctx.markWall?.(st.flow.wall_id);
      ctx.restore(); render();
    });
    $("#reAuto")?.addEventListener("click", () => autoPreview({}));
    $("#reAutoOk")?.addEventListener("click", autoApply);
    $("#reAutoFlip")?.addEventListener("click", () => { const b = st.auto.body; st.auto = null; autoPreview({ apps: b.apps, tall_side: b.tall_side === "l" ? "r" : "l" }); });
    $("#reAutoCancel")?.addEventListener("click", autoCancel);
    $("#reSwapOk")?.addEventListener("click", swapApply);
    mount.querySelectorAll(".cab-apps[data-swap]").forEach((s) => wirePickList(s, (sku) => swapPreview(s.dataset.swap, sku)));
    $("#reAsmWOk")?.addEventListener("click", () => { const v = Number($("#reAsmW").value); if (v) asmMod("resize", { w: v }); });
    $("#reAsmKind")?.addEventListener("change", (e) => { if (e.target.value) asmMod("replace", { preset: e.target.value }); });
    mount.querySelectorAll("[data-asm-del]").forEach((b) => b.addEventListener("click", () => deleteSelectedCab(st, asmMod, b.dataset.asmDel)));
    $("#reAsmLock")?.addEventListener("click", () => { const ar = asmRun(), q = st.sel?.type === "mod" && find(st.sel.uid); const c = ar && q && ar.cabinets.find((x) => x.placement_id === q.m._pid); if (c) asmMod(c.locked ? "unlock" : "lock"); });
    mount.querySelectorAll("[data-asm-fin]").forEach((b) => b.addEventListener("click", () => asmPost("finish", { [b.dataset.asmFin]: b.dataset.fin }, "설계안 전체 색을 바꿨어요")));
    wirePalettePicker(mount, { apply: (id) => asmPost("palette", { palette_id: id }, "마감 조합을 바꿨어요") });
    $("#reAsmTop")?.addEventListener("change", (e) => { if (e.target.value) asmPost("finish", { top: e.target.value }, "상판 재질을 바꿨어요"); });
    $("#reAsmUndo")?.addEventListener("click", () => asmPost("undo", {}, "설계안을 되돌렸어요"));
    $("#reRefit")?.addEventListener("click", refitPreview);
    $("#reRefitOk")?.addEventListener("click", refitApply);
    $("#reRefitCancel")?.addEventListener("click", refitCancel);
    $("#reAsmRedo")?.addEventListener("click", () => asmPost("redo", {}, "다시 했어요"));
    $("#reFold")?.addEventListener("click", (e) => { e.stopPropagation(); st.folded = true; render(); ctx.resized?.(); });
    $("#reCancel")?.addEventListener("click", askClose);
    $("#reLeaveSave")?.addEventListener("click", async () => { if (st.pending) dropPending(false); if (await save()) close(); });
    $("#reLeaveDrop")?.addEventListener("click", () => close());
    $("#reLeaveBack")?.addEventListener("click", () => { st.leaving = false; render(); });
    $("#reOk")?.addEventListener("click", () => save("저장했어요"));
    $("#reWall")?.addEventListener("click", async () => {
      if (st.pending) dropPending(false);
      if (st.dirty && !onlyProposal() && !(await save(`벽 ${ctx.room.walls.findIndex((w) => w.wall_id === st.wall_id) + 1} 변경을 저장했어요`))) return;
      st.wall_id = null; st.run_id = null; st.rows = { base: [], wall: [] }; st.sel = null; st.rep = null; st.adding = false;
      ctx.restore(); render();
    });
    // 천장 높이는 벽 고치기 > 천장에서. 바꾼 장이 있으면 먼저 저장하게 한다 (편집기를 닫으면 사라지니까)
    const goCeil = () => { if (st.dirty) { ctx.toast("바꾼 장을 먼저 저장한 뒤 천장 높이를 바꿔 주세요", true); return; } ctx.editCeiling?.(); };
    $("#reCeilEdit")?.addEventListener("click", goCeil);
    $("#reCeilGo")?.addEventListener("click", goCeil);
    $("#reKeepSink")?.addEventListener("change", (e) => change(() => { st.kitchen.keep_sink = e.target.checked; }));
    mount.querySelectorAll("[data-need]").forEach((b) => b.addEventListener("click", () => startAdd(b.dataset.need)));
    const toggleAdd = () => { st.adding = !st.adding; if (st.adding) st.sel = st.pending ? st.sel : null; render(); };
    $("#reAddBtn")?.addEventListener("click", toggleAdd);
    $("#reAddBig")?.addEventListener("click", toggleAdd);
    $("#rePalClose")?.addEventListener("click", () => { st.adding = false; render(); });
    mount.querySelectorAll("[data-set]").forEach((b) => b.addEventListener("click", async () => { if (st.busy) return; await roomSet(b.dataset.set); refresh(); render(); }));
    mount.querySelectorAll("[data-palroom]").forEach((b) => b.addEventListener("click", () => { st.palRoom = b.dataset.palroom; render(); }));
    mount.querySelectorAll("[data-add]").forEach((b) => b.addEventListener("click", () => startAdd(b.dataset.add)));
    $("#rePlace")?.addEventListener("click", () => { const q = find(st.pending); save(q ? `${josa(labelOf(q.m), "을를")} 놓았어요` : ""); });
    $("#rePendCancel")?.addEventListener("click", () => dropPending());
    mount.querySelectorAll("[data-goto]").forEach((li) => li.addEventListener("click", () => {
      const q = modOf(li.dataset.goto);
      if (q) { st.sel = { type: "mod", uid: q.m.uid }; render(); } else selectFridge(li.dataset.goto);
    }));
    mount.querySelectorAll("[data-gofr]").forEach((li) => li.addEventListener("click", () => selectFridge(li.dataset.gofr)));
    mount.querySelectorAll("[data-selfr]").forEach((b) => b.addEventListener("click", () => selectFridge(b.dataset.selfr)));
    // 위치 숫자·‹ ›: 미리보기 모듈, 고른 장, 고른 냉장고
    const moveSel = (fn) => {
      if (st.sel?.type === "fridge") { const f = fridgeOf(st.sel.id); if (f) change(() => { st.moves[f.id] = Math.round(fn(st.moves[f.id] ?? f.s0)); }); return; }
      const q = st.sel?.type === "mod" && find(st.sel.uid);
      if (q) patch(q.m.uid, (m) => { m.s_mm = Math.round(fn(m.s_mm ?? 0)); });
    };
    mount.querySelectorAll("[data-nudge]").forEach((b) => b.addEventListener("click", () => moveSel((s) => s + Number(b.dataset.nudge))));
    for (const id of ["#rePos", "#rePosSel", "#reFrPos"]) $(id)?.addEventListener("change", (e) => { const v = num(e.target); if (v != null) moveSel(() => v); });
    // 정면도: 누르면 고르고, 옆으로 끌면 그 자리로 (옆 장 모서리 가까이면 붙는다). 다른 장은 움직이지 않는다
    const svg = $("#elSvg");
    if (svg) {
      const toMm = (e) => { const pt = svg.createSVGPoint(); pt.x = e.clientX; pt.y = e.clientY; return pt.matrixTransform(svg.getScreenCTM().inverse()).x; };
      const L = st.rep.wall.length_mm;
      const spans = (skip, tier) => [...st.rep.modules.filter((x) => x.id !== skip && (tier == null || x.tier === tier || x.band === "tall")).map((x) => [x.s0, x.s1]),
        ...(st.rep.fridges || []).filter((f) => f.id !== skip && !f.in_cab).map((f) => [f.s0, f.s1])];
      const drag = (g, key, pick, onDrop) => g.addEventListener("pointerdown", (e) => {
        const x0 = toMm(e);
        let moved = false;
        try { g.setPointerCapture(e.pointerId); } catch { /* 잡을 수 없는 포인터 */ }
        const mv = (ev) => { const dx = toMm(ev) - x0; if (Math.abs(dx) > 25) moved = true; g.style.transform = moved ? `translate(${dx}px,0)` : ""; g.classList.toggle("drag", moved); };
        const up = (ev) => {
          g.removeEventListener("pointermove", mv); g.removeEventListener("pointerup", up);
          if (!moved) { pick(); return; }
          onDrop(toMm(ev) - x0);
        };
        g.addEventListener("pointermove", mv); g.addEventListener("pointerup", up);
      });
      svg.querySelectorAll(".el-mod").forEach((g) => {
        const q = modOf(g.dataset.mid);
        if (!q) return;
        const sel = () => { st.sel = { type: "mod", uid: q.m.uid }; st.adding = false; render(); };
        drag(g, g.dataset.mid, sel, (dx) => {
          const mod = st.rep.modules.find((x) => x.id === g.dataset.mid);
          const w = mod.s1 - mod.s0;
          patch(q.m.uid, (m) => { m.s_mm = snapS(mod.s0 + dx, w, spans(mod.id, q.t), L); });
          st.sel = { type: "mod", uid: q.m.uid };
        });
        g.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") sel(); });
      });
      svg.querySelectorAll(".el-fr").forEach((g) => {
        const f = fridgeOf(g.dataset.fid);
        if (!f) return;
        const sel = () => selectFridge(f.id);
        drag(g, f.id, sel, (dx) => { change(() => { st.moves[f.id] = f.in_cab ? Math.round(f.s0 + dx) : snapS(f.s0 + dx, f.s1 - f.s0, spans(f.id, "base"), L); st.sel = { type: "fridge", id: f.id }; }); });
        g.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") sel(); });
      });
    }
    $("#reOverAdd")?.addEventListener("click", () => startAdd("over_fridge", { over: st.sel.id }));
    // 고른 장
    const q = st.sel?.type === "mod" && find(st.sel.uid);
    if (!q) return;
    const c = cfgOf(q.m);
    mount.querySelectorAll("[data-act]").forEach((b) => b.addEventListener("click", () => {
      const a = b.dataset.act, row = st.rows[q.t];
      const mod = st.rep.modules.find((x) => x.id === q.m._pid);
      if (!mod) return;
      const others = st.rep.modules.filter((x) => x.id !== mod.id && (x.tier === q.t || x.band === "tall"));
      const frs = (st.rep.fridges || []).filter((f) => !f.in_cab && q.t === "base");
      if (a === "snapl") { // 왼쪽 가장 가까운 장(또는 벽)에 붙인다. 누를 때만
        const left = Math.max(0, ...[...others, ...frs].filter((x) => x.s1 <= mod.s0 + 1).map((x) => x.s1));
        patch(q.m.uid, (m) => { m.s_mm = left; });
      }
      if (a === "snapr") {
        const right = Math.min(st.rep.wall.length_mm, ...[...others, ...frs].filter((x) => x.s0 >= mod.s1 - 1).map((x) => x.s0));
        patch(q.m.uid, (m) => { m.s_mm = right - (mod.s1 - mod.s0); });
      }
      if (a === "front") { // 바로 옆 장·냉장고 앞면에 맞춰 깊이를 바꾼다 (등은 벽에 붙어 있으니)
        const near = [...others.map((x) => ({ s0: x.s0, s1: x.s1, front: WALL_GAP + st.cabs[x.id].outer_mm.d })), ...frs.map((f) => ({ s0: f.s0, s1: f.s1, front: f.front_mm }))]
          .map((x) => ({ ...x, gap: Math.max(x.s0 - mod.s1, mod.s0 - x.s1) })).filter((x) => x.gap < 60).sort((a2, b2) => a2.gap - b2.gap)[0];
        if (!near) { ctx.toast("붙어 있는 옆 장이 없어요"); return; }
        const d = Math.round(near.front - WALL_GAP);
        if (d === c.outer_mm.d) { ctx.toast("앞면이 이미 맞아요"); return; }
        patch(q.m.uid, (m) => { m.outer_mm = { ...(m.outer_mm || {}), d }; m.dims_by = "user"; });
        ctx.toast(`깊이를 ${n0(d)} mm로 바꿔 앞면을 맞췄어요`);
      }
      if (a === "del") change(() => { row.splice(q.i, 1); st.sel = null; });
    }));
    mount.querySelectorAll("[data-modpane]").forEach((b) => b.addEventListener("click", () => { st.modPane = b.dataset.modpane; render(); }));
    wireOuterFig(mount, innerCab(q.m, c));
    wireCabInner(mount.querySelector("[data-ci-slot]"), innerCab(q.m, c), innerSt(q.m), { toast: ctx.toast, view: syncInside,
      save: (inner) => patch(q.m.uid, (m) => { m.parts = { ...(m.parts || {}), inner }; }) });
    const setOuter = (k, v) => patch(q.m.uid, (m) => { m.outer_mm = { ...(m.outer_mm || {}), [k]: v }; m.dims_by = "user"; });
    mount.querySelectorAll("[data-w]").forEach((b) => b.addEventListener("click", () => setOuter("w", Number(b.dataset.w))));
    const bindNum = (id, fn) => $(id)?.addEventListener("change", (e) => {
      const v = num(e.target), min = id === "#reBase" ? 0 : 1;
      if (!Number.isFinite(v) || v < min) { ctx.toast(min ? "치수를 0보다 큰 mm 값으로 넣어 주세요" : "높이는 0 mm 이상으로 넣어 주세요", true); render(); return; }
      fn(v);
    });
    bindNum("#reW", (v) => setOuter("w", v));
    bindNum("#reH", (v) => setOuter("h", v));
    bindNum("#reD", (v) => setOuter("d", v));
    bindNum("#reBase", (v) => patch(q.m.uid, (m) => { m.base_mm = v; }));
    $("#reFill")?.addEventListener("change", (e) => patch(q.m.uid, (m) => { m.fill = e.target.checked; }));
    $("#reStyle")?.addEventListener("change", (e) => patch(q.m.uid, (m) => { m.parts = { ...(m.parts || {}), style: e.target.value };
      if (["drawer", "open", "pullout", "flap", "rail", "rail2"].includes(e.target.value)) m.parts.door_profile = "flat"; }));
    $("#reDoorProfile")?.addEventListener("change", (e) => patch(q.m.uid, (m) => {
      m.parts = { ...(m.parts || {}), door_profile: e.target.value };
      if (e.target.value === "shaker" && !["steel", "black", "brass"].includes((m.finish || c.finish)?.handle)) m.finish = { ...(c.finish || {}), ...(m.finish || {}), handle: "steel" };
    }));
    $("#reMouldHandle")?.addEventListener("change", (e) => patch(q.m.uid, (m) => { m.finish = { ...(c.finish || {}), ...(m.finish || {}), handle: e.target.value }; }));
    $("#reHinge")?.addEventListener("change", (e) => patch(q.m.uid, (m) => { m.parts = { ...(m.parts || {}), hinge: e.target.value }; }));
    $("#reGlass")?.addEventListener("change", (e) => patch(q.m.uid, (m) => { m.glass = e.target.value; }));
    mount.querySelectorAll("[data-bmode]").forEach((b) => b.addEventListener("click", () => {
      if (b.dataset.bmode === (c.mode || "new")) return;
      patch(q.m.uid, (m) => {
        m.mode = b.dataset.bmode;
        if (m.mode === "existing") { m.measured_mm = { w: null, h: null, d: null, ...(m.measured_mm || {}) }; m.outer_mm = { ...c.outer_mm }; m.dims_by = "user"; }
        else delete m.measured_mm;
      });
    }));
    mount.querySelectorAll("[data-bm]").forEach((el) => el.addEventListener("change", () => {
      const v = num(el);
      if (v != null && !(v >= 0)) { el.value = ""; return; }
      patch(q.m.uid, (m) => { m.measured_mm = { ...(m.measured_mm || {}), [el.dataset.bm]: v }; });
    }));
    $("#bayAlign")?.addEventListener("click", alignFront);
    mount.querySelectorAll("[data-finpart]").forEach((b) => b.addEventListener("click", () => { st.finPart = b.dataset.finpart; render(); }));
    mount.querySelectorAll("[data-sw]").forEach((b) => b.addEventListener("click", () => patch(q.m.uid, (m) => { m.finish = { ...(m.finish || {}), [b.dataset.sw]: b.dataset.fin }; })));
    $("#reFinAll")?.addEventListener("click", () => change(() => {
      const fin = { front: c.finish.front, body: c.finish.body };
      for (const t of TIERS) for (const m of st.rows[t]) m.finish = { ...(m.finish || {}), ...fin };
      ctx.toast("이 벽 장 전체에 같은 색을 입혔어요");
    }));
    const setApp = (v) => {
      if (!v) return;
      patch(q.m.uid, (m) => {
        if (v === "none") m.app = null;
        else if (v.startsWith("id:")) m.app = { id: v.slice(3) };
        else m.app = { sku: v.slice(4) };
        if (m.app && !m.dims_by) delete m.outer_mm; // 공식 기준이 있는 모델이면 서버가 그 치수로 맞춘다
      });
    };
    if ($("#reApp")) wirePickList($("#reApp"), setApp);
    $("[data-app-out]")?.addEventListener("click", () => setApp("none"));
  };

  // '앞면 맞추기'(가전 장 검토 카드): 서버가 옆 장 깊이를 가전 장에 맞춘 값을 미리 받아 모듈 값으로 옮긴다 (저장 전까지 미리보기)
  const alignFront = async () => {
    remember();
    const epoch=previewEpoch;
    try {
      const r = await ctx.api(`/api/projects/${ctx.pid}/runs/preview`, { method: "POST", body: JSON.stringify({ ...spec(), align_front: true }) });
      if(!currentPreview(epoch))return;
      for (const m of r.modules) {
        const q = all().find((x) => x.t === m.tier && x.i === m.idx);
        const cab = r.scene_state.placements.find((x) => x.placement_id === m.id)?.cab;
        const old = q && st.cabs[q.m._pid];
        if (!cab || !old || old.outer_mm.d === cab.outer_mm.d) continue;
        q.m.outer_mm = { ...(q.m.outer_mm || {}), d: cab.outer_mm.d };
        q.m.dims_by = "user";
      }
      const msg = (r.notes || []).filter((n) => /깊이/.test(n));
      ctx.toast(msg.length ? msg.join(" · ") : "앞면을 맞출 옆 장이 없어요");
      st.dirty = true; refresh();
    } catch (e) { if(currentPreview(epoch))ctx.toast(e.message, true); }
  };

  /** 벽 고르기: 그 벽만 정한다. 저장된 장·냉장고는 그대로 불러오고, 새 장은 만들지 않는다 */
  // face: 사람이 벽을 눌러 고른 것 (누른 쪽 벽면에 새 세트). 하우니 안처럼 서버가 벽 전체 기준으로 짠 자리는 아니다
  const loadWall = async (wid, targetId = null, toward = null, face = false) => {
    const epoch=previewEpoch;st.loadingWall=true;
    st.wall_id = wid; st.folded = false; st.sel = null; st.pending = null; st.moves = {}; st.adding = false; st.rep = null; st.dirty = false;
    st.targetId = targetId; st.kitchen = {}; st.set = null; st.inward = null; st.toward = toward; st.face = face ? toward : null;
    if (st.refit) { st.refit = null; ctx.restore(); } // 다시 맞추기 미리보기 장면을 저장된 장면으로 되돌린다
    const saved = (ctx.runs() || []).find((r) => r.wall_id === wid);
    st.room = saved?.room || start.room || null;
    const plan = firstPlan?.wall_id === wid ? firstPlan : null;
    firstPlan = null;
    // 누른 쪽을 알면 주방이어도 서버에 물어 장 정면을 그 쪽으로 (세트는 없다)
    const fresh = !saved && !first.length && !targetId && !plan && (!!toward || (ctx.zones?.() || []).some((z) => z.purpose !== "kitchen"));
    if (targetId && !saved) st.kitchen.scope = "fridge";
    st.run_id = saved?.run_id || null;
    st.rows = { base: [], wall: [] };
    if (saved) {
      let s0 = null;
      if (TIERS.some((t) => saved.rows[t].some((r) => r.s_mm == null))) { // 예전 세트(줄+틈): 지금 자리를 그대로 절대값으로
        try { s0 = Object.fromEntries((await ctx.api(`/api/projects/${ctx.pid}/runs/${saved.run_id}`)).modules.map((m) => [m.id, m.s0])); } catch { s0 = {}; }
        if(!currentPreview(epoch))return;
      }
      for (const t of TIERS) st.rows[t] = saved.rows[t].map((r) => ({ uid: uid(), id: r.id, s_mm: r.s_mm ?? s0?.[r.id] ?? 0, fill: r.fill ?? false }));
    }
    if (first.length) { // 상세의 '맞춤장 만들기': 그 장을 미리보기로 (놓기 전까지 저장 안 함)
      const { t, m } = first[0];
      const pm = { uid: uid(), preset: m.preset, s_mm: null, fill: true, ...(m.app ? { app: m.app } : {}) };
      st.rows[t].push(pm);
      st.pending = pm.uid; st.sel = { type: "mod", uid: pm.uid };
      first = [];
    }
    st.loadingWall=false;
    lookPending = wid; // 서버가 계산한 전체 벽면 가운데를 본다 (첫 짧은 원본 구간으로 치우치지 않게)
    histReset();
    if (plan) putPlan(plan);
    else if (fresh) await roomSet(null); // 침실·현관·세탁실·거실 영역 벽: 그 방 기본 세트를 저장 안 한 채로 놓아 본다
    refresh(); render();
  };
  /** 하우니 맞춤장 안을 저장 안 한 장 줄로 놓는다 (되돌리기 한 번이면 그 전 모습). step: 커서가 장을 하나씩 더하는 중 (그 사이 모습은 쌓지 않는다) */
  const putPlan = (plan, step = false) => {
    if (st.pending) dropPending(false);
    if (!step && all().length) remember();
    st.set = null; st.face = null; st.room = plan.room || st.room; st.inward = plan.run_id ? null : plan.inward_xz || st.inward; st.palRoom = ROOM_KO[st.room] ? st.room : st.palRoom;
    if (plan.inward_xz) st.toward = plan.inward_xz;
    st.rows = setRows(plan, uid); st.sel = null; st.adding = false; st.moves = {};
    st.dirty = core(JSON.parse(snap())) !== hist.saved;
  };
  /** 방 세트 놓아 보기. setId: null=그 방 기본, ""=빈 벽. 영역이 없는 벽·주방은 아무것도 놓지 않는다 */
  const roomSet = async (setId) => {
    const wid = st.wall_id, epoch = previewEpoch;
    let r = { room: st.set?.room, zone: st.set?.zone, sets: st.set?.sets || [], set_id: null, rows: null, reason: null, inward_xz: st.inward };
    if (setId !== "") {
      try { r = await ctx.api(`/api/projects/${ctx.pid}/runs/set`, { method: "POST", body: JSON.stringify({ wall_id: wid, ...(setId ? { set_id: setId } : {}), ...(st.toward ? { toward_xz: st.toward } : {}) }) }); }
      catch (e) { if (setId) ctx.toast(e.message, true); return; }
      if (!currentPreview(epoch) || st.wall_id !== wid) return;
    }
    if (!r.room || !r.sets?.length) { // 주방·영역 없는 벽은 예전 그대로. 누른 쪽이 주방이면 장 정면만 그 쪽
      if (r.room && r.inward_xz) { st.room = r.room; st.inward = r.inward_xz; st.palRoom = ROOM_KO[r.room] ? r.room : st.palRoom; }
      return;
    }
    st.set = { room: r.room, zone: r.zone, sets: r.sets, id: r.set_id, reason: r.reason };
    st.room = r.room; st.inward = r.inward_xz; st.palRoom = r.room;
    if (st.pending) dropPending(false);
    const rows = setRows(r, uid);
    if (all().length || rows.base.length || rows.wall.length) remember();
    st.rows = rows; st.sel = null; st.adding = false;
    st.dirty = core(JSON.parse(snap())) !== hist.saved;
    st.set.snap = snap(); // 손대지 않은 제안인지 ('다른 벽'으로 넘어갈 때 저장하지 않고 버린다)
  };
  /** 방 세트 제안을 보기만 하고 손대지 않았다: 다른 벽·배치안·닫기로 나가면 저장하지 않고 버린다 */
  const onlyProposal = () => !!(st.set && !st.run_id && st.set.snap === snap());
  const setHtml = () => {
    const s = st.set;
    if (!s || st.run_id) return "";
    const chip = (id, label) => `<button class="re-chip${(s.id || "") === id ? " on" : ""}" data-set="${esc(id)}" aria-pressed="${(s.id || "") === id}">${esc(label)}</button>`;
    return `<div class="re-set" role="group" aria-label="방 세트"><span class="re-set-h">${esc(s.zone?.name && s.zone.name !== s.zone.purpose ? s.zone.name : ROOM_KO[s.room] || s.zone?.name || '')} 세트</span>
      <div class="re-set-c">${s.sets.map((x) => chip(x.id, x.label)).join("")}${chip("", "빈 벽")}</div>
      ${s.reason ? `<p class="hint-sm">${esc(s.reason)}</p>` : ""}</div>`;
  };
  // toward: 누른 쪽 점 [x, z] (3D 벽 면·평면도 누른 점). 같은 벽도 반대쪽을 누르면 그 쪽으로 다시 연다
  const pickWall = (wid, toward = null) => {
    if (closed || selectionChange || !ctx.room.walls.some((w) => w.wall_id === wid) || st.busy || st.writing) return;
    if (st.flow) { // 배치안 흐름: 벽만 정하고 표시한다. 장을 만들거나 옮기지 않는다
      if(st.flow.areaFirst){
        if (!needsBaseWall(st.flow) || !st.flow.pickingBaseWall) return;
        const wall = ctx.room.walls.find(w => w.wall_id === wid);
        if (!designWallOverlaps(st.flow.zone,wall)) {
          ctx.toast('선택 영역과 겹치는 실제 벽만 고를 수 있어요');
          return;
        }
        chooseBaseWall(wid);
        return;
      }
      flowOff();
      if (st.flow.hauni) touch(st.flow, "scope");
      if (setWall(st.flow, wid)) { ctx.markWall?.(wid); render(); }
      return;
    }
    if (wid === st.wall_id && !(toward && !st.run_id && otherSide(wid, toward))) return;
    loadWall(wid, null, toward, true);
  };
  // 벽의 다른 쪽을 눌렀나 (벽 줄 기준 부호가 지금 장 정면과 반대)
  const otherSide = (wid, p) => {
    const w = ctx.room.walls.find((x) => x.wall_id === wid), q = st.inward || st.toward;
    if (!w || !q) return false;
    const side = (a) => Math.sign((w.end[0] - w.start[0]) * (a[1] - w.start[1]) - (w.end[1] - w.start[1]) * (a[0] - w.start[0]));
    return side(p) !== 0 && side(p) !== side(q);
  };
  let closed = false;
  const beginApplianceChange = () => {
    if (!externalAppliances || closed || selectionChange || st.writing || [st.flow,st.flowKeep].some(fs=>fs?.siteSaving || fs?.ka?.saving)) return null;
    const token=Object.freeze({}), panel=capturePanelState(mount,panelMemory), reloadWall=st.loadingWall;
    const flows=[...new Set([st.flow,st.flowKeep])].filter(Boolean).map(fs=>({fs,plans:fs.plans,previewId:fs.previewId,status:fs.status,error:fs.error}));
    const manual=!st.flow && !st.checking && !st.previewError ? {rep:st.rep,auto:st.auto,swap:st.swap,refit:st.refit} : null;
    const completed=st.flow?.previewId || manual && (manual.rep || manual.auto || manual.swap || manual.refit);
    const scene=completed ? structuredClone(ctx.currentScene?.() || lastPreviewScene || st.rep?.scene_state || null) : null;
    ++previewEpoch;clearTimeout(timer);++st.seq;
    flowOff();for(const fs of new Set([st.flow,st.flowKeep]))if(fs)invalidateFlow(fs);
    st.auto=null;st.swap=null;st.refit=null;st.rep=null;st.checking=false;st.busy=false;st.loadingWall=false;
    ctx.restore();ctx.wallPick(false);st.picking=false;selectionChange={token,panel,reloadWall,flows,manual,scene};updateFurnitureReviewScene();mount.hidden=true;
    return token;
  };
  const finishApplianceChange = (token,{confirmed=false,skus=null}={}) => {
    if(closed || !selectionChange || selectionChange.token!==token)return false;
    if(confirmed && (!Array.isArray(skus)||skus.length<1||skus.length>12||skus.some(s=>typeof s!=="string"||!s.trim()||s.length>40)))return false;
    const {panel,reloadWall,flows,manual,scene}=selectionChange;selectionChange=null;
    if(!confirmed){
      // 완료된 결과만 복원한다. 요청 세대는 유지해 선택 화면을 열기 전의 늦은 응답을 버린다.
      for(const {fs,plans,previewId,status,error} of flows)Object.assign(fs,{plans,previewId,status,error,busy:false});
      if(manual)Object.assign(st,manual);
      if(scene){showPreview(scene);st.doors=ctx.doors(scene) || [];
        const fs=st.flow,c=fs?.previewId && findPlan(fs,fs.previewId);
        if(c)flowStatus(fs,fs.previewId,c,scene.placements || [],fs.status || []);
      }
    }
    if(confirmed && JSON.stringify(skus)!==JSON.stringify(selectedSkus)){
      selectedSkus=[...skus];st.selectionNeedsRecheck=true;ctx.picked?.([...selectedSkus]);selectedPlans();
    }
    render();restorePanelState(mount,panel);
    const epoch=previewEpoch;
    globalThis.requestAnimationFrame?.(()=>{if(currentPreview(epoch))restorePanelState(mount,panel);});
    if(!st.flow && st.wall_id && (confirmed || !manual?.rep)){if(reloadWall)loadWall(st.wall_id);else refresh();}
    return true;
  };
  const changeAppliances = async () => {
    const token=beginApplianceChange();
    if(!token){if(st.writing || [st.flow,st.flowKeep].some(fs=>fs?.siteSaving || fs?.ka?.saving))ctx.toast("적용·저장을 마친 뒤 가전 선택을 변경해 주세요",true);return false;}
    try {const skus=await ctx.changeAppliances();if(!finishApplianceChange(token,{confirmed:skus!==null,skus}))finishApplianceChange(token);}
    catch(e){finishApplianceChange(token);if(!closed)ctx.toast(e.message||"가전 선택을 완료하지 못했어요",true);}
    return true;
  };
  const close = message => {
    window.removeEventListener?.("popstate",detailBack);mount.removeEventListener?.("keydown",detailEscape);
    if (closed) return;
    closed = true;
    try {
      updateFurnitureReviewScene();
      ++previewEpoch;selectionChange=null;
      if (st.flow) { invalidateFlow(st.flow); st.flow = null; }
      ctx.markKitchenArea?.(null);
      ctx.markZones?.([], false);
      clearTimeout(timer);
      st.seq++;
      ctx.wallPick(false);
    } finally { // 정리 중 하나가 실패해도 판을 닫고 모드를 끝낸다 (반쪽만 닫히지 않게)
      mount.hidden = true;
      mount.innerHTML = "";
      let miss = [];
      try { miss = st.rep ? required(st.rep).missing : []; } catch { /* 빠진 구성 안내만 못 한다 */ }
      if (st.savedAny) ctx.confirmed(null, message || (miss.length ? `저장했어요. 아직 없는 필수 구성: ${miss.map((i) => i.label).join(", ")}` : "맞춤가구를 저장했어요"));
      else ctx.restore(true);
    }
  };
  // 닫기 X (판 머리·하우니 대화창 X·Esc 공통): 저장 안 한 변경이 있으면 먼저 묻는다
  const askClose = () => {
    if (closed || st.writing) return;
    if (onlyProposal() || !(st.dirty || st.pending)) return close();
    if (st.pending && !st.dirty) { dropPending(false); return close(); }
    st.folded = false; st.leaving = true; render();
    mount.scrollTop = 0; mount.querySelector("#reLeaveSave")?.focus(); // 판을 내려 둔 채 X를 눌러도 물음이 보이게 (머리 바로 아래)
  };

  const wid0 = start.wall_id || start.run?.wall_id;
  render();
  if (wid0) loadWall(wid0, null, start.toward_xz || null);
  return {
    changeAppliances,beginApplianceChange,finishApplianceChange,
    pickWall,requestClose: askClose,
    dirty: () => !closed && (st.dirty || !!st.pending),
    select: (pid) => {
      if(closed || selectionChange)return;
      const q = modOf(pid);
      if (q) { st.sel = { type: "mod", uid: q.m.uid }; st.adding = false; render(); return; }
      if (fridgeOf(pid)) selectFridge(pid);
    },
    picking: () => st.picking,
    // 하우니 맞춤장 (hauniact.js cabRun): 짠 안을 이 편집기에 놓고, 저장은 '변경 저장' 단추로
    wallId: () => (closed ? null : st.wall_id),
    applyPlan: (plan, { step = false } = {}) => {
      if (closed || selectionChange || st.writing || st.flow || plan.wall_id !== st.wall_id) return false;
      putPlan(plan, step); refresh(); render(); histSync();
      return true;
    },
    ready: async () => { for (let i = 0; i < 100 && !closed && (st.checking || st.busy || st.loadingWall); i++) await new Promise((r) => setTimeout(r, 100)); return !closed; },
    // 하우니가 저장하기 전: 저장을 막는 까닭에 더해 가전 칸 판정 '불가'도 (설치할 수 없는 안은 저장하지 않는다)
    saveBlock: () => (closed ? "설계 창이 닫혔어요" : !st.dirty && !st.pending ? null : saveErrors()[0] || installBlock(st.rep, st.cabs)),
    saveNow: () => save("저장했어요"),
    // 하우니와 설계하기: 채팅이 쓰는 초안 창구
    hauni: () => !!st.flow?.hauni,
    designSummary: () => {
      if (!st.flow?.hauni) return null;
      const summary = designSummary(st.flow, displayedDesignSkus(mount), flowH.peopleCount());
      const step = st.hdTab === "wish" && furnitureReviewStep(st.flow);
      if (step === "construction" || step === "finish") summary.asked = step;
      return summary;
    },
    designTextExisting: () => flowH.existingList().target
      .filter(({ id }) => ['keep', 'move'].includes(st.flow?.existing?.[id]?.mode))
      .slice(0, 50).map(({ id }) => ({ id, mode: st.flow.existing[id].mode })),
    draftRev: () => st.flow?.draftRev || 0,
    regionToken:()=>st.flow?designRegionToken(st.flow):null,
    photoContext:()=>st.flow?JSON.stringify([designRegionToken(st.flow),st.flow.draftRev,st.flow.previewId,draftOf(st.flow)]):null,
    previewPhoto,
    previewPhotoInZone: response => {
      if (st.flow?.zone?.zone_id !== response.zone_id && !chooseZone(response.zone_id)) return false;
      return previewPhoto(response);
    },
    photoPreviewActive: () => !!cabinetPhotoState() || st.hdTab === 'preview' && !!st.flow?.photoDesign,
    photoPreviewSource: () => st.flow?.photoDesign || null,
    cabinetPhotoState,
    applyCabinetPhoto: () => { if (cabinetPhotoState()) return applyArea(); },
    cancelCabinetPhoto: () => { if (cabinetPhotoState() && !st.writing) close(); },
    pickingDesignZone,
    showAreaSelection, resumeDesignHandoff,
    zonesReady: () => zoneJob,
    startBaseWallPick,
    openAppliances,
    checksKitchenAppliances: () => !!(st.flow && kitchenCheckRequest(st.flow)),
    kitchenQuestions: () => st.flow ? kitchenQuestions(st.flow) : [],
    answerKitchenCheck,
    browseCatalog:tab=>{if(!st.writing&&st.flow?.zone)ctx.browseArea?.(tab,st.flow.zone);},
    pickZoneAt:point=>{
      const fs=st.flow;if(!fs?.areaFirst||st.writing||(fs.hauni&&!pickingDesignZone()))return false;
      const zone=designZoneAt(fs.zones||kitchenZones(),point);
      if(zone){chooseZone(zone.zone_id);return true;}
      fs.zonePickError='영역 안쪽을 눌러 주세요. 경계가 잘못돼 있다면 영역 수정에서 바꿀 수 있어요.';
      render();return true;
    },
    showDesignFinishes,
    kitchenStyleActive,
    requestKitchenStyle,
    prepareAppliances,
    designPlanState: () => st.flow?.plans ? (st.flow.plans.candidates?.length ? 'ready' : 'review') : null,
    designPlanFailure: () => st.hdTab === 'preview' ? planFailure(st.flow) : null,
    retryDesignPlan: () => usesFurnitureReview(st.flow || {}) ? startFurniturePreview() : void flowRun(),
    showDesignPlan: () => {st.hdTab='preview';render();ctx.showDesignPanel?.();},
    completeAppliances,
    furnitureReviewStage,
    furnitureReviewActive,
    canFinishFurnitureReview,
    finishFurnitureReview,
    chooseReviewConstruction,
    reviewConditionStep: () => st.hdTab === "wish" && st.flow ? furnitureReviewStep(st.flow) : null,
    pickReviewFurniture,
    asked: (key) => { if (st.flow?.hauni&&!st.writing) {st.flow.asked = key || null;ctx.drafted?.();} },
    applyPatch: (patch, sentRev, sentRegion) => {
      const fs = st.flow;
      if (!fs?.hauni || closed) return null;
      if(st.writing)return {changed:[],kept:['saving'],actions:[],ready:false};
      flowOff();
      const r = applyPatch(fs, patch, sentRev, {...flowH,...(sentRegion===undefined?{}:{sentRegion})});
      if(r.changed.includes('zone'))st.flow={...fs};
      if (r.changed.includes("scope")) ctx.markWall?.(null);
      if(r.actions.includes('finishes'))st.hdTab='wish';
      if(r.actions.includes('choose-existing'))st.hdTab='apps';
      if(r.actions.includes('review-finishes') || (r.actions.includes('finishes') && furnitureReviewStep(fs) === 'finish')) showDesignFinishes(false);
      else render();
      if(r.actions.includes('choose-existing'))ctx.toast('이동할 기존 가전을 왼쪽에서 골라 주세요');
      if(r.actions.includes('preview')&&guidedKitchen(fs)&&fs.pickMode==='none'&&(fs.generated_design||fs.design_profile_id))previewStyle();
      else if(r.actions.includes('preview')&&fs.areaFirst&&!planSkus(fs).length&&(fs.scope!=='kitchen'||fs.pickMode==='none')){if(fs.zone?.purpose==='living'&&fs.interests?.includes('tv_storage'))previewArea('tv_storage');else if(Object.keys(fs.selected_finishes||{}).length)previewArea('finishes');else ctx.toast('이 공간은 등록된 가구를 골라 직접 배치해 주세요');}
      else if (r.actions.includes("preview") && planReady(fs)) usesFurnitureReview(fs) ? startFurniturePreview() : flowRun();
      return { ...r, ready: planReady(fs) };
    },
    applyResponse:(out,sentRev,sentRegion)=>{
      const fs=st.flow;if(!fs?.hauni||closed||st.writing)return {changed:[],kept:['saving'],actions:[]};
      if(!['lookup','compare','hypothetical'].includes(out.intent)&&Object.keys(out.patch||{}).length)flowOff();
      const r=applyCatalogResponse(fs,out,sentRev,{...flowH,...(sentRegion===undefined?{}:{sentRegion})});
      if(out.catalog_result&&!r.kept.includes('zone')&&!r.kept.includes('needs'))fs.recommendationFocus=null;
      if(out.catalog_result&&!r.kept.includes('needs')&&!r.kept.includes('zone'))fs.recommendation_key=recommendationKey(fs,ctx.homeProfile?.());
      if(r.changed.includes('zone'))st.flow={...fs};
      if(r.actions.includes('finishes'))st.hdTab='wish';
      if(r.actions.includes('choose-existing'))st.hdTab='apps';
      if(r.actions.includes('review-finishes') || (r.actions.includes('finishes') && furnitureReviewStep(fs) === 'finish')) showDesignFinishes(false);
      else render();
      if(r.actions.includes('choose-existing'))ctx.toast('이동할 기존 가전을 왼쪽에서 골라 주세요');
      if(r.actions.includes('preview')&&guidedKitchen(fs)&&fs.pickMode==='none'&&(fs.generated_design||fs.design_profile_id))previewStyle();
      else if(r.actions.includes('preview')&&fs.areaFirst&&!planSkus(fs).length&&(fs.scope!=='kitchen'||fs.pickMode==='none')){if(fs.zone?.purpose==='living'&&fs.interests?.includes('tv_storage'))previewArea('tv_storage');else if(Object.keys(fs.selected_finishes||{}).length)previewArea('finishes');else ctx.toast('이 공간은 등록된 가구를 골라 직접 배치해 주세요');}
      else if(r.actions.includes('preview')&&planReady(fs))usesFurnitureReview(fs)?startFurniturePreview():flowRun();
      if(r.actions.includes('catalog'))focusAppliances();
      return {...r,ready:planReady(fs)};
    },
    planningRequest: () => st.flow ? planRequest(st.flow) : null,
    writing:()=>!!st.writing,
    refreshPlanningContext:()=>{if(st.flow){flowOff();invalidateFlow(st.flow);st.flow.recommendation_key=null;if(st.flow.areaFirst){const zs=kitchenZones(),z=zs.find(x=>x.zone_id===st.flow.zone?.zone_id);st.flow.zones=zs;if(st.flow.zone&&!z){st.flow={...st.flow,zone:null,scope:null,zonePickError:'선택 영역이 변경되었어요. 영역을 다시 골라 주세요',regionEpoch:(st.flow.regionEpoch||0)+1};}else if(z&&JSON.stringify(z)!==JSON.stringify(st.flow.zone)){const next={...st.flow};selectDesignZone(next,z);st.flow=next;}}render();}},
    has: (pid) => !!modOf(pid) || !!fridgeOf(pid),
    cancel: () => {if(st.writing){ctx.toast('설계를 저장하고 있어요. 잠시만 기다려 주세요');return false;}close();return true;},
    redraw: () => { if (st.rep) { st.doors = ctx.doors(st.rep.scene_state) || []; render(); } },
    assemblyRestored:r=>{const fs=st.flow;if(!fs?.hauni)return;flowOff();ctx.saved(r);showPreview(r.scene_state);invalidateFlow(fs);const generated=fs.scope==='kitchen'?r.scene_state.kitchen_assembly?.generated_designs_by_zone?.[fs.zone?.zone_id]:null;fs.generated_design=generated?JSON.parse(JSON.stringify(generated)):null;fs.aiKitchenStyle=null;fs.kitchen_photo_finishes=null;const id=fs.scope==='kitchen'&&!generated?designProfileForZone(r.scene_state.kitchen_assembly,fs.zone?.zone_id):null;fs.design_profile_id=id;fs.design_profile_label=generated?.label||(fs.designProfiles||[]).find(p=>p.profile_id===id)?.label||null;fs.designProfilesKey=null;fs.status=null;fs.designProfileError=null;fs.designProfileNote='저장된 장 마감을 복원했어요';render();},
    undo: () => {
      if (furnitureReviewActive()) return undoReviewFurniture();
      return st.flow?.hauni&&ctx.assemblyHistory?.().undo?travelDesignProfile(false):travel(hist.past, hist.future, "되돌렸어요");
    },
    redo: () => {
      if (furnitureReviewActive()) return;
      return st.flow?.hauni&&ctx.assemblyHistory?.().redo?travelDesignProfile(true):travel(hist.future, hist.past, "다시 했어요");
    },
    hist: () => {
      if (furnitureReviewActive()) return { undo: !!st.flow.clear.length, redo: false };
      return st.writing?{undo:false,redo:false}:st.flow?.hauni&&ctx.assemblyHistory?ctx.assemblyHistory():({ undo: !!st.wall_id && (hist.past.length > 0 || !!st.pending), redo: !!st.wall_id && hist.future.length > 0 });
    },
  };
}
