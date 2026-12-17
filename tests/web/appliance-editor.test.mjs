import test from 'node:test';
import assert from 'node:assert/strict';
globalThis.document={getElementById:()=>null,dispatchEvent(){}};globalThis.window={};
const {openRunEditor}=await import('../../apps/web/js/wallrun.js');

const tick=()=>new Promise(r=>setTimeout(r,0));
const previewTick=()=>new Promise(r=>setTimeout(r,170));
const deferred=()=>{let resolve,reject;const promise=new Promise((a,b)=>{resolve=a;reject=b;});return {promise,resolve,reject};};
class Mount {
  hidden=false;dataset={};classList={toggle(){}};elements=new Map();scrollTop=0;scrollLeft=0;
  getBoundingClientRect(){return {top:0,bottom:700};}
  set innerHTML(value){
    this.html=value;this.elements.clear();let top=0;
    this.pfl=value.includes('class="pfl"')?{get scrollTop(){return top;},set scrollTop(value){top=value;},scrollLeft:0,getBoundingClientRect:()=>({top:0,bottom:700}),querySelectorAll:s=>this.tags(s),hasAttribute:()=>false}:null;
    if(this.pfl)Object.defineProperty(this.pfl,'scrollTop',{get:()=>this.layoutVisible===false?0:top,set:value=>{top=this.layoutVisible===false?0:value;}});
  }
  get innerHTML(){return this.html;}
  querySelectorAll(selector){return this.tags(selector);}
  querySelector(selector){return selector==='#elSvg'?null:selector==='.pfl'?this.pfl:this.tags(selector)[0]||null;}
  tags(selector){
    if(!selector.startsWith('[')&&!selector.startsWith('#'))return [];
    const attr=selector.startsWith('#')?'id':selector.slice(1,-1).split('=')[0];
    const wanted=selector.startsWith('#')?selector.slice(1):selector.match(/="([^"]+)"/)?.[1];
    return [...(this.html||'').matchAll(/<[^/!][^>]*>/g)].filter(m=>new RegExp('(?:^|\\s)'+attr+'(?:="([^"]*)")?(?=\\s|>)').test(m[0])).map(m=>{
      const value=m[0].match(new RegExp(attr+'="([^"]*)"'))?.[1];if(wanted!==undefined&&value!==wanted)return null;
      if(!this.elements.has(m.index)){
        const dataset={};for(const a of m[0].matchAll(/data-([\w-]+)="([^"]*)"/g))dataset[a[1].replace(/-([a-z])/g,(_,c)=>c.toUpperCase())]=a[2];
        this.elements.set(m.index,{dataset,handlers:{},disabled:/\sdisabled(?=\s|>)/.test(m[0]),value:m[0].match(/value="([^"]*)"/)?.[1],
          addEventListener(type,fn){this.handlers[type]=fn;},closest(){return null;}});
      }return this.elements.get(m.index);
    }).filter(Boolean);
  }
  fire(selector,type='click',value){const el=this.querySelector(selector);assert.ok(el,selector);assert.equal(el.disabled,false,selector+' enabled');if(value!==undefined)el.value=value;return el.handlers[type]?.({target:el,preventDefault(){}});}
}
const kinds={fridge:{label:'냉장고장',host:['refrigerator','kimchi_refrigerator'],band:'tall'},dishwasher:{host:['dishwasher'],band:'base'},sink:{band:'base'},tvwall:{host:['tv'],band:'tall'}};
const presets={presets:[{id:'bay_fridge',kind:'fridge',label:'냉장고장',room:'kitchen',options:{}},{id:'bay_dishwasher',kind:'dishwasher',label:'식세기장',room:'kitchen',options:{}},{id:'tvwall',kind:'tvwall',label:'TV장',room:'living',options:{}}],sources:{}};
const room={walls:[{wall_id:'w1',start:[0,0],end:[6,0]},{wall_id:'w2',start:[6,0],end:[6,5]}],floor:[[0,0],[6,0],[6,5],[0,5]]};
const zone={zone_id:'z',purpose:'kitchen',polygon_m:[[0,0],[6,0],[6,5],[0,5]]};
const category=sku=>sku==='D'?'dishwasher':sku==='C'?'cooktop':sku==='TV'?'tv':'refrigerator';
function report(body){
  const placements=[],modules=[];
  const rows={base:[],wall:[]};
  for(const tier of ['base','wall'])for(const [idx,m] of (body.rows?.[tier]||[]).entries()){
    const id=m.id||`${tier}${idx}`,kind=m.preset==='tvwall'?'tvwall':m.preset==='bay_dishwasher'?'dishwasher':'fridge';
    const cab={kind,preset:m.preset||'bay_fridge',outer_mm:{w:1000,h:2200,d:700,...m.outer_mm},parts:{},finish:{}};
    const sku=m.app?.sku||(m.app?.id||m.id?'F':null);
    const app=sku?{id:id+'_app',sku,cab_made:true}:null;
    placements.push({placement_id:id,cab,sku:'decor:cab_'+kind});if(app)placements.push({placement_id:app.id,sku,in_cab:id});
    modules.push({id,tier,idx,label:'장',s0:m.s_mm||50,s1:(m.s_mm||50)+cab.outer_mm.w,y0:0,fill_state:'none',app});
    rows[tier].push({id,s_mm:m.s_mm||50,fill:m.fill||false});
  }
  return {wall:{wall_id:'w1',length_mm:6000,start:[0,0],end:[6,0]},kitchen:{ceiling:{mm:2400,ok:true}},
    run:{run_id:body.run_id||'r',wall_id:'w1',rows},modules,scene_state:{placements},fridges:[],openings:[],fit:[],utilities:[],issues:[],notes:[],required:{items:[],missing:[]},
    usage:{base:{free:[[0,6000]],used_mm:modules.length*1000},wall:{free:[[0,6000]],used_mm:0}}};
}
function setup({selected=['F'],start={},previewPending=false,autoPending=false,applyPending=false,refitPending=false,runsPending=false,sitePending=false,legacy=false,assembly=false}={}){
  globalThis.document={getElementById:()=>null,dispatchEvent(){}};globalThis.window={};
  const mount=new Mount(),requests=[],previews=[],toasts=[],picked=[],change=deferred(),ready={},saved=[];
  let selectedNow=[...selected],changes=0,runs=[],currentScene={placements:[],tag:'committed'};
  if(start.run)runs=[start.run];
  const ctx={pid:'p',room,presets,kinds,finishes:{panel:[],top:[],handle:[],glass:[]},placed:()=>[],runs:()=>runs,doors:()=>[],
    planned:()=>({skus:['OLD'],people:'3인'}),category,nameOf:s=>s,wallPick(){},markKitchenArea(){},restore(){currentScene={placements:[],tag:'committed'};},toast:(...x)=>toasts.push(x),
    currentScene:()=>currentScene,picked:skus=>picked.push([...skus]),preview:ss=>{previews.push(ss);currentScene=ss;},candidates:()=>[{sku:'UNSELECTED',name:'내부 카탈로그 모델',rule:true}],
    planProducts:()=>['F','D','C','OLD'].map(s=>({sku:s,name:s,category:category(s)})),assembly:()=>assembly?{runs:[{run_id:'r',wall_id:'w1',slots:[{slot_id:'s',sku:'F',appliance:'fridge'}],cabinets:[]}]}:null,
    saved:r=>{saved.push(r);if(r.run?.run)runs=[r.run.run];},confirmed(){},
    api:async(path,opts)=>{
      const body=opts?.body?JSON.parse(opts.body):undefined;requests.push({path,body});
      if(path.endsWith('/zones'))return [zone];
      if(path.endsWith('/context'))return sitePending&&opts?.method==='PATCH'?(ready.site=deferred()).promise:{site_checks:{},wall_options:[{wall_id:'w1',length_mm:6000,ranges_mm:[[0,6000]]}]};
      if(path.endsWith('/recommendations'))return {planning_context:{},recommendations:[]};
      if(path.endsWith('/references'))return {references:[]};
      if(path.endsWith('/plans')){
        const apps={fridges:body.skus.filter(s=>category(s)==='refrigerator').map(sku=>({sku})),dishwasher:body.skus.includes('D')?{sku:'D'}:null,cooktop:body.skus.includes('C')?{sku:'C'}:null};
        return {scope:body.scope,candidates:body.skus.length?[{id:'good',layout_ko:'일자형',spec:{...body},apps,unplaced:[],notes:[],checks:[],replaces:[],walls:[]}]:[],partial:[],excluded:[],not_placed:[],walls_allowed:['w1'],items:[]};
      }
      if(path.endsWith('/candidates/preview'))return previewPending?(ready.preview=deferred()).promise:{ok:true,scene_state:{placements:[{sku:'F'}]}};
      if(path.endsWith('/candidates/apply'))return applyPending?(ready.apply=deferred()).promise:{ok:true,scene_state:{placements:[{sku:'F'}]}};
      if(path.endsWith('/refit/preview'))return refitPending?(ready.refit=deferred()).promise:{ok:true,scene_state:{placements:[]}};
      if(path.endsWith('/autofill/preview'))return autoPending?(ready.auto=deferred()).promise:{ok:false,plan:{issues:[{label:'테스트 미리보기'}]}};
      if(path.endsWith('/runs/preview'))return runsPending?(ready.runs=deferred()).promise:report(body);
      if(path.endsWith('/runs'))return {run:{run:report(body).run,modules:report(body).modules},scene_state:report(body).scene_state};
      throw Error('unexpected '+path);
    }};
  if(!legacy){ctx.selectedSkus=()=>[...selectedNow];ctx.changeAppliances=async()=>{changes++;const next=await change.promise;if(next)selectedNow=[...next];return next;};}
  const editor=openRunEditor(mount,ctx,start);
  return {mount,editor,ctx,requests,previews,toasts,picked,change,ready,saved,get changes(){return changes;},get scene(){return currentScene;}};
}
async function location(x,scope='wall'){
  await x.mount.fire(`[data-pf-scope="${scope}"]`);await tick();
  if(scope==='wall'){x.editor.pickWall('w1');await tick();}else{await x.mount.fire('[data-pf-zone="z"]');await tick();}
}

test('all wizard entry points use the confirmed duplicate SKU list and readonly summary',async()=>{
  const x=setup({selected:['F','F','D']});assert.deepEqual(x.editor.planningRequest().skus,['F','F','D']);
  await location(x);assert.match(x.mount.innerHTML,/data-pf-change-appliances/);assert.doesNotMatch(x.mount.innerHTML,/data-pf-add|data-pf-drop|id="pfQ"/);
  x.editor.cancel();
});
test('external cancellation preserves zone, settings and scroll without reopening the editor',async()=>{
  const x=setup();await location(x,'kitchen');await x.mount.fire('[data-pf-dining-seats]','change','5');
  const before=x.editor.planningRequest();x.mount.scrollTop=820;x.mount.querySelector('.pfl').scrollTop=1430;
  assert.equal(typeof x.editor.changeAppliances,'function');const pending=x.editor.changeAppliances();
  assert.equal(x.mount.hidden,true);x.change.resolve(null);await pending;
  assert.deepEqual(x.editor.planningRequest(),before);assert.equal(x.mount.scrollTop,820);assert.equal(x.mount.querySelector('.pfl').scrollTop,1430);
  assert.equal(x.changes,1);assert.equal(x.mount.hidden,false);x.editor.cancel();
});
test('confirmed external selection rejects late previews and keeps wall range/settings',async()=>{
  const x=setup({previewPending:true});await location(x);await x.mount.fire('[data-pf-range="0"]','change','200');await x.mount.fire('[data-pf-run]');
  const old=x.mount.fire('[data-pf-card="good"]');await tick();
  assert.equal(typeof x.editor.changeAppliances,'function');const changing=x.editor.changeAppliances();x.change.resolve(['F','F','D']);await changing;
  x.ready.preview.resolve({ok:true,scene_state:{placements:[{sku:'OLD'}]}});await old;
  assert.equal(x.previews.length,0);assert.deepEqual(x.editor.planningRequest().skus,['F','F','D']);assert.deepEqual(x.editor.planningRequest().wall_range_mm,[200,6000]);
  assert.doesNotMatch(x.mount.innerHTML,/data-pf-apply/);await x.mount.fire('[data-pf-run]');
  assert.deepEqual(x.requests.filter(r=>r.path.endsWith('/plans')&&r.body.skus.length).at(-1).body.skus,['F','F','D']);x.editor.cancel();
});
test('manual host properties contain no new SKU catalog and use the common external picker',async()=>{
  const x=setup({start:{wall_id:'w1',rows:{base:[{preset:'bay_fridge',app:{sku:'F'}}],wall:[]}}});await previewTick();
  assert.doesNotMatch(x.mount.innerHTML,/id="reApp"|UNSELECTED|data-swap/);assert.match(x.mount.innerHTML,/data-pf-change-appliances/);
  const pending=x.mount.fire('[data-pf-change-appliances]');x.change.resolve(null);await pending;assert.equal(x.changes,1);x.editor.cancel();
});
test('manual automatic fill sends every confirmed model explicitly',async()=>{
  const x=setup({selected:['F','F','D','C'],start:{wall_id:'w1'}});await previewTick();await x.mount.fire('#reAuto');
  const request=x.requests.find(r=>r.path.endsWith('/autofill/preview'));
  assert.deepEqual(request.body.apps,{fridges:[{sku:'F'},{sku:'F'}],dishwasher:{sku:'D'},cooktop:{sku:'C'}});x.editor.cancel();
});
test('unsupported duplicate appliance slots are not dropped to call default automatic fill',async()=>{
  const x=setup({selected:['F','D','D'],start:{wall_id:'w1'}});await previewTick();await x.mount.fire('#reAuto');
  assert.equal(x.requests.some(r=>r.path.endsWith('/autofill/preview')),false);assert.deepEqual(x.editor.planningRequest().skus,['F','D','D']);
  assert.match(x.toasts.flat().join(' '),/수량|2대|여러|배치안/);x.editor.cancel();
});
test('a late automatic preview cannot revive the old model after external confirmation',async()=>{
  const x=setup({autoPending:true,start:{wall_id:'w1'}});await previewTick();const old=x.mount.fire('#reAuto');await tick();
  assert.equal(typeof x.editor.changeAppliances,'function');const change=x.editor.changeAppliances();x.change.resolve(['D']);await change;
  x.ready.auto.resolve({ok:true,plan:{tall_side:'l',modules:[],finishes:{countertops:[],plinths:[]},issues:[]},apps:{fridges:[{sku:'F'}]},scene_state:{placements:[{sku:'F'}]}});await old;
  assert.equal(x.previews.length,1,'only the original valid runs preview was shown');assert.deepEqual(x.editor.planningRequest().skus,['D']);x.editor.cancel();
});
test('public tokens cannot be reused and confirmed changes do not save an old manual draft',async()=>{
  const x=setup({start:{wall_id:'w1',rows:{base:[{preset:'bay_fridge',app:{sku:'F'}}],wall:[]}}});await previewTick();
  assert.equal(typeof x.editor.beginApplianceChange,'function');const token=x.editor.beginApplianceChange();
  assert.ok(token);assert.equal(x.editor.finishApplianceChange(token,{confirmed:true,skus:['D']}),true);
  assert.equal(x.editor.finishApplianceChange(token,{confirmed:true,skus:['F']}),false);
  assert.equal(x.saved.length,0);assert.deepEqual(x.editor.planningRequest().skus,['D']);x.editor.cancel();
});
test('legacy test contexts retain existing model selection controls',async()=>{
  const x=setup({legacy:true,start:{wall_id:'w1',rows:{base:[{preset:'bay_fridge',app:{sku:'F'}}],wall:[]}}});await previewTick();
  assert.match(x.mount.innerHTML,/id="reApp"/);x.editor.cancel();
});
test('an in-flight apply cannot be cancelled by opening the external selector',async()=>{
  const x=setup({applyPending:true});await location(x);await x.mount.fire('[data-pf-run]');await x.mount.fire('[data-pf-card="good"]');
  const applying=x.mount.fire('[data-pf-apply="good"]');await tick();
  const change=x.editor.changeAppliances();if(x.changes)x.change.resolve(null);
  const changed=await change;x.ready.apply.resolve({ok:true,scene_state:{placements:[{sku:'F'}]}});await applying;
  assert.equal(changed,false);assert.equal(x.changes,0);assert.equal(x.mount.hidden,false);
  x.editor.cancel();
});
test('assembly model swap controls also go to the external selector',async()=>{
  const x=setup({assembly:true,start:{run:{run_id:'r',wall_id:'w1',rows:{base:[{id:'old',s_mm:50,fill:true}],wall:[]}}}});await previewTick();
  assert.doesNotMatch(x.mount.innerHTML,/data-swap|UNSELECTED/);assert.match(x.mount.innerHTML,/data-pf-change-appliances/);x.editor.cancel();
});
test('an old refit response cannot restore the previous selection',async()=>{
  const x=setup({assembly:true,refitPending:true,start:{run:{run_id:'r',wall_id:'w1',rows:{base:[{id:'old',s_mm:50,fill:true}],wall:[]}}}});await previewTick();
  const before=x.previews.length,old=x.mount.fire('#reRefit');await tick();
  const changing=x.editor.changeAppliances();x.change.resolve(['D']);await changing;
  x.ready.refit.resolve({ok:true,scene_state:{placements:[{sku:'OLD'}]}});await old;
  assert.equal(x.previews.length,before);assert.deepEqual(x.editor.planningRequest().skus,['D']);x.editor.cancel();
});
test('manual flow entry buttons seed the current confirmed selection',async()=>{
  for(const start of [{rows:{base:[],wall:[]}},{wall_id:'w1'}]){
    const x=setup({selected:['F','F'],start});if(start.wall_id)await previewTick();
    await x.mount.fire(start.wall_id?'#rePlans':'#reToPlans');assert.deepEqual(x.editor.planningRequest().skus,['F','F']);x.editor.cancel();
  }
});
test('site saving blocks external selection and closing an open picker does not reopen the editor',async()=>{
  const x=setup({sitePending:true});await location(x);await x.mount.fire('[data-pf-site="hood_support"]','change','ok');
  const save=x.mount.fire('[data-pf-site-save]');await tick();assert.equal(await x.editor.changeAppliances(),false);assert.equal(x.changes,0);
  x.ready.site.resolve({site_checks:{hood_support:{state:'ok',origin:'reported'}}});await save;
  const change=x.editor.changeAppliances();x.editor.cancel();x.change.resolve(['F','F']);await change;
  assert.equal(x.mount.hidden,true);assert.equal(x.mount.innerHTML,'');
});
test('late manual preview is invalidated when the confirmed models change',async()=>{
  const x=setup({runsPending:true,start:{wall_id:'w1',rows:{base:[{preset:'bay_fridge',app:{sku:'F'}}],wall:[]}}});await previewTick();
  const body=x.requests.find(r=>r.path.endsWith('/runs/preview')).body;
  const change=x.editor.changeAppliances();x.change.resolve(['D']);await change;
  x.ready.runs.resolve(report(body));await tick();assert.equal(x.previews.length,0);assert.deepEqual(x.editor.planningRequest().skus,['D']);x.editor.cancel();
});
test('manual draft and history survive cancellation and do not trap confirmed changes behind a forbidden save',async()=>{
  const x=setup({start:{run:{run_id:'r',wall_id:'w1',rows:{base:[{id:'old',s_mm:50,fill:true}],wall:[]}}}});await previewTick();
  x.editor.select('old');await x.mount.fire('#reW','change','900');await previewTick();const history=x.editor.hist();
  const cancel=x.editor.beginApplianceChange();assert.equal(x.editor.finishApplianceChange(cancel),true);await previewTick();
  assert.deepEqual(x.editor.hist(),history);assert.equal(x.requests.filter(r=>r.path.endsWith('/runs/preview')).at(-1).body.rows.base[0].outer_mm.w,900);
  const change=x.editor.changeAppliances();x.change.resolve(['D']);await change;
  await x.mount.fire('[data-pf-manual]');await x.mount.fire('#rePlans');
  assert.deepEqual(x.editor.planningRequest().skus,['D']);assert.equal(x.saved.length,0);x.editor.cancel();
});
test('automatic host assignment consumes only the confirmed duplicate quantity',async()=>{
  const x=setup({selected:['F','F'],start:{run:{run_id:'r',wall_id:'w1',rows:{base:[{id:'old',s_mm:50,fill:true}],wall:[]}}}});await previewTick();
  await x.mount.fire('#reAddBtn');await x.mount.fire('[data-add="bay_fridge"]');await previewTick();
  assert.deepEqual(x.requests.filter(r=>r.path.endsWith('/runs/preview')).at(-1).body.rows.base.at(-1).app,{sku:'F'});
  await x.mount.fire('#rePlace');await previewTick();await x.mount.fire('#reAddBtn');await x.mount.fire('[data-add="bay_fridge"]');await previewTick();
  assert.equal(x.requests.filter(r=>r.path.endsWith('/runs/preview')).at(-1).body.rows.base.at(-1).app,undefined);x.editor.cancel();
});
test('wall picking is suspended while the external selector owns the interaction',async()=>{
  const x=setup();await location(x);const before=x.editor.planningRequest();
  const token=x.editor.beginApplianceChange();x.editor.pickWall('w2');
  x.editor.finishApplianceChange(token);assert.deepEqual(x.editor.planningRequest(),before);x.editor.cancel();
});
test('a selected freestanding TV keeps its explicit host seed without an internal candidate list',async()=>{
  const x=setup({selected:['TV'],start:{room:'living',wall_id:'w1',rows:{base:[{preset:'tvwall',app:{sku:'TV'}}],wall:[]}}});await previewTick();
  assert.deepEqual(x.requests.filter(r=>r.path.endsWith('/runs/preview')).at(-1).body.rows.base[0].app,{sku:'TV'});
  assert.doesNotMatch(x.mount.innerHTML,/id="reApp"|UNSELECTED/);assert.match(x.mount.innerHTML,/>TV</);x.editor.cancel();
});
test('even an empty manual wall shows the confirmed model quantities and external change action',async()=>{
  const x=setup({selected:['F','F'],start:{wall_id:'w1'}});await previewTick();
  assert.match(x.mount.innerHTML,/data-pf-change-appliances/);assert.match(x.mount.innerHTML,/F/);assert.match(x.mount.innerHTML,/2대/);x.editor.cancel();
});
test('cancelling external selection restores completed candidates, preview and the exact scene',async()=>{
  const x=setup();await location(x);await x.mount.fire('[data-pf-run]');await x.mount.fire('[data-pf-card="good"]');
  const before=structuredClone(x.scene),plans=x.requests.filter(r=>r.path.endsWith('/plans')).length;
  const changing=x.editor.changeAppliances();assert.notDeepEqual(x.scene,before);
  x.change.resolve(null);await changing;
  assert.match(x.mount.innerHTML,/data-pf-card="good"/);assert.match(x.mount.innerHTML,/data-pf-apply="good"/);
  assert.deepEqual(x.scene,before);assert.equal(x.requests.filter(r=>r.path.endsWith('/plans')).length,plans);x.editor.cancel();
});
test('cancellation keeps finished candidate results but never accepts the previous pending preview',async()=>{
  const x=setup({previewPending:true});await location(x);await x.mount.fire('[data-pf-run]');
  const old=x.mount.fire('[data-pf-card="good"]');await tick();
  const change=x.editor.changeAppliances();x.change.resolve(null);await change;
  assert.match(x.mount.innerHTML,/data-pf-card="good"/);assert.doesNotMatch(x.mount.innerHTML,/data-pf-apply/);
  x.ready.preview.resolve({ok:true,scene_state:{placements:[{sku:'OLD'}]}});await old;
  assert.equal(x.previews.length,0);assert.doesNotMatch(x.mount.innerHTML,/data-pf-apply/);x.editor.cancel();
});
test('a completed manual preview is restored on cancellation without a redundant request',async()=>{
  const x=setup({start:{wall_id:'w1',rows:{base:[{preset:'bay_fridge',app:{sku:'F'}}],wall:[]}}});await previewTick();
  const before=structuredClone(x.scene),count=x.requests.filter(r=>r.path.endsWith('/runs/preview')).length;
  const change=x.editor.changeAppliances();x.change.resolve(null);await change;
  assert.deepEqual(x.scene,before);assert.equal(x.mount.querySelector('#rePlace').disabled,false);
  await previewTick();assert.equal(x.requests.filter(r=>r.path.endsWith('/runs/preview')).length,count);x.editor.cancel();
});
test('edited pending manual geometry stays unsavable until a new generation revalidates it',async()=>{
  const x=setup({start:{wall_id:'w1',rows:{base:[{preset:'bay_fridge',app:{sku:'F'}}],wall:[]}}});await previewTick();
  const original=x.ctx.api,pending=[];
  x.ctx.api=(path,opts)=>{if(path.endsWith('/runs/preview')){const req={body:JSON.parse(opts.body),...deferred()};pending.push(req);return req.promise;}return original(path,opts);};
  await x.mount.fire('#reW','change','950');await previewTick();
  const change=x.editor.changeAppliances();x.change.resolve(null);await change;
  assert.equal(x.mount.querySelector('#rePlace').disabled,true);
  pending[0].resolve(report(pending[0].body));await tick();assert.equal(x.mount.querySelector('#rePlace').disabled,true);
  await previewTick();assert.equal(pending.length,2);pending[1].resolve(report(pending[1].body));await tick();
  assert.equal(x.mount.querySelector('#rePlace').disabled,false);assert.equal(x.scene.placements.find(p=>p.cab).cab.outer_mm.w,950);x.editor.cancel();
});
test('restored candidate status rejects model callbacks from before cancellation',async()=>{
  const x=setup(),models=[];x.ctx.modelShown=()=>{const m=deferred();models.push(m);return m.promise;};
  await location(x);await x.mount.fire('[data-pf-run]');await x.mount.fire('[data-pf-card="good"]');
  const change=x.editor.changeAppliances();x.change.resolve(null);await change;
  assert.equal(models.length,2);models[0].resolve('fail');await tick();
  assert.doesNotMatch(x.mount.innerHTML,/st-box/);assert.match(x.mount.innerHTML,/st-loading/);
  models[1].resolve('ok');await tick();assert.match(x.mount.innerHTML,/st-shown/);x.editor.cancel();
});
test('cancellation restores scroll after the hidden parent panel becomes visible at the next frame',async()=>{
  const previous=globalThis.requestAnimationFrame,frames=[];globalThis.requestAnimationFrame=fn=>{frames.push(fn);};
  const x=setup();
  try{
    await location(x);x.mount.querySelector('.pfl').scrollTop=1855;
    const change=x.editor.changeAppliances();x.mount.layoutVisible=false;x.change.resolve(null);await change;
    assert.equal(x.mount.querySelector('.pfl').scrollTop,0);x.mount.layoutVisible=true;
    frames.splice(0).forEach(fn=>fn());assert.equal(x.mount.querySelector('.pfl').scrollTop,1855);
  }finally{x.editor.cancel();if(previous)globalThis.requestAnimationFrame=previous;else delete globalThis.requestAnimationFrame;}
});

test('빌트인 설계 판의 넣을 가전 고르기는 고르는 칸이 아니라 사진 목록이다', async () => {
  const src = (await import('node:fs')).readFileSync(new URL('../../apps/web/js/wallrun.js', import.meta.url), 'utf8');
  assert.doesNotMatch(src, /<select id="reApp"/);
  assert.doesNotMatch(src, /<select data-swap=/);
  assert.match(src, /appListHtml\(/);
});
