import { test } from 'node:test';
import assert from 'node:assert/strict';
import vm from 'node:vm';
import { preparedChoices, surveyStep, nextRequested, ownedSubmission } from '../../apps/web/js/hauniguided.js';
import { areaChatQuestion, areaChatChoices } from '../../apps/web/js/areadesign.js';
import { designAppsHtml, designPanelHtml } from '../../apps/web/js/designdraft.js';

test('the chosen kitchen starts with the same four choices on both sides', () => {
  const summary = { zone_id: 'k', zone_purpose: 'kitchen', guided_kitchen: true };
  assert.equal(areaChatQuestion(summary), '가전을 어떻게 준비할까요?');
  assert.deepEqual(areaChatChoices(summary), preparedChoices());
  assert.deepEqual(preparedChoices().map(x => x.mode), ['keep', 'recommend', 'manual', 'none']);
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
  assert.match(designPanelHtml(answered,helpers), /가구원 5명/);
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

test('every active finish profile and built-in style resolves to a 3:2 WebP', () => {
  const root = new URL('../../', import.meta.url);
  const store = JSON.parse(readFileSync(new URL('data/finishes/design_profiles.json', root), 'utf8'));
  const refs = readdirSync(new URL('data/references/', root)).filter(f => /^ref_.*\.json$/.test(f));
  const ids = [
    ...store.profiles.filter(p => p.ready_for_preview).map(p => p.profile_id),
    ...refs.map(f => f.slice(0, -5)),
  ];
  for (const id of ids) {
    const image = styleThumbnail(id);
    assert.match(image ?? '', /^\/img\/hauni-styles\/.+\.webp$/, id);
    const file = readFileSync(new URL('apps/web' + image, root));
    assert.equal(file.toString('ascii', 8, 12), 'WEBP', id);
    assert.match(styleThumbnailHtml(image), /width="768" height="512".*AI 스타일 예시/, id);
  }
});
