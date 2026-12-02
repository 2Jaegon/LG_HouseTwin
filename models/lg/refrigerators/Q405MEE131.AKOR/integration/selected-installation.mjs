const pending=reason=>({status:'needs_verification',label:'확인 필요',reason});
export function assessInstallation(spec,policy,input={}){
 if(spec.sku!==policy.sku)throw Error('Exact installation policy SKU required');
 const n=input.measured_niche_whd_mm,valid=Array.isArray(n)&&n.length===3&&n.every(v=>typeof v==='number'&&Number.isFinite(v)&&v>=0),offset=input.cabinet_front_offset_mm,known=typeof offset==='number'&&Number.isFinite(offset);
 const closed=valid?n.every((v,i)=>v>=spec.nominal_whd_mm[i]):null;
 return {sku:spec.sku,cabinet_front:{position:!known?'unknown':offset<0?'behind':offset>0?'protruding':'aligned',offset_mm:known?offset:null},
 closed_body:closed===null?pending('닫힌 전체 외곽 배치 공간 실측 필요'):{status:closed?'met':'not_met',label:closed?'전체 외곽 수용':'전체 외곽 수용 불가',scope:'closed product envelope only; not site installation approval'},
 independent_requirements:(policy.rules||[]).map(r=>({...r,...pending('이 기준면·설치 구성의 실측 및 적용 확인 필요')})),
 door_and_drawer_sweep:{...pending('모델별 경첩 전체 경로·한계각·최대 돌출량·서랍/옆판 실측 미검증'),visualization_collision_used_for_verdict:false,continuous_physical_sweep_verified:false},
 overall:pending('개폐 및 남은 현장 조건 확인 필요'),production_installation_tested:false};
}
