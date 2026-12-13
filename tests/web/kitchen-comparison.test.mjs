import test from 'node:test';
import assert from 'node:assert/strict';
import {flowHtml,newFlow,setScope,setWall,setWallRange} from '../../apps/web/js/planflow.js';

const helpers={nameOf:s=>s,wallNo:()=>1,products:()=>[],product:()=>null};
function render(over={}){
  const fs=newFlow({skus:['F']});setScope(fs,'wall');setWall(fs,'w1');setWallRange(fs,[0,6000]);
  fs.plans={scope:'wall',candidates:[{id:'candidate',layout_ko:'ㄱ자형',walls:[],apps:{fridges:[{sku:'F'}]},unplaced:[],notes:[],checks:[],replaces:[],...over}],partial:[],excluded:[],not_placed:[]};
  return flowHtml(fs,helpers);
}

test('배치안은 실제 가구의 종류와 수량을 보여 주며 내부 preset 코드를 노출하지 않는다',()=>{
  const html=render({furniture:[{kind:'base',style:'drawer',preset:'base_drawer3',label:'서랍 하부장',count:3},{kind:'glass_wall',style:'door',preset:'wall_glass',label:'유리 상부장',count:2},{kind:'pantry',style:'pullout',preset:'tall_pullout',label:'<인출식 팬트리>',count:1}]});
  assert.match(html,/실제 가구 구성/);assert.match(html,/서랍 하부장 3개/);assert.match(html,/유리 상부장 2개/);assert.match(html,/&lt;인출식 팬트리&gt; 1개/);
  assert.doesNotMatch(html,/base_drawer3|wall_glass|tall_pullout|<인출식 팬트리>/);
});

test('가구 구성 요청·반영·생략과 디자인 출처는 접힌 상세에 설치 기준과 구분해 표시한다',()=>{
  const source={label:'IKEA 가구 구성',url:'https://www.ikea.com/kr/ko/rooms/kitchen/',role:'design_reference'};
  const html=render({composition:[{requested:{lower:'mixed',upper:'glass_mixed',pantry:'prefer'},applied:[{feature:'glass',preset:'wall_glass',reason:'싱크 위를 피한 유리 진열장'}],skipped:[{feature:'pantry',reason:'팬트리 여유 공간 부족'}],sources:[source,{label:'잘못된 링크',url:'javascript:alert(1)',role:'design_reference'}]}, {requested:{lower:'mixed',upper:'glass_mixed',pantry:'prefer'},applied:[],skipped:[],sources:[source]}]});
  const detail=html.match(/<details\b([^>]*)><summary>가구 구성 반영·디자인 참고<\/summary>([\s\S]*?)<\/details>/);
  assert.ok(detail);assert.doesNotMatch(detail[1],/\bopen\b/);
  for(const text of ['서랍·여닫이 혼합','유리·닫힌 상부장 혼합','싱크 위를 피한 유리 진열장','팬트리 여유 공간 부족','디자인 참고 자료','제조사 설치 기준과 별도로'])assert.ok(detail[2].includes(text),text);
  assert.match(detail[2],/href="https:\/\/www\.ikea\.com\/kr\/ko\/rooms\/kitchen\/"[^>]*rel="noopener noreferrer"/);
  assert.equal((detail[2].match(/href="https:\/\/www\.ikea\.com/g)||[]).length,1,'같은 디자인 링크는 한 번만 표시한다');
  assert.doesNotMatch(detail[2],/href="javascript:|wall_glass|reference_id/);
  assert.match(detail[2],/잘못된 링크/);
});

test('식기세척기 문을 연 경로는 서버의 통행 가능·확인 필요·통행 불가·해당 없음을 구분한다',()=>{
  for(const [state,label] of [['pass','통행 가능'],['check','확인 필요'],['blocked','통행 불가'],['not_applicable','해당 없음']]){
    const route={label:'sink → dishwasher',mode:'door_open',source:'LG 식기세척기 설치 자료',reachable:state==='pass'?true:state==='blocked'?false:null,length_m:state==='pass'?1.8:null,min_width_m:state==='pass'?.95:null,path:[]};
    const html=render({assessment:{installation:{status:'check',checks:[]},movement:{entrance_status:'known',operating_status:state,operation_routes:state==='not_applicable'?[]:[route],entry_routes:[],work_routes:[],checks:state==='check'?['문 열림 치수 확인 필요']:[],assumptions:['문 열림 공간과 통행 공간은 별도 계산']}}});
    assert.ok(html.includes(`문 열림 상태: ${label}`),state);
    if(state!=='not_applicable'){
      assert.match(html,/식기세척기 문을 연 상태의 경로/);assert.match(html,/싱크 → 식기세척기/);assert.match(html,/LG 식기세척기 설치 자료/);assert.doesNotMatch(html.replace(/<[^>]*>/g,''),/sink|dishwasher/);
    }
    if(state==='pass'){assert.match(html,/1.8 m/);assert.match(html,/950 mm/);}
    if(state==='check'){assert.match(html,/문 열림 치수 확인 필요/);assert.doesNotMatch(html,/문 열림 상태: 통행 가능/);}
    assert.match(html,/문 열림 공간과 통행 공간은 별도 계산/);
  }
});

test('문 열림 치수 출처와 디자인 출처를 섞지 않으며 출처 객체도 안전하게 표시한다',()=>{
  const html=render({assessment:{movement:{entrance_status:'check',operating_status:'check',entry_routes:[],work_routes:[],checks:[],operation_routes:[{label:'dishwasher → prep',mode:'door_open',reachable:null,source:{label:'<LG 설치 자료>',url:'https://www.lge.co.kr/support/manuals'}}]}}});
  assert.match(html,/식기세척기 → 손질대/);assert.match(html,/문 열림 치수 출처/);assert.match(html,/&lt;LG 설치 자료&gt;/);assert.match(html,/href="https:\/\/www\.lge\.co\.kr\/support\/manuals"/);
  assert.doesNotMatch(html,/\[object Object\]|<LG 설치 자료>|디자인 참고 자료/);
});

test('구성·문 열림 평가가 없는 기존 응답에 확인되지 않은 내용을 추가하지 않는다',()=>{
  const html=render();assert.doesNotMatch(html,/실제 가구 구성|가구 구성 반영·디자인 참고|문 열림 상태/);
});
