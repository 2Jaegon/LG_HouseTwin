import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import vm from 'node:vm';
import * as THREE from '../../apps/web/vendor/three/three.module.min.js';

const src=await readFile(new URL('../../apps/web/js/planbuiltins.js',import.meta.url),'utf8');
const mats=new Map();
const finishMat=(f,role)=>{const k=role+f.id;if(!mats.has(k)){const m=new THREE.MeshStandardMaterial({color:f.hex});m.name=role;mats.set(k,m);}return mats.get(k);};
const build=vm.runInNewContext(src.replace(/^import .*;$/gm,'').replaceAll('export ','')+';builtinFurniture',{THREE,finishMat,JSON,Map,Math,Float32Array});
const parts=[{key:'door_1',size:[.596,2.3,.018],center:[-.3,1.2,-.3],material:'white'},
  {key:'door_2',size:[.596,2.3,.018],center:[.3,1.2,-.3],material:'white'},
  {key:'handle_1',size:[.012,.8,.012],center:[-.05,1,-.28],material:'metal'},
  {key:'gap',size:[1.2,2.3,.002],center:[0,1.2,-.32],material:'gap'}];
const design={front:{id:'walnut',hex:'#6E4C34',kind:'wood'},metal:{id:'brass',hex:'#B79A63',kind:'metal'}};
const box=(m)=>{m.geometry.computeBoundingBox();return m.geometry.boundingBox;};
const close=(a,b)=>a.forEach((v,i)=>assert.ok(Math.abs(v-b[i])<1e-6,`${a} != ${b}`));
const part=(g,name)=>g.children.find((m)=>m.userData.builtinPart===name);

test('같은 재질의 부재는 한 덩어리로 그리고 크기와 자리는 서버 값 그대로다',()=>{
  const g=build(parts,design);assert.ok(g.isGroup);
  assert.deepEqual(g.children.map((m)=>m.userData.builtinPart).sort(),['gap','metal','white']);
  const b=box(part(g,'white'));
  close(b.min.toArray(),[-.598,.05,-.309]);close(b.max.toArray(),[.598,2.35,-.291]);
  g.children.forEach((m)=>assert.equal(m.userData.shared,true)); // 다른 장과 같이 쓰는 모양·재질이라 화면을 다시 그려도 버리지 않는다
});

test('고른 마감이 문과 손잡이에 따로 입혀진다',()=>{
  const g=build(parts,design);
  assert.equal('#'+part(g,'white').material.color.getHexString().toUpperCase(),'#6E4C34');
  assert.equal('#'+part(g,'metal').material.color.getHexString().toUpperCase(),'#B79A63');
  assert.notEqual(part(g,'gap').material,part(g,'white').material);
});

test('디자인 정보가 없는 예전 3D 파일도 그려진다',()=>assert.equal(build(parts).children.length,3));

test('세로 살은 문 너비 안에서 앞으로 나온 줄로 그린다',()=>{
  const rib={key:'rib_1',size:[.5,2.3,.007],center:[0,1.2,0],material:'white',ribs:10};
  const geo=part(build([rib]),'white').geometry,b=box({geometry:geo});
  close(b.min.toArray(),[-.25,.05,-.0035]);close(b.max.toArray(),[.25,2.35,.0035]);
  const fronts=new Set();const p=geo.attributes.position,n=geo.attributes.normal;
  for(let i=0;i<p.count;i++)if(n.getZ(i)>.99)fronts.add(Math.floor((p.getX(i)+.25)/.05+1e-6));
  assert.equal(fronts.size,10);
});

test('나뭇결은 늘어나지 않고 실제 크기로 흐르고, 문마다 자리가 다르다',()=>{
  const uv=part(build(parts,design),'white').geometry.attributes.uv,us=[...uv.array].filter((_,i)=>i%2);
  const one=us.slice(0,36),two=us.slice(36); // 상자 하나 = 꼭짓점 36개
  const side=one.slice(0,6); // 앞면
  assert.ok(Math.abs(Math.max(...side)-Math.min(...side)-2.3/.6)<1e-4); // 0.6 m마다 무늬 한 번
  assert.notEqual(Math.max(...one),Math.max(...two));
});

const source=await readFile(new URL('../../apps/web/js/room3d.js',import.meta.url),'utf8');
const body=source.slice(source.indexOf('export function swapCloset('),source.indexOf('\n/** 맞붙은 하부장 상판')).replaceAll('export function','function');
const calls=[];
const {furnish,swapCloset}=vm.runInNewContext(body+';({furnish,swapCloset})',{THREE,builtinFurniture:build,lookOf:()=>'storage',sharesTop:()=>false,COOKTOP_MAX_M:.2,
  furnitureTemplate:()=>{calls.push('generic');return Promise.resolve(null)},tintFurniture(){},Promise});
const scene=()=>{
  const group=new THREE.Group(),b=new THREE.Mesh(new THREE.BoxGeometry(1,1,1),new THREE.MeshStandardMaterial());
  b.name='builtin:a';b.userData={kind:'object',category:'storage',builtin_parts:parts};b.scale.set(1.2,2.4,.6);b.position.set(2,1.2,1);group.add(b);
  return {group,b};
};
const tick=()=>new Promise(resolve=>setImmediate(resolve));

test('furnish uses the common parts instead of fetching or fitting a generic wardrobe',async()=>{
  const {group,b}=scene();
  furnish(group,()=>true);await tick();
  assert.deepEqual(calls,[]);assert.equal(group.children.length,2);
  const fitted=group.children[1];assert.equal(fitted.userData.objectId,'builtin:a');
  fitted.children.forEach(mesh=>{assert.equal(mesh.name,'builtin:a');assert.equal(mesh.userData.kind,'object')});
  assert.deepEqual(fitted.position.toArray(),[2,0,1]);assert.equal(b.material.visible,false);
});

test('서버가 새로 준 디자인이 3D 파일에 든 예전 모양보다 먼저다',async()=>{
  const {group}=scene();
  furnish(group,()=>true,undefined,undefined,undefined,undefined,()=>({...design,parts:parts.slice(0,1)}));await tick();
  assert.equal(group.children[1].children.length,1);
});

test('디자인을 바꾸면 그 장만 제자리에서 바뀌고, 옮기던 만큼도 그대로다',async()=>{
  const {group,b}=scene();furnish(group,()=>true);await tick();
  group.children[1].position.x+=.4;
  assert.equal(swapCloset(b,{...design,parts:parts.slice(0,1)}),true);
  const now=group.children.filter(o=>o.userData.objectId);
  assert.equal(now.length,1);assert.equal(now[0].children.length,1);assert.equal(now[0].children[0].name,'builtin:a');
  assert.equal(now[0].position.x,2.4);
});

test('a stale GLB generation never appends the built-in after the view is replaced',async()=>{
  const {group}=scene();
  furnish(group,()=>false);await tick();assert.equal(group.children.length,1);
});
