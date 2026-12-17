import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';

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

function objectInspector(o=builtin){
  const calls=[],buttons=new Map(),box={innerHTML:'',querySelector(selector){if(!buttons.has(selector))buttons.set(selector,{addEventListener(){}});return buttons.get(selector);}};
  const line=src.split('\n').find(x=>x.includes('const objName = '));
  const env={OBJ:{storage:'수납장'},ROOMS:{},o,room:{objects:[o]},selObj:o.object_id,project:{scene_state:{hidden_objects:[],object_poses:{}}},box,
    esc:s=>String(s).replaceAll('&','&amp;').replaceAll('<','&lt;'),guard:f=>f,viewer:{cancelHold(){}},setHint(){},remember:s=>calls.push(s),put:async(...args)=>calls.push(args),refresh:async()=>{},rotate(){},ROT_STEP:Math.PI/4,pid:'p'};
  env.objName=vm.runInNewContext(`(()=>{${line}\nreturn objName;})()`,env);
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

test('inspector hide enters the same undo history as Delete',async()=>{
  const {buttons,calls}=objectInspector();
  await buttons.get('#hide').onclick();
  assert.equal(calls[0]?.[0],'/api/projects/p/objects/cl1/hidden');
  assert.equal(calls[0]?.[1].hidden,true);
  assert.equal(calls[1]?.kind,'objShow');
  assert.equal(calls[1]?.id,'cl1');
});
