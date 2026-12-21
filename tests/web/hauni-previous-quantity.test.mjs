import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';
import {mergeApplianceSeeds} from '../../apps/web/js/applianceentry.js';
import {newFlow,addSku} from '../../apps/web/js/planflow.js';
import {designAppsHtml,addDesignSku} from '../../apps/web/js/designdraft.js';
import {bindProductImages} from '../../apps/web/js/catalogconversation.js';

const source=fs.readFileSync(new URL('../../apps/web/js/wallrun.js',import.meta.url),'utf8').replace(/\r\n/g,'\n');
const begin=source.indexOf('const hauniWire = '),end=source.indexOf('\n  // 왼쪽에서 범위',begin);
function previousClick(selected,previous){
  const flow=newFlow({});flow.hauni=true;flow.skus=[...selected];flow.existing={keep:{sku:'F',mode:'keep'}};flow.finish=['화이트'];
  let handler;const errors=[];
  const scope={mount:{querySelectorAll:s=>s==='[data-hd-prev]'?[{addEventListener:(_ev,fn)=>{handler=fn;}}]:[]},
    hauni:{previous:()=>previous},bindProductImages,mergeApplianceSeeds,addSku,addDesignSku,flowOff(){},touch(){},render(){},ctx:{toast:m=>errors.push(m)}};
  const wire=vm.runInNewContext('('+source.slice(begin+'const hauniWire = '.length,end).trim().replace(/;$/,'')+')',scope);
  wire(flow);return {flow,errors,click:()=>handler()};
}
test('이전 선택 가져오기는 같은 모델 두 대를 보존하고 반복해도 중복 추가하지 않는다',()=>{
  const m=previousClick(['D'],['D','D','C','W']);m.click();
  assert.deepEqual([...m.flow.skus],['D','D','C','W']);m.click();
  assert.deepEqual([...m.flow.skus],['D','D','C','W']);
  assert.deepEqual(m.flow.existing,{keep:{sku:'F',mode:'keep'}});assert.deepEqual(m.flow.finish,['화이트']);
});
test('한 대만 담았을 때 이전 선택 두 대 중 부족한 한 대를 가져오는 안내를 유지한다',()=>{
  const flow=newFlow({});flow.hauni=true;flow.skus=['D'];
  const h={previous:()=>['D','D'],nameOf:s=>s,existingList:()=>({target:[],other:[],unverified:[]})};
  assert.match(designAppsHtml(flow,h),/data-hd-prev/);
  flow.skus.push('D');assert.doesNotMatch(designAppsHtml(flow,h),/data-hd-prev/);
});
test('합쳐서 12대가 넘으면 일부만 조용히 가져오지 않고 선택을 보존한다',()=>{
  const m=previousClick(Array(11).fill('D'),['C','W']);m.click();
  assert.deepEqual([...m.flow.skus],Array(11).fill('D'));assert.match(m.errors.join(' '),/12대/);
});
