import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import vm from 'node:vm';
import * as THREE from '../../apps/web/vendor/three/three.module.min.js';
import { faceSpan } from '../../apps/web/js/wallspan.js';

// 벽 고치기에서 벽 하나를 누르면 그 벽만 잡혀야 한다 (지예: 다른 벽까지 같이 잡힌다).
// 같은 줄로 이어진 벽 전체를 잡는 것은 맞춤가구 벽 고르기("hover")에서만.
const source=await readFile(new URL('../../apps/web/js/viewer.js',import.meta.url),'utf8');
const remodel=(await readFile(new URL('../../apps/web/js/remodel.js',import.meta.url),'utf8')).replace(/\r\n/g,'\n'); // Windows 작업 폴더의 CRLF로 글자 수가 달라지지 않게
function method(name,env){
  const start=source.indexOf(`    ${name}(`);assert.ok(start>=0,name+' method');
  const end=source.indexOf('\n    },',start);assert.ok(end>=0);
  return vm.runInNewContext('({'+source.slice(start,end+6)+'})',env)[name];
}
function constant(name,env){
  const start=source.indexOf(`  const ${name} =`);assert.ok(start>=0,name+' closure');
  const end=source.indexOf('\n  };',start);assert.ok(end>=0);
  return vm.runInNewContext(source.slice(start,end+5)+`;${name}`,env);
}
const wall=(name)=>{const m=new THREE.Mesh(new THREE.BoxGeometry(1,1,1));m.name=name;m.userData.kind='wall';return m;};
function env(tint,divider=false){
  const model=new THREE.Group(),a1=wall('a'),a2=wall('a'),b=wall('b');model.add(a1,a2,b); // 창이 있는 벽 a는 조각 둘
  const chain={wall_id:'b',wall_ids:['a','b'],start:[0,0],end:[4,0]};
  const data=[{wall_id:'a',start:[0,0],end:[2,0]},{wall_id:'b',start:[2,0],end:[4,0]},
    ...(divider?[{wall_id:'d',start:[2,0],end:[2,3],thickness_m:.1}]:[])]; // d: a·b 사이에서 +쪽(주방)으로 뻗은 칸막이
  const e={THREE,model,a1,a2,b,hovered:[],glows:[],wallPick:false,wallHoverMode:false,wallChainMode:false,dom:{style:{}},
    wallMarkG:new THREE.Group(),wallMarkMat:new THREE.MeshBasicMaterial(),faceSpan,pickedFace:null,
    wallChainInfo:()=>({meshes:[a1,a2,b],data,byId:new Map([['a',chain],['b',chain]])})};
  e.wallGlow=(m,k)=>{if(k)e.glows.push(m.name);};
  e.faceOf=constant('faceOf',e);
  e.hoverWall=constant('hoverWall',e);
  method('setWallPick',e)(true,tint);
  return e;
}
test('벽 고치기("one")는 누른 벽(그 조각들)만 빛나고 이어진 옆 벽은 안 빛난다',()=>{
  const e=env('one');e.hoverWall(e.a1);
  assert.deepEqual([...e.hovered].map((m)=>m.name),['a','a']);
});
test('맞춤가구 벽 고르기("hover")는 이어진 벽면 전체가 빛난다',()=>{
  const e=env('hover');e.hoverWall(e.a1);
  assert.deepEqual([...e.hovered].map((m)=>m.name).sort(),['a','a','b']);
});
test('맞춤가구 벽 고르기: 누른 쪽으로 뻗은 칸막이 너머 벽은 안 빛나고, 칸막이가 뒤에만 있으면 이어서 빛난다 (지예 12-22 주방·발코니)',()=>{
  const e=env('hover',true);e.hoverWall(e.b,[3,1]);
  assert.deepEqual([...e.hovered].map((m)=>m.name),['b']);
  e.hoverWall(e.b,[3,-1]);
  assert.deepEqual([...e.hovered].map((m)=>m.name).sort(),['a','a','b']);
});
test('벽 고치기("one")의 고른 벽 표시는 그 벽 길이만큼',()=>{
  const e=env('one');method('markWall',e)({start:[0,0],end:[2,0]});
  assert.equal(e.wallMarkG.children[0].geometry.parameters.width,2);
});
test('벽 고치기는 이어진 벽 전체가 아니라 벽 하나로 고른다',()=>{
  const i=remodel.indexOf('  moveWallHandlers = {');assert.ok(i>=0);
  const j=remodel.indexOf('    pick: (id, opId) =>',i);assert.ok(j>i); // set 안에서 (글자 수 대신 다음 처리기 앞까지)
  assert.match(remodel.slice(i,j),/viewer\.setWallPick\(!!on, kind === "op" \? false : "one"\)/);
});
