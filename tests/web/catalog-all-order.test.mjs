import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';
import * as sections from '../../apps/web/js/catalogsections.js';

const source=fs.readFileSync(new URL('../../apps/web/js/remodel.js',import.meta.url),'utf8');
function renderer(tab='all',items=[]){
 const box={innerHTML:'',querySelectorAll:()=>[],querySelector:()=>null};
 const nodes={decorLib:box,lightingLib:{},curtainLib:{}};
 const env={libTab:tab,decorPick:'',furnitureGroup:'all',builtinGroup:'cabinets',decorList:items,
  document:{getElementById:id=>nodes[id]||null},arrangeCatalog(){},syncCartTab(){},renderLibraryGroups(){},renderDesignEntry(){},renderFinishes(){},syncLightView(){},
  SECTION:[['structure','구조'],['furniture','일반 가구'],['storage','수납'],['decor','소품']],
  decorLibraryGroup:sections.decorLibraryGroup,tileHtml:d=>`<button data-decor="${d.sku}">${d.sku}</button>`,
  cabInfo:{kinds:[{}]},kitchenLibHtml:()=>'<section data-test="builtin"><h3>빌트인 가구</h3><button data-k-kind="base">싱크 하부장</button></section>',
  F2_TITLE:{furniture:'디자인 가구',storage:'디자인 수납'},f2SectionHtml:()=>'',esc:s=>s,
  wallTile:()=>'',moveTile:()=>'',wallPicking:false,wallMove:null,curtains:null,armed:null,decorArm:null};
 const begin=source.indexOf('function renderDecorLib()'),end=source.indexOf('\n  let benefitMeta',begin);
 vm.runInNewContext(source.slice(begin,end)+'\nrenderDecorLib();',env);
 return box.innerHTML;
}
test('전체의 빌트인 가구는 일반 가구·소품보다 먼저이며 빈 가구 섹션은 생략한다',()=>{
 const html=renderer('all',[{sku:'chair',group:'furniture'},{sku:'vase',group:'decor'}]);
 assert.ok(html.indexOf('data-test="builtin"')<html.indexOf('data-decor="chair"'));
 assert.ok(html.indexOf('data-decor="chair"')<html.indexOf('data-decor="vase"'));
 assert.doesNotMatch(html,/<h3>수납<\/h3>/);
});
test('개별 가구·소품 탭의 카드와 순서는 그대로다',()=>{
 const items=[{sku:'chair',group:'furniture'},{sku:'drawer',group:'storage'},{sku:'vase',group:'decor'}];
 assert.match(renderer('furniture',items),/chair[\s\S]*drawer/);
 assert.doesNotMatch(renderer('furniture',items),/data-test="builtin"|data-decor="vase"/);
 assert.doesNotMatch(renderer('decor',items),/data-decor="chair"|data-test="builtin"/);
});
test('비동기 로딩과 탭 왕복에도 전체 섹션 DOM 순서는 고정하고 준비 전 후순위 항목을 감춘다',()=>{
 assert.equal(typeof sections.arrangeCatalogSections,'function');
 const node=id=>({id,hidden:false,children:[],append(...xs){for(const x of xs){for(const p of [body,side])p.children=p.children.filter(y=>y!==x);this.children.push(x);}},insertBefore(x,y){for(const p of [body,side])p.children=p.children.filter(z=>z!==x);this.children.splice(this.children.indexOf(y),0,x);}});
 const body=node('body'),side=node('side'),products=node('lib'),decor=node('decor'),lighting=node('lighting'),curtain=node('curtain');
 body.children=[side,products];side.children=[lighting,curtain,decor];
 const nodes={body,side,products,decor,lighting,curtain};
 sections.arrangeCatalogSections('all',nodes,false);
 assert.ok(side.hidden&&products.hidden);
 sections.arrangeCatalogSections('all',nodes,true);
 assert.deepEqual(body.children.map(x=>x.id),['lib','side']);
 assert.deepEqual(side.children.map(x=>x.id),['decor','lighting','curtain']);
 assert.equal(side.hidden,false);
 sections.arrangeCatalogSections('lg',nodes,true);
 assert.deepEqual(body.children.map(x=>x.id),['side','lib']);
 sections.arrangeCatalogSections('all',nodes,true);
 assert.deepEqual(body.children.map(x=>x.id),['lib','side']);
});
test('전체에서도 실제 LG 상품 렌더러가 카드 기능을 연결한다',()=>{
 const renderer=source.slice(source.indexOf('renderLib = () => {'),source.indexOf('catalogViewReady=true;'));
 assert.match(renderer,/allView\s*=\s*libTab\s*===\s*['"]all['"]/);
 assert.match(renderer,/data-design-add/);assert.match(renderer,/data-place/);assert.match(renderer,/data-pick/);
});
