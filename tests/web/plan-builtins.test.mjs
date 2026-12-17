import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import vm from 'node:vm';
import * as THREE from '../../apps/web/vendor/three/three.module.min.js';

const src=await readFile(new URL('../../apps/web/js/planbuiltins.js',import.meta.url),'utf8');
const build=vm.runInNewContext(src.replace(/^import .*;$/gm,'').replace('export function','function')+';builtinFurniture',{THREE});
const parts=[{key:'door_1',size:[.596,2.3,.018],center:[-.3,1.2,-.3],material:'white'},
  {key:'door_2',size:[.596,2.3,.018],center:[.3,1.2,-.3],material:'white'},
  {key:'top_finish',size:[1.2,.02,.6],center:[0,2.39,0],material:'white'}];

test('built-in parts are one independently selectable furniture group with unchanged local geometry',()=>{
  const g=build(parts);assert.ok(g.isGroup);assert.equal(g.children.length,3);
  g.children.forEach((mesh,i)=>{
    assert.deepEqual(mesh.position.toArray(),parts[i].center);
    assert.deepEqual(mesh.scale.toArray(),parts[i].size);
    assert.equal(mesh.userData.builtinPart,parts[i].key);
    assert.equal(mesh.userData.shared,true);
  });
  assert.notEqual(g.children[0].material,g.children[1].material);
});

test('furnish uses the common parts instead of fetching or fitting a generic wardrobe',async()=>{
  const source=await readFile(new URL('../../apps/web/js/room3d.js',import.meta.url),'utf8');
  const fn=source.slice(source.indexOf('export function furnish('),source.indexOf('\nconst COOKTOP_MAX_M')).replace('export function','function');
  const calls=[];const furnish=vm.runInNewContext(fn+';furnish',{THREE,builtinFurniture:build,lookOf:()=> 'storage',sharesTop:()=>false,COOKTOP_MAX_M:.2,
    furnitureTemplate:()=>{calls.push('generic');return Promise.resolve(null)},tintFurniture(){},Promise});
  const group=new THREE.Group(),box=new THREE.Mesh(new THREE.BoxGeometry(1,1,1),new THREE.MeshStandardMaterial());
  box.name='builtin:a';box.userData={kind:'object',category:'storage',builtin_parts:parts};box.scale.set(1.2,2.4,.6);box.position.set(2,1.2,1);group.add(box);
  furnish(group,()=>true);await new Promise(resolve=>setImmediate(resolve));
  assert.deepEqual(calls,[]);assert.equal(group.children.length,2);
  const fitted=group.children[1];assert.equal(fitted.userData.objectId,'builtin:a');assert.equal(fitted.children.length,3);
  fitted.children.forEach(mesh=>{assert.equal(mesh.name,'builtin:a');assert.equal(mesh.userData.kind,'object')});
  assert.deepEqual(fitted.position.toArray(),[2,0,1]);assert.equal(box.material.visible,false);
});

test('a stale GLB generation never appends the built-in after the view is replaced',async()=>{
  const source=await readFile(new URL('../../apps/web/js/room3d.js',import.meta.url),'utf8');
  const fn=source.slice(source.indexOf('export function furnish('),source.indexOf('\nconst COOKTOP_MAX_M')).replace('export function','function');
  const furnish=vm.runInNewContext(fn+';furnish',{THREE,builtinFurniture:build,lookOf:()=> 'storage',COOKTOP_MAX_M:.2,Promise});
  const g=new THREE.Group(),box=new THREE.Mesh();box.userData={kind:'object',category:'storage',builtin_parts:parts};g.add(box);
  furnish(g,()=>false);await new Promise(resolve=>setImmediate(resolve));assert.equal(g.children.length,1);
});
