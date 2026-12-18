import test from 'node:test';
import assert from 'node:assert/strict';
import * as drafts from '../../apps/web/js/designdraft.js';
import { newFlow } from '../../apps/web/js/planflow.js';
import { selectDesignZone } from '../../apps/web/js/areadesign.js';

const zone = {zone_id:'qa',purpose:'kitchen',polygon_m:[[0,0],[5,0],[5,4],[0,4]]};

test('the style section owns preferences, recommendations, collapsed manual finishes and preview', () => {
  const fs = Object.assign(newFlow(), {hauni:true,areaFirst:true});
  selectDesignZone(fs,zone);
  fs.finish = ['모던','화이트','우드'];
  fs.design_profile_id = 'dp_k07';
  fs.selected_finishes = {floor:{id:'FLOOR',tone:'#F0F0F0'}};
  const h = {areaFinishes:()=>[{kind:'floor',id:'FLOOR',tones:[{hex:'#F0F0F0',name:'밝은 오크'}]}]};
  const conditions = drafts.designPrefsHtml(fs);
  assert.match(conditions,/배치 조건.*공사 범위.*배치 우선순위/s);
  assert.doesNotMatch(conditions,/data-hd-finish|색·마감/);
  const panel = drafts.designStyleHtml(fs,h,'<p data-test-recommendations>추천 결과</p>','');
  assert.match(panel,/스타일·마감.*data-hd-finish="모던"[^>]*aria-pressed="true".*data-test-recommendations.*<details[^>]*><summary>부위별로 바꾸기.*밝은 오크.*data-hd-style-preview/s);
  assert.doesNotMatch(panel,/<details[^>]*\bopen\b/);
  const restored=Object.assign(newFlow(),{hauni:true});
  assert.ok(drafts.restoreDraft(restored,drafts.draftOf(fs),{zones:[zone]}));
  assert.equal(restored.design_profile_id,'dp_k07');
  assert.deepEqual(restored.selected_finishes,fs.selected_finishes);
});
