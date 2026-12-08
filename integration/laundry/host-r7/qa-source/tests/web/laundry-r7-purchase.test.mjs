import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';
const source=fs.readFileSync(new URL('../../apps/web/js/remodel.js',import.meta.url),'utf8');
function pure(name,scope={}){
 const body=source.match(new RegExp('export function '+name+'\\([^]*?\\n\\}'))?.[0];assert(body,'Shared production pricing helper missing: '+name);
 return vm.runInNewContext('('+body.replace('export ','')+')',scope);
}
test('purchase eligibility exactly mirrors Product flag values and does not infer unsupported instance flags',()=>{
 const eligible=pure('purchaseEligible');for(const value of [false,0,'false','0'])assert.equal(eligible({options:{purchase_eligible:value}}),false);
 for(const value of [undefined,null,true,1,'true','1','False'])assert.equal(eligible({options:{purchase_eligible:value}}),true);
 assert.equal(eligible({options:{},owned:true,new_purchase:false}),true);
});
test('shared totals preserve duplicate fridge and DW prices, separate excluded vs unknown, and do not include furniture',()=>{
 const eligible=pure('purchaseEligible'),totals=pure('purchaseTotals',{purchaseEligible:eligible});
 const catalog={FRIDGE:{price_krw:2500000},DW:{price_krw:1000000},INFO:{price_krw:1790000,options:{purchase_eligible:'false'}},UNKNOWN:{price_krw:null}};
 const lgLines=[{sku:'FRIDGE'},{sku:'FRIDGE'},{sku:'DW'},{sku:'INFO'},{sku:'UNKNOWN'}];
 const result=totals(lgLines,sku=>catalog[sku]);assert.equal(result.total_krw,6000000);assert.equal(result.excluded_count,1);assert.equal(result.unknown_price_count,1);assert.equal(result.eligible_count,4);
 assert.match(source,/const lgOnly = \(pls\) => pls\.filter\(\(x\) => !isDecor\(x\.sku\)\)/);
});
test('both totals and benefit requests use the common production eligibility and catalog price path',()=>{
 assert.match(source,/purchaseTotals\(pls, prodOf\)/g);assert.equal([...source.matchAll(/purchaseTotals\(pls, prodOf\)/g)].length,2);
 assert(source.includes('pls.filter(x=>purchaseEligible(prodOf(x.sku))).map'));
 assert.doesNotMatch(source,/const price = \(x\) => familyOf\(x\.sku\)/);
});
