// Photo-guided DISPLAY reconstruction only. No factory hinge geometry is claimed.
import * as T from '../viewer/node_modules/three/build/three.module.js';
export function reconstructedPose(h,degrees){
 const a=Math.min(h.max_deg,Math.max(0,degrees)),t=a/h.max_deg,r=h.display_revision;
 if(!r)throw Error('Missing reviewed display reconstruction');
 const yaw=h.sign*a*Math.PI/180,d=new T.Vector3(...r.virtual_origin_offset_glb_mm).multiplyScalar(.001),rotated=d.clone().applyAxisAngle(new T.Vector3(0,1,0),yaw);
 const p=new T.Vector3(...h.closed_position_glb_m).add(d).sub(rotated);
 p.x-=h.sign*r.retained_inward_peak_mm*.001*Math.sin(Math.PI*t);
 p.z+=r.retained_forward_peak_mm*.001*Math.sin(Math.PI*t);
 return{degrees:a,yaw,position:p.toArray()};
}
export function createDisplayRevision(root,spec,createOriginal){
 const base=createOriginal(root,spec);
 function sync(){const state=base.snapshot();for(const[id,h]of Object.entries(spec.hinges)){if(!h.display_revision)continue;const n=root.getObjectByName(id),p=reconstructedPose(h,state.doors[id]||0);n.position.set(...p.position);n.rotation.set(0,p.yaw,0);}root.updateMatrixWorld(true);}
 const api={...base};
 for(const method of ['setDoor','update','reset','openAll','closeAll','openMagic'])if(base[method])api[method]=(...args)=>{const result=base[method](...args);sync();return result;};
 api.snapshot=()=>({...base.snapshot(),display_revision:'photo-guided-20261208-v4',physical_kinematics:'needs_verification'});
 sync();return api;
}
