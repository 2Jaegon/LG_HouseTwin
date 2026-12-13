import test from 'node:test';
import assert from 'node:assert/strict';
import * as THREE from '../../apps/web/vendor/three/three.module.min.js';
const reservation={mode:'separate',table_polygon_m:[[1,1],[2.4,1],[2.4,1.8],[1,1.8]],clearance_polygons_m:[[[.5,.5],[2.9,.5],[2.9,2.3],[.5,2.3]]],seats:4,label:'별도 식사 자리 예약',source:'planning_default',confirmed:false};

test('식사 자리는 클릭을 가로채지 않는 선과 라벨이며 실제 table·의자 모델을 추가하지 않는다',async()=>{
  const mod=await import('../../apps/web/js/dininghint3d.js').catch(()=>({}));assert.equal(typeof mod.makeDiningHintLayer,'function');
  const l=mod.makeDiningHintLayer(THREE);const before=JSON.stringify(reservation);l.set(reservation);assert.equal(l.group.visible,true);
  assert.equal(l.group.children.filter(c=>c.isLineLoop).length,2);assert.equal(l.group.children.some(c=>c.isMesh),false);assert.equal(l.group.userData.label,reservation.label);
  for(const child of l.group.children){const hits=[];child.raycast(new THREE.Raycaster(),hits);assert.deepEqual(hits,[]);assert.equal(child.userData.placement_id,undefined);}
  assert.equal(JSON.stringify(reservation),before);l.dispose();
});

test('식탁 겸용 아일랜드에서는 별도 식탁 외곽을 그리지 않고 좌석 사용 공간만 표시한다',async()=>{
  const mod=await import('../../apps/web/js/dininghint3d.js').catch(()=>({}));assert.equal(typeof mod.makeDiningHintLayer,'function');
  const l=mod.makeDiningHintLayer(THREE);l.set({...reservation,mode:'island'});
  assert.equal(l.group.children.filter(c=>c.isLineLoop).length,1);assert.equal(l.group.children.some(c=>c.name==='dining-table-outline'),false);
  let removed=0;l.group.children.forEach(c=>c.geometry?.addEventListener('dispose',()=>removed++));l.set(null);assert.equal(l.group.visible,false);assert.equal(removed,1);l.dispose();
});

test('2D 안내도 pointer-events를 끄고 예약 라벨만 그리며 미리보기 취소 시 지울 수 있다',async()=>{
  const mod=await import('../../apps/web/js/dininghint3d.js').catch(()=>({}));assert.equal(typeof mod.diningHintSvg,'function');
  const svg=mod.diningHintSvg(reservation);assert.match(svg,/pointer-events="none"/);assert.match(svg,/별도 식사 자리 예약/);assert.doesNotMatch(svg,/data-pl=|data-obj=|decor:table/);
  assert.equal(mod.diningHintSvg(null),'');assert.equal(mod.diningHintSvg({...reservation,mode:'none'}),'');
});

test('같은 예약은 다시 만들지 않고 변경·취소 시 라벨 재질을 회수하되 공유 텍스처는 보존한다',async()=>{
  const mod=await import('../../apps/web/js/dininghint3d.js');let disposed=0,textureDisposed=0;
  const texture=new THREE.Texture();texture.addEventListener('dispose',()=>textureDisposed++);
  const l=mod.makeDiningHintLayer(THREE,{label:text=>{assert.ok(text);const material=new THREE.SpriteMaterial({map:texture});material.addEventListener('dispose',()=>disposed++);return new THREE.Sprite(material);}});
  assert.equal(l.set(reservation),true);const sprite=l.group.children.find(c=>c.isSprite);assert.ok(sprite);const hits=[];sprite.raycast(new THREE.Raycaster(),hits);assert.deepEqual(hits,[]);
  assert.equal(l.set(structuredClone(reservation)),false);assert.equal(l.group.children.find(c=>c.isSprite),sprite);
  l.set({...reservation,label:'변경한 식사 자리'});assert.equal(disposed,1);l.dispose();assert.equal(disposed,2);assert.equal(textureDisposed,0);
  assert.equal(mod.diningReservation({mode:'separate',table_polygon_m:[[0,0],[NaN,1],[1,0]],clearance_polygons_m:{}}),null);
  const island=mod.diningReservation({mode:'island',clearance_polygons_m:reservation.clearance_polygons_m});assert.match(island.label,/좌석/);
});
