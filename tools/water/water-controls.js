import {esc,guard} from './core.js';
import {mountWaterSite} from './water-site-controls.js';
import {mountWaterGeometry} from './water-geometry-controls.js';
import {mountWaterReview} from './water-review-controls.js';
import {mountWaterSurface} from './water-surface-controls.js';
import {WATER_SKUS} from './water-catalog.js';
export {WATER_SKUS};
export function applyWaterPose(root,state={}) {
 const head=root.getObjectByName('WaterHeadPivot');
 if(!head&&!root.getObjectByName('DesktopOutletPivot')&&!root.getObjectByName('LowerAssembly'))return false;
 if(head)head.rotation.y=(Number(state.head_deg)||0)*Math.PI/180;
 const vertical=root.getObjectByName('DesktopOutletPivot');if(vertical)vertical.position.y=-(Number(state.outlet_drop_mm)||0)/1000;
 const wash=root.getObjectByName('WashHeadPivot');if(wash)wash.rotation.y=(Number(state.wash_head_deg)||0)*Math.PI/180;
 const lower=root.getObjectByName('LowerAssembly');
 if(lower){lower.visible=!!state.equipment_visible;const v=state.lower_offset_mm||[0,-690,-100];lower.position.set(v[0]/1000,(v[1]+690)/1000,(v[2]+100)/1000);}
 root.userData.waterState=structuredClone(state);root.updateMatrixWorld(true);return true;
}
export function waterDiagnostics(root){const h=root.getObjectByName('WaterHeadPivot'),l=root.getObjectByName('LowerAssembly');return h?{head_deg:h.rotation.y*180/Math.PI,lower_visible:l?.visible,lower_position:l?.position.toArray(),state:root.userData.waterState}:null;}
const labels={fit:'검사 항목 적합',unknown:'확인 필요',no_fit:'불가'};
export function mountWaterControls({box,placement,pid,viewer,api,put}){
 const panel=document.createElement('section');panel.className='water-controls';box.append(panel);let active=true,data,chain=Promise.resolve();
 const url=`/api/projects/${encodeURIComponent(pid)}/placements/${encodeURIComponent(placement.placement_id)}/water`;
 const show=()=>{if(!active)return;viewer.setWaterUtilities?.(data.site,data.state.equipment_visible);panel.querySelector('[data-result]').innerHTML=`<h3>${esc(data.result.status_label||labels[data.result.verdict])}</h3><p>외관·동작 미검증 / 실물 설치 검증 아님</p>`+data.result.rows.map(r=>`<details><summary>${esc(r.group)} · ${esc(r.id)} — ${esc(r.status_label||labels[r.verdict])}</summary><p>실제값: ${esc(JSON.stringify(r.actual)??'미확인')}<br>공식 기준: ${esc(JSON.stringify(r.official)??'미확인')}<br>남은 확인: ${esc(r.reason||r.remaining)}<br>입력 근거: ${esc(JSON.stringify(r.input_evidence))}<br>실측 지점: ${esc(r.measurement_point)}<br>선행 작업: ${esc(JSON.stringify(r.prerequisite_work))}</p></details>`).join('');};
 const save=body=>{panel.dataset.busy='1';const req=chain.then(()=>put(url,body));chain=req.catch(()=>{});return req.then(value=>{if(!active)return;data=value;viewer.setWaterState(placement.placement_id,data.state);show();panel.querySelector('[data-status]').textContent='선택한 정수기 저장됨';}).finally(()=>{panel.dataset.busy='0';});};
 api(url).then(v=>{if(!active)return;data=v;const st=data.state;
 panel.innerHTML=`<style>.water-controls{padding:14px;border-top:1px solid #ccc}.water-controls label{display:block;margin:12px 0}.water-controls input,.water-controls textarea{max-width:100%;box-sizing:border-box}.water-controls details{margin:8px 0;font-size:12px}.water-controls textarea{width:100%;height:200px}</style><h3>${esc(placement.sku)} 설치·동작</h3><p>싱크대 옆 상판 우선 검토. 다른 위치는 실제 설비 경로 확인 필요.</p>${Boolean(data.contract.motion?.preview_range_deg)?`<label>출수구 회전 미리보기 <output data-angle>${st.head_deg}°</output><input data-head aria-label="정수기 출수구 회전" type="range" min="${data.contract.motion.preview_range_deg[0]}" max="${data.contract.motion.preview_range_deg[1]}" value="${st.head_deg}"></label><p>180° 전체 범위만 공식 확인. 0° 기준·피벗은 추정입니다.</p>`:'<p>해당 SKU 동작 기준 미확인: 회전 조작 보류</p>'}<label><input data-equipment type="checkbox" ${st.equipment_visible?'checked':''}>설비 보기 (숨김 중에도 판정 유지)</label><label>상판 높이 mm <input data-height type="number" min="0" max="3000" value="${st.elevation_mm}"></label>${data.contract.placement==='under_sink'?`<fieldset><legend>하부 본체 이동 · 출수구 기준 mm</legend>${['X','Y','Z'].map((k,i)=>`<label>${k}<input data-lower="${i}" type="number" value="${st.lower_offset_mm[i]}"></label>`).join('')}<button data-move>하부 위치 저장</button></fieldset>`:''}<p data-status aria-live="polite"></p><details><summary>개발 검수용 현장 데이터</summary><p>mm / world XYZ. 실제 사용자용 설비 핀 연동은 미완료입니다. 확정하지 않은 항목은 null 유지.</p><textarea aria-label="정수기 현장 데이터">${esc(JSON.stringify(data.site,null,2))}</textarea><button data-site>현장 데이터 저장</button></details><div data-result></div>`;
 const state=()=>({...data.state,equipment_visible:panel.querySelector('[data-equipment]').checked,elevation_mm:Number(panel.querySelector('[data-height]').value),head_deg:Number(panel.querySelector('[data-head]')?.value||0)});
 panel.querySelector('[data-head]')?.addEventListener('input',()=>{const s=state();panel.querySelector('[data-angle]').textContent=s.head_deg+'°';viewer.setWaterState(placement.placement_id,s);});
 panel.querySelector('[data-head]')?.addEventListener('change',guard(()=>save({state:state()})));
 for(const k of ['[data-equipment]','[data-height]'])panel.querySelector(k).addEventListener('change',guard(()=>save({state:state()})));
 panel.querySelector('[data-move]')?.addEventListener('click',guard(()=>save({state:{...state(),lower_offset_mm:[...panel.querySelectorAll('[data-lower]')].map(e=>Number(e.value))}})));
 panel.querySelector('[data-site]').onclick=guard(()=>save({site:JSON.parse(panel.querySelector('textarea').value)}));show();
 if(data.contract.dual && data.contract.motion?.secondary_preview_range_deg){
 const label=document.createElement('label');label.innerHTML=`세척수 출수구 회전 미리보기 <input aria-label="세척수 출수구 회전" data-wash type="range" min="${data.contract.motion.secondary_preview_range_deg[0]}" max="${data.contract.motion.secondary_preview_range_deg[1]}" value="${data.state.wash_head_deg||0}">`;
 panel.querySelector('[data-result]').before(label);
 label.querySelector('input').oninput=e=>viewer.setWaterState(placement.placement_id,{...data.state,wash_head_deg:Number(e.target.value)});
 label.querySelector('input').onchange=guard(e=>save({state:{...data.state,wash_head_deg:Number(e.target.value)}}));
 }
 mountWaterSite(panel,()=>data,save);
 mountWaterSurface(panel,()=>data,save);
 mountWaterGeometry(panel,()=>data,save);
 mountWaterReview(panel,()=>data,save);
 if(data.contract.motion?.vertical_movement?.enabled){
 const maxTravel=data.contract.motion.vertical_movement.travel_mm;
  const label=document.createElement('label');label.innerHTML=`출수부 상하 이동 미리보기 (공식 최대 ${maxTravel}mm)<input aria-label="출수부 하강량 mm" data-drop type="range" min="0" max="${maxTravel}" step="1" value="${data.state.outlet_drop_mm||0}"><output>${data.state.outlet_drop_mm||0}mm</output><p>이동량은 공식값이며 움직이는 부품의 세부 형상은 미검증입니다.</p>`;
  panel.querySelector('[data-result]').before(label);
  label.querySelector('input').oninput=e=>{label.querySelector('output').textContent=e.target.value+'mm';viewer.setWaterState(placement.placement_id,{...data.state,outlet_drop_mm:Number(e.target.value)});};
  label.querySelector('input').onchange=guard(e=>save({state:{...data.state,outlet_drop_mm:Number(e.target.value)}}));
 }
 }).catch(e=>{if(active)panel.textContent=e.message});return()=>{active=false;viewer.setWaterUtilities?.({},false);panel.remove();};
}
