// 주방 영역 편집기 계산 (apps/web/js/kitchenarea.js). 실행: node --test tests/web/*.test.mjs
// 영역은 방 안의 사각형. 이동·크기 조절·숫자 입력 모두 방 밖으로 못 나가고 0.5 m보다 좁아지지 않는다.
import test from "node:test";
import assert from "node:assert/strict";
import {
  MIN_M, clampRect, defaultRect, editorHtml, kitchenZone, moveRect, openEdit, rectOfPoly, rectPoly, resizeRect, roomBox, setDim, zoneSummaryHtml,
} from "../../apps/web/js/kitchenarea.js";

// 6.0 × 4.5 m 방, 벽 w1 = 아래 (y = 0), w2 = 오른쪽
const ROOM = {
  walls: [
    { wall_id: "w1", start: [0, 0], end: [6, 0] },
    { wall_id: "w2", start: [6, 0], end: [6, 4.5] },
    { wall_id: "w3", start: [6, 4.5], end: [0, 4.5] },
    { wall_id: "w4", start: [0, 4.5], end: [0, 0] },
  ],
};
const BOX = roomBox(ROOM);

test("방 테두리는 바닥 → 벽 끝점 순으로 잡는다", () => {
  assert.deepEqual(BOX, { x0: 0, y0: 0, x1: 6, y1: 4.5 });
  assert.deepEqual(roomBox({ ...ROOM, floors: [[[1, 1], [3, 1], [3, 2], [1, 2]]] }), { x0: 1, y0: 1, x1: 3, y1: 2 });
});

test("사각형 ↔ 다각형", () => {
  const r = rectOfPoly([[2.6, 0], [6, 0], [6, 2.4], [2.6, 2.4]]);
  assert.deepEqual(r, { x: 2.6, y: 0, w: 3.4, d: 2.4 });
  assert.deepEqual(rectPoly(r), [[2.6, 0], [6, 0], [6, 2.4], [2.6, 2.4]]);
});

test("옮기면 방 안에서 멈춘다", () => {
  const r = { x: 1, y: 1, w: 2, d: 1 };
  assert.deepEqual(moveRect(r, 10, -10, BOX), { x: 4, y: 0, w: 2, d: 1 });
  assert.deepEqual(r, { x: 1, y: 1, w: 2, d: 1 }, "원래 값은 그대로");
});

test("모서리로 키우고 줄이면 맞은편 모서리는 그대로이고 0.5 m보다 작아지지 않는다", () => {
  const r = { x: 1, y: 1, w: 2, d: 1 };
  assert.deepEqual(resizeRect(r, "se", 1, 0.5, BOX), { x: 1, y: 1, w: 3, d: 1.5 });
  assert.deepEqual(resizeRect(r, "nw", -5, -5, BOX), { x: 0, y: 0, w: 3, d: 2 });
  const tiny = resizeRect(r, "ne", -5, 5, BOX);
  assert.equal(tiny.w, MIN_M);
  assert.equal(tiny.d, MIN_M);
  assert.equal(tiny.x, 1, "왼쪽 변은 그대로");
  assert.equal(tiny.y, 1.5, "아래 변(y + d = 2)은 그대로");
  assert.deepEqual(resizeRect(r, "se", 9, 9, BOX), { x: 1, y: 1, w: 5, d: 3.5 }, "방 끝까지만");
});

test("숫자 입력은 mm, 위치는 방 왼쪽·위쪽 끝에서 잰다", () => {
  const r = { x: 1, y: 1, w: 2, d: 1 };
  assert.deepEqual(setDim(r, "w", 3400, BOX), { x: 1, y: 1, w: 3.4, d: 1 });
  assert.deepEqual(setDim(r, "x", 2600, BOX), { x: 2.6, y: 1, w: 2, d: 1 });
  assert.deepEqual(setDim(r, "w", 99999, BOX), { x: 0, y: 1, w: 6, d: 1 }, "방보다 넓으면 방 폭으로");
  assert.equal(setDim(r, "d", "abc", BOX), null, "숫자가 아니면 받지 않는다");
  assert.equal(setDim(r, "d", 100, BOX).d, MIN_M);
});

test("벽을 따라 기본 영역: 시작 벽 전체 길이, 방 안쪽으로 2.4 m", () => {
  assert.deepEqual(defaultRect(ROOM, "w1"), { x: 0, y: 0, w: 6, d: 2.4 });
  assert.deepEqual(defaultRect(ROOM, "w2"), { x: 3.6, y: 0, w: 2.4, d: 4.5 });
  assert.deepEqual(clampRect({ x: -1, y: 0, w: 99, d: 0.1 }, BOX), { x: 0, y: 0, w: 6, d: MIN_M });
});

test("저장한 주방 영역이 있으면 그 영역에서 편집을 시작한다", () => {
  const zones = [{ zone_id: "z0", purpose: "living", polygon_m: [[0, 0], [1, 0], [1, 1], [0, 1]] },
    { zone_id: "z1", purpose: "kitchen", polygon_m: [[2.6, 0], [6, 0], [6, 2.4], [2.6, 2.4]] }];
  assert.equal(kitchenZone(zones).zone_id, "z1");
  const ed = openEdit(ROOM, zones, "w1");
  assert.equal(ed.zone_id, "z1");
  assert.deepEqual(ed.rect, { x: 2.6, y: 0, w: 3.4, d: 2.4 });
  assert.deepEqual(ed.start, ed.rect);
  const fresh = openEdit(ROOM, [], "w1");
  assert.equal(fresh.zone_id, null);
  assert.deepEqual(fresh.rect, { x: 0, y: 0, w: 6, d: 2.4 });
});

test("편집기: 반투명 사각형, 네 모서리 손잡이, 가로·세로 치수, 숫자 칸, 초기화·취소·확정", () => {
  const ed = { ...openEdit(ROOM, [], "w1"), error: "주방 영역이 방 밖으로 나가요" };
  const html = editorHtml(ed, ROOM);
  assert.match(html, /<svg[^>]*data-ka-svg/);
  assert.match(html, /class="ka-rect"[^>]*data-ka-move/);
  assert.equal((html.match(/data-ka-corner=/g) || []).length, 4);
  assert.match(html, /가로 6,000 mm/);
  assert.match(html, /세로 2,400 mm/);
  for (const k of ["x", "y", "w", "d"]) assert.match(html, new RegExp(`data-ka-dim="${k}"`));
  assert.match(html, /data-ka-reset/);
  assert.match(html, /data-ka-cancel/);
  assert.match(html, /data-ka-ok/);
  assert.match(html, /주방 영역이 방 밖으로 나가요/);
  assert.match(html, /touch-action:\s*none/);
});

test("영역 요약: 저장 전에는 그리기, 저장 뒤에는 크기와 고치기", () => {
  assert.match(zoneSummaryHtml(null), /주방 영역 그리기/);
  const s = zoneSummaryHtml({ zone_id: "z1", polygon_m: [[2.6, 0], [6, 0], [6, 2.4], [2.6, 2.4]] });
  assert.match(s, /3,400 × 2,400 mm/);
  assert.match(s, /영역 고치기/);
  assert.match(s, /data-ka-open/);
});

test("이름 없이 만든 영역은 영어 용도 키(kitchen) 대신 한국어 이름으로 보인다", async () => {
  const { zonePickerHtml } = await import("../../apps/web/js/kitchenarea.js");
  const poly = [[0, 0], [3, 0], [3, 2], [0, 2]];
  const html = zonePickerHtml([{ zone_id: "z1", purpose: "kitchen", name: "kitchen", polygon_m: poly }, { zone_id: "z2", purpose: "kitchen", name: "아일랜드 쪽", polygon_m: poly }], null, false);
  assert.doesNotMatch(html, />kitchen/);
  assert.match(html, />주방 ·/);
  assert.match(html, />아일랜드 쪽 ·/);
});
