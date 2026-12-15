import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';
import * as catalog from '../../apps/web/js/catalogsections.js';

const source=fs.readFileSync(new URL('../../apps/web/js/remodel.js',import.meta.url),'utf8').replace(/\r\n/g,'\n');
const renderSource=source.slice(source.indexOf('function renderDesignEntry()'),source.indexOf('\n  function chooseDesignAppliances()'));
function mount({tab='lg',loaded=true,skus=[]}={}){
  const calls=[],button={disabled:true,onclick:null},edit={hidden:false,innerHTML:''};
  const header={querySelector:()=>button};
  const scope={libTab:tab,project:loaded?{}:null,room:loaded?{}:null,
    document:{getElementById:id=>id==='catalogDesignEntry'?header:id==='applianceEditEntry'?edit:null},
    inlineAppliances:{state:()=>({skus,editing:false})},currentAppliances:()=>({skus}),
    openLib:on=>calls.push(['library',on]),openHauniDesign:()=>calls.push(['hauni']),
  };
  vm.runInNewContext(renderSource+'\nrenderDesignEntry();',scope);
  return {calls,button,edit,scope};
}

test('공통 카드는 예전 하우니 문구 하나로 가족·가전 요약과 직접 설계 진입을 대체한다',()=>{
  assert.equal(typeof catalog.catalogDesignEntryHtml,'function');
  const html=catalog.catalogDesignEntryHtml();
  assert.match(html,/하우니와 설계하기/);
  assert.doesNotMatch(html,/<small>/); // 카드 이름만 (설명 글 없음)
  assert.match(html,/data-hd-open/);
  assert.doesNotMatch(html,/직접 설계하기|빌트인에서 보기|선택한 가전|가구원|data-run-new/);
});

test('여섯 카테고리가 같은 상단 카드 한 개를 공유하며 검색과 분류 위에 놓인다',()=>{
  const start=source.indexOf('<aside class="lib"'),end=source.indexOf('</aside>',start),html=source.slice(start,end);
  assert.equal((html.match(/id="catalogDesignEntry"/g)||[]).length,1);
  assert.ok(html.indexOf('id="libTabs"')<html.indexOf('id="catalogDesignEntry"'));
  assert.ok(html.indexOf('id="catalogDesignEntry"')<html.indexOf('id="builtinGroups"'));
  assert.doesNotMatch(html,/id="(?:builtinEntry|designEntry)"/);
  assert.match(html,/id="q"/);assert.match(html,/id="builtinQ"/);
});

test('가전 0대여도 모든 카테고리에서 같은 하우니 모드로 한 번만 진입한다',()=>{
  for(const [tab] of catalog.LIBRARY_TABS){
    const {button,calls,edit}=mount({tab});
    assert.equal(button.disabled,false,tab);
    assert.equal(edit.hidden,true,tab);
    button.onclick();
    assert.deepEqual(calls,[['library',false],['hauni']],tab);
  }
});

test('탭 재렌더는 하우니를 자동 실행하거나 선택 모델·수량을 바꾸지 않는다',()=>{
  const skus=Object.freeze(['A','A','B','C']),m=mount({skus});
  for(const [tab] of catalog.LIBRARY_TABS){
    m.scope.libTab=tab;
    vm.runInNewContext(renderSource+'\nrenderDesignEntry();',m.scope);
  }
  assert.deepEqual(m.calls,[]);assert.deepEqual(skus,['A','A','B','C']);
  m.button.onclick();assert.equal(m.calls.filter(([k])=>k==='hauni').length,1);
});

test('집을 아직 불러오지 못한 동안에는 같은 카드에서 진입만 잠근다',()=>{
  const {button,calls}=mount({loaded:false});
  assert.equal(button.disabled,true);
  if(button.onclick)button.onclick();
  assert.deepEqual(calls,[]);
});

test('사용자가 어느 탭을 눌러도 같은 카탈로그 패널을 펼친다',()=>{
  const reveals=[],scope={libraryLocation:catalog.libraryLocation,libTab:'lg',furnitureGroup:'all',builtinGroup:'cabinets',
    libAside:{dataset:{}},selectedLightId:null,lightArm:null,lightRealState:null,curtainArm:null,curtains:null,
    document:{querySelectorAll:()=>[]},pid:'qa',saveUiState(){},renderDecorLib(){},renderLib(){},markPaintRoom(){},syncCatsMore(){},openLib:on=>reveals.push(on)};
  const begin=source.indexOf('const setLibTab = '),end=source.indexOf('\n  };',begin);
  const set=vm.runInNewContext('('+source.slice(begin+'const setLibTab = '.length,end+4).trim().replace(/;$/,'')+')',scope);
  for(const [tab] of catalog.LIBRARY_TABS)set(tab,{reveal:true});
  assert.deepEqual(reveals,catalog.LIBRARY_TABS.map(()=>true));
});
