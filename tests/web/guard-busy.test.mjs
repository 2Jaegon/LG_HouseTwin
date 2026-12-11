// 지예: 배치하기·수정하기 같은 버튼이 잘 안 먹는다. 서버를 기다리는 몇 초 동안 누른 버튼에 '처리 중'을 보이고,
// 그동안 또 누르면 한 번 더 보내지 않는다 (두 번 놓이지 않게).
import test from "node:test";
import assert from "node:assert/strict";

const listeners = {};
const root = { classList: new Set() };
root.classList.add = root.classList.add.bind(root.classList);
globalThis.window = {};
globalThis.location = { hash: "" };
globalThis.localStorage = { getItem: () => null, setItem() {}, removeItem() {} };
globalThis.document = { getElementById: () => ({}), documentElement: { classList: { add: (c) => root.classList.add(c), remove: (c) => root.classList.delete(c) } },
  addEventListener: (t, f) => (listeners[t] = f) };
const { guard } = await import("../../apps/web/js/core.js");

const button = () => { const a = {}; const b = { setAttribute: (k, v) => (a[k] = v), getAttribute: (k) => a[k] ?? null, removeAttribute: (k) => delete a[k] }; b.closest = () => b; return b; };
const press = (b) => listeners.click({ target: b });

test("누른 버튼은 서버를 기다리는 동안 처리 중이고, 끝나면 풀린다", async () => {
  let done; const b = button();
  const run = guard(() => new Promise((r) => (done = r)));
  press(b); const p = run();
  assert.equal(b.getAttribute("aria-busy"), "true");
  assert.ok(root.classList.has("busy"));
  done(); await p;
  assert.equal(b.getAttribute("aria-busy"), null);
  assert.ok(!root.classList.has("busy"));
});

test("처리 중인 버튼을 또 누르면 한 번 더 보내지 않는다", async () => {
  let calls = 0, done; const b = button();
  const run = guard(() => { calls++; return new Promise((r) => (done = r)); });
  press(b); const p = run();
  press(b); await run();
  assert.equal(calls, 1);
  done(); await p;
  press(b); const q = run(); done(); await q;
  assert.equal(calls, 2);
});

test("버튼 없이 부른 것(키·슬라이더)은 그대로 돈다", async () => {
  let calls = 0;
  const run = guard(async () => { calls++; });
  await run(); await run();
  assert.equal(calls, 2);
});
