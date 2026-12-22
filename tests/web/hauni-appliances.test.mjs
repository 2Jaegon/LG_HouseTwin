import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';
import * as draft from '../../apps/web/js/designdraft.js';
import {newFlow} from '../../apps/web/js/planflow.js';
import * as areas from '../../apps/web/js/areadesign.js';
import {areaChatQuestion,areaChatChoices,selectDesignZone} from '../../apps/web/js/areadesign.js';
import {loadRecommendations} from '../../apps/web/js/kitchenrecommendations.js';
const kitchen={zone_id:'k',purpose:'kitchen',name:'kitchen',polygon_m:[[0,0],[5,0],[5,4],[0,4]]};
const living={...kitchen,zone_id:'l',purpose:'living',name:'거실'};
function fresh(){const f=Object.assign(newFlow(),{hauni:true,areaFirst:true,zones:[kitchen,living],existing:{old:{sku:'OLD',mode:'keep'}}});selectDesignZone(f,kitchen);f.existing={old:{sku:'OLD',mode:'keep'}};return f;}
const products={D:{sku:'D',name:'식기세척기 D',category:'dishwasher',product_dims_mm:{w:600,h:815,d:600}},R:{sku:'R',name:'냉장고 R',category:'refrigerator',product_dims_mm:{w:900,h:1800,d:700}}};
const h={category:s=>products[s]?.category,nameOf:s=>products[s]?.name||s,info:s=>products[s],price:()=>null,existingList:()=>({target:[],other:[],unverified:[]})};

test('추천 단계는 공유 요약·채팅에 남으며 이전 질문 대신 추천 열기 버튼을 보인다',()=>{
 const f=fresh();draft.applyPatch(f,{recommend:true,no_appliances:false},f.draftRev,h);
 const s=draft.designSummary(f);assert.equal(s.appliance_mode,'recommend');assert.equal(s.zone_id,'k');assert.equal(s.zone_name,'주방');
 assert.doesNotMatch(areaChatQuestion(s),/어떤 가전을 쓰실래요/);assert.ok(areaChatChoices(s).some(c=>c.action==='appliances'));
});
test('명시적 추가만 공유 선택을 바꾸며 기존 유지 가전은 보존한다',()=>{
 assert.equal(typeof draft.addDesignSku,'function');const f=fresh();f.no_appliances=true;f.pickMode='keep';
 const before=JSON.stringify(f.existing);f.detail='D';draft.designPanelHtml(f,h);assert.deepEqual(f.skus,[]);
 assert.equal(draft.addDesignSku(f,'D'),true);assert.equal(draft.addDesignSku(f,'R'),true);assert.deepEqual(f.skus,['D','R']);assert.equal(f.no_appliances,false);assert.equal(JSON.stringify(f.existing),before);assert.deepEqual(draft.designSummary(f).skus,['D','R']);
});
test('식기세척기를 요청하면 이전에 본 냉장고보다 먼저 표시한다',()=>{
 const f=fresh();f.pickMode='recommend';f.wanted=['refrigerator','dishwasher'];f.cat='dishwasher';f.recommendations=[{sku:'R'},{sku:'D'}];
 const html=draft.designAppsHtml(f,h);assert.ok(html.indexOf('data-hd-rec-category="dishwasher"')>=0);assert.ok(html.indexOf('data-hd-rec-category="dishwasher"')<html.indexOf('data-hd-rec-category="refrigerator"'));assert.match(html,/>설계에 추가<\/button>/);
});
test('요청 실패·빈 추천·로딩은 구분하고 선택을 지우지 않는다',async()=>{
 const f=fresh();f.pickMode='recommend';f.skus=['R'];await loadRecommendations(f,async()=>{throw Error('연결 실패');},'p');
 const error=draft.designAppsHtml(f,h);assert.match(error,/연결 실패/);assert.match(error,/data-pf-recommendations-retry/);assert.doesNotMatch(error,/추천할 모델을 찾지 못/);assert.match(error,/직접 모델 고르기/);assert.deepEqual(f.skus,['R']);
 await loadRecommendations(f,async()=>({recommendations:[],planning_context:{}}),'p',{force:true});const empty=draft.designAppsHtml(f,h);assert.match(empty,/추천할 모델을 찾지 못/);assert.doesNotMatch(empty,/연결 실패/);assert.match(empty,/직접 모델 고르기/);
 f.recommendationsLoading=true;assert.doesNotMatch(draft.designAppsHtml(f,h),/추천할 모델을 찾지 못/);
});
test('같은 요청과 중복 추천 행은 선택 가전·추천 목록을 중복시키지 않는다',async()=>{
 const f=fresh();f.skus=['R'];let calls=0;const api=async()=>{calls++;return {recommendations:[{sku:'D',rank:1},{sku:'D',rank:1}]};};
 await loadRecommendations(f,api,'p');await loadRecommendations(f,api,'p');assert.equal(calls,1);assert.deepEqual(f.recommendations.map(r=>r.sku),['D']);assert.deepEqual(f.skus,['R']);
});
test('이전 영역의 늦은 결과는 새 영역이나 기존 선택을 덮지 않는다',async()=>{
 const f=fresh();let done;const pending=loadRecommendations(f,()=>new Promise(r=>{done=r;}),'p');selectDesignZone(f,living);done({recommendations:[{sku:'D'}]});await pending;assert.equal(f.zone.zone_id,'l');assert.deepEqual(f.recommendations,[]);assert.deepEqual(f.skus,[]);
});
function actual(file,name,env){const s=fs.readFileSync(new URL(`../../apps/web/js/${file}.js`,import.meta.url),'utf8'),a=s.indexOf(`\n  const ${name} =`)+1,b=s.indexOf('\n  };',a);assert.ok(a>0&&b>a,`${name} entry point`);return vm.runInNewContext(`(()=>{${s.slice(a,b+5)};return ${name};})()`,{waitingPhoto:null,photoEpoch:0,aimAt:{},cabSession:null,scopeOf:()=>null,isOutOfScope:()=>false,showScope(){},...env});}
function actualOpen(env){env.revealPane??=()=>{};env.focusAppliances=actual('wallrun','focusAppliances',env);return actual('wallrun','openAppliances',env);}

test('whole-kitchen chat preview does not show a second unrelated question while the appliance check runs',async()=>{
 const wait={innerHTML:''},editor={
  hauni:()=>true, regionToken:()=>1, draftRev:()=>0, designSummary:()=>({}),
  applyResponse:()=>({actions:['preview'],ready:true,kept:[]}), checksKitchenAppliances:()=>true,
  asked(){assert.fail('the older recommendation question must not replace the preview check');}
 };
 const env={pid:'p',botForm:{dataset:{}},bot:{classList:{add(){},remove(){}}},say:()=>wait,esc:String,DOTS:'...',
  document:{getElementById:()=>null},runEd:editor,syncHauniPrompt(){},kit:{active:()=>false},botLog:{scrollTop:0,scrollHeight:0},
  post:async()=>({type:'design_draft',message:'수납과 동선 중 어느 쪽이 더 중요해요?',patch:{preview:true},ask:{key:'priority',choices:[{label:'동선'}]}})};
 await actual('remodel','ask',env)('배치안 보여줘');
 assert.match(wait.innerHTML,/가전을 확인할게요/);
 assert.doesNotMatch(wait.innerHTML,/수납과 동선|data-hd-say/);
});

test('채팅의 가전 선택 버튼은 숨겨진 가전 탭을 연 뒤 추천 첫 카드로 이동한다',()=>{
 const f=fresh(), events=[];
 const pane={},card={scrollIntoView(){events.push('scroll');}};
 const open=actualOpen({st:{flow:f},closed:false,locationReady:()=>true,chooseApplianceMode:draft.chooseApplianceMode,touch:draft.touch,flowOff(){},render(){},
  revealPane(target){assert.equal(target,pane);events.push('reveal');},mount:{querySelector:s=>s==='[data-hd-top]'?card:pane}});
 assert.equal(open('recommend'),true);
 assert.deepEqual(events,['reveal','scroll']);
});

test('추천 열기는 같은 초안을 유지하고 왼쪽 상품 영역을 한 번에 연다',()=>{
 const f=fresh();f.skus=['R'];f.no_appliances=true;f.pickMode='keep';let scrolls=0,renders=0;
 const open=actualOpen({st:{flow:f,writing:false},closed:false,locationReady:()=>true,chooseApplianceMode:draft.chooseApplianceMode,touch:draft.touch,flowOff(){},render(){renders++;},mount:{querySelector:()=>({scrollIntoView(){scrolls++;}})}});
 assert.equal(open('recommend'),true);assert.equal(scrolls,1);assert.equal(renders,1);assert.equal(f.pickMode,'recommend');assert.equal(f.no_appliances,false);assert.deepEqual(f.skus,['R']);assert.deepEqual(f.existing,{old:{sku:'OLD',mode:'keep'}});
});

test('추천 열기는 미완료 예산 설문을 거치지 않고 가전 카드로 간다',()=>{
 const f=fresh();Object.assign(f,{guide_survey:true,pickMode:'recommend',needs:{wanted:['dishwasher']},recommendations:[{sku:'D',category:'dishwasher'}]});
 const helpers={...h,peopleCount:()=>6};
 assert.doesNotMatch(draft.designAppsHtml(f,helpers),/data-hd-product="D"/);
 const state={flow:f,folded:true};
 const open=actualOpen({st:state,closed:false,locationReady:()=>true,chooseApplianceMode:draft.chooseApplianceMode,touch:draft.touch,flowOff(){},render(){},mount:{querySelector:()=>null}});
 assert.equal(open('recommend'),true);
 assert.equal(state.folded,false);
 assert.equal(state.hdTab,'apps');
 assert.match(draft.designAppsHtml(f,helpers),/data-hd-product="D"/);
});
test('좁은 화면의 추천 열기와 채팅 복귀는 기존 보기 전환을 공유한다',()=>{
 const views=[];const show=actual('remodel','showHauniAppliances',{runEd:{openAppliances:mode=>mode==='recommend'},setHauniView:view=>views.push(view)});
 assert.equal(show('recommend'),true);assert.deepEqual(views,['mine']);assert.equal(show('manual'),false);assert.deepEqual(views,['mine']);
 const buttons=['mine','chat'].map(v=>({dataset:{hdView:v},setAttribute(k,v){this[k]=v;}}));let chat=false,opened=0;
 const change=actual('remodel','setHauniView',{studio:{classList:{toggle:(k,v)=>chat=v}},document:{querySelectorAll:()=>buttons},openBot(){opened++;}});
 change('mine');assert.equal(chat,false);change('chat');assert.equal(chat,true);assert.equal(opened,1);assert.equal(buttons[1]['aria-pressed'],'true');assert.equal(buttons[0]['aria-pressed'],'false');
});
test('assist 요청 실패는 현재 선택을 보존하고 같은 영역에서만 재시도를 허용한다',async()=>{
 const f=fresh();f.skus=['R'];const wait={innerHTML:'',insertAdjacentHTML(_where,s){this.innerHTML+=s;},querySelector:()=>({})};
 const editor={hauni:()=>true,draftRev:()=>0,regionToken:()=>f.zone.zone_id,designSummary:()=>draft.designSummary(f)};
 let calls=0;const e={pid:'p',botForm:{dataset:{}},bot:{classList:{add(){},remove(){}}},say:()=>wait,esc:String,DOTS:'...',document:{getElementById:()=>null},runEd:editor,syncHauniPrompt(){},kit:{active:()=>false},post:async()=>{calls++;throw Error('request failed');},botLog:{scrollTop:0,scrollHeight:0}};
 await actual('remodel','ask',e)('새 가전을 추천해 줘');assert.equal(calls,1);assert.match(wait.innerHTML,/data-hd-retry/);assert.match(wait.innerHTML,/기존 선택/);assert.deepEqual(f.skus,['R']);assert.equal(f.zone.zone_id,'k');
});

test('the general area editor uses design text and guided kitchens use fixed conditions before chat finishes', async () => {
 const flow = fresh();
 const requests = [];
 const kitchenStyles = [];
 const guidedRemovals = [];
 const clearPrompt = '고정된 가전도 전부 치워줘';
 let designTextEnabled = true;
 let guided = false, styleActive = true;
 const wait = { innerHTML: '', dataset: {}, querySelector: () => ({}) };
 const editor = {
  hauni: () => true, draftRev: () => flow.draftRev, regionToken: () => flow.zone.zone_id,
  designSummary: () => ({ ...draft.designSummary(flow), guided_kitchen: guided }), photoContext: () => 'photo-context',
  designTextExisting: () => [{ id: 'old', mode: 'keep' }],
  kitchenStyleActive: () => styleActive,
  requestKitchenStyle: async (prompt, image) => {
   kitchenStyles.push({ prompt, image });
   return { status: 'ready', label: '기존 주방 마감' };
  },
 };
 const env = {
  pid: 'p', project: { version: 1 }, studio: { isConnected: true }, botForm: { dataset: {} },
  bot: { classList: { add() {}, remove() {} } }, say: () => wait, esc: String, DOTS: '…',
  runEd: editor, syncHauniPrompt() {}, kit: { active: () => false }, botLog: {}, botPhoto: null,
  designTextTurn: { token: 'previous-receipt', current: () => true },
  scopeOf: prompt => ({ ok: true, design_text_enabled: designTextEnabled, guided_clear: prompt === clearPrompt }),
  mainTurnNumber: 0,
  showMainReply: (_box, response, opts) => { guidedRemovals.push({ response, opts }); },
  post: async (_url, body) => {
   requests.push(body);
   if (body.design_text && body.prompt === clearPrompt) return { type: 'main_hauni', status: 'edit_confirmation', guided_clear: true };
   return body.design_text ? { type: 'design_text', status: 'retry', message: '다시 시도해 주세요.' }
    : { type: 'message', message: '기존 응답' };
  },
 };
 const ask = actual('remodel', 'ask', env);
 await ask('조명을 바꿔줘', null, {}, null, editor);
 assert.equal(requests.at(-1).design_text.previous_turn, 'previous-receipt');
 assert.equal(requests.at(-1).design_text.existing[0].mode, 'keep');
 assert.match(wait.innerHTML, /data-hd-retry/);
 assert.deepEqual(kitchenStyles, []);
 guided = true;
 styleActive = false;
 await ask('가구 변경만', null, {}, null, editor);
 assert.equal(requests.at(-1).design_text, undefined);
 await ask(clearPrompt, null, {}, null, editor);
 assert.equal(requests.at(-1).design_text, undefined);
 assert.equal(guidedRemovals.length, 0);
 assert.deepEqual(kitchenStyles, []);
 styleActive = true;
 await ask('따뜻한 우드로 바꿔줘', null, {}, null, editor);
 assert.deepEqual(kitchenStyles.at(-1), { prompt: '따뜻한 우드로 바꿔줘', image: null });
 await ask('사진처럼 꾸며줘', 'data:image/png;base64,fixture', {}, null, editor);
 assert.deepEqual(kitchenStyles.at(-1), { prompt: '사진처럼 꾸며줘', image: 'data:image/png;base64,fixture' });
 designTextEnabled = false;
 await ask('화이트 우드로 바꿔줘', null, {}, null, editor);
 assert.deepEqual(kitchenStyles.at(-1), { prompt: '화이트 우드로 바꿔줘', image: null });
 assert.equal(requests.length, 3);
 guided = false;
 await ask(clearPrompt, null, {}, null, editor);
 assert.ok(requests.at(-1).design_text);
 assert.equal(kitchenStyles.length, 3);
 assert.equal(guidedRemovals[0].opts.guidedEditor, editor);
 assert.ok(guidedRemovals[0].opts.current());
 assert.equal(flow.existing.old.mode, 'keep');
});
test('상세는 알려진 설치 치수만 표시하고 미확인 조건을 적합으로 바꾸지 않는다',()=>{
 const f=fresh();f.detail='D';f.recommendations=[{sku:'D',status:'check'}];const html=draft.designPanelHtml(f,{...h,info:s=>({...products[s],required_space_mm:{w:600,h:820,d:null},clearance_mm:{back:10}})});
 assert.match(html,/식기세척기 D/);assert.match(html,/600 × 815 × 600 mm/);assert.match(html,/높이 820 mm/);assert.match(html,/뒤 10 mm/);assert.match(html,/설치 조건 확인 필요/);assert.doesNotMatch(html,/치수 기준 설치 가능/);assert.deepEqual(f.skus,[]);
});
test('늦은 추천 패치는 같은 영역에서 최근 고른 기존 유지·가전 없이 모드를 되돌리지 않는다',()=>{
 for(const mode of ['keep','none']){const f=fresh(),rev=f.draftRev;f.pickMode=mode;f.no_appliances=true;draft.touch(f,'pickMode');
  draft.applyPatch(f,{no_appliances:false,recommend:true},rev,h);assert.equal(f.no_appliances,true);assert.equal(f.pickMode,mode);
 }
});
test('모바일 추천 구간은 내 설계가 표시된 프레임에서 스크롤한다',()=>{
 const f=fresh();let frame,visible=false,scrolled=false;
 const open=actualOpen({st:{flow:f,writing:false},closed:false,locationReady:()=>true,chooseApplianceMode:draft.chooseApplianceMode,touch:draft.touch,flowOff(){},render(){},requestAnimationFrame:fn=>{frame=fn;},mount:{querySelector:()=>({scrollIntoView(){assert.equal(visible,true);scrolled=true;}})}});
 open('recommend');visible=true;frame?.();assert.equal(scrolled,true);
});
test('이전 영역의 응답 버튼은 새 영역에 기존 가전 유지 요청을 보내지 않는다',async()=>{
 const f=fresh(),button={dataset:{hdSay:'0'}};let calls=0;const wait={innerHTML:'',querySelectorAll:()=>[button],querySelector:()=>({remove(){}})};
 const editor={hauni:()=>true,draftRev:()=>0,regionToken:()=>f.zone.zone_id,designSummary:()=>draft.designSummary(f),applyPatch:()=>({kept:[],actions:[]}),asked(){}};
 const e={pid:'p',botForm:{dataset:{}},bot:{classList:{add(){},remove(){}}},say:()=>wait,esc:String,DOTS:'...',document:{getElementById:()=>null},runEd:editor,syncHauniPrompt(){},kit:{active:()=>false},post:async()=>{calls++;return {type:'design_draft',message:'선택',patch:{},ask:{key:'appliances',choices:[{label:'기존 가전 유지',say:'기존 가전을 유지할게요'}]}};},zones:[],botLog:{scrollTop:0,scrollHeight:0},toast(){}};
 await actual('remodel','ask',e)('좋아');selectDesignZone(f,living);button.onclick();await new Promise(r=>setImmediate(r));assert.equal(calls,1);
});

test('상단 새 가전 추가는 AI 문장 대신 같은 추천 열기 동작을 고른다',()=>{
 const s={area_first:true,zone_id:'k',zone_name:'주방',zone_purpose:'kitchen',skus:[],existing:0,no_appliances:false};
 const c=areaChatChoices(s).find(c=>c.label==='새 가전 추가');assert.equal(c?.action,'appliances');assert.equal(c.mode,'recommend');assert.equal(c.say,undefined);
});

test('추천 단계의 현재 질문과 목록 보기 버튼은 실제 영역명과 일치한다',()=>{
 for(const skus of [[],['D']]){const s={zone_id:'k',zone_name:'우리 주방',zone_purpose:'kitchen',skus,appliance_mode:'recommend'};
 assert.equal(areaChatQuestion(s),'우리 주방에 놓을 가전을 골라보세요');assert.ok(areaChatChoices(s).some(c=>c.label==='추천 목록 보기'&&c.action==='appliances'));}
});

test('과거 안내의 새 가전 추가도 AI 재전송 없이 목록만 열고 대화는 보존한다',async()=>{
 const f=fresh(),button={dataset:{hdSay:'0'}};let calls=0,opened=0,removed=0,messages=0;
 const wait={innerHTML:'',querySelectorAll:()=>[button],querySelector:()=>({remove(){removed++;}})};
 const editor={hauni:()=>true,draftRev:()=>0,regionToken:()=>f.zone.zone_id,designSummary:()=>draft.designSummary(f),applyPatch:()=>({kept:[],actions:[]}),asked(){}};
 const e={pid:'p',botForm:{dataset:{}},bot:{classList:{add(){},remove(){}}},say:()=>{messages++;return wait;},esc:String,DOTS:'...',document:{getElementById:()=>null},runEd:editor,syncHauniPrompt(){},kit:{active:()=>false},post:async()=>{calls++;return {type:'design_draft',message:'이전 안내',patch:{},ask:{key:'appliances',choices:[{label:'새 가전 추가',say:'새 가전을 추천해 줘'}]}};},zones:[],botLog:{scrollTop:0,scrollHeight:0},toast(){},applianceChoiceMode:areas.applianceChoiceMode,showHauniAppliances(){opened++;}};
 await actual('remodel','ask',e)('좋아');const history=wait.innerHTML;const count=messages;
 button.onclick();button.onclick();await new Promise(r=>setImmediate(r));assert.equal(calls,1);assert.equal(opened,2);assert.equal(removed,0);assert.equal(messages,count);assert.equal(wait.innerHTML,history);
});

test('첨부 사진과 현재 영역·가전을 한 요청에 보내며 늦은 응답은 초안을 덮지 않는다',async()=>{
 const flow=fresh();flow.skus=['R','D','D'];flow.construction='keep';
 let posted,receive;const wait={innerHTML:'',querySelector:()=>({})},previews=[];
 const editor={hauni:()=>true,draftRev:()=>flow.draftRev,regionToken:()=>areas.designRegionToken(flow),
   photoContext:()=>JSON.stringify(draft.draftOf(flow)),designSummary:()=>draft.designSummary(flow),
   previewPhoto:r=>{previews.push(r);return 'plans';}};
 const env={pid:'p',botForm:{dataset:{}},bot:{classList:{add(){},remove(){}}},say:()=>wait,
   esc:String,DOTS:'...',runEd:editor,kit:{active:()=>false},botLog:{},
   setPhoto(){},syncHauniPrompt(){},post:async(path,body)=>{posted={path,body};return new Promise(r=>{receive=r;});}};
 const ask=actual('remodel','ask',env);
 const ready={type:'design_photo',status:'ready',zone_id:'k',zone_name:'주방',mode:'layout',message:'미리보기',
   object_changes:{remove_ids:[],remove_skus:[],keep_labels:[],remove_labels:[]}};
 const image='data:image/png;base64,fixture';
 let complete=ask('사진처럼 배치해 줘',image);
 assert.equal(posted.path,'/api/projects/p/assist');
 assert.equal(posted.body.image,image);
 assert.equal(posted.body.design.zone_id,'k');
 assert.equal(posted.body.design.construction,'keep');
 assert.deepEqual(posted.body.design.skus,['R','D','D']);
 flow.skus.push('R');
 receive(ready);await complete;
 assert.match(wait.innerHTML,/초안이 바뀌었어요/);
 assert.equal(previews.length,0);
 complete=ask('사진처럼 배치해 줘',image);
 receive(ready);await complete;
 assert.match(wait.innerHTML,/적용할 공간 · 주방/);
 assert.deepEqual(previews,[ready]);
 complete=ask('사진처럼 배치해 줘',image);
 selectDesignZone(flow,living);
 receive(ready);await complete;
 assert.match(wait.innerHTML,/설계 영역이 바뀌어/);
 assert.equal(previews.length,1);
});

test('누락·잘못된 추천 응답은 빈 결과가 아니라 실패·다시 시도로 구분한다',async()=>{
 for(const response of [{},null, {recommendations:{}},{recommendations:[null]},{recommendations:[{sku:''}]},{recommendations:[{sku:'D'}, {sku:12}]}]){
 const f=fresh();f.pickMode='recommend';f.skus=['R'];await loadRecommendations(f,async()=>response,'p');
 assert.ok(f.recommendationError,'malformed response is an error');const html=draft.designAppsHtml(f,h);assert.match(html,/다시 시도/);assert.doesNotMatch(html,/추천할 모델을 찾지 못/);assert.deepEqual(f.skus,['R']);}
 const f=fresh();f.pickMode='recommend';await loadRecommendations(f,async()=>({recommendations:[]}), 'p');assert.equal(f.recommendationError,null);assert.match(draft.designAppsHtml(f,h),/직접 모델 고르기/);
});
test('현재 질문에 들어가는 사용자 영역 이름은 HTML로 해석하지 않는다',()=>{
 const summary={area_first:true,zone_id:'k',zone_name:'<img src=x>& prep',zone_purpose:'kitchen',appliance_mode:'recommend',skus:[],zones:[]};
 const panel={dataset:{},innerHTML:'',querySelectorAll:()=>[],querySelector:()=>null};
 const env={waitingPhoto:null,runEd:{designSummary:()=>summary},document:{querySelector:()=>null,getElementById:id=>id==='botLog'?{}:id==='hdRegionPrompt'?panel:null},areaChatQuestion,areaChatChoices,zoneName:areas.zoneName,purposeLabel:areas.purposeLabel,esc:s=>String(s).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c])),botIn:{}};
 const code=fs.readFileSync(new URL('../../apps/web/js/remodel.js',import.meta.url),'utf8');const a=code.indexOf('  function syncHauniPrompt(){'),b=code.indexOf('\n  const ask =',a);
 const sync=vm.runInNewContext(`(()=>{${code.slice(a,b)};return syncHauniPrompt;})()`,env);sync();assert.match(panel.innerHTML,/&lt;img src=x&gt;&amp; prep/);assert.doesNotMatch(panel.innerHTML,/<img src=x>/);
});
test('추천 사유·분류·순위가 잘못된 행은 렌더 예외 대신 재시도로 보낸다',async()=>{
 for(const row of [{sku:'D',reasons:'bad'},{sku:'D',reasons:[null]},{sku:'D',reasons:[{label:{bad:true}}]},{sku:'D',category:12},{sku:'D',rank:'first'}]){
 const f=fresh();f.pickMode='recommend';f.skus=['R'];await loadRecommendations(f,async()=>({recommendations:[row]}),'p');assert.ok(f.recommendationError);assert.doesNotThrow(()=>draft.designAppsHtml(f,h));assert.match(draft.designAppsHtml(f,h),/다시 시도/);assert.deepEqual(f.skus,['R']);}
 const f=fresh();await loadRecommendations(f,async()=>({recommendations:[{sku:'D',rank:1,category:'dishwasher',reasons:['근거',{label:'설치 확인 필요'},{reason:'공간 비교'}]}]}),'p');assert.equal(f.recommendationError,null);assert.equal(f.recommendations[0].sku,'D');
});

function responseHandler(env){const s=fs.readFileSync(new URL('../../apps/web/js/wallrun.js',import.meta.url),'utf8'),a=s.indexOf('    applyResponse:')+'    applyResponse:'.length,b=s.indexOf('\n    planningRequest:',a);return vm.runInNewContext(`(${s.slice(a,b).trim().replace(/,$/,'')})`,env);}
test('catalog response waits until the mine pane is visible before scrolling to actual representative cards',()=>{
 const f=fresh(),pane={};let frame,visible=false,opened=false,scrolls=0;
 const card={scrollIntoView(){assert.equal(opened,true);scrolls++;}};
 const e={st:{flow:f,writing:false},closed:false,applyCatalogResponse:()=>({changed:[],kept:[],actions:['catalog']}),
  flowH:{},recommendationKey:()=>'',ctx:{},render(){},planReady:()=>false,requestAnimationFrame:fn=>{frame=fn;},
  revealPane(target){assert.equal(visible,true);assert.equal(target,pane);opened=true;},
  mount:{querySelector:selector=>selector==='[data-hd-top]'?card:pane}};
 e.focusAppliances=actual('wallrun','focusAppliances',e);
 responseHandler(e)({intent:'lookup',catalog_result:{}},0);
 assert.equal(scrolls,0);
 visible=true;frame();assert.equal(scrolls,1);
});
test('recommendation list button focuses representative cards rather than section setup',()=>{const f=fresh();let chosen;const e={st:{flow:f,writing:false},closed:false,locationReady:()=>true,chooseApplianceMode:draft.chooseApplianceMode,touch:draft.touch,flowOff(){},render(){},mount:{querySelector:selector=>({scrollIntoView(){chosen=selector;}})}};e.focusAppliances=actual('wallrun','focusAppliances',e);actualOpen(e)('recommend');assert.equal(chosen,'[data-hd-top]');});


test('queued recommendation scrolling cannot move the panel after a region switch',()=>{const f=fresh();let frame,scrolled=false;const e={st:{flow:f},closed:false,requestAnimationFrame:fn=>{frame=fn;},mount:{querySelector:()=>({scrollIntoView(){scrolled=true;}})}};actual('wallrun','focusAppliances',e)();selectDesignZone(f,living);frame();assert.equal(scrolled,false);});
