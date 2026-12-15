// 문 편집 사본과 저장 상태를 분리한다. 취소·2D 전환은 서버 상태를 바꾸지 않는다.
import { ceilingHeight } from './walk.js';
import { ceilingSurface } from './ceiling.js';

export function doorCeiling(scene,room) {
  const saved=scene.ceiling || {}, base=saved.base;
  const walls=room.walls || [], measured=walls.map(w=>w.measured?.height_m).filter(v=>v>0);
  const confirmed=!!walls.length && measured.length===walls.length;
  const tops=(confirmed?measured:walls.map(w=>w.measured?.height_m || w.scanned?.height_m)).filter(v=>v>0);
  const zones=(saved.zones || []).map(z=>({...z,height_m:z.height_mm>0?z.height_mm/1000:null}));
  const kitchen=ceilingSurface(scene.kitchen_assembly,scene.placements || []);
  if(kitchen) zones.unshift({id:`kitchen:${kitchen.zone_id}`,kind:'ceiling',...kitchen});
  return {height_m:base ? base.mm>0?base.mm/1000:null : tops.length?ceilingHeight(tops):null,
    source:base?.src || (confirmed?'measured':measured.length?'mixed':tops.length?'scan':'unknown'),
    confirmed:base ? base.confirmed===true:confirmed,zones};
}
export function pocketBody(p) {
  if (!p) return null;
  const num = v => v === '' || v == null ? null : Number(v);
  return {length_mm:num(p.length_mm), depth_mm:num(p.depth_mm), structure_ok:p.structure_ok === true,
    services_ok:p.services_ok === true, by:p.by || null, evidence:String(p.evidence || '').trim()};
}
export function confirmedPocket(p) {
  return !!(p && Number.isFinite(Number(p.length_mm)) && Number(p.length_mm)>0 &&
    Number.isFinite(Number(p.depth_mm)) && Number(p.depth_mm)>0 && p.structure_ok === true && p.services_ok === true &&
    ['technician','customer','floorplan','builder'].includes(p.by) && String(p.evidence || '').trim());
}
export function sameConfig(a,b) {
  return !!a && !!b && a.door_id===b.door_id && a.operation===b.operation && a.face===b.face &&
    (a.operation==='swing' ? a.hinge===b.hinge : a.open_to===b.open_to) &&
    (a.operation_evidence || '')===(b.operation_evidence || '') &&
    (a.operation!=='pocket' || JSON.stringify(pocketBody(a.pocket))===JSON.stringify(pocketBody(b.pocket)));
}
export async function commitDoorDraft({openingId,draft,current,prepare,save}) {
  const snapshot=structuredClone(draft);
  await prepare(snapshot);
  const active=current();
  if (active?.openingId!==openingId || !sameConfig(active?.draft,snapshot) || active?.draft?.state!==snapshot.state) throw new Error('미리보기가 바뀌었어요. 현재 문을 확인하고 다시 적용해 주세요');
  return save(openingId,snapshot);
}
export function editDraft(saved) {
  return {...saved, pocket:pocketBody(saved.pocket),state:Number(saved.state?.value ?? saved.state ?? 0),auto:false};
}
// 디자인을 바꿔도 같은 방식이면 그 방식과 열림 상태를 이어 간다. 아니면 확인된 방식, 없으면 목록 첫 방식 (미확정도 열어 본다, 지예 12-15)
export function modelDraft(model, previous={}) {
  const operation=model.operations.includes(previous.operation) ? previous.operation : model.operations.find(op => model.operation_confirmed?.[op]) || model.operations[0] || null;
  const state=operation===previous.operation ? Number(previous.state?.value ?? previous.state ?? 0) || 0 : 0;
  return {...previous,door_id:model.id,operation,operation_evidence:'',pocket:null,state,auto:false,
    hinge:operation==='swing' ? previous.hinge || 'start' : null,open_to:operation==='swing' ? null : previous.open_to || 'end'};
}
export function previewEntries(installs,room,scene) {
  return installs.filter(d => {
    const op=room.openings?.find(o => o.opening_id===d.opening_id);
    return d.status==='installed' && op && ['door','opening'].includes(op.type) &&
      room.walls?.some(w => w.wall_id===op.wall_id) &&
      !scene.hidden_openings?.includes(op.opening_id) && !scene.hidden_walls?.includes(op.wall_id);
  });
}
