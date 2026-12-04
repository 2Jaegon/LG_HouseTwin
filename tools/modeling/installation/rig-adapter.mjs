import * as T from '../viewer/node_modules/three/build/three.module.js';
// Existing door controllers/clips stay authoritative for visualization only.
export function attachRig(root,clips,motion,module,row){
 const kimchi=row.category==='kimchi-refrigerators',native=kimchi?module.createKimchiController(root,clips,motion):module[row.factory](root,motion),values={},controls=[];
 const doors=kimchi?motion.nodes:(motion.hinges||{[motion.door.node]:motion.door}),drawers=kimchi?{}:motion.drawers||{};
 for(const[id,d]of Object.entries(doors)){values[id]=0;controls.push({id,kind:kimchi?d.kind:'rotation',max:kimchi?(d.kind==='translation'?d.travel_mm:d.max_deg):d.max_deg,official_max_deg:d.official_max_deg??null,parent:d.parent??null,label:id});}
 for(const[id,d]of Object.entries(drawers)){values[id]=0;controls.push({id,kind:'translation',max:d.travel_mm,official_max_deg:null,parent:d.parent_door??d.parent??null,label:id});}
 function openMain(){for(const c of controls.filter(c=>c.kind==='rotation'&&!c.parent))set(c.id,1);}
 function set(id,f){if(!Number.isFinite(f))throw Error('Finite control value required');f=T.MathUtils.clamp(f,0,1);const c=controls.find(c=>c.id===id);if(!c)throw Error('Unknown control '+id);let actual;
  if(kimchi)actual=native.set(id,f);
  else if(id in drawers){if(f>0){openMain();const parent=drawers[id].parent;if(parent&&parent in drawers)set(parent,1);}actual=native.setDrawer(id,f);}
  else actual=motion.hinges?native.setDoor(id,f*c.max):native.setDoor(f*c.max);
  values[id]=typeof actual==='number'?(c.kind==='rotation'&&!kimchi?actual/c.max:actual):f;root.updateMatrixWorld(true);return values[id];}
 function reset(){native.reset();for(const id of Object.keys(values))values[id]=0;root.updateMatrixWorld(true);}
 function all(f){if(f===0){reset();return;}openMain();for(const c of controls.filter(c=>c.kind==='translation'))set(c.id,f);}
 reset();const rest=new T.Box3().setFromObject(root,true);const baseBounds={min:rest.min.toArray(),max:rest.max.toArray()};
 return{root,native,values,controls,baseBounds,set,all,reset,dispose:()=>native.dispose(),update:dt=>native.update?.(dt),accessories:v=>native.accessories?.(v)};
}
export function applyLayoutToRig(rig,layout){
 if(!layout.placement)return{applied:false,reason:'needs_verification'};
 const b=rig.baseBounds,p=layout.placement;
 rig.root.rotation.set(0,0,0);rig.root.scale.set(1,1,1);
 rig.root.position.set(-(b.min[0]+b.max[0])/2,p.product_center_mm[1]/1000-b.min[1],p.product_rear_from_inside_back_mm/1000-b.min[2]);rig.root.updateMatrixWorld(true);
 return{applied:true,translation_m:rig.root.position.toArray(),closed_world_rear_mm:(b.min[2]+rig.root.position.z)*1000,closed_world_floor_mm:(b.min[1]+rig.root.position.y)*1000,world_units:'m',source_units:'mm',no_mesh_scaling:true};
}
export function localSnapshot(rig){const out={};rig.root.traverse(o=>{if(o!==rig.root)out[o.name]=[...o.position.toArray(),...o.quaternion.toArray(),...o.scale.toArray()];});return out;}
