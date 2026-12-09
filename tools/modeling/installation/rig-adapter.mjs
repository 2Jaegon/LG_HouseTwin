import * as T from '../viewer/node_modules/three/build/three.module.js';
import {createDrawerContactGuard} from './self-collision.mjs';
import {createCabinetSweepGuard} from './cabinet-motion-guard.mjs';
// Existing door controllers/clips stay authoritative for visualization only.
export function attachRig(root,clips,motion,module,row){
 const kimchi=row.category==='kimchi-refrigerators',native=kimchi?module.createKimchiController(root,clips,motion):module[row.factory](root,motion),values={},controls=[];
 const doors=kimchi?motion.nodes:(motion.hinges||{[motion.door.node]:motion.door}),drawers=kimchi?{}:motion.drawers||{};
 for(const[id,d]of Object.entries(doors)){values[id]=0;controls.push({id,kind:kimchi?d.kind:'rotation',max:kimchi?(d.kind==='translation'?d.travel_mm:d.max_deg):d.max_deg,official_max_deg:d.official_max_deg??null,parent:d.parent??null,label:id});}
 for(const[id,d]of Object.entries(drawers)){values[id]=0;controls.push({id,kind:'translation',max:d.travel_mm,official_max_deg:null,parent:d.parent_door??d.parent??null,label:id});}
 const motionSafety={version:'drawer-contact-20261208-v1',scope:'rendered drawer/door geometry only; not real hinge/travel or installation approval',by_control:{}};let contactGuard,cabinetGuard;
 const nativeDrawer=(id,f)=>kimchi?native.set(id,f):native.setDrawer(id,f);
 function syncNative(){const s=native.snapshot?.()||{},v=s.values||native.values;for(const c of controls){if(v&&c.id in v)values[c.id]=v[c.id];else if(c.kind==='rotation'&&s.doors?.[c.id]!=null)values[c.id]=s.doors[c.id]/c.max;else if(c.kind==='translation'&&s.drawers?.[c.id]!=null)values[c.id]=s.drawers[c.id];}}
 function rawDoor(id,f){const c=controls.find(c=>c.id===id),actual=kimchi?native.set(id,f):motion.hinges?native.setDoor(id,f*c.max):native.setDoor(f*c.max);values[id]=typeof actual==='number'?(kimchi?actual:actual/c.max):f;syncNative();root.updateMatrixWorld(true);return values[id];}
 function rawDrawer(id,f){const actual=nativeDrawer(id,f);values[id]=typeof actual==='number'?actual:f;syncNative();root.updateMatrixWorld(true);return values[id];}
 function blocked(id,f,reason){const c=controls.find(c=>c.id===id);if(c.kind==='rotation')rawDoor(id,0);else rawDrawer(id,0);cabinetGuard.state.by_control[id]={limited:true,reason,requested_fraction:f,accepted_fraction:0,requested_amount:f*c.max,accepted_amount:0,unit:c.kind==='rotation'?'deg':'mm',physical_installation:'needs_verification'};return 0;}
 function retract(){for(const c of controls.filter(c=>c.kind==='translation')){nativeDrawer(c.id,0);values[c.id]=0;}for(const id of Object.keys(motionSafety.by_control))delete motionSafety.by_control[id];}
 function openMain(){for(const c of controls.filter(c=>c.kind==='rotation'&&!c.parent)){const cap=cabinetGuard?.state.by_control[c.id];if(cap&&cap.requested_fraction===1&&Math.abs(cap.accepted_fraction-values[c.id])<1e-8)continue;set(c.id,1);}}
 function set(id,f){if(!Number.isFinite(f))throw Error('Finite control value required');f=T.MathUtils.clamp(f,0,1);const c=controls.find(c=>c.id===id);if(!c)throw Error('Unknown control '+id);let actual;
  if(f>0)for(const parent of[motion.nodes?.[id]?.requires_door,motion.nodes?.[id]?.requires_cover].filter(Boolean)){set(parent,1);if(values[parent]<1-1e-8)return blocked(id,f,'cabinet_limited_required_door_or_cover');}
  if(c.kind==='translation'){
   if(!kimchi&&f>0){openMain();const d=drawers[id],parent=d.parent;if(parent&&parent in drawers){set(parent,1);if((values[parent]||0)<(d.minimum_parent_fraction??0)){nativeDrawer(id,0);values[id]=0;motionSafety.by_control[id]={limited:true,requested_fraction:f,fraction:0,reason:'parent drawer stopped before contact; child interlock retained',physical_installation:'needs_verification'};return 0;}}}
   const d=drawers[id]||motion.nodes?.[id]||{};
   if(f>0){for(const parent of[d.requires_door,d.requires_cover].filter(Boolean)){set(parent,1);if(values[parent]<1-1e-8)return blocked(id,f,'cabinet_limited_required_door_or_cover');}
    const implicit='door_'+(id.includes('_upper_')?'upper':'lower')+'_'+(id.includes('_left_')?'left':'right'),door=d.parent_door||motion.door?.node||(implicit in values?implicit:null);
    if(door&&Number.isFinite(d.minimum_door_open_deg)&&(values[door]||0)*controls.find(x=>x.id===door).max<d.minimum_door_open_deg-1e-7)return blocked(id,f,'cabinet_limited_required_door');}
   const from=values[id]||0;if(f>from&&contactGuard){const node=root.getObjectByName(id),start=node.getWorldPosition(new T.Vector3());nativeDrawer(id,f);root.updateMatrixWorld(true);const delta=node.getWorldPosition(new T.Vector3()).sub(start);nativeDrawer(id,from);root.updateMatrixWorld(true);const limited=contactGuard.limit(id,from,f,delta);f=limited.fraction;if(limited.limited)motionSafety.by_control[id]=limited;else delete motionSafety.by_control[id];}
   else delete motionSafety.by_control[id];actual=cabinetGuard?.active()?cabinetGuard.limit(id,from,f,v=>rawDrawer(id,v)):rawDrawer(id,f);
  }else{if(Math.abs((values[id]||0)-f)>1e-9)retract();if(f<(values[id]||0))for(const child of controls.filter(x=>x.parent===id))if(values[child.id])set(child.id,0);const from=values[id]||0;actual=cabinetGuard?.active()?cabinetGuard.limit(id,from,f,v=>rawDoor(id,v)):rawDoor(id,f);}
  values[id]=typeof actual==='number'?actual:f;
  if(row.controller_semantics==='integrated_nodes_v1'){const snapshot=native.snapshot().values;for(const key of Object.keys(values))values[key]=snapshot[key]??values[key];}
  root.updateMatrixWorld(true);return values[id];}
 function reset(){if(cabinetGuard?.active()){retract();const depth=id=>{let n=root.getObjectByName(id),d=0;while(n.parent){d++;n=n.parent;}return d;};for(const c of controls.filter(c=>c.kind==='rotation').sort((a,b)=>depth(b.id)-depth(a.id)))set(c.id,0);if(Object.values(values).some(v=>v>1e-7))return;}native.reset();for(const id of Object.keys(values))values[id]=0;for(const id of Object.keys(motionSafety.by_control))delete motionSafety.by_control[id];root.updateMatrixWorld(true);}
 function all(f){if(f===0){reset();return;}openMain();for(const c of controls.filter(c=>c.kind==='translation'))set(c.id,f);}
 reset();const rest=new T.Box3().setFromObject(root,true);const baseBounds={min:rest.min.toArray(),max:rest.max.toArray()};
 contactGuard=createDrawerContactGuard(root,controls);
 cabinetGuard=createCabinetSweepGuard(root,controls,motion,clips);
 function sampleLocalMatrix(id,f){const c=controls.find(c=>c.id===id);if(c.kind==='translation'){for(const door of controls.filter(x=>x.kind==='rotation'&&!x.parent))rawDoor(door.id,1);const d=drawers[id]||motion.nodes?.[id]||{};for(const p of[d.requires_door,d.requires_cover].filter(Boolean))rawDoor(p,1);if(d.parent&&drawers[d.parent])rawDrawer(d.parent,1);rawDrawer(id,f);}else rawDoor(id,f);const node=root.getObjectByName(id);node.updateMatrix();return node.matrix.clone();}
 function cabinetEnvelope(){const saved=cabinetGuard.active();retract();native.reset();for(const id of Object.keys(values))values[id]=0;root.updateMatrixWorld(true);const out=cabinetGuard.envelope(sampleLocalMatrix);native.reset();for(const id of Object.keys(values))values[id]=0;root.updateMatrixWorld(true);return out;}
 return{root,native,values,controls,baseBounds,motionSafety,cabinetSafety:cabinetGuard.state,setCabinetEnvironment:cabinetGuard.environment,cabinetEnvelope,set,all,reset,dispose:()=>native.dispose(),update:dt=>native.update?.(dt),accessories:v=>native.accessories?.(v)};
}
export function applyLayoutToRig(rig,layout){
 if(!layout.placement)return{applied:false,reason:'needs_verification'};
 const b=rig.baseBounds,p=layout.placement;
 rig.root.rotation.set(0,0,0);rig.root.scale.set(1,1,1);
 rig.root.position.set(-(b.min[0]+b.max[0])/2,p.product_center_mm[1]/1000-b.min[1],p.product_rear_from_inside_back_mm/1000-b.min[2]);rig.root.updateMatrixWorld(true);
 return{applied:true,translation_m:rig.root.position.toArray(),closed_world_rear_mm:(b.min[2]+rig.root.position.z)*1000,closed_world_floor_mm:(b.min[1]+rig.root.position.y)*1000,world_units:'m',source_units:'mm',no_mesh_scaling:true};
}
export function localSnapshot(rig){const out={};rig.root.traverse(o=>{if(o!==rig.root)out[o.name]=[...o.position.toArray(),...o.quaternion.toArray(),...o.scale.toArray()];});return out;}
