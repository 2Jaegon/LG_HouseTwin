import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';
import {body,penetration,bodiesFrom} from '../../apps/web/js/collide.js';
const source=fs.readFileSync(new URL('../../apps/web/js/remodel.js',import.meta.url),'utf8');
function constant(name,env){const a=source.indexOf(`  const ${name} =`),b=source.indexOf('\n  };',a);return vm.runInNewContext(source.slice(a,b+5)+`;${name}`,env);}
test('평면도에서 배치하기를 누르면 카메라를 보존해 실제 3D 화면 크기로 전환한 뒤 중심을 구한다',async()=>{
  const order=[],env={closeDock(){},catalogDraft:{begin(){order.push('begin');return {token:1};},state:()=>({token:1,moved:false}),suggest(spot,t){order.push('suggest:'+t+':'+spot.how);return true;}},pid:'p_1',manualDesignZone:null,cabKindOf:()=>null,autoPlace(){},
    post:async(url,b)=>{order.push('post:'+url.split('/').pop()+':'+b.sku);return {found:true,how:'wall',pose:{center_xz:[1,2],yaw_rad:0}};},armedSize:()=>[1,1,1],viewer:{previewOrigin(){assert.equal(env.selPl,null);assert.equal(env.curtainArm,null);assert.equal(env.lightArm,null);order.push('origin:'+env.studio.dataset.view);return {xz:[2,2],point:[2,0,2]};},cancelHold(){},lookAt(xz){order.push('look:'+xz.join(','));}},
    studio:{dataset:{view:'plan'},isConnected:true},setView(v,keep){assert.equal(keep,true);env.studio.dataset.view=v;order.push('view:'+v);},Promise,
    cancelCatalog:()=>true,boxSel:false,openingDoors:null,selOp:null,armed:null,selPl:'previous-cabinet',selObj:null,multi:null,wallPicking:false,wallMove:null,wallDraw:null,mode:null,catalogSurfacePick:null,
    familyOf:()=>null,catalogRequiredSurface:()=>null,renderInspector(){},toast(){},requestAnimationFrame:cb=>cb(),catalogStart:0,Set,curtainArm:'old-curtain',lightArm:'old-light'};
  env.curtains={select:()=>{env.curtainArm=null;}};env.lighting={select:()=>{env.lightArm=null;}};
  await constant('beginCatalogPlacement',env)('decor:table');assert.deepEqual(order,['view:3d','origin:3d','begin','post:auto-spot:decor:table','suggest:1:wall','look:1,2']);
});
test('러그는 가구 밑에 놓을 수 있지만 벽과 바닥 경계는 검사한다',()=>{
  const p=sku=>({sku,placement_id:'draft',center_xz:[2,2],yaw_rad:Math.PI/2,size_m:sku==='decor:rug'?[2,.012,1.4]:[1,.8,1]});
  const sofa={placement_id:'sofa',sku:'decor:sofa',center_xz:[2,2],yaw_rad:Math.PI/2,size_m:[1.8,.85,.9]};
  const env={manualDesignZone:null,project:{scene_state:{placements:[sofa]}},room:{walls:[],objects:[],openings:[]},bodiesFrom,passOpenings:()=>[],decorList:[],catalogBody:s=>body(p(s.sku)),fitsFloor:()=>true,floorsFrom:()=>[],penetration,decorOf:sku=>({flat:sku==='decor:rug'}),FLOOR_PROMPT:'바닥'};
  env.catalogObstacles=constant('catalogObstacles',env);
  const geometry=constant('catalogGeometry',env);
  assert.equal(geometry({sku:'decor:rug'}).okay,true);assert.equal(geometry({sku:'decor:chair'}).okay,false);
  env.room.walls=[{wall_id:'W1',start:[1,2],end:[3,2],thickness_m:.15}];assert.equal(geometry({sku:'decor:rug'}).okay,false);
  env.fitsFloor=()=>false;assert.equal(geometry({sku:'decor:rug'}).okay,false);
});
test('영역 설계에서 연 카탈로그 드래그도 바로 저장하지 않고 영역 검사하는 미리보기로 들어간다',async()=>{
 const a=source.indexOf('  const placeAt = guard('),b=source.indexOf('\n  });',a),seen=[];
 const env={guard:f=>f,manualDesignZone:{zone_id:'k'},armed:null,armedYaw:0,catalogDraft:{state:()=>({sku:'decor:chair'})},beginCatalogPlacement:async sku=>seen.push(['preview',sku]),updateCatalog:p=>seen.push(['position',p]),cabKindOf:()=>{throw Error('미리보기 없이 직접 저장 경로가 실행됨');}};
 const fn=vm.runInNewContext(source.slice(a,b+7)+';placeAt',env);await fn('decor:chair',[3,4]);
 assert.equal(seen[0][0],'preview');assert.deepEqual(JSON.parse(JSON.stringify(seen[1][1].center_xz)),[3,4]);
});
test('하우니 설계로 들어갈 때 미확정 카탈로그 모델과 메인 포인터 대상을 넘기지 않는다',async()=>{
 let cancelled=0, switched=null;
 const e={catalogDraft:{state:()=>({sku:'decor:chair'})},cancelCatalog:()=>{cancelled++;return true;},manualDesignZone:{zone_id:'k'},mainFocus:{hash:'1234'},setMainFocus:focus=>{e.mainFocus=focus;},runEd:{hauni:()=>true},studio:{dataset:{view:"2d"},classList:{add(){}}},setView:view=>{switched=view;},document:{getElementById:()=>({})},openBot(){},syncHauniPrompt(){}};
 await constant('openHauniDesign',e)();assert.equal(cancelled,1);assert.equal(e.manualDesignZone,null);assert.equal(e.mainFocus,null);assert.equal(switched,'3d');
});
