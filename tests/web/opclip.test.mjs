// 창·문 복사·붙여넣기와 고른 창·문 정보 (apps/web/js/opclip.js). 실행: node --test tests/web/
// 지예 (12-17): 창·문을 복사해 다른 벽에 똑같이 붙여넣기, 고른 창·문이 어떤 스타일인지 보이게
import test from "node:test";
import assert from "node:assert/strict";
import { copyOpening, clipSize, clipBody, clipLabel, openingInfo } from "../../apps/web/js/opclip.js";

const wall = (len, h = 2.4) => ({ wall_id: "w9", start: [0, 0], end: [len, 0], thickness_m: 0.2, scanned: { height_m: h } });
const win = { opening_id: "o1", type: "window", wall_id: "w1", offset_m: 1, width_m: 1.5, height_m: 1.2, sill_m: 0.9, style: "sliding2", operation: "swing" };
const door = { opening_id: "d1", type: "door", wall_id: "w1", offset_m: 0.4, width_m: 0.9, height_m: 2.1, sill_m: 0, hinge: "end", swing: "left", operation: "swing" };
const install = { install_id: "i1", door_id: "D05", opening_id: "d1", face: "right", operation: "wall_slide", open_to: "end", hinge: null, pocket: null, state: 0.3 };

test("복사한 창은 크기·창 아래·종류를 그대로 붙여넣는다", () => {
  const c = copyOpening(win);
  const g = clipSize(c, wall(4));
  assert.deepEqual([g.w, g.sill, g.h, g.style], [1500, 900, 1200, "sliding2"]);
  assert.deepEqual(clipBody(c, g, 0.7), { type: "window", width_m: 1.5, height_m: 1.2, sill_m: 0.9, style: "sliding2", offset_m: 0.7 });
});

test("좁은 벽·낮은 벽에서는 그 벽에 맞게 줄인다", () => {
  const g = clipSize(copyOpening({ ...win, width_m: 3, sill_m: 0, height_m: 2.35 }), wall(2, 2.2));
  assert.equal(g.w, 1700); // 벽 2 m에서 30 cm 남기고 10 mm 단위
  assert.equal(g.h, 2150); // 천장 아래 5 cm
});

test("복사한 문은 높이·여는 방식·경첩·여는 쪽까지, 문 디자인도 같이 붙여넣는다", () => {
  const c = copyOpening(door, install);
  const g = clipSize(c, wall(4));
  assert.deepEqual(clipBody(c, g, 1.2), { type: "door", width_m: 0.9, height_m: 2.1, operation: "swing", hinge: "end", swing: "left", offset_m: 1.2 });
  assert.deepEqual(c.design, { door_id: "D05", face: "right", operation: "wall_slide", open_to: "end", hinge: null });
});

test("문 디자인을 안 단 문은 디자인 없이", () => {
  assert.equal(copyOpening(door).design, null);
  assert.equal(copyOpening(door, null).design, null);
  assert.equal(copyOpening(door, { ...install, operation: "pocket" }).design, null); // 포켓 자리는 그 벽에서 다시 재야 한다
});

test("붙여넣기 단추에는 무엇을 붙일지 적는다", () => {
  assert.equal(clipLabel(copyOpening(win)), "붙여넣기 · 창 1,500×1,200");
  assert.equal(clipLabel(copyOpening(door)), "붙여넣기 · 문 900×2,100");
});

test("고른 창 정보: 종류(크기대로면 지금 보이는 모양)와 크기", () => {
  assert.deepEqual(openingInfo(win), [["종류", "미닫이 창 2짝"], ["크기", "폭 1,500 · 높이 1,200 · 창 아래 900 mm"]]);
  assert.equal(openingInfo({ ...win, style: null })[0][1], "미닫이 창 2짝 (크기대로)");
  assert.equal(openingInfo({ ...win, style: null, width_m: 3.4, sill_m: 0, height_m: 2.2 })[0][1], "바닥까지 미닫이 4짝 (크기대로)");
  assert.equal(openingInfo({ ...win, style: "fixed" })[0][1], "고정창·통창");
});

test("고른 문 정보: 여는 방식, 디자인 이름, 크기", () => {
  assert.deepEqual(openingInfo(door), [["여는 방식", "여닫이"], ["디자인", "기본 문"], ["크기", "폭 900 · 높이 2,100 mm"]]);
  assert.deepEqual(openingInfo({ ...door, hinge: "both" })[0], ["여는 방식", "양개 여닫이"]);
  assert.deepEqual(openingInfo({ ...door, operation: "sliding" })[0], ["여는 방식", "미닫이"]);
  const rows = openingInfo(door, install, (id) => (id === "D05" ? "라이트 오크 세로살 슬라이딩 도어 (벽면형)" : null));
  assert.deepEqual(rows.slice(0, 2), [["여는 방식", "벽면형 슬라이딩"], ["디자인", "D05 라이트 오크 세로살 슬라이딩 도어 (벽면형)"]]);
});
