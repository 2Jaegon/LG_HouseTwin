import test from 'node:test';
import assert from 'node:assert/strict';
import { startEditorViewer, planViewer, planFallbackHtml } from '../../apps/web/js/viewerstart.js';

test('3D 초기화가 성공하면 원래 뷰어와 핸들러를 그대로 사용한다', () => {
  const element={},handlers={},real={setPlacements(){}};
  let calls=0;
  const actual=startEditorViewer((el,h)=>{calls++;assert.equal(el,element);assert.equal(h,handlers);return real;},element,handlers);
  assert.equal(actual,real);assert.equal(calls,1);
});
test('WebGL 시작 실패는 편집 화면 전체의 초기화를 중단하지 않는다', () => {
  const error=new Error('Error creating WebGL context.');
  let cleared=0,reported;
  const hud={textContent:''},canvas={remove(){cleared++;}};
  const element={children:[hud,canvas],replaceChildren(){this.children=[];},querySelectorAll(selector){assert.equal(selector,'canvas');return [canvas];}};
  const actual=startEditorViewer(()=>{throw error;},element,{}, {report:e=>reported=e});
  assert.equal(actual.planOnly,true);assert.equal(cleared,1);assert.equal(reported,error);
  assert(element.children.includes(hud),'집 로딩이 계속 사용하는 HUD는 보존해야 한다');
  assert.doesNotThrow(()=>actual.setPlacements(Object.freeze([{sku:'example',size_m:Object.freeze([.6,.85,.6])}])));
});
test('WebGL과 관계없는 프로그램 오류는 숨기지 않는다', () => {
  const error=new TypeError('unexpected missing field');
  assert.throws(()=>startEditorViewer(()=>{throw error;},{replaceChildren(){assert.fail();}}),e=>e===error);
});
test('평면 대체 모드는 3D 모델·이미지·문 동작을 만들었다고 보고하지 않는다', () => {
  const v=planViewer();
  assert.equal(v.planOnly,true);assert.equal(v.thumb(),null);assert.equal(v.snapshot(),null);
  assert.equal(v.cameraPose(),null);assert.equal(v.previewShot(),null);
  assert.equal(v.drawnBox('x'),null);assert.deepEqual(v.drawnBoxes(),[]);
  assert.equal(v.doorsOf('x'),null);assert.equal(v.setDoorsOpen('x',true),false);
  assert.equal(v.setDoorPart('x','door',100),false);assert.equal(v.setCamera({}),false);
  assert.equal(v.lightInfo('x'),null);assert.equal(v.walking(),false);
  assert.deepEqual(v.roomDoors(),[]);assert.equal(v.knockOn('x'),false);
});
test('대체 모드의 임시 참조 시점은 저장된3D 카메라를 복원하거나 덮지 않는다', () => {
  const v=planViewer(),saved=Object.freeze({pos:Object.freeze([8,9,10]),target:Object.freeze([1,0,2])});
  assert.equal(v.setCamera(saved),false);
  const first=v.camera();first.pos[0]=999;
  assert.notEqual(v.camera().pos[0],999);assert.deepEqual(saved.pos,[8,9,10]);
  assert.deepEqual(v.screenAxes(),{fwd:[0,-1],right:[1,0]});
});
test('기존 평면 편집기의 장면 갱신 호출을 안전하게 처리한다', () => {
  const v=planViewer();
  for(const method of ['setObjects','setFinishes','setPlacements','setAssembly','setCeilingLights','setHoodCandidates','setHomeMarks','selectCeilingLight','setSceneVisibility','markKitchenArea','markWall','markRoom','setOutlines','setOverlay','setNeed','setTape','setGhost','setRotateRing','setStretch','setWalk','setWalkers','setSun','setWifiHeat','setWifiPins','setWifiProbe','setRouter','setWallPick','holdVerdict','setDragVerdict','setDoorWarn','setTurn','reframe','lookAt','cancelHold','dispose']){
    assert.equal(typeof v[method],'function',method);assert.doesNotThrow(()=>v[method](null));
  }
});
test('3D 파일 준비 신호는 실패로 전달하고 네트워크 요청을 만들지 않는다', async () => {
  const signals=[];const v=planViewer({announce:(...args)=>signals.push(args)});
  assert.equal(await v.load('/api/projects/fixture/files/scene.glb'),false);
  assert.deepEqual(signals,[['/api/projects/fixture/files/scene.glb',false]]);
});
test('평면의 화면 방향을 기준으로 키보드 이동 방향을 계산한다', () => {
  let angle=0;const v=planViewer({viewTurn:()=>angle});
  assert.deepEqual(v.screenAxes(),{fwd:[0,-1],right:[1,0]});
  angle=90;const a=v.screenAxes();
  assert(Math.abs(a.fwd[0]+1)<1e-8&&Math.abs(a.fwd[1])<1e-8);
  assert(Math.abs(a.right[0])<1e-8&&Math.abs(a.right[1]+1)<1e-8);
});
test('대체 모드 안내에는 다시 시도와 주소 복사가 있고 내부 오류나 공유 토큰은 넣지 않는다', () => {
  const html=planFallbackHtml();
  assert.match(html,/평면도/);assert.match(html,/3D 다시 시도/);assert.match(html,/집 주소 복사/);
  assert.doesNotMatch(html,/VENDOR|DEVICE|stack|t=|p_\d/);
});
