// 채광을 켰을 때 조명 세기: 볕이 안 드는 자리(그늘)도 낮에는 바닥·가구 색이 보여야 한다
import test from "node:test";
import assert from "node:assert/strict";
import { sunLevels } from "../../apps/web/js/sunlight.js";

const NOON = { up: true, intensity: 0.704, sky: 1 }; // 12월 서울 한낮 (채광 API 값)
const NIGHT = { up: false, intensity: 0, sky: 0 };

test("한낮 그늘은 까맣지 않다: 하늘빛과 주변 반사가 충분히 남는다", () => {
  const l = sunLevels(NOON);
  // 브라우저에서 잰 값 (집도면 + RoomPlan 집, 12월 한낮, 밝은 마루. 채광을 끈 화면은 (207,192,173)):
  // 하늘빛 0.56·반사 0.38 → (128,111,92), 하늘빛 0.99·반사 0.6 → 거실 (125,108,90)·침실 (144,127,106). 평소의 60 %라
  // 어두운 마루를 고르면 까맣게 보인다. 집 안은 대부분 그늘이므로 그늘이 평소 화면과 비슷해야 한다
  assert.ok(l.hemi >= 1.4, `하늘빛 ${l.hemi}`);
  assert.ok(l.env >= 0.95, `주변 반사 ${l.env}`);
});

test("직사광은 그대로: 창으로 든 볕이 그늘보다 몇 배 밝다", () => {
  const l = sunLevels(NOON);
  assert.ok(Math.abs(l.sun - 6 * 0.704) < 1e-9);
  assert.ok(l.sun > l.hemi * 2.5);
});

test("해가 지면 볕은 꺼지고 어두운 밤 빛만 남는다", () => {
  const l = sunLevels(NIGHT);
  assert.equal(l.sun, 0);
  assert.ok(l.hemi <= 0.11 && l.env <= 0.09);
});

test("박명에는 낮과 밤 사이: 하늘빛이 서서히 준다", () => {
  const dusk = sunLevels({ up: false, intensity: 0, sky: 0.5 });
  assert.ok(dusk.hemi > sunLevels(NIGHT).hemi && dusk.hemi < sunLevels(NOON).hemi);
  assert.ok(dusk.env > sunLevels(NIGHT).env && dusk.env < sunLevels(NOON).env);
});

test("sky 값이 없으면 해가 떠 있는지로 본다", () => {
  assert.deepEqual(sunLevels({ up: true, intensity: 0.704 }), sunLevels(NOON));
});
