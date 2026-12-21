// 3D 셰이더를 미리 준비하는 동안 그리기를 쉰다 (sceneready.js shaderGate). 지예 12-16: '3D로 만드는 중' 화면이
// 밑에서 3D를 처음 그릴 때 셰이더를 한꺼번에 만드느라 1~2초 멈췄다. 준비는 브라우저가 따로 하고, 끝나면 그린다.
import test from "node:test";
import assert from "node:assert/strict";
import { shaderGate } from "../../apps/web/js/sceneready.js";

const later = () => { let done; const p = new Promise((r) => (done = r)); return { p, done }; };

test("준비하는 동안만 busy이고 끝나면 풀린다", async () => {
  const gate = shaderGate(), job = later(), seen = [];
  const r = { compileAsync: (s, c, t) => { seen.push([s, c, t]); return job.p; } };
  const p = gate.prepare(r, "scene", "cam");
  assert.equal(gate.busy, true);
  assert.deepEqual(seen, [["scene", "cam", "scene"]]); // 그림자·빛이 같은 장면 기준으로 맞게
  job.done(); await p;
  assert.equal(gate.busy, false);
});

test("준비가 실패해도 그리기를 막아 두지 않는다", async () => {
  const gate = shaderGate();
  await gate.prepare({ compileAsync: () => Promise.reject(new Error("x")) }, {}, {});
  assert.equal(gate.busy, false);
});

test("준비가 끝나지 않아도 정해진 시간이 지나면 그린다", async () => {
  const gate = shaderGate(20);
  await gate.prepare({ compileAsync: () => new Promise(() => {}) }, {}, {});
  assert.equal(gate.busy, false);
});

test("compileAsync가 없는 three에서는 바로 그린다", async () => {
  const gate = shaderGate();
  await gate.prepare({}, {}, {});
  assert.equal(gate.busy, false);
});

test("방 모델만 준비하고 빛·그림자는 장면 기준 (놓은 제품은 다시 그리며 바로 지워져 준비 중에 오류가 났다)", async () => {
  const gate = shaderGate(), seen = [];
  await gate.prepare({ compileAsync: (s, c, t) => { seen.push([s, c, t]); return Promise.resolve(); } }, "model", "cam", "scene");
  assert.deepEqual(seen, [["model", "cam", "scene"]]);
});
