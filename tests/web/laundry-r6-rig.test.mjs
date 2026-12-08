import test from 'node:test';
import assert from 'node:assert/strict';
import {createLaundryController} from '../../apps/web/js/rigs/laundry.js';
const RAD=Math.PI/180;
const near=(a,b)=>assert.ok(Math.abs(a-b)<1e-9);
const root=(names)=>{const nodes=Object.fromEntries(names.map(name=>[name,{rotation:{y:.1}}]));return {nodes,getObjectByName:name=>nodes[name]};};

test('R6 단품은 기존 숫자 API와 공통 문ID API를 모두 지원한다',()=>{
  const scene=root(['DoorHinge']),controller=createLaundryController(scene,{hinges:{DoorHinge:{max_deg:115}}});
  controller.setDoor('DoorHinge',80);near(scene.nodes.DoorHinge.rotation.y,.1-80*RAD);
  controller.setDoor(30);near(scene.nodes.DoorHinge.rotation.y,.1-30*RAD);
  assert.deepEqual(controller.snapshot(),{door_deg:30});
});

test('워시타워는 단일 제품의 세탁부·건조부 문을 독립 조작하고 각각 시각화 각도로 제한한다',()=>{
  const scene=root(['DoorHingeWasher','DoorHingeDryer']);
  const controller=createLaundryController(scene,{hinges:{DoorHingeWasher:{max_deg:115,official_max_deg:null},DoorHingeDryer:{max_deg:120,official_max_deg:null}}});
  controller.setDoor('DoorHingeWasher',200);
  near(scene.nodes.DoorHingeWasher.rotation.y,.1-115*RAD);near(scene.nodes.DoorHingeDryer.rotation.y,.1);
  controller.setDoor('DoorHingeDryer',80);near(scene.nodes.DoorHingeDryer.rotation.y,.1-80*RAD);
  controller.closeAll({animate:true});for(let i=0;i<100;i++)controller.update(.05);
  near(scene.nodes.DoorHingeWasher.rotation.y,.1);near(scene.nodes.DoorHingeDryer.rotation.y,.1);
  controller.openAll();controller.dispose();near(scene.nodes.DoorHingeWasher.rotation.y,.1);near(scene.nodes.DoorHingeDryer.rotation.y,.1);
});

test('누락된 두번째 문과 모르는 문ID는 정상 조작처럼 조용히 무시하지 않는다',()=>{
  assert.throws(()=>createLaundryController(root(['DoorHingeWasher']),{hinges:{DoorHingeWasher:{max_deg:115},DoorHingeDryer:{max_deg:120}}}),/DoorHingeDryer/);
  const controller=createLaundryController(root(['DoorHinge']),{hinges:{DoorHinge:{max_deg:115}}});
  assert.throws(()=>controller.setDoor('missing',30),/missing/);
});
