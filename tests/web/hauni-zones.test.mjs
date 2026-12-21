// 하우니 '공간 골라 꾸미기'에서 영역이 안 보이던 문제 (지예 12-19): 새 집은 영역을 채워 고르게 하고,
// 고르는 동안 3D 바닥과 평면도에 영역을 모두 그린다. 고르면 그 영역만, 닫으면 다 지운다.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import * as THREE from '../../apps/web/vendor/three/three.module.min.js';
import { floorZones } from '../../apps/web/js/areadesign.js';
import { ZONE_HEX, PURPOSE } from '../../apps/web/js/areas.js';
import { makeHomeEditLayer } from '../../apps/web/js/homeedit3d.js';

globalThis.localStorage ??= { getItem: () => null, setItem() {}, removeItem() {} };
globalThis.window ??= globalThis;
globalThis.location ??= { hash: '', origin: 'http://localhost', search: '' };
globalThis.document ??= { getElementById: () => null, querySelector: () => null, addEventListener() {} };
const { zonesOrFill } = await import('../../apps/web/js/setupguide.js');
const read = p => readFileSync(new URL('../../apps/web/' + p, import.meta.url), 'utf8').replace(/\r\n/g, '\n');
const kitchen = { zone_id: 'k', name: '주방', purpose: 'kitchen', polygon_m: [[0, 0], [5, 0], [5, 4], [0, 4]] };
const living = { zone_id: 'l', name: '거실', purpose: 'living', polygon_m: [[5, 0], [10, 0], [10, 4], [5, 4]] };
const ids = list => list.map(z => z.zone_id);
const pause = () => new Promise(r => setTimeout(r, 0));

test('고르기 전에는 모든 영역, 고르면 그 영역만, 벽 한 면 설계·영역 편집 중에는 없음', () => {
  const fs = { areaFirst: true, zones: [kitchen, living, { zone_id: 'bad', polygon_m: [[0, 0]] }] };
  assert.deepEqual([ids(floorZones(fs).zones), floorZones(fs).picking], [['k', 'l'], true]);
  assert.deepEqual([ids(floorZones({ ...fs, zone: living }).zones), floorZones({ ...fs, zone: living }).picking], [['l'], false]);
  const reselect = floorZones({ ...fs, zone: living }, true);
  assert.deepEqual([ids(reselect.zones), reselect.picking], [['k', 'l'], true]);
  assert.deepEqual(floorZones({ ...fs, scope: 'wall' }), { zones: [], picking: false });
  assert.deepEqual(floorZones({ ...fs, ka: {} }), { zones: [], picking: false });
  assert.deepEqual(floorZones({ zones: [kitchen] }), { zones: [], picking: false });
  assert.deepEqual(floorZones(null), { zones: [], picking: false });
});

test('영역이 없는 집은 도면 방 이름으로 한 번만 채운다', async () => {
  const log = [];
  const run = (o = {}) => zonesOrFill({ zones: [], ui: {}, read: async () => (log.push('read'), []), fill: async () => (log.push('fill'), { zones: [kitchen] }), onFill: () => log.push('mark'), ...o });
  assert.deepEqual(ids(await run()), ['k']);
  assert.deepEqual(log.splice(0), ['read', 'fill', 'mark']);
  assert.deepEqual(ids(await run({ zones: [living] })), ['l']);
  assert.deepEqual(log.splice(0), []); // 이미 있으면 묻지 않는다
  assert.deepEqual(ids(await run({ read: async () => [living] })), ['l']);
  assert.deepEqual(log.splice(0), []); // 그 사이 서버에 생겼으면 그것을 쓴다
  assert.deepEqual(await run({ ui: { zoneFill: true } }), []); // 채운 뒤 다 지운 집은 다시 채우지 않는다
  assert.deepEqual(log.splice(0), ['read']);
  assert.deepEqual(await run({ fill: async () => ({ zones: [] }) }), []); // 이름을 모르는 집은 채웠다고 적지 않는다
  assert.deepEqual(log.splice(0), ['read']);
  assert.deepEqual(await run({ fill: async () => { throw Error('권한 없음'); } }), []);
  await assert.rejects(run({ read: async () => { throw Error('끊김'); } }), /끊김/); // 못 읽은 것은 '영역 없음'이 아니다
});

async function hauni({ zones = [], made = [kitchen, living] } = {}) {
  globalThis.document = { getElementById: () => null, dispatchEvent() {}, querySelectorAll: () => [] }; globalThis.window = {};
  const { openRunEditor } = await import('../../apps/web/js/wallrun.js');
  const h = { mount: new Mount(), marks: [], reads: 0, zones, drafted: [] };
  const room = { walls: [{ wall_id: 'w1', start: [0, 0], end: [10, 0] }], objects: [], openings: [] };
  h.ctx = { pid: 'p', room, presets: { presets: [], sources: {} }, kinds: {}, finishes: { panel: [] }, placed: () => [], runs: () => [], doors: () => [], planned: () => ({}),
    category: () => null, planProducts: () => [], nameOf: s => s, wallPick() {}, markWall() {}, markKitchenArea() {}, restore() {}, preview() {}, toast() {}, saved() {}, confirmed() {},
    hauni: { load: () => null, save() {}, reset() {} }, zones: () => h.zones, drafted: () => h.drafted.push(1),
    markZones: (list, picking) => h.marks.push([ids(list), !!picking]),
    readZones: async () => { h.reads++; if (made instanceof Error) throw made; if (!h.zones.length) h.zones = made; return h.zones; },
    api: async path => { if (path.endsWith('/zones')) return h.zones; return {}; } };
  h.editor = openRunEditor(h.mount, h.ctx); h.first = h.mount.innerHTML;
  return h;
}

test('하우니의 왼쪽 공간에는 영역 수정만 두고 새로 채운 영역은 3D 바닥에 그린다', async () => {
  const h = await hauni();
  assert.match(h.first, /등록 영역을 읽는 중/);
  await h.editor.zonesReady();
  assert.doesNotMatch(h.mount.innerHTML, /data-hd-zone=/);
  assert.match(h.mount.innerHTML, /data-hd-mark-area>영역 수정/);
  assert.deepEqual(h.marks.at(-1), [['k', 'l'], true]);
  assert.deepEqual(ids(h.editor.designSummary().zones), ['k', 'l']);
  assert.equal(h.reads, 1);
  h.editor.cancel();
});

test('이미 영역이 있으면 다시 읽지 않고 바로 그리고, 고르면 그 영역만, 닫으면 지운다', async () => {
  const h = await hauni({ zones: [kitchen, living] });
  assert.equal(h.reads, 0);
  assert.deepEqual(h.marks.at(-1), [['k', 'l'], true]);
  h.editor.pickZoneAt([7, 2]); await pause();
  assert.deepEqual(h.marks.at(-1), [['l'], false]);
  await h.mount.fire('[data-hd-reset]'); await pause();
  assert.deepEqual(h.marks.at(-1), [['k', 'l'], true]);
  h.editor.cancel();
  assert.deepEqual(h.marks.at(-1), [[], false]);
});

test('영역이 없거나 읽기 실패일 때도 왼쪽 공간에는 영역 수정만 남긴다', async () => {
  const none = await hauni({ made: [] });
  await none.editor.zonesReady(); await pause();
  assert.equal(none.reads, 1); assert.match(none.mount.innerHTML, /data-hd-mark-area/); assert.doesNotMatch(none.mount.innerHTML, /읽는 중/);
  none.editor.cancel();
  const bad = await hauni({ made: Error('연결이 끊겼어요') });
  await bad.editor.zonesReady();
  assert.match(bad.mount.innerHTML, /연결이 끊겼어요/);
  assert.doesNotMatch(bad.mount.innerHTML, /data-ka-retry/);
  assert.match(bad.mount.innerHTML, /data-hd-mark-area>영역 수정/);
  bad.editor.cancel();
});

test('3D 영역 색은 평면도 영역 색과 같고 용도마다 있다', () => {
  const css = read('style.css'), vars = { 'var(--lg)': css.match(/--lg:\s*(#\w+)/)[1], 'var(--wifi)': css.match(/--wifi:\s*(#\w+)/)[1] };
  for (const key of Object.keys(PURPOSE)) {
    const fill = css.match(new RegExp('\\.plan \\.zone\\.' + key + ' \\{ fill: ([^;]+);'))[1];
    assert.equal(ZONE_HEX[key], vars[fill] || fill, key);
  }
});

test('색을 준 영역은 3D 바닥에 그 색 면·테두리·이름으로 그려지고 손잡이는 없다', () => {
  const names = [], layer = makeHomeEditLayer(THREE, { label: t => { names.push(t); return new THREE.Sprite(new THREE.SpriteMaterial()); } });
  layer.set({ zones: [kitchen, living].map(z => ({ id: z.zone_id, polygon: z.polygon_m, name: z.name, purpose: z.purpose, hex: ZONE_HEX[z.purpose] })) });
  assert.equal(layer.group.visible, true); assert.deepEqual(names, ['주방', '거실']); assert.equal(layer.handles().length, 0);
  const fills = layer.group.children.filter(c => c.geometry?.type === 'ShapeGeometry');
  assert.deepEqual(fills.map(f => '#' + f.material.color.getHexString()), [ZONE_HEX.kitchen, ZONE_HEX.living]);
  layer.set(null); assert.equal(layer.group.visible, false); assert.equal(layer.group.children.length, 0);
});

test('편집기: 영역 읽기·채우기와 바닥 표시를 하우니 판에 잇고, 평면도는 표시 중인 영역만 그린다', () => {
  const src = read('js/remodel.js');
  assert.match(src, /readZones,/); assert.match(src, /markZones:/); assert.match(src, /zones: planZones\(\)/);
  assert.match(src, /await runEd\.zonesReady\?\.\(\)/);
  assert.match(src, /!runEd\.hauni\?\.\(\).*runEd\.pickZoneAt\?\.\(p\)/);
  assert.match(read('js/viewerstart.js'), /setHomeEdit/);
  assert.match(read('js/homeinfo.js'), /if \(fill && !zones\.length && !filled\)/); // 위 도구 단추로 처음 열어도 채운다
});

class Mount{
  hidden=false;dataset={};classList={toggle(){}};elements=new Map();addEventListener(){}
  constructor(html=''){this.innerHTML=html;}
  set innerHTML(v){this.html=v;this.elements.clear();}get innerHTML(){return this.html;}
  querySelectorAll(selector){return this.tags(selector);}querySelector(selector){return this.tags(selector)[0]||null;}
  tags(selector){if(!selector.startsWith('[')&&!selector.startsWith('#'))return[];const attr=selector.startsWith('#')?'id':selector.slice(1,-1).split('=')[0],wanted=selector.startsWith('#')?selector.slice(1):selector.match(/="([^"]*)"/)?.[1];
    return [...this.html.matchAll(/<[^/!][^>]*>/g)].filter(m=>new RegExp('(?:^|\\s)'+attr+'(?:="([^"]*)")?(?=\\s|>)').test(m[0])).map(m=>{const value=m[0].match(new RegExp(attr+'="([^"]*)"'))?.[1];if(wanted!==undefined&&value!==wanted)return null;const key=m.index;if(!this.elements.has(key)){const dataset={};for(const a of m[0].matchAll(/data-([\w-]+)="([^"]*)"/g))dataset[a[1].replace(/-([a-z])/g,(_,c)=>c.toUpperCase())]=a[2];this.elements.set(key,{dataset,handlers:{},hidden:/\shidden(?=\s|>)/.test(m[0]),disabled:/\sdisabled(?=\s|>)/.test(m[0]),value:m[0].match(/value="([^"]*)"/)?.[1],addEventListener(t,fn){this.handlers[t]=fn;},closest(){return null;}});}return this.elements.get(key);}).filter(Boolean);}
  async fire(selector,type='click'){const el=this.querySelector(selector);assert.ok(el,selector);assert.equal(el.disabled,false,selector+' enabled');return el.handlers[type]?.({target:el,preventDefault(){},stopPropagation(){}});}
}
