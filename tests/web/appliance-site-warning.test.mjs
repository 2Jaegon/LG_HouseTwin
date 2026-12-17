import test from 'node:test';
import assert from 'node:assert/strict';
globalThis.document = {getElementById:()=>null};
globalThis.window = {LGB_API:''};
const {fitCardHtml}=await import('../../apps/web/js/guide.js');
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
