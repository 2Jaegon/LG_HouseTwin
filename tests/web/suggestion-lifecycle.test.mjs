import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import vm from 'node:vm';

const source = readFileSync(new URL('../../apps/web/js/remodel.js', import.meta.url), 'utf8');
const body = name => {
  const found = source.match(new RegExp(`  const ${name} = \\(\\) => \\{[\\s\\S]*?\\n  \\};`));
  assert(found, name);
  return found[0];
};
function pendingSuggestions(connected = true) {
  let timer, resolve;
  const renders = [];
  const context = vm.createContext({
    studio: { isConnected: connected }, project: { scene_state: { placements: [], hidden_objects: [] } },
    suggPool: ['FX25GAR'], suggKey: '', suggTimer: 0, suggItems: [], suggReady: false,
    recSkus: new Set(), pid: 'fixture', SUGG_WAIT_MS: 1200,
    lgOnly: () => [], clearTimeout() {}, setTimeout(fn) { timer = fn; return 1; },
    post: () => new Promise(done => { resolve = done; }),
    renderSugg: () => renders.push('suggestions'), renderLib: () => renders.push('products'),
  });
  vm.runInContext(`${body('scheduleSuggest')};globalThis.schedule = scheduleSuggest;`, context);
  return { context, renders, start: () => timer(), reply: value => resolve(value), hasTimer: () => !!timer };
}
test('닫힌 고객 화면은 새 추천 작업을 예약하지 않는다', () => {
  const run = pendingSuggestions(false);
  run.context.schedule();
  assert.equal(run.hasTimer(), false);
});
test('화면 이동 후 도착한 추천은 상태와 DOM을 갱신하지 않는다', async () => {
  const run = pendingSuggestions();
  run.context.schedule();
  const pending = run.start();
  run.context.studio.isConnected = false;
  run.reply({ items: [{ sku: 'FX25GAR' }] });
  await pending;
  assert.deepEqual(run.renders, []);
  assert.equal(run.context.suggReady, false);
  assert.equal(run.context.recSkus.size, 0);
});
test('열린 화면의 유효한 추천은 표시와 제품 순서를 갱신한다', async () => {
  const run = pendingSuggestions();
  run.context.schedule();
  const pending = run.start();
  run.reply({ items: [{ sku: 'FX25GAR' }] });
  await pending;
  assert.deepEqual(run.renders, ['suggestions', 'products']);
  assert.equal(run.context.suggReady, true);
  assert(run.context.recSkus.has('FX25GAR'));
});
test('더 최신 요청이 있으면 이전 추천은 열린 화면도 덮지 않는다', async () => {
  const run = pendingSuggestions();
  run.context.schedule();
  const pending = run.start();
  run.context.suggKey = 'new request';
  run.reply({ items: [{ sku: 'FX25GAR' }] });
  await pending;
  assert.deepEqual(run.renders, []);
});
test('닫힌 화면의 추천 렌더러는 같은 ID의 새 화면 DOM에 접근하지 않는다', () => {
  let reads = 0;
  const context = vm.createContext({ studio: { isConnected: false }, document: { getElementById() { reads++; return null; } } });
  assert.doesNotThrow(() => vm.runInContext(`${body('renderSugg')};renderSugg();`, context));
  assert.equal(reads, 0);
});
test('추천 상자가 이미 제거됐으면 렌더러는 안전하게 끝난다', () => {
  const context = vm.createContext({ studio: { isConnected: true }, document: { getElementById: () => null } });
  assert.doesNotThrow(() => vm.runInContext(`${body('renderSugg')};renderSugg();`, context));
});
