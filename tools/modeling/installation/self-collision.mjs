// Exact rendered triangle-surface crossings, not a physical installation verdict.
import * as T from '../viewer/node_modules/three/build/three.module.js';
const cache=new WeakMap(),boxOf=(a,b,c)=>new T.Box3().setFromPoints([a,b,c]);
function tree(tris){const box=new T.Box3();for(const t of tris)box.union(t.box);if(tris.length<=12)return {box,tris};const size=box.getSize(new T.Vector3()),axis=size.x>=size.y&&size.x>=size.z?'x':size.y>=size.z?'y':'z';tris.sort((a,b)=>a.center[axis]-b.center[axis]);const mid=tris.length>>1;return {box,left:tree(tris.slice(0,mid)),right:tree(tris.slice(mid))};}
function geometryData(g){if(cache.has(g))return cache.get(g);const p=g.getAttribute('position'),idx=g.index,triangles=[];for(let i=0;i<(idx?idx.count:p.count);i+=3){const v=[0,1,2].map(j=>new T.Vector3().fromBufferAttribute(p,idx?idx.getX(i+j):i+j)),box=boxOf(...v);triangles.push({v,box,center:box.getCenter(new T.Vector3()),index:i/3});}const result={triangles,tree:tree([...triangles])};cache.set(g,result);return result;}
function crossing(a,b){const na=new T.Triangle(...a).getNormal(new T.Vector3()),nb=new T.Triangle(...b).getNormal(new T.Vector3());if(new T.Vector3().crossVectors(na,nb).lengthSq()<1e-12)return null;
 for(const [edge,face] of [[a,b],[b,a]])for(let i=0;i<3;i++){const start=edge[i],delta=edge[(i+1)%3].clone().sub(start),len=delta.length();if(len<1e-9)continue;const hit=new T.Ray(start,delta.multiplyScalar(1/len)).intersectTriangle(...face,false,new T.Vector3());if(!hit)continue;const distance=hit.distanceTo(start),bary=new T.Triangle(...face).getBarycoord(hit,new T.Vector3());if(distance>1e-7&&distance<len-1e-7&&bary&&Math.min(bary.x,bary.y,bary.z)>1e-7)return hit;}return null;}
export function meshCrossing(moving,fixed){if(moving===fixed)return null;const a=geometryData(moving.geometry),b=geometryData(fixed.geometry),matrix=new T.Matrix4().copy(fixed.matrixWorld).invert().multiply(moving.matrixWorld),whole=a.tree.box.clone().applyMatrix4(matrix);if(!whole.intersectsBox(b.tree.box))return null;
 for(const ta of a.triangles){const v=ta.v.map(p=>p.clone().applyMatrix4(matrix)),box=boxOf(...v),pending=[b.tree];while(pending.length){const node=pending.pop();if(!node.box.intersectsBox(box))continue;if(!node.tris){pending.push(node.left,node.right);continue;}for(const tb of node.tris){if(!tb.box.intersectsBox(box))continue;const point=crossing(v,tb.v);if(point)return {moving_mesh:moving.name,fixed_mesh:fixed.name,moving_triangle:ta.index,fixed_triangle:tb.index,point_model_m:point.applyMatrix4(fixed.matrixWorld).toArray(),method:'noncoplanar triangle edge crosses strict triangle interior',physical_installation:'needs_verification'};}}}return null;}
export function groupCrossing(moving,fixed){const aa=[],bb=[];moving.traverse(n=>{if(n.isMesh)aa.push(n);});fixed.traverse(n=>{if(n.isMesh&&!aa.includes(n))bb.push(n);});for(const a of aa){const ab=new T.Box3().setFromObject(a,true);for(const b of bb){if(!ab.intersectsBox(new T.Box3().setFromObject(b,true)))continue;const witness=meshCrossing(a,b);if(witness)return witness;}}return null;}

// Continuous SAT for a linearly translating triangle against a fixed triangle.
// Includes coplanar separating axes. This checks the entire interval, not samples.
function sweepTriangle(a,b,delta,limit=1){
 const ea=[a[1].clone().sub(a[0]),a[2].clone().sub(a[1]),a[0].clone().sub(a[2])],eb=[b[1].clone().sub(b[0]),b[2].clone().sub(b[1]),b[0].clone().sub(b[2])],na=new T.Vector3().crossVectors(ea[0],ea[1]),nb=new T.Vector3().crossVectors(eb[0],eb[1]);
 if(na.lengthSq()<1e-24||nb.lengthSq()<1e-24)return null;
 const axes=[na,nb];for(const x of ea)for(const y of eb)axes.push(new T.Vector3().crossVectors(x,y));for(const x of ea)axes.push(new T.Vector3().crossVectors(na,x));for(const y of eb)axes.push(new T.Vector3().crossVectors(nb,y));
 let enter=0,exit=limit;
 for(const axis of axes){if(axis.lengthSq()<1e-22)continue;axis.normalize();const ap=a.map(v=>v.dot(axis)),bp=b.map(v=>v.dot(axis)),amin=Math.min(...ap),amax=Math.max(...ap),bmin=Math.min(...bp),bmax=Math.max(...bp),speed=delta.dot(axis),eps=1e-10;
  if(Math.abs(speed)<1e-14){if(amax<bmin-eps||amin>bmax+eps)return null;continue;}
  const lo=(bmin-eps-amax)/speed,hi=(bmax+eps-amin)/speed;enter=Math.max(enter,Math.min(lo,hi));exit=Math.min(exit,Math.max(lo,hi));if(enter>exit+1e-12)return null;
 }
 return enter<=limit&&exit>=0?Math.max(0,enter):null;
}
export function meshTranslationContact(moving,fixed,worldDelta,maximum=1){
 if(moving===fixed||worldDelta.lengthSq()<1e-24)return null;
 const a=geometryData(moving.geometry),b=geometryData(fixed.geometry),inverse=new T.Matrix4().copy(fixed.matrixWorld).invert(),matrix=inverse.clone().multiply(moving.matrixWorld),delta=worldDelta.clone().applyMatrix3(new T.Matrix3().setFromMatrix4(inverse));
 const start=a.tree.box.clone().applyMatrix4(matrix),whole=start.clone().union(start.clone().translate(delta.clone().multiplyScalar(maximum)));if(!whole.intersectsBox(b.tree.box))return null;
 let earliest=maximum,witness=null;
 for(const ta of a.triangles){const v=ta.v.map(p=>p.clone().applyMatrix4(matrix)),startBox=boxOf(...v),swept=startBox.clone().union(startBox.clone().translate(delta.clone().multiplyScalar(earliest))),pending=[b.tree];
  while(pending.length){const node=pending.pop();if(!node.box.intersectsBox(swept))continue;if(!node.tris){pending.push(node.left,node.right);continue;}
   for(const tb of node.tris){if(!tb.box.intersectsBox(swept))continue;const t=sweepTriangle(v,tb.v,delta,earliest);if(t!==null&&(!witness||t<earliest)){earliest=t;witness={contact_fraction:t,moving_mesh:moving.name,fixed_mesh:fixed.name,moving_triangle:ta.index,fixed_triangle:tb.index,method:'continuous translating-triangle SAT with BVH broad phase',scope:'rendered_mesh_contact_only_not_manufacturer_travel'};if(t<=1e-10)return witness;}}
  }
 }
 return witness;
}
export function createDrawerContactGuard(root,controls,{visualMarginMm=.5}={}){
 const translations=controls.filter(c=>c.kind==='translation'),movingNodes=translations.map(c=>root.getObjectByName(c.id)),movingMeshes=new Set();for(const n of movingNodes)n.traverse(o=>{if(o.isMesh)movingMeshes.add(o);});
 const fixedMeshes=new Set();for(const c of controls.filter(c=>c.kind==='rotation'))root.getObjectByName(c.id).traverse(o=>{if(o.isMesh&&!movingMeshes.has(o))fixedMeshes.add(o);});
 function limit(id,from,requested,worldDelta){
  if(requested<=from||!worldDelta||worldDelta.lengthSq()<1e-24)return{fraction:requested,limited:false};
  const node=root.getObjectByName(id);root.updateMatrixWorld(true);const delta=worldDelta.clone(),length=delta.length(),meshes=[];node.traverse(o=>{if(o.isMesh)meshes.push(o);});
  let first=1,hit=null;for(const mesh of meshes)for(const fixed of fixedMeshes){const contact=meshTranslationContact(mesh,fixed,delta,first);if(contact&&(!hit||contact.contact_fraction<first)){first=contact.contact_fraction;hit=contact;}}
  if(!hit)return{fraction:requested,limited:false};
  const t=Math.max(0,first-visualMarginMm/1000/length);return{fraction:from+(requested-from)*t,limited:true,requested_fraction:requested,contact:hit,visual_margin_mm:visualMarginMm,margin_status:'software_visual_separation_not_physical_installation_clearance',physical_installation:'needs_verification'};
 }
 return {limit};
}
