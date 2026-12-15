import test from 'node:test';
import assert from 'node:assert/strict';
import { pocketBody, confirmedPocket, sameConfig, modelDraft, editDraft, previewEntries, doorCeiling, commitDoorDraft } from '../../apps/web/js/doors-state.js';

const known = { id: 'D01', operations: ['wall_slide'], operation_confirmed: {wall_slide:'user'} };
const unknown = { id: 'D03', operations: ['wall_slide','pocket'], operation_confirmed: {} };
const saved = {install_id:'d1',door_id:'D01',opening_id:'o1',face:'right',operation:'wall_slide',open_to:'end',state:{value:800}};

test('mm 천장·보와 스캔 출처를 보존해서 문 검사에 전달한다',()=>{
  const c=doorCeiling({ceiling:{base:{mm:2450,src:'scan',confirmed:false},zones:[{id:'b',kind:'beam',height_mm:2200,polygon_m:[[0,0],[1,0],[1,1]],confirmed:true}]}},{walls:[]});
  assert.equal(c.height_m,2.45);assert.equal(c.confirmed,false);assert.equal(c.source,'scan');
  assert.equal(c.zones[0].height_m,2.2);
  assert.equal(doorCeiling({}, {walls:[]}).height_m,null);
});

test('디자인을 바꿔도 같은 방식이면 그 방식과 열림 상태를 이어 간다 (지예 12-15)', () => {
  const d = modelDraft(unknown, saved);
  assert.equal(d.operation, 'wall_slide');
  assert.equal(d.state, 800); // 열림 한계는 판정 뒤 줄인다
  assert.equal(d.operation_evidence, '');
  assert.equal(modelDraft(known, saved).operation, 'wall_slide');
  const swingSaved = {...saved, operation:'swing', hinge:'start', open_to:null, state:{value:60}};
  const s = modelDraft(unknown, swingSaved);
  assert.equal(s.operation, 'wall_slide'); // 여닫이 → 미닫이: 목록 첫 방식, 열림은 0부터 (단위가 다르다)
  assert.equal(s.state, 0);
});
test('편집 사본의 개폐·포켓 변경은 저장된 문에 영향을 주지 않는다', () => {
  const original = {...saved,pocket:{length_mm:1000}};
  const d = editDraft(original);
  d.state = 0; d.pocket.length_mm = 700;
  assert.equal(original.state.value,800);
  assert.equal(original.pocket.length_mm,1000);
});
test('포켓 확인은 실제 치수·구조·설비·사람·근거가 모두 필요하다', () => {
  const p={confirmed:true,length_mm:1200,depth_mm:70,structure_ok:true,services_ok:true,by:'builder',evidence:'현장 실측 기록'};
  assert.equal(confirmedPocket(p),true);
  for (const key of ['length_mm','depth_mm','structure_ok','services_ok','by','evidence']) assert.equal(confirmedPocket({...p,[key]:null}),false,key);
  assert.equal(confirmedPocket({confirmed:true}),false);
  assert.equal(pocketBody(p).evidence,'현장 실측 기록');
});
test('방식 확인 근거까지 달라지면 적용 전 사본이다', () => {
  assert.equal(sameConfig({...saved,operation_evidence:'A'},{...saved,operation_evidence:'B'}),false);
});
test('느린 미리보기 중 다른 개구부를 선택하거나 취소하면 새 문을 저장하지 않는다',async()=>{
  let release,active={openingId:'o1',draft:editDraft(saved)},writes=[];
  const done=commitDoorDraft({openingId:'o1',draft:active.draft,current:()=>active,prepare:()=>new Promise(r=>release=r),save:async(...args)=>writes.push(args)});
  active={openingId:'o2',draft:{...editDraft(saved),opening_id:'o2'}};release();
  await assert.rejects(done,/미리보기.*바뀌/);assert.equal(writes.length,0);
});
test('적용은 버튼을 눌렀던 사본만 저장한다',async()=>{
  const draft=editDraft(saved),written=[];
  const result=await commitDoorDraft({openingId:'o1',draft,current:()=>({openingId:'o1',draft}),prepare:async()=>{},save:async(oid,d)=>{written.push([oid,d]);return 'saved';}});
  draft.state=20;
  assert.equal(result,'saved');assert.equal(written[0][0],'o1');assert.equal(written[0][1].state,800);
});
test('숨김·창으로 변경·삭제된 같은 ID의 문은 다른 개구부에 붙지 않는다', () => {
  const room={walls:[{wall_id:'w1'}],openings:[{opening_id:'o1',wall_id:'w1',type:'door'}]};
  const d={...saved,wall_id:'w1',status:'installed'};
  assert.equal(previewEntries([d],room,{}).length,1);
  assert.equal(previewEntries([d],room,{hidden_openings:['o1']}).length,0);
  assert.equal(previewEntries([d],room,{hidden_walls:['w1']}).length,0);
  assert.equal(previewEntries([d],{...room,openings:[{...room.openings[0],type:'window'}]},{}).length,0);
  assert.equal(previewEntries([d],{...room,openings:[{opening_id:'nearby',wall_id:'w1',type:'door'}]},{}).length,0);
  assert.equal(d.opening_id,'o1');
});
