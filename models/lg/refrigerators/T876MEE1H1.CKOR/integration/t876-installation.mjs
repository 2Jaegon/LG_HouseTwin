// T876-specific evidence gate. Visualization collisions never decide real door clearance.
export const T876_SKU='T876MEE1H1.CKOR';
const source='https://gscs-b2c.lge.com/open/downloadFile?fileId=OKSVlmUDzoQqSyeRo6kwiw';
const measured = v => typeof v==='number' && Number.isFinite(v) && v>=0;
const unknown = reason => ({status:'needs_verification',label:'확인 필요',reason});
const minimum = (value,min,ref) => ({
  ...(measured(value) ? {status:value>=min?'met':'not_met',label:value>=min?'기준 충족':'기준 미달'} : unknown('실측 여유값 필요')),
  measured_mm:measured(value)?value:null,minimum_mm:min,source:ref
});

export function assessT876Installation(input={}) {
  if (!input || typeof input!=='object' || input.sku!==T876_SKU) throw Error('Exact T876 SKU required');
  const offset = input.cabinet_front_offset_mm;
  const knownOffset=typeof offset==='number' && Number.isFinite(offset);
  const cabinet_front = {offset_mm:knownOffset?offset:null,
    datum:'closed fridge front; +Z front; positive means cabinet protrudes forward',
    position:!knownOffset?'unknown':offset<0?'behind':offset>0?'protruding':'aligned',
    label:!knownOffset?'위치 미확인':offset<0?'냉장고 전면보다 뒤':offset>0?'냉장고 전면보다 앞':'냉장고 전면과 같은 선'};
  const niche=input.measured_niche_whd_mm;
  const validNiche=Array.isArray(niche)&&niche.length===3&&niche.every(measured);
  const closed_body=validNiche?{
    status:niche.every((v,i)=>v>=[914,1787,918][i])?'met':'not_met',
    label:niche.every((v,i)=>v>=[914,1787,918][i])?'닫힌 외곽 수용':'닫힌 외곽 수용 불가',
    nominal_whd_mm:[914,1787,918],measured_niche_whd_mm:[...niche],
    source:'https://www.lge.co.kr/product/refrigerators/t876mee1h1',
    scope:'Closed nominal bounding box only; no ventilation or door-sweep approval'
  }:unknown('닫힌 본체 배치 공간의 실측 폭·높이·깊이 필요');
  const wall_gaps=Object.fromEntries(['left','right','rear','ceiling'].map(side=>[
    side,minimum(input.measured_wall_gaps_mm?.[side],100,{url:source,printed_page:side==='rear'?22:27})
  ]));
  const overhead_cabinet = input.overhead_cabinet_present===false
    ? {status:'not_applicable',label:'상부 가구 없음(입력값)'}
    : input.overhead_cabinet_present===true
      ? minimum(input.measured_door_top_to_cabinet_mm,25,{url:source,printed_page:22})
      : unknown('상부 가구 존재와 문 위쪽 간격 실측 필요');
  const door_sweep={...unknown('해당 모델의 힌지·문/손잡이 전체 이동 경로와 옆판 실측 미검증'),
    physical_path_verified:false,full_physical_sweep_checked:false,
    visualization_collision_used_for_verdict:false,
    applies_to:['upper_refrigerator','freezer','MagicSpace'],
    required_evidence:['T876MEE1H1.CKOR 상부 냉장문 개폐 평면도 또는 실물 상면 영상','본체 측면 기준 문·손잡이 최대 돌출량']};
  // Neither caller-supplied verification flags nor visualCollision can unlock this gate.
  return {sku:T876_SKU,scope:'partial_T876_review_not_complete_installation_approval',
    overall:unknown('개폐 간섭 확인 및 나머지 현장 설치 조건 검증 필요'),
    cabinet_front,closed_body,door_sweep,wall_gaps,overhead_cabinet,
    other_requirements:unknown('수평·접지·바닥·급배수 등 나머지 조건은 별도 현장 확인'),
    evidence_policy:'metadata/installation-policy.json'};
}
