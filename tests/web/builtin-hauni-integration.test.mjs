import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';

const source=fs.readFileSync(new URL('../../apps/web/js/remodel.js',import.meta.url),'utf8').replace(/\r\n/g,'\n');
function openActual(opts={}) {
  let ctx;
  const selected=['A','A','B','C'];
  const scope={cabPresets:{},project:{scene_state:{placements:[]}},room:{walls:[]},planningEntryStart:s=>s,
    runEd:null,walking:false,studio:{classList:{add(){}}},renderInspector(){},document:{getElementById:()=>({})},
    pid:'qa',cabInfo:{finishes:[],kinds:[]},palInfo:{},api(){},toast(){},nameOf:s=>s,prodOf:()=>null,cabCandidates(){},reviewableFurniture:()=>[],markReviewFurniture(){},
    plannedForFlow:()=>({skus:selected}),currentAppliances:()=>({skus:[...selected]}),chooseDesignAppliances:()=>selected,
    hauniDraft:{load:()=>({scope:'wall',wall_id:'w1',skus:['DRAFT'],existing:{keep:{sku:'F',mode:'keep'}}})},
    closeDock(){},openRunEditor:(_mount,c)=>{ctx=c;return {};},syncUndo(){},readZones(){},syncZones(){},saveRunScene(){},runZones:null};
  const start=source.indexOf('const openSelectedRun = '),end=source.indexOf('\n  };',start);
  assert.ok(start>=0&&end>start);
  const open=vm.runInNewContext('('+source.slice(start+'const openSelectedRun = '.length,end+4).trim().replace(/;$/,'')+')',scope);
  open({},opts);
  return {ctx,scope};
}

test('빌트인 직접 설계는 공통 선택 4대와 변경 창을 기존 편집기에 연결한다',()=>{
  const {ctx}=openActual({catalogSelection:true});
  assert.equal(typeof ctx.selectedSkus,'function');
  assert.deepEqual(JSON.parse(JSON.stringify(ctx.selectedSkus())),['A','A','B','C']);
  assert.equal(typeof ctx.changeAppliances,'function');
  assert.equal(ctx.hauni,null);
});

test('하우니 진입은 기존 초안·유지 가전·채팅 소유권을 보존하고 외부 선택을 강제하지 않는다',()=>{
  const {ctx,scope}=openActual({hauni:true,catalogSelection:true});
  assert.equal(ctx.hauni,scope.hauniDraft);
  assert.equal(typeof ctx.selectedSkus,'undefined');
  assert.equal(typeof ctx.changeAppliances,'undefined');
  assert.deepEqual(ctx.hauni.load().skus,['DRAFT']);
  assert.equal(ctx.hauni.load().existing.keep.mode,'keep');
});

test('기존 장·제품 상세 진입은 가전 선택을 새로 강제하지 않는다',()=>{
  const {ctx}=openActual();
  assert.equal(typeof ctx.selectedSkus,'undefined');
  assert.equal(typeof ctx.changeAppliances,'undefined');
});
