import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';
const source=fs.readFileSync(new URL('../../apps/web/js/remodel.js',import.meta.url),'utf8');
const armFor=(module,env)=>vm.runInNewContext('({'+source.split(`=${module}(`)[1].match(/arm:(?:fn|\(fn,o={}\))=>\{[^\n]+/)[0]+'})',env).arm;
for(const module of ['mountLighting','mountCurtains']){
  test(`${module}로 전환하면 카탈로그 미리보기·문 패널을 끝내고 설치면을 고른다`,()=>{
    const calls=[],env={cancelCatalog:()=>{calls.push('cancel');return true;},openingDoors:{close:()=>calls.push('closeDoor')},arm:()=>calls.push('arm'),viewer:{cancelHold(){},setWindowPick(){}},
      lighting:{select:()=>calls.push('light')},curtains:{select:()=>calls.push('curtain')},setHint(){},lightArm:null,curtainArm:null};
    const fn=()=>{};armFor(module,env)(fn);assert.equal(calls[0],'cancel');assert.ok(calls.includes('closeDoor'));assert.equal(env[module==='mountLighting'?'lightArm':'curtainArm'],fn);
  });
  test(`${module}는 확정 쓰기 중인 카탈로그를 가로채지 않는다`,()=>{
    let armed=false;const env={cancelCatalog:()=>false,openingDoors:{close(){}},arm:()=>{armed=true;},viewer:{cancelHold(){},setWindowPick(){}},lighting:{select(){}},curtains:{select(){}},setHint(){},lightArm:null,curtainArm:null};
    armFor(module,env)(()=>{});assert.equal(armed,false);assert.equal(env.lightArm,null);assert.equal(env.curtainArm,null);
  });
}
