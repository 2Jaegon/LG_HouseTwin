import test from 'node:test';
import assert from 'node:assert/strict';
import { installBlock, placementErrors } from '../../apps/web/js/wallbuild.js';
import { newFlow, addSku, setScope, setWall, setWallRange, flowHtml } from '../../apps/web/js/planflow.js';

const report = () => ({ wall: { length_mm: 3000 }, kitchen: { ceiling: { mm: 2400, ok: true } }, issues: [], modules: [{ id: 'c1', label: '위 수납장', s0: 100, s1: 800, y0: 1900 }] });
const cabs = () => ({ c1: { outer_mm: { w: 700, h: 400, d: 650 } } });
test('valid geometry does not invent missing installation criteria', () => {
  const r = report(); r.issues.push({ level: 'check', label: '공식 방열 여유 확인 필요' });
  assert.deepEqual(placementErrors(r, cabs()), []);
  assert.equal(r.issues[0].level, 'check');
});
test('5000 mm cabinet and scan ceiling overflow are blocked', () => {
  const c = cabs(); c.c1.outer_mm.h = 5000;
  assert.match(placementErrors(report(), c).join(), /천장/);
  const r = report(); r.kitchen.ceiling = { suggest_mm: 2200, ok: false };
  assert.match(placementErrors(r, cabs()).join(), /스캔한/);
});
test('zero, negative, nonfinite and missing dimensions cannot be applied', () => {
  for (const value of [0, -1, NaN, Infinity, null]) {
    const c = cabs(); c.c1.outer_mm.w = value;
    assert.ok(placementErrors(report(), c).length);
  }
  assert.ok(placementErrors(report(), {}).length);
});
test('wall overflow, below-floor and server blockers cannot be saved', () => {
  const r = report(); r.modules[0].s1 = 3100; r.modules[0].y0 = -1;
  r.issues.push({ level: 'no', label: '창문을 가려요' });
  assert.equal(placementErrors(r, cabs()).length, 3);
});
const helpers = { products: () => [{ sku: 'A', name: '냉장고 A' }], product: () => null, nameOf: s => s, wallNo: () => 3 };
test('new customer selects scope and usable wall range before appliance actions', () => {
  const fs=newFlow(),html=flowHtml(fs,helpers);
  assert.match(html,/data-pf-scope/);assert.doesNotMatch(html,/data-pf-add|data-pf-run/);
  setScope(fs,'wall');setWall(fs,'w3');setWallRange(fs,[0,3000]);
  assert.ok(flowHtml(fs,helpers).indexOf('data-pf-scope')<flowHtml(fs,helpers).indexOf('data-pf-add'));
});

test('identical placed models remain separate by placement id and position; labels escape HTML', () => {
  const fs=newFlow();setScope(fs,'wall');setWall(fs,'w3');setWallRange(fs,[0,3000]);
  const html = flowHtml(fs, { ...helpers, placed: () => [
    { id: 'first', name: '<냉장고>', sku: 'A', wallNo: 3, s: 700 },
    { id: 'second', name: '<냉장고>', sku: 'A', wallNo: 3, s: 1500 },
  ] });
  assert.match(html, /data-pf-existing="first"/); assert.match(html, /data-pf-existing="second"/);
  assert.match(html, /1,500 mm/); assert.match(html, /&lt;냉장고&gt;/);
});

// Minimal event surface: exercise the real editor and API sequencing without a 3D renderer.
class Mount {
  hidden = false; dataset = {}; classList = { toggle() {} }; elements = new Map();
  set innerHTML(html) { this.html = html; this.elements.clear(); }
  get innerHTML() { return this.html; }
  querySelectorAll() { return []; }
  querySelector(selector) {
    if (!selector.startsWith('#') || selector === '#elSvg') return null;
    const id = selector.slice(1), tag = this.html.match(new RegExp('<[^>]+id="' + id + '"[^>]*>'))?.[0];
    if (!tag) return null;
    if (!this.elements.has(id)) this.elements.set(id, { disabled: /\sdisabled(?:\s|>)/.test(tag), handlers: {}, addEventListener(type, fn) { this.handlers[type] = fn; } });
    return this.elements.get(id);
  }
  fire(id, type, value) { const el = this.querySelector('#' + id); assert.ok(el, id); return el.handlers[type]({ target: { value } }); }
}
const tick = () => new Promise(resolve => setTimeout(resolve, 175));
test('editor waits for latest preview, blocks oversized apply, and keeps failed previews unsavable', async () => {
  globalThis.document = { getElementById: () => null }; globalThis.window = {};
  const { openRunEditor } = await import('../../apps/web/js/wallrun.js');
  const mount = new Mount(), requests = [], writes = [], looks = [];
  const fridge = { id: 'fr1', label: '냉장고', s0: 100, s1: 800, h: 1850, check: { items: [], verdict: 'unknown' } };
  const ctx = {
    pid: 'test', room: { walls: [{ wall_id: 'w3', start: [0, 0], end: [3, 0] }] },
    presets: { presets: [{ id: 'over_fridge', kind: 'upper', label: '위 수납장', room: 'kitchen', options: {} }], sources: {} },
    kinds: { upper: { band: 'wall' } }, finishes: { panel: [] }, placed: () => [], runs: () => [], doors: () => [],
    restore() {}, preview() {}, toast() {}, wallPick() {}, nameOf: s => s, look: xz => looks.push(xz),
    api: (path, opts) => {
      const spec = JSON.parse(opts.body);
      if (!path.endsWith('/preview')) { writes.push(spec); throw Error('unexpected write'); }
      return new Promise((resolve, reject) => requests.push({ spec, resolve, reject }));
    },
  };
  const respond = req => {
    const mods = req.spec.rows.wall.map((m, idx) => ({ id: 'c' + idx, label: '위 수납장', tier: 'wall', idx, s0: 100, s1: 800, y0: 1900, fill_state: 'none' }));
    return { ...report(), wall: { length_mm: 5000, start: [0, 0], end: [5, 0] },
      fridges: [fridge], modules: mods, openings: [], fit: [], utilities: [], notes: [], simulation: true,
      kitchen: { scope: 'fridge', ceiling: { mm: 2400, ok: true } }, required: { items: [], missing: [] },
      usage: { base: { free: [], used_mm: 0 }, wall: { free: [], used_mm: 700 } },
      scene_state: { placements: mods.map((m, i) => ({ placement_id: m.id, cab: { kind: 'upper', preset: 'over_fridge', outer_mm: { w: 700, h: 400, d: 650, ...req.spec.rows.wall[i].outer_mm }, parts: {}, finish: {} } })) },
    };
  };
  const editor = openRunEditor(mount, ctx, { wall_id: 'w3' });
  await tick(); requests[0].resolve(respond(requests[0])); await tick();
  assert.deepEqual(looks, [[2.5, 0]]); // center the entire face, not its first short source segment
  mount.fire('reTargetOver', 'click'); assert.equal(mount.querySelector('#rePlace').disabled, true);
  await tick(); requests[1].resolve(respond(requests[1])); await tick();
  assert.equal(mount.querySelector('#rePlace').disabled, false);
  mount.fire('reH', 'change', '5000');
  assert.equal(mount.querySelector('#rePlace').disabled, true);
  mount.fire('rePlace', 'click'); assert.equal(writes.length, 0);
  await tick(); requests[2].resolve(respond(requests[2])); await tick();
  assert.equal(mount.querySelector('#rePlace').disabled, true);
  assert.match(mount.innerHTML, /천장 높이를 넘어요/);
  mount.fire('reH', 'change', '300'); await tick();
  mount.fire('reH', 'change', '5000'); // invalidates the in-flight 300 mm result immediately
  requests[3].resolve(respond(requests[3])); await tick();
  assert.equal(mount.querySelector('#rePlace').disabled, true);
  requests[4].reject(Error('검증 서버 연결 실패')); await tick();
  assert.equal(writes.length, 0);
  assert.equal(looks.length, 1); // editing a cabinet must not move the camera again
  editor.cancel();
});

// 하우니가 저장하기 전: '안 됨' 줄뿐 아니라 가전 칸 판정 '불가'(문이 벽에 걸림 등)도 설치할 수 없다 (지예 12-22: 안 되는데 설치됨)
test('install block: an appliance bay judged no_fit cannot be saved even without a no-level issue', () => {
  const r = report();
  r.fit = [{ id: 'c1', label: '냉장고·김치냉장고장', verdict: 'no_fit', summary: '문을 110°까지 열면 벽에 걸려요' }];
  assert.equal(installBlock(r, cabs()), '냉장고·김치냉장고장: 문을 110°까지 열면 벽에 걸려요');
  r.fit[0].verdict = 'conditional';
  assert.equal(installBlock(r, cabs()), null);
  const c = cabs(); c.c1.outer_mm.h = 5000; // 다른 '안 됨'이 먼저
  assert.match(installBlock(report(), c), /천장/);
});
