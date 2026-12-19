// 맞춤가구(맞춤장)도 장·가전처럼 벽에 등을 대고 붙는다 (12-17 지예). 들고 다닐 때·놓을 때·끌 때·휴대폰 미리보기 모두
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';
import {snapPose,SNAP_WALL_M,lateralPadding,wallPieces} from '../../apps/web/js/snap.js';
import {bodiesFrom,fitsFloor,floorsFrom} from '../../apps/web/js/collide.js';
const source=fs.readFileSync(new URL('../../apps/web/js/remodel.js',import.meta.url),'utf8');
const slice=(from,to)=>{const a=source.indexOf(from),b=source.indexOf(to,a);assert.ok(a>0&&b>a,`${from} 없음`);return source.slice(a,b);};

const DECOR={
  'decor:wardrobe':{group:'storage'},'decor:island':{group:'storage'},'decor:sofa':{group:'furniture'},'decor:table':{group:'furniture'},
  'decor:cab_base':{group:'kitchen'},'decor:cab_tall':{group:'kitchen'},'decor:cab_fridge':{group:'kitchen'},'decor:cab_pantry':{group:'kitchen'},
  'decor:cab_wall':{group:'kitchen',hang:true},'decor:cab_island_storage':{group:'kitchen'},'decor:cab_counter':{group:'kitchen'},
};
const env=(extra={})=>{
  const e={Set,Math,snapPose,SNAP_WALL_M,lateralPadding,decorOf:s=>DECOR[s],isDecor:s=>s.startsWith('decor:'),prodOf:()=>null,tabletop:()=>false,hangs:()=>false,mountOf:()=>null,
    slotAt:()=>null,...extra};
  vm.createContext(e);
  vm.runInContext(slice('  const SNAP_MORE =','\n  // 빌트인을 하부장'),e);
  e.snappable=vm.runInContext('snappable',e);
  return e;
};

test('맞춤장(하부장·키큰장·냉장고장·팬트리장)은 벽에 붙는 물건이다',()=>{
  const {snappable}=env();
  for(const s of ['decor:cab_base','decor:cab_tall','decor:cab_fridge','decor:cab_pantry'])assert.equal(snappable(s),true,s);
});
test('벽에 거는 장·아일랜드·연속 상판은 바닥 가구처럼 벽에 붙이지 않는다',()=>{
  const {snappable}=env();
  for(const s of ['decor:cab_wall','decor:cab_island_storage','decor:cab_counter','decor:island','decor:table'])assert.equal(snappable(s),false,s);
  assert.equal(snappable('decor:wardrobe'),true);assert.equal(snappable('decor:sofa'),true);
});

// 3 m × 3 m 방, 아래 벽(y=0) 두께 0.1
const room={objects:[],openings:[],walls:[{wall_id:'s',start:[0,0],end:[3,0],thickness_m:.1},{wall_id:'e',start:[3,0],end:[3,3],thickness_m:.1},
  {wall_id:'n',start:[3,3],end:[0,3],thickness_m:.1},{wall_id:'w',start:[0,3],end:[0,0],thickness_m:.1}]};
const project={scene_state:{placements:[],hidden_walls:[]}};
const snapAtOf=e=>(Object.assign(e,{room,project,wallPieces,bodiesFrom,fitsFloor,floorsFrom,standingWalls:()=>room.walls}),vm.runInContext(slice('  const snapSolids =','\n  // 벽걸이 제품을 걸 수 있는 벽')+';snapAt',e));

test('맞춤장을 벽 가까이 들고 가면 등이 벽 면에 바짝 붙는다 (빌트인 가전처럼 멀리서도)',()=>{
  const e=env(),snapAt=snapAtOf(e);
  // 깊이 0.6 하부장, 벽 면(0.05)에서 0.4 떨어진 자리
  const r=snapAt('decor:cab_base',[.8,.85,.6],[1.5,.05+.3+.4],1.2);
  assert.ok(r?.wall,'벽에 붙어야 한다');
  assert.ok(Math.abs(r.xz[1]-(.05+.3))<1e-9,`뒤가 벽 면에: ${r.xz[1]}`);
  assert.ok(Math.abs(r.yaw-Math.PI/2)<1e-9,'앞이 방 안쪽');
});
test('장롱은 전처럼 20 cm 안에서만 붙는다',()=>{
  const snapAt=snapAtOf(env());
  assert.equal(snapAt('decor:wardrobe',[1,2,.6],[1.5,.05+.3+.4],Math.PI/2)?.wall??false,false);
  assert.ok(snapAt('decor:wardrobe',[1,2,.6],[1.5,.05+.3+.15],Math.PI/2)?.wall);
});

test('휴대폰 미리보기에서도 맞춤장·장은 화면 끌기와 같은 거리에서 벽에 붙는다',()=>{
  const draft=sku=>({catalogDraft:{state:()=>({sku,size_m:[.8,.85,.6],surface:null})},snapWalls:()=>wallPieces(room.walls),flatSkus:()=>[],snapSolids:()=>[],project,MOUNT_REACH_M:.6});
  const of=sku=>{const e=env(draft(sku));return vm.runInContext(slice('  const snapCatalog =','\n  const moveDraftTo')+';snapCatalog',e);};
  const back=r=>r&&Math.abs(r.xz[1]-(.05+.3))<1e-9; // 등이 아래 벽 면에 닿았나
  assert.ok(back(of('decor:cab_base')([1.5,.05+.3+.4],1.2)),'맞춤장은 40 cm에서도');
  assert.ok(back(of('decor:wardrobe')([1.5,.05+.3+.15],1.2)),'장은 15 cm에서');
  assert.ok(!back(of('decor:table')([1.5,.05+.3+.15],1.2)),'식탁은 15 cm에서 벽으로 끌려가지 않는다');
});

test('맞춤장을 놓을 때 화면에서 붙인 자리 그대로 저장해 달라고 보낸다',()=>{
  const pc=slice('  const placeCab =','\n  const placeAt');
  assert.match(pc,/snap: false/);
});
