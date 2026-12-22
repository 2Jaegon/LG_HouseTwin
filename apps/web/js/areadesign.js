// 영역 ID가 하우니 초안의 경계다. 배치·설치 판정과 적용은 서버가 계산한다.
import { furnitureReviewStep, preparedChoices, surveyStep, SURVEY_QUESTIONS, guidanceChoices } from './hauniguided.js';
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const copy=v=>JSON.parse(JSON.stringify(v));
const fields=['kitchenCheckAnswers','viewed_skus','preserve_finishes','scope','wall_id','wall_range_mm','walls','skus','existing','wanted','needs','construction','priority','finish','skipped','budget_krw','pickMode','keepExisting','reference_id','style_label','clear','no_appliances','interests','selected_finishes','island_functions','island_seating','island_shapes','dining_mode','dining_seats','dining_mode_edited','dining_seats_edited','display_tall','hood_style','needs_wall','design_profile_id','design_profile_label'];
const defaults={kitchenCheckAnswers:{},viewed_skus:[],preserve_finishes:[],scope:null,wall_id:null,wall_range_mm:null,walls:null,skus:[],existing:{},wanted:[],needs:null,construction:null,priority:null,finish:[],skipped:[],budget_krw:null,pickMode:null,keepExisting:null,reference_id:null,style_label:null,clear:[],no_appliances:false,interests:[],selected_finishes:{},island_functions:['storage','sink','cooktop','mixed'],island_seating:0,island_shapes:null,dining_mode:'separate',dining_seats:2,display_tall:'prefer',hood_style:'hidden',needs_wall:false,design_profile_id:null,design_profile_label:null};
const surveyFields=['guide_survey','guide_budget_done','guide_fit','guide_fit_done'];
fields.push('generated_design','furniture_review_started','furniture_review_step','kitchen_finish_only','kitchen_photo_finishes');
defaults.generated_design=null;
defaults.furniture_review_started=false;
defaults.furniture_review_step=null;
defaults.kitchen_finish_only=false;
defaults.kitchen_photo_finishes=null;
fields.push(...surveyFields);
Object.assign(defaults,{guide_survey:false,guide_budget_done:false,guide_fit:null,guide_fit_done:false});
const snapshot=fs=>Object.fromEntries(fields.filter(k=>fs[k]!==undefined).map(k=>[k,copy(fs[k])]));
export const validDesignZones=zones=>(zones||[]).filter(z=>z.zone_id&&z.polygon_m?.length>=3&&z.polygon_m.every(p=>p.length===2&&p.every(Number.isFinite)));
/** 하우니가 바닥(3D·평면도)에 그릴 영역. 공간을 고르는 중이면 모두(picking), 골랐으면 그 영역만. 벽 한 면 설계·영역 편집 중에는 없음 */
export function floorZones(fs, selecting = false){
 if(!fs?.areaFirst||fs.ka||fs.scope==='wall')return {zones:[],picking:false};
 return fs.zone&&!selecting?{zones:[fs.zone],picking:false}:{zones:validDesignZones(fs.zones),picking:true};
}
export const designRegionToken=fs=>JSON.stringify([fs.zone?.zone_id||null,fs.zone?.polygon_m||null,fs.regionEpoch||0,fs.scope==='wall'?[fs.wall_id,fs.wall_range_mm]:null]);
const reset=fs=>Object.assign(fs,{guideOwnedForm:null,guideOwnedError:null,guideOwnedBusy:false,photoDesign:null,aiKitchenStyle:null,reviewPreviewLoading:false,kitchenCheckSelection:null,kitchenCheckPrompt:null,kitchenCheckStarted:false,recommendationFocus:null,catalogComparison:null,combination:null,plans:null,previewId:null,finishPlanId:null,error:null,busy:false,status:null,areaPreview:null,areaBusy:false,areaError:null,area:null,ka:null,detail:null,site:undefined,siteDirty:false,siteSaving:false,contextKey:null,planning_context:null,recommendation_key:null,recommendations:[],recommendationsLoading:false,pickingBaseWall:false,zonePickError:null,asked:null,guideOwnedForm:null,guideOwnedError:null,recommendation_seq:(fs.recommendation_seq||0)+1,requestSeq:(fs.requestSeq||0)+1,
 siteLoading:false,contextLoading:false,referencesLoading:false,wallRangeLoading:false,zoneLoading:false,siteError:null,contextError:null,referenceError:null,wallRangeError:null,zoneError:null,recommendationError:null,wallOptions:[],designProfiles:[],designProfilesLoading:false,designProfilesError:null,designProfilesKey:null,designProfilesNotes:[],designProfilesScopeStatus:null,designProfileError:null,designProfileNote:null});
// 영역과 낱말이 바뀐 요청은 이전 추천이나 미리보기를 이어받지 않는다.
export function designProfileRequest(fs){
 if(!fs.areaFirst||fs.scope!=='kitchen'||!fs.zone?.zone_id)return null;
 const words=[...new Set((fs.finish||[]).filter(w=>typeof w==='string').map(w=>w.trim()).filter(Boolean))];
 return words.length?{zone_id:fs.zone.zone_id,words}:null;
}
export const designProfileKey=fs=>{const req=designProfileRequest(fs);return req?JSON.stringify([designRegionToken(fs),req.words]):null;};
export const designProfileForZone=(assembly,zoneId)=>{
 if(!zoneId)return null;
 const id=assembly?.design_profiles_by_zone?.[zoneId]||(assembly?.design_profile_zone_id===zoneId?assembly.design_profile_id:null);
 return typeof id==='string'&&id?id:null;
};
export function clearKitchenStyleSuggestion(fs){
 fs.generated_design=null;
 fs.aiKitchenStyle=null;
 fs.kitchen_photo_finishes=null;
 if(furnitureReviewStep(fs)==='finish'&&!fs.photoDesign){
  fs.plans=null;
  fs.finishPlanId=null;
 }
}
export function changeDesignFinish(fs,words){
 if(JSON.stringify(fs.finish||[])===JSON.stringify(words))return false;
 fs.finish=[...words];fs.design_profile_id=null;fs.design_profile_label=null;
 clearKitchenStyleSuggestion(fs);
 Object.assign(fs,{designProfiles:[],designProfilesKey:null,designProfilesLoading:false,designProfilesError:null,designProfilesNotes:[],designProfilesScopeStatus:null,designProfileError:null,designProfileNote:null,previewId:null,areaPreview:null,areaBusy:false,areaError:null,status:null,busy:false,requestSeq:(fs.requestSeq||0)+1});
 return true;
}
export function chooseDesignProfile(fs,id){
 const p=(fs.designProfiles||[]).find(p=>p.profile_id===id&&p.ready_for_preview!==false);
 if(!p||!designProfileRequest(fs)||fs.design_profile_id===id)return false;
 clearKitchenStyleSuggestion(fs);
 Object.assign(fs,{design_profile_id:id,design_profile_label:p.label||'선택한 마감',previewId:null,areaPreview:null,busy:false,requestSeq:(fs.requestSeq||0)+1,designProfileError:null,designProfileNote:null,areaBusy:false,areaError:null,status:null});
 return true;
}
export function selectDesignZone(fs,zone){
 if(!validDesignZones([zone]).length)return false;
 if(fs.zone?.zone_id===zone.zone_id&&JSON.stringify(fs.zone.polygon_m)===JSON.stringify(zone.polygon_m))return false;
 const drafts={...(fs.areaDrafts||{})};if(fs.zone?.zone_id)drafts[fs.zone.zone_id]=snapshot(fs);
 Object.assign(fs,copy(defaults),{dining_mode_edited:false,dining_seats_edited:false},copy(drafts[zone.zone_id]||{}));
 fs.areaDrafts=drafts;fs.areaFirst=true;fs.legacyWall=false;fs.zone=copy(zone);
 fs.scope=zone.purpose==='kitchen'?'kitchen':'space';fs.wall_id=null;fs.wall_range_mm=null;
 fs.regionEpoch=(fs.regionEpoch||0)+1;fs.draftRev=(fs.draftRev||0)+1;
 fs.touched={...(fs.touched||{}),zone:fs.draftRev,scope:fs.draftRev};reset(fs);return true;
}
export function clearDesignZone(fs){
 const regions={...(fs.areaDrafts||{})};if(fs.zone?.zone_id)regions[fs.zone.zone_id]=snapshot(fs);
 Object.assign(fs,copy(defaults),{zone:null,areaDrafts:regions,dining_mode_edited:false,dining_seats_edited:false,regionEpoch:(fs.regionEpoch||0)+1,draftRev:(fs.draftRev||0)+1});
 fs.touched={...(fs.touched||{}),zone:fs.draftRev,scope:fs.draftRev};reset(fs);
}
export function areaDraftOf(fs){
 const regions=copy(fs.areaDrafts||{});if(fs.zone?.zone_id)regions[fs.zone.zone_id]=snapshot(fs);
 return {v:2,area_first:true,zone_id:fs.zone?.zone_id||null,regions};
}
export function restoreAreaDraft(fs,saved,zones){
 if(saved?.v!==2||saved.area_first!==true)return false;
 const valid=validDesignZones(zones);fs.areaFirst=true;fs.areaDrafts=Object.fromEntries(valid.filter(z=>saved.regions?.[z.zone_id]).map(z=>[z.zone_id,Object.fromEntries(fields.filter(k=>saved.regions[z.zone_id][k]!==undefined).map(k=>[k,copy(saved.regions[z.zone_id][k])]))]));
 const zone=valid.find(z=>z.zone_id===saved.zone_id);if(zone)selectDesignZone(fs,zone);
 return true;
}
// 공유 경계·겹치는 영역은 유일하지 않으므로 클릭으로 임의 선택하지 않는다.
const contains=(poly,[x,y])=>{let inside=false;for(let i=0,j=poly.length-1;i<poly.length;j=i++){
 const [ax,ay]=poly[j],[bx,by]=poly[i],cross=(x-ax)*(by-ay)-(y-ay)*(bx-ax);
 if(Math.abs(cross)<1e-7&&x>=Math.min(ax,bx)-1e-7&&x<=Math.max(ax,bx)+1e-7&&y>=Math.min(ay,by)-1e-7&&y<=Math.max(ay,by)+1e-7)return true;
 if((ay>y)!==(by>y)&&x<(bx-ax)*(y-ay)/(by-ay)+ax)inside=!inside;
 }return inside;};
export function designZoneAt(zones,point){if(!Array.isArray(point))return null;const hits=validDesignZones(zones).filter(z=>contains(z.polygon_m,point));return hits.length===1?hits[0]:null;}
export const needsBaseWall = fs => !!(fs?.areaFirst && fs.scope === 'kitchen' && fs.zone?.purpose === 'kitchen' && fs.needs_wall);
export function designWallOverlaps(zone,wall){
 if(!validDesignZones([zone]).length||!wall?.start||!wall?.end)return false;
 const a=wall.start,u=wall.end.map((v,i)=>v-a[i]),length=Math.hypot(...u);if(length<.05)return false;
 const cross=(v,w)=>v[0]*w[1]-v[1]*w[0],poly=zone.polygon_m;
 return [0,(wall.thickness_m||0)/2,-(wall.thickness_m||0)/2].some(offset=>{
  const origin=[a[0]-u[1]/length*offset,a[1]+u[0]/length*offset],ts=[0,1];
  for(let i=0;i<poly.length;i++){const c=poly[i],d=poly[(i+1)%poly.length],v=d.map((x,j)=>x-c[j]),ca=c.map((x,j)=>x-origin[j]),den=cross(u,v);
   if(Math.abs(den)>1e-10){const t=cross(ca,v)/den,s=cross(ca,u)/den;if(t>0&&t<1&&s>=0&&s<=1)ts.push(t);}
   else if(Math.abs(cross(ca,u))<1e-8)for(const p of [c,d]){const t=((p[0]-origin[0])*u[0]+(p[1]-origin[1])*u[1])/(length*length);if(t>0&&t<1)ts.push(t);}
  }
  ts.sort((x,y)=>x-y);return ts.slice(1).some((t,i)=>(t-ts[i])*length>.05&&contains(poly,origin.map((x,j)=>x+u[j]*(t+ts[i])/2)));
 });
}
export const purposeLabel=p=>({kitchen:'주방',living:'거실',bedroom:'방',room:'방',utility:'다용도실',balcony:'발코니',bathroom:'욕실',study:'서재',dining:'영역'}[p]||'영역');
/** 사람이 붙인 영역 이름, 없거나 내부 용도 값(kitchen 등) 그대로면 한글 용도 이름 */
export const zoneName=z=>z?.name&&z.name!==z.purpose?z.name:purposeLabel(z?.purpose);
export function designZoneLabel(zone,zones=[]){
 const name=zoneName(zone),same=zones.filter(z=>zoneName(z)===name);
 return same.length>1?`${name} ${same.findIndex(z=>z.zone_id===zone.zone_id)+1} · 도면 왼쪽 ${Math.min(...zone.polygon_m.map(p=>p[0])).toFixed(1)} m · 위쪽 ${Math.min(...zone.polygon_m.map(p=>p[1])).toFixed(1)} m`:name;
}
export function zoneMeasurements(z){
 const p=z?.polygon_m;if(!p?.length)return '';
 const xs=p.map(v=>v[0]),ys=p.map(v=>v[1]),area=Math.abs(p.reduce((s,a,i)=>{const b=p[(i+1)%p.length];return s+a[0]*b[1]-b[0]*a[1];},0))/2;
 return `${Math.round((Math.max(...xs)-Math.min(...xs))*1000).toLocaleString('ko-KR')} × ${Math.round((Math.max(...ys)-Math.min(...ys))*1000).toLocaleString('ko-KR')} mm · ${(area/3.305785).toFixed(2)}평`;
}
export function areaChoiceHtml(fs){
 const zones=validDesignZones(fs.zones);
 if(fs.hauni){
  const status=fs.zoneError?`<p role="alert">${esc(fs.zoneError)}</p>`:fs.zones===undefined?'<p role="status">등록 영역을 읽는 중…</p>':zones.length?'':'<p role="status">영역 수정에서 공간을 먼저 표시해 주세요.</p>';
  return `<section class="pfl-step" data-panel-section="location"><h4>3D 화면에서 꾸밀 영역을 눌러 주세요</h4>${status}${fs.zonePickError?`<p role="alert">${esc(fs.zonePickError)}</p>`:''}<button type="button" class="ghost small" data-hd-mark-area>영역 수정</button></section>`;
 }
 const same=z=>zones.filter(x=>zoneName(x)===zoneName(z)).length>1;
 return `<section class="pfl-step" data-panel-section="location"><h4>어느 공간을 꾸밀까요?</h4>${fs.zones===undefined?'<p class="hint-sm">등록 영역을 읽는 중…</p>':zones.length?`<div class="pfl-scopes">${zones.map(z=>`<button type="button" class="pfl-scope${fs.zone?.zone_id===z.zone_id?' on':''}" data-hd-zone="${esc(z.zone_id)}" aria-pressed="${fs.zone?.zone_id===z.zone_id}"><b>${esc(zoneName(z))}</b><small>${same(z)?`도면 왼쪽 ${Math.min(...z.polygon_m.map(p=>p[0])).toFixed(1)} m · 위쪽 ${Math.min(...z.polygon_m.map(p=>p[1])).toFixed(1)} m<br>`:''}${esc(zoneMeasurements(z))}</small></button>`).join('')}</div><p class="hint-sm">도면에서 영역을 눌러도 고를 수 있어요. 한 번에 한 영역만 설계해요.</p>`:''}${fs.zonePickError?`<p role="alert">${esc(fs.zonePickError)}</p>`:''}${fs.zoneError?`<p role="alert">${esc(fs.zoneError)}</p><button data-ka-retry>다시 읽기</button>`:''}<button type="button" class="ghost small" data-hd-mark-area>영역 표시하기</button></section>`;
}
export function areaFinishHtml(fs,h,{compact=false}={}){
 const finishes=h.areaFinishes?.()||[];
 return `<details class="${compact?'pfl-site hd-finish-parts':'pfl-step'}" data-panel-section="area-finishes"><summary>${compact?'부위별로 바꾸기':'이 영역 색·마감'}</summary>${['wall','floor'].map(kind=>`<p>${kind==='wall'?'벽지':'바닥'}</p><div class="re-chips">${compact?`<button type="button" class="ghost small" data-hd-area-finish="" data-kind="${kind}" aria-pressed="${!fs.selected_finishes?.[kind]}">현재 ${kind==='wall'?'벽지':'바닥'} 유지</button>`:''}${finishes.filter(f=>f.kind===kind).flatMap(f=>(f.tones||[]).map(t=>`<button type="button" class="ghost small${fs.selected_finishes?.[kind]?.id===f.id&&fs.selected_finishes?.[kind]?.tone===t.hex?' on':''}" data-hd-area-finish="${esc(f.id)}" data-kind="${kind}" data-tone="${esc(t.hex)}" aria-pressed="${fs.selected_finishes?.[kind]?.id===f.id&&fs.selected_finishes?.[kind]?.tone===t.hex}">${esc(t.name||f.label||f.id)}</button>`)).join('')||'<span class="hint-sm">사용 가능한 마감을 읽는 중이에요.</span>'}</div>`).join('')}${!compact&&Object.keys(fs.selected_finishes||{}).length?'<button type="button" class="ghost" data-hd-area-preview="finishes">영역 마감 미리보기</button>':''}<p class="hint-sm">선택한 영역에만 적용해요. 구분해 칠할 수 없는 면은 제한을 알려 드려요.</p></details>`;
}
export function photoPinsHtml(src, pins, { compact = false } = {}) {
  if (typeof src !== "string" || !/^data:image\/(?:jpeg|png|webp);base64,[a-z0-9+/=]+$/i.test(src) || !Array.isArray(pins)) return "";
  const labels = {upper:"상부장 도어", upper_side:"상부장 측판", lower:"하부장 도어", lower_side:"하부장 측판",
    counter:"조리대 상판", tall:"키큰장 도어", tall_side:"키큰장 측판", island:"아일랜드 도어",
    island_counter:"아일랜드 상판", island_side:"아일랜드 측판", backsplash:"벽 타일", wall:"벽", floor:"바닥"};
  const rows = pins.filter(p => p && Object.hasOwn(labels, p.surface) && /^#[0-9a-f]{6}$/i.test(p.hex)
    && Number.isInteger(p.x) && Number.isInteger(p.y) && Math.min(p.x,p.y)>=0 && Math.max(p.x,p.y)<=1000).slice(0,13);
  if (!rows.length) return "";
  return `<details class="bot-photo-pins"${compact ? '' : ' open'}><summary>${compact ? '사진 색 보기' : `사진에서 찍은 색 ${rows.length}곳`}</summary>
    <div class="bot-photo-map"><img src="${esc(src)}" alt="마감 위치를 표시한 레퍼런스 사진">
      ${rows.map((p,i)=>`<span aria-hidden="true" title="${labels[p.surface]}" style="--pin-x:${p.x/10}%;--pin-y:${p.y/10}%">${i+1}</span>`).join("")}
    </div><ol>${rows.map(p=>`<li><i aria-hidden="true" style="--swatch:${p.hex}"></i>${labels[p.surface]} <small>${p.hex.toUpperCase()}</small></li>`).join("")}</ol></details>`;
}

export function areaResultHtml(fs){
 if(fs.areaAction==='cabinet_finishes')return '';
 const p=fs.areaPreview, photo=fs.photoDesign?.preview==='finishes', finishOnly=fs.kitchen_finish_only;
 const title=fs.areaAction==='finishes'?'마감 미리보기':'미리보기';
 const progress=finishOnly?'기존 주방에 마감을 입히는 중…':'선택 영역의 설치·배치를 확인하는 중…';
 const condition=finishOnly?'가전·가구 배치 유지':p?.installation_status==='fit'?'배치 조건 확인':'설치 확인 필요';
 const applyLabel=finishOnly?'마감 적용':photo?'이 안 적용':'이 설계 적용';
 return `${fs.areaBusy?`<p role="status">${progress}</p>`:''}${fs.areaError?`<p class="pfl-err" role="alert" data-panel-section="results">${esc(fs.areaError)}</p>`:''}${p?`<section class="pfl-step" data-panel-section="results"><h4>${title}</h4>${(p.notes||[]).map(n=>`<p>${esc(typeof n==='string'?n:n.label)}</p>`).join('')}<p>${condition}</p>${p.can_apply===false?'':`<button type="button" class="primary" data-hd-area-apply${fs.areaBusy?' disabled':''}>${applyLabel}</button>`}<button type="button" class="ghost" data-hd-area-cancel>취소</button></section>`:''}`;
}

export function cabinetPhotoControlsHtml({ preview, busy, writing, error }) {
 const notice = error ? `<p role="alert">${esc(error)}</p>`
  : busy ? `<p role="status">${writing ? '저장 중…' : '사진 마감 입히는 중…'}</p>`
  : preview?.can_apply === false ? '<p role="status">바꿀 마감이 없어요.</p>' : '';
 const apply = preview && preview.can_apply !== false ? `<button type="button" class="primary small" data-photo-finish-apply${busy ? ' disabled' : ''}>적용</button>` : '';
 return `${notice}<div class="chips">${apply}<button type="button" class="ghost small" data-photo-finish-cancel${writing ? ' disabled' : ''}>${preview?.can_apply === false || error ? '닫기' : '취소'}</button></div>`;
}
/** 배치안의 스캔 가구 자세를 평면도와 3D에 같은 기준으로 적용한다. */
export function previewObjectPoses(room, poses = {}, base = {}) {
  const offsets = {};
  const objects = room.objects.map(object => {
    const next = poses[object.object_id];
    if (!next) return object;
    const previous = base[object.object_id];
    const [x, y, z] = object.position;
    const yaw = object.yaw_rad ?? 0;
    const [oldX, oldZ] = previous?.center_xz || [x, z];
    const [nextX, nextZ] = next.center_xz || [oldX, oldZ];
    const nextYaw = next.yaw_rad ?? yaw;
    if (oldX === nextX && oldZ === nextZ && (previous?.yaw_rad ?? yaw) === nextYaw) return object;
    offsets[object.object_id] = [nextX - x, nextZ - z, nextYaw - yaw];
    return { ...object, position: [nextX, y, nextZ], yaw_rad: nextYaw };
  });
  return { room: Object.keys(offsets).length ? { ...room, objects } : room, offsets };
}

export function candidateDesignSpec(fs,candidate){
 const spec={...candidate.spec};if(!fs.areaFirst||fs.scope!=='kitchen')return spec;
 if(!fs.zone?.zone_id||spec.zone_id!==fs.zone.zone_id)throw new Error('선택 영역이 미리보기와 달라요. 배치안을 다시 만들어 주세요');
 if(Object.keys(fs.selected_finishes||{}).length)spec.area_finishes={...spec.area_finishes,...copy(fs.selected_finishes)};
 if(fs.design_profile_id&&!fs.generated_design&&!fs.photoDesign&&!(spec.design_profile_id&&furnitureReviewStep(fs)==='finish')){
  spec.design_profile_id=fs.design_profile_id;
 }
 if(fs.preserve_finishes?.length)spec.preserve_finishes=[...fs.preserve_finishes];
 return spec;
}
export function applianceChoiceMode(choice){
 if(choice?.action==='appliances')return choice.mode==='manual'?'manual':'recommend';
 return choice?.say==='새 가전을 추천해 줘'?'recommend':null;
}
export function areaChatQuestion(summary){
 if(!summary?.zone_id)return summary?.zone_picker_3d?'3D 화면에서 꾸밀 영역을 눌러 주세요.':'어느 공간을 꾸밀까요?';
 if(summary.needs_wall && summary.zone_purpose==='kitchen')return '어느 벽에 놓을까요?';
 if(summary.asked==='finish_profiles')return '이 영역에 적용할 색·마감 조합을 골라 주세요.';
 if(summary.guided_kitchen){
  if(!summary.appliance_mode)return '가전을 어떻게 준비할까요?';
  if(summary.appliance_mode==='buy')return '새로 살 가전을 어떻게 고를까요?';
  const step=surveyStep(summary);
  if(step)return SURVEY_QUESTIONS[step];
  if(summary.appliance_mode==='keep')return '왼쪽에서 유지할 가전의 모델명이나 크기를 확인해 주세요.';
  if(summary.appliance_mode==='none')return '어떤 가구와 색·마감을 바꿀까요?';
 }
 if(!summary.no_appliances&&['recommend','manual'].includes(summary.appliance_mode))return `${zoneName({name:summary.zone_name,purpose:summary.zone_purpose})}에 놓을 가전을 골라보세요`;
 if(summary.asked==='priority'&&!summary.priority)return '수납과 동선 중 어느 쪽이 더 중요해요?';
 if(summary.asked==='finish'&&!summary.finish?.length)return '이 영역의 색·마감은 어떻게 할까요?';
 if(summary.zone_purpose==='kitchen')return summary.no_appliances||summary.skus?.length||summary.existing?'가구·마감은 어떻게 바꿀까요?':'어떤 가전을 쓰실래요?';
 return summary.interests?.length?'더 바꾸고 싶은 항목이 있나요?':'무엇을 바꾸고 싶으세요?';
}
export function areaChatChoices(summary){
 if(summary?.zone_picker_3d&&!summary.zone_id)return [];
 if(summary?.zone_id && summary.needs_wall && summary.zone_purpose==='kitchen')return [{label:'도면에서 벽 고르기',action:'base-wall'}];
 if(summary?.asked==='finish_profiles')return [{label:'색·마감 보기',action:'finish-profiles'}];
 if(summary?.guided_kitchen){
  if(!summary.appliance_mode||summary.appliance_mode==='buy')return preparedChoices(summary.appliance_mode);
  const step=surveyStep(summary);
  if(step)return guidanceChoices(step);
  if(summary.appliance_mode==='keep')return [{label:'유지할 가전 입력',action:'prepare',mode:'keep'}];
  if(summary.appliance_mode==='none')return [{label:'가구 고르기',action:'browse',tab:'builtin'},{label:'색·마감 고르기',action:'finish-profiles'}];
 }
 if(summary.guided_kitchen&&['recommend','manual'].includes(summary.appliance_mode))return [
  {label:'가전 목록 보기',action:'appliances',mode:summary.appliance_mode},
  ...(summary.skus?.length?[{label:'가전 선택 완료',action:'complete-appliances'}]:[])];
 if(summary?.zone_purpose==='kitchen'&&!summary.no_appliances&&['recommend','manual'].includes(summary.appliance_mode))return [{label:'추천 목록 보기',action:'appliances',mode:'recommend'},{label:'직접 모델 고르기',action:'appliances',mode:'manual'},...(summary.skus?.length?[{label:'배치안 보기',say:'미리보기 만들어줘'}]:[])];
 if(summary.asked==='priority'&&!summary.priority)return [{label:'수납',say:'수납이 더 중요해요'},{label:'동선',say:'동선이 더 중요해요'},{label:'나중에',say:'나중에 확인할게요'}];
 if(summary.asked==='finish'&&!summary.finish?.length)return [{label:'왼쪽에서 마감 고르기',action:'finishes'},{label:'현재 마감 유지',say:'마감은 나중에 확인할게요'}];
 const p=summary?.zone_purpose;
 if(p==='kitchen'&&(summary.no_appliances||summary.existing)&&!summary.skus?.length)return [{label:'가구 고르기',action:'browse',tab:'builtin'},{label:'마감 선택',action:'finishes'}];
 if(p==='kitchen'&&summary.skus?.length)return [{label:'가전 더 추가',action:'appliances',mode:'recommend'},{label:'배치안 보기',say:'미리보기 만들어줘'},{label:'마감 선택',action:'finishes'}];
 if(p==='kitchen')return [{label:'기존 가전 유지',say:'기존 가전을 유지할게요'},{label:'새 가전 추가',action:'appliances',mode:'recommend'},{label:'가전 없이 가구·마감만',say:'가전 없이 가구와 마감만 바꿀게요'}];
 const items=p==='living'?[['TV장','TV장을 추가할게요'],['소파','소파를 보고 싶어요'],['수납','수납을 추가할게요'],['조명·마감','조명과 마감을 바꿀게요']]:['bedroom','room','study'].includes(p)?[['침대','침대를 보고 싶어요'],['책상','책상을 추가할게요'],['옷장·수납','옷장과 수납을 보고 싶어요'],['마감','마감을 바꿀게요']]:[['수납','수납을 보고 싶어요'],['조명','조명을 보고 싶어요'],['마감','마감을 바꿀게요']];
 return items.map(([label,say])=>({label,say}));
}
export function spaceFlowHtml(fs,h){
 const living=fs.zone?.purpose==='living',bedroom=['bedroom','room','study'].includes(fs.zone?.purpose),items=living?[['sofa','소파'],['tv_storage','TV장'],['storage','수납'],['lighting','조명'],['finishes','마감']]:bedroom?[['bed','침대'],['desk','책상'],['wardrobe','옷장'],['storage','수납'],['finishes','마감']]:[['storage','수납'],['lighting','조명'],['finishes','마감']];
 const existing=h.areaExisting?.()||[];
 return `<section class="pfl-step" data-panel-section="interests"><h4>무엇을 바꾸고 싶으세요?</h4><div class="re-chips">${items.map(([id,label])=>`<button type="button" class="ghost small" data-hd-interest="${id}" aria-pressed="${(fs.interests||[]).includes(id)}">${label}</button>`).join('')}</div><p class="hint-sm">기존 가구는 기본 유지해요. 필요한 항목만 골라 주세요.</p>${existing.length?`<details><summary>유지할 가전·가구 ${existing.length}개</summary><ul>${existing.map(x=>`<li>${esc(x.name||x.sku||x.id)}</li>`).join('')}</ul></details>`:''}${living&&fs.interests?.includes('tv_storage')?'<button type="button" class="primary" data-hd-area-preview="tv_storage">TV장 배치 미리보기</button>':''}<p class="hint-sm">${living?'TV장 자동 배치를 비교하거나 나머지 가구를 직접 배치할 수 있어요.':'가전은 미리보기에서 배치를 확인하고, 가구는 직접 골라 수동 배치해 주세요.'}</p><button type="button" class="ghost" data-hd-browse="furniture">가구 고르기 · 수동 배치</button>${living?'<button type="button" class="ghost small" data-hd-browse="decor">조명·소품 고르기</button>':''}</section>${areaFinishHtml(fs,h)}${areaResultHtml(fs)}`;
}
