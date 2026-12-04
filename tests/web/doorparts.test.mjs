// 전달받은 가전 모델의 문·서랍 조작 (apps/web/js/rigs/parts.js). 실행: node --test tests/web/*.test.mjs
import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import { rigParts, doorSupport, partLabel, stopText, driveRig } from "../../apps/web/js/rigs/parts.js";

const RIGS = new URL("../../apps/web/models/products/rigs/", import.meta.url);
const spec = (sku) => JSON.parse(fs.readFileSync(new URL(`${sku}.json`, RIGS), "utf8"));
const byId = (parts, id) => parts.find((p) => p.id === id);

test("냉장고 4도어: 문 넷과 서랍이 각각 이름을 갖고, 공식 각도가 있는 문만 공식으로 표시된다", () => {
  const parts = rigParts(spec("G646GBB021"));
  const doors = parts.filter((p) => p.kind === "door").map((p) => p.id);
  assert.deepEqual(doors.sort(), ["door_lower_left", "door_lower_right", "door_upper_left", "door_upper_right"]);
  const ul = byId(parts, "door_upper_left");
  assert.equal(ul.label, "왼쪽 위 문");
  assert.equal(ul.max, 110);
  assert.equal(ul.official, true);
  assert.equal(byId(parts, "door_lower_left").official, false);
  const veg = byId(parts, "drawer_veg_left");
  assert.equal(veg.kind, "drawer");
  assert.equal(veg.label, "왼쪽 채소 서랍");
  assert.equal(veg.door, "door_upper_left");
  assert.equal(byId(parts, "drawer_freezer_right_2").label, "오른쪽 냉동 서랍 2");
});

test("문마다 닫힘·중간·완전 열림이 있고, 중간은 최대 각도의 절반이다 (모든 문에 90°를 강제하지 않는다)", () => {
  const t = rigParts(spec("T876MEE1H1"));
  const ul = byId(t, "door_upper_left");
  assert.deepEqual(ul.stops.map((s) => [s.key, s.value]), [["closed", 0], ["mid", 67.5], ["full", 135]]);
  const magic = byId(t, "door_magic_right");
  assert.equal(magic.label, "오른쪽 매직스페이스");
  assert.equal(magic.max, 110);
});

test("공식 각도가 있으면 °를 보여 주고, 없으면 미리보기라고만 한다", () => {
  const g = rigParts(spec("G646GBB021"));
  assert.equal(stopText(byId(g, "door_upper_left"), "full"), "110° · 공식 최대");
  assert.equal(stopText(byId(g, "door_upper_left"), "mid"), "55°");
  assert.equal(stopText(byId(g, "door_lower_left"), "full"), "미리보기");
  assert.equal(stopText(byId(g, "drawer_veg_left"), "full"), "미리보기");
});

test("문 하나짜리 냉장고(A202)는 spec.door의 공식 각도를 본다", () => {
  const a = rigParts(spec("A202S"));
  const door = byId(a, "door_main");
  assert.equal(door.label, "문");
  assert.equal(door.max, 135);
  assert.equal(door.official, false);
  assert.equal(byId(a, "drawer_ice").door, "door_main");
});

test("식기세척기: 아래로 여는 문, 자동문열림은 완전 개방과 다른 상태, 래크 셋", () => {
  const d = rigParts(spec("DUE6BGE"));
  const door = byId(d, "DoorHinge");
  assert.equal(door.label, "문 (아래로 열림)");
  assert.deepEqual(door.stops.map((s) => s.key), ["closed", "auto", "mid", "full"]);
  assert.equal(door.stops.find((s) => s.key === "auto").value, 10);
  assert.equal(door.stops.find((s) => s.key === "full").value, 90);
  assert.equal(door.official, false);
  assert.deepEqual(d.filter((p) => p.kind === "drawer").map((p) => p.label), ["아래 래크", "위 래크", "수저 래크"]);
  assert.equal(byId(d, "Rack_lower").door, "DoorHinge");
  assert.equal(byId(d, "Rack_lower").needDeg, 85);
});

test("트레이처럼 서랍 안의 서랍은 바깥 서랍을 먼저 뺀다", () => {
  const p = rigParts(spec("D646GBB041"));
  const tray = byId(p, "tray_lower");
  assert.equal(tray.parent, "drawer_lower");
  assert.equal(tray.needFrac, 0.5);
  assert.equal(byId(p, "drawer_lower").door, null);
});

test("문 지원 구분: 데이터 있음 · 문은 있는데 데이터 준비 중 · 문 없는 제품", () => {
  assert.equal(doorSupport("refrigerator", true), "rig");
  assert.equal(doorSupport("washer", false), "pending");
  assert.equal(doorSupport("oven", false), "pending");
  assert.equal(doorSupport("wash_tower", false), "pending");
  assert.equal(doorSupport("air_purifier", false), "none");
  assert.equal(doorSupport("cooktop", false), "none");
  assert.equal(doorSupport("tv", false), "none");
  assert.equal(doorSupport(undefined, false), "none");
});

test("이름표: 알 수 없는 부위도 빈 이름이 되지 않는다", () => {
  assert.equal(partLabel("drawer_upper_left_lower"), "왼쪽 위칸 아래 서랍");
  assert.equal(partLabel("drawer_convertible"), "변온 서랍");
  assert.equal(partLabel("weird_part"), "weird_part");
});

test("이름표: 광파오븐 문과 김치냉장고 뚜껑", () => {
  assert.equal(partLabel("OvenDoorHinge"), "문 (아래로 열림)");
  assert.equal(partLabel("lid_1"), "뚜껑 1");
  assert.equal(partLabel("lid_2"), "뚜껑 2");
});

// 컨트롤러 흉내: 문이 덜 열렸으면 서랍을 거부하고, 문은 update로 천천히 움직인다
const fake = (sp) => {
  const now = {}, goal = {}, drawers = {};
  return {
    calls: [],
    setDoor(id, deg, o = {}) { goal[id] = deg; if (!o.animate) now[id] = deg; this.calls.push(["door", id, deg]); return deg; },
    setDrawer(id, f) {
      const d = sp.drawers[id], door = d.parent_door || "door_main";
      if (f > 0 && (now[door] || 0) < (d.minimum_door_open_deg ?? 0)) throw new Error("문 먼저");
      if (f > 0 && d.parent && (drawers[d.parent] || 0) < d.minimum_parent_fraction) throw new Error("바깥 서랍 먼저");
      drawers[id] = f; this.calls.push(["drawer", id, f]); return f;
    },
    update() { for (const k in goal) now[k] = goal[k]; },
    now, drawers,
  };
};

test("서랍을 열면 붙은 문을 먼저 열고, 문이 다 열린 뒤에 서랍이 나온다", () => {
  const sp = spec("G646GBB021"), c = fake(sp), r = driveRig(c, rigParts(sp));
  r.set("drawer_veg_left", 1);
  assert.equal(r.state().door_upper_left, 110);
  assert.equal(c.drawers.drawer_veg_left, undefined, "문이 움직이는 동안은 아직");
  r.update(0.1);
  assert.equal(c.drawers.drawer_veg_left, 1);
  assert.equal(r.state().drawer_veg_left, 1);
});

test("한 문만 연다: 다른 문 상태는 그대로", () => {
  const sp = spec("G646GBB021"), c = fake(sp), r = driveRig(c, rigParts(sp));
  r.set("door_upper_right", 55);
  r.update(0.1);
  assert.equal(r.state().door_upper_right, 55);
  assert.equal(r.state().door_upper_left, 0);
  assert.deepEqual(c.calls.filter((x) => x[0] === "door").map((x) => x[1]), ["door_upper_right"]);
});

test("문을 닫으면 그 문에 붙은 서랍 상태도 닫힘으로 바뀐다", () => {
  const sp = spec("G646GBB021"), c = fake(sp), r = driveRig(c, rigParts(sp));
  r.set("drawer_veg_left", 1); r.update(0.1);
  r.set("door_upper_left", 0);
  assert.equal(r.state().drawer_veg_left, 0);
  assert.equal(r.state().door_upper_left, 0);
});

test("트레이를 빼면 바깥 서랍을 먼저 뺀다", () => {
  const sp = spec("D646GBB041"), c = fake(sp), r = driveRig(c, rigParts(sp));
  r.set("tray_lower", 1); r.update(0.1); r.update(0.1);
  assert.equal(c.drawers.drawer_lower, 1);
  assert.equal(c.drawers.tray_lower, 1);
});

test("모두 열기·닫기 후 상태와 다시 그릴 때 되살리기", () => {
  const sp = spec("G646GBB021"), c = fake(sp), r = driveRig(c, rigParts(sp));
  r.set("door_upper_left", 110); r.set("door_lower_right", 55); r.update(0.1);
  const saved = r.state();
  const c2 = fake(sp), r2 = driveRig(c2, rigParts(sp));
  r2.restore(saved);
  assert.equal(c2.now.door_upper_left, 110);
  assert.equal(c2.now.door_lower_right, 55);
  assert.equal(r2.anyOpen(), true);
  r2.setAll(false);
  assert.equal(r2.anyOpen(), false);
});

test("컨트롤러가 거부해도 화면이 멈추지 않는다", () => {
  const sp = spec("G646GBB021");
  const c = { setDoor() { throw new Error("순서 조건"); }, setDrawer() { throw new Error("x"); }, update() {} };
  const r = driveRig(c, rigParts(sp));
  assert.doesNotThrow(() => r.set("door_upper_left", 110));
  assert.doesNotThrow(() => r.update(0.1));
});

test("세탁기·건조기처럼 옆으로 여는 DoorHinge 하나짜리는 '문', 자동문열림 없음", () => {
  const w = rigParts({ hinges: { DoorHinge: { max_deg: 115 } } });
  assert.equal(w.length, 1);
  assert.equal(w[0].label, "문");
  assert.deepEqual(w[0].stops.map((s) => [s.key, s.value]), [["closed", 0], ["mid", 57.5], ["full", 115]]);
});

test("김치냉장고: 문 말고 가운데·아래 서랍도 하나씩 뺄 수 있다 (앞으로 빼는 서랍이라 붙은 문 없음)", () => {
  const z = rigParts(spec("Z386GBB221"));
  assert.deepEqual(z.map((p) => [p.id, p.kind]), [["door_right", "door"], ["drawer_middle", "drawer"], ["drawer_lower", "drawer"]]);
  const mid = byId(z, "drawer_middle");
  assert.equal(mid.label, "가운데 서랍");
  assert.equal(mid.door, null);
  assert.equal(mid.official, false);
  assert.equal(stopText(mid, "full"), "미리보기");
  assert.equal(byId(z, "drawer_lower").label, "아래 서랍");
  // 뚜껑형은 서랍이 없다
  assert.deepEqual(rigParts(spec("K220S111")).map((p) => p.id), ["lid_1", "lid_2"]);
});

test("광파오븐: 트레이는 문이 85° 넘게 열려야 나온다", () => {
  const o = rigParts(spec("MLJ39HW"));
  assert.deepEqual(o.map((p) => [p.id, p.kind]), [["OvenDoorHinge", "door"], ["OvenTray", "drawer"]]);
  const tray = byId(o, "OvenTray");
  assert.equal(tray.label, "트레이");
  assert.equal(tray.door, "OvenDoorHinge");
  assert.equal(tray.needDeg, 85);
  assert.equal(tray.official, false);
});

test("광파오븐 트레이를 빼면 문부터 끝까지 내리고, 문을 올리면 트레이도 들어간다", () => {
  const sp = spec("MLJ39HW"), now = { OvenDoorHinge: 0 }, tray = { v: 0 };
  const c = {
    setDoor(_id, deg) { now.OvenDoorHinge = deg; if (deg < 85) tray.v = 0; return deg; },
    setDrawer(_id, f) { if (f > 0 && now.OvenDoorHinge < 85) throw new Error("문 먼저"); tray.v = f; return f; },
    update() {},
  };
  const r = driveRig(c, rigParts(sp));
  r.set("OvenTray", 1);
  assert.equal(r.state().OvenDoorHinge, 90);
  assert.equal(tray.v, 1);
  r.set("OvenDoorHinge", 0);
  assert.equal(r.state().OvenTray, 0);
  assert.equal(tray.v, 0);
});

test("P606 트레이는 바깥 서랍에 붙은 다른 모양이라 오븐 트레이로 잡지 않는다", () => {
  assert.equal(byId(rigParts(spec("P606GBB092")), "tray_freezer_upper"), undefined);
});
