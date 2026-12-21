import { test } from 'node:test';
import assert from 'node:assert/strict';
import vm from 'node:vm';
import { preparedChoices, surveyStep, nextRequested, ownedSubmission } from '../../apps/web/js/hauniguided.js';
import { areaChatQuestion, areaChatChoices } from '../../apps/web/js/areadesign.js';
import { designAppsHtml, designPanelHtml } from '../../apps/web/js/designdraft.js';

test('유지 여부를 먼저 고른 뒤 새로 살 가전의 선택 방법이 열린다', () => {
  const zone = { zone_id: 'k', purpose: 'kitchen', polygon_m: [[0,0],[4,0],[4,4],[0,4]] };
  const summary = { zone_id: 'k', zone_purpose: 'kitchen', guided_kitchen: true };
  const fs = { hauni:true, areaFirst:true, scope:'kitchen', zone, skus:[] };
  const modes = stage => areaChatChoices(stage).map(x => x.mode);
  assert.equal(areaChatQuestion(summary), '가전을 어떻게 준비할까요?');
  assert.deepEqual(areaChatChoices(summary), preparedChoices());
  assert.deepEqual(modes(summary), ['keep', 'buy']);
  assert.doesNotMatch(designAppsHtml(fs, {}), /data-hd-prepare="(?:recommend|manual)"/);

  const existing = designAppsHtml({...fs, pickMode:'keep'}, {});
  assert.match(existing, /name="model"/);
  assert.match(existing, /name="w"/);
  assert.match(existing, /name="h"/);
  assert.match(existing, /name="d"/);
  assert.doesNotMatch(existing, /data-hd-prepare="(?:recommend|manual)"/);

  const buying = {...summary, appliance_mode:'buy'};
  assert.equal(areaChatQuestion(buying), '새로 살 가전을 어떻게 고를까요?');
  assert.deepEqual(modes(buying), ['recommend', 'manual']);
  const methods = designAppsHtml({...fs, pickMode:'buy'}, {});
  assert.match(methods, /data-hd-prepare="recommend"/);
  assert.match(methods, /data-hd-prepare="manual"/);
});

test('the survey reuses completed answers and accepts an undecided budget', () => {
  const answers = { guide_survey: true, people_count: 4, needs: { wanted: ['dishwasher'] } };
  assert.equal(surveyStep({guide_survey:true}), 'people');
  assert.equal(surveyStep({guide_survey:true, people_count:4}), 'products');
  assert.equal(surveyStep(answers), 'budget');
  assert.equal(surveyStep({...answers, guide_budget_done:true}), null);
  assert.equal(surveyStep({...answers, needs:{...answers.needs, caps:{dishwasher:2000000}}}), null);
});

test('가구원 수는 채팅 질문에서 직접 입력하고 5명도 같은 설계 초안으로 보낸다', () => {
  const summary = {zone_id:'k', zone_name:'주방', zone_purpose:'kitchen', guided_kitchen:true, appliance_mode:'recommend', guide_survey:true};
  assert.deepEqual(areaChatChoices(summary), []);
  const input = {value:'', valueAsNumber:NaN};
  const form = {querySelector:()=>input, reportValidity:()=>true};
  let sent = null;
  const panel = {dataset:{}, innerHTML:'', querySelector:selector=>{
    if (!panel.innerHTML.includes('data-chat-people')) return null;
    return selector === '[data-chat-people]' ? form : selector === '[data-chat-people] input' ? input : null;
  }, querySelectorAll:()=>[]};
  const env = {
    runEd:{designSummary:()=>summary}, document:{getElementById:id=>id==='botLog'?{}:id==='hdRegionPrompt'?panel:null,querySelector:()=>null},
    waitingPhoto:null, botIn:{}, esc:String, surveyStep, areaChatQuestion, areaChatChoices, zoneName:z=>z.name,
    ask:value=>{sent=value;},
  };
  const source=readFileSync(new URL('../../apps/web/js/remodel.js', import.meta.url), 'utf8');
  const sync=source.slice(source.indexOf('  function syncHauniPrompt(){'), source.indexOf('\n  const ask ='));
  vm.runInNewContext(sync+'\nsyncHauniPrompt()',env);
  assert.match(panel.innerHTML,/type="number"[^>]*min="1"[^>]*max="12"/);
  assert.doesNotMatch(panel.innerHTML,/>[1-4]명<\/button>/);
  for (const n of [0,1.5,13]) {
    input.valueAsNumber=n;
    form.onsubmit({preventDefault(){}});
    assert.equal(sent,null);
  }
  input.valueAsNumber=5;
  form.onsubmit({preventDefault(){}});
  assert.equal(sent,'5명이 같이 살아요');
});

test('구매할 가전은 채팅에서 답하고 왼쪽은 저장한 추천 조건을 표시한다', () => {
  const zone = {zone_id:'k', name:'주방', purpose:'kitchen', polygon_m:[[0,0],[5,0],[5,4],[0,4]]};
  const fs = {hauni:true, areaFirst:true, scope:'kitchen', zone, pickMode:'recommend', guide_survey:true, skus:[]};
  const helpers = {peopleCount:()=>5, nameOf:sku=>sku, price:()=>null};
  const summary = {guided_kitchen:true, zone_id:'k', zone_purpose:'kitchen', appliance_mode:'recommend', guide_survey:true, people_count:5};
  assert.equal(areaChatQuestion(summary),'이번에 어떤 가전을 새로 사거나 바꾸실 생각이에요?');
  assert.equal(designAppsHtml(fs,helpers), '<div data-panel-section="appliances"></div>');
  const answered = {...fs, needs:{wanted:['refrigerator'], quantities:{refrigerator:2}}};
  assert.match(designPanelHtml(answered,helpers), /가구원 수 수정, 현재 5명/);
  assert.match(designPanelHtml(answered,helpers), /냉장고/);
});

test('next requested category respects requested order and two selected units', () => {
  const needs = {wanted:['dishwasher','cooktop'],quantities:{dishwasher:2}};
  const category = sku => sku === 'D' ? 'dishwasher' : 'cooktop';
  assert.equal(nextRequested(needs, ['D'], category), 'dishwasher');
  assert.equal(nextRequested(needs, ['D','D'], category), 'cooktop');
  assert.equal(nextRequested(needs, ['D','D','C'], category), null);
});

test('existing appliances can be recorded with an exact model or all three measured dimensions', () => {
  assert.deepEqual(ownedSubmission({category:'refrigerator',model:' G646MEE021 ',zone_id:'k'}),{
    category:'refrigerator',model:'G646MEE021',zone_id:'k'});
  assert.deepEqual(ownedSubmission({category:'cooktop',w:'590',h:'65',d:'520',zone_id:'k'}),{
    category:'cooktop',zone_id:'k',dimensions_mm:[590,65,520]});
  assert.throws(() => ownedSubmission({category:'cooktop',w:'590',zone_id:'k'}), /치수/);
});
import { readFileSync, readdirSync } from 'node:fs';
import { styleThumbnail, styleThumbnailHtml } from '../../apps/web/js/stylesthumbnail.js';

test('active finish profiles and built-in references provide a thumbnail or reviewed swatches', () => {
  const root = new URL('../../', import.meta.url);
  const store = JSON.parse(readFileSync(new URL('data/finishes/design_profiles.json', root), 'utf8'));
  const folder = new URL('data/references/', root);
  const refs = readdirSync(folder).filter(f => /^ref_.*\.json$/.test(f))
    .map(f => JSON.parse(readFileSync(new URL(f, folder), 'utf8')));
  const swatchRefs = refs.filter(r => r.analyzed_by?.case_type === 'curated_kitchen_photo');
  for (const ref of swatchRefs) {
    assert.equal(ref.analyzed_by.photo_checked, true, ref.referenceId);
    assert.equal(styleThumbnail(ref.referenceId), null, ref.referenceId);
    assert.ok(ref.colorPalette.length >= 3 && ref.colorPalette.every(c => /^#[0-9a-f]{6}$/i.test(c)), ref.referenceId);
  }
  const ids = [
    ...store.profiles.filter(p => p.ready_for_preview).map(p => p.profile_id),
    ...refs.filter(ref => !swatchRefs.includes(ref)).map(ref => ref.referenceId),
  ];
  for (const id of ids) {
    const image = styleThumbnail(id);
    assert.match(image ?? '', /^\/img\/hauni-styles\/.+\.webp$/, id);
    const file = readFileSync(new URL('apps/web' + image, root));
    assert.equal(file.toString('ascii', 8, 12), 'WEBP', id);
    assert.match(styleThumbnailHtml(image), /width="768" height="512".*AI 스타일 예시/, id);
  }
});

test('사용자 메시지와 답변은 현재 질문 바로 앞에 쌓인다', () => {
  const messages = [{html:'첫 인사'}];
  const prompt = {
    insertAdjacentHTML(position, html) {
      assert.equal(position, 'beforebegin');
      messages.splice(-1, 0, {html});
    },
    get previousElementSibling() { return messages.at(-2); },
  };
  messages.push(prompt);
  const botLog = {scrollHeight:400, insertAdjacentHTML:(_p,html)=>messages.push({html}),
    get lastElementChild() { return messages.at(-1); }};
  const source = readFileSync(new URL('../../apps/web/js/remodel.js', import.meta.url), 'utf8');
  const say = source.slice(source.indexOf('  const say ='), source.indexOf('\n  // ---- 하우니로 주방 만들기'));
  assert.ok(source.includes('id="hdRegionPrompt" class="hd-region-prompt" hidden'));
  const env = {botLog, hdRegionPrompt:prompt, document:{getElementById:()=>prompt}};
  const reply = vm.runInNewContext(say+"\nsay('me','냉장고'); say('hb','반영했어요');",env);
  assert.equal(reply, messages.at(-2));
  assert.deepEqual(messages.slice(0,-1).map(x=>x.html), ['첫 인사','<div class="msg me">냉장고</div>','<div class="msg hb">반영했어요</div>']);
  assert.equal(messages.at(-1), prompt);
  assert.equal(botLog.scrollTop, 400);
});

test('3D에서 가구를 골랐을 때만 채팅에서 선택을 완료한다', () => {
  const summary = {zone_id:'k', zone_name:'주방', zone_purpose:'kitchen', area_first:true, guided_kitchen:true};
  const button = {}, messages = [], root = {scrollTop:0, scrollHeight:400, clientHeight:400};
  const panel = {innerHTML:'', replaceChildren(){this.innerHTML='';},
    querySelector:selector=>selector==='[data-chat-furniture-done]' && panel.innerHTML.includes('data-chat-furniture-done') ? button : null};
  let chosen = false, runs = 0;
  const env = {runEd:{designSummary:()=>summary, furnitureReviewStage:()=>true,
    canFinishFurnitureReview:()=>chosen, finishFurnitureReview:()=>{
      if (!chosen) return false;
      chosen = false;
      runs++;
      render();
      return true;
    }}, waitingPhoto:null, botIn:{}, zoneName:z=>z.name, say:(speaker,text)=>messages.push([speaker,text]),
    document:{getElementById:id=>id==='botLog'?root:id==='hdRegionPrompt'?panel:null, querySelector:()=>null}};
  const source = readFileSync(new URL('../../apps/web/js/remodel.js', import.meta.url), 'utf8');
  const sync = source.slice(source.indexOf('  function syncHauniPrompt(){'), source.indexOf('\n  const ask ='));
  const render = vm.runInNewContext(sync+'\nsyncHauniPrompt',env);

  render();
  assert.equal(panel.hidden,true);
  chosen = true;
  render();
  assert.equal(panel.hidden,false);
  assert.match(panel.innerHTML,/data-chat-furniture-done>다 했어요\./);
  chosen = false;
  render();
  assert.equal(panel.hidden,true);
  chosen = true;
  render();
  button.onclick();
  button.onclick();
  assert.equal(panel.hidden,true);
  assert.equal(runs,1);
  assert.deepEqual(messages,[['me','다 했어요.']]);
});

test('가구원 수가 저장되면 왼쪽 내 설계에서 수정하고 채팅에는 예산 질문만 표시한다', () => {
  const summary = {zone_id:'k', zone_name:'주방', zone_purpose:'kitchen', guided_kitchen:true,
    appliance_mode:'recommend', guide_survey:true, people_count:4, needs:{wanted:['dishwasher']}};
  const panel = {dataset:{}, innerHTML:'', replaceChildren(){this.innerHTML='';}, querySelector:()=>null, querySelectorAll:()=>[]};
  const env = {runEd:{designSummary:()=>summary},
    document:{getElementById:id=>id==='botLog'?{}:id==='hdRegionPrompt'?panel:null,querySelector:()=>null},
    waitingPhoto:null, botIn:{}, esc:String, surveyStep, areaChatQuestion, areaChatChoices, zoneName:z=>z.name,
    needsSummary:()=>''};
  const source = readFileSync(new URL('../../apps/web/js/remodel.js', import.meta.url), 'utf8');
  const sync = source.slice(source.indexOf('  function syncHauniPrompt(){'), source.indexOf('\n  const ask ='));
  const render = vm.runInNewContext(sync+'\nsyncHauniPrompt',env);
  render();
  assert.match(panel.innerHTML, /얼마 정도 생각하세요/);
  assert.match(panel.innerHTML, /아직 미정/);
  assert.doesNotMatch(panel.innerHTML, /가구원 수 수정|data-chat-people/);

  panel.previousElementSibling = { dataset: { photoDesignResult: '1' } };
  render();
  assert.equal(panel.hidden, true);
  assert.equal(panel.innerHTML, '');
  panel.previousElementSibling = { dataset: {} };
  render();
  assert.equal(panel.hidden, false);
  assert.match(panel.innerHTML, /얼마 정도 생각하세요/);

  const zone = {zone_id:'k', name:'주방', purpose:'kitchen', polygon_m:[[0,0],[5,0],[5,4],[0,4]]};
  const fs = {hauni:true, areaFirst:true, scope:'kitchen', zone, skus:[], needs:summary.needs};
  const left = designPanelHtml(fs,{peopleCount:()=>4});
  assert.match(left, /가구원 수 수정, 현재 4명/);
  assert.match(left, /data-hd-people-count[^>]*value="4"/);
  assert.doesNotMatch(designPanelHtml(fs,{peopleCount:()=>null}), /data-hd-people-form/);
});


test('왼쪽 찾는 가전과 추천 조건은 실제로 말한 조리기기 유형을 표시한다', () => {
  const zone = {zone_id:'k', name:'주방', purpose:'kitchen', polygon_m:[[0,0],[5,0],[5,4],[0,4]]};
  const wanted = ['refrigerator','dishwasher','cooktop'];
  const fs = {hauni:true, areaFirst:true, scope:'kitchen', zone, skus:[], wanted,
    needs:{wanted, prefs:{cooktop_kind:'induction'}}, category_metadata:[{id:'cooktop',label:'인덕션·전기레인지'}]};
  const html = designPanelHtml(fs,{peopleCount:()=>3});
  assert.match(html,/냉장고 · 식기세척기 · 인덕션/);
  assert.doesNotMatch(html,/전기레인지/);
  fs.needs.prefs.cooktop_kind = 'electric_range';
  assert.match(designPanelHtml(fs,{}),/식기세척기 · 전기레인지/);
});

test('설문 답변 뒤 추천을 답변 말풍선으로 열면 질문 박스를 닫는다', () => {
  const summary = {zone_id:'k', zone_name:'주방', zone_purpose:'kitchen', area_first:true,
    guided_kitchen:true, appliance_mode:'recommend', guide_survey:true, people_count:3,
    needs:{wanted:['cooktop'], budget_krw:5000000}, asked:'appliance_selection'};
  const panel = {dataset:{},innerHTML:'',replaceChildren(){this.innerHTML='';},
    querySelector:()=>null,querySelectorAll:()=>[]};
  const env = {runEd:{designSummary:()=>summary}, waitingPhoto:null, botIn:{},
    document:{getElementById:id=>id==='botLog'?{}:id==='hdRegionPrompt'?panel:null,querySelector:()=>null},
    esc:String, surveyStep, areaChatQuestion, areaChatChoices, zoneName:z=>z.name, needsSummary:()=>''};
  const source = readFileSync(new URL('../../apps/web/js/remodel.js', import.meta.url), 'utf8');
  const sync = source.slice(source.indexOf('  function syncHauniPrompt(){'), source.indexOf('\n  const ask ='));
  const render = vm.runInNewContext(sync+'\nsyncHauniPrompt',env);
  render();
  assert.equal(panel.hidden,true);
  assert.equal(panel.innerHTML,'');
  summary.needs.budget_krw = null;
  render();
  assert.equal(panel.hidden,true);
  summary.asked = null;
  render();
  assert.equal(panel.hidden,false);
  assert.match(panel.innerHTML,/얼마 정도 생각하세요/);
  summary.needs.budget_krw = 5000000;
  summary.guide_fit = 'cutout';
  render();
  assert.equal(panel.hidden,false);
  assert.match(panel.innerHTML,/타공 가로·깊이/);
});
