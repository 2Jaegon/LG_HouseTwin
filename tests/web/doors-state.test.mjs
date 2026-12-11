import test from 'node:test';
import assert from 'node:assert/strict';
import { pocketBody, confirmedPocket, sameConfig, modelDraft, editDraft, previewEntries } from '../../apps/web/js/doors-state.js';

const known = { id: 'D01', operations: ['wall_slide'], operation_confirmed: {wall_slide:'user'} };
const unknown = { id: 'D03', operations: ['wall_slide','pocket'], operation_confirmed: {} };
const saved = {install_id:'d1',door_id:'D01',opening_id:'o1',face:'right',operation:'wall_slide',open_to:'end',state:{value:800}};

test('미확정 방식은 모델 선택만으로 정해지지 않는다', () => {
  const d = modelDraft(unknown, saved);
  assert.equal(d.operation, null);
  assert.equal(d.operation_evidence, '');
  assert.equal(modelDraft(known, saved).operation, 'wall_slide');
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
