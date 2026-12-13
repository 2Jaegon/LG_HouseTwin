import test from 'node:test';
import assert from 'node:assert/strict';

class Mount {
  hidden = false; dataset = {}; classList = { toggle() {} }; elements = new Map();
  set innerHTML(html) { this.html = html; this.elements.clear(); }
  get innerHTML() { return this.html; }
  querySelectorAll() { return []; }
  querySelector(selector) {
    if (!selector.startsWith('#') || selector === '#elSvg') return null;
    const id = selector.slice(1), tag = this.html.match(new RegExp('<[^>]+id="' + id + '"[^>]*>'))?.[0];
    if (!tag) return null;
    if (!this.elements.has(id)) this.elements.set(id, { disabled: false, handlers: {}, addEventListener(type, fn) { this.handlers[type] = fn; } });
    return this.elements.get(id);
  }
  fire(id) { const el = this.querySelector('#' + id); assert.ok(el, id); return el.handlers.click({ target: {} }); }
}
const tick = () => new Promise((resolve) => setTimeout(resolve, 175));

const SET = {
  room: 'bedroom', zone: { zone_id: 'z1', purpose: 'bedroom', name: '안방' }, inward_xz: [1.5, 1.2], set_id: 'wardrobe',
  sets: [{ id: 'wardrobe', label: '붙박이장' }, { id: 'dressroom', label: '드레스룸' }],
  rows: { base: [{ preset: 'wardrobe_hang', outer_mm: { w: 1000, h: 2360 }, s_mm: 100 }], wall: [] }, span: [100, 1100], reason: null,
};

// 저장할 수 있는 미리보기 (안 됨 없음): 저장 버튼이 막혀서 '저장 안 함'처럼 보이는 일이 없게
const report = (spec) => {
  const mods = spec.rows.base.map((m, idx) => ({ id: 'c' + idx, label: '옷장', tier: 'base', idx, s0: m.s_mm ?? 0, s1: (m.s_mm ?? 0) + 1000, y0: 0, fill_state: 'none' }));
  return { wall: { length_mm: 3000, start: [0, 0], end: [3, 0] }, modules: mods, fridges: [], openings: [], fit: [], utilities: [], notes: [], issues: [],
    kitchen: { scope: 'full', ceiling: { mm: 2400, ok: true } }, required: { items: [], missing: [] },
    usage: { base: { free: [], used_mm: 1000 }, wall: { free: [], used_mm: 0 } },
    scene_state: { placements: mods.map((m) => ({ placement_id: m.id, cab: { kind: 'tall', preset: 'wardrobe_hang', outer_mm: { w: 1000, h: 2360, d: 600 }, parts: {}, finish: {} } })) } };
};

async function open(zones, saved = [], setRes = SET) {
  globalThis.document = { getElementById: () => null }; globalThis.window = {};
  const { openRunEditor } = await import('../../apps/web/js/wallrun.js');
  const mount = new Mount(), calls = [];
  const ctx = {
    pid: 'test', room: { walls: [{ wall_id: 'w3', start: [0, 0], end: [3, 0] }] },
    presets: { presets: [{ id: 'wardrobe_hang', kind: 'tall', label: '옷장', room: 'bedroom', options: {} }], sources: {} },
    kinds: { tall: { band: 'tall' } }, finishes: { panel: [] }, placed: () => [], runs: () => saved, doors: () => [], zones: () => zones,
    restore() {}, preview() {}, toast() {}, wallPick() {}, nameOf: (s) => s, markWall() {}, confirmed() {}, close() {},
    api: async (path, opts) => {
      calls.push({ path, spec: JSON.parse(opts.body) });
      if (path.endsWith('/runs/set')) return setRes;
      if (path.endsWith('/preview')) return report(JSON.parse(opts.body));
      throw Error('unexpected write');
    },
  };
  const editor = openRunEditor(mount, ctx, { wall_id: 'w3' });
  await tick(); await tick();
  return { mount, calls, editor };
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

test('주방·침실 영역이 함께 있어도 주방 벽은 예전 그대로 (세트 칩·정면 쪽 없음)', async () => {
  const kitchen = { room: 'kitchen', zone: { zone_id: 'z2', purpose: 'kitchen', name: '주방' }, inward_xz: null, set_id: null, sets: [], rows: { base: [], wall: [] }, span: null, reason: null };
  const { mount, calls } = await open([{ zone_id: 'z1', purpose: 'bedroom' }, { zone_id: 'z2', purpose: 'kitchen' }], [], kitchen);
  assert.doesNotMatch(mount.innerHTML, /data-set=/);
  const pv = calls.filter((c) => c.path.endsWith('/preview')).pop();
  assert.ok(pv && !('inward_xz' in pv.spec), JSON.stringify(pv?.spec));
});

for (const btn of ['rePlans', 'reWall']) {
  test(`세트 제안만 보고 '${btn === 'rePlans' ? '배치안' : '다른 벽'}'을 눌러도 저장하지 않는다`, async () => {
    const { mount, calls } = await open([{ zone_id: 'z1', purpose: 'bedroom' }]);
    await mount.fire(btn); await tick();
    assert.ok(!calls.some((c) => /\/runs$/.test(c.path)), calls.map((c) => c.path).join(','));
  });
}

test('방 세트 칩은 패널 맨 위(벽 이름 바로 아래)에 있고, 방 벽에는 주방용 자동 채우기와 하부·상부 문구가 없다', async () => {
  const { mount } = await open([{ zone_id: 'z1', purpose: 'bedroom' }]);
  const h = mount.innerHTML, set = h.indexOf('class="re-set"');
  assert.ok(set > 0 && set < h.indexOf('class="re-body"'), 'set group above the body');
  assert.ok(set < h.indexOf('re-ceil') || h.indexOf('re-ceil') < 0, 'set group above the ceiling card');
  assert.doesNotMatch(h, /id="reAuto"/);
  assert.doesNotMatch(h, /하부·키큰장 [\d,]+ mm 사용|상부장 [\d,]+ mm 사용/);
  assert.match(h, /벽 3,000 mm 중 1,000 mm 사용/);
});
