// 세탁기·건조기 문 (apps/web/js/rigs/laundry.js). 실행: node --test tests/web/
// 전달본 laundry-controls.js applyLaundryPose와 같은 규칙: 왼쪽 경첩 DoorHinge가 Y축으로 -각도만큼 돈다 (앞에서 보면 문이 오른쪽에서 앞으로 열린다)
import test from "node:test";
import assert from "node:assert/strict";
import { createLaundryController } from "../../apps/web/js/rigs/laundry.js";

const RAD = Math.PI / 180;
const fakeRoot = () => {
  const door = { name: "DoorHinge", rotation: { x: 0, y: 0, z: 0 } };
  return { door, getObjectByName: (n) => (n === "DoorHinge" ? door : null) };
};
const spec = { sku: "FX25GAR.AKOR2", hinges: { DoorHinge: { min_deg: 0, max_deg: 115 } }, axis: "-Y" };
const near = (a, b) => Math.abs(a - b) < 1e-9;

test("문 각도만큼 Y축으로 반대로 돈다", () => {
  const r = fakeRoot(), c = createLaundryController(r, spec);
  assert.equal(c.setDoor(60), 60);
  assert.ok(near(r.door.rotation.y, -60 * RAD));
});

test("전달본 각도(115°)를 넘기거나 음수면 잘라 낸다", () => {
  const r = fakeRoot(), c = createLaundryController(r, spec);
  assert.equal(c.setDoor(170), 115);
  assert.ok(near(r.door.rotation.y, -115 * RAD));
  assert.equal(c.setDoor(-20), 0);
  assert.ok(near(r.door.rotation.y, 0));
});

test("열어 보기는 끝까지, 닫기는 0°, 치우면 닫힌다", () => {
  const r = fakeRoot(), c = createLaundryController(r, spec);
  c.openAll();
  assert.ok(near(r.door.rotation.y, -115 * RAD));
  c.closeAll();
  assert.ok(near(r.door.rotation.y, 0));
  c.openAll(); c.dispose();
  assert.ok(near(r.door.rotation.y, 0));
});

test("천천히 열 때는 update로 다가간다", () => {
  const r = fakeRoot(), c = createLaundryController(r, spec);
  c.openAll({ animate: true });
  assert.ok(near(r.door.rotation.y, 0));
  c.update(0.05);
  assert.ok(r.door.rotation.y < 0 && r.door.rotation.y > -115 * RAD);
  for (let i = 0; i < 100; i++) c.update(0.05);
  assert.ok(near(r.door.rotation.y, -115 * RAD));
  assert.deepEqual(c.snapshot(), { door_deg: 115 });
});

test("원래 회전값에서 더한다 (모델이 비스듬히 온 경우)", () => {
  const r = fakeRoot(); r.door.rotation.y = 0.1;
  const c = createLaundryController(r, spec);
  c.setDoor(90);
  assert.ok(near(r.door.rotation.y, 0.1 - 90 * RAD));
});

test("모델에 문이 없으면 알려 준다", () => {
  assert.throws(() => createLaundryController({ getObjectByName: () => null }, spec), /DoorHinge/);
});
