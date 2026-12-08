import test from 'node:test';
import assert from 'node:assert/strict';

const lower={placement_id:'washer',sku:'W',category:'washer'};
const candidate=(upper='D',extra={})=>({upper_sku:upper,kit_sku:'KIT',status:'check',compatibility:'confirmed',can_stack:true,requires_existing_upper:false,checks:[{status:'check',label:'설치 높이 현장 확인 필요',source:{url:'https://www.lge.co.kr/guide'}}],preview:{gap_mm:15,confirmed:false},...extra});
const context=(extra={})=>({placement_id:'washer',sku:'W',category:'washer',one_body:false,current_stack:null,candidates:[candidate()],...extra});
const result=(applied=false,extra={})=>({ok:true,preview:!applied,applied,review:{status:'check',checks:[{status:'check',label:'필수 설치 치수 확인 필요'}]},stack:{lower_id:'washer',upper_id:'dryer',lower_sku:'W',upper_sku:'D',kit_sku:'KIT',preview_gap_mm:15,physical_dimensions_verified:false},scene_state:{placements:[lower,{placement_id:'dryer',sku:'D',stack_on:'washer'}]},...extra});
const deferred=()=>{let resolve,reject;const promise=new Promise((a,b)=>{resolve=a;reject=b;});return {promise,resolve,reject};};
const tick=()=>new Promise(resolve=>setImmediate(resolve));
async function open(t,options={}){
  const mod=await import('../../apps/web/js/laundrypanel.js').catch(()=>({}));assert.equal(typeof mod.mountLaundryPanel,'function');
  const h={host:new Host(),calls:[],scenes:[],restores:0,toasts:[],placed:options.placed||[lower,{placement_id:'dryer',sku:'D'}],owned:options.owned||[],load:options.load||context()};
  h.handle=mod.mountLaundryPanel(h.host,{pid:'p',nameOf:s=>`모델 ${s}`,placements:()=>h.placed,ownedSkus:()=>h.owned,onScene:r=>{h.scenes.push(r);options.onScene?.(r,h);},restore:()=>{h.restores++;},toast:(...args)=>h.toasts.push(args),api:async(path,opts)=>{
    const body=opts?.body&&JSON.parse(opts.body);h.calls.push({path,body});
    return options.api?options.api(path,body,h):body?result(!body.dry_run):h.load;
  }},lower);t.after(()=>h.handle.dispose());await tick();return h;
}

test('공식 후보·필요 키트·확인 필요를 표시하고 기존 동일 SKU 배치를 재사용해 미리 본다',async t=>{
  const h=await open(t);assert.equal(h.calls[0].path,'/api/projects/p/placements/washer/laundry');
  assert.match(h.host.innerHTML,/모델 D/);assert.match(h.host.innerHTML,/KIT/);assert.match(h.host.innerHTML,/확인 필요/);assert.match(h.host.innerHTML,/15\s*mm/);assert.match(h.host.innerHTML,/공식 설치 치수.*아니/);
  assert.doesNotMatch(h.host.innerHTML,/설치 적합/);await h.host.fire('[data-lp-preview]');
  assert.deepEqual(h.calls.at(-1),{path:'/api/projects/p/laundry-stacks',body:{lower_id:'washer',upper_id:'dryer',kit_sku:'KIT',dry_run:true}});
  assert.equal(h.scenes.length,1);assert.equal(h.scenes[0].applied,false);assert.ok(h.host.querySelector('[data-lp-apply]'));
});

test('새 제품은 사용자가 명시한 경우에만 새 1대로 요청하고 이전 preview를 취소한다',async t=>{
  const h=await open(t);await h.host.fire('[data-lp-preview]');await h.host.fire('[data-lp-target]','change','new');
  assert.equal(h.restores,1);assert.equal(h.host.querySelector('[data-lp-apply]'),null);assert.match(h.host.innerHTML,/새 제품 1대 추가/);
  await h.host.fire('[data-lp-preview]');assert.deepEqual(h.calls.at(-1).body,{lower_id:'washer',upper_sku:'D',kit_sku:'KIT',dry_run:true});
});

test('requires_existing_upper 모델은 보유·기존 배치가 없으면 구매를 막고 보유품이면 구분해 배치한다',async t=>{
  const load=context({candidates:[candidate('D',{requires_existing_upper:true})]});
  const missing=await open(t,{placed:[lower],load});assert.match(missing.host.innerHTML,/보유|기존/);assert.equal(missing.host.querySelector('[data-lp-candidate="0"]').disabled,true);
  assert.equal(missing.host.querySelector('[data-lp-preview]')?.disabled??true,true);assert.equal(missing.calls.length,1);
  const owned=await open(t,{placed:[lower],owned:['D'],load});assert.match(owned.host.innerHTML,/보유 제품 1대 배치/);assert.doesNotMatch(owned.host.innerHTML,/새 제품 1대 추가/);
  await owned.host.fire('[data-lp-target]','change','owned');
  await owned.host.fire('[data-lp-preview]');assert.equal(owned.calls.at(-1).body.upper_sku,'D');assert.equal('upper_id' in owned.calls.at(-1).body,false);
});

test('일체형 워시타워는 한 제품으로 안내하고 추가 적층 요청을 제공하지 않는다',async t=>{
  const h=await open(t,{load:context({category:'wash_tower',one_body:true,candidates:[candidate()]})});
  assert.match(h.host.innerHTML,/한 제품|일체형/);assert.match(h.host.innerHTML,/추가 적층/);assert.equal(h.host.querySelector('[data-lp-preview]'),null);assert.equal(h.calls.length,1);
});

test('미지원 조합·잘못된 키트 후보는 이유를 표시하고 선택·요청을 막는다',async t=>{
  const h=await open(t,{load:context({candidates:[candidate('X',{can_stack:false,compatibility:'incompatible',checks:[{status:'blocked',label:'이 키트로 설치할 수 없어요'}]})]})});
  assert.match(h.host.innerHTML,/이 키트로 설치할 수 없어요/);assert.equal(h.host.querySelector('[data-lp-candidate="0"]').disabled,true);assert.equal(h.host.querySelector('[data-lp-apply]'),null);
});

test('미리보기 이후 적용은 같은 조건을 dry_run false로 매번 서버에 다시 검증한다',async t=>{
  const h=await open(t);await h.host.fire('[data-lp-preview]');await h.host.fire('[data-lp-apply]');
  assert.deepEqual(h.calls.at(-1).body,{lower_id:'washer',upper_id:'dryer',kit_sku:'KIT',dry_run:false});assert.equal(h.scenes.length,2);assert.equal(h.scenes[1].applied,true);
  assert.match(h.host.innerHTML,/확인 필요/);h.handle.dispose();assert.equal(h.restores,0,'적용된 실제 장면은 취소하지 않는다');
});

test('preview 실패·차단 review·잘못된 applied 응답 뒤에는 적용을 제공하지 않는다',async t=>{
  for(const response of [{ok:false,review:{status:'blocked',checks:[{label:'높이 부족',status:'blocked'}]}},result(false,{review:{status:'blocked',checks:[{label:'키트 조건 불충족',status:'blocked'}]}}),result(true)]){
    const h=await open(t,{api:(_,body)=>body?response:context()});await h.host.fire('[data-lp-preview]');assert.equal(h.host.querySelector('[data-lp-apply]'),null);assert.equal(h.scenes.length,0);
  }
});

test('apply의 최신 서버 검사가 거절되면 임시 장면을 복원하고 다시 적용하지 않는다',async t=>{
  const h=await open(t,{api:(_,body)=>!body?context():body.dry_run?result(false):{ok:false,laundry_result:{review:{status:'blocked',checks:[{status:'blocked',label:'최신 공간에서 충돌'}]}}}});
  await h.host.fire('[data-lp-preview]');await h.host.fire('[data-lp-apply]');assert.equal(h.scenes.length,1);assert.equal(h.restores,1);assert.equal(h.host.querySelector('[data-lp-apply]'),null);assert.match(h.host.innerHTML,/최신 공간에서 충돌/);
});

test('선택 변경 뒤 늦은 preview와 dispose 뒤 늦은 GET이 패널·장면을 되살리지 않는다',async t=>{
  const wait=deferred(),h=await open(t,{load:context({candidates:[candidate(),candidate('E')]}),api:(_,body)=>body?wait.promise:context({candidates:[candidate(),candidate('E')]})});
  const pending=h.host.fire('[data-lp-preview]');await h.host.fire('[data-lp-candidate="1"]');wait.resolve(result(false));await pending;assert.equal(h.scenes.length,0);assert.equal(h.host.querySelector('[data-lp-apply]'),null);
  const loading=deferred(),late=await open(t,{api:()=>loading.promise});late.handle.dispose();late.host.innerHTML='<p>다른 제품</p>';loading.resolve(context());await tick();assert.equal(late.host.innerHTML,'<p>다른 제품</p>');
});

test('미리보기 취소와 dispose는 restore하고 부모가 교체한 같은 host DOM을 유지한다',async t=>{
  const h=await open(t);await h.host.fire('[data-lp-preview]');await h.host.fire('[data-lp-cancel]');assert.equal(h.restores,1);assert.equal(h.host.querySelector('[data-lp-apply]'),null);
  await h.host.fire('[data-lp-preview]');h.host.innerHTML='<p>다음 속성</p>';h.handle.dispose();assert.equal(h.restores,2);assert.equal(h.host.innerHTML,'<p>다음 속성</p>');
});

test('비동기 재판정 뒤에도 선택 입력과 스크롤을 유지하고 GET·POST 오류를 재시도할 수 있다',async t=>{
  let fail=true;const wait=deferred(),h=await open(t,{api:(_,body)=>{if(!body){if(fail)throw Error('<읽기 실패>');return context();}return wait.promise;}});
  assert.match(h.host.innerHTML,/&lt;읽기 실패&gt;/);fail=false;await h.host.fire('[data-lp-retry]');await tick();
  const select=h.host.querySelector('[data-lp-target]');select.focus();h.host.scrollTop=480;
  const pending=h.host.fire('[data-lp-preview]');wait.resolve(result(false));await pending;assert.equal(h.host.scrollTop,480);assert.equal(h.host.ownerDocument.activeElement,h.host.querySelector('[data-lp-target]'));
});

test('기존 건조기가 있는 후보를 먼저 재사용하고 새 모델은 명시 선택 전까지 요청하지 않는다',async t=>{
  const h=await open(t,{load:context({candidates:[candidate('E'),candidate('D')]})});
  await h.host.fire('[data-lp-preview]');assert.equal(h.calls.at(-1).body.upper_id,'dryer');
  await h.host.fire('[data-lp-candidate="0"]');assert.equal(h.host.querySelector('[data-lp-preview]').disabled,true);
  const n=h.calls.length;await h.host.fire('[data-lp-preview]');assert.equal(h.calls.length,n);
  await h.host.fire('[data-lp-target]','change','new');await h.host.fire('[data-lp-preview]');assert.equal(h.calls.at(-1).body.upper_sku,'E');assert.equal('upper_id' in h.calls.at(-1).body,false);
});

test('POST 연결 예외 뒤 apply를 막고 같은 조합을 다시 미리 볼 수 있다',async t=>{
  let reject=false;const h=await open(t,{api:(_,body)=>{if(!body)return context();if(reject)throw Error('<연결 실패>');return result(false);}});
  await h.host.fire('[data-lp-preview]');reject=true;await h.host.fire('[data-lp-apply]');
  assert.equal(h.restores,1);assert.equal(h.host.querySelector('[data-lp-apply]'),null);assert.match(h.host.innerHTML,/&lt;연결 실패&gt;/);
  reject=false;await h.host.fire('[data-lp-preview]');assert.ok(h.host.querySelector('[data-lp-apply]'));
});

test('실제 apply 뒤 부모가 같은 host를 다시 만들고 dispose해도 임시 화면으로 되돌리지 않는다',async t=>{
  const h=await open(t,{onScene:(r,current)=>{if(r.applied){current.host.innerHTML='<p>새 속성 패널</p>';current.handle.dispose();}}});
  await h.host.fire('[data-lp-preview]');await h.host.fire('[data-lp-apply]');
  assert.equal(h.host.innerHTML,'<p>새 속성 패널</p>');assert.equal(h.restores,0);assert.equal(h.scenes.at(-1).applied,true);
});

class Host{
  elements=new Map();ownerDocument={activeElement:null};scrollTop=0;scrollLeft=0;scrollHeight=2000;clientHeight=600;
  set innerHTML(value){this.html=value;this.elements.clear();this.scrollTop=0;}get innerHTML(){return this.html||'';}
  contains(el){return [...this.elements.values()].includes(el);}getBoundingClientRect(){return {top:0,bottom:600};}
  querySelector(selector){return this.querySelectorAll(selector)[0]||null;}
  querySelectorAll(selector){
    if(selector==='.pfl'||selector==='[data-pf-card]')return [];
    const tags=selector.includes(',')?selector.split(',').map(s=>s.trim()):null,attr=selector.startsWith('[')?selector.slice(1,-1).split('=')[0]:null,wanted=selector.match(/="([^"]*)"/)?.[1];
    return [...this.innerHTML.matchAll(/<([a-z][\w-]*)\b[^>]*>/gi)].filter(m=>tags?tags.includes(m[1]):attr?new RegExp('(?:^|\\s)'+attr+'(?:="([^"]*)")?(?=\\s|>)').test(m[0])&&(wanted===undefined||m[0].match(new RegExp(attr+'="([^"]*)"'))?.[1]===wanted):m[1]===selector).map(m=>{
      if(!this.elements.has(m.index)){
        const attrs=[...m[0].matchAll(/([\w-]+)(?:="([^"]*)")?/g)].slice(1).map(a=>({name:a[1],value:a[2]||''})),dataset={};for(const a of attrs)if(a.name.startsWith('data-'))dataset[a.name.slice(5).replace(/-([a-z])/g,(_,c)=>c.toUpperCase())]=a.value;
        const host=this,handlers={},el={dataset,attributes:attrs,id:'',value:attrs.find(a=>a.name==='value')?.value||'',disabled:attrs.some(a=>a.name==='disabled'),open:false,handlers,
          getAttribute:k=>attrs.find(a=>a.name===k)?.value??null,hasAttribute:k=>attrs.some(a=>a.name===k),closest:()=>null,querySelector:()=>null,
          getBoundingClientRect:()=>({top:700-host.scrollTop,bottom:736-host.scrollTop}),focus:()=>{host.ownerDocument.activeElement=el;},
          addEventListener:(type,fn)=>{handlers[type]=fn;},removeEventListener:(type,fn)=>{if(handlers[type]===fn)delete handlers[type];}};
        if(m[1]==='select'){const options=this.innerHTML.slice(m.index,this.innerHTML.indexOf('</select>',m.index));el.value=options.match(/<option value="([^"]*)" selected/)?.[1]||options.match(/<option value="([^"]*)"/)?.[1]||'';}
        this.elements.set(m.index,el);
      }return this.elements.get(m.index);
    });
  }
  async fire(selector,type='click',value){const el=this.querySelector(selector);assert.ok(el,selector);if(el.disabled)return;if(value!==undefined)el.value=value;return el.handlers[type]?.({target:el,currentTarget:el,preventDefault(){}});}
}
