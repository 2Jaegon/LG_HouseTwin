import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';
import {body as colBody,bodiesFrom,moveThrough,wallLines,sweep,fitsFloor,floorsFrom} from '../../apps/web/js/collide.js';

const source=fs.readFileSync(new URL('../../apps/web/js/remodel.js',import.meta.url),'utf8').replace(/\r\n/g,'\n');
const floor=[[0,0],[4,0],[4,3],[0,3]];
const placed=(id,x,z,extra={})=>({placement_id:id,sku:'decor:table',size_m:[1.2,1,.6],center_xz:[x,z],yaw_rad:Math.PI/2,...extra});
function fixture(placements=[placed('p',2,1.5)]) {
  const scope={project:{scene_state:{placements}},room:{floor,walls:[],objects:[],openings:[]},colBody,bodiesFrom,moveThrough,wallLines,sweep,fitsFloor,floorsFrom,
    decorList:[],isDecor:()=>true,slotOf:()=>null,DOOR_BACK_M:{},toast(){}};
  scope.plOf=id=>scope.project.scene_state.placements.find(p=>p.placement_id===id);
  scope.objOf=id=>scope.room.objects.find(o=>o.object_id===id);
  return scope;
}
function actual(name,end,scope) {
  const begin=source.indexOf(`const ${name} = `),last=source.indexOf(end,begin);
  assert.ok(begin>=0&&last>begin,`${name} actual handler exists`);
  return vm.runInNewContext('('+source.slice(begin+`const ${name} = `.length,last).trim().replace(/;$/,'')+')',scope);
}
for(const tabletop of [false,true])test(`실제 blockMove는 ${tabletop?'상판 위 제품':'바닥 가구'}의 본체 전체를 집 바닥 안에 멈춘다`,()=>{
  const scope=fixture([placed('p',2,1.5,{tabletop})]),fn=actual('blockMove','\n  // 닿은 것을',scope);
  const r=fn(['p'],Math.PI/2,[2,1.5],[9,1.5]);
  assert.equal(r.hit,'__floor__');assert.ok(r.xz[0]<=3.40001&&r.xz[0]>3.39);
});
test('실제 blockMove는 선택 영역 대신 여러 실제 집 바닥과 그룹 모든 본체를 사용한다',()=>{
  const scope=fixture([placed('p',2,1.5),placed('mate',3,1.5)]);scope.room.floors=[floor,[[4,0],[7,0],[7,3],[4,3]]];
  const fn=actual('blockMove','\n  // 닿은 것을',scope),r=fn(['p','mate'],undefined,[2,1.5],[9,1.5]);
  assert.equal(r.hit,'__floor__');assert.ok(r.xz[0]>5.39&&r.xz[0]<=5.40001);
});
test('실제 스캔 가구 이동도 스캔 yaw와 집 바닥 경계를 적용한다',()=>{
  const scope=fixture();scope.room.objects=[{object_id:'scan',bbox_m:{w:1.2,h:1,d:.6},position:[2,.5,1.5],yaw_rad:0}];
  const fn=actual('blockObjectMove','\n  const poseFitsFloor',scope),r=fn('scan',0,[2,1.5],[9,1.5]);
  assert.equal(r.hit,'__floor__');assert.ok(r.xz[0]>3.39&&r.xz[0]<=3.40001);
});
test('실제 회전 후보 검사에서 본체 회전 모서리가 밖으로 나가면 현재 pose를 보존한다',()=>{
  const scope=fixture([placed('p',3.6,1.5,{yaw_rad:0})]);
  const fn=actual('poseFitsFloor','\n  // 닿은 것을',scope);
  assert.equal(fn({kind:'placement',id:'p',xz:[3.6,1.5],yaw:0}),true);
  assert.equal(fn({kind:'placement',id:'p',xz:[3.6,1.5],yaw:Math.PI/2}),false);
  scope.room.objects=[{object_id:'scan',bbox_m:{w:1.2,h:1,d:.6},position:[3.6,.5,1.5],yaw_rad:Math.PI/2}];
  assert.equal(fn({kind:'object',id:'scan',xz:[3.6,1.5],yaw:Math.PI/2}),true);
  assert.equal(fn({kind:'object',id:'scan',xz:[3.6,1.5],yaw:0}),false);
});
