import test from 'node:test';
import assert from 'node:assert/strict';

class Mount {
  hidden = false; dataset = {}; classList = { toggle() {} };
  set innerHTML(html) { this.html = html; }
  get innerHTML() { return this.html; }
  querySelectorAll() { return []; }
  querySelector() { return null; }
}
const tick = () => new Promise((resolve) => setTimeout(resolve, 175));

const SET = {
  room: 'bedroom', zone: { zone_id: 'z1', purpose: 'bedroom', name: '안방' }, inward_xz: [1.5, 1.2], set_id: 'wardrobe',
  sets: [{ id: 'wardrobe', label: '붙박이장' }, { id: 'dressroom', label: '드레스룸' }],
  rows: { base: [{ preset: 'wardrobe_hang', outer_mm: { w: 1000, h: 2360 }, s_mm: 100 }], wall: [] }, span: [100, 1100], reason: null,
};

async function open(zones, saved = []) {
  globalThis.document = { getElementById: () => null }; globalThis.window = {};
  const { openRunEditor } = await import('../../apps/web/js/wallrun.js');
  const mount = new Mount(), calls = [];
  const ctx = {
    pid: 'test', room: { walls: [{ wall_id: 'w3', start: [0, 0], end: [3, 0] }] },
    presets: { presets: [{ id: 'wardrobe_hang', kind: 'tall', label: '옷장', room: 'bedroom', options: {} }], sources: {} },
    kinds: { tall: { band: 'tall' } }, finishes: { panel: [] }, placed: () => [], runs: () => saved, doors: () => [], zones: () => zones,
    restore() {}, preview() {}, toast() {}, wallPick() {}, nameOf: (s) => s,
    api: async (path, opts) => {
      calls.push({ path, spec: JSON.parse(opts.body) });
      if (path.endsWith('/runs/set')) return SET;
      if (path.endsWith('/preview')) throw Error('stop');
      throw Error('unexpected write');
    },
  };
  openRunEditor(mount, ctx, { wall_id: 'w3' });
  await tick(); await tick();
  return { mount, calls };
}

test('침실 영역이 있는 빈 벽: 기본 세트를 저장 안 한 채로 놓고 세트 칩을 보인다', async () => {
  const { mount, calls } = await open([{ zone_id: 'z1', purpose: 'bedroom' }]);
  assert.equal(calls[0].path, '/api/projects/test/runs/set');
  assert.deepEqual(calls[0].spec, { wall_id: 'w3' });
  const pv = calls.find((c) => c.path.endsWith('/preview'));
  assert.ok(pv, 'preview after set');
  assert.equal(pv.spec.room, 'bedroom');
  assert.deepEqual(pv.spec.inward_xz, [1.5, 1.2]);
  assert.deepEqual(pv.spec.rows.base, [{ preset: 'wardrobe_hang', outer_mm: { w: 1000, h: 2360 }, s_mm: 100, fill: true }]);
  assert.ok(!calls.some((c) => c.path.endsWith('/runs')), 'nothing saved');
  assert.match(mount.innerHTML, /data-set="wardrobe"[^>]*aria-pressed="true"/);
  assert.match(mount.innerHTML, /data-set="dressroom"/);
  assert.match(mount.innerHTML, /data-set=""[^>]*>빈 벽/);
  assert.match(mount.innerHTML, /저장 안 됨/);
});

test('주방 영역만 있으면 방 세트를 부르지 않는다 (주방은 예전 그대로)', async () => {
  const { calls } = await open([{ zone_id: 'z1', purpose: 'kitchen' }]);
  assert.ok(!calls.some((c) => c.path.endsWith('/runs/set')));
});
