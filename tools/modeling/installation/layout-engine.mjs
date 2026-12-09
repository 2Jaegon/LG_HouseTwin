// Pure millimetre planning. Product meshes and door laws are never resized/rebuilt here.
export const VERSION='thermal-layout-20261209-v3';
export const TYPES={freestanding:'일반형 · 프리스탠딩',kitchen_fit:'가구 밀착형 · 키친핏 계열',fully_integrated:'완전 빌트인 · 가구도어 결합형',unknown:'설치 타입 확인 필요'};
const number=x=>typeof x==='number'&&Number.isFinite(x),positive=x=>number(x)&&x>0,nonnegative=x=>number(x)&&x>=0;
const pending=reason=>({state:'needs_verification',reason});
export function stableKey(value){const sort=v=>Array.isArray(v)?v.map(sort):v&&typeof v==='object'?Object.fromEntries(Object.keys(v).sort().map(k=>[k,sort(v[k])])):v;return JSON.stringify(sort(value));}
export function planInstallation(contract,input={}){
 const result={version:VERSION,sku:contract.sku,category:contract.type.category,profile_id:input.profile_id??null,physical_installation:'needs_verification',door_interference:'needs_verification',ventilation_performance:'needs_verification',site_verified:false,items:[],placement:null,cabinet:null,official_minimum_whd_mm:null,proposal_whd_mm:null};
 const item=(id,state,reason,extra={})=>result.items.push({id,state,reason,...extra});
 const finish=()=>{result.input_key=stableKey({version:VERSION,contract_revision:contract.revision,contract_sha256:contract.contract_sha256??null,asset_sha256:contract.asset_sha256,input});return result;};
 if(input.sku&&input.sku!==contract.sku){item('identity','needs_verification','정확 모델코드 불일치');return finish();}
 const p=contract.profiles.find(x=>x.id===input.profile_id);
 if(!p){item('profile','needs_verification','공식 근거가 연결된 설치 프로필 선택 필요');return finish();}
 if(p.evidence_status!=='official_document_reviewed'){item('evidence','needs_verification','설치 수치의 공식 근거 검토가 완료되지 않음');return finish();}
 if(input.installation_scenario!==undefined&&input.installation_scenario!=='single'){
  item('installation_scenario','needs_verification','현재 프로필은 단독 배치용입니다. 조합 설치는 정확 모델 조합·사이 간격·키트·환기 조건 확인이 필요합니다.');return finish();
 }
 if(contract.type.category==='unknown')item('type','needs_verification','공식 설치 타입 미확인 · 프로필 수치와 별도 확인');
 const mode=input.mode??'new_cabinet';
 if(!['new_cabinet','existing_niche'].includes(mode)){item('mode','needs_verification','지원되는 설치 상황 선택 필요');return finish();}
 const yaw=input.yaw_deg??0;
 if(!number(yaw)||Math.abs(((yaw%360)+360)%360)>1e-7){item('orientation','needs_verification','제품 후면과 장 뒤쪽이 평행한 배치로 복귀 후 다시 계산');return finish();}
 const actual=contract.nominal_whd_mm;
 if(!Array.isArray(actual)||actual.length!==3||!actual.every(positive)){item('dimensions','needs_verification','공식 제품 외형 치수 확인 필요');return finish();}
 if(input.input_scope!=='measured_site'||!input.site_measurement_source)item('site_input','needs_verification','현재 치수·장애물은 설계 입력이며 현장 실측 확인 필요');
 const fallback=(key,value)=>input[key]===undefined?value:input[key];
 const extra=fallback('back_obstruction_mm',0),board=fallback('board_thickness_mm',18),backboard=fallback('backboard_thickness_mm',18),raise=fallback('base_height_mm',0);
 const visualSide=fallback('visual_extra_side_mm',0),visualTop=fallback('visual_extra_top_mm',0),frontShift=fallback('visual_front_shift_mm',0);
 if(![visualSide,visualTop,frontShift].every(nonnegative)){item('visual_input','needs_verification','시각화 공간·이동량은 유효한0 이상mm 값이어야 함');return finish();}
 if(![extra,board,backboard,raise].every(nonnegative)){item('input','needs_verification','장 두께·후면 장애물·받침 높이는 유효한 0 이상 mm 값이어야 함');return finish();}
 // Obstructions are supplied design geometry, not a manufacturer clearance value.
 const g=p.clearances_mm||{},known=id=>nonnegative(g[id]),W=actual[0],H=actual[1],D=actual[2],opening=p.official_opening_whd_mm??[null,null,null];
 const wallGap=known('rear')?g.rear:null;
 const minimum=[known('left')&&known('right')?W+g.left+g.right:null,known('top')?H+g.top+raise:null,wallGap!==null?D+wallGap+extra:null];
 for(let i=0;i<3;i++)if(positive(opening[i]))minimum[i]=minimum[i]===null?opening[i]:Math.max(minimum[i],opening[i]);
 // The official opening already includes its own clearances: take MAX, never add
 // the manual rear gap to that opening. Full mesh projections remain conservative.
 const proposal=[...minimum];if(input.use_recommended!==false&&positive(p.recommended_depth_mm)&&proposal[2]!==null)proposal[2]=Math.max(proposal[2],p.recommended_depth_mm+extra);
 result.static_design_whd_mm=[...proposal];
 if(mode==='new_cabinet'){if(proposal[0]!==null)proposal[0]+=2*visualSide;if(proposal[1]!==null)proposal[1]+=visualTop;}
 else if(visualSide||visualTop)item('visual_design','needs_verification','기존 장 치수는 확장하지 않음 · 새 장용 추가 공간은 적용하지 않음');
 result.visualization_adjustment={extra_each_side_mm:mode==='new_cabinet'?visualSide:0,extra_top_mm:mode==='new_cabinet'?visualTop:0,front_shift_mm:frontShift,not_manufacturer_requirement:true,physical_installation:'needs_verification'};
 result.official_minimum_whd_mm=opening;result.official_rear_gap_mm=wallGap;result.minimum_design_whd_mm=minimum;result.proposal_whd_mm=proposal;result.source=p.sources;result.proposal_scope='Conservative planning dimensions from preserved full nominal product envelope and independently applicable official constraints; not manufacturer revised minimums or a site approval.';
 const supplied=input.inner_whd_mm;
 let inner=mode==='new_cabinet'?proposal:supplied;
 if(mode==='existing_niche'&&(!Array.isArray(inner)||inner.length!==3||!inner.every(positive))){item('niche_measurement','needs_verification','기존 장 내측 폭·높이·깊이 입력 필요');return finish();}
 if(!Array.isArray(inner)||inner.some(x=>x!==null&&!positive(x))){item('niche','needs_verification','유효한 장 내측 치수 필요');return finish();}
 const axis=['width','height','depth'];
 for(let i=0;i<3;i++){
  if(minimum[i]===null||inner[i]===null)item(axis[i],'needs_verification','해당 축의 공식 이격 또는 설치 치수 미확인',{required_mm:minimum[i],available_mm:inner[i]??null});
  else item(axis[i],inner[i]+1e-7>=minimum[i]?'met':'not_met',inner[i]+1e-7>=minimum[i]?'선택한 설계 공간 조건 충족 · 실물 설치 승인 아님':'설계 공간 부족 · 제품을 축소하지 않음',{required_mm:minimum[i],available_mm:inner[i]});
 }
 // Rear clearance is a hard placement floor even when the existing niche is shallow.
 // In that case the refrigerator protrudes; the floor is never silently reduced.
 let back=null;
 if(wallGap!==null){
  const floor=wallGap+extra;back=(positive(inner[2])?Math.max(floor,inner[2]-D):floor)+frontShift;
  result.placement={product_center_mm:[0,raise,back+D/2],product_rear_from_inside_back_mm:back,thermal_gap_after_obstruction_mm:back-extra,product_front_from_inside_back_mm:back+D,front_protrusion_mm:positive(inner[2])?Math.max(0,back+D-inner[2]):null,yaw_deg:0,reference:'cabinet interior back plane z=0; front +Z; floor y=0; product floor-centre origin',confidence:'evidence_based_conservative_design'};
  item('rear_gap','met','공식 후면 최소 이격을 제품 배치에 확보',{required_mm:wallGap,designed_mm:back-extra,source:p.evidence?.rear??p.sources});
  if(frontShift)item('visual_front_shift','needs_verification','추정 개폐 경로의 시각화 이동안 · 전면 통로·전기·급수·흡배기 경로 재확인 필요',{visual_shift_mm:frontShift,manufacturer_required_mm:null});
 }else item('rear_gap','needs_verification','후면 이격 미확인 · 자동 위치 확정 보류');
 const L=positive(inner[0])?(inner[0]-W)/2:null;
 for(const side of ['left','right'])item('gap_'+side,known(side)&&L!==null?(L+1e-7>=g[side]?'met':'not_met'):'needs_verification','제품 본체의 닫힌 외형 기준 설계 간격',{required_mm:g[side]??null,designed_mm:L});
 const top=positive(inner[1])?inner[1]-H-raise:null;item('gap_top',known('top')&&top!==null?(top+1e-7>=g.top?'met':'not_met'):'needs_verification','제품 상단과 장의 내측 기준 설계 간격',{required_mm:g.top??null,designed_mm:top});
 result.cabinet={inner_whd_mm:inner,outer_whd_mm:[positive(inner[0])?inner[0]+2*board:null,positive(inner[1])?inner[1]+2*board:null,positive(inner[2])?inner[2]+backboard:null],board_thickness_mm:board,backboard_thickness_mm:backboard,back_obstruction_mm:extra,back_plane_world_z_mm:0,requires_open_front:true,ventilation_paths_approved:false};
 for(const c of p.conditions||[])item(c.id,input.confirmed_conditions?.includes(c.id)?'acknowledged':'needs_verification',c.label,{acknowledgement_is_not_field_measurement:true});
 if(contract.type.category==='fully_integrated'){
  const vent=input.measured_ventilation;
  for(const field of ['inlet_area_cm2','outlet_area_cm2']){
   const limit=p.integrated_ventilation?.[field],v=vent?.[field];item(field,positive(limit)&&nonnegative(v)&&vent?.source_reference?(v>=limit?'met':'not_met'):'needs_verification','해당 완전 빌트인 모델의 공식 흡·배기 면적과 출처 있는 설계/실측 비교',{required:limit??null,actual:v??null});
  }
  item('furniture_panel','needs_verification','가구도어 두께·질량·고정·경첩 조건의 정확 모델 검증 필요');
 }
 for(const id of ['ventilation_path','door_and_drawer_full_path','electrical_and_water','site_tolerance'])item(id,'needs_verification','독립 공식 근거·현장 조건 확인 필요');
 result.design_state=result.items.some(x=>x.state==='not_met')?'not_met':result.items.some(x=>x.state==='needs_verification')?'needs_verification':'met';
 return finish();
}
