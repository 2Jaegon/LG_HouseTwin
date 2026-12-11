import test from 'node:test';
import assert from 'node:assert/strict';
import {createPlacementDraft} from '../../apps/web/js/placementdraft.js';
const item={sku:'DEE6BGE',size_m:[.598,.815,.567],origin:{xz:[3,2],point:[3,0,2]},hex:'#ddd'};
function setup(overrides={}) {
  const writes=[];const d=createPlacementDraft({check:async()=>({verdict:'conditional',size_m:item.size_m}),commit:async body=>{writes.push(body);return {placement:{placement_id:'one',...body}};},...overrides});return {d,writes};
}
test('배치하기는 한 사본만 표시하고 저장·수량·방향을 바꾸지 않는다',()=>{
  const {d,writes}=setup();d.begin(item);const s=d.state();
  assert.deepEqual(s.pose.center_xz,[3,2]);assert.equal(s.pose.yaw_rad,Math.PI/2);assert.equal(s.hex,'#ddd');
  assert.equal(writes.length,0);assert.equal(s.moved,false);assert.equal(s.checked,null);
  d.begin({...item,sku:'decor:table'});assert.equal(d.state().sku,'decor:table');assert.equal(writes.length,0);
});
test('이동·회전 후 명시확정에서만 최신검사하고 한 번 생성한다',async()=>{
  const {d,writes}=setup();d.begin(item);d.update({center_xz:[2,4],yaw_rad:0});
  const [a,b]=await Promise.all([d.confirm(),d.confirm()]);
  assert.equal(writes.length,1);assert.deepEqual(writes[0].center_xz,[2,4]);assert.equal(writes[0].yaw_rad,0);
  assert.equal(writes[0].snap,false);assert.equal(writes[0].strict,true);assert.equal(a,b);assert.equal(d.state(),null);
});
test('회전 버튼의 45도는 45라디안으로 저장하지 않는다',async()=>{
  const {d,writes}=setup();d.begin(item);d.rotate(45);assert.ok(Math.abs(d.state().pose.yaw_rad-3*Math.PI/4)<1e-10);
  await d.confirm();assert.ok(Math.abs(writes[0].yaw_rad-3*Math.PI/4)<1e-10);
});
test('취소·다른 모델 선택은 미리보기 외에는 남기지 않는다',async()=>{
  const {d,writes}=setup();d.begin(item);d.update({center_xz:[4,4]});d.cancel();assert.equal(d.state(),null);assert.equal(writes.length,0);
});
test('최신 검사 중 취소하거나 모델을 바꾸면 오래된 검사로 저장하지 않는다',async()=>{
  let resolve;const {d,writes}=setup({check:()=>new Promise(r=>resolve=r)});d.begin(item);const pending=d.confirm();
  d.cancel();d.begin({...item,sku:'decor:table'});resolve({verdict:'fit'});
  await assert.rejects(pending,/바뀌/);assert.equal(writes.length,0);assert.equal(d.state().sku,'decor:table');
});
test('겹침과 영역 밖 판정은 확정을 막고 설치 미확인은 적합으로 바꾸지 않는다',async()=>{
  const {d,writes}=setup({check:async()=>({verdict:'no_fit',reasons:[{code:'overlap',label:'다른 가구와 겹침'}]})});
  d.begin(item);await assert.rejects(d.confirm(),/겹침/);assert.equal(writes.length,0);assert.ok(d.state());
});
test('상판·벽·천장·개구부가 필요한 모델은 설치면 선택 전 바닥에 저장할 수 없다',async()=>{
  for(const requiredSurface of ['countertop','wall','ceiling','opening']) {
    const {d,writes}=setup();d.begin({...item,requiredSurface});await assert.rejects(d.confirm(),/설치면/);assert.equal(writes.length,0);
  }
});
test('실제 바닥이 안 보이면 위치를 임의로 만들지 않는다',async()=>{
  const {d,writes}=setup();d.begin({...item,origin:null});assert.equal(d.state().pose,null);
  await assert.rejects(d.confirm(),/바닥/);assert.equal(writes.length,0);
});

test('확정 요청 실패 후에는 저장 잠금을 풀고 취소할 수 있다',async()=>{
  const {d}=setup({commit:async()=>{throw new Error('서버 재검증에서 충돌');}});
  d.begin(item);await assert.rejects(d.confirm(),/재검증/);
  assert.equal(d.state().committing,false);assert.equal(d.state().saving,false);assert.equal(d.cancel(),true);
});

test('이동 중 최신 위치를 검사하고 미확인 판정을 그대로 유지한다',async()=>{
  const calls=[],{d}=setup({check:async s=>{calls.push(s.pose);return {verdict:'unknown'};}});
  assert.equal(await d.validate(),null);d.begin(item);d.update({center_xz:[5,6]});
  assert.equal((await d.validate()).verdict,'unknown');assert.deepEqual(calls[0].center_xz,[5,6]);assert.equal(d.state().checked.verdict,'unknown');
});

test('이동 검사 중 위치 변경이나 취소 후 도착한 적합 응답을 버린다',async()=>{
  let resolve;const {d,writes}=setup({check:()=>new Promise(r=>resolve=r)});d.begin(item);
  const old=d.validate();d.update({center_xz:[4,4]});resolve({verdict:'fit'});assert.equal(await old,null);assert.equal(d.state().checked,null);
  const canceled=d.validate();d.cancel();resolve({verdict:'fit'});assert.equal(await canceled,null);assert.equal(d.state(),null);assert.equal(writes.length,0);
});

test('확정 쓰기가 시작된 뒤에는 모델 교체·취소로 중복 객체를 만들지 않는다',async()=>{
  let finish,started;const ready=new Promise(r=>started=r),{d}=setup({commit:()=>{started();return new Promise(r=>finish=r);}});
  d.begin(item);const saved=d.confirm();await ready;assert.equal(d.cancel(),false);assert.throws(()=>d.begin(item),/저장/);
  d.update({center_xz:[8,8]});assert.deepEqual(d.state().pose.center_xz,item.origin.xz);finish({id:'one'});await saved;assert.equal(d.state(),null);
});
