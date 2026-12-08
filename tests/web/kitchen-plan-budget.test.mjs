import test from 'node:test';
import assert from 'node:assert/strict';
import {requestPlans} from '../../apps/web/js/planclient.js';
import {newFlow,setScope,setZone,plansHtml} from '../../apps/web/js/planflow.js';

const whole={scope:'kitchen',zone_id:'z',skus:['F'],island_shapes:['rectangle','waterfall']};
const flush=async()=>{for(let i=0;i<12;i++)await Promise.resolve();};

test('여러 형태의 전체 주방 탐색은 15초 뒤에도 실제 서버 결과를 기다린다',async t=>{
  t.mock.timers.enable({apis:['setTimeout']});let done=false;
  const pending=requestPlans(()=>new Promise(resolve=>setTimeout(()=>resolve({candidates:[],partial:[],tried:128}),30000)),'p',whole).then(r=>{done=true;return r;});
  t.mock.timers.tick(15001);await flush();assert.equal(done,false);
  t.mock.timers.tick(14999);const r=await pending;assert.equal(r.source,'plans');assert.equal(r.tried,128);
});

test('전체 주방 다중 형태도 120초가 넘으면 취소하고 생성되지 않은 조정안으로 남긴다',async t=>{
  t.mock.timers.enable({apis:['setTimeout']});let signal;
  const pending=requestPlans((_,opts)=>{signal=opts.signal;return new Promise(()=>{});},'p',whole);
  t.mock.timers.tick(119999);await flush();assert.equal(signal.aborted,false);
  t.mock.timers.tick(1);const r=await pending;assert.equal(signal.aborted,true);assert.equal(r.source,'review');assert.deepEqual(r.candidates,[]);
});

test('벽 구간·단일 형태의 연결 대기 기본값은 15초를 유지한다',async t=>{
  t.mock.timers.enable({apis:['setTimeout']});let signal;
  const pending=requestPlans((_,opts)=>{signal=opts.signal;return new Promise(()=>{});},'p',{scope:'wall',wall_id:'w',wall_range_mm:[0,4000],skus:['F']});
  t.mock.timers.tick(14999);await flush();assert.equal(signal.aborted,false);
  t.mock.timers.tick(1);const r=await pending;assert.equal(signal.aborted,true);assert.equal(r.source,'review');
});

test('호출자가 지정한 짧은 연결 예산을 전체 주방 기본값으로 덮어쓰지 않는다',async t=>{
  t.mock.timers.enable({apis:['setTimeout']});let signal;
  const pending=requestPlans((_,opts)=>{signal=opts.signal;return new Promise(()=>{});},'p',whole,{timeoutMs:8});
  t.mock.timers.tick(8);const r=await pending;assert.equal(signal.aborted,true);assert.equal(r.source,'review');
});

test('전체 주방 연결 실패 검토안은 생성한 한 면 초안으로 표시하지 않는다',async()=>{
  const fs=newFlow({skus:['F']});setScope(fs,'kitchen');setZone(fs,{zone_id:'z',polygon_m:[[0,0],[4,0],[4,3],[0,3]]});
  fs.plans=await requestPlans(async()=>{throw Error('연결 실패');},'p',whole);
  const html=plansHtml(fs,{nameOf:s=>s,wallNo:()=>1});assert.match(html,/주방 전체 검토 미완료/);assert.match(html,/연결 확인/);assert.doesNotMatch(html,/한 면 초안|벽 한 면에만 놓은 초안/);
});
