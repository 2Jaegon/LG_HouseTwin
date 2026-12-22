import test from 'node:test';
import assert from 'node:assert/strict';
import { furnitureBody, furnitureCardsHtml, furnitureFlow } from '../../apps/web/js/furniturestyle.js';

const proposal = {
  title: '사진 느낌', summary: '기존 소파 → 크림 부클레 곡선 소파 / 소파 앞에 원형 오크 판다리 테이블 배치 / TV장 유지',
  ops: [
    { op: 'hide', object_id: 'sofa1', expect: { center_xz: [3, 3.955], yaw_rad: -1.57 } },
    { op: 'add', category: 'sofa', sku: 'decor:sofa_curved_boucle_s', label: '크림 부클레 곡선 소파', thumb: 'models/furniture2/previews/sofa_curved_boucle.webp',
      center_xz: [3, 3.83], yaw_rad: -1.57, size_m: [2.49, .8, 1.14], verdict: 'fit', why: ['패브릭'], replaces: 'sofa1' },
  ],
  kept: [{ id: 'tv1', label: 'TV장', reason: '비슷한 상세 모델이 없어 그대로 둬요' }, { id: 'x', label: '수납장', reason: '그대로 둬요' }],
  left_out: ['펜던트 조명: 상세 모델이 없어 넣지 않았어요'],
};
const d = { type: 'furniture_style', status: 'ready', zone_id: 'z1', message: '<b>조합 1안</b>', proposals: [proposal],
  kept: [{ id: 'lock1', label: '소파', reason: '고정해 둔 가구라 그대로 둬요' }] };

test('cards list changed and kept items with reasons, escape text, and start with apply hidden', () => {
  const html = furnitureCardsHtml(d);
  assert.match(html, /&lt;b&gt;조합 1안&lt;\/b&gt;/);
  assert.match(html, /기존 소파 → 크림 부클레 곡선 소파/);
  assert.match(html, /src="models\/furniture2\/previews\/sofa_curved_boucle.webp"/);
  assert.match(html, /TV장<\/b> · 비슷한 상세 모델이 없어 그대로 둬요/);
  assert.match(html, /고정해 둔 가구라 그대로 둬요/);
  assert.doesNotMatch(html, /수납장<\/b> · 그대로 둬요/); // 까닭 없는 '그대로'는 요약의 '유지'로 충분
  assert.match(html, /펜던트 조명/);
  assert.match(html, /data-fs-actions hidden/);
  assert.match(html, />3D로 미리 보기</);
});

test('scope question and no-proposal answers show choices or kept reasons without cards', () => {
  const scope = furnitureCardsHtml({ status: 'needs_scope', message: '색만?', choices: [{ label: '색만 바꾸기', say: '사진처럼 색만 바꿔줘' }] });
  assert.match(scope, /data-fs-say="0">색만 바꾸기/);
  const none = furnitureCardsHtml({ status: 'none', message: '못 만들었어요', proposals: [], kept: [{ id: 'a', label: '소파', reason: '비슷한 상세 모델이 없어 그대로 둬요' }] });
  assert.doesNotMatch(none, /data-fs-card/);
  assert.match(none, /비슷한 상세 모델이 없어 그대로 둬요/);
});

test('request body sends only targets and poses, never sizes or labels', () => {
  const body = furnitureBody(d, proposal);
  assert.equal(body.zone_id, 'z1');
  assert.deepEqual(Object.keys(body.ops[1]).sort(), ['center_xz', 'op', 'sku', 'yaw_rad']);
  assert.deepEqual(body.ops[0], { op: 'hide', object_id: 'sofa1', expect: { center_xz: [3, 3.955], yaw_rad: -1.57 } });
});

const harness = (over = {}) => {
  const log = [];
  const deps = {
    pid: 'p1', current: () => true,
    post: async (url, body) => { log.push(['post', url, body.ops.length]); return { scene_state: { placements: ['new'] } }; },
    show: (ss) => { log.push(['show', ss.placements[0]]); return true; },
    restore: () => log.push(['restore']),
    applied: (r) => log.push(['applied', r.scene_state.placements[0]]),
    ...over,
  };
  return { log, flow: furnitureFlow(d, deps) };
};

test('preview shows without saving; cancel restores the saved scene', async () => {
  const { log, flow } = harness();
  assert.deepEqual(await flow.preview(0), { ok: true });
  assert.equal(flow.shown, 0);
  assert.ok(flow.cancel());
  assert.equal(flow.shown, null);
  assert.deepEqual(log.map((x) => x[0]), ['post', 'show', 'restore']);
  assert.equal(log[0][1], '/api/projects/p1/design/furniture/preview');
  assert.equal(flow.cancel(), false); // 두 번 취소해도 다시 되돌리지 않는다
});

test('apply saves only after a preview and then locks the cards', async () => {
  const { log, flow } = harness();
  assert.equal((await flow.apply()).why, 'none');
  await flow.preview(0);
  assert.deepEqual(await flow.apply(), { ok: true });
  assert.deepEqual(log.at(-1), ['applied', 'new']);
  assert.equal(log.at(-2)[1], '/api/projects/p1/design/furniture/apply');
  assert.ok(flow.done);
  assert.equal((await flow.preview(0)).why, 'busy');
});

test('a refused apply (409) restores the saved scene and reports the conflict', async () => {
  let calls = 0;
  const { log, flow } = harness({ post: async () => { if (calls++) { const e = new Error('자리에 다른 물건'); e.status = 409; throw e; } return { scene_state: { placements: ['new'] } }; } });
  await flow.preview(0);
  const r = await flow.apply();
  assert.equal(r.ok, false);
  assert.equal(r.error.status, 409);
  assert.deepEqual(log.map((x) => x[0]), ['show', 'restore']);
  assert.equal(flow.done, false);
});

test('a changed region or closed design window never shows a stale preview', async () => {
  let same = true;
  const { log, flow } = harness({ current: () => same, post: async () => { same = false; return { scene_state: { placements: ['new'] } }; } });
  assert.equal((await flow.preview(0)).why, 'stale');
  assert.deepEqual(log, []);
});

test('the same kept label and reason are listed once with a count', () => {
  const fixed = { id: 'k', label: '주방 장·설비', reason: '주방 장·설비는 주방 설계에서 바꿔요' };
  const html = furnitureCardsHtml({ ...d, kept: [1, 2, 3, 4].map((i) => ({ ...fixed, id: `k${i}` })) });
  assert.equal(html.match(/주방 장·설비는 주방 설계에서 바꿔요/g).length, 1);
  assert.match(html, /주방 장·설비 4개<\/b>/);
});

const designText = {
  type: 'design_text', status: 'ready', zone_id: 'z1', message: '이 영역의 조명을 바꿀 수 있어요.',
  unknowns: ['전원 위치 <확인 필요>'],
  proposals: [{ title: '조명 변경', summary: '테이블은 원래대로 유지', token: 'server-proposal' }],
};

test('design text reuses the 3D card controls and displays unverified installation conditions', () => {
  const html = furnitureCardsHtml(designText);
  assert.match(html, /테이블은 원래대로 유지/);
  assert.match(html, /전원 위치 &lt;확인 필요&gt;/);
  assert.match(html, /data-fs-actions hidden/);
});

test('design text sends only the verified proposal receipt at preview and explicit apply', async () => {
  const calls = [];
  const { flow: legacy } = harness();
  const flow = furnitureFlow(designText, {
    pid: 'p1', current: () => true,
    post: async (url, body) => { calls.push([url, body]); return { scene_state: {} }; },
    show: () => true, restore: () => {}, applied: () => {},
  });
  assert.equal((await flow.apply()).why, 'none');
  assert.equal((await flow.preview(0)).ok, true);
  assert.deepEqual(calls, [['/api/projects/p1/design/text/preview', { token: 'server-proposal' }]]);
  assert.equal((await flow.apply()).ok, true);
  assert.deepEqual(calls.at(-1), ['/api/projects/p1/design/text/apply', { token: 'server-proposal' }]);
  assert.equal(legacy.shown, null);
});

test('a newer text request can suspend actions without dropping the previous preview', async () => {
  let available = true;
  const calls = [];
  const flow = furnitureFlow(designText, {
    pid: 'p1', current: () => true, available: () => available,
    post: async () => { calls.push('server'); return { scene_state: {} }; },
    show: () => true, restore: () => calls.push('restore'), applied: () => {},
    cancelled: () => calls.push('cancelled'),
  });
  await flow.preview(0);
  available = false;
  assert.equal((await flow.apply()).why, 'busy');
  assert.equal(flow.cancel(), false);
  assert.equal(flow.shown, 0);
  assert.deepEqual(calls, ['server']);
  available = true;
  assert.equal(flow.cancel(), true);
  assert.deepEqual(calls, ['server', 'restore', 'cancelled']);
});
