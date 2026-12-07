import {esc,guard} from './core.js';
import {commerceHtml} from './laundry-commerce.js';
import {mountFieldSurvey,installationChecksHtml} from './laundry-field-survey.js';
import {mountStackingChooser} from './laundry-stacking.js';
export const LAUNDRY_SKUS=new Set(['FX25GAR','FX25EAR','RD20ENER','FG24EN','RG20GN']);
export function applyLaundryPose(root,state={}){
  const meta=root.userData.laundryMotion;if(!meta)return false;
  const node=root.getObjectByName('DoorHinge');if(!node)return false;
  node.rotation.y=-Math.max(0,Math.min(meta.angle_deg,Number(state.door_deg)||0))*Math.PI/180;
  root.userData.laundryState=structuredClone(state);root.updateMatrixWorld(true);return true;
}
export function laundryDiagnostics(root){const n=root.getObjectByName('DoorHinge'),colors=new Set();root.traverse(o=>{if(o.isMesh&&o.material?.name==='finish')colors.add('#'+o.material.color.getHexString());});return root.userData.laundryMotion&&n?{door_deg:-n.rotation.y*180/Math.PI,sku:root.userData.catalogAsset,finish_colors:[...colors],preview_only:true}:null;}
const label={confirmed:'조합 호환 확인',incompatible:'호환 불가',needs_confirmation:'호환 확인 필요',not_applicable:'해당 없음',unsupported:'미지원',unverified:'미확인',selected_documented:'문서상 키트 선택됨',missing:'필요 키트 미선택',unknown:'확인 필요',no_fit:'현재 조건에서 불가',conditional:'조건부',pass:'검사 통과',fit:'검사한 항목 기준 적합'};
export function resultHtml(r){
 if(!r)return '';
 return `<div class="laundry-result"><h4>통합 설치 결과</h4><p data-combo>조합: ${esc(label[r.compatibility.status]||r.compatibility.status)}</p><p data-kit>문서상 키트: <b>${esc(r.compatibility.recommended_kit||'확인 필요')}</b> · ${esc(label[r.compatibility.kit_status]||'해당 없음')}</p><p data-bluetooth>블루투스: ${esc(label[r.compatibility.bluetooth]||r.compatibility.bluetooth)}</p><p data-verdict><b>${esc(r.site.label)}</b></p>${r.preview_only?'<p>직렬 조립 치수 미확인 · 배치는 미리보기입니다.</p>':''}${installationChecksHtml(r)}<details><summary>문 중간 각도·전체 범위 미리보기</summary><p>${esc(r.motion.reason)}</p><p>${r.motion.sampled_angles}개 각도 표본 · 미리보기 간섭 표본 ${r.motion.hits.length}개</p><p>두 문 동시 사용 범위 겹침 미리보기: ${r.motion.simultaneous_swept_enclosures_overlap_preview==null?'해당 없음':r.motion.simultaneous_swept_enclosures_overlap_preview?'있음':'미발견'}</p></details><p>${esc(r.statement)}</p>${commerceHtml(r.commerce)}</div>`;
}
export function mountLaundryControls({box,project,placement,pid,viewer,api,put,refresh}){
  let alive=true,data,queue=Promise.resolve(),pending=0;const desired=new Map();const panel=document.createElement('section');panel.className='laundry-controls';box.append(panel);
  const url=`/api/projects/${pid}/placements/${placement.placement_id}/laundry`;
  panel._diagnostics=()=>({motion:viewer.laundryDiagnostics(placement.placement_id),asset:viewer.assetDiagnostics(placement.sku)});
  const save=body=>{pending++;panel.dataset.motionBusy='true';if(body.state)desired.set(placement.placement_id,body.state);queue=queue.catch(()=>{}).then(async()=>{const latest=await put(url,body);if(!alive)return;data=latest;for(const m of data.members)viewer.setLaundryState(m.placement_id,desired.get(m.placement_id)||m.laundry_state);if(body.mode||body.offer_sku||'kit' in body){await refresh(true);}else {panel.querySelector('[data-results]').innerHTML=resultHtml(data.result);panel.querySelector('[data-purchase]').textContent='같은 설치 판정 전달 · '+data.result.site.label;panel.querySelector('[data-save]').textContent='저장됨';if(body.site)render();} });return queue.finally(()=>{pending--;if(alive)panel.dataset.motionBusy=String(pending>0);});};
  api(url).then(d=>{if(!alive)return;data=d;render();}).catch(e=>{if(alive)panel.textContent=e.message;});
  function render(){
    const g=data.group,st=data.state,m=data.contract;const others=data.stacking?.options||[];
    panel.innerHTML=`<style>.laundry-controls{border-top:1px solid #ccc;margin-top:16px;padding-top:14px}.laundry-controls label{display:grid;gap:5px;margin:10px 0;font-size:12px}.laundry-controls input[type=range]{width:100%}.laundry-controls p{font-size:12px;line-height:1.6;overflow-wrap:anywhere}.laundry-controls textarea{max-width:100%;box-sizing:border-box;width:100%}.laundry-controls input,.laundry-controls select{max-width:100%;box-sizing:border-box}.laundry-result{padding:10px;background:#f2f4f1;margin-top:12px}.laundry-commerce a[data-set-buy]{display:inline-block;padding:10px 12px;background:#5b6553;color:#fff;border-radius:8px;text-decoration:none}.laundry-stack-card{margin:12px 0;padding:12px;border:1px solid #bfc9bd;border-radius:10px;background:#f4f7f2}.laundry-stack-card h4{margin:0 0 10px}.stack-state{display:inline-block;border-radius:16px;padding:5px 10px;background:#dfeadd;font-size:13px}.laundry-stack-card[data-stack-status=incompatible] .stack-state{background:#f6dddd}.laundry-stack-card[data-stack-status=needs_confirmation] .stack-state{background:#fff0c6}.stack-order{display:grid;gap:5px;margin-top:12px}.stack-order>div{padding:9px;border:1px solid #bfc9bd;border-radius:5px;background:white}.stack-order>small{text-align:center;font-size:12px}.laundry-controls button:disabled{opacity:.5;cursor:not-allowed}.laundry-controls fieldset{margin:10px 0;border:1px solid #ddd}</style>
      <h3>세탁·건조 배치</h3><p>${esc(m.full_sales_code)} · ${esc(data.result.commerce?.unit_sales.find(r=>r.sku===m.sku)?.label||'판매 상태 미확인')}<br>현재 주문 가능 여부와 현장 설치 결과를 별도로 표시합니다.</p>
      <label>공식 조합<select data-offer>${(data.offers||[]).map(o=>`<option value="${esc(o.sku)}">${esc(o.sku)} · ${o.purpose==='placement_validation'?'직렬 배치 검수용':'공식몰 세트 시연용'}</option>`).join('')}</select></label><button class="small" data-apply-offer ${others.length?'':'disabled'}>선택한 두 제품을 이 구성으로 교체</button><p>구성 교체 시 현장 입력은 다시 확인합니다.</p>
      <label>${m.category==='dryer'?'아래에 둘 세탁기':'위에 둘 건조기'}<select data-partner>${others.length?others.map(x=>`<option value="${esc(x.partner_id)}" ${x.current_group?'selected':''}>${esc(x.partner_sku)} · ${esc(x.label)}${x.required_kit?' · '+esc(x.required_kit):''}</option>`).join(''):'<option value="">짝 제품을 공간에 먼저 배치하세요</option>'}</select></label>
      <div data-stack-view></div><button data-stack-apply class="small">건조기를 위에 배치</button>
      <label>배치 방식<select data-mode><option value="standalone">단독 배치</option><option value="parallel">나란히 배치</option><option value="stacked">세탁기 아래 · 건조기 위</option></select></label><button data-apply-mode class="small">배치 방식 적용</button>
      <label>키트<select data-kit-select><option value="">미선택</option>${['WMKITG','WMKITE','WMKITK','WMKITE1'].map(k=>`<option ${g.kit===k?'selected':''}>${k}</option>`).join('')}</select></label><p>문서상 추천과 다른 키트는 적용 확인이 필요합니다. 물리적 불가를 뜻하지 않습니다.</p>
      <h4>두 문 개별 조작 · 시각화 추정</h4>${data.members.map(x=>`<label>${esc(x.sku)} <output data-angle="${esc(x.placement_id)}">${x.laundry_state?.door_deg||0}°</output><input aria-label="${esc(x.sku)} 문 각도" data-door="${esc(x.placement_id)}" type="range" min="0" max="${x.preview_angle_deg??120}" step="1" value="${x.laundry_state?.door_deg||0}"></label>`).join('')}
      <p>열림 방향은 모델 공식 사진으로 확인했습니다. 축·최대각·손잡이 돌출의 실측은 미확인입니다.</p><p data-save aria-live="polite"></p>
      <button class="small ghost" data-camera>제품 보기</button>
      <div data-field-survey></div>
      <div data-results>${resultHtml(data.result)}</div><details><summary>구매·하우니 전달 결과</summary><p>배치 카드와 같은 판정 결과를 읽습니다. 실제 하우니 대화 화면 연결은 미검수입니다.</p><p data-purchase>${'같은 설치 판정 전달'} · ${esc(data.result.site.label)}</p></details>`;
    panel.querySelector('[data-mode]').value=g.mode;panel.querySelector('[data-kit-select]').disabled=g.mode!=='stacked';if(data.result.commerce?.offer_sku)panel.querySelector('[data-offer]').value=data.result.commerce.offer_sku;
    panel.querySelector('[data-apply-mode]').onclick=guard(()=>save({mode:panel.querySelector('[data-mode]').value,partner_id:panel.querySelector('[data-partner]').value||null}));
    panel.querySelector('[data-kit-select]').onchange=guard(e=>save({kit:e.target.value||null}));
    panel.querySelectorAll('[data-door]').forEach(input=>{
      let timer;input.oninput=()=>{panel.dataset.motionBusy='true';desired.set(input.dataset.door,{door_deg:Number(input.value)});viewer.setLaundryState(input.dataset.door,desired.get(input.dataset.door));panel.querySelector(`[data-angle="${input.dataset.door}"]`).textContent=input.value+'°';clearTimeout(timer);timer=setTimeout(()=>input.onchange(),250);};
      input.onchange=guard(async()=>{clearTimeout(timer);const id=input.dataset.door;const body={state:{door_deg:Number(input.value)}};if(id===placement.placement_id)return save(body);panel.dataset.motionBusy='true';queue=queue.catch(()=>{}).then(()=>put(`/api/projects/${pid}/placements/${id}/laundry`,body)).then(d=>{if(alive){data.result=d.result;panel.querySelector('[data-results]').innerHTML=resultHtml(d.result);panel.dataset.motionBusy='false';}});return queue;});
    });
    panel.querySelector('[data-apply-offer]').onclick=guard(()=>save({offer_sku:panel.querySelector('[data-offer]').value,partner_id:panel.querySelector('[data-partner]').value||null}));
    mountFieldSurvey(panel,data,save);
    mountStackingChooser(panel,data,save);
    panel.querySelector('[data-camera]').onclick=()=>{const a=placement.yaw_rad,c=placement.center_xz;viewer.setCamera({pos:[c[0]+Math.cos(a)*2.9-Math.sin(a)*.9,g.mode==='stacked'?2.1:1.2,c[1]+Math.sin(a)*2.9+Math.cos(a)*.9],target:[c[0],g.mode==='stacked'?1:.5,c[1]]});};
  }
  return ()=>{alive=false;panel.remove();};
}
