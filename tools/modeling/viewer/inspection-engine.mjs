import{Box3,Vector3,Matrix4,Quaternion}from'three';
export const REVISION='inspection-v1';
const V=a=>new Vector3(...a),finite=x=>typeof x==='number'&&Number.isFinite(x),pending=reason=>({status:'needs_verification',label:'미확인',reason});
export const corners=b=>[0,1,2,3,4,5,6,7].map(i=>new Vector3(i&1?b.max.x:b.min.x,i&2?b.max.y:b.min.y,i&4?b.max.z:b.min.z));
export function worldShapeBoxes(root,shapes){root.updateMatrixWorld(true);return shapes.parts.map(p=>{const n=root.getObjectByName(p.node);if(!n)throw Error('Missing inspection mesh '+p.node);return{node:p.node,box:new Box3(V(p.local_min_m),V(p.local_max_m)).applyMatrix4(n.matrixWorld)};});}
export function closeEnvelope(root,shapes){const b=new Box3();for(const p of worldShapeBoxes(root,shapes))b.union(p.box);return b;}
export function projection(root,contract,finish){
 root.updateMatrixWorld(true);const front=V([0,0,1]).transformDirection(root.matrixWorld),datum=contract.datums;
 function one(z){if(!finite(z)||!finish?.point_m?.every(finite))return null;const point=V([0,0,z]).applyMatrix4(root.matrixWorld),normal=V(finish.normal||front.toArray()).normalize(),denom=normal.dot(front);return Math.abs(denom)<1e-8?null:(normal.dot(point)-normal.dot(V(finish.point_m)))/denom*1000;}
 return{unit:'mm',positive:'toward product front',reference:'cabinet finish plane; distance along current product forward direction',door_face:one(datum.door_face_z_m),body_front:one(datum.body_front_z_m),handle_front:one(datum.handle_front_z_m),handle_beyond_face:finite(datum.handle_front_z_m)&&finite(datum.door_face_z_m)?Math.max(0,datum.handle_front_z_m-datum.door_face_z_m)*1000:null,source_category:'reconstructed model plus supplied scene plane; not field measurement',parallel_direction_requires_check:Math.abs(V(finish?.normal||[0,0,1]).dot(front))<1e-8};
}
export function closedScenePreview(rig,shapes,cabinet,obstacles){
 const boxes=worldShapeBoxes(rig.root,shapes),bounds=new Box3();boxes.forEach(p=>bounds.union(p.box));const cmin=cabinet.usable_inner_min_m,cmax=cabinet.usable_inner_max_m;
 const contacts=[];for(const o of obstacles.filter(x=>x.enabled!==false)){const b=new Box3(V(o.min_m),V(o.max_m)),p=boxes.find(p=>p.box.intersectsBox(b));if(p)contacts.push({obstacle:o.id,part:p.node});}
 return{actual_closed_bounds_m:{min:bounds.min.toArray(),max:bounds.max.toArray()},within_lateral_height_and_rear_design_bounds:bounds.min.x>=cmin[0]&&bounds.max.x<=cmax[0]&&bounds.min.y>=cmin[1]&&bounds.max.y<=cmax[1]&&bounds.min.z>=cmin[2],front_is_open_not_a_containment_wall:true,obstacle_potential_contacts:contacts,scope:'Closed reconstructed nominal placement only, per-mesh conservative AABBs; front protrusion is reported separately',physical_installation:'needs_verification'};
}
export function frontRemainder(root,swept,obstacles){
 const front=V([0,0,1]).transformDirection(root.matrixWorld),b=new Box3(V(swept.swept_min_m),V(swept.swept_max_m)),extent=Math.max(...corners(b).map(p=>p.dot(front))),targets=obstacles.filter(o=>o.enabled!==false&&o.id.includes('island'));
 return{unit:'mm',projected_front_remainder:targets.length?Math.min(...targets.map(o=>Math.min(...corners(new Box3(V(o.min_m),V(o.max_m))).map(p=>p.dot(front)))))*1000-extent*1000:null,usable_human_aisle:null,scope:'Design projection from all-height reconstructed sweep box to explicit island box; not an ergonomic/field aisle approval'};
}
// Conservative analytic displacement bounds for the existing, explicitly reconstructed laws.
// Radius bounds use the triangle inequality through the actual node hierarchy.
function translationBudget(h){
 if(h.motion_path){const p=h.motion_path,a=Math.abs(p.virtual_arc_coeff_mm?.[0]||0),b=Math.abs(p.virtual_arc_coeff_mm?.[1]||0),angle=h.max_deg,thick=Math.abs(p.panel_thickness_mm),end=Math.abs(p.inward_end_mm-thick),di=Math.max(thick*angle*Math.PI/180,end*1.5*angle/Math.max(1,p.guide_angle_deg-90));if(!(a>0&&b>0))throw Error('Unsupported compound path');return{speed:di*Math.hypot(1,Math.hypot(a,b)/Math.min(a,b))/1000,amplitude:(thick+end+2*(a+b))/1000};}
 const m=h.visualization_motion||{};const inward=Math.abs(m.inward_mm||0),forward=Math.abs(m.forward_mm||0),peak=Math.abs(h.inboard_peak_mm||0),endpoint=Math.abs(h.inboard_endpoint_mm||0),fp=Math.abs(h.forward_peak_mm||0);
 return{speed:(inward*Math.PI/2+forward*Math.PI+peak*Math.PI+endpoint+fp*Math.PI)/1000,amplitude:(inward+forward+peak+endpoint+fp)/1000};
}
function shapeSpeed(root,node,p,rig,movingDoors,movingDrawers){
 let radius=Math.max(...corners(new Box3(V(p.local_min_m),V(p.local_max_m))).map(v=>v.length())),speed=0,n=node;
 while(n&&n!==root){
  const scale=Math.max(Math.abs(n.scale.x),Math.abs(n.scale.y),Math.abs(n.scale.z));radius*=scale;speed*=scale;
  const h=rig.doors[n.name];if(h&&movingDoors.includes(n.name)){const t=translationBudget(h);speed+=radius*h.max_deg*Math.PI/180+t.speed;radius+=t.amplitude;}
  const d=rig.drawers[n.name];if(d&&movingDrawers.includes(n.name)){const travel=Math.abs(d.travel_mm||0)/1000,factor=d.parent?1/(1-(d.minimum_parent_fraction||0)):1;speed+=travel*factor;radius+=travel;}
  // Coupled mullion reaches its limit during the first25 degrees on these controllers.
  if(/mullion/.test(n.name)&&movingDoors.includes('door_upper_left')){const deg=rig.spec.mullion?.fold_deg||rig.spec.auxiliaries?.mullion_fold?.end||70;speed+=radius*deg*Math.PI/180*rig.doors.door_upper_left.max_deg/(rig.spec.mullion?.trigger_deg||25);}
  if(rig.spec.tray?.node===n.name&&movingDrawers.includes(rig.spec.tray.parent))speed+=Math.abs(rig.spec.tray.parent_compensation_mm||0)/1000;
  if(rig.spec.tray?.node===n.name&&movingDrawers.includes('@tray'))speed+=Math.abs(rig.spec.tray.additional_travel_mm||0)/1000;
  if(movingDrawers.includes('@shelf')){const f=rig.spec.folding_shelf;if(f&&(f.node===n.name||f.front===n.name))speed+=(Math.abs(f.slide_mm||0)+Math.abs(f.lift_mm||0))/1000;if(f?.rear===n.name)speed+=radius*Math.abs(f.rear_deg||0)*Math.PI/180*2;}
  radius+=n.position.length();n=n.parent;
 }
 return speed;
}
/** Covers every intermediate time of the supported display law, not just samples.
 * A midpoint mesh AABB expanded by L*dt/2 contains all its points in that interval.
 * AABB empty space and expansion cause false positives. No physical-path claim.
 */
export function conservativeSweep(rig,shapes,obstacles,{doorIds=[],drawerIds=[],maxInflationMm=2,apply,stepsLimit=16384}={}){
 if(!(maxInflationMm>0))throw Error('Positive numerical enclosure target required');
 rig.root.updateMatrixWorld(true);const worldScale=new Vector3();rig.root.matrixWorld.decompose(new Vector3(),new Quaternion(),worldScale);if(worldScale.toArray().some(v=>Math.abs(v-1)>1e-8))throw Error('Unit world scale required; invalidate result and verify host transforms');
 if(obstacles.some(o=>![...o.min_m,...o.max_m].every(finite)||o.min_m.some((v,i)=>v>o.max_m[i])))throw Error('Invalid obstacle extent; no clearance result');
 const active=obstacles.filter(o=>o.enabled!==false).map(o=>({...o,box:new Box3(V(o.min_m),V(o.max_m))}));
 rig.root.updateMatrixWorld(true);const parts=shapes.parts.map(p=>{const node=rig.root.getObjectByName(p.node);return{p,node,L:shapeSpeed(rig.root,node,p,rig,doorIds,drawerIds)};});
 const maxL=Math.max(0,...parts.map(x=>x.L)),N=Math.max(1,Math.ceil(maxL/(maxInflationMm/1000*2)));if(N>stepsLimit)throw Error('Enclosure refinement exceeds supported budget; no clearance verdict');
 const potential=new Map();let maxExpansion=0;const swept=new Box3();
 for(let i=0;i<N;i++){
  apply((i+.5)/N);rig.root.updateMatrixWorld(true);
  for(const{p,node,L}of parts){const inflate=L/(2*N)+1e-8,b=new Box3(V(p.local_min_m),V(p.local_max_m)).applyMatrix4(node.matrixWorld).expandByScalar(inflate);maxExpansion=Math.max(maxExpansion,inflate);swept.union(b);
   for(const o of active)if(!potential.has(o.id)&&b.intersectsBox(o.box))potential.set(o.id,{obstacle:o.id,part:p.node,normalized_interval:[i/N,(i+1)/N],evidence:'continuous conservative mesh-AABB enclosure overlaps obstacle; may be AABB empty space'});
  }
 }
 apply(1);return{status:potential.size?'potential_interference':'no_interference_detected_in_reconstructed_enclosure',label:potential.size?'근사 검사 형상 중첩 — 실물 판정 아님':'재현 모델 기준 간섭 미검출',method:'analytic Lipschitz bound over complete normalized0..1 path; actual per-mesh local AABBs',intervals:N,max_numerical_inflation_mm:maxExpansion*1000,parts:parts.length,omitted_meshes:[],potential_contacts:[...potential.values()],swept_min_m:swept.min.toArray(),swept_max_m:swept.max.toArray(),physical_verdict:'needs_verification',physical_tolerance_mm:null,limitations:['AABBs over-enclose curved/hollow parts; a contact is a candidate, not a triangle or physical collision.','Numerical enclosure target is not product/site manufacturing tolerance.','Only requested display trajectories covered, not every independent multi-door phase combination.','Unmeasured geometry and reconstructed motion prevent any real installation verdict.']};
}
export function simultaneousSweep(a,sa,b,sb,applyA,applyB,{maxInflationMm=2}={}){
 const build=(rig,s)=>s.parts.map(p=>({p,node:rig.root.getObjectByName(p.node),L:shapeSpeed(rig.root,rig.root.getObjectByName(p.node),p,rig,Object.keys(rig.doors),Object.keys(rig.drawers))}));
 const A=build(a,sa),B=build(b,sb),N=Math.max(1,Math.ceil(Math.max(...A.map(p=>p.L),...B.map(p=>p.L))/(maxInflationMm/1000*2)));if(N>16384)throw Error('Pair refinement budget exceeded');let candidate=null;
 const boxes=ps=>ps.map(({p,node,L})=>({node:p.node,box:new Box3(V(p.local_min_m),V(p.local_max_m)).applyMatrix4(node.matrixWorld).expandByScalar(L/(2*N)+1e-8)}));
 for(let i=0;i<N;i++){applyA((i+.5)/N);applyB((i+.5)/N);a.root.updateMatrixWorld(true);b.root.updateMatrixWorld(true);const aa=boxes(A),bb=boxes(B),ua=new Box3(),ub=new Box3();aa.forEach(p=>ua.union(p.box));bb.forEach(p=>ub.union(p.box));if(!ua.intersectsBox(ub))continue;for(const x of aa){const y=bb.find(y=>x.box.intersectsBox(y.box));if(y){candidate={interval:[i/N,(i+1)/N],a:x.node,b:y.node};break;}}if(candidate)break;}
 applyA(1);applyB(1);return{status:candidate?'potential_interference':'no_interference_detected_in_reconstructed_enclosure',candidate,intervals:N,method:'synchronized per-mesh interval enclosures using analytic displacement bounds for both products',physical_verdict:'needs_verification',continuous_reconstruction_enclosure:true,all_intervals_examined:!candidate,stopped_after_first_potential:candidate!==null};
}
export function independentAndAuxiliarySweeps(rig,shapes,obstacles){
 const individual=[];for(const[id,h]of Object.entries(rig.doors)){rig.reset();individual.push({door:id,result:conservativeSweep(rig,shapes,obstacles,{doorIds:[id],apply:t=>rig.setDoor(id,t*h.max_deg)})});}
 rig.reset();const mainTogether=conservativeSweep(rig,shapes,obstacles,{doorIds:Object.keys(rig.doors).filter(id=>!rig.doors[id].parent),apply:t=>rig.all(t,false)});
 const auxiliary=[];rig.reset();rig.all();const f=rig.spec.folding_shelf;
 if(f&&f.available!==false&&(rig.native.setShelf||rig.native.setFoldedShelf)){const set=rig.native.setShelf||rig.native.setFoldedShelf;auxiliary.push({kind:'shelf',result:conservativeSweep(rig,shapes,obstacles,{drawerIds:['@shelf'],apply:t=>set(t)})});}
 if(rig.spec.tray&&rig.native.setTray){for(const id of Object.keys(rig.drawers))rig.setDrawer(id,1);auxiliary.push({kind:'tray',result:conservativeSweep(rig,shapes,obstacles,{drawerIds:['@tray'],apply:t=>rig.native.setTray(t)})});}
 rig.reset();return{individual,mainTogether,auxiliary,scope:'Each door from its closed parent posture; all main doors together; shelf/tray in software-guarded open posture. Combined main/outer trajectory reported separately. Not exhaustive physical joint-configuration space.'};
}
function stable(v){if(Array.isArray(v))return v.map(stable);if(v&&typeof v==='object')return Object.fromEntries(Object.keys(v).sort().map(k=>[k,stable(v[k])]));return v;}
export const requestKey=x=>JSON.stringify(stable(x));
function measurementRange(m){if(!m)return null;if(m.unit&&m.unit!=='mm')return null;return m.range_mm||m.uncertainty?.range||(finite(m.value_mm)?[m.value_mm,m.value_mm]:finite(m.value)?[m.value,m.value]:null);}
export function assessSpatial(contract,policy,input={},preview=null){
 if(contract.sku!==policy.sku||(input.canonical_sku&&input.canonical_sku!==contract.sku))return{sku:contract.sku,requirements:[],overall:pending('제품과 설치 프로필 SKU 불일치'),production_connected:false,field_verified:false};
 const selectedProfile=input.installation_profile_id??input.selected_profile_id??input.profile??null;
 const requirements=[];const nominal=contract.nominal_whd_mm;
 for(const[id,axis]of [['width',0],['height',1],['depth',2]]){
  const records=input.niche_measurements?.[id]||(input.measurements?.['niche_'+id]?[input.measurements['niche_'+id]]:null),values=records?.map(measurementRange);let result=pending('여러 위치의 유효 치수·기준면·불확실성 미입력');
  if(values?.length&&values.every(a=>a?.length===2&&a.every(v=>finite(v)&&v>=0)&&a[0]<=a[1])){
   const lo=Math.min(...values.map(a=>a[0])),hi=Math.min(...values.map(a=>a[1])),need=nominal[axis];result=hi<need?{status:'not_met',label:'미충족',reason:'Supplied nominal closed envelope exceeds effective interval'}:lo<=need?pending('경계 또는 측정 범위가 기준을 넘나듦; 제품 실공차 미확인'):{status:'met',label:'충족',reason:'Nominal closed-envelope design comparison only; physical product tolerance unconfirmed'};
   result.effective_range_mm=[lo,hi];result.nominal_product_mm=need;
  }
  requirements.push({id:'closed_'+id,...result,scope:'closed nominal envelope, not door sweep',product_tolerance_mm:null});
 }
 for(const r of policy.rules||[]){
  const m=input.measurements?.[r.id],range=measurementRange(m);let result=pending('적용 프로필·기준면·실측·공차 확인 필요; 다른 규칙과 자동 병합 안 함');
  const scopeOK=selectedProfile==='general_manual'&&(!r.applies_to||r.applies_to===contract.sku)&&m?.datum===r.datum;
  const provenanceOK=['customer_measured','scan','field_confirmed','design'].includes(m?.source_category??m?.category)&&m?.confirmed_by&&m?.confirmed_at;
  if(scopeOK&&provenanceOK&&Array.isArray(range)&&range.length===2&&range.every(finite)&&range[0]<=range[1]&&finite(r.value)&&(!r.conditional||input.condition_applicability?.[r.id]===true))result=range[0]>=r.value?{status:'met',label:'충족',reason:'선택한 공식 프로필과 같은 기준면의 입력 구간 비교; 현장 승인 아님'}:range[1]<r.value?{status:'not_met',label:'미충족',reason:'선택한 공식 기준을 입력 구간이 만족하지 못함'}:pending('측정 구간이 공식 기준을 넘나듦');
  requirements.push({...r,...result,comparison_measurement:m||null});
 }
 for(const id of ['door_sweep','drawer_use_removal','ventilation_performance','electrical_plug_cable','water_supply','level_plumb_sag','delivery_route_packaging','multiple_products','cabinet_modification','final_site_confirmation']){
  const applicable=id==='water_supply'?policy.water_supply_applicability:null;
  requirements.push({id,...(applicable===false&&policy.water_supply_exclusion_source?{status:'not_applicable',label:'해당 없음',reason:policy.water_supply_exclusion_source}:pending('정확한 구성·현장 입력 또는 실물 근거 미확인'))});
 }
 return{sku:contract.sku,inspection_revision:REVISION,selected_installation_profile:policy.profiles?.find(p=>p.id===selectedProfile)||null,selected_profile_id:selectedProfile,request_key:requestKey({contract,policy,input}),requirements,approximate_preview:preview,overall:pending('적용 필수 항목 미확인. 시각화·공개 조건 비교는 실물 설치 승인이 아님'),production_connected:false,field_verified:false};
}
