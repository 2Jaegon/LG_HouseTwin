import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';

const spec = JSON.parse(await readFile(new URL('../../data/curtains/double_wave.json', import.meta.url)));
const ui = () => import('../../apps/web/js/curtain.js');
const windows = [{kind: 'opening', id: 'o1', label: '창 2.0 m', width_mm: 2000, curtain_id: 'ct_a'},
  {kind: 'opening', id: 'o2', label: '창 1.2 m', width_mm: 1200, curtain_id: null},
  {kind: 'placement', id: 'pl1', label: '직접 넣은 창 0.8 m', width_mm: 800, curtain_id: null}];
const curtain = (extra = {}) => ({curtain_id: 'ct_a', model: 'double_wave', target: {kind: 'opening', id: 'o1'}, mount: 'ceiling',
  inner_open: 0, outer_open: 0, outer_color: 'cream', geometry_state: 'ok', installation_state: 'unverified',
  rail: {y_mm: 2600}, panels: {}, issues: [{code: 'sash_unknown', level: 'check', label: '창짝 여는 방향·손잡이 위치 확인 필요'}], ...extra});
const STATES = ['ok', 'limited', 'conflict', 'relink', 'need_ceiling'];

test('panel has just open and close plus 6 swatches with the current colour pressed and named', async () => {
  const {curtainPanelHtml} = await ui();
  const html = curtainPanelHtml({curtain: curtain({outer_color: 'greige'}), model: spec, windows});
  assert.deepEqual([...html.matchAll(/data-ct="([^"]+)"[^>]*>([^<]*)</g)].map((m) => [m[1], m[2]]), [['open', '커튼 열기'], ['close', '커튼 닫기']]);
  assert.match(html, /커튼 색 · 그레이지/);
  assert.equal((html.match(/data-ct-color="/g) || []).length, 6);
  assert.match(html, /data-ct-color="greige"[^>]*aria-pressed="true"/);
  assert.equal((html.match(/aria-pressed="true"/g) || []).length, 1);
  assert.match(html, /창 2\.0 m/);
});

test('state badges, limited and relink', async () => {
  const {curtainPanelHtml} = await ui();
  const limited = curtainPanelHtml({curtain: curtain({geometry_state: 'limited', issues: [{code: 'open_limited', level: 'check', label: '완전 개방 어려움: 열어도 왼쪽 120 mm·오른쪽 0 mm를 가려요'}]}), model: spec, windows});
  assert.match(limited, /완전 개방 어려움/);
  const relink = curtainPanelHtml({curtain: curtain({geometry_state: 'relink', rail: null, panels: null, issues: [{code: 'window_missing', level: 'no', label: '연결한 창이 없어졌어요. 다시 연결해 주세요'}]}), model: spec, windows});
  for (const b of relink.match(/<button[^>]*data-ct="[^"]+"[^>]*>/g)) assert.match(b, / disabled/);
  assert.match(relink, /다시 연결/); assert.match(relink, /data-ct-relink/);
  const ceiling = curtainPanelHtml({curtain: curtain({geometry_state: 'need_ceiling', rail: null, panels: null}), model: spec, windows});
  assert.match(ceiling, /천장 높이 입력 필요/); assert.match(ceiling, /data-ct-ceiling-edit/); assert.doesNotMatch(ceiling, /<input[^>]*data-ct-ceiling/);
  const ok = curtainPanelHtml({curtain: curtain(), model: spec, windows});
  assert.match(ok, /웹 배치 가능/); assert.doesNotMatch(ok, /data-ct="[^"]+"[^>]* disabled/);
  for (const st of STATES) {
    const html = curtainPanelHtml({curtain: curtain({geometry_state: st}), model: spec, windows});
    assert.match(html, /시공 확인 전/); assert.doesNotMatch(html, /설치 완료/);
  }
});

test('library lists windows only and marks ones that already have a curtain; replace prompt has two buttons', async () => {
  const {curtainPanelHtml} = await ui();
  const lib = curtainPanelHtml({model: spec, windows});
  assert.match(lib, /data-ct-arm/); assert.match(lib, /직접 넣은 창 0\.8 m/); assert.match(lib, /창 2\.0 m \(커튼 있음\)/);
  assert.match(lib, /시공 확인 전/);
  const ask = curtainPanelHtml({model: spec, windows, pending: {target: {kind: 'opening', id: 'o1'}, conflict_id: 'ct_a'}});
  assert.match(ask, /data-ct-replace="yes"[^>]*>교체</); assert.match(ask, /data-ct-replace="no"[^>]*>그대로 두기</);
});

test('issueLines folds the same sentence from several objects into one line with a count', async () => {
  const {issueLines} = await ui();
  const hit = (ref) => ({code: 'closed_hit', level: 'check', label: '닫으면 수납장에 닿아요', ref});
  assert.deepEqual(issueLines({issues: [hit('obj:o2'), hit('obj:o3'), {level: 'check', label: 'B'}, hit('obj:o4'), {level: 'no', label: '닫으면 수납장에 닿아요'}]}),
    [{level: 'check', text: '닫으면 수납장에 닿아요 (3곳)'}, {level: 'check', text: 'B'}, {level: 'no', text: '닫으면 수납장에 닿아요'}]);
});

test('issueLines separates check from no', async () => {
  const {issueLines} = await ui();
  assert.deepEqual(issueLines({issues: [{level: 'no', label: 'A'}, {level: 'check', label: 'B'}, {level: 'warn', label: 'C'}]}),
    [{level: 'no', text: 'A'}, {level: 'check', text: 'B'}, {level: 'check', text: 'C'}]);
  assert.deepEqual(issueLines(null), []);
});

class Host {
  elements = new Map(); html = '';
  set innerHTML(v) { this.html = v; this.elements.clear(); }
  get innerHTML() { return this.html; }
  querySelectorAll(selector) {
    if (!selector.startsWith('[')) return [];
    const attr = selector.slice(1, -1).split('=')[0], wanted = selector.match(/="([^"]+)"/)?.[1];
    return [...this.html.matchAll(/<[^/!][^>]*>/g)].filter((m) => new RegExp('(?:^|\\s)' + attr + '(?:="([^"]*)")?(?=\\s|>)').test(m[0])).map((m) => {
      const value = m[0].match(new RegExp(attr + '="([^"]*)"'))?.[1];
      if (wanted !== undefined && value !== wanted) return null;
      if (!this.elements.has(m.index)) {
        const dataset = {};
        for (const a of m[0].matchAll(/data-([\w-]+)="([^"]*)"/g)) dataset[a[1].replace(/-([a-z])/g, (_, c) => c.toUpperCase())] = a[2];
        this.elements.set(m.index, {dataset, disabled: / disabled/.test(m[0]), handlers: {}, value: m[0].match(/value="([^"]*)"/)?.[1], addEventListener(k, fn) { this.handlers[k] = fn; }});
      }
      return this.elements.get(m.index);
    }).filter(Boolean);
  }
  querySelector(selector) { return this.querySelectorAll(selector)[0] || null; }
}

function harness() {
  const calls = [], toasts = [], opens = [], scenes = [];
  let armed = null, scene = {curtains: [curtain()]};
  const resolvers = [], panelRef = {current: null};
  const api = (path, opt = {}) => {
    calls.push([opt.method || 'GET', path, opt.body ? JSON.parse(opt.body) : undefined]);
    if (path === '/api/curtains/models') return Promise.resolve({models: [spec]});
    if (path.endsWith('/curtains/windows')) return Promise.resolve({windows});
    return new Promise((r) => resolvers.push(r));
  };
  const ctx = {pid: 'p', api, toast: (m) => toasts.push(m), getScene: () => scene,
    viewer: {setCurtainOpen: (id, v) => opens.push([id, v]), selectCurtain() {}},
    onScene: async (r) => { scenes.push({...r, busy: panelRef.current?.busy()}); if (r?.scene_state) scene = r.scene_state; },
    arm: (fn) => { armed = fn; }, disarm: () => { armed = null; }};
  return {ctx, calls, toasts, opens, scenes, resolvers, panelRef, pick: (h) => armed?.(h), armed: () => armed};
}
const tick = () => new Promise((r) => setTimeout(r, 0));

test('arming picks windows only, offers replace on a window that has a curtain', async () => {
  const {mountCurtains} = await ui(), host = new Host(), h = harness();
  const panel = mountCurtains(host, h.ctx); await panel.ready;
  host.querySelector('[data-ct-arm]').handlers.click();
  assert.ok(h.armed());
  h.pick({type: 'opening', id: 'd1'}); h.pick({type: 'wall', id: 'w1'}); h.pick({});
  assert.deepEqual(h.toasts, ['창문을 골라 주세요', '창문을 골라 주세요', '창문을 골라 주세요']);
  assert.ok(!h.calls.some(([m]) => m === 'POST'));
  h.pick({type: 'opening', id: 'o1'}); await tick();
  assert.deepEqual(h.calls.at(-1), ['POST', '/api/projects/p/curtains', {model: 'double_wave', target: {kind: 'opening', id: 'o1'}, replace: false}]);
  assert.equal(h.armed(), null);
  h.resolvers.shift()({applied: false, conflict: {curtain_id: 'ct_a'}, curtain: null}); await tick();
  assert.match(host.innerHTML, /교체/);
  host.querySelector('[data-ct-replace="yes"]').handlers.click(); await tick();
  assert.deepEqual(h.calls.at(-1)[2], {model: 'double_wave', target: {kind: 'opening', id: 'o1'}, replace: true});
});

test('rapid open/close moves the 3D at once and applies only the newest server answer', async () => {
  const {mountCurtains} = await ui(), host = new Host(), h = harness();
  const panel = mountCurtains(host, h.ctx); await panel.ready; panel.select('ct_a');
  host.querySelector('[data-ct="open"]').handlers.click();  // 커튼 열기 = 속 반 + 겉 다
  host.querySelector('[data-ct="close"]').handlers.click();
  assert.deepEqual(h.opens, [['ct_a', {inner: 0.5, outer: 1}], ['ct_a', {inner: 0, outer: 0}]]);
  await tick(); h.resolvers.shift()({applied: true, curtain: curtain({inner_open: 0.5, outer_open: 1}), scene_state: {curtains: [curtain({inner_open: 0.5, outer_open: 1})]}});
  await tick(); await tick();
  assert.deepEqual(h.calls.filter(([m]) => m === 'PATCH').map((c) => c[2]), [{inner_open: 0.5, outer_open: 1}, {inner_open: 0, outer_open: 0}]);
  h.resolvers.shift()({applied: true, curtain: curtain(), scene_state: {curtains: [curtain()]}}); await tick(); await tick();
  assert.equal(h.scenes.length, 1); assert.equal(h.scenes[0].scene_state.curtains[0].inner_open, 0);
  panel.dispose(); assert.equal(host.innerHTML, '');
});

test('busy while a curtain change is on its way, so the 2 s reload does not show a half-done state', async () => {
  const {mountCurtains} = await ui(), host = new Host(), h = harness();
  const panel = mountCurtains(host, h.ctx); h.panelRef.current = panel; await panel.ready; panel.select('ct_a');
  assert.equal(panel.busy(), false);
  host.querySelector('[data-ct="open"]').handlers.click();
  assert.equal(panel.busy(), true);
  await tick(); h.resolvers.shift()({applied: true, curtain: curtain({inner_open: 0.5, outer_open: 1}), scene_state: {curtains: [curtain({inner_open: 0.5, outer_open: 1})]}});
  await tick(); await tick();
  assert.equal(panel.busy(), false);
  assert.equal(h.scenes[0].busy, false, 'the answer is applied after busy clears, so the editor reload is not skipped');
  assert.deepEqual(h.opens, [['ct_a', {inner: 0.5, outer: 1}]]);
});

test('curtains that are not drawn (relink, need_ceiling) stay reachable from the empty panel', async () => {
  const {curtainPanelHtml} = await ui();
  const lost = curtain({curtain_id: 'ct_b', geometry_state: 'relink', target: {kind: 'placement', id: 'gone'}, rail: null, panels: null});
  const html = curtainPanelHtml({model: spec, windows, attention: [lost, curtain({curtain_id: 'ct_c', geometry_state: 'need_ceiling', target: {kind: 'opening', id: 'o2'}})]});
  assert.match(html, /data-ct-pick="ct_b"[^>]*>[^<]*연결한 창 없음[^<]*다시 연결 필요/);
  assert.match(html, /data-ct-pick="ct_c"[^>]*>[^<]*창 1\.2 m[^<]*천장 높이 입력 필요/);
  assert.doesNotMatch(curtainPanelHtml({model: spec, windows}), /data-ct-pick/);
});

test('picking a hidden curtain from the list opens its relink controls', async () => {
  const {mountCurtains} = await ui(), host = new Host(), h = harness();
  h.ctx.getScene = () => ({curtains: [curtain(), curtain({curtain_id: 'ct_b', geometry_state: 'relink', target: {kind: 'placement', id: 'gone'}, rail: null, panels: null})]});
  const panel = mountCurtains(host, h.ctx); await panel.ready;
  assert.equal(host.querySelectorAll('[data-ct-pick]').length, 1);  // 그려지는 ct_a는 3D에서 누르면 되니 목록에 없다
  host.querySelector('[data-ct-pick="ct_b"]').handlers.click();
  assert.equal(panel.selected(), 'ct_b');
  assert.match(host.innerHTML, /다시 연결할 창/); assert.ok(host.querySelector('[data-ct-relink]'));
});
