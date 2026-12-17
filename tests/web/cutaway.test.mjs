// 카메라 쪽 벽 고르기 (apps/web/js/cutaway.js). 화면의 벽은 흐려지지 않고, 추천 배치 사진을 찍을 때만 이 벽을 잠깐 숨긴다.
// 실행: node --test tests/web/
import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { FADE, wallFade } from "../../apps/web/js/cutaway.js";

const viewer = readFileSync(new URL("../../apps/web/js/viewer.js", import.meta.url), "utf8");

// 지예 12-17: 벽이 투명하게 보이는 것을 없앤다. 화면을 돌려도 벽 재질의 불투명도는 그대로다
test("화면의 벽은 카메라 쪽이어도 흐려지지 않는다", () => {
  assert.doesNotMatch(viewer, /setFade|cutaway\(\)/, "벽을 흐리게 만드는 길이 남아 있다");
});

test("추천 배치 사진은 카메라 쪽 벽을 찍는 동안만 숨기고 되돌린다", () => {
  const shot = viewer.slice(viewer.indexOf("async previewShot("), viewer.indexOf("/** 스캔 가구 종류"));
  assert.match(shot, /camSideWalls\(/, "사진에서 카메라 쪽 벽을 고르지 않는다");
  assert.match(viewer, /const camSideWalls = [\s\S]{0,400}wallFade\(/, "카메라 쪽 벽은 wallFade로 고른다");
  assert.match(shot, /hidden\.push\(w\)/, "고른 벽을 숨긴 목록에 넣어 되돌리지 않는다");
});

const C = [10, 8]; // 집 가운데 (x, z)
const around = (deg, r = 20) => [C[0] + r * Math.sin((deg * Math.PI) / 180), C[1] + r * Math.cos((deg * Math.PI) / 180)];

test("카메라가 있는 쪽 벽은 흐려지고, 반대쪽·옆쪽 벽은 그대로 선다", () => {
  const cam = [10, 30], pitch = 35;
  assert.equal(wallFade([10, 15], C, cam, pitch), FADE, "카메라 앞 바깥벽");
  assert.equal(wallFade([10, 1], C, cam, pitch), 1, "건너편 벽");
  assert.equal(wallFade([19, 8], C, cam, pitch), 1, "옆 벽");
});

test("흐려도 벽이 통째로 사라져 보이지 않는다 (어느 각도에서도 FADE 밑으로 안 내려간다)", () => {
  assert.ok(FADE >= 0.25 && FADE <= 0.45, `FADE ${FADE}`);
  for (let deg = 0; deg < 360; deg += 5) {
    for (const pitch of [10, 35, 60]) assert.ok(wallFade([10, 15], C, around(deg), pitch) >= FADE);
  }
});

test("돌릴 때 벽이 갑자기 사라지거나 나타나지 않는다 (2°씩 돌리면 조금씩만 바뀐다)", () => {
  for (const wall of [[10, 15], [16, 13], [4, 2]]) {
    let prev = wallFade(wall, C, around(0), 35);
    for (let deg = 2; deg <= 360; deg += 2) {
      const now = wallFade(wall, C, around(deg), 35);
      assert.ok(Math.abs(now - prev) < 0.12, `${wall} ${deg}°: ${prev.toFixed(2)} → ${now.toFixed(2)}`);
      prev = now;
    }
  }
});

test("내려다보는 각도를 바꿀 때도 서서히 바뀌고, 위에서 거의 내려다보면 흐리지 않는다", () => {
  assert.equal(wallFade([10, 15], C, [10, 9], 80), 1);
  let prev = wallFade([10, 15], C, [10, 30], 30);
  for (let p = 32; p <= 90; p += 2) {
    const now = wallFade([10, 15], C, [10, 30], p);
    assert.ok(now >= prev && now - prev < 0.12, `${p}°: ${prev.toFixed(2)} → ${now.toFixed(2)}`);
    prev = now;
  }
});

test("가운데에 딱 붙은 벽은 방향이 없으니 흐리지 않는다", () => {
  assert.equal(wallFade([10, 8], C, [10, 30], 35), 1);
});
