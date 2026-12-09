import * as T from '../viewer/node_modules/three/build/three.module.js';

const RAD=Math.PI/180, corners=b=>[...Array(8)].map((_,i)=>new T.Vector3(i&1?b.max.x:b.min.x,i&2?b.max.y:b.min.y,i&4?b.max.z:b.min.z));
const localBox=o=>{o.geometry.computeBoundingBox();return o.geometry.boundingBox.clone();};
function radiusTo(mesh,node){let r=Math.max(...corners(localBox(mesh)).map(p=>p.length()));for(let n=mesh;n&&n!==node;n=n.parent)r=r*Math.max(...n.scale.toArray().map(Math.abs))+n.position.length();return r;}
function clipRate(clip){if(!clip)return null;let angular=0,linear=0;
 for(const track of clip.tracks){let a=0,v=0;if(track.getInterpolation()!==T.InterpolateLinear)return null;
  for(let i=1;i<track.times.length;i++){const dt=(track.times[i]-track.times[i-1])/clip.duration;if(dt<=0)return null;
   if(track.ValueTypeName==='quaternion'){const p=new T.Quaternion().fromArray(track.values,(i-1)*4).normalize(),q=new T.Quaternion().fromArray(track.values,i*4).normalize();a=Math.max(a,p.angleTo(q)/dt);}
   else if(track.name.endsWith('.position'))v=Math.max(v,new T.Vector3().fromArray(track.values,(i-1)*3).distanceTo(new T.Vector3().fromArray(track.values,i*3))/dt);
   else if(track.name.endsWith('.scale')&&new T.Vector3().fromArray(track.values,(i-1)*3).distanceTo(new T.Vector3().fromArray(track.values,i*3))>1e-8)return null;
  }angular+=a;linear+=v;
 }return{angular:angular+1e-7,linear:linear+1e-8,basis:'serialized_linear_slerp_animation'};
}
function rateFor(c,motion,clips){
 const h=motion.hinges?.[c.id]||motion.door||motion.nodes?.[c.id];
 if(motion.nodes&&!motion.hinges)return clipRate(clips.find(x=>x.name===c.id+'_open'));
 if(c.kind==='translation')return{angular:0,linear:c.max/1000,basis:'linear_drawer_motion'};
 if(!h)return null;const angular=c.max*RAD,r=h.reference_pose,m=h.visualization_motion;
 if(r){const offset=new T.Vector3(...r.virtual_origin_offset_glb_mm).length()/1000;return{angular,linear:angular*offset+Math.PI*(Math.abs(r.inward_peak_mm)+Math.abs(r.forward_peak_mm))/1000+1.5*Math.abs(r.forward_endpoint_mm||0)/1000,basis:'analytic_reference_pose_derivative_bound'};}
 if(h.motion_path)return null; // Unknown laws fail closed rather than claiming a bound.
 return{angular,linear:Math.PI*(Math.abs(m?.inward_mm||0)/2+Math.abs(m?.forward_mm||0))/1000,basis:'analytic_fixed_or_photo_pose_derivative_bound'};
}

/** A conservative enclosure of the reconstructed animation between every input
 * value. Local mesh boxes are expanded by a translation/angular speed bound.
 * A clear interval can be skipped; a possible contact is bisected left first.
 * These software proxy boxes and margins are NOT LG installation clearances. */
export function createCabinetSweepGuard(root,controls,motion,clips,{visualMarginMm=1}={}){
 let furniture=null;const nodes=new Map(controls.map(c=>[c.id,root.getObjectByName(c.id)])),rates=new Map(controls.map(c=>[c.id,rateFor(c,motion,clips)]));
 const fold=root.getObjectByName(motion.mullion?.node||'mullion_fold'),foldAngle=motion.mullion?.fold_deg??motion.auxiliaries?.mullion_fold?.end??0,foldDeg=Math.abs(foldAngle),foldTrigger=motion.mullion?.trigger_deg||25;
 const state={version:'cabinet-interval-guard-20261209-v1',by_control:{},visual_margin_mm:visualMarginMm,margin_is_official:false,physical_installation:'needs_verification',actual_physical_sweep_verified:false};
 function environment(group){furniture=group;for(const id of Object.keys(state.by_control))delete state.by_control[id];}
 function limit(id,from,requested,apply){
  if(!furniture?.children.length||Math.abs(from-requested)<1e-12){apply(requested);return requested;}
  root.updateMatrixWorld(true);furniture.updateMatrixWorld(true);
  const c=controls.find(c=>c.id===id),node=nodes.get(id),rate=rates.get(id),panels=furniture.children.filter(x=>x.isMesh).map(x=>({name:x.name,box:new T.Box3().setFromObject(x,true)}));
  const parts=[];node.traverse(o=>{if(o.isMesh)parts.push({mesh:o,box:localBox(o),L:rate?rate.angular*radiusTo(o,node)+rate.linear:Infinity});});
  if(fold&&foldDeg&&(id==='door_upper_left'||id==='door_left'))fold.traverse(o=>{if(!o.isMesh)return;const extra=foldDeg*RAD*c.max/foldTrigger*radiusTo(o,fold),part=parts.find(p=>p.mesh===o);if(part)part.L+=extra;else parts.push({mesh:o,box:localBox(o),L:extra});});
  const scale=node.getWorldScale(new T.Vector3());if(!rate||parts.some(p=>!Number.isFinite(p.L))||scale.toArray().some(x=>Math.abs(Math.abs(x)-1)>1e-6)){apply(from);state.by_control[id]={limited:true,reason:'reconstructed_path_bound_unavailable',requested_fraction:requested,accepted_fraction:from,physical_installation:'needs_verification'};return from;}
  let tests=0,witness=null;const margin=visualMarginMm/1000,maxL=Math.max(0,...parts.map(p=>p.L));
  function walk(a,b,depth){const mid=(a+b)/2;apply(mid);root.updateMatrixWorld(true);tests++;
   let hit=null;for(const p of parts){const enclosure=p.box.clone().applyMatrix4(p.mesh.matrixWorld).expandByScalar(p.L*Math.abs(b-a)/2+margin+1e-8);for(const board of panels)if(enclosure.intersectsBox(board.box)){hit={moving_mesh:p.mesh.name,cabinet_panel:board.name};break;}if(hit)break;}
   if(!hit)return{accepted:b,clear:true};witness=hit;
   if(depth>=42||Math.abs(b-a)<1e-13)return{accepted:a,clear:false};
   const left=walk(a,mid,depth+1);if(!left.clear)return left;return walk(mid,b,depth+1);
  }
  const result=walk(from,requested,0);
  // Stay strictly inside the already certified interval, leaving room for a
  // subsequent reverse move despite floating-point/proxy boundary rounding.
  if(!result.clear)result.accepted-=Math.sign(requested-from)*Math.min(Math.abs(result.accepted-from),.1/Math.max(c.max,1));
  apply(result.accepted);root.updateMatrixWorld(true);
  if(result.clear)delete state.by_control[id];else state.by_control[id]={limited:true,reason:'cabinet_proxy_contact_prevented',requested_fraction:requested,accepted_fraction:result.accepted,requested_amount:requested*c.max,accepted_amount:result.accepted*c.max,unit:c.kind==='rotation'?'deg':'mm',contact_candidate:witness,interval_tests:tests,bound_basis:rate.basis,continuous_reconstructed_interval_enclosed:true,physical_installation:'needs_verification'};
  return result.accepted;
 }
 function envelope(sample,{segments=64}={}){
  root.updateMatrixWorld(true);const unsupported=controls.filter(c=>!rates.get(c.id));if(unsupported.length)return{status:'needs_verification',reason:'path_bound_unavailable',controls:unsupported.map(c=>c.id)};
  const controlled=new Map(controls.map(c=>[nodes.get(c.id),c]));let poses=0;
  function visit(o,moving=false){const isMoving=moving||controlled.has(o),b=new T.Box3();if(o.isMesh&&isMoving)b.union(localBox(o));for(const ch of o.children)b.union(visit(ch,isMoving));if(b.isEmpty())return b;
   const c=controlled.get(o);if(c){const rate=rates.get(c.id),radius=Math.max(...corners(b).map(p=>p.length())),L=rate.angular*radius+rate.linear,result=new T.Box3();
    for(let i=0;i<segments;i++){const matrix=sample(c.id,(i+.5)/segments);poses++;result.union(b.clone().applyMatrix4(matrix).expandByScalar(L/(2*segments)+1e-8));}return result;
   }
   if(o===fold&&foldDeg){const result=new T.Box3(),radius=Math.max(...corners(b).map(p=>p.length()));for(let i=0;i<segments;i++){const q=new T.Quaternion().setFromAxisAngle(new T.Vector3(0,1,0),foldAngle*RAD*(i+.5)/segments);result.union(b.clone().applyMatrix4(new T.Matrix4().compose(o.position,q,o.scale)).expandByScalar(foldDeg*RAD*radius/(2*segments)));}return result;}
   return o===root?b:b.applyMatrix4(o.matrix);
  }
  const box=visit(root).applyMatrix4(root.matrixWorld).expandByScalar(visualMarginMm/1000);
  return{status:'visualization_enclosure_only',box,min_world_m:box.min.toArray(),max_world_m:box.max.toArray(),control_pose_intervals:poses,independent_nested_controls_enclosed:true,physical_installation:'needs_verification',actual_physical_sweep_verified:false,margin_mm:visualMarginMm};
 }
 return{environment,limit,envelope,state,active:()=>!!furniture?.children.length};
}
