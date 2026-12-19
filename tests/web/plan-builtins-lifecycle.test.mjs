import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';
import {wirePaneTabs} from '../../apps/web/js/panetabs.js';
import {closetPanelHtml,nextDesign,sameLook,shareable,wireClosetPanel} from '../../apps/web/js/closetdesign.js';

globalThis.document = {getElementById:()=>null};
globalThis.window = globalThis;
const {planView} = await import('../../apps/web/js/plan.js');
const src=fs.readFileSync(new URL('../../apps/web/js/remodel.js',import.meta.url),'utf8').replace(/\r\n/g,'\n');
const builtin={object_id:'cl1',category:'storage',position:[3,1.1,1.5],yaw_rad:0,bbox_m:{w:1,h:2.2,d:.6},plan_builtin:{source_id:'one',label:'붙박이장',door_count:2,evidence:['도면 경계'],estimated_fields:['height_mm','depth_mm']}};
const wall=(id,start,end)=>({wall_id:id,start,end,thickness_m:.1,scanned:{length_m:Math.hypot(end[0]-start[0],end[1]-start[1]),height_m:2.4}});
const room={walls:[wall('w1',[0,0],[4,0]),wall('w2',[4,0],[4,3]),wall('w3',[4,3],[0,3]),wall('w4',[0,3],[0,0])],openings:[],objects:[builtin,{...builtin,object_id:'ordinary',position:[1,.5,1],plan_builtin:null}],labels:[{text:'붙박이장',at:[3,1.5]},{text:'침실',at:[2,2]}]};
function draw(hidden=[]){const svg={setAttribute(){},innerHTML:''};planView(svg,room,{hidden});return svg.innerHTML;}

test('deleted drawing builtin leaves no 2D hit target or label; ordinary storage keeps prior outline',()=>{
  const before=JSON.stringify(room),html=draw(['cl1','ordinary']);
  assert.doesNotMatch(html,/data-obj="cl1"|붙박이장/);
  assert.match(html,/data-obj="ordinary"/);
  assert.match(html,/침실/);
  assert.equal(JSON.stringify(room),before);
});

test('restored drawing builtin is selectable in 2D again',()=>{
  assert.match(draw(),/data-obj="cl1"/);
  assert.match(draw(),/붙박이장/);
});

function objectInspector(o=builtin,history=null,closets={}){
  const calls=[],buttons=new Map(),box={innerHTML:'',closest:()=>null,querySelectorAll:()=>[],querySelector(selector){if(!buttons.has(selector))buttons.set(selector,{addEventListener(){}});return buttons.get(selector);}};
  const line=src.split('\n').find(x=>x.includes('const objName = '));
  const env={OBJ:{storage:'수납장'},ROOMS:{},o,room:{objects:[o]},selObj:o.object_id,project:{scene_state:{hidden_objects:[],object_poses:{}}},box,
    esc:s=>String(s).replaceAll('&','&amp;').replaceAll('<','&lt;'),guard:f=>f,viewer:{cancelHold(){}},setHint(){},remember:s=>calls.push(s),put:async(...args)=>calls.push(args),refresh:async()=>{},rotate(){},ROT_STEP:Math.PI/4,pid:'p',utilityWarnHtml:()=>'',
    closets,closetTab:'set',cabInfo:{finishes:{}},studio:{classList:{add(){}}},closetPanelHtml,nextDesign,sameLook,shareable,wireClosetPanel};
  env.objName=vm.runInNewContext(`(()=>{${line}\nreturn objName;})()`,env);
  if(history) env.remember=history.remember;
  const start=src.indexOf('    const o = selObj && room.objects.find('),end=src.indexOf('    const mw = measuring?.wall',start);
  vm.runInNewContext(`(()=>{${src.slice(start,end)}})()`,env);
  return {env,box,buttons,calls};
}

test('drawing furniture inspector names the builtin and identifies estimated dimensions',()=>{
  const {box}=objectInspector();
  assert.match(box.innerHTML,/<h2[^>]*>붙박이장<\/h2>/);
  assert.match(box.innerHTML,/도면|추정|확인/);
  assert.doesNotMatch(box.innerHTML,/스캔된 가구/);
});

test('builtin inspector uses human-readable origin and position while ordinary scan keeps its id',()=>{
  const o={...builtin,object_id:'cl_private_shape_hash',plan_builtin:{...builtin.plan_builtin,estimated_fields:['position']}};
  const {box}=objectInspector(o);
  assert.match(box.innerHTML,/도면 윤곽 기준/);
  assert.match(box.innerHTML,/추정 치수 위치/);
  assert.doesNotMatch(box.innerHTML,/cl_private_shape_hash|추정 치수 position/);
  assert.match(objectInspector({...o,plan_builtin:null}).box.innerHTML,/cl_private_shape_hash/);
});

function undoHistory(mapping={cl1:'drawing-a:one'}){
  const calls=[],toasts=[],env={project:{scene_state:{placements:[],plan_builtin_objects:mapping}},pid:'p',
    document:{getElementById:()=>({})},runEd:null,put:async(...args)=>calls.push(args),guard:f=>f,
    viewer:{cancelHold(){}},selBad:null,selAsk:null,dropNudge(){},toast:s=>toasts.push(s),setHint(){},refresh:async()=>{}};
  const a=src.indexOf('  const UNDO_MAX ='),b=src.indexOf('  const undo = travel(',a);
  const history=vm.runInNewContext(`(()=>{${src.slice(a,b)};return {remember,applyStep,withSlot,travel,undoStack,redoStack,saveClosets,closetSaving:()=>closetSaving};})()`,env);
  return {...history,env,calls,toasts};
}

test('builtin undo and its inverse follow source through renumbering',async()=>{
  const h=undoHistory();
  h.remember({kind:'objShow',id:'cl1'});
  h.env.project.scene_state.plan_builtin_objects={fcl9:'drawing-a:one'};
  const inverse=await h.applyStep(h.undoStack.pop());
  assert.equal(h.calls[0][0],'/api/projects/p/objects/fcl9/hidden');
  assert.equal(h.calls[0][1].hidden,false);
  h.env.project.scene_state.plan_builtin_objects={fcl8:'drawing-a:one'};
  await h.applyStep(inverse);
  assert.equal(h.calls[1][0],'/api/projects/p/objects/fcl8/hidden');
  assert.equal(h.calls[1][1].hidden,true);
});

test('undo from another drawing with a reused id is consumed without changing furniture',async()=>{
  const h=undoHistory();
  h.remember({kind:'objHide',id:'cl1'});
  h.env.project.scene_state.plan_builtin_objects={cl1:'drawing-b:one'};
  await h.travel(h.undoStack,h.redoStack,'되돌렸어요')();
  assert.equal(h.calls.length,0);
  assert.equal(h.undoStack.length,0);
  assert.equal(h.redoStack.length,0);
  assert.match(h.toasts.at(-1),/도면|가구/);
  assert.notEqual(h.toasts.at(-1),'되돌렸어요');
});

test('builtin move/resize undo and redo follow the original drawing through renumbering',async()=>{
  const h=undoHistory(),original={center_xz:[1,2],size_m:{w:1.8,h:2.4,d:.6}},current={center_xz:[2,3],size_m:{w:2,h:2.4,d:.7}};
  h.env.objOf=()=>builtin;h.env.objNow=()=>current;
  h.remember({kind:'objPose',id:'cl1',pose:original});
  h.env.project.scene_state.plan_builtin_objects={fcl9:'drawing-a:one'};
  h.env.project.scene_state.object_poses={fcl9:current};
  const inverse=await h.applyStep(h.undoStack.pop());
  assert.equal(h.calls[0][0],'/api/projects/p/objects/fcl9/pose');
  assert.deepEqual(h.calls[0][1],original);
  h.env.project.scene_state.plan_builtin_objects={fcl8:'drawing-a:one'};
  await h.applyStep(inverse);
  assert.equal(h.calls[1][0],'/api/projects/p/objects/fcl8/pose');
  assert.deepEqual(h.calls[1][1],current);
});

test('builtin pose reset never changes a reused id from another drawing',async()=>{
  const h=undoHistory();h.env.objOf=()=>builtin;
  h.env.api=async(...args)=>h.calls.push(args);
  h.remember({kind:'objPose',id:'cl1',pose:null});
  h.env.project.scene_state.plan_builtin_objects={cl1:'drawing-b:one'};
  assert.equal(await h.applyStep(h.undoStack.pop()),null);
  assert.equal(h.calls.length,0);
  assert.match(h.toasts.at(-1),/도면|가구/);
});

test('group pose undo remaps builtins and preserves ordinary furniture and placement poses',async()=>{
  const h=undoHistory(),pose={center_xz:[1,2],yaw_rad:.5},poses={objects:{cl1:pose,ordinary:pose},placements:{p1:pose}};
  h.env.post=async(...args)=>{h.calls.push(args);return {before:args[1].poses};};
  h.remember({kind:'selPoses',poses});
  h.env.project.scene_state.plan_builtin_objects={fcl9:'drawing-a:one'};
  const inverse=await h.applyStep(h.undoStack.pop());
  assert.deepEqual(Object.keys(h.calls[0][1].poses.objects).sort(),['fcl9','ordinary']);
  assert.deepEqual(Object.keys(h.calls[0][1].poses.placements),['p1']);
  assert.deepEqual(Object.keys(poses.objects),['cl1','ordinary'],'recorded snapshot is not mutated');
  h.env.project.scene_state.plan_builtin_objects={fcl8:'drawing-a:one'};
  await h.applyStep(inverse);
  assert.deepEqual(Object.keys(h.calls[1][1].poses.objects).sort(),['fcl8','ordinary']);
});

test('group pose undo skips missing builtins without moving a different drawing',async()=>{
  const h=undoHistory(),pose={center_xz:[1,2]};
  h.env.post=async(...args)=>{h.calls.push(args);return {before:args[1].poses};};
  h.remember({kind:'selPoses',poses:{objects:{cl1:pose}}});
  h.env.project.scene_state.plan_builtin_objects={cl1:'drawing-b:one'};
  assert.equal(await h.applyStep(h.undoStack.pop()),null);
  assert.equal(h.calls.length,0,'an empty restoration must not call the selection API');
  assert.match(h.toasts.at(-1),/도면|가구/);
});

test('inspector and Delete capture builtin source for undo',async()=>{
  for(const trigger of ['inspector','delete']){
    const h=undoHistory();
    if(trigger==='inspector') await objectInspector(builtin,h).buttons.get('#hide').onclick();
    else {
      const a=src.indexOf('  const removeSelected = guard('),b=src.indexOf('\n  });',a)+6;
      const env={...h.env,remember:h.remember,selObj:'cl1',selPl:null};
      await vm.runInNewContext(`(()=>{${src.slice(a,b)};return removeSelected;})()`,env)();
      h.calls.length=0;
    }
    h.env.project.scene_state.plan_builtin_objects={fcl9:'drawing-a:one'};
    await h.applyStep(h.undoStack.pop());
    assert.equal(h.calls.at(-1)[0],'/api/projects/p/objects/fcl9/hidden',trigger);
  }
});

test('slot grouped hidden builtin undo also follows source, ordinary storage keeps its id',async()=>{
  const h=undoHistory();
  const step=h.withSlot({kind:'objShow',id:'ordinary'},{slot_changes:{added:[],hidden:['cl1'],resized:[],removed:[]}});
  h.env.project.scene_state.plan_builtin_objects={fcl9:'drawing-a:one'};
  await h.applyStep(step);
  assert.deepEqual(h.calls.map(c=>c[0]),['/api/projects/p/objects/ordinary/hidden','/api/projects/p/objects/fcl9/hidden']);
});

const look={door:'flat',open:'hinged',opens:['hinged'],handle:'push',handles:['push'],fits:{flat:['push'],slim:['push'],shaker:['push'],rib:['push'],mirror:['push'],glass:['push']},doors:2,doors_min:2,doors_max:3,
  front:{id:'w',label:'웜화이트 무광',hex:'#F3EFE7',kind:'matte'},metal:{id:'black',label:'블랙',hex:'#262626',kind:'metal'},custom:false};

test('a drawn closet opens the design panel and still hides through the same undo',async()=>{
  const h=undoHistory(),{box,buttons}=objectInspector(builtin,h,{cl1:look});
  assert.match(box.innerHTML,/cd-panel/);
  assert.match(box.innerHTML,/추정 치수 높이·깊이/);
  assert.doesNotMatch(box.innerHTML,/cl1/);
  await buttons.get('#hide').onclick();
  assert.equal(h.undoStack.at(-1).kind,'objShow');
});

test('closet design undo follows the source after renumbering and keeps quick picks',async()=>{
  const h=undoHistory(),shown=[];
  h.env.editSeq=0; h.env.closets={}; h.env.viewer.setClosets=c=>shown.push(c);
  h.env.put=async(url,body)=>{h.calls.push([url,body]);return {closets:{now:1}};};
  h.env.project.scene_state.object_designs={cl1:{door:'rib'}};
  h.remember(await h.saveClosets({cl1:{door:'shaker'}}));
  assert.deepEqual({...h.env.project.scene_state.object_designs},{cl1:{door:'shaker'}});
  assert.equal(shown.length,1);
  h.env.project.scene_state.plan_builtin_objects={fcl9:'drawing-a:one'};
  h.env.project.scene_state.object_designs={fcl9:{door:'shaker'}};
  const inverse=await h.applyStep(h.undoStack.pop());
  assert.equal(h.calls.at(-1)[0],'/api/projects/p/closets');
  assert.equal(JSON.stringify(h.calls.at(-1)[1]),'{"designs":{"fcl9":{"door":"rib"}}}');
  assert.equal(JSON.stringify(inverse.designs),'{"fcl9":{"door":"shaker"}}');
});

test('quick picks are sent one at a time, and a failed one leaves the later pick alone',async()=>{
  const h=undoHistory(),waits=[],ss=h.env.project.scene_state;
  h.env.editSeq=0; h.env.closets={}; h.env.viewer.setClosets=()=>{};
  h.env.put=(url,body)=>new Promise((yes,no)=>waits.push({body,yes:()=>yes({closets:{}}),no:()=>no(new Error('끊김'))}));
  const tick=()=>new Promise(r=>setTimeout(r));
  const a=h.saveClosets({cl1:{door:'shaker'}}),b=h.saveClosets({cl1:{door:'shaker',front:'walnut'}});
  assert.equal(ss.object_designs.cl1.front,'walnut'); // 답이 오기 전에도 다음 고르기의 바탕이 된다
  await tick();
  assert.equal(waits.length,1); assert.ok(h.closetSaving(),'저장하는 동안 읽은 옛 상태로 덮지 않는다');
  const seq=h.env.editSeq;
  waits[0].no(); await assert.rejects(a); await tick();
  assert.equal(ss.object_designs.cl1.front,'walnut');
  assert.equal(waits.length,2); waits[1].yes();
  assert.equal(JSON.stringify((await b).designs),'{"cl1":{"door":"shaker"}}');
  assert.ok(h.env.editSeq>seq); assert.ok(!h.closetSaving());
  const c=h.saveClosets({cl1:null}); await tick(); waits[2].no(); await assert.rejects(c);
  assert.equal(ss.object_designs.cl1.front,'walnut'); // 실패하면 그 장만 되돌린다
});

test('inspector hide enters the same undo history as Delete',async()=>{
  const {buttons,calls}=objectInspector();
  await buttons.get('#hide').onclick();
  assert.equal(calls[0]?.[0],'/api/projects/p/objects/cl1/hidden');
  assert.equal(calls[0]?.[1].hidden,true);
  assert.equal(calls[1]?.kind,'objShow');
  assert.equal(calls[1]?.id,'cl1');
});

test('drawing builtin selection makes its inspector available on desktop',()=>{
  const classes=new Map(),env={room:{objects:[builtin]},selObj:'cl1',selPl:null,project:{scene_state:{placements:[]}},laundryPanel:null,cabPicking:null,openingDoors:null,wallMove:null,measuring:null,cabPage:null,runEd:null,plOf:()=>null,showInside(){},
    studio:{classList:{remove(){},toggle:(k,v)=>classes.set(k,v)}},document:{getElementById:()=>({})},renderAct(){}};
  const a=src.indexOf('  const renderInspector = () => {'),b=src.indexOf('    if (wallMove && !x && !selObj)',a);
  vm.runInNewContext(`(()=>{${src.slice(a,b)}\n};renderInspector();})()`,env);
  assert.equal(classes.get('alt-sel'),true);
  assert.equal(classes.get('plan-builtin-sel'),true);
  env.selObj=null;
  vm.runInNewContext(`(()=>{${src.slice(a,b)}\n};renderInspector();})()`,env);
  assert.equal(classes.get('plan-builtin-sel'),false);
});

test('desktop alternatives-only hiding excludes the builtin inspector body',()=>{
  const css=fs.readFileSync(new URL('../../apps/web/studio.css',import.meta.url),'utf8');
  const rule=css.split('\n').find(line=>line.includes('#insp > :not(.insp-photo, .insp-name, .alt-box)'));
  assert.ok(rule,'the ordinary product alternatives-only rule remains');
  assert.match(rule,/:not\(\.plan-builtin-sel\)/);
  assert.match(rule,/display:\s*none/);
  const {box}=objectInspector();
  assert.match(box.innerHTML,/class="insp-meta"/);
  assert.match(box.innerHTML,/추정 치수 높이·깊이/);
});

test('2D builtin symbol follows evidenced doors while ordinary storage retains its width estimate',()=>{
  const symbolLines=o=>{
    const svg={setAttribute(){},innerHTML:''};
    planView(svg,{...room,objects:[o],labels:[]});
    return (svg.innerHTML.match(/<line class="ln"/g)||[]).length;
  };
  for(const doors of [1,4,18]){
    const o={...builtin,bbox_m:{...builtin.bbox_m,w:1.8},plan_builtin:{...builtin.plan_builtin,door_count:doors}};
    assert.equal(symbolLines(o),doors,`${doors} evidenced doors`);
    assert.equal(symbolLines({...o,plan_builtin:null}),3,'ordinary storage keeps width-based divisions');
  }
});

test('unresolved plan candidates are listed as checks, escaped, and cleared when no longer present',()=>{
  const els=new Map(['planBuiltinReviews','planBuiltinReviewBtn','extraBtn','extraBtn2'].map(id=>[id,{innerHTML:'',textContent:'',hidden:true}]));
  const env={room:{plan_builtin_reviews:[{source_id:'private-shape',label:'붙박이장',message:'외곽 <확인> 필요'}]},document:{getElementById:id=>els.get(id)},esc:s=>String(s).replaceAll('<','&lt;').replaceAll('>','&gt;')};
  const a=src.indexOf('  const renderPlanBuiltinReviews = () => {');assert.ok(a>=0,'actual review renderer exists');
  const b=src.indexOf('\n  };',a)+5;
  const render=vm.runInNewContext(`(()=>{${src.slice(a,b)};return renderPlanBuiltinReviews;})()`,env);
  render();assert.equal(els.get('planBuiltinReviews').hidden,false);
  assert.match(els.get('planBuiltinReviews').innerHTML,/외곽 &lt;확인&gt; 필요/);
  assert.doesNotMatch(els.get('planBuiltinReviews').innerHTML,/private-shape/);
  assert.match(els.get('extraBtn').textContent,/확인 1/);
  assert.equal(els.get('planBuiltinReviewBtn').hidden,false);
  assert.equal(els.get('planBuiltinReviewBtn').textContent,'붙박이장 확인 1');
  env.room.plan_builtin_reviews=[];render();assert.equal(els.get('planBuiltinReviews').hidden,true);
  assert.equal(els.get('extraBtn').textContent,'도면·실측');
  assert.equal(els.get('planBuiltinReviewBtn').hidden,true);
});

test('review-only toolbar button opens the existing panel and Escape restores its focus',()=>{
  const toolbar=src.slice(src.indexOf('<div class="toolbar">'),src.indexOf('<div class="live-bar"'));
  assert.match(toolbar,/<div class="tool-main">\s*<button[^>]*id="planBuiltinReviewBtn"[^>]*hidden/);
  const tag=toolbar.match(/<button[^>]*id="planBuiltinReviewBtn"[^>]*>/)?.[0];
  assert.doesNotMatch(tag,/app-only/);
  const els=new Map(),focused=[],scrolled=[],listeners=new Map();
  for(const id of ['extraPop','extraBtn','extraBtn2','extraClose','planBuiltinReviewBtn','planBuiltinReviews']){
    els.set(id,{hidden:true,classList:{toggle(){}},attrs:{},setAttribute(k,v){this.attrs[k]=v;},
      addEventListener(k,f){listeners.set(`${id}:${k}`,f);},focus(){focused.push(id);},scrollIntoView(){scrolled.push(id);}});
  }
  const tabs=['plan','tape'].map(k=>({dataset:{paneTab:k},classList:{toggle(){}},setAttribute(){},click(){this.onclick();}}));
  const panes=['plan','tape'].map(k=>({dataset:{pane:k},hidden:k!=='tape'}));
  els.get('extraPop').querySelectorAll=s=>s==='[data-pane-tab]'?tabs:panes;
  els.get('extraPop').querySelector=s=>s==='[data-pane-tab="plan"]'?tabs[0]:null;
  const saved={extraTab:'tape'};
  const env={document:{getElementById:id=>els.get(id)},studio:{classList:{contains:()=>false}},showKeys(){},saved,wirePaneTabs};
  const a=src.indexOf('  const extraPop = document.getElementById("extraPop")'),b=src.indexOf('  // 전체 화면:',a);
  vm.runInNewContext(`(()=>{${src.slice(a,b)}})()`,env);
  assert.equal(typeof els.get('planBuiltinReviewBtn').onclick,'function');
  els.get('planBuiltinReviewBtn').onclick();
  assert.equal(saved.extraTab,'plan','review entry leaves the previous tape tab and exposes the review');
  assert.deepEqual(panes.map(p=>p.hidden),[false,true]);
  assert.equal(els.get('extraPop').hidden,false);
  assert.equal(els.get('planBuiltinReviewBtn').attrs['aria-expanded'],true);
  assert.equal(focused.at(-1),'extraClose');
  assert.equal(scrolled.at(-1),'planBuiltinReviews');
  listeners.get('extraPop:keydown')({key:'Escape',preventDefault(){},stopPropagation(){}});
  assert.equal(els.get('extraPop').hidden,true);
  assert.equal(els.get('planBuiltinReviewBtn').attrs['aria-expanded'],false);
  assert.equal(focused.at(-1),'planBuiltinReviewBtn');
  els.get('extraBtn2').onclick();
  listeners.get('extraPop:keydown')({key:'Escape',preventDefault(){},stopPropagation(){}});
  assert.equal(focused.at(-1),'extraBtn2','existing mobile opener keeps its own focus return');
});
