import test from 'node:test';
import assert from 'node:assert/strict';
import * as THREE from '../../apps/web/vendor/three/three.module.min.js';

const polygon = [[-2,1],[2,1],[2,2],[0,2],[0,4],[-2,4]];
const layer = async () => (await import('../../apps/web/js/kitchenarea3d.js')).makeKitchenAreaLayer(THREE);
const trianglesArea = geo => {
  const p=geo.getAttribute('position'), ix=geo.index.array;
  let sum=0;
  for(let i=0;i<ix.length;i+=3){
    const [a,b,c]=[ix[i],ix[i+1],ix[i+2]].map(j=>[p.getX(j),p.getZ(j)]);
    sum+=Math.abs((b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0]))/2;
  }
  return sum;
};

test('3D 선택 면은 평면 m 좌표를 그대로 쓰고 오목한 부분을 채우지 않는다',async()=>{
  const l=await layer(); l.set(polygon);
  const fill=l.group.getObjectByName('kitchen-area-fill');
  assert.ok(fill?.isMesh); assert.equal(l.group.visible,true);
  assert.equal(trianglesArea(fill.geometry),8);
  fill.geometry.computeBoundingBox();
  const b=fill.geometry.boundingBox;
  assert.deepEqual([b.min.x,b.max.x,b.min.z,b.max.z],[-2,2,1,4]);
  assert.ok(b.min.y>0 && b.max.y<.1,'바닥 바로 위에만 표시한다');
  assert.equal(fill.material.transparent,true); assert.equal(fill.material.depthWrite,false);
  assert.equal(fill.material.color.getHexString(),'a50034');
  l.dispose();
});

test('선택한 경계와 각 꼭짓점은 정확한 위치에 있고 장면 선택을 가로채지 않는다',async()=>{
  const l=await layer(); l.set(polygon); l.group.updateMatrixWorld(true);
  const points=l.group.children.filter(c=>c.name==='kitchen-area-corner');
  assert.deepEqual(points.map(p=>[p.position.x,p.position.z]),polygon);
  assert.equal(l.group.children.filter(c=>c.name==='kitchen-area-edge').length,polygon.length);
  for(const c of l.group.children){const hits=[]; c.raycast(new THREE.Raycaster(),hits); assert.deepEqual(hits,[]);}
  l.dispose();
});

test('드래프트 변경은 기존 면을 해제하고 같은 좌표 재표시는 다시 만들지 않는다',async()=>{
  const l=await layer(); l.set(polygon); const fill=l.group.getObjectByName('kitchen-area-fill');
  let dropped=0; fill.geometry.addEventListener('dispose',()=>dropped++);
  l.set(polygon.map(p=>[...p])); assert.equal(l.group.getObjectByName('kitchen-area-fill'),fill);
  const next=polygon.map(([x,z])=>[x+1,z-.5]); l.set(next);
  assert.equal(dropped,1); assert.deepEqual(l.group.userData.polygon_m,next);
  assert.deepEqual(polygon,[[-2,1],[2,1],[2,2],[0,2],[0,4],[-2,4]]);
  l.dispose();
});

test('취소·닫기·잘못된 경계는 잔상을 남기지 않고 부재를 해제한다',async()=>{
  const l=await layer();
  for(const bad of [null,[],[[0,0],[1,1]],[[0,0],[1,NaN],[2,1]]]){
    l.set(polygon); let disposed=0;
    l.group.children.forEach(c=>c.geometry.addEventListener('dispose',()=>disposed++));
    const count=l.group.children.length; l.set(bad);
    assert.equal(l.group.visible,false); assert.equal(l.group.children.length,0); assert.equal(disposed,count);
  }
  const scene=new THREE.Scene(); scene.add(l.group); l.set(polygon); l.dispose();
  assert.equal(l.group.parent,null); assert.equal(l.group.children.length,0);
});
