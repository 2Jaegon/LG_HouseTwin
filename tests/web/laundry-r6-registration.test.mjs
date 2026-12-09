import test from 'node:test';
import assert from 'node:assert/strict';
import {registerHooks} from 'node:module';
import {LAUNDRY_R6_SKUS} from '../../apps/web/js/rigs/laundry-r6-models.js';
registerHooks({resolve(specifier,context,next){
  return specifier==='three'?{url:new URL('../../apps/web/vendor/three/three.module.min.js',import.meta.url).href,shortCircuit:true}:next(specifier,context);
}});
const {RIG_MAKERS}=await import('../../apps/web/js/rigs/handoff.js');

test('업로드한 세탁 56모델 모두 실제 뷰어 문 컨트롤러에 등록된다',()=>{
  assert.equal(LAUNDRY_R6_SKUS.length,56);
  assert.deepEqual(LAUNDRY_R6_SKUS.filter(sku=>typeof RIG_MAKERS[sku]!=='function'),[]);
});
