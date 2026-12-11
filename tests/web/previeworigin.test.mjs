import test from 'node:test';
import assert from 'node:assert/strict';
import * as THREE from '../../apps/web/vendor/three/three.module.min.js';

const origin = await import('../../apps/web/js/previeworigin.js').catch(error => {
  if (error.code !== 'ERR_MODULE_NOT_FOUND') throw error;
  return {};
});
function find(...args) {
  assert.equal(typeof origin.createVisibleFloorOrigin, 'function', '실제 보이는 바닥 위치 계산기가 있어야 한다');
  return origin.createVisibleFloorOrigin(THREE)(...args);
}
const material = () => new THREE.MeshBasicMaterial({side: THREE.DoubleSide});
function floor(w = 8, d = 8, x = 0, z = 0) {
  const mesh = new THREE.Mesh(new THREE.PlaneGeometry(w, d), material());
  mesh.rotation.x = -Math.PI / 2;
  mesh.position.set(x, 0, z);
  mesh.updateMatrixWorld(true);
  return mesh;
}
function top(rect = {left: 120, top: 60, width: 800, height: 600}) {
  const aspect = rect.width / rect.height;
  const camera = new THREE.OrthographicCamera(-4 * aspect, 4 * aspect, 4, -4, .1, 40);
  camera.position.set(0, 10, 0);
  camera.up.set(0, 0, -1);
  camera.lookAt(0, 0, 0);
  camera.updateMatrixWorld(true);
  return {camera, rect};
}
function box(w, d, x = 0, z = 0) {
  const mesh = new THREE.Mesh(new THREE.BoxGeometry(w, 1, d), material());
  mesh.position.set(x, 1, z);
  mesh.updateMatrixWorld(true);
  return mesh;
}
const near = (a, b, tolerance = 1e-4) => assert.ok(Math.abs(a - b) <= tolerance, `${a} ≈ ${b}`);

test('뷰포트의 실제 중앙 바닥을 반환하고 방 바깥 평균값을 만들지 않는다', () => {
  const {camera, rect} = top();
  const r = find(camera, rect, [floor()]);
  assert.ok(r);
  near(r.screen[0], 520); near(r.screen[1], 360);
  near(r.xz[0], 0); near(r.xz[1], 0); near(r.point[1], 0); near(r.distancePx, 0);
});

test('좁은 편집 영역·오프셋·카메라 회전·줌에도 해당 뷰 중앙을 사용한다', () => {
  for (const width of [320, 960]) {
    const rect = {left: 30, top: 190, width, height: 560};
    const camera = new THREE.PerspectiveCamera(50, width / rect.height, .1, 100);
    camera.position.set(6, 8, -7); camera.lookAt(1, 0, -1); camera.zoom = 1.6;
    camera.updateProjectionMatrix(); camera.updateMatrixWorld(true);
    const r = find(camera, rect, [floor(12, 12)]);
    assert.ok(r); near(r.xz[0], 1); near(r.xz[1], -1);
    near(r.screen[0], rect.left + width / 2); near(r.screen[1], rect.top + rect.height / 2);
  }
});

test('중앙이 집 밖이면 현재 화면 안 실제 바닥 중 화면상 가장 가까운 곳을 고른다', () => {
  const {camera, rect} = top();
  const r = find(camera, rect, [floor(1, 2, 3, 0)]);
  assert.ok(r); assert.ok(r.xz[0] >= 2.5 && r.xz[0] < 2.53);
  near(r.xz[1], 0, .03); near(r.distancePx, 2.5 * rect.height / 8, 2);
});

test('실제 구멍이 있는 비정형 바닥의 구멍으로 떨어뜨리지 않는다', () => {
  const {camera, rect} = top();
  const shape = new THREE.Shape();
  shape.moveTo(-4, -4); shape.lineTo(4, -4); shape.lineTo(4, 4); shape.lineTo(-4, 4); shape.closePath();
  const hole = new THREE.Path();
  hole.moveTo(-1, -1); hole.lineTo(-1, 1); hole.lineTo(1, 1); hole.lineTo(1, -1); hole.closePath();
  shape.holes.push(hole);
  const mesh = new THREE.Mesh(new THREE.ShapeGeometry(shape), material()); mesh.rotation.x = -Math.PI / 2;
  const r = find(camera, rect, [mesh]);
  assert.ok(r); assert.ok(Math.abs(r.xz[0]) >= .999 || Math.abs(r.xz[1]) >= .999);
  near(r.distancePx, rect.height / 8, 2);
});

test('불투명한 벽이 중앙 바닥을 가리면 그 벽 밖 보이는 바닥을 찾는다', () => {
  const {camera, rect} = top();
  const r = find(camera, rect, [floor()], [box(2, 2)]);
  assert.ok(r); assert.ok(Math.abs(r.xz[0]) >= .999 || Math.abs(r.xz[1]) >= .999);
  near(r.distancePx, rect.height / 8, 2);
});

test('화면의 바닥 전부가 벽에 가려졌으면 숨은 바닥 fallback 없이 null', () => {
  const {camera, rect} = top(), mesh = floor(); let casts = 0;
  const cast = mesh.raycast.bind(mesh); mesh.raycast = (...args) => { casts++; return cast(...args); };
  assert.equal(find(camera, rect, [mesh], [box(30, 30)]), null);
  assert.ok(casts < 10000, `raycast ${casts}회: 전수 픽셀 탐색은 금지`);
});

test('바닥이 없거나 화면 밖·카메라 뒤이면 null', () => {
  const {camera, rect} = top();
  assert.equal(find(camera, rect, []), null);
  assert.equal(find(camera, rect, [floor(1, 1, 30)]), null);
  camera.lookAt(0, 20, 0); camera.updateMatrixWorld(true);
  assert.equal(find(camera, rect, [floor()]), null);
});

test('숨긴 바닥과 숨긴 부모 아래 바닥은 설치 미리보기 근거로 쓰지 않는다', () => {
  const {camera, rect} = top(), mesh = floor();
  mesh.visible = false;
  assert.equal(find(camera, rect, [mesh]), null);
  mesh.visible = true;
  const parent = new THREE.Group(); parent.add(mesh); parent.visible = false;
  assert.equal(find(camera, rect, [mesh]), null);
});

test('가구는 벽 가림 목록에 넣지 않으므로 가구와 겹친 중앙의 판정도 보여줄 수 있다', () => {
  const {camera, rect} = top(), scene = new THREE.Group(), mesh = floor();
  scene.add(mesh, box(3, 3)); scene.updateMatrixWorld(true);
  const r = find(camera, rect, [mesh], []);
  assert.ok(r); near(r.distancePx, 0);
});

test('숨긴 벽·투명한 벽·명시 제외한 벽은 바닥을 가리지 않는다', () => {
  const {camera, rect} = top(), f = floor(), wall = box(30, 30);
  wall.visible = false; near(find(camera, rect, [f], [wall]).distancePx, 0);
  wall.visible = true; wall.material.transparent = true; wall.material.opacity = .2;
  near(find(camera, rect, [f], [wall]).distancePx, 0);
  wall.material.opacity = 1;
  near(find(camera, rect, [f], [wall], [wall]).distancePx, 0);
  assert.equal(find(camera, rect, [f], [], [f]), null);
});

test('같은 입력의 위치 선택은 결정적이고 입력 위치·재질은 바꾸지 않는다', () => {
  const {camera, rect} = top(), f = floor(2, 2, 3, 1), wall = box(1, 1, 3, 1);
  const before = [f.position.toArray(), f.quaternion.toArray(), f.material.opacity, wall.position.toArray()];
  const one = find(camera, rect, [f], [wall]);
  assert.ok(one); assert.deepEqual(find(camera, rect, [f], [wall]), one);
  assert.deepEqual([f.position.toArray(), f.quaternion.toArray(), f.material.opacity, wall.position.toArray()], before);
});

test('잘못된 편집영역 크기는 null', () => {
  const {camera, rect} = top();
  assert.equal(find(camera, {...rect, width: 0}, [floor()]), null);
  assert.equal(find(camera, {...rect, height: NaN}, [floor()]), null);
});

test('카메라 far 면 뒤와 near 면 앞 바닥은 렌더에 안 보이므로 null', () => {
  const {camera, rect} = top();
  camera.far = 5; camera.updateProjectionMatrix();
  assert.equal(find(camera, rect, [floor()]), null);
  camera.far = 40; camera.near = 11; camera.updateProjectionMatrix();
  assert.equal(find(camera, rect, [floor()]), null);
});

test('near 면 앞 벽과 바닥 뒤 벽은 보이는 바닥을 가리지 않는다', () => {
  const {camera, rect} = top(), f = floor();
  const nearWall = box(30, 30); nearWall.position.y = 9.9;
  camera.near = 1; camera.updateProjectionMatrix();
  near(find(camera, rect, [f], [nearWall]).distancePx, 0);
  const below = box(30, 30); below.position.y = -2;
  near(find(camera, rect, [f], [below]).distancePx, 0);
});

test('바닥의 실제 높이를 보존하고 바닥 메시가 아주 좁게 보여도 찾는다', () => {
  const {camera, rect} = top(), narrow = floor(.01, 1, 3.33, .2);
  narrow.position.y = .75;
  const r = find(camera, rect, [narrow]);
  assert.ok(r); near(r.point[1], .75); assert.ok(r.xz[0] >= 3.325 && r.xz[0] <= 3.335);
});

test('카메라 레이어에서 제외한 바닥과 벽은 검사하지 않는다', () => {
  const {camera, rect} = top(), f = floor(), wall = box(30, 30);
  wall.layers.set(2);
  near(find(camera, rect, [f], [wall]).distancePx, 0);
  f.layers.set(3);
  assert.equal(find(camera, rect, [f]), null);
});

test('오버레이를 뺀 화면 중앙을 고르되 실제 renderer 기준 NDC를 유지한다', () => {
  const rect = {left: 0, top: 0, width: 1000, height: 600}, {camera} = top(rect);
  const visibleRect = {left: 0, top: 0, width: 600, height: 600};
  const r = find(camera, rect, [floor(20, 20)], [], [], visibleRect);
  assert.ok(r); near(r.screen[0], 300); near(r.screen[1], 300); near(r.distancePx, 0);
  const projected = new THREE.Vector3(...r.point).project(camera);
  near(projected.x, -.4); near(projected.y, 0);
});

test('오버레이 밑에만 바닥이 남으면 숨은 영역을 고르지 않고 null', () => {
  const rect = {left: 0, top: 0, width: 1000, height: 600}, {camera} = top(rect);
  const visibleRect = {left: 0, top: 0, width: 600, height: 600};
  assert.equal(find(camera, rect, [floor(1, 1, 4, 0)], [], [], visibleRect), null);
});
test('화면 중앙 도구에 가려진 바닥은 선택하지 않는다',()=>{
  const {camera,rect}=top(),b={left:rect.left+rect.width/2-30,top:rect.top+rect.height/2-30,width:60,height:60};
  const r=find(camera,rect,[floor(20,20)],[],[b]);
  assert.ok(r);assert.ok(r.distancePx>=29.9);
  assert.equal(find(camera,rect,[floor(20,20)],[],[rect]),null);
});
