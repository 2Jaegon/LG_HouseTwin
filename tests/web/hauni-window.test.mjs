import test from 'node:test';
import assert from 'node:assert/strict';
globalThis.document ??= { getElementById: () => null, querySelector: () => null, addEventListener: () => {} };
globalThis.window ??= {};
const { windowSteps } = await import('../../apps/web/js/hauniwin.js');
const { runSteps } = await import('../../apps/web/js/hauniact.js');

// 지예 12-22: 벽을 골라 '창문 지우고 하나의 통창으로 바꿔 줘'. 서버가 짠 계획대로 커서가 창을 하나씩 지우고 통창을 끌어 넣는다
const plan = {
  wall_id: 'w1',
  remove: [
    { opening_id: 'win2', type: 'window', width_m: 1.0, at: [1.5, 0], y: 1.45 },
    { opening_id: 'o9', type: 'window', width_m: 1.0, at: [4.0, 0], y: 1.45 },
  ],
  add: { type: 'window', offset_m: 1.0, width_m: 3.5, height_m: 2.35, sill_m: 0, style: 'fixed', ends: [[1, 0], [4.5, 0]], y: 1.175 },
};

function fakeCursor() {
  const c = { skipped: false, moves: [], said: [], say(t, w) { c.said.push([t, w]); }, async moveTo(p) { c.moves.push(p); }, async click() {} };
  return c;
}

test('the cursor removes each window, then drags the picture window from one end to the other', async () => {
  const calls = [], cursor = fakeCursor();
  const deps = {
    screenOf: async (xz) => [xz[0] * 100, 50],
    hide: async (id) => calls.push(['hide', id]),
    add: async (wid, body) => calls.push(['add', wid, body]),
  };
  await runSteps(windowSteps(plan, deps, cursor), { cursor });
  assert.deepEqual(calls, [['hide', 'win2'], ['hide', 'o9'],
    ['add', 'w1', { type: 'window', offset_m: 1.0, width_m: 3.5, height_m: 2.35, sill_m: 0, style: 'fixed' }]]);
  assert.deepEqual(cursor.moves, [[150, 50], [400, 50], [100, 50], [450, 50]]); // 창 둘 → 통창 한쪽 끝 → 끌어서 다른 끝
  assert.deepEqual(cursor.said.map(([t]) => t), ['창 1 지우기', '창 2 지우기', '통창 넣기']);
  assert.equal(cursor.said[2][1], '폭 3,500 · 높이 2,350 mm · 바닥부터');
});

test('skipping the cursor still does every step', async () => {
  const calls = [], cursor = fakeCursor();
  cursor.skipped = true;
  const deps = { screenOf: async () => assert.fail('no moves once skipped'), hide: async (id) => calls.push(id), add: async () => calls.push('add') };
  await runSteps(windowSteps(plan, deps, cursor), { cursor });
  assert.deepEqual(calls, ['win2', 'o9', 'add']);
});

test('remove only has no add step', () => {
  const steps = windowSteps({ wall_id: 'w2', remove: [plan.remove[0]], add: null }, { screenOf: async () => null, hide: async () => {}, add: async () => {} }, fakeCursor());
  assert.deepEqual(steps.map((s) => s.say), ['창 지우기']);
});
