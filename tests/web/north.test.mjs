// 채광 북쪽: 평면 나침반을 끌어 돌린 각도와, 방위를 아직 모를 때 한 줄 안내. 실행: node --test tests/web/
import test from "node:test";
import assert from "node:assert/strict";
import { compassNorth, northInfo } from "../../apps/web/js/north.js";

test("나침반 가운데에서 누른 곳 쪽이 북쪽이 된다 (화면 위쪽 0°, 시계 방향)", () => {
  assert.equal(compassNorth(0, 0, 0, -10, 0), 0);     // 위
  assert.equal(compassNorth(0, 0, 10, 0, 0), 90);     // 오른쪽
  assert.equal(compassNorth(0, 0, 0, 10, 0), 180);    // 아래
  assert.equal(compassNorth(0, 0, -10, 0, 0), 270);   // 왼쪽
});

test("평면을 돌려 본 만큼 빼서 집 좌표의 북쪽으로 바꾼다", () => {
  assert.equal(compassNorth(0, 0, 10, 0, 90), 0);
  assert.equal(compassNorth(0, 0, 0, -10, 90), 270);
});

test("방위를 모르면 그 사실을 한 줄로, 알면 숫자만", () => {
  const unknown = northInfo({ north_deg: 12.4, north_basis: "main_window_south" });
  assert.equal(unknown.known, false);
  assert.match(unknown.line, /방위/);
  assert.equal(northInfo(null).known, false);
  assert.equal(northInfo({}).deg, null);
  const plan = northInfo({ north_deg: 30, north_basis: "plan" });
  assert.deepEqual([plan.known, plan.deg, plan.line], [true, 30, ""]);
  assert.match(plan.tip, /도면/);
  const hand = northInfo({ north_deg: 359.6, north_basis: "manual" });
  assert.deepEqual([hand.known, hand.deg], [true, 0]);
  assert.match(hand.tip, /나침반/);
});
