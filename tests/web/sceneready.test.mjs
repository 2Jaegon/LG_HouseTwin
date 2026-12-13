// '3D를 다 그렸다' 신호 (apps/web/js/sceneready.js): 만드는 중 화면이 밑에서 3D가 다 그려진 뒤에 게이지를 끝낸다
import test from "node:test";
import assert from "node:assert/strict";
import { announceScene, waitScene } from "../../apps/web/js/sceneready.js";

const url = (pid) => `https://api.example/api/projects/${pid}/files/scene.glb`;
const now = (f) => queueMicrotask(f);

test("그 집 3D가 다 그려지면 알려 준다", async () => {
  const bus = new EventTarget();
  const got = waitScene("p_1", bus, 1000);
  announceScene(url("p_1"), true, () => false, bus, now);
  assert.equal(await got, true);
});

test("다른 집(p_10) 신호에는 반응하지 않고, 기다리다 지치면 false", async () => {
  const bus = new EventTarget();
  const got = waitScene("p_1", bus, 30);
  announceScene(url("p_10"), true, () => false, bus, now);
  assert.equal(await got, false);
});

test("3D 파일을 못 받아도 기다림은 끝난다", async () => {
  const bus = new EventTarget();
  const got = waitScene("p_2", bus, 1000);
  announceScene(url("p_2"), false, () => false, bus, now);
  assert.equal(await got, false);
});

test("가구 모델·무늬를 받는 동안에는 알리지 않는다", async () => {
  const bus = new EventTarget();
  let left = 5, said = null;
  bus.addEventListener("lgb:scene-ready", () => { said = left; });
  await new Promise((done) => {
    announceScene(url("p_3"), true, () => left-- > 0, bus, (f) => setTimeout(f, 0));
    bus.addEventListener("lgb:scene-ready", done);
  });
  assert.ok(said <= 0, `받는 중에 알림 (${said})`);
});

test("끝없이 받는 중이어도 언젠가는 알린다", async () => {
  const bus = new EventTarget();
  const got = waitScene("p_4", bus, 2000);
  announceScene(url("p_4"), true, () => true, bus, now);
  assert.equal(await got, true);
});
