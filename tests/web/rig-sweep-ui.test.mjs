import test from 'node:test';
import assert from 'node:assert/strict';
import * as panel from '../../apps/web/js/doorpanel.js';

test('실제 모델 경로의 간섭 구간·인출을 설치 승인과 구분해 보여준다',()=>{
  assert.equal(typeof panel.rigSweepHtml,'function');
  const html=panel.rigSweepHtml({physical_unverified:true,path_verified:false,candidate_count:1,parts:[
    {id:'door_left',kind:'door',max:143,complete:true,mesh_count:9,preview_limit:{value:20,unit:'deg'},
      first_collision:{obstacle:'옆 장',mesh:'LeftGrip',interval:[20,23]}},
    {id:'drawer_veg_left',kind:'drawer',max:1,complete:true,preview_travel_mm:400,preview_limit_mm:200,
      preview_limit:{value:.5,unit:'fraction'},first_collision:{obstacle:'식탁',mesh:'Drawer',interval:[.5,.6]}}
  ]});
  for(const text of ['왼쪽 문','20','23','LeftGrip','옆 장','200','설치 확인 필요'])assert.ok(html.includes(text),text);
  assert.ok(!html.includes('설치 적합'));
});

test('모델 경로 검사가 끝나지 않았으면 걸림 없음으로 표시하지 않는다',()=>{
  assert.equal(typeof panel.rigSweepHtml,'function');
  const html=panel.rigSweepHtml({candidate_count:0,parts:[{id:'door_left',kind:'door',max:143,complete:false,preview_limit:{value:null,unit:'deg'}}]});
  assert.ok(html.includes('검사 미완료'));
  assert.ok(!html.includes('간섭 후보 없음'));
});

test('경로가 비어 보여도 실물 경로 확인 필요 상태를 유지한다',()=>{
  assert.equal(typeof panel.rigSweepHtml,'function');
  const html=panel.rigSweepHtml({candidate_count:0,physical_unverified:true,path_verified:false,
    parts:[{id:'door_right',kind:'door',max:144,complete:true,preview_limit:{value:144,unit:'deg'},first_collision:null}]});
  assert.ok(html.includes('간섭 후보 없음'));
  assert.ok(html.includes('설치 확인 필요'));
});
