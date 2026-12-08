import test from 'node:test';
import assert from 'node:assert/strict';

const item=(sku,extra={})=>({sku,name:`모델 ${sku}`,category:'refrigerator',product_dims_mm:{w:900,h:1800,d:700},install_type:'built_in',listed:true,sale_status:'ACTIVE',...extra});
const catalog=[item('F'),item('K',{category:'kimchi_refrigerator'}),item('D',{category:'dishwasher'}),item('C',{category:'cooktop'}),item('OUT',{sale_status:'SOLD_OUT'}),item('NO_DIM',{product_dims_mm:null}),item('DEMO',{demo_only:true}),item('OLD',{sale_status:'DISCONTINUED'}),item('HIDDEN',{listed:false})];
const deferred=()=>{let resolve,reject;const promise=new Promise((a,b)=>{resolve=a;reject=b;});return {promise,resolve,reject};};
const tick=()=>new Promise(resolve=>setImmediate(resolve));
async function open(t,ctx={},start={}) {
  const mod=await import('../../apps/web/js/appliancepicker.js').catch(()=>({}));assert.equal(typeof mod.mountAppliancePicker,'function','외부 가전 선택 화면 export');
  const mount=new Mount(),confirmed=[],cancelled=[];
  const picker=mod.mountAppliancePicker(mount,{products:()=>catalog,onConfirm:skus=>{confirmed.push(skus);},onCancel:()=>cancelled.push(true),...ctx},start);
  t.after(()=>picker.dispose());return {mount,picker,confirmed,cancelled};
}

test('외부 화면에서 모델과 대수를 함께 고르고 확정 전에는 원본 선택을 변경하지 않는다',async t=>{
  const start={skus:['F','F','D'],cat:'refrigerator'},h=await open(t,{},start);
  assert.match(h.mount.innerHTML,/가전 먼저 고르기/);assert.match(h.mount.innerHTML,/선택한 가전으로 맞춤가구 설계/);
  await h.mount.fire('[data-ap-add="F"]');await h.mount.fire('[data-ap-minus="F"]');
  await h.mount.fire('[data-ap-qty="D"]','change','2');
  assert.deepEqual(h.picker.getSelection(),{skus:['F','F','D','D'],cat:'refrigerator'});assert.deepEqual(start.skus,['F','F','D']);assert.equal(h.confirmed.length,0);
  const copy=h.picker.getSelection();copy.skus.push('C');assert.equal(h.picker.getSelection().skus.length,4);
  await h.mount.fire('[data-ap-confirm]');assert.deepEqual(h.confirmed,[['F','F','D','D']]);
});

test('빈 선택은 확정할 수 없고 같은 모델도 최대 12대까지만 고른다',async t=>{
  const h=await open(t);assert.equal(h.mount.querySelector('[data-ap-confirm]').disabled,true);
  for(let i=0;i<12;i++)await h.mount.fire('[data-ap-add="F"]');
  assert.equal(h.picker.getSelection().skus.length,12);assert.equal(h.mount.querySelector('[data-ap-add="F"]').disabled,true);
  await h.mount.fire('[data-ap-add="F"]');assert.equal(h.picker.getSelection().skus.length,12);
  await h.mount.fire('[data-ap-qty="F"]','change','0');assert.deepEqual(h.picker.getSelection().skus,[]);assert.equal(h.mount.querySelector('[data-ap-confirm]').disabled,true);
});

test('판매중 실제 모델을 기본으로 보여 주고 치수 미확인 제품은 사유와 함께 선택을 막는다',async t=>{
  const h=await open(t);assert.ok(h.mount.querySelector('[data-ap-add="F"]'));assert.ok(h.mount.querySelector('[data-ap-add="OUT"]'));
  for(const sku of ['DEMO','OLD','HIDDEN'])assert.equal(h.mount.querySelector(`[data-ap-add="${sku}"]`),null);
  assert.equal(h.mount.querySelector('[data-ap-add="NO_DIM"]').disabled,true);assert.match(h.mount.innerHTML,/치수.*확인 필요/);
  await h.mount.fire('[data-ap-add="NO_DIM"]');assert.deepEqual(h.picker.getSelection().skus,[]);
});

test('기존 미확인·판매종료 SKU는 조용히 빼지 않고 요약에서 수정할 때까지 확정을 막는다',async t=>{
  const h=await open(t,{}, {skus:['MISSING','OLD','NO_DIM','F']});
  assert.deepEqual(h.picker.getSelection().skus,['MISSING','OLD','NO_DIM','F']);assert.equal(h.mount.querySelector('[data-ap-confirm]').disabled,true);
  assert.match(h.mount.innerHTML,/MISSING/);for(const sku of ['MISSING','OLD','NO_DIM'])await h.mount.fire(`[data-ap-qty="${sku}"]`,'change','0');
  assert.deepEqual(h.picker.getSelection().skus,['F']);assert.equal(h.mount.querySelector('[data-ap-confirm]').disabled,false);
});

test('종류와 모델 검색을 바꿔도 이미 고른 SKU 수량은 그대로 남는다',async t=>{
  const h=await open(t,{}, {skus:['F','F']});await h.mount.fire('[data-ap-cat="dishwasher"]');assert.ok(h.mount.querySelector('[data-ap-add="D"]'));
  await h.mount.fire('[data-ap-q]','input','없음');assert.equal(h.mount.querySelector('[data-ap-add="D"]'),null);assert.match(h.mount.innerHTML,/맞는 모델이 없어요/);
  assert.deepEqual(h.picker.getSelection().skus,['F','F']);assert.equal(h.picker.getSelection().cat,'dishwasher');
});

test('확정 실패 false와 예외는 화면·대수를 유지하고 처리 중 중복 확정과 변경을 막는다',async t=>{
  const wait=deferred();let calls=0;
  const h=await open(t,{onConfirm:async()=>{calls++;if(calls===1)return wait.promise;throw Error('<저장 실패>');}}, {skus:['F']});
  const first=h.mount.fire('[data-ap-confirm]');await h.mount.fire('[data-ap-confirm]');await h.mount.fire('[data-ap-add="F"]');
  assert.equal(calls,1);assert.deepEqual(h.picker.getSelection().skus,['F']);wait.resolve(false);await first;
  assert.equal(h.mount.querySelector('[data-ap-confirm]').disabled,false);await h.mount.fire('[data-ap-confirm]');
  assert.match(h.mount.innerHTML,/&lt;저장 실패&gt;/);assert.equal(h.mount.querySelector('[data-ap-confirm]').disabled,false);assert.equal(calls,2);
});

test('성공 시 부모가 같은 mount에 바꾼 화면을 지우거나 다시 그리지 않는다',async t=>{
  let h;h=await open(t,{onConfirm:()=>{h.mount.innerHTML='<p>맞춤가구 설계 화면</p>';return true;}}, {skus:['F']});
  await h.mount.fire('[data-ap-confirm]');assert.equal(h.mount.innerHTML,'<p>맞춤가구 설계 화면</p>');h.picker.dispose();assert.equal(h.mount.innerHTML,'<p>맞춤가구 설계 화면</p>');
});

test('취소·dispose 뒤 늦은 추천 응답이 화면을 되살리거나 선택을 저장하지 않는다',async t=>{
  const wait=deferred(),start={skus:['F','F']},h=await open(t,{requestRecommendations:()=>wait.promise},start);
  await h.mount.fire('[data-ap-add="F"]');h.picker.cancel();assert.equal(h.cancelled.length,1);assert.deepEqual(start.skus,['F','F']);assert.equal(h.confirmed.length,0);
  h.mount.innerHTML='<p>이전 화면</p>';wait.resolve({recommendations:[{sku:'C',rank:1}],planning_context:{household:{people_count:3,confirmed_count:true}}});await tick();
  assert.equal(h.mount.innerHTML,'<p>이전 화면</p>');h.picker.cancel();assert.equal(h.cancelled.length,1);
});

test('추천은 서버 근거가 있을 때만 배지·순서로 보이고 모델을 자동 추가·교체하지 않는다',async t=>{
  const wait=deferred(),h=await open(t,{requestRecommendations:()=>wait.promise},{skus:['F','F']});
  assert.doesNotMatch(h.mount.innerHTML,/인원수 기반 추천/);
  wait.resolve({recommendations:[{sku:'OUT',rank:1,reasons:['3인 가구 용량 비교']}],planning_context:{household:{label:'3인 가구',people_count:3,confirmed_count:true},house:{area_m2:84,pyeong:25.4,confirmed:false}},revision:'r'});await tick();
  assert.match(h.mount.innerHTML,/인원수 기반 추천/);assert.match(h.mount.innerHTML,/3인 가구 용량 비교/);assert.match(h.mount.innerHTML,/추정/);assert.ok(h.mount.innerHTML.indexOf('data-ap-add="OUT"')<h.mount.innerHTML.indexOf('data-ap-add="F"'));
  assert.deepEqual(h.picker.getSelection().skus,['F','F']);
});

test('검색·추천 재그리기가 현재 스크롤과 입력 포커스·커서를 보존한다',async t=>{
  const wait=deferred(),h=await open(t,{requestRecommendations:()=>wait.promise},{skus:['F']});h.mount.scrollTop=640;
  const q=h.mount.querySelector('[data-ap-q]');q.focus();q.setSelectionRange(1,2);await h.mount.fire('[data-ap-q]','input','모델');
  assert.equal(h.mount.scrollTop,640);assert.equal(h.mount.ownerDocument.activeElement,h.mount.querySelector('[data-ap-q]'));assert.deepEqual(h.mount.ownerDocument.activeElement.range,[1,2]);
  h.mount.scrollTop=700;wait.resolve({recommendations:[],planning_context:{household:{label:'모름',confirmed_count:false}}});await tick();
  assert.equal(h.mount.scrollTop,700);assert.equal(h.mount.ownerDocument.activeElement,h.mount.querySelector('[data-ap-q]'));assert.doesNotMatch(h.mount.innerHTML,/인원수 기반 추천/);
});

test('수량 입력 뒤 추천이 DOM을 교체해 change가 발생하지 않아도 표시한 3대를 확정한다',async t=>{
  const wait=deferred(),h=await open(t,{requestRecommendations:()=>wait.promise},{skus:['F','F']});
  h.mount.querySelector('[data-ap-qty="F"]').focus();await h.mount.fire('[data-ap-qty="F"]','input','3');
  wait.resolve({recommendations:[],planning_context:{}});await tick();assert.equal(h.mount.querySelector('[data-ap-qty="F"]').value,'3');
  // 실제 Chrome: 새 input.value를 프로그램으로 복원하면 confirm click에서 change가 나지 않는다.
  await h.mount.fire('[data-ap-confirm]');assert.deepEqual(h.confirmed,[['F','F','F']]);
});

test('추천 중의 잘못된 수량은 이전 값으로 몰래 확정하지 않고 수정할 때까지 막는다',async t=>{
  const wait=deferred(),h=await open(t,{requestRecommendations:()=>wait.promise},{skus:['F','F']});
  h.mount.querySelector('[data-ap-qty="F"]').focus();await h.mount.fire('[data-ap-qty="F"]','input','20');
  wait.resolve({recommendations:[],planning_context:{}});await tick();assert.equal(h.mount.querySelector('[data-ap-qty="F"]').value,'20');
  assert.deepEqual(h.picker.getSelection().skus,['F','F']);assert.equal(h.mount.querySelector('[data-ap-confirm]').disabled,true);
  await h.mount.fire('[data-ap-confirm]');assert.equal(h.confirmed.length,0);
  await h.mount.fire('[data-ap-qty="F"]','input','3');assert.equal(h.mount.querySelector('[data-ap-confirm]').disabled,false);
  await h.mount.fire('[data-ap-confirm]');assert.equal(h.confirmed[0].length,3);
});

test('input 시점에도 빈 값·음수·소수·총 12대 초과를 막으며 0과 전체 12대는 유지한다',async t=>{
  const h=await open(t,{}, {skus:['F','F','D']});
  for(const value of ['', '-1', '1.5', '12']){
    await h.mount.fire('[data-ap-qty="F"]','input',value);assert.equal(h.mount.querySelector('[data-ap-confirm]').disabled,true,value);assert.deepEqual(h.picker.getSelection().skus,['F','F','D']);
  }
  await h.mount.fire('[data-ap-qty="F"]','input','11');assert.equal(h.picker.getSelection().skus.length,12);assert.equal(h.mount.querySelector('[data-ap-confirm]').disabled,false);
  await h.mount.fire('[data-ap-qty="F"]','input','0');assert.deepEqual(h.picker.getSelection().skus,['D']);
  await h.mount.fire('[data-ap-qty="D"]','input','0');assert.deepEqual(h.picker.getSelection().skus,[]);assert.equal(h.mount.querySelector('[data-ap-confirm]').disabled,true);
});

class Mount {
  elements=new Map();ownerDocument={activeElement:null};scrollTop=0;scrollLeft=0;scrollHeight=2400;clientHeight=600;
  set innerHTML(value){this.html=value;this.elements.clear();this.scrollTop=0;}get innerHTML(){return this.html || '';}
  contains(el){return [...this.elements.values()].includes(el);}getBoundingClientRect(){return {top:0,bottom:600};}
  querySelector(selector){return this.querySelectorAll(selector)[0]||null;}
  querySelectorAll(selector){
    if(selector==='.pfl'||selector==='[data-pf-card]')return [];
    const tagNames=selector.includes(',')?selector.split(',').map(s=>s.trim()):null;
    const attr=selector.startsWith('[')?selector.slice(1,-1).split('=')[0]:null,wanted=selector.match(/="([^"]*)"/)?.[1];
    return [...this.innerHTML.matchAll(/<([a-z][\w-]*)\b[^>]*>/gi)].filter(m=>tagNames?tagNames.includes(m[1]):attr?new RegExp('(?:^|\\s)'+attr+'(?:="([^"]*)")?(?=\\s|>)').test(m[0])&& (wanted===undefined||m[0].match(new RegExp(attr+'="([^"]*)"'))?.[1]===wanted):m[1]===selector).map(m=>{
      if(!this.elements.has(m.index)){
        const attrs=[...m[0].matchAll(/([\w-]+)(?:="([^"]*)")?/g)].slice(1).map(a=>({name:a[1],value:a[2]||''})),dataset={};for(const a of attrs)if(a.name.startsWith('data-'))dataset[a.name.slice(5).replace(/-([a-z])/g,(_,c)=>c.toUpperCase())]=a.value;
        const mount=this,handlers={};const el={dataset,attributes:attrs,id:'',tagName:m[1].toUpperCase(),value:attrs.find(a=>a.name==='value')?.value||'',disabled:attrs.some(a=>a.name==='disabled'),open:attrs.some(a=>a.name==='open'),selectionStart:0,selectionEnd:0,handlers,
          getAttribute:k=>attrs.find(a=>a.name===k)?.value ?? null,hasAttribute:k=>attrs.some(a=>a.name===k),closest:()=>null,querySelector:()=>null,
          addEventListener:(type,fn)=>{handlers[type]=fn;},removeEventListener:(type,fn)=>{if(handlers[type]===fn)delete handlers[type];},
          getBoundingClientRect:()=>({top:900-mount.scrollTop,bottom:936-mount.scrollTop}),focus:opts=>{mount.ownerDocument.activeElement=el;el.focusOptions=opts;},setSelectionRange:(a,b)=>{el.selectionStart=a;el.selectionEnd=b;el.range=[a,b];}};
        this.elements.set(m.index,el);
      }return this.elements.get(m.index);
    });
  }
  async fire(selector,type='click',value){const el=this.querySelector(selector);assert.ok(el,selector);if(el.disabled)return;if(value!==undefined)el.value=value;return el.handlers[type]?.({target:el,currentTarget:el,preventDefault(){}});}
}
