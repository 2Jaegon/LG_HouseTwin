import test from 'node:test';
import assert from 'node:assert/strict';
import * as area from '../../apps/web/js/areadesign.js';
import {newFlow,planRequest,samePlanRequest} from '../../apps/web/js/planflow.js';
test('주방 배치 미리보기와 적용은 동일 영역의 실제 선택 마감을 같은 spec으로 보낸다',()=>{
 assert.equal(typeof area.candidateDesignSpec,'function');
 const fs={areaFirst:true,scope:'kitchen',zone:{zone_id:'k'},selected_finishes:{wall:{id:'wall',tone:'#FFFFFF'}}},candidate={spec:{scope:'kitchen',zone_id:'k',conditions_revision:'R'}};
 const preview=area.candidateDesignSpec(fs,candidate),apply=area.candidateDesignSpec(fs,candidate);
 assert.deepEqual(preview,apply);assert.deepEqual(preview.area_finishes,fs.selected_finishes);assert.equal(candidate.spec.area_finishes,undefined);
 assert.equal(area.candidateDesignSpec({...fs,areaFirst:false},candidate).area_finishes,undefined);
});
test('마감 선택이 바뀌면 이전 주방 추천·미리보기 요청은 최신 요청으로 인정하지 않는다',()=>{
 const fs=Object.assign(newFlow({skus:['D']}),{areaFirst:true,scope:'kitchen',zone:{zone_id:'k',polygon_m:[[0,0],[4,0],[4,4],[0,4]]}});
 const req=planRequest(fs);fs.selected_finishes={wall:{id:'wall',tone:'#FFFFFF'}};assert.equal(samePlanRequest(fs,req),false);
});
test('오른쪽 다음 질문은 왼쪽의 가전·관심 항목·현재 질문을 따르며 가전을 다시 강요하지 않는다',()=>{
 assert.equal(typeof area.areaChatQuestion,'function');
 assert.equal(area.areaChatQuestion({}), '어느 공간을 꾸밀까요?');
 assert.doesNotMatch(area.areaChatQuestion({zone_id:'k',zone_purpose:'kitchen',skus:['D']}),/어떤 가전/);
 assert.match(area.areaChatQuestion({zone_id:'l',zone_purpose:'living',asked:'priority'}),/동선/);
 assert.match(area.areaChatQuestion({zone_id:'l',zone_purpose:'living',asked:'finish'}),/마감/);
 assert.doesNotMatch(area.areaChatQuestion({zone_id:'b',zone_purpose:'bedroom'}),/주방|가전/);
});
