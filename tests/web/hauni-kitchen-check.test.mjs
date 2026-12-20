import test from 'node:test';
import assert from 'node:assert/strict';
import { selectDesignZone, areaDraftOf, restoreAreaDraft } from '../../apps/web/js/areadesign.js';
import { acceptKitchenAnswer, kitchenCheckHtml, kitchenCheckRequest, kitchenQuestions, syncKitchenCheck, wireKitchenCheck } from '../../apps/web/js/kitchencheck.js';
import { recommendationRequest } from '../../apps/web/js/kitchenrecommendations.js';
import { requestPlans } from '../../apps/web/js/planclient.js';
import { planReady } from '../../apps/web/js/planflow.js';
import { existingAppliances } from '../../apps/web/js/designdraft.js';

const zone = id => ({ zone_id: id, purpose: 'kitchen', polygon_m: [[0, 0], [4, 0], [4, 4], [0, 4]] });
const question = (key, basis) => ({ key, basis, question: '기존 가전이 있나요?', actions: [
  { key: 'recommend', label: '추천 보기' }, { key: 'existing', label: '기존 가전 있어요' }, { key: 'skip', label: '이번에는 빼고 진행' },
] });
const fresh = () => {
  const fs = { hauni: true };
  selectDesignZone(fs, zone('a'));
  return fs;
};

test('only whole-kitchen preview with appliances in scope sends check input, even before selecting any model', () => {
  const fs = fresh();
  fs.viewed_skus = ['FRIDGE']; fs.needs = { wanted: ['refrigerator'] };
  assert.equal(planReady(fs), true);
  assert.deepEqual(kitchenCheckRequest(fs).new_skus, []);
  fs.pickMode = 'none';
  assert.equal(kitchenCheckRequest(fs), null);
  fs.pickMode = 'keep'; fs.existing = { f: { mode: 'keep', sku: 'FRIDGE' } };
  assert.deepEqual(kitchenCheckRequest(fs).existing, fs.existing);
  fs.scope = 'wall';
  assert.equal(kitchenCheckRequest(fs), null);
});

test('whole-kitchen rearrangement includes placed models and respects explicit keeps and photo scope', () => {
  const fs = fresh();
  fs.pickMode = 'manual';
  fs.existing = { fixed: { sku: 'COOK', mode: 'keep' } };
  const {target:placed} = existingAppliances([
    { placement_id:'fridge', sku:'FRIDGE', center_xz:[1,1] },
    { placement_id:'fixed', sku:'COOK', center_xz:[2,1] },
    { placement_id:'connected', sku:'DW', center_xz:[3,1] },
  ], [], {polygon:fs.zone.polygon_m,
    category:sku => ({FRIDGE:'refrigerator', COOK:'cooktop', DW:'dishwasher'})[sku]});
  assert.deepEqual(kitchenCheckRequest(fs, ['DW'], placed).existing, {
    fridge: { sku: 'FRIDGE', mode: 'move' },
    fixed: { sku: 'COOK', mode: 'keep' },
    connected: { sku: 'DW', mode: 'keep' },
  });
  assert.deepEqual(fs.existing, { fixed: { sku: 'COOK', mode: 'keep' } });
  fs.photoDesign = { keepIds: ['fridge'] };
  assert.deepEqual(kitchenCheckRequest(fs, ['DW'], placed).existing, fs.existing);
  fs.pickMode = 'none';
  assert.equal(kitchenCheckRequest(fs, [], placed), null);
});

test('one question on both surfaces uses one answer, with independent receipts per area and no stored prompt', () => {
  const fs = fresh();
  fs.kitchenCheckPrompt = [question('refrigerator', 'a'), question('cooking', 'b')];
  const buttons = Array.from({ length: 2 }, () => ({ dataset: { kcheck: 'refrigerator', kanswer: 'skip' } }));
  for (const button of buttons) wireKitchenCheck({ querySelectorAll: () => [button] }, (key, action) => acceptKitchenAnswer(fs, key, action));
  assert.match(kitchenCheckHtml(kitchenQuestions(fs)), /data-kcheck="refrigerator"/);
  buttons[1].onclick();
  assert.deepEqual(kitchenQuestions(fs).map(q => q.key), ['cooking']);
  assert.doesNotMatch(kitchenCheckHtml(kitchenQuestions(fs)), /data-kcheck="refrigerator"/);
  selectDesignZone(fs, zone('b'));
  assert.deepEqual(kitchenCheckRequest(fs).answers, {});
  const reload = { hauni: true };
  restoreAreaDraft(reload, JSON.parse(JSON.stringify(areaDraftOf(fs))), [zone('a'), zone('b')]);
  selectDesignZone(reload, zone('a'));
  assert.deepEqual(kitchenCheckRequest(reload).answers, { refrigerator: { answer: 'skip', basis: 'a' } });
  assert.deepEqual(kitchenQuestions(reload), []);
});

test('changing the selection clears the old prompt and sends receipts back for server rechecking', () => {
  for (const field of ['skus', 'existing']) {
    const fs = fresh();
    fs.skus = ['COOK']; fs.existing = { f: { mode: 'keep', sku: 'FRIDGE' } };
    fs.kitchenCheckPrompt = [question('refrigerator', 'a')];
    syncKitchenCheck(fs);
    assert.equal(acceptKitchenAnswer(fs, 'refrigerator', 'recommend'), false);
    assert.equal(kitchenQuestions(fs).length, 1);
    const before = areaDraftOf(fs);
    fs.recommendationFocus = 'refrigerator';
    assert.deepEqual(recommendationRequest(fs).needs.wanted, ['refrigerator']);
    assert.deepEqual(areaDraftOf(fs), before);
    acceptKitchenAnswer(fs, 'refrigerator', 'skip');
    fs[field] = field === 'skus' ? [] : {};
    syncKitchenCheck(fs);
    assert.deepEqual(kitchenQuestions(fs), []);
    assert.deepEqual(kitchenCheckRequest(fs).answers, { refrigerator: { answer: 'skip', basis: 'a' } });
  }
});

test('a pending server question stops layout recovery, and old or unavailable servers do not bypass it', async () => {
  const req = { scope: 'kitchen', zone_id: 'k', skus: ['DW'], kitchen_check: { new_skus: ['DW'], existing: {}, answers: {} } };
  const needs = { kitchen_check: { missing: [question('refrigerator', 'a')], answers: {} } };
  const calls = [];
  assert.deepEqual(await requestPlans(async (path) => { calls.push(path); return needs; }, 'p', req), needs);
  await assert.rejects(requestPlans(async (path) => {
    calls.push(path); return { candidates: [], partial: [] };
  }, 'p', req), /가전 확인/);
  assert.deepEqual(calls, ['/api/projects/p/assembly/plans', '/api/projects/p/assembly/plans']);
});
