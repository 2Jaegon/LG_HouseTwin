import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';
import {bodiesFrom,body,floorsFrom,tucks} from '../../apps/web/js/collide.js';
import {moveBlocked} from '../../apps/web/js/boxselect.js';
const src=fs.readFileSync(new URL('../../apps/web/js/remodel.js',import.meta.url),'utf8').replace(/\r\n/g,'\n');
function actual(name,env){
  const start=src.indexOf(`const ${name} = `),end=src.indexOf('\n  };',start);
  assert.ok(start>=0&&end>start);
  return vm.runInNewContext('('+src.slice(start+`const ${name} = `.length,end+4)+')',env);
}
test('미확정 카탈로그 모델을 사각 선택 드래그가 가로채지 않는다',()=>{
  const env={mode:'move',viewer:{held:()=>false},roomPicking:()=>false,catalogDraft:{state:()=>({pose:{}})}};
  for(const name of ['curtainArm','lightRealState','laundryRealState','wallMatPick','paintRoom','armed','armedRouter','armedStart','wallDraw','wallPicking','wallMove','measuring','furnPick','runEd','kitReal','lightArm'])env[name]=false;
  const fn=vm.runInNewContext('('+src.match(/const boxReady = (.*);/)[1]+')',env);
  assert.equal(fn(),false);
});
function modeEnv(cancel){
  const calls=[],env={calls,cancelCatalog:()=>{calls.push('cancel');return cancel;},boxSel:false,boxRun:{},boxRect:{hidden:false},mode:'move',wallMove:false,measuring:false,wallPicking:false,wallDraw:false,
    viewer:{cancelHold(){},cancelBoxSelection:()=>calls.push('stopBox')},ghost(){},document:{getElementById:()=>null},studio:{classList:{toggle(){}}},setHint(){},renderSelList(){}};
  return env;
}
test('확정 요청 중에는 다중 선택으로 전환하지 않는다',()=>{
  const env=modeEnv(false);actual('setBoxSel',env)(true);
  assert.equal(env.boxSel,false);assert.deepEqual(env.calls,['cancel']);
});
test('다중 선택 종료는 renderer의 진행 중인 사각 드래그도 끝낸다',()=>{
  const env=modeEnv(true);env.boxSel=true;actual('setBoxSel',env)(false);
  assert.equal(env.boxSel,false);assert.equal(env.boxRect.hidden,true);assert.ok(env.calls.includes('stopBox'));
});
test('카탈로그 모델 회전은 기존 다중 선택을 회전시키지 않는다',()=>{
  const calls=[],env={viewer:{held:()=>false},catalogDraft:{state:()=>({pose:{}})},selTemp:()=>true,turnSel:()=>calls.push('group'),rotateCatalog:()=>calls.push('draft'),nudgeSelected:()=>calls.push('old')};
  actual('rotate',env)(45);assert.deepEqual(calls,['draft']);
});
const placed=(id,x,z,w=.1,d=.1)=>({placement_id:id,sku:'decor:basecab',center_xz:[x,z],size_m:[w,.5,d],yaw_rad:Math.PI/2,base_m:0});
function collisionEnv(){
  const placements=[placed('moving',0,0),placed('cross',1.6,.4),placed('end',0,1.9)],byId=new Map(placements.map(p=>[p.placement_id,p]));
  return {project:{scene_state:{placements}},room:{floor:[[-2,-2],[5,-2],[5,5],[-2,5]],walls:[],objects:[],openings:[]},selTemp:()=>({ids:['moving'],objects:[]}),selBodies:()=>[body(placements[0])],selMembers:()=>['moving'],decorList:[],bodiesFrom,floorsFrom,tucks,moveBlocked,plOf:id=>byId.get(id),selObjOf:()=>null,selLabel:id=>id};
}
test('그룹 가장자리 이동은 원점에서 보이지 않는 현재 이동 구간의 장애물도 검사한다',()=>{
  const env=collisionEnv(),check=actual('selMoveCheck',env);
  assert.equal(check([.13,1.86]).length,0,'원점에서 후보까지는 비어 있다');
  assert.ok(check([.13,1.86],[2,0]).length,'현재 위치에서 후보로 가는 길은 장애물을 지난다');
});
test('그룹 자동 프레임은 막힌 곳으로 진행하지 않고 일반 그룹 미리보기는 유지한다',()=>{
  const calls=[],env={selTemp:()=>true,selMoveCheck:(d,from)=>{calls.push({d,from});return [{id:'moving'}];},syncOutlines(){},renderSelList(){},selBad:null};
  const start=src.indexOf('block: (h, from, to, yaw, want) => {'),end=src.indexOf('\n    canPose:',start);
  const fn=vm.runInNewContext('({'+src.slice(start,end)+'}).block',env),h={group:true,start:[0,0],edgePanning:true};
  assert.deepEqual([...fn(h,[2,0],[.13,1.86])],[2,0]);
  h.edgePanning=false;assert.deepEqual([...fn(h,[2,0],[.13,1.86])],[.13,1.86]);
});
