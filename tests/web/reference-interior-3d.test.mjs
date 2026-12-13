import test from 'node:test';
import assert from 'node:assert/strict';
import {buildReferenceInterior} from '../../apps/web/js/referenceinterior3d.js';

test('서버의 실제 마감 부재 좌표·면·발광 소재를 그대로 표시한다',()=>{
  const design={parts:[{name:'reference:floor:0',kind:'reference_floor',center:[1,.004,1],size:[2,.001,2],yaw:0,color:'#ddc9ad',
    extras:{reference_surface:{polygon_m:[[0,0],[2,0],[2,2]],triangles:[[0,1,2]],height_m:.004}}},
    {name:'reference:light:u',kind:'reference_light',center:[2,1.5,.3],size:[.9,.008,.012],yaw:.4,color:'#fff0ce',material:{emissive:'#ffe8bb'}}]};
  const group=buildReferenceInterior(design);
  assert.equal(group.children.length,2);
  const [floor,light]=group.children;
  assert.equal(floor.name,'reference:floor:0');
  assert.equal(floor.geometry.getAttribute('position').count,3);
  assert.ok(Math.abs(floor.geometry.getAttribute('position').getY(0)-.004)<1e-6);
  assert.deepEqual(light.position.toArray(),[2,1.5,.3]);
  assert.equal(light.rotation.y,-.4);
  assert.ok(light.material.emissive.r>0);
});

test('영역을 전환하거나 취소해 상세가 없으면 이전 마감을 재생성하지 않는다',()=>{
  assert.equal(buildReferenceInterior(null).children.length,0);
  assert.equal(buildReferenceInterior({parts:[]}).children.length,0);
});
