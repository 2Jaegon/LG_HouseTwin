// 보(천장 아래 내려온 벽)도 그 방 벽지를 따른다. 방마다 칠하면 보만 집 전체 색으로 남았다 (지예 12-16). 실행: node --test tests/web/
import test from "node:test";
import assert from "node:assert/strict";
import { registerHooks } from "node:module";

const VENDOR = new URL("../../apps/web/vendor/three/", import.meta.url);
registerHooks({
  resolve(specifier, context, next) {
    if (specifier === "three") return { url: new URL("three.module.min.js", VENDOR).href, shortCircuit: true };
    if (specifier.startsWith("three/addons/")) return { url: new URL(specifier.slice(6), VENDOR).href, shortCircuit: true };
    return next(specifier, context);
  },
});
globalThis.document ??= { getElementById: () => null };
globalThis.window ??= globalThis;
const { paintedRoomAt } = await import("../../apps/web/js/room3d.js");

const F = { id: "w1" };
const rooms = {
  big: { finish: F, tone: "#112233", polygon: [[0, 0], [8, 0], [8, 5], [0, 5]] },
  small: { finish: F, tone: "#445566", polygon: [[2, 1], [4, 1], [4, 3], [2, 3]] },
};

test("보 가운데가 들어 있는 칠한 방 (겹치면 작은 방)", () => {
  assert.equal(paintedRoomAt({ rooms }, 6, 4), "big");
  assert.equal(paintedRoomAt({ rooms }, 3, 2), "small");
  assert.equal(paintedRoomAt({ rooms }, 9, 4), null); // 칠한 방 밖: 집 전체 벽지
  assert.equal(paintedRoomAt({}, 6, 4), null);
});
