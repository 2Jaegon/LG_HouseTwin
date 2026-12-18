import { test } from 'node:test';
import assert from 'node:assert/strict';
import { preparedChoices, surveyStep, nextRequested, ownedSubmission } from '../../apps/web/js/hauniguided.js';
import { areaChatQuestion, areaChatChoices } from '../../apps/web/js/areadesign.js';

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
