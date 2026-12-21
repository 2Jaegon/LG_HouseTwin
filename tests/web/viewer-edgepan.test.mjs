import test from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import vm from 'node:vm';
import * as THREE from '../../apps/web/vendor/three/three.module.min.js';
import { createEdgePan, perspectiveWorldPerPixel } from '../../apps/web/js/edgepan.js';

// 실제 viewer 함수만 꺼낸다. WebGL을 흉내 내지 않고 실제 카메라/충돌 콜백/드래그 상태를 검사한다.
const source = await readFile(new URL('../../apps/web/js/viewer.js', import.meta.url), 'utf8');
function constant(name, env) {
  const start = source.indexOf(`  const ${name} =`); assert.ok(start >= 0, `${name} closure`);
  const end = source.indexOf('\n  };', start); assert.ok(end >= 0);
  return vm.runInNewContext(source.slice(start, end + 5) + `;${name}`, env);
}
function method(name, env) {
  const start = source.indexOf(`    ${name}(`); assert.ok(start >= 0, `${name} method`);
  const end = source.indexOf('\n    },', start); assert.ok(end >= 0);
  return vm.runInNewContext('({' + source.slice(start, end + 6) + '})', env)[name];
}
const rect = { left: 0, top: 0, right: 800, bottom: 600, width: 800, height: 600 };
const pointer = (x = 799, y = 300, patch = {}) => ({ clientX: x, clientY: y, pointerId: 1, buttons: 1, movementX: 0, movementY: 0, ...patch });
function heldGroup() {
  return { kind: 'placement', id: 'a', byDrag: true, dropping: false, xz: [0, 0], valid: [0, 0], start: [0, 0], grab: [0, 0], yaw: .25, group: true,
    nodes: [{ node: new THREE.Group(), baseY: 0, orig: new THREE.Vector3(), rot: .25 },
      { node: new THREE.Group(), baseY: .5, orig: new THREE.Vector3(1, .5, 2), rot: -.4, off: [1, 2] }] };
}
function setup() {
  const cam = new THREE.PerspectiveCamera(45, 4 / 3, .05, 200); cam.position.set(0, 8, 8); cam.lookAt(0, 0, 0); cam.updateMatrixWorld(true);
  const calls = [];
  const env = { THREE, createEdgePan, perspectiveWorldPerPixel, alive: true, walk: null, cam, ctl: { target: new THREE.Vector3(), enabled: false },
    edgePan: createEdgePan(), edgePointer: null, externalEdgeDrag: false, camGlide: null, held: null, dragging: null, down: null, grabbing: null,catalogDrag:null,catalogPreview:null,
    stretchDrag: null, insideDrag: null, edgeDrag: null, ringDrag: null, lightDrag: null, opDrag: null, wallDrag: null, markDrag: null, boxDrag: null, rotKey: false, wallHoverMode: false, model: null,
    GRAB_PX: 6, CLICK_PX: 6, SPIN_RAD_PER_PX: .012, SNAP_RAD: Math.PI / 4,
    renderer: { domElement: { style: {}, getBoundingClientRect: () => rect, clientHeight: 600 }, shadowMap: { needsUpdate: false } },
    handlers: { onHoldMove: (h, at) => calls.push({ type: 'held', at: [...at], edgePanning: !!h.edgePanning }),
      block: (h, from, to) => { calls.push({ type: 'block', edgePanning: !!h.edgePanning }); return to; },
      onHover: p => calls.push({ type: 'hover', at: [...p] }) },
    setCarve() {}, setRowLine() {}, surfaceHit: () => null, stretchAt: () => 0, ringAt: () => false, hoverHit: () => null, wake() {},
    topY: () => 0, rotY: (kind, yaw) => -yaw, calls, setDoors: (w) => w,
  };
  // 바닥 레이 교차 대신 움직인 카메라에 따른 같은 화면점의 바닥 좌표를 준다.
  env.floorPoint = e => [env.cam.position.x + e.clientX / 100, env.cam.position.z + e.clientY / 100];
  env.pointFor = e => env.floorPoint(e);
  env.planePoint=(e)=>env.floorPoint(e);
  for (const name of ['rememberEdgePointer', 'stopEdgePan', 'startEdgePan', 'blockHeld', 'placeHeld', 'onMove', 'edgePanTick']) env[name] = constant(name, env);
  env.api = { panCamera: method('panCamera', env), edgeDrag: method('edgeDrag', env) };
  return env;
}
test('새 모델 미리보기는 선택만으로 움직이지 않고 실제 드래그 중에는 고정 포인터와 함께 이동한다',()=>{
  const e=setup(),original={sku:'DEE6BGE',size_m:[.6,.8,.6],pose:{center_xz:[2,3],yaw_rad:Math.PI/2},base_m:0};
  e.catalogPreview=structuredClone(original);e.onMove(pointer());assert.deepEqual(e.catalogPreview.pose.center_xz,[2,3]);assert.equal(e.edgePan.active(),false);
  e.catalogDrag={pointerId:1,original:structuredClone(original),grab:[0,0],moved:false};e.down={x:780,y:300};
  e.handlers.previewBlock=(from,to)=>to;
  e.handlers.onPreviewMove=p=>{e.catalogPreview={...e.catalogPreview,pose:{center_xz:p.center_xz,yaw_rad:p.yaw_rad}};};
  e.onMove(pointer());assert.equal(e.edgePan.active(),true);const before=[...e.catalogPreview.pose.center_xz];
  for(let i=0;i<120;i++)e.edgePanTick(1/60);
  assert.ok(e.catalogPreview.pose.center_xz[0]>before[0]);assert.equal(e.catalogPreview.pose.yaw_rad,Math.PI/2);
  e.api.edgeDrag(false);const last=[...e.catalogPreview.pose.center_xz];e.edgePanTick(1/60);assert.deepEqual([...e.catalogPreview.pose.center_xz],last);
});

test('미리보기를 벽 가까이 끌면 붙는 자리의 방향(등이 벽)으로 돈다',()=>{
  const e=setup(),original={sku:'DEE6BGE',size_m:[.6,.8,.6],pose:{center_xz:[2,3],yaw_rad:0},base_m:0};
  e.catalogPreview=structuredClone(original);
  e.catalogDrag={pointerId:1,original:structuredClone(original),grab:[0,0],moved:false};e.down={x:400,y:200};
  let blockedYaw=null;
  e.handlers.previewSnap=(to)=>({xz:[to[0],.4],yaw:Math.PI/2});
  e.handlers.previewBlock=(from,to,yaw)=>{blockedYaw=yaw;return to;};
  e.handlers.onPreviewMove=p=>{e.catalogPreview={...e.catalogPreview,pose:{center_xz:p.center_xz,yaw_rad:p.yaw_rad}};};
  e.onMove(pointer(420,200));
  assert.equal(e.catalogPreview.pose.yaw_rad,Math.PI/2);assert.equal(e.catalogPreview.pose.center_xz[1],.4);assert.equal(blockedYaw,Math.PI/2);
});

test('실제 드래그가 없는 hover·선택·클릭해서 들기에서는 가장자리에서도 카메라가 고정된다', () => {
  const e = setup(), before = e.cam.position.clone(); e.onMove(pointer()); e.edgePanTick(.016); assert.deepEqual(e.cam.position.toArray(), before.toArray());
  e.held = { ...heldGroup(), byDrag: false }; e.onMove(pointer()); e.edgePanTick(.016); assert.deepEqual(e.cam.position.toArray(), before.toArray());
  e.dragging = { moved: false }; e.edgePanTick(.016); assert.deepEqual(e.cam.position.toArray(), before.toArray());
});

test('가구를 잡는 거리 임계값을 넘은 순간에만 byDrag와 자동 이동을 시작한다', () => {
  const e = setup(); e.down = { x: 790, y: 300 }; e.grabbing = { hit: { type: 'placement', id: 'a' }, p: [0, 0] };
  e.handlers.onGrab = () => { e.held = heldGroup(); e.held.byDrag = false; };
  e.onMove(pointer(793)); assert.equal(e.held, null); assert.equal(e.edgePan.active(), false);
  e.onMove(pointer(799)); assert.equal(e.held.byDrag, true); assert.equal(e.edgePan.active(), true);
});

test('기존 dragging 방식도 클릭 임계값 전에는 고정하고 넘으면 이동한다', () => {
  const e = setup(); e.down = { x: 790, y: 300 }; e.dragging = { id: 'a', start: [0, 0], orig: [0, 0], group: new THREE.Group(), moved: false };
  e.onMove(pointer(793)); assert.equal(e.edgePan.active(), false);
  e.onMove(pointer(799)); assert.equal(e.dragging.moved, true); assert.equal(e.edgePan.active(), true);
});

test('포인터를 고정해도 카메라와 가구가 2초 동안 함께 이동하고 그룹의 간격·회전을 유지한다', () => {
  const e = setup(); e.held = heldGroup(); e.startEdgePan(pointer()); e.edgePanTick(1 / 60);
  const cam0 = e.cam.position.clone(), target0 = e.ctl.target.clone(), quaternion = e.cam.quaternion.clone(), zoom = e.cam.zoom, fov = e.cam.fov;
  for (let i = 0; i < 120; i++) { e.edgePanTick(1 / 60); e.placeHeld(); }
  assert.ok(e.cam.position.x - cam0.x > 1); assert.equal(e.calls.filter(c => c.type === 'held').length, 120);
  assert.deepEqual(e.cam.position.clone().sub(cam0).toArray(), e.ctl.target.clone().sub(target0).toArray());
  assert.ok(e.cam.quaternion.equals(quaternion)); assert.equal(e.cam.zoom, zoom); assert.equal(e.cam.fov, fov);
  const [a, b] = e.held.nodes.map(n => n.node); assert.ok(Math.abs((b.position.x - a.position.x) - 1) < 1e-9); assert.ok(Math.abs((b.position.z - a.position.z) - 2) < 1e-9);
  assert.equal(b.rotation.y, -.4); assert.equal(e.held.yaw, .25); assert.equal(e.held.edgePanning, undefined);
});

test('자동 프레임은 현재 카메라 행렬을 갱신한 뒤 같은 포인터로 충돌 판정을 다시 호출한다', () => {
  const e = setup(); e.held = heldGroup(); e.handlers.block = (h, from, to) => {
    assert.equal(h.edgePanning, true); assert.equal(e.cam.matrixWorld.elements[12], e.cam.position.x);
    return [Math.min(.8, to[0]), to[1]];
  };
  e.startEdgePan(pointer()); e.edgePanTick(.016); e.edgePanTick(.016);
  assert.equal(e.held.xz[0], .8); assert.equal(e.calls.at(-1).edgePanning, true); assert.equal(e.held.edgePanning, undefined);
});

test('사용 가능한 3D 사각형과 도구·카드 제외 영역을 기준으로만 자동 이동한다', () => {
  const e = setup(); e.held = heldGroup(); e.handlers.editorViewport = full => {
    assert.equal(full, rect); return { usableRect: { left: 0, top: 80, right: 600, bottom: 600 }, exclusions: [{ left: 0, top: 80, right: 60, bottom: 200 }] };
  };
  e.startEdgePan(pointer(799)); e.edgePanTick(.016); const before = e.cam.position.clone(); e.edgePanTick(.016); assert.ok(e.cam.position.equals(before));
  e.onMove(pointer(20, 120)); e.edgePanTick(.016); assert.ok(e.cam.position.equals(before));
  e.onMove(pointer(599, 300)); e.edgePanTick(.016); assert.ok(e.cam.position.x > before.x);
});

test('포인터가 중앙으로 돌아오면 멈추고 pointerup·cancel·Esc·모드 종료는 활성 상태도 끈다', () => {
  const e = setup(); e.held = heldGroup(); e.startEdgePan(pointer()); e.edgePanTick(.016); e.edgePanTick(.016);
  e.onMove(pointer(400, 300)); const before = e.cam.position.clone(); e.edgePanTick(.016); assert.ok(e.cam.position.equals(before));
  e.stopEdgePan(); assert.equal(e.edgePan.active(), false); e.edgePanTick(.016); assert.ok(e.cam.position.equals(before));
  e.api.edgeDrag(true, pointer()); e.edgePanTick(.016); e.api.edgeDrag(false); assert.equal(e.externalEdgeDrag, false); assert.equal(e.edgePointer, null);
  e.edgePanTick(.016); assert.ok(e.cam.position.equals(before));
});

test('외부 새 가구 드래그도 명시적으로 시작한 동안에만 hover 위치를 갱신한다', () => {
  const e = setup(); assert.equal(e.api.edgeDrag(true, pointer()), true); e.edgePanTick(.016); e.edgePanTick(.016);
  assert.equal(e.externalEdgeDrag, true); assert.equal(e.calls.filter(c => c.type === 'hover').length, 1);
  e.api.edgeDrag(false); const n = e.calls.length; e.edgePanTick(.016); assert.equal(e.calls.length, n);
});

test('회전·치수 조절·걷기 모드와 내려놓는 상태에서는 자동 이동을 즉시 종료한다', () => {
  for (const [key, value] of [['rotKey', true], ['ringDrag', {}], ['stretchDrag', {}], ['insideDrag', {}], ['walk', {}], ['lightDrag', {}]]) {
    const e = setup(); e.held = heldGroup(); e.startEdgePan(pointer()); e[key] = value; e.edgePanTick(.016); assert.equal(e.edgePan.active(), false, key);
  }
  const e = setup(); e.held = { ...heldGroup(), dropping: true }; e.startEdgePan(pointer()); e.edgePanTick(.016); assert.equal(e.edgePan.active(), false);
});

test('다른 pointerId의 이동은 활성 드래그 포인터와 자동 계산 위치를 바꾸지 않는다', () => {
  const e = setup(); e.held = heldGroup(); e.startEdgePan(pointer()); e.edgePanTick(.016);
  e.onMove(pointer(1, 300, { pointerId: 2 })); e.edgePanTick(.016); assert.ok(e.cam.position.x > 0); assert.equal(e.edgePointer.pointerId, 1);
});

test('실제 프레임 루프·정지 이벤트·dispose에 자동 이동 처리가 연결되어 있다', () => {
  assert.match(source, /edgePanTick\(dt\)/); assert.match(source, /addEventListener\("pointercancel",/); assert.match(source, /addEventListener\("pointerup", stopEdgePointer/);
  assert.match(source, /removeEventListener\("pointercancel", stopEdgePointer/); assert.match(source, /removeEventListener\("keydown", stopEdgeKey/);
  const e = setup(); e.api.edgeDrag(true, pointer()); method('cancelHold', e)(); assert.equal(e.edgePan.active(), false);
  e.api.edgeDrag(true, pointer()); method('dropHold', e)(); assert.equal(e.edgePan.active(), false);
});

test('걷기 모드로 바꾸면 일반 프레임 루프가 쉬어도 외부 드래그 자동 이동을 종료한다', () => {
  const e = setup(); e.api.edgeDrag(true, pointer()); e.walk = {}; e.isBlocked = () => false;
  method('setWalk', e)({}); assert.equal(e.edgePan.active(), false); assert.equal(e.externalEdgeDrag, false);
});
