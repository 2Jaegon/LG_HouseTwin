// LG-fridges-and-kimchi-47-handoff-20261203 tools/modeling/kimchi/viewer/kimchi-controller.mjs. three 불러오는 경로만 바꾸고 고치지 않는다
import * as THREE from "three";

/** One mixer per clone; immutable serialized clips are shared, state is not. */
export function createKimchiController(root, clips, motion) {
  const mixer = new THREE.AnimationMixer(root), actions = {}, values = {};
  for (const name of Object.keys(motion.nodes)) {
    const clip = clips.find(c => c.name === name + '_open');
    if (!clip || !root.getObjectByName(name)) throw new Error('Missing motion: ' + name);
    const action = mixer.clipAction(clip); action.play(); action.paused = true; action.enabled = true;
    action.setEffectiveWeight(1); action.clampWhenFinished = true; actions[name] = action; values[name] = 0;
  }
  function set(name, value) {
    if (!actions[name]) throw new Error('Unknown part: ' + name);
    value = Number.isFinite(Number(value)) ? THREE.MathUtils.clamp(Number(value), 0, 1) : 0;
    values[name] = value; actions[name].time = value * actions[name].getClip().duration;
    mixer.update(0); root.updateMatrixWorld(true); return value;
  }
  function reset() { for (const name of Object.keys(actions)) set(name, 0); }
  function all(v) { for (const name of Object.keys(actions)) set(name, v); }
  function accessories(show) { root.traverse(o => { if (o.isMesh && o.userData.accessory) o.visible = !!show; }); }
  reset(); accessories(false);
  return {root, clips, motion, values, set, reset, all, accessories, dispose() { mixer.stopAllAction(); mixer.uncacheRoot(root); }};
}

export function allMeshBoxes(root) {
  root.updateMatrixWorld(true); const rows=[];
  root.traverse(o=>{ if(o.isMesh&&!o.userData.print_only){o.geometry.computeBoundingBox(); rows.push({node:o,box:o.geometry.boundingBox.clone()});}});
  return rows;
}

function speedLimit(clip) {
  let angular=0,translation=0;
  for(const t of clip.tracks) {
    for(let i=1;i<t.times.length;i++) {
      const dt=(t.times[i]-t.times[i-1])/clip.duration;if(dt<=0)throw new Error('Invalid clip times');
      if(t.ValueTypeName==='quaternion') {
        const a=new THREE.Quaternion().fromArray(t.values,(i-1)*4).normalize(),b=new THREE.Quaternion().fromArray(t.values,i*4).normalize();
        angular=Math.max(angular,2*Math.acos(Math.min(1,Math.abs(a.dot(b))))/dt+.002);
      } else if(t.name.endsWith('.position')) {
        const a=new THREE.Vector3().fromArray(t.values,(i-1)*3),b=new THREE.Vector3().fromArray(t.values,i*3);
        translation=Math.max(translation,a.distanceTo(b)/dt+1e-5);
      }
    }
  }
  return {angular,translation};
}

function motionBounds(controller,selected){
  const root=controller.root;
  const scale=root.getWorldScale(new THREE.Vector3());if(Math.max(...scale.toArray().map(v=>Math.abs(v-1)))>1e-7)throw new Error('Inspection requires unit world scale');
  controller.reset();
  const speeds=Object.fromEntries(selected.map(n=>[n,speedLimit(controller.clips.find(c=>c.name===n+'_open'))]));
  const parts=allMeshBoxes(root).map(p=>{
    let parent=p.node.parent,moving=null;
    while(parent&&parent!==root){if(selected.includes(parent.name)){if(moving)throw new Error('Nested movers require a hierarchical bound');moving=parent;}parent=parent.parent;}
    let radius=0,L=0;
    if(moving){const pivot=moving.getWorldPosition(new THREE.Vector3());for(const x of [p.box.min.x,p.box.max.x])for(const y of [p.box.min.y,p.box.max.y])for(const z of [p.box.min.z,p.box.max.z])radius=Math.max(radius,new THREE.Vector3(x,y,z).applyMatrix4(p.node.matrixWorld).distanceTo(pivot));const s=speeds[moving.name];L=(s.angular*radius+s.translation)*(1+1e-5)+1e-7;}
    return {...p,L,moving:moving?.name||null};
  });
  return {parts,maxL:Math.max(0,...parts.map(p=>p.L))};
}

/** Whole piecewise-SLERP/linear path enclosure, not a physical hinge reconstruction. */
export function conservativeSweep(controller, obstacles, selected=Object.keys(controller.values), targetM=.002) {
  const root=controller.root,saved={...controller.values},{parts,maxL}=motionBounds(controller,selected),segments=Math.max(1,Math.ceil(maxL/(2*targetM)));if(segments>10000)throw new Error('Numerical sweep budget exceeded');
  const hits=new Map();let maxFront=-Infinity;
  for(let i=0;i<segments;i++){
    const v=(i+.5)/segments;for(const n of selected)controller.set(n,v);root.updateMatrixWorld(true);
    for(const p of parts){const box=p.box.clone().applyMatrix4(p.node.matrixWorld).expandByScalar(p.L/(2*segments)+1e-6);maxFront=Math.max(maxFront,box.max.z);for(const o of obstacles)if(box.intersectsBox(o.box)){const key=p.node.name+'|'+o.id;if(!hits.has(key))hits.set(key,{part:p.node.name,obstacle:o.id,v_interval:[i/segments,(i+1)/segments]});}}
  }
  for(const [n,v] of Object.entries(saved))controller.set(n,v);
  return {status:'needs_verification',label:'확인 필요',reconstructed_path:hits.size?'재현 모델 기준 간섭 후보':'재현 모델 기준 간섭 미검출',candidate_count:hits.size,candidates:[...hits.values()].slice(0,60),segments,mesh_count:parts.length,numerical_target_mm:targetM*1000,maximum_enclosed_world_front_mm:maxFront*1000,physical_installation:null,physical_tolerance_mm:null,scope:'All non-cosmetic mesh local AABBs, including optional containers; print_only surfaces excluded; midpoint box expanded by per-part translation plus angular-radius speed bound over every interval. Serialized actual clips drive rendering and inspection. Independent selected parts use one synchronized phase.',limitations:['상자 근사는 곡면·빈 공간을 과포함','수치 세분화 목표는 실제 제품/집 공차가 아님','모든 관절의 독립 위상 조합·실물 숨은 경로·자기간섭 실물 검증을 증명하지 않음','간섭 후보/미검출로 실물 적합 또는 불가를 확정하지 않음']};
}

export function conservativePairSweep(a,b,targetM=.002){
  const savedA={...a.values},savedB={...b.values},namesA=Object.keys(a.values),namesB=Object.keys(b.values),A=motionBounds(a,namesA),B=motionBounds(b,namesB),segments=Math.max(1,Math.ceil(Math.max(A.maxL,B.maxL)/(2*targetM)));if(segments>10000)throw new Error('Numerical pair sweep budget exceeded');const hits=new Map();
  for(let i=0;i<segments;i++){const v=(i+.5)/segments;for(const n of namesA)a.set(n,v);for(const n of namesB)b.set(n,v);a.root.updateMatrixWorld(true);b.root.updateMatrixWorld(true);const boxesA=A.parts.map(p=>({name:p.node.name,box:p.box.clone().applyMatrix4(p.node.matrixWorld).expandByScalar(p.L/(2*segments)+1e-6)})),boxesB=B.parts.map(p=>({name:p.node.name,box:p.box.clone().applyMatrix4(p.node.matrixWorld).expandByScalar(p.L/(2*segments)+1e-6)}));for(const pa of boxesA)for(const pb of boxesB)if(pa.box.intersectsBox(pb.box)){const key=pa.name+'|'+pb.name;if(!hits.has(key))hits.set(key,{a:pa.name,b:pb.name,v_interval:[i/segments,(i+1)/segments]});}}
  for(const[n,v]of Object.entries(savedA))a.set(n,v);for(const[n,v]of Object.entries(savedB))b.set(n,v);
  return {status:'needs_verification',candidate_count:hits.size,candidates:[...hits.values()].slice(0,40),segments,numerical_target_per_product_mm:targetM*1000,scope:'Two actual clone controllers over all synchronized-phase intervals; all non-cosmetic local mesh AABBs and per-part speed bounds. All independent phase combinations and real linkages remain unverified.',physical_installation:null};
}

export function makeInspectionKey(data){function stable(v){if(Array.isArray(v))return v.map(stable);if(v&&typeof v==='object')return Object.fromEntries(Object.keys(v).sort().map(k=>[k,stable(v[k])]));return v;}return JSON.stringify(stable(data));}

export function assessInstallation(policy,input,preview){
  const unknown=(id,reason)=>({id,state:'needs_verification',reason});const items=[];
  if(input.sku!==policy.sku)return {state:'needs_verification',items:[unknown('identity','정확 SKU 불일치')],physical_installation:null};
  const profile=policy.profiles.find(p=>p.id===input.profile_id);if(!profile)return {state:'needs_verification',items:[unknown('profile','적용 설치 프로필 미확인')],physical_installation:null};
  for(const [id,limit]of [['rear',profile.official_rear_clearance_mm],['left',profile.official_wall_clearance_mm],['right',profile.official_wall_clearance_mm]]){
    const v=input.clearance_mm?.[id];let state='needs_verification',reason='공식 요구치 또는 같은 기준면의 출처 있는 측정 범위 필요';
    if(limit!=null&&v?.unit==='mm'&&Array.isArray(v.range)&&v.range.length===2&&v.range.every(Number.isFinite)&&v.range[0]<=v.range[1]&&v.source_category&&v.source_reference&&v.datum===id+'_body_to_wall'){
      if(v.range[1]<limit){state='not_met';reason='입력 범위 전체가 해당 공개 조건 미달';}else if(v.range[0]>limit){state='met';reason='입력 범위와 해당 공개 조건 비교 충족; 실물 설치 승인 아님';}else reason='요구 경계를 포함함 · 추가 확인 필요';
    }
    items.push({id,state,reason,official_required_mm:limit??null,input:v??null,source:profile.source});
  }
  items.push(policy.installation_type==='freestanding'?{id:'fitmax_specific_kit',state:'not_applicable',reason:'해당 정확 SKU 공식 설치타입은 프리스탠딩; Fit & Max 전용 키트 조건은 적용 제외',source:policy.product_url}:unknown('fitmax_specific_kit','해당 연식·단독/조합·키트 적용 조건 필요'));
  for(const id of ['physical_hinge_path','source_to_mesh_datum','physical_tolerance','drawer_or_lid_removal','actual_site','ventilation_performance','electrical_supply','access_route'])items.push(unknown(id,'독립 근거/실측/현장 확인 필요'));
  return {state:'needs_verification',items,reconstructed_preview:preview?.reconstructed_path??null,physical_installation:null,site_verified:false,public_conditions_are_not_installation_approval:true};
}

export function snapshot(controller){return {values:{...controller.values},transforms:Object.fromEntries(Object.keys(controller.values).map(n=>{const o=controller.root.getObjectByName(n);return[n,{position:o.position.toArray(),quaternion:o.quaternion.toArray()}];})),yaw:controller.root.rotation.y,position:controller.root.position.toArray()};}
