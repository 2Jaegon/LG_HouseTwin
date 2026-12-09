// Per-model source-seam display reconstruction; no manufacturer hinge law.
import * as T from '../viewer/node_modules/three/build/three.module.js';
export function referencePose(h,degrees){
 const a=T.MathUtils.clamp(degrees,0,h.max_deg),r=h.reference_pose,t=a/h.max_deg,yaw=h.sign*a*Math.PI/180;
 if(!r)throw Error('Missing per-SKU reviewed pose');
 const d=new T.Vector3(...r.virtual_origin_offset_glb_mm).multiplyScalar(.001),rot=d.clone().applyAxisAngle(new T.Vector3(0,1,0),yaw),p=new T.Vector3(...h.closed_position_glb_m).add(d).sub(rot);
 p.x-=h.sign*r.inward_peak_mm*.001*Math.sin(Math.PI*t);p.z+=(r.forward_peak_mm*Math.sin(Math.PI*t)+(r.forward_endpoint_mm??0)*t*t*(3-2*t))*.001;
 return{degrees:a,yaw,position:p.toArray()};
}
export function createReferencePoseController(root,spec,original){
 const native=original(root,spec),api={...native};
 function sync(){const state=native.snapshot();for(const[id,h]of Object.entries(spec.hinges)){if(!h.reference_pose)continue;const pose=referencePose(h,state.doors[id]??0),n=root.getObjectByName(id);n.position.set(...pose.position);n.rotation.set(0,pose.yaw,0);}root.updateMatrixWorld(true);}
 for(const name of ['setDoor','update','reset','openAll','closeAll','openMagic'])if(native[name])api[name]=(...args)=>{const v=native[name](...args);sync();return v;};
 api.snapshot=()=>({...native.snapshot(),motion_revision:spec.motion_usage?.revision||'remaining14-photo-20261208-v4',physical_kinematics:'needs_verification'});sync();return api;
}
