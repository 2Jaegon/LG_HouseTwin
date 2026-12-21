import test from 'node:test';
import assert from 'node:assert/strict';
import * as cards from '../../apps/web/js/catalogconversation.js';
import {manualPicker,newFlow} from '../../apps/web/js/planflow.js';
import {designPanelHtml} from '../../apps/web/js/designdraft.js';
const dishwasher={sku:'DUE6BGE',name:'LG 디오스 식기세척기',category:'dishwasher',color:'네이처 베이지',install_type:'built_in',options:{capacity:'14인용'},product_dims_mm:{w:598,h:815,d:567}};
const state=()=>({...newFlow(),hauni:true,cat:'dishwasher',q:'DUE6',skus:[]});
test('compact specification uses registered capacity, door form and burner count without guessing',()=>{
 assert.equal(cards.productSpecs(dishwasher),'빌트인 · 14인용');
 assert.equal(cards.productSpecs({category:'refrigerator',options:{capacity_l:650,doors:'4도어'}}),'650 L · 4도어');
 assert.equal(cards.productSpecs({category:'cooktop',name:'LG 인덕션 3구',install_type:'built_in',options:{kind:'인덕션'}}),'빌트인 · 3구');
 assert.equal(cards.productSpecs({category:'cooktop',name:'LG 인덕션'}),'');
});
test('photo cards prefer the official image and carry the exact SKU fallback',()=>{
 const h={photo:s=>s==='DUE6BGE'?'https://www.lge.co.kr/beige.jpg':null,thumb:()=>'/img/other-green.webp'};
 const html=cards.productCard(dishwasher,state(),h);
 assert.match(html,/src="https:\/\/www.lge.co.kr\/beige.jpg"/);
 assert.match(html,/class="hd-product-name"/);assert.match(html,/빌트인 · 14인용/);
 assert.match(html,/DUE6BGE · 네이처 베이지/);assert.match(html,/>설계에 추가<\/button>/);
 assert.doesNotMatch(html,/other-green/);
 assert.doesNotMatch(cards.productCard({...dishwasher,sku:'UNKNOWN'},state(),h),/<img/);
 const fallback={thumb:sku=>`img/products/${sku}.webp`};
 assert.match(cards.productCard(dishwasher,state(),fallback),/src="img\/products\/DUE6BGE.webp"/);
 assert.match(cards.productCard(dishwasher,state(),{...h,...fallback}),/data-hd-image-fallback="img\/products\/DUE6BGE.webp"/);
 const row={...dishwasher,sku:'Q405MEE133',capabilities:{model_3d:true}};
 assert.match(cards.productCard(row,state()),/src="img\/products\/Q405MEE133.webp"/);
});
test('detail shares the exact photo and same-size error placeholder; opening does not select',()=>{
 const f=state();f.detail='DUE6BGE';const before=structuredClone(f);
 const html=designPanelHtml(f,{info:()=>dishwasher,photo:()=>'/official/beige.jpg',thumb:()=>'/render.webp'});
 assert.match(html,/src="\/official\/beige.jpg"[^>]*data-hd-product-image/);
 assert.match(html,/이미지 준비 중/);assert.doesNotMatch(html,/render.webp/);assert.deepEqual(f,before);
});
test('manual list retains catalogue order with one compact search/category toolbar and no nested scroll owner',()=>{
 const f=state();const list=[dishwasher,{...dishwasher,sku:'DUE6GLE',color:'솔리드그린'}];
 const html=manualPicker(f,{allProducts:()=>list});
 assert.match(html,/class="hd-catalog-tools"/);assert.match(html,/data-hd-categories/);
 assert.match(html,/aria-label="가전 모델 검색"/);assert.match(html,/role="tab"/);
 assert.doesNotMatch(html,/data-panel-scroll="model-picker"/);
 assert.ok(html.indexOf('data-hd-product="DUE6BGE"')<html.indexOf('data-hd-product="DUE6GLE"'));
});
