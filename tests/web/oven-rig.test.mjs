// 광파오븐 문·트레이 (apps/web/js/rigs/oven.js). 실행: node --test tests/web/
import test from "node:test";
import assert from "node:assert/strict";
import { createOvenController } from "../../apps/web/js/rigs/oven.js";

const fakeRoot = () => {
  const door = { rotation: { x: 0 } }, tray = { position: { z: 0 } };
  return { door, tray, getObjectByName: (n) => ({ OvenDoorHinge: door, OvenTray: tray })[n] || null };
};
const spec = { hinges: { OvenDoorHinge: { min_deg: 0, max_deg: 90 } }, tray: { node: "OvenTray", travel_m: 0.2, min_door_deg: 85 } };
const near = (a, b) => Math.abs(a - b) < 1e-9;

test("트레이만 따로 뺄 수 있다: 문이 85° 아래면 거부, 넘으면 0.2 m까지", () => {
  const r = fakeRoot(), c = createOvenController(r, spec);
  assert.throws(() => c.setDrawer("OvenTray", 1));
  c.setDoor(90);
  assert.equal(c.setDrawer("OvenTray", 0.5), 0.5);
  assert.ok(near(r.tray.position.z, 0.1));
  assert.equal(c.setDrawer("OvenTray", 0), 0);
  assert.ok(near(r.tray.position.z, 0));
});

test("천천히 뺄 때는 update로 나온다, 없는 부위는 거부", () => {
  const r = fakeRoot(), c = createOvenController(r, spec);
  c.setDoor(90);
  c.setDrawer("OvenTray", 1, { animate: true });
  assert.ok(near(r.tray.position.z, 0));
  for (let i = 0; i < 40; i++) c.update(0.05);
  assert.ok(near(r.tray.position.z, 0.2));
  assert.throws(() => c.setDrawer("Rack", 1));
});
