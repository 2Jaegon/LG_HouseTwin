import test from "node:test";
import assert from "node:assert/strict";
import { keepInside, planZoom } from "../../apps/web/js/planzoom.js";

const HOME = [0, 0, 10, 8];
/** viewBox를 들고, 붙인 처리기를 부를 수 있는 평면도 흉내 */
const fakeSvg = () => {
  const on = {}, attrs = {};
  return { attrs, setAttribute: (k, v) => { attrs[k] = v; }, getAttribute: (k) => attrs[k], setPointerCapture() {},
    getScreenCTM: () => ({ a: 1000 / +attrs.viewBox.split(" ")[2] }),
    addEventListener: (t, f) => { on[t] = f; },
    fire(t, e) { let eaten = false; on[t]({ preventDefault() {}, stopImmediatePropagation() { eaten = true; }, ...e }); return eaten; } };
};
const box = (svg) => svg.attrs.viewBox.split(" ").map(Number);
const make = (view = "plan") => {
  const svg = fakeSvg(), st = { view, cancelled: 0 };
  const z = planZoom(svg, { on: () => st.view !== "3d", cancel: () => { st.cancelled += 1; } });
  const draw = () => { svg.setAttribute("viewBox", HOME.join(" ")); z.drawn(); };
  draw();
  return { svg, z, st, draw };
};

test("보는 칸의 가운데는 집 안에 머문다", () => {
  assert.deepEqual(keepInside([100, -50, 4, 4], HOME), [8, -2, 4, 4]);
  assert.deepEqual(keepInside([2, 2, 4, 4], HOME), [2, 2, 4, 4]);
});

test("크게 본 자리는 다시 그려도 그대로이고, 집 전체 보기로 돌아온다", () => {
  const { svg, z, draw } = make();
  z.zoom(0.5);
  assert.deepEqual(box(svg), [2.5, 2, 5, 4]);
  draw();
  assert.deepEqual(box(svg), [2.5, 2, 5, 4]);
  z.fit();
  assert.deepEqual(box(svg), HOME);
});

test("작은 창에서는 집 전체를 보이고, 다시 크게 열면 보던 자리로", () => {
  const { svg, z, st } = make();
  z.zoom(0.5);
  st.view = "3d"; z.show();
  assert.deepEqual(box(svg), HOME);
  z.zoom(0.5);
  assert.deepEqual(box(svg), HOME, "작은 창에서는 커지지 않는다");
  st.view = "plan"; z.show();
  assert.deepEqual(box(svg), [2.5, 2, 5, 4]);
});

test("오른쪽 단추로 끌면 옮겨 보고, 왼쪽 단추는 그대로 넘긴다", () => {
  const { svg } = make();
  const at = (x, y, button) => ({ pointerId: 1, pointerType: "mouse", button, clientX: x, clientY: y });
  assert.equal(svg.fire("pointerdown", at(100, 100, 0)), false);
  assert.equal(svg.fire("pointermove", at(150, 100, 0)), false);
  assert.equal(svg.fire("pointerup", at(150, 100, 0)), false);
  assert.equal(svg.fire("pointerdown", at(100, 100, 2)), true);
  assert.equal(svg.fire("pointermove", at(200, 50, 2)), true);
  assert.deepEqual(box(svg), [-1, 0.5, 10, 8]);
  assert.equal(svg.fire("pointerup", at(200, 50, 2)), true);
  assert.equal(svg.fire("pointermove", at(300, 50, 0)), false);
});

test("두 손가락이 닿으면 첫 손가락이 하던 끌기를 그만두고, 다 뗄 때까지 누른 것으로 치지 않는다", () => {
  const { svg, st } = make();
  const f = (id, x) => ({ pointerId: id, pointerType: "touch", button: 0, clientX: x, clientY: 0 });
  assert.equal(svg.fire("pointerdown", f(1, 100)), false);
  assert.equal(svg.fire("pointerdown", f(2, 200)), true);
  assert.equal(st.cancelled, 1);
  assert.equal(svg.fire("pointerup", f(2, 200)), true);
  assert.equal(svg.fire("pointerup", f(1, 100)), true);
  assert.equal(svg.fire("pointerdown", f(3, 100)), false, "다음 손가락은 다시 누르기");
});
