import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import {Matrix4,Vector3,Quaternion,Box3} from '../../apps/web/vendor/three/three.module.min.js';

const root=new URL('../../',import.meta.url);
const catalog=JSON.parse(fs.readFileSync(new URL('data/doors/doors.json',root),'utf8'));
const mapping=JSON.parse(fs.readFileSync(new URL('data/doors/node_mapping.json',root),'utf8'));
const web=new URL('apps/web/',root);
for(const m of catalog.models) test(`${m.id}: 실제 GLB 노드·정점 범위가 문 판정 카탈로그와 같다`,()=>{
  const buf=fs.readFileSync(new URL(m.glb,web));
  assert.equal(buf.toString('ascii',0,4),'glTF');assert.equal(buf.readUInt32LE(4),2);
  assert.equal(buf.readUInt32LE(8),buf.length);
  const size=buf.readUInt32LE(12), doc=JSON.parse(buf.toString('utf8',20,20+size));
  const binStart=20+size+8;
  const nodes=new Map(doc.nodes.map((n,i)=>[n.name,{...n,index:i}]));
  const anchor=nodes.get('DoorAnchor'), leaf=nodes.get('Leaf'), geom=nodes.get('LeafGeom');
  assert.ok(anchor && leaf && geom);
  assert.ok(leaf.children.includes(geom.index));
  assert.equal(anchor.translation,undefined);assert.equal(anchor.rotation,undefined);assert.equal(anchor.scale,undefined);
  assert.deepEqual(m.operations,mapping.models[m.id].operations);
  const tree=i=>{ const n=doc.nodes[i];return {name:n.name,...(n.children?.length?{children:n.children.map(tree)}:{}),...(n.mesh!=null?{mesh:true}:{})}; };
  assert.deepEqual(tree(anchor.index),mapping.models[m.id].tree);
  for(const name of ['Frame','Rail','SidePanel']) if(nodes.has(name)) assert.ok(!leaf.children.includes(nodes.get(name).index),`${name}는 고정 노드`);
  const boxes=new Map();
  function walk(i,parent) {
    const n=doc.nodes[i], local=n.matrix?new Matrix4().fromArray(n.matrix):new Matrix4().compose(new Vector3().fromArray(n.translation || [0,0,0]),new Quaternion().fromArray(n.rotation || [0,0,0,1]),new Vector3().fromArray(n.scale || [1,1,1]));
    const world=parent.clone().multiply(local), box=new Box3();
    if(n.mesh!=null) for(const primitive of doc.meshes[n.mesh].primitives) {
      const a=doc.accessors[primitive.attributes.POSITION],v=doc.bufferViews[a.bufferView];
      assert.equal(a.componentType,5126);assert.equal(a.type,'VEC3');
      const localBox=new Box3();
      for(let j=0;j<a.count;j++) {
        const off=binStart+(v.byteOffset || 0)+(a.byteOffset || 0)+j*(v.byteStride || 12);
        const pt=new Vector3(buf.readFloatLE(off),buf.readFloatLE(off+4),buf.readFloatLE(off+8));
        localBox.expandByPoint(pt);box.expandByPoint(pt.applyMatrix4(world));
      }
      for(let k=0;k<3;k++){assert.ok(Math.abs(localBox.min.getComponent(k)-a.min[k])<1e-6);assert.ok(Math.abs(localBox.max.getComponent(k)-a.max[k])<1e-6);}
    }
    for(const child of n.children || []) box.union(walk(child,world));
    boxes.set(n.name,box);return box;
  }
  walk(anchor.index,new Matrix4());
  for(const p of [...m.moving,...(m.fixed || [])]) {
    const b=boxes.get(p.name);assert.ok(b,p.name);
    for(const [axis,k] of [['x',0],['y',1],['z',2]]) for(const [idx,end] of [[0,b.min],[1,b.max]]) assert.ok(Math.abs(end.getComponent(k)*1000-p[axis][idx])<0.1,`${m.id} ${p.name}.${axis}[${idx}]`);
  }
  assert.equal(m.hardware_max.angle_deg,null);assert.equal(m.hardware_max.travel_mm,null);
  assert.equal(fs.readFileSync(new URL(m.thumb,web)).toString('ascii',8,12),'WEBP');
  assert.ok(!doc.buffers.some(b=>b.uri));assert.ok(!(doc.images || []).some(i=>i.uri));
});
