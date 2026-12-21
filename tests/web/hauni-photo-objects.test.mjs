import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import vm from 'node:vm';
import { newFlow, planRequest, planSkus, photoSkus } from '../../apps/web/js/planflow.js';

import { kitchenCheckRequest } from '../../apps/web/js/kitchencheck.js';
import { areaResultHtml, cabinetPhotoControlsHtml, candidateDesignSpec, photoPinsHtml } from '../../apps/web/js/areadesign.js';
const source = file => readFileSync(new URL(`../../apps/web/js/${file}.js`, import.meta.url), 'utf8');
function actual(file, name, env) {
  const s = source(file);
  const start = s.indexOf(`\n  const ${name} =`) >= 0 ? s.indexOf(`\n  const ${name} =`) : s.indexOf(`\n  const ${name}=`);
  const end = s.indexOf('\n  };', start);
  assert.ok(start >= 0 && end > start, name);
  for (const [k, v] of Object.entries({ scopeOf: () => null, isOutOfScope: () => false, showScope() {} })) if (!(k in env)) env[k] = v; // 하우니 범위 밖 안내 (hauniscope.js)
  return vm.runInNewContext(`(${s.slice(s.indexOf('=',start)+1,end+4)})`, env);
}
const fixture = () => {
  const fs = newFlow();
  Object.assign(fs, { areaFirst: true, hauni: true, scope: 'kitchen', pickMode: 'manual',
    zone: { zone_id: 'k' }, skus: ['R','D','D','O'], existing: { installed: { mode: 'keep', sku: 'D' } } });
  return fs;
};
test('shows each sampled color at its position on the uploaded photo', () => {
  const image = 'data:image/png;base64,YQ==';
  const pins = [{surface:'island_counter', x:300, y:520, hex:'#E9E3D5'},
    {surface:'island_side', x:420, y:760, hex:'#B1845C'}, {surface:'floor', x:1001, y:800, hex:'#EEEEEE'}];
  const html = photoPinsHtml(image, pins);
  assert.match(html, /사진에서 찍은 색 2곳/);
  assert.match(html, /--pin-x:30%;--pin-y:52%/);
  assert.match(html, /아일랜드 상판/);
  assert.match(html, /#B1845C/);
  assert.doesNotMatch(html, /#EEEEEE/);
  assert.match(photoPinsHtml(image, pins, { compact: true }), /<details class="bot-photo-pins"><summary>사진 색 보기/);
  assert.equal(photoPinsHtml('about:blank', pins), '');
});

test('a returned photo layout closes the previous budget prompt as soon as its card appears', async () => {
  const image = 'data:image/webp;base64,YQ==';
  const reply = { dataset: {} };
  const design = { plans: [{ plan_id: 'photo-plan' }] };
  const events = [];
  const env = {
    pid: 'p', runEd: null, photoEpoch: 1, waitingPhoto: null, botLog: {}, botForm: { dataset: {} },
    bot: { classList: { add(){}, remove(){} } }, say: () => reply, esc: String, DOTS: '…',
    kit: { active: () => false }, post: async () => ({ type: 'design', design }),
    design: { show: (_, d) => events.push(d.design.plans[0].plan_id) },
    syncHauniPrompt: () => events.push(reply.dataset.photoDesignResult),
  };
  await actual('remodel', 'ask', env)('', image);
  assert.deepEqual(events, ['photo-plan', '1']);
});

const response = {
  type: 'design_photo', status: 'ready', zone_id:'k', zone_name:'주방', mode:'finish', preview:'finishes',
  message: '냉장고·기존 가구 유지 / 식기세척기 제외 / 사진의 색·마감 반영',
  reference: { materialPreferences: { lower: '#c7a17e' } },
  object_changes: { remove_ids: ['installed'], remove_skus: ['D'], keep_labels: ['냉장고','기존 가구'], remove_labels: ['식기세척기'] },
  photo_changes_token: 'signed-photo-changes',
};

test('photo plans exclude the targeted pending quantity without changing the stored draft or reuse selection', () => {
  const fs = fixture();
  fs.existing.second = { mode:'move', sku:'D' };
  fs.design_profile_id = 'previous-profile';
  fs.photoDesign = { mode: 'layout', reference: { referenceId:'photo' }, objectChanges: { remove_skus: ['D'] } };
  const req = planRequest(fs);
  assert.deepEqual(req.skus,['R','D','O','D']);
  assert.deepEqual(req.reuse_ids,['second']);
  assert.equal(req.design_profile_id,undefined);
  assert.equal(candidateDesignSpec(fs,{spec:{zone_id:'k'}}).design_profile_id,undefined);
  assert.deepEqual(fs.skus,['R','D','D','O']);
});

test('layout photos protect explicitly retained appliances and furniture from moving or hiding', () => {
  const fs = fixture();
  fs.existing.installed.mode = 'move';
  fs.existing.other = {mode:'move',sku:'O'};
  fs.clear = ['storage','other-storage'];
  fs.photoDesign = { mode:'layout', preview:'plans', reference:{}, keepIds:['installed','storage'] };
  const req = planRequest(fs);
  assert.deepEqual(req.keep_objects,['installed','storage']);
  assert.deepEqual(req.reuse_ids,['other']);
  assert.deepEqual(req.clear,['other-storage']);
  assert.deepEqual(req.skus,['R','D','D','O','O']);
  assert.deepEqual(kitchenCheckRequest(fs).existing.installed,{mode:'keep',sku:'D'});
  assert.equal(fs.existing.installed.mode,'move');
});

test('area preview sends the exact signed changes with photo finishes and does not update draft selections', () => {
  const fs = fixture(), calls = [];
  fs.design_profile_id = 'previous-profile';
  const env = { st:{flow:fs}, flowOff(){}, invalidateFlow(){}, planReady:()=>true, planSkus,
    previewArea: (...args) => calls.push(args) };
  const previewPhoto = actual('wallrun','previewPhoto',env);
  assert.equal(previewPhoto(response),'finishes');
  assert.equal(calls.length,1);
  const call = calls[0];
  assert.equal(call[0],'finishes');
  assert.equal(call[1].materialPreferences.lower,'#c7a17e');
  assert.equal(call[2],response.photo_changes_token);
  assert.deepEqual(fs.skus,['R','D','D','O']);
  assert.ok(fs.existing.installed);
  fs.areaAction = 'finishes';
  const areaRequest = actual('wallrun','areaRequest',{guidedKitchen:()=>true});
  const req = areaRequest(fs,call[1],call[2]);
  assert.deepEqual(JSON.parse(JSON.stringify(req)),{
    zone_id:'k', action:'finishes', photo_materials:{lower:'#c7a17e'}, photo_changes_token:'signed-photo-changes',
  });
});

test('cabinet surface photos use the saved furniture even with a layout candidate open', () => {
  const fs = fixture(), calls = [];
  fs.previewId = 'layout-candidate';
  fs.selected_finishes = { floor: { id: 'dark-wood' } };
  const preview = actual('wallrun', 'previewPhoto', {
    st: { flow: fs }, flowOff(){}, invalidateFlow(){}, findPlan(){ assert.fail('reuses a layout candidate'); },
    previewArea: (...args) => calls.push(args),
  });
  const reference = { materialPreferences: { upper: '#c7a17e', island_counter: '#222222' } };
  assert.equal(preview({ ...response, object_changes: null, photo_changes_token: null, area_action: 'cabinet_finishes', reference }), 'finishes');
  assert.deepEqual(calls, [['cabinet_finishes', reference, null]]);
  fs.areaAction = 'cabinet_finishes';
  const req = actual('wallrun', 'areaRequest', { guidedKitchen: () => true })(fs, reference, 'changes');
  assert.deepEqual(JSON.parse(JSON.stringify(req)), { zone_id: 'k', action: 'cabinet_finishes', photo_materials: reference.materialPreferences });
  const html = areaResultHtml({ ...fs, areaPreview: { can_apply: true, notes: ['아일랜드 도어 · #C7A17E'] } });
  assert.equal(html, '');
  fs.areaPreview = { can_apply: true };
  // The results tab disappears with its last panel. Hauni still owns the visible 3D preview.
  const state = actual('wallrun', 'cabinetPhotoState', { st: { flow: fs, hdTab: 'apps', writing: false } });
  assert.equal(state()?.preview, fs.areaPreview);
});

test('ambiguous photo requests show choices and resend the same photo, prompt and target token once selected',async () => {
  const fs=fixture(), buttons=[{},{}],calls=[],previews=[];
  const wait={innerHTML:'',querySelector:()=>({}),querySelectorAll:()=>buttons};
  const editor={hauni:()=>true,draftRev:()=>0,regionToken:()=> 'k',photoContext:()=>JSON.stringify(fs),designSummary:()=>({area_first:true,zone_id:'k'}), previewPhoto:r=>{previews.push(r);return 'finishes';}};
  const e={pid:'p',botForm:{dataset:{}},bot:{classList:{add(){},remove(){}}},say:()=>wait,esc:String,DOTS:'...',
    kit:{active:()=>false},runEd:editor,photoEpoch:1,waitingPhoto:null,setPhoto(){},syncHauniPrompt(){},botLog:{},toast(){},
    post:async (path,body)=>{calls.push({path,body});return calls.length===1?{type:'design_photo',status:'needs_confirmation',zone_id:'k',message:'어느 식기세척기를 뺄까요?',clarification_token:'signed-which',choices:[{label:'첫 번째 식기세척기',target_id:'a'},{label:'두 번째 식기세척기',target_id:'b'}]}:response;}};
  const ask = e.ask = actual('remodel','ask',e);
  await ask('식세기 빼고 마감만', 'data:image/png;base64,fixture');
  assert.match(wait.innerHTML,/두 번째 식기세척기/);
  assert.equal(previews.length,0);
  await buttons[1].onclick();
  assert.equal(calls.length,2);
  assert.equal(calls[1].body.prompt,calls[0].body.prompt);
  assert.equal(calls[1].body.image,calls[0].body.image);
  assert.deepEqual(JSON.parse(JSON.stringify(calls[1].body.photo_confirmation)),{token:'signed-which',target_id:'b'});
  assert.deepEqual(previews,[response]);
  assert.match(wait.innerHTML,/냉장고·기존 가구 유지 \/ 식기세척기 제외 \/ 사진의 색·마감 반영/);
});

test('area photo apply updates the draft only on a successful response',async () => {
  const fs = fixture();
  fs.areaRequest = { action:'finishes', photo_changes_token:'signed-photo-changes' };
  fs.photoDesign = { preview:'finishes', objectChanges:response.object_changes, changesToken:response.photo_changes_token };
  const events=[];
  let ok=false;
  const e={st:{flow:fs}, closed:false, guidedKitchen:()=>true, designRegionToken:()=> 'k', flowOff(){},
    render(){},ctx:{pid:'p',api:async(_,opt)=>{assert.equal(JSON.parse(opt.body).photo_changes_token,'signed-photo-changes');return {ok};},saved(){events.push('scene');},toast(){}}};
  fs.existing.refrigerator = { mode:'keep', sku:'R' };
  e.savePhotoSelection = actual('wallrun','savePhotoSelection',{photoSkus,touch:(_,field)=>events.push(field)});
  const applyArea = actual('wallrun','applyArea',e);
  fs.areaPreview = {fingerprint:'p'};
  await applyArea();
  assert.deepEqual(events,[]);
  assert.deepEqual(fs.skus,['R','D','D','O']);
  fs.areaPreview = {fingerprint:'p'};
  ok=true;await applyArea();
  assert.deepEqual(events,['scene','skus','existing','clear']);
  assert.deepEqual(fs.skus,['R','D','O']);
  assert.deepEqual(JSON.parse(JSON.stringify(fs.existing)),{refrigerator:{mode:'keep',sku:'R'}});
  assert.equal(fs.photoDesign,null);
});

test('photo request and preview keep the active appliance prompt closed', () => {
  const s=source('remodel');
  const prompt={replaceChildren(){this.cleared=true;}};
  const form={dataset:{hdPhoto:'revision'}};
  const prep={hidden:false};
  const scope={waitingPhoto:null,botIn:{},botForm:form,runEd:{
    designSummary:()=>({area_first:true,zone_id:'k'}),photoContext:()=> 'revision',
  },document:{getElementById:id=>({botLog:{},botForm:form,hdRegionPrompt:prompt})[id],querySelector:selector=>selector.includes('data-hd-appliance-prep')?prep:null}};
  const start=s.indexOf('  function syncHauniPrompt()');
  const end=s.indexOf('\n  const ask =',start);
  const sync=vm.runInNewContext(s.slice(start,end)+'\nsyncHauniPrompt',scope);
  sync();assert.equal(prompt.hidden,true);assert.equal(prompt.cleared,true);assert.equal(prep.hidden,true);
  delete form.dataset.hdPhoto;prompt.cleared=false;
  scope.runEd.photoPreviewActive=()=>true;
  sync();assert.equal(prompt.hidden,true);assert.equal(prompt.cleared,true);assert.equal(prep.hidden,true);

  const classes = () => { const values = new Set(); return { add: k => values.add(k), remove: k => values.delete(k), contains: k => values.has(k) }; };
  const apply = {}, cancel = {}, actions = [];
  prompt.classList = classes();
  prompt.querySelector = selector => selector.includes('-apply') ? apply : cancel;
  scope.studio = { classList: classes() };
  scope.cabinetPhotoControlsHtml = cabinetPhotoControlsHtml;
  const preview = { can_apply: true, notes: ['아일랜드 도어 · #C7A17E'] };
  scope.runEd.cabinetPhotoState = () => ({ preview });
  scope.runEd.applyCabinetPhoto = () => actions.push('apply');
  scope.runEd.cancelCabinetPhoto = () => actions.push('cancel');
  sync();
  assert.equal(prompt.hidden, false);
  assert.equal(scope.studio.classList.contains('hd-photo-only'), true);
  assert.match(prompt.innerHTML, />적용<.*>취소</);
  assert.doesNotMatch(prompt.innerHTML, /아일랜드|미리보기/);
  apply.onclick();cancel.onclick();
  assert.deepEqual(actions, ['apply', 'cancel']);
  assert.match(cabinetPhotoControlsHtml({ preview, busy: true, writing: true }), /data-photo-finish-apply disabled.*data-photo-finish-cancel disabled/);
  assert.doesNotMatch(cabinetPhotoControlsHtml({ preview: { can_apply: false } }), /data-photo-finish-apply/);
  scope.runEd.cabinetPhotoState = () => null;
  sync();
  assert.equal(scope.studio.classList.contains('hd-photo-only'), false);
});


test('a finish-only photo recolors the exact visible draft candidate without searching a different layout', () => {
  const fs = fixture(), calls = [];
  const candidate = {id:'draft-layout',spec:{zone_id:'k',layout:'island',walls:[{wall_id:'w1',roles:['sink']}],
    design_profile_id:'previous-profile'},apps:{fridges:[{sku:'R'}]},can_preview:true};
  fs.previewId = candidate.id;
  fs.plans = {candidates:[candidate,{id:'other'}],partial:[],wall_id:'w1'};
  const env = {
    st:{flow:fs,hdTab:'preview'},flowOff(){fs.previewId=null;},
    invalidateFlow(){fs.plans=null;fs.previewId=null;},planReady:()=>true,planSkus,findPlan:()=>candidate,
    flowPreview:id=>calls.push(['candidate',id]),previewArea:()=>calls.push(['area']),
  };
  const finish = {...response,photo_changes_token:undefined,
    object_changes:{remove_ids:[],remove_skus:[],keep_labels:[],remove_labels:[]}};
  assert.equal(actual('wallrun','previewPhoto',env)(finish),'plans');
  assert.deepEqual(calls,[['candidate',candidate.id]]);
  assert.equal(fs.plans.candidates.length,1);
  const recolored = fs.plans.candidates[0];
  assert.equal(recolored.apps,candidate.apps);
  assert.equal(recolored.spec.walls,candidate.spec.walls);
  assert.equal(recolored.spec.layout,'island');
  assert.equal(recolored.spec.design_profile_id,undefined);
  assert.equal(recolored.spec.photo_materials.lower,'#c7a17e');
  assert.equal(candidate.spec.design_profile_id,'previous-profile');
});
