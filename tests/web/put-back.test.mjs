// 꺼낸 붙박이장·맞춤장 다시 넣기 (지예 12-19). 화면 끌기에서 제자리·벽 사이 자리로 들어가는지
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';
import {snapPose,homeSnap,wallPieces,HOME_SNAP_M} from '../../apps/web/js/snap.js';
import {bodiesFrom,thinWalls,moveThrough,wallLines,penetration,sweep,fitsFloor,floorsFrom} from '../../apps/web/js/collide.js';
const source=fs.readFileSync(new URL('../../apps/web/js/remodel.js',import.meta.url),'utf8').replace(/\r\n/g,'\n');
const slice=(from,to)=>{const a=source.indexOf(from),b=source.indexOf(to,a);assert.ok(a>0&&b>a,`${from} 없음`);return source.slice(a,b);};
const near=(a,b,e=1e-6)=>a.every((v,i)=>Math.abs(v-b[i])<=e);

// ---- 제자리 ----
const home={xz:[5,2],yaw:1};
test('꺼내는 동안에는 제자리로 도로 끌려가지 않는다',()=>{
  const far={};
  for(const d of [0,.05,.2,.4,.8,1.5])assert.equal(homeSnap(home,[5-d,2],far),null,`${d} m`);
});
test('꺼냈다가 제자리 가까이 오면 비뚤어도 처음 자리·방향 그대로 들어간다',()=>{
  const far={};homeSnap(home,[3.5,2],far);
  assert.equal(homeSnap(home,[4.3,2],far),null);
  assert.deepEqual(homeSnap(home,[4.7,2.12],far),{xz:[5,2],yaw:1,home:true});
});
test('살짝만 옮겨 둔 것은 반쯤 되밀어야 들어간다',()=>{
  const far={};homeSnap(home,[4.8,2],far); // 20 cm 옮겨 둔 것을 잡았다
  assert.equal(homeSnap(home,[4.85,2],far),null);
  assert.ok(homeSnap(home,[4.92,2],far));
});
test('소파처럼 붙박이가 아닌 것은 더 가까이에서만',()=>{
  const far={};homeSnap(home,[3,2],far,.2);
  assert.equal(homeSnap(home,[4.7,2],far,.2),null);
  assert.ok(homeSnap(home,[4.85,2],far,.2));
  assert.ok(HOME_SNAP_M>.2);
});

// ---- 5 × 4 m 침실, x 4.06 ~ 5 칸에 붙박이장. 칸 앞은 장 폭만큼 뚫린 벽 (운영 집처럼 장이 옆벽에 1 mm 걸친다) ----
const closet={object_id:'cl1',category:'storage',position:[4.56,1.1,2],yaw_rad:-Math.PI,bbox_m:{w:3.402,h:2.2,d:.78},plan_builtin:{source_id:'x'}};
// 폭 축이 벽(y 방향)을 따라가게
closet.yaw_rad=Math.PI/2;
const wall=(id,a,b,t=.1)=>({wall_id:id,start:a,end:b,thickness_m:t});
const mkRoom=()=>({walls:[wall('s',[0,0],[5,0]),wall('e',[5,0],[5,4]),wall('n',[5,4],[0,4]),wall('w',[0,4],[0,0]),wall('front',[4.06,0],[4.06,4])],
  openings:[],closet_fronts:[{opening_id:'op1',type:'opening',wall_id:'front',offset_m:.3,width_m:3.4,height_m:2.4,sill_m:0,closet:true}],
  objects:[structuredClone(closet)],floors:[[[0,0],[5,0],[5,4],[0,4]]],object_homes:{cl1:{center_xz:[4.56,2],yaw_rad:Math.PI/2}}});
const env=()=>{
  const room=mkRoom(),project={scene_state:{placements:[],hidden_walls:[],hidden_objects:[],hidden_openings:[],object_poses:{}}};
  const e={Math,Set,room,project,bodiesFrom,thinWalls,moveThrough,wallLines,penetration,sweep,fitsFloor,floorsFrom,homeSnap,HOME_SNAP_M,SNAP_WALL_M:.2,tucks:()=>false,
    objOf:id=>room.objects.find(o=>o.object_id===id),plOf:id=>project.scene_state.placements.find(p=>p.placement_id===id),objHidden:()=>false,flatSkus:()=>['decor:rug']};
  vm.createContext(e);
  vm.runInContext(slice('  const passOpenings =','\n  const poseFitsFloor =')+';Object.assign(globalThis,{objHome,blockObjectMove,snapObject})',e);
  return e;
};
// 화면 끌기와 같은 순서: 붙는 자리 → 막힌 자리
const drag=(e,h,path)=>{for(const want of path){const sn=e.snapObject(h,want);h.yaw=sn?sn.yaw:h.yaw;const r=e.blockObjectMove('cl1',h.yaw,h.valid,sn?sn.xz:want,want);h.valid=r.xz;h.hit=r.hit;}return h;};
const line=(a,b,n=30)=>Array.from({length:n},(_,i)=>[a[0]+(b[0]-a[0])*(i+1)/n,a[1]+(b[1]-a[1])*(i+1)/n]);

test('붙박이장 앞은 막힌 벽이 아니다: 끌면 바로 따라 나온다',()=>{
  const h=drag(env(),{id:'cl1',valid:[4.56,2],yaw:Math.PI/2},line([4.56,2],[4.3,2],10));
  assert.ok(near(h.valid,[4.3,2],1e-3),`따라오지 않음: ${h.valid}`);
});
for(const off of [0,.06,-.12,.25])test(`꺼낸 붙박이장을 ${off*100} cm 비뚤게 밀어도 제자리에 들어간다`,()=>{
  const e=env(),out=[2.4,2+off];
  e.room.objects[0].position=[out[0],1.1,out[1]];e.project.scene_state.object_poses.cl1={center_xz:out,yaw_rad:Math.PI/2};
  const h=drag(e,{id:'cl1',valid:out,yaw:Math.PI/2},line(out,[4.5,2+off]));
  assert.ok(near(h.valid,[4.56,2]),`${h.valid} (${h.hit})`);
});
test('제자리에 다른 것이 들어가 있으면 밀어 넣지 않는다',()=>{
  const e=env(),out=[2.4,2];
  e.room.objects[0].position=[out[0],1.1,out[1]];e.project.scene_state.object_poses.cl1={center_xz:out,yaw_rad:Math.PI/2};
  e.project.scene_state.placements=[{placement_id:'p1',sku:'decor:wardrobe',center_xz:[4.56,2],yaw_rad:Math.PI,size_m:[1,2,.6]}];
  assert.equal(e.objHome('cl1'),null);
  const h=drag(e,{id:'cl1',valid:out,yaw:Math.PI/2},line(out,[4.5,2]));
  assert.ok(h.valid[0]<4.1,`${h.valid}`);
});

// ---- 맞춤장: 벽 사이·장 사이 자리 ----
const back=[{start:[-3,0],end:[3,0],t:.1}];
const pair=g=>[-1,1].map(k=>({xz:[k*(g/2+.3),.35],yaw:Math.PI/2,w:.6,d:.6,side:0}));
const put=(x,others,solids=[])=>snapPose({xz:[x,.6],yaw:Math.PI/2,w:.8,d:.6,side:0,backOff:0,reach:.6,solids},back,others,[0,3]);
test('장 사이 빈자리에 25 cm 비뚤게 대도 그 자리로 들어간다',()=>{
  for(const off of [.15,.25,-.25])for(const g of [.8,.83]){
    const r=put(off,pair(g));
    assert.ok(Math.abs(r.xz[0])<=(g-.8)/2+1e-9&&Math.abs(r.xz[1]-.35)<1e-9,`틈 ${g} 비뚤 ${off}: ${r.xz}`);
  }
});
test('장보다 좁은 틈으로는 끌어 넣지 않는다',()=>{
  const r=put(.2,pair(.7));
  assert.ok(Math.abs(r.xz[0]-.2)<.13,`${r.xz}`);
});
test('스캔한 가구 사이 빈자리도 같다 (옆에 붙이지는 않고 겹칠 때만 비킨다)',()=>{
  assert.ok(Math.abs(put(.25,[],pair(.8)).xz[0])<1e-9);
  assert.ok(Math.abs(put(.04,[],pair(1)).xz[0]-.04)<1e-9);
});
test('붙박이장 앞 구멍은 등 댈 벽이 아니다',()=>{
  const r=mkRoom(),ps=wallPieces(r.walls,r.closet_fronts).filter(p=>p.start[0]===4.06&&p.end[0]===4.06);
  assert.equal(ps.length,2);
  assert.ok(near(ps[0].end,[4.06,.3])&&near(ps[1].start,[4.06,3.7]));
  assert.equal(wallPieces(r.walls,[]).length,5);
});

// ---- 붙여 둔 맞춤장 세트(그룹)를 통째로 빈자리에 ----
test('맞춤장 세트도 통째로 벽 사이 빈자리에 들어간다 (간격·방향 그대로)',()=>{
  const cab=(id,x,y)=>({placement_id:id,sku:'decor:cab_base',center_xz:[x,y],yaw_rad:Math.PI/2,size_m:[.6,.85,.6]});
  // 폭 1.2 칸: 양옆에 다른 장, 세트(a·b)는 방 가운데로 꺼내 둔 상태
  const placements=[cab('a',1.2,2),cab('b',1.8,2),cab('l',.6,.35),cab('r',2.4,.35)],g={group_id:'g',ids:['a','b']};
  const room={walls:[wall('s',[0,0],[3,0]),wall('e',[3,0],[3,3]),wall('n',[3,3],[0,3]),wall('w',[0,3],[0,0])],openings:[],objects:[],floors:[[[0,0],[3,0],[3,3],[0,3]]]};
  const e={Math,Set,room,project:{scene_state:{placements}},snapPose,wallPieces,bodiesFrom,fitsFloor,floorsFrom,standingWalls:()=>room.walls,snappable:()=>true,sideNeed:()=>0,isPurifier:()=>false,flatSkus:()=>[],SNAP_MARGIN_M:.03,placeClear:sku=>sku==='fridge'?{back:25}:null,
    isDecor:sku=>sku.startsWith('decor:'),slotAt:()=>null,snapReach:()=>.6,groupOf:()=>g,selTemp:()=>null,plOf:id=>placements.find(p=>p.placement_id===id)};
  vm.createContext(e);
  const fn=vm.runInContext(slice('  const snapSolids =','\n  // 벽걸이 제품을 걸 수 있는 벽')+';snapSet',e);
  const r=fn({id:'a',group:true,valid:[1.35,1.0]},[1.35,.5]);
  assert.ok(near(r.xz,[1.2,.35]),`${r?.xz}`);
  assert.equal(fn({id:'a',group:true,valid:[1.35,2]},[1.35,2]),null,'멀면 붙지 않는다');
  // 장 안에 든 제품은 아직 예전 자리에 있어도 피할 것이 아니다
  placements.push({placement_id:'in',sku:'fridge',in_cab:'a',center_xz:[1.45,.35],yaw_rad:Math.PI/2,size_m:[.5,.8,.5],base_m:0});
  assert.ok(near(fn({id:'a',group:true,valid:[1.35,1.0]},[1.35,.5]).xz,[1.2,.35]));
  placements.pop();
  // 묶음에 뒤 여유가 필요한 가전이 있으면 그만큼 벽에서 띄운다
  placements[1].sku='fridge';
  assert.ok(near(fn({id:'a',group:true,valid:[1.35,1.0]},[1.35,.5]).xz,[1.2,.405]));
  placements[1].sku='decor:cab_base';
  placements[1].yaw_rad=0;
  assert.equal(fn({id:'a',group:true,valid:[1.35,1.0]},[1.35,.5]),null,'서로 다른 쪽을 보면 그대로 옮긴다');
});
// ---- 나중에 넣은 가구: 벽은 지금 선 자리 쪽 면에 붙는다 ----
test('방 사이 벽은 집 가운데에서 먼 쪽 면에도 붙는다',()=>{
  const w=[{start:[0,0],end:[3,0],t:.1}],it=y=>({xz:[1.5,y],yaw:0,w:.8,d:.6,side:0,backOff:0});
  assert.ok(near(snapPose(it(-.5),w,[],[1.5,-1]).xz,[1.5,-.35]));
  assert.ok(near(snapPose(it(.5),w,[],[1.5,1]).xz,[1.5,.35]));
});

// ---- 옆 장이 0.1 mm 반올림만큼 좁혀 서거나 아주 조금 돌아가 있어도 ----
for(const off of [0,.1,-.2])test(`반올림만큼 빠듯한 장 사이에도 ${off*100} cm 비뚤게 밀어 다시 넣는다`,()=>{
  const U=Math.PI/2,box=(id,x,y,yaw=U)=>({id,xz:[x,y],yaw,w:.6,d:.6,y0:0,y1:.85});
  const side=[box('l',-.59995,.35,U+4e-6),box('r',.59995,.35,U+4e-6)],walls=[{start:[-3,0],end:[3,0],t:.1}];
  let at=[off,1.65];
  for(let i=1;i<=30;i++){const want=[off,1.65-1.3*i/30];
    const sn=snapPose({xz:want,yaw:U,w:.6,d:.6,reach:.6},walls,side,at),to=sn.wall||sn.side?sn.xz:want;
    const r=sweep([box('a',...at)],[to[0]-at[0],to[1]-at[1]],side);at=[at[0]+r.delta[0],at[1]+r.delta[1]];}
  assert.ok(near(at,[0,.35],3e-4),`${at}`);
});

// ---- 막지 않는 것 때문에 옆으로 비키지 않는다 (검토에서 나온 것) ----
test('위에 달린 장이나 러그처럼 안 막는 것 옆에서는 비키지 않는다',()=>{
  const over=[{xz:[.1,.25],yaw:Math.PI/2,w:.9,d:.35,side:0,solid:false}];
  const r=put(.35,over);
  assert.ok(Math.abs(r.xz[0]-.35)<1e-9,`${r.xz}`);
});
test('비스듬한 벽은 실제로 겹칠 때만 비킨다',()=>{
  const walls=[...back,{start:[1.2,2.2],end:[3,.4],t:.1}];
  const r=snapPose({xz:[.8,.6],yaw:Math.PI/2,w:.8,d:.6,side:0,backOff:0,reach:.6},walls,[],[0,3]);
  assert.ok(Math.abs(r.xz[0]-.8)<1e-9,`${r.xz}`);
});
test('러그는 제자리를 차지한 것이 아니다',()=>{
  const e=env(),out=[2.4,2];
  e.room.objects[0].position=[out[0],1.1,out[1]];e.project.scene_state.object_poses.cl1={center_xz:out,yaw_rad:Math.PI/2};
  e.project.scene_state.placements=[{placement_id:'r',sku:'decor:rug',center_xz:[4.5,2],yaw_rad:Math.PI,size_m:[1,.01,1]}];
  assert.ok(e.objHome('cl1'));
  const h=drag(e,{id:'cl1',valid:out,yaw:Math.PI/2},line(out,[4.5,2.1]));
  assert.ok(near(h.valid,[4.56,2]),`${h.valid} (${h.hit})`);
});
test('앞뒤로 조금 걸친 것 때문에 옆으로 건너뛰지 않는다',()=>{
  const left=[{xz:[.85,.35],yaw:Math.PI/2,w:.8,d:.6,side:0}],at=(walls,solids=[])=>snapPose({xz:[1.9,.6],yaw:Math.PI/2,w:.8,d:.6,side:0,backOff:0,reach:.6,solids},walls,left,[0,3]).xz[0];
  const run=t=>[{start:[-3,0],end:[2,0],t:.1},{start:[2,0],end:[5,0],t}];
  for(const t of [.1,.102,.116])assert.ok(Math.abs(at(run(t))-1.9)<1e-9,`두께 ${t}: ${at(run(t))}`);
  assert.ok(Math.abs(at(run(.1),[{xz:[1.9,.895],yaw:Math.PI/2,w:.5,d:.5}])-1.9)<1e-9);
});
