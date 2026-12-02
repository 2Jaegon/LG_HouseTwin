// Exact-G031 partial evidence checks. The animated rig does not approve or reject site interference.
export const G031_SKU='G646GBB031.AKOR';
const PRODUCT='https://www.lge.co.kr/product/refrigerators/g646gbb031',GUIDE='https://www.lge.co.kr/story/setup-guide/refrigerator-installation-guide';
const pending=reason=>({status:'needs_verification',label:'확인 필요',reason});
const number=v=>typeof v==='number'&&Number.isFinite(v)&&v>=0;
const min=(v,n,source)=>({...(!number(v)?pending('해당 기준선의 실측값 필요'):{status:v>=n?'met':'not_met',label:v>=n?'기준 충족':'기준 미달'}),measured_mm:number(v)?v:null,minimum_mm:n,source});
export function assessG031Installation(input={}){
 if(!input||typeof input!=='object'||input.sku!==G031_SKU)throw Error('Exact G031 SKU required');
 const offset=input.cabinet_front_offset_mm,known=typeof offset==='number'&&Number.isFinite(offset);
 const cabinet_front={offset_mm:known?offset:null,datum:'closed door front +Z; positive cabinet protrudes forward',position:!known?'unknown':offset<0?'behind':offset>0?'protruding':'aligned',label:!known?'위치 미확인':offset<0?'냉장고 전면보다 뒤':offset>0?'냉장고 전면보다 앞':'냉장고 전면과 같은 선'};
 const n=input.measured_niche_whd_mm,valid=Array.isArray(n)&&n.length===3&&n.every(number);
 const closed_body=valid?{status:n.every((v,i)=>v>=[914,1860,709][i])?'met':'not_met',label:n.every((v,i)=>v>=[914,1860,709][i])?'전체 외곽 수용':'전체 외곽 수용 불가',nominal_whd_mm:[914,1860,709],source:PRODUCT,scope:'709mm full bounding box including rear handles; this alone is not installation fit'}:pending('전체 외곽 배치 공간 실측 필요');
 let profile=pending('일반 설치와 Fit & Max 단독 가이드 중 적용 조건·기준선 확인 필요');
 if(input.profile==='manual_general')profile={id:'manual_general',rear:min(input.measured_general_rear_gap_mm,25,{url:'https://gscs-b2c.lge.com/open/downloadFile?fileId=NYAphZ9a82JCSLvQ7MY4Zw',printed_page:26}),left:min(input.measured_general_left_gap_mm,100,{url:'https://gscs-b2c.lge.com/open/downloadFile?fileId=NYAphZ9a82JCSLvQ7MY4Zw',printed_page:32}),right:min(input.measured_general_right_gap_mm,100,{url:'https://gscs-b2c.lge.com/open/downloadFile?fileId=NYAphZ9a82JCSLvQ7MY4Zw',printed_page:32}),top:min(input.measured_general_top_gap_mm,100,{url:'https://gscs-b2c.lge.com/open/downloadFile?fileId=NYAphZ9a82JCSLvQ7MY4Zw',printed_page:32}),sensor_top:pending('조도 센서 적용 여부와27쪽15mm 조건 확인 필요;32쪽 일반100mm와 기준선 별도 확인'),source:'metadata/evidence-ledger.json#/installation_profiles/manual_general'};
 if(input.profile==='fit_max_single'){
  const niche=valid?{status:n.every((v,i)=>v>=[919,1869,700][i])?'met':'not_met',label:n.every((v,i)=>v>=[919,1869,700][i])?'가이드 개구 수치 충족':'가이드 개구 수치 미달'}:pending('가이드 기준 개구 실측 필요');
  profile={id:'fit_max_single',guide_niche_whd_mm:[919,1869,700],niche,
   side_left:min(input.measured_door_face_left_gap_mm,4,GUIDE),side_right:min(input.measured_door_face_right_gap_mm,4,GUIDE),
   top:min(input.measured_guide_top_gap_mm,9,GUIDE),rear:min(input.measured_guide_rear_gap_mm,2,GUIDE),
   conditions:Object.fromEntries(['rear_handles_removed','FM_KIT1_installed','level_and_datum_verified'].map(k=>[k,input[k]===true?{status:'met',label:'확인됨(입력값)'}:input[k]===false?{status:'not_met',label:'조건 미충족'}:pending('현장 확인 필요')])),
   source:GUIDE,datum:'911mm door face width and698mm depth excluding rear handles; do not add manual25mm to guide700mm',
   complete_profile_approved:false};
 }
 return {sku:G031_SKU,scope:'G031-specific partial checks',cabinet_front,closed_body,profile,
  door_and_drawer_sweep:{...pending('상·하부 복합 경첩 전체 경로, 냉동문 최대각과 내부 서랍/손잡이 이동 범위·옆판 실측 미검증'),
   visualization_collision_used_for_verdict:false,continuous_physical_sweep_verified:false,
   required_evidence:['G646GBB031.AKOR 상부 복합 경첩 개폐 평면도 또는 실물 상면 영상','본체 측면 기준 문·손잡이 최대 돌출량','냉동문 최대 개방각과 상·하부 내부 서랍 실제 이동량 및 설치 여유 기준']},
  overall:pending('개폐 간섭과 선택 프로필·나머지 현장 조건 검증 필요'),other_requirements:pending('수평·접지·현장 조건은 별도 확인')};
}
