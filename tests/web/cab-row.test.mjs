// 상부장 높이 행·상하부장 깊이 맞추기 (지예 12-19): 화면에 보이는 높이·깊이가 그대로 저장되는지, 정면도에서도 옆 장 줄에 붙는지
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';
import {hangAtRay,hangNear,hangRow,defaultBase,clampBase} from '../../apps/web/js/wallmount.js';
globalThis.document ??= {getElementById:()=>null,dispatchEvent(){}};globalThis.window ??= {}; // wallrun.js가 불러올 때 찾는다
const {liftSnap}=await import('../../apps/web/js/cabelev.js');
const source=fs.readFileSync(new URL('../../apps/web/js/remodel.js',import.meta.url),'utf8');
const slice=(from,to)=>{const a=source.indexOf(from),b=source.indexOf(to,a);assert.ok(a>0&&b>a,`${from} 없음`);return source.slice(a,b);};
const plain=v=>JSON.parse(JSON.stringify(v));

const UP=Math.PI/2,near=(a,b)=>Math.abs(a-b)<1e-6;
const room={walls:[{wall_id:'s',start:[0,0],end:[4,0],thickness_m:.1,scanned:{height_m:2.4}},{wall_id:'e',start:[4,0],end:[4,3],thickness_m:.1,scanned:{height_m:2.4}},
  {wall_id:'n',start:[4,3],end:[0,3],thickness_m:.1,scanned:{height_m:2.4}},{wall_id:'w',start:[0,3],end:[0,0],thickness_m:.1,scanned:{height_m:2.4}}]};
const KINDS={wall:{kind:'wall',hang_mm:1450,band:'wall'},base:{kind:'base',band:'base'},tall:{kind:'tall',band:'tall'}};
const cab=(id,kind,x,y0,[w,h,d])=>({placement_id:id,sku:`decor:cab_${kind}`,center_xz:[x,.05+d/2],yaw_rad:UP,size_m:[w,h,d],base_m:y0,cab:{kind}});
const env=(placements,extra={})=>{
  const e={Math,Set,room,project:{scene_state:{placements,hidden_walls:[]}},hangAtRay,hangNear,hangRow,defaultBase,clampBase,
    cabKind:k=>KINDS[k],cabKindOf:s=>s?.startsWith('decor:cab_')?s.slice(10):null,HOOD_SKUS:new Set(),prodOf:()=>({category:'tv'}),armedSize:()=>[.8,.7,.35],...extra};
  vm.createContext(e);vm.runInContext(slice('  const hangWalls =','\n  const sizeArgs')+';globalThis.hangPose=hangPose',e);return e;
};

test('상부장을 벽 아래쪽 바닥에 대도 TV 눈높이가 아니라 옆 상부장 줄에 걸린다',()=>{
  const {hangPose}=env([cab('a','wall',1,1.4,[.8,.7,.35])]);
  assert.ok(near(hangPose('decor:cab_wall',[.8,.7,.35],null,null,[2.5,.5],null).base,1.4));
  assert.ok(near(env([]).hangPose('decor:cab_wall',[.8,.7,.35],null,null,[2.5,.5],null).base,1.45));
  assert.ok(near(env([]).hangPose('TV1',[1.2,.7,.05],null,null,[2.5,.5],null).base,.75),'TV는 그대로 눈높이');
});
test('새 상부장은 아래 하부장 깊이로 보이고, 놓인 장을 옮길 때는 제 깊이 그대로',()=>{
  const e=env([cab('l','base',2.5,0,[.6,.85,.6])]);
  assert.ok(near(e.hangPose('decor:cab_wall',[.8,.7,.35],null,null,[2.5,.5],null,{follow:true}).d,.6));
  assert.ok(near(e.hangPose('decor:cab_wall',[.8,.7,.35],null,null,[2.5,.5],1.45).d,.35));
});
test('방향키로 조금씩 옮길 때는 옆 장 줄에 붙잡히지 않는다',()=>{
  const e=env([cab('a','wall',1,1.45,[.8,.7,.35])]);
  const r=e.hangPose('decor:cab_wall',[.8,.7,.35],null,null,[1.82,.3],1.46,{free:true});
  assert.ok(near(r.base,1.46)&&near(r.xz[0],1.82));
});

const placeEnv=(extra={})=>{
  const sent=[];
  const e={sent,pid:'p_1',editSeq:0,cabSku:null,cabFit:null,armed:null,lastHang:null,selPl:null,selObj:null,cabKindOf:s=>s.slice(10),nameOf:()=>'장',eul:()=>'을',
    post:async(u,b)=>{sent.push([u,plain(b)]);return {placement:{placement_id:'pl_9'}};},remember(){},ghost(){},setTab(){},toast(){},placedToast(){},setHint(){},renderLib(){},renderDecorLib(){},refresh:async()=>{},Math,mm:v=>v,cabinetCheckLabel:()=>'',...extra};
  vm.createContext(e);vm.runInContext(slice('  const placeCab =','\n  // 빈 맞춤장 위에')+';globalThis.placeCab=placeCab',e);return e;
};
test('상부장은 미리 보기에 보이던 높이·깊이·자리 그대로 저장을 부탁한다',async()=>{
  const e=placeEnv();
  await e.placeCab('decor:cab_wall',{xz:[2,.35],yaw:UP,base:1.4,d:.6},true);
  assert.deepEqual(e.sent[0][1],{kind:'wall',center_xz:[2,.35],yaw_rad:UP,snap:false,base_mm:1400,outer_mm:{d:600}});
});
test('바닥에 서는 장에는 높이를 안 보낸다',async()=>{
  const e=placeEnv();
  await e.placeCab('decor:cab_base',{xz:[2,.35],yaw:UP},true);
  assert.deepEqual(e.sent[0][1],{kind:'base',center_xz:[2,.35],yaw_rad:UP,snap:false});
});
test('제품을 고른 장도 크기를 미리 받아 보여 준 것이면 보이던 자리 그대로 (3 cm 떠서 옆 장과 앞면이 어긋나지 않게)',async()=>{
  const fit=placeEnv({cabSku:'F1',cabFit:{sku:'F1',kind:'fridge',size_m:[.9,2.3,.7]}});
  await fit.placeCab('decor:cab_fridge',{xz:[2,.4],yaw:UP},true);
  assert.equal(fit.sent[0][1].snap,false);
  const raw=placeEnv({cabSku:'F1'});
  await raw.placeCab('decor:cab_fridge',{xz:[2,.4],yaw:UP},true);
  assert.equal(raw.sent[0][1].snap,undefined,'크기를 모르면 서버가 붙인다');
});

test('세트를 끌면 높이도 같이 저장하고, 벽에 건 것만 화면에서 올린다',async()=>{
  const pls=[{placement_id:'a',center_xz:[1,1],base_m:1.4,hung:true},{placement_id:'b',center_xz:[1,1],base_m:0}];
  const sent=[],e={guard:f=>f,Math,plOf:id=>pls.find(x=>x.placement_id===id),hungId:id=>!!pls.find(x=>x.placement_id===id).hung,poseStep:x=>x,remember(){},editSeq:0,pid:'p_1',
    post:async(u,b)=>{sent.push([u,plain(b)]);return {};},blockNote(){},refresh:async()=>{}};
  vm.createContext(e);vm.runInContext(slice('  const saveGroupMove =','\n  // 맞춤장 정면도')+';globalThis.f=saveGroupMove',e);
  await e.f({group_id:'g1',ids:['a','b']},[0,0],.05);
  assert.deepEqual(sent[0],['/api/projects/p_1/groups/g1/move',{delta_xz:[0,0],delta_y:.05,check:'end'}]);
  assert.ok(near(pls[0].base_m,1.45));assert.equal(pls[1].base_m,0);
  await e.f({ids:['a']},[.1,0]);
  assert.deepEqual(sent[1][1],{ids:['a'],delta_xz:[.1,0],check:'end'},'높이를 안 바꾸면 예전 그대로');
});

test('정면도에서 거는 장을 올리고 내리면 옆 장 위·아래 끝에 붙고 맞은 선을 알려 준다',()=>{
  const rows=[{y0:1400,y1:2100,hung:true},{y0:0,y1:2300,hung:false}];
  assert.deepEqual(liftSnap(1450,700,-35,2400,rows,{hang:1450}),{y0:1400,y:2100});
  assert.deepEqual(liftSnap(1450,900,-230,2400,rows,{hang:1450}),{y0:1200,y:2100});
  assert.deepEqual(liftSnap(1450,700,130,2400,rows,{hang:1450}),{y0:1600,y:2300},'키큰장 위 끝');
  assert.deepEqual(liftSnap(1450,700,-333,2400,rows,{hang:1450}),{y0:1120,y:null});
  assert.deepEqual(liftSnap(1450,700,4,2400,[],{hang:1450}),{y0:1450,y:null},'살짝 흔들리면 제 높이');
});
test('여러 개 고른 판에 너비·높이·깊이 맞추기가 있다',()=>{
  for(const k of ['w','h','d'])assert.ok(source.includes(`data-even="${k}"`),k);
});
