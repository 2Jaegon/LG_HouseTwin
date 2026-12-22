import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import vm from 'node:vm';
import * as flow from '../../apps/web/js/planflow.js';

test('배치안이 없으면 실제 실패 이유를 반환하고 정상 후보가 있으면 실패로 표시하지 않는다', () => {
  const plans = {candidates:[], excluded:[{why:'냉장고 문 앞 통로 102.4 mm 부족'}],
    adjustments:[{blocking:['냉장고 문 앞 통로 102.4 mm 부족','선택 영역에 필요한 구성이 없어요']}],
    ai_error:'설치 조건을 충족하는 배치안을 찾지 못했어요'};
  const feedback = flow.planFailure({plans});
  assert.match(feedback.message,/배치안을.*찾지 못/);
  assert.deepEqual(feedback.reasons,[plans.ai_error,plans.excluded[0].why,'선택 영역에 필요한 구성이 없어요']);
  assert.equal(flow.planFailure({plans:{...plans,candidates:[{can_preview:true,assessment:{installation:{status:'check',checks:[]}}}]}}),null);
  assert.equal(flow.planFailure({plans:null}),null);
  assert.equal(flow.planFailure({plans:{...plans,appliance_choice:{keep:{}}}}),null);
  assert.deepEqual(flow.planFailure({error:"연결 오류"}).reasons,["연결 오류"]);
});

test('채팅은 배치 실패 이유와 조건 보기·재시도를 표시하고 실제 동작을 연결한다', () => {
  const summary={zone_id:'k',zone_name:'주방',zone_purpose:'kitchen',area_first:true,guided_kitchen:true};
  const buttons=new Map([['[data-chat-plan-details]',{}],['[data-chat-plan-retry]',{}]]);
  const panel={innerHTML:'',replaceChildren(){this.innerHTML='';},querySelector:s=>buttons.get(s)||null,querySelectorAll:()=>[]};
  let opened=0,retried=0;
  const env={runEd:{designSummary:()=>summary,designPlanState:()=> 'review',
    designPlanFailure:()=>({message:'배치안을 찾지 못했어요',reasons:['<img src=x onerror=alert(1)> 통로 부족']}),
    showDesignPlan:()=>opened++,retryDesignPlan:()=>retried++},waitingPhoto:null,botIn:{},zoneName:z=>z.name,needsSummary:()=>'',
    esc:s=>String(s).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;'),
    document:{getElementById:id=>id==='botLog'?{}:id==='hdRegionPrompt'?panel:null,querySelector:()=>null}};
  const source=readFileSync(new URL('../../apps/web/js/remodel.js',import.meta.url),'utf8');
  const sync=source.slice(source.indexOf('  function syncHauniPrompt(){'),source.indexOf('\n  const ask ='));
  vm.runInNewContext(sync+'\nsyncHauniPrompt()',env);
  assert.match(panel.innerHTML,/배치안을 찾지 못했어요/);
  assert.match(panel.innerHTML,/&lt;img/);
  assert.doesNotMatch(panel.innerHTML,/<img|첫 배치안을 만들었어요|미리보기 보기/);
  buttons.get('[data-chat-plan-details]').onclick();
  buttons.get('[data-chat-plan-retry]').onclick();
  assert.equal(opened,1);assert.equal(retried,1);
  env.runEd.designSummary=()=>({...summary,zone_id:"other"});
  buttons.get("[data-chat-plan-details]").onclick();
  buttons.get("[data-chat-plan-retry]").onclick();
  assert.equal(opened,1);assert.equal(retried,1);
});
