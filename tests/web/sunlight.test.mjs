// 채광을 켰을 때 조명 세기: 볕이 안 드는 자리(그늘)도 낮에는 바닥·가구 색이 보여야 한다
import test from "node:test";
import assert from "node:assert/strict";
import { sunLevels } from "../../apps/web/js/sunlight.js";

const NOON = { up: true, intensity: 0.704, sky: 1 }; // 12월 서울 한낮 (채광 API 값)
const NIGHT = { up: false, intensity: 0, sky: 0 };

test("한낮 그늘은 까맣지 않다: 하늘빛과 주변 반사가 충분히 남는다", () => {
  const l = sunLevels(NOON);
  // 직접 재 본 값: 하늘빛 0.56·반사 0.38이면 밝은 마루(207,194,175)가 그늘에서 (128,111,92)까지 어두워진다.
  // 하늘빛 1.0·반사 0.6이면 (160,143,122)로 제 색이 보인다
  assert.ok(l.hemi >= 0.95, `하늘빛 ${l.hemi}`);
  assert.ok(l.env >= 0.58, `주변 반사 ${l.env}`);
});

test("직사광은 그대로: 창으로 든 볕이 그늘보다 몇 배 밝다", () => {
  const l = sunLevels(NOON);
  assert.ok(Math.abs(l.sun - 6 * 0.704) < 1e-9);
  assert.ok(l.sun > l.hemi * 3);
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
