import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {paletteCardsHtml, wirePalettePicker} from '../../apps/web/js/palettepicker.js';

const DATA = JSON.parse(readFileSync(new URL('../../data/finishes/kitchen_palettes.json', import.meta.url), 'utf8'));
const FIN = JSON.parse(readFileSync(new URL('../../data/finishes/cabinet_finishes.json', import.meta.url), 'utf8'));
const K1 = DATA.palettes.find(p => p.palette_id === 'pal_k01_marble_oak');

test('카드마다 그룹 색과 관찰 상태를 보인다', () => {
  const h = paletteCardsHtml([K1], 'pal_k01_marble_oak', FIN);
  assert.match(h, /aria-pressed="true"/);
  assert.match(h, /사진에서 확인/); assert.match(h, /확인 불가/); assert.match(h, /해석/);
  assert.match(h, /--sw:#/);
});

test('색 견본은 마감 항목의 미리보기 색이고 사진 픽셀 색이 아니다', () => {
  const h = paletteCardsHtml([K1], null, FIN);
  const marble = FIN.panel.find(f => f.id === 'marble_white_panel').hex;
  assert.ok(h.includes(`--sw:${marble}`), '아일랜드 견본은 marble_white_panel 미리보기 색');
  assert.ok(!h.includes('--sw:#D8D6D2'), '사진 중앙값은 견본으로 쓰지 않음');
  assert.match(h, /미리보기 근사/);
  assert.match(h, /aria-pressed="false"/);
});

test('마감 항목이 없어도 카드는 그려지고 견본만 빠진다', () => {
  const h = paletteCardsHtml([K1], null);
  assert.match(h, /data-pal="pal_k01_marble_oak"/);
  assert.doesNotMatch(h, /--sw:/);
});

test('라벨과 메모는 이스케이프한다', () => {
  const bad = {...K1, palette_id: 'pal_x', label: '<img src=x onerror=1>', principles: [{text: '"<b>', status: 'interpretation'}]};
  const h = paletteCardsHtml([bad], null, FIN);
  assert.doesNotMatch(h, /<img src=x/); assert.ok(h.includes('&quot;&lt;b&gt;')); assert.doesNotMatch(h, /"<b>/);
});

test('카드를 누르면 그 마감 조합 id로 apply를 부른다', () => {
  const calls = [], buttons = [{dataset: {pal: 'pal_k01_marble_oak'}, handlers: {}, addEventListener(ev, fn) { this.handlers[ev] = fn; }}];
  wirePalettePicker({querySelectorAll: sel => sel === '[data-pal]' ? buttons : []}, {apply: id => calls.push(id)});
  buttons[0].handlers.click();
  assert.deepEqual(calls, ['pal_k01_marble_oak']);
});
