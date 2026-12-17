import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';

globalThis.document = {getElementById: () => null};
globalThis.window = {LGB_API: ''};
const kitchen = await import('../../apps/web/js/kitchen.js');
const rules = JSON.parse(fs.readFileSync(new URL('../../data/catalog/install_rules.json', import.meta.url))).rules;
const products = JSON.parse(fs.readFileSync(new URL('../../data/catalog/products.json', import.meta.url))).products;
const official = rules.find(r => r.applies_to.includes('G646GBB031'));
const outline = (width = 900) => Object.fromEntries(Object.entries({w:914,h:1860,d:709}).map(([key, product_mm]) =>
  [key, {product_mm, have_mm:key === 'w' ? width : product_mm, fits:key !== 'w' || width >= product_mm}]));
const base = {sku:'D646GBB021', rule_id:null, verdict:'unknown', axes:[], checks:[], outline:outline(914),
  source_url:products.find(p => p.sku === 'D646GBB021').source_url, scope:'제품 외형과 장 안쪽만 비교', summary:'공식 설치 조건은 별도 확인이 필요해요'};
const panel = (check, report = null) => kitchen.cabPanelHtml({x:{cab:{kind:'fridge',mode:'existing',parts:{},finish:{},
  outer_mm:{w:1000,h:2300,d:800},measured_mm:{w:900,h:1860,d:709}},cab_check:check},finishes:{},report});
const verdictSection = html => html.match(/<details[^>]*class="cab-verdict[\s\S]*?<\/details>\s*<\/div>/)?.[0]; // 판정 카드는 접는 칸 (12-17)

for (const rule_id of [null, undefined, '']) test(`설치 규칙이 ${String(rule_id)}이면 공식 기준이라고 하지 않는다`, () => {
  assert.equal(typeof kitchen.cabinetCheckLabel, 'function');
  assert.equal(kitchen.cabinetCheckLabel({rule_id}), '본체·장 치수 비교');
});

test('규칙 없는 본체 판정 불가는 본체와 장 비교로 표시하고 외형 수치를 보존한다', () => {
  const html = verdictSection(panel(base));
  assert.match(html, /본체·장 치수 비교 · 판정 불가/);
  assert.match(html, /aria-label="본체·장 치수 비교 판정"/);
  assert.doesNotMatch(html, /LG 공식/);
  assert.match(html, /제품 외형/);
  assert.match(html, /914/);
  assert.match(html, /공식 설치 조건은 별도 확인/);
});

test('규칙 없는 914 mm 본체와 900 mm 장의 불가는 공식 기준으로 격상하지 않는다', () => {
  const check = {...base,verdict:'no_fit',outline:outline(),axes:[{label:'폭',need_text:'914 이상',have_mm:900,
    short_mm:14,source:'measured',verdict:'no_fit',basis:'모델 본체 외형만 비교 (공식 설치 여유 미확인)'}]};
  const html = verdictSection(panel(check));
  assert.match(html, /본체·장 치수 비교 · 불가/);
  assert.doesNotMatch(html, /LG 공식/);
  for (const text of ['914 이상','900','14','공식 설치 여유 미확인']) assert.ok(html.includes(text));
});

test('일반 냉장고의 등록 설치 여유 수치는 유지하되 장 설치 규칙이 없음을 구분한다', () => {
  const check = {...base,sku:'T873MEE111',source_url:products.find(p => p.sku === 'T873MEE111').source_url,
    axes:[{label:'폭',need_text:'1,014 이상',have_mm:1100,
    short_mm:0,source:'measured',verdict:'fit',basis:'모델 본체와 등록된 설치 여유'}]};
  const html = verdictSection(panel(check));
  assert.match(html, /본체·장 치수 비교 · 판정 불가/);
  assert.match(html, /1,014 이상/);
  assert.match(html, /모델 본체와 등록된 설치 여유/);
  assert.ok(html.includes(check.source_url));
});

test('실제 G646 공식 규칙의 제목과 상세 출처는 유지한다', () => {
  const check = {...base,sku:'G646GBB031',rule_id:official.id,verdict:'fit',summary:'LG 공식 기준 안에 들어가요',
    source_url:official.source_url,source_title:official.source_title,checked_at:official.checked_at,
    axes:[{label:'폭',need_text:'922 이상',have_mm:922,source:'measured',verdict:'fit',basis:official.axes.w.basis}]};
  assert.equal(typeof kitchen.cabinetCheckLabel, 'function');
  assert.equal(kitchen.cabinetCheckLabel(check), 'LG 공식 기준');
  const html = verdictSection(panel(check));
  assert.match(html, /LG 공식 기준 · 적합/);
  assert.ok(html.includes(official.source_url));
  assert.ok(html.includes('922 이상'));
  assert.ok(html.includes('좌우 4 mm씩'));
});

test('본체 치수 비교와 별개의 3D 문 열림 근사 표시는 보존한다', () => {
  const html = panel(base,{hits:[],clear:true,openDeg:90,stepDeg:3,assumed:false});
  assert.match(html, /3D 문 열림 근사 검사/);
  assert.match(html, /3D 근사예요/);
});

test('맞춤장 생성 알림도 같은 근거 선택 함수를 사용한다', () => {
  const source = fs.readFileSync(new URL('../../apps/web/js/remodel.js',import.meta.url),'utf8');
  const place = source.slice(source.indexOf('const placeCab = async'),source.indexOf('const placeAt = guard'));
  assert.ok(place.includes('cabinetCheckLabel(chk)'));
  assert.doesNotMatch(place, /LG 공식 기준/);
});
