import test from 'node:test';
import assert from 'node:assert/strict';

const panel=()=>{
  const p={scrollTop:480,scrollLeft:0,scrollHeight:2400,clientHeight:600,ownerDocument:{},querySelector:s=>p.querySelectorAll(s)[0]||null,querySelectorAll:s=>s==='details'?[p.detail]:s==='[data-panel-scroll]'?[]:s==='input, select, button, summary'?[p.input]:s==='[data-pf-dining-seats]'?[p.input]:[],contains:e=>e===p.input,getBoundingClientRect:()=>({top:0,bottom:600})};
  p.input={id:'',tagName:'INPUT',dataset:{pfDiningSeats:''},attributes:[{name:'data-pf-dining-seats',value:''}],getAttribute:k=>k==='data-pf-dining-seats'?'':null,hasAttribute:k=>k==='data-pf-dining-seats',closest:()=>null,selectionStart:1,selectionEnd:2,base:560,getBoundingClientRect:()=>({top:p.input.base-p.scrollTop,bottom:p.input.base-p.scrollTop+36}),focus:opts=>{p.focused=opts;},setSelectionRange:(a,b)=>p.range=[a,b]};
  p.detail={open:true,id:'',dataset:{},getAttribute:()=>null,querySelector:()=>({textContent:'아일랜드 기능·형태'}),closest:()=>null};p.ownerDocument.activeElement=p.input;return p;
};

test('재렌더가 모든 패널 입력의 보던 위치·펼친 상세·포커스·커서를 보존한다',async()=>{
  const mod=await import('../../apps/web/js/panelstate.js').catch(()=>({}));assert.equal(typeof mod.capturePanelState,'function');
  const old=panel(),memory={};const snapshot=mod.capturePanelState(old,memory);
  const next=panel();next.scrollTop=0;next.input.base=690;next.detail.open=false;
  mod.restorePanelState(next,snapshot,memory);
  assert.equal(next.scrollTop,610);assert.equal(next.detail.open,true);assert.deepEqual(next.focused,{preventScroll:true});assert.deepEqual(next.range,[1,2]);
  assert.equal(next.input.getBoundingClientRect().top,80);
});

test('패널 밖으로 옮긴 포커스를 빼앗지 않고 앵커가 없어져도 스크롤을 0으로 만들지 않는다',async()=>{
  const mod=await import('../../apps/web/js/panelstate.js').catch(()=>({}));assert.equal(typeof mod.capturePanelState,'function');
  const old=panel();old.ownerDocument.activeElement={};const snapshot=mod.capturePanelState(old,{});
  const next=panel();next.scrollTop=0;next.querySelectorAll=s=>s==='details'?[next.detail]:[];
  mod.restorePanelState(next,snapshot,{});assert.equal(next.scrollTop,480);assert.equal(next.focused,undefined);
});

test('만드는 중 화면에 가려진(inert) 패널은 위치를 재지 않는다 (밑에서 편집기를 여는 동안 화면을 멈추지 않게)',async()=>{
  const mod=await import('../../apps/web/js/panelstate.js');
  const old=panel();old.closest=s=>s==='[inert]'?{}:null;
  old.getBoundingClientRect=()=>{throw new Error('가려진 패널에서 레이아웃을 강제로 계산했다');};
  const snapshot=mod.capturePanelState(old,{});
  const next=panel();next.scrollTop=0;next.getBoundingClientRect=old.getBoundingClientRect;
  mod.restorePanelState(next,snapshot,{});assert.equal(next.scrollTop,0);
});

test('화면 밖이라 그리지 않는 카드(content-visibility) 속 입력은 위치를 재지 않는다',async()=>{
  const mod=await import('../../apps/web/js/panelstate.js');
  const old=panel(),off={...old.input,checkVisibility:()=>false,getBoundingClientRect:()=>{throw new Error('그리지 않는 카드를 쟀다');}};
  const all=old.querySelectorAll;old.querySelectorAll=s=>s==='input, select, button, summary'?[off,old.input]:all(s);
  old.input.checkVisibility=()=>true;
  const snapshot=mod.capturePanelState(old,{});
  assert.equal(snapshot.scroll[0].top,480);
});
