import test from 'node:test';
import assert from 'node:assert/strict';
globalThis.document = {getElementById:()=>null};
globalThis.window = {LGB_API:''};
const {fitCardHtml}=await import('../../apps/web/js/guide.js');

test('저장된 제품 카드도 현재 위치의 좌우와 전면 경고를 구체적으로 보여 준다', () => {
  const placement = { verdict: 'fit', reasons: [] };
  const check = { verdict: 'no_fit', reasons: [
    { code: 'clearance_blocked', verdict: 'no_fit', label: '설치 이격 공간 부족' },
    { code: 'front_blocked', verdict: 'no_fit', label: '앞쪽 문 열림 공간 부족' },
  ], gaps: {
    left: { mm: 1, need_mm: 4, ok: false, kind: 'cabinet' },
    right: { mm: 1, need_mm: 4, ok: false, kind: 'cabinet' },
    front: { mm: 350, need_mm: 590, ok: false, kind: 'wall', basis: 'official' },
  }, placement_checks: [
    { code: 'cooktop_cutout_width', status: 'blocked', detail: '타공 폭 540 / 필요 560 mm' },
  ] };
  const html = fitCardHtml(placement, null, check);
  assert.match(html, /왼쪽 장과 3 mm.*오른쪽 장과 3 mm/);
  assert.match(html, /문 앞 벽까지 240 mm.*현재 350 \/ 필요 590 mm/);
  assert.match(html, /타공 폭 540 \/ 필요 560 mm/);
  assert.doesNotMatch(html, /앞쪽 문 열림 공간 부족|설치 이격 공간 부족/);
});
const {shownVerdict}=await import('../../apps/web/js/core.js');

test('the site failure banner explains the actual failed model condition',()=>{
  const html=fitCardHtml({verdict:'no_fit',reasons:[{code:'appliance_site_support_height',verdict:'no_fit',label:'전자레인지 지지면 현재 750 mm / 최소 850 mm'}]});
  assert.match(html,/현재 750 mm/);
  assert.match(html,/최소 850 mm/);
  assert.doesNotMatch(html,/설치 가능합니다/);
});

test('missing official door travel never becomes an approved installation in UI',()=>{
  const reasons=[{code:'front_space_assumed',verdict:'conditional',label:'공식 문 개방거리 미확인'}];
  assert.equal(shownVerdict('conditional',reasons),'conditional');
  const html=fitCardHtml({verdict:'conditional',reasons});
  assert.match(html,/공식 문 개방거리 미확인/);
  assert.doesNotMatch(html,/설치 가능합니다/);
});

test('site reason strings are escaped rather than rendered as HTML',()=>{
  const html=fitCardHtml({verdict:'conditional',reasons:[{code:'appliance_site_pending',verdict:'conditional',label:'<script>pending</script>'}]});
  assert.match(html,/&lt;script&gt;/);
  assert.doesNotMatch(html,/<script>/);
});

test('portable cooktop support surface failure is explained in the space row',()=>{
  const html=fitCardHtml({verdict:'no_fit',reasons:[{code:'needs_support_surface',verdict:'no_fit',label:'제품을 받칠 지지면이 필요해요'}]});
  assert.match(html,/놓을 공간/);
  assert.match(html,/제품을 받칠 지지면이 필요해요/);
  assert.doesNotMatch(html,/설치 가능합니다/);
});
