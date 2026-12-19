import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';
import {body as colBody,bodiesFrom,moveThrough,wallLines,sweep,fitsFloor,floorsFrom,tucks,thinWalls} from '../../apps/web/js/collide.js';

const source=fs.readFileSync(new URL('../../apps/web/js/remodel.js',import.meta.url),'utf8').replace(/\r\n/g,'\n');
const floor=[[0,0],[4,0],[4,3],[0,3]];
const placed=(id,x,z,extra={})=>({placement_id:id,sku:'decor:table',size_m:[1.2,1,.6],center_xz:[x,z],yaw_rad:Math.PI/2,...extra});
function fixture(placements=[placed('p',2,1.5)]) {
  const scope={project:{scene_state:{placements}},room:{floor,walls:[],objects:[],openings:[]},colBody,bodiesFrom,moveThrough,wallLines,sweep,fitsFloor,floorsFrom,tucks,thinWalls,passOpenings:()=>[],flatSkus:()=>[],snapSet:()=>null,objHome:()=>null,atHome:()=>false,
    decorList:[],isDecor:()=>true,slotOf:()=>null,DOOR_BACK_M:{},toast(){},boxRun:null};
  scope.plOf=id=>scope.project.scene_state.placements.find(p=>p.placement_id===id);
  scope.objOf=id=>scope.room.objects.find(o=>o.object_id===id);
  return scope;
}
function actual(name,end,scope) {
  const begin=source.indexOf(`const ${name} = `),last=source.indexOf('\n  };',begin)+5;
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
test('부모의 회전·이동은 상판 위 자식 외곽도 함께 검사한다',()=>{
  const scope=fixture([placed('p',2,1.5),placed('upper',3.5,1.5,{on:'p',size_m:[.6,.6,.6]})]);
  const fn=actual('poseFitsFloor','\n  // 닿은 것을',scope);
  assert.equal(fn({kind:'placement',id:'p',xz:[2.5,1.5],yaw:Math.PI/2}),false);
});
test('실제 평면 그룹 드래그는 클릭한 가구를 기준으로 경계에 멈추고 같은 delta를 저장한다',()=>{
  const scope=fixture([placed('p',2,1.5),placed('mate',3,1.5)]),previews=[],saves=[];
  scope.blockMove=actual('blockMove','\n  // 닿은 것을',scope);
  Object.assign(scope,{homeDock:null,wallDraw:null,pv:{toWorld:()=>[9,1.5]},drag:{plid:'p',sku:'decor:table',orig:[2,1.5],start:[2,1.5],yaw:Math.PI/2,set:{ids:['mate','p']}},blockNote(){},ghost(){},svg:{querySelector:()=>null},preview:r=>previews.push(r),isLocked:()=>false,saveGroupMove:(g,d)=>saves.push(d),draw(){}});
  scope.planDrag=actual('planDrag','',scope);
  const handler=(name,end)=>{const begin=source.indexOf(`svg.${name} = `),last=source.indexOf('\n  };',begin)+5;return vm.runInNewContext('('+source.slice(begin+`svg.${name} = `.length,last).trim().replace(/;$/,'')+')',scope);};
  handler('onpointermove','\n  svg.onpointerup')({});
  assert.ok(previews[0].center_xz[0]>2.39&&previews[0].center_xz[0]<=2.40001);
  handler('onpointerup','\n  svg.ondblclick')({});
  assert.ok(saves[0][0]>.39&&saves[0][0]<=.40001);
});
test('실제 스캔 가구 이동에서 식탁은 밑에 넣은 의자에 막히지 않고, 의자끼리는 막힌다',()=>{
  const scope=fixture([]);
  const obj=(object_id,category,x,z,w,d)=>({object_id,category,bbox_m:{w,h:.75,d},position:[x,.4,z],yaw_rad:0});
  scope.room.objects=[obj('t','table',2,1.5,1.6,.8),obj('c','chair',2,1.9,.5,.5),obj('c2','chair',2,2.5,.5,.5)];
  const fn=actual('blockObjectMove','\n  const poseFitsFloor',scope);
  const r=fn('t',0,[2,1.5],[2,1.8]);
  assert.equal(r.hit,null);assert.ok(Math.abs(r.xz[1]-1.8)<1e-6);
  const r2=fn('c',0,[2,1.9],[2,2.3]);
  assert.equal(r2.hit,'c2');
});
