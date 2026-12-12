// 영역·설비 창의 표시만 바꾼다. 공통 용도·원본 이름·좌표와 저장 데이터는 그대로 둔다.
import { PURPOSE, zoneName } from './areas.js';

const automaticDining=z=>z.purpose==='dining'&&/^식당(?:\s*\d+)?$/.test(zoneName(z));
export const panelPurpose=purpose=>purpose==='dining'?'영역':PURPOSE[purpose]||purpose;
export const panelZoneName=z=>automaticDining(z)?zoneName(z).replace(/^식당/,'영역'):zoneName(z);
export function panelZoneInput(z){
  const value=z.name&&z.name!==z.purpose?z.name:'';
  return value&&automaticDining(z)?panelZoneName(z):value;
}
export function panelZoneNamePatch(z,value){
  if(value===panelZoneInput(z))return null;
  return {name:value.trim()||z.purpose};
}
export function panelAutoLabel(text,kind){
  let shown=text;
  if(kind==='wall')shown=shown.replace(/^식당(?:\s+\d+)?\s+(?=(?:위쪽|아래쪽|왼쪽|오른쪽)\s)/,'');
  return shown.replace(/(^|·)식당(?:\s+(\d+))?(?=·|\s|$)/g,(_,sep,n)=>`${sep}영역${n?` ${n}`:''}`);
}
