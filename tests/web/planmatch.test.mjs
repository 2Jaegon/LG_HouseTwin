// 도면에서 스캔 자리 찾기 결과를 화면 말·요청으로 바꾸기 (apps/web/js/planmatch.js). 실행: node --test tests/web/*.test.mjs
import test from "node:test";
import assert from "node:assert/strict";
import { badgeSpots, canResize, canTap, dimsUnchecked, matchSay, matchState, missSentence, placeOf, shownCandidates, sizeNote, startPick, tapBody } from "../../apps/web/js/planmatch.js";

const cand = (tx) => ({ rot_deg: 90, scale: 1, tx, ty: -2.1, center: [5.5, 1.5], fit: 1, support: 1, doubts: [], sure: false });

test("화면 상태: 서버가 정한 상태를 쓰고, 사람이 직접 맞춘 자리는 따로 본다", () => {
  assert.equal(matchState({ place: { found: true, auto: true }, match: { status: "found" } }), "found");
  assert.equal(matchState({ place: { found: true, auto: true }, match: { status: "unsure" } }), "unsure");
  assert.equal(matchState({ place: { found: false, auto: true }, match: { status: "ambiguous" } }), "ambiguous");
  assert.equal(matchState({ place: { found: false, auto: true }, match: { status: "none" } }), "none");
  assert.equal(matchState({ place: { found: true, auto: false }, match: { status: "ambiguous" } }), "manual");
});

test("치수 없는 도면(match 없음)은 찾았는지만 본다", () => {
  assert.equal(matchState({ place: { found: true, auto: true } }), "found");
  assert.equal(matchState({ place: { found: false, auto: true } }), "none");
  assert.equal(matchState({}), "none");
});

test("짚어서 찾기는 치수가 적힌 도면에서만", () => {
  assert.equal(canTap({ scale_from: "dimensions" }), true);
  assert.equal(canTap({ scale_from: "door_width" }), false);
  assert.equal(canTap(null), false);
});

test("맨 위 한 문장: 상태마다 할 일을 말한다", () => {
  assert.match(matchSay({ state: "found" }), /찾았어요/);
  assert.match(matchSay({ state: "unsure", tap: true }), /맞으면.*이 자리로 맞추기/);
  assert.match(matchSay({ state: "ambiguous", n: 3, tap: true }), /3곳/);
  assert.match(matchSay({ state: "ambiguous", n: 3, tap: true }), /스캔한 곳 짚기/);
  assert.match(matchSay({ state: "none", tap: true }), /스캔한 곳 짚기/);
  assert.doesNotMatch(matchSay({ state: "none", tap: false }), /짚기/);   // 치수 없는 도면에는 짚기 버튼이 없다
  assert.match(matchSay({ state: "manual" }), /직접 맞춘/);
});

test("맨 위 한 문장: 하는 중인 일이 먼저다", () => {
  assert.match(matchSay({ state: "ambiguous", n: 3, tapping: true }), /눌러 주세요/);
  assert.match(matchSay({ state: "ambiguous", n: 3, working: true }), /찾고 있어요/);
  assert.match(matchSay({ state: "ambiguous", n: 3, dirty: true, picked: 1 }), /2번/);
  assert.match(matchSay({ state: "found", dirty: true }), /이 자리로 맞추기/);
});

test("후보가 더 있으면 몇 곳이라고 세지 않는다", () => {
  assert.match(matchSay({ state: "ambiguous", n: 12, shown: 4, tap: true }), /여러 곳/);
  assert.doesNotMatch(matchSay({ state: "ambiguous", n: 12, shown: 4, tap: true }), /12/);
});

test("후보는 둘 이상일 때만 번호로 보여 준다", () => {
  assert.deepEqual(shownCandidates(null), []);
  assert.deepEqual(shownCandidates({ candidates: [cand(1)] }), []);
  assert.equal(shownCandidates({ candidates: [cand(1), cand(2)] }).length, 2);
});

test("후보를 고르면 그 자리로 옮긴다 (저장은 사람이 눌러야)", () => {
  assert.deepEqual(placeOf(cand(7.3)), { rot_deg: 90, scale: 1, tx: 7.3, ty: -2.1, found: true, auto: false });
});

test("짚은 점은 도면 좌표 m로 보낸다 (반경은 서버 기본값)", () => {
  assert.deepEqual(tapBody([5.50049, 1.49951]), { at: [5.5, 1.5] });
});

test("올린 뒤 알림: 여러 곳이면 고르라고, 없으면 놓으라고 말한다", () => {
  assert.match(missSentence({ status: "ambiguous" }), /여러 곳/);
  assert.match(missSentence({ status: "none" }), /찾지 못했어요/);
  assert.match(missSentence(null), /찾지 못했어요/);
});

test("한 곳인데 방향만 못 가린 결과(확인 필요 + 후보 여럿)는 1번이 놓인 채로 번호를 보여 준다", () => {
  const two = { status: "unsure", candidates: [{ rot_deg: 0 }, { rot_deg: 180 }] };
  assert.equal(startPick("unsure", two), 0);
  assert.equal(startPick("ambiguous", two), 0);
  assert.equal(startPick("unsure", { status: "unsure", candidates: [{ rot_deg: 0 }] }), null); // 후보가 하나면 번호가 없다
  assert.equal(startPick("manual", two), null);                                                 // 사람이 직접 맞춘 자리는 후보가 아니다
  assert.equal(startPick("found", two), null);
  const say = matchSay({ state: "unsure", n: 2, shown: 2, tap: true, picked: 0 });
  assert.match(say, /여기로 보여요/);
  assert.match(say, /다른 번호/);
  assert.match(say, /이 자리로 맞추기/);
  assert.doesNotMatch(matchSay({ state: "unsure", n: 1, shown: 0, tap: true }), /번호/);
});

test("번호 동그라미: 가운데가 겹치는 후보(같은 곳, 방향만 다름)는 옆으로 나란히 놓는다", () => {
  const at = (x, y) => ({ center: [x, y] });
  // 떨어져 있으면 스캔 가운데 그대로
  assert.deepEqual(badgeSpots([at(1, 1), at(5, 1)], 0.5), [[1, 1], [5, 1]]);
  // 같은 가운데 둘: 가운데를 사이에 두고 양옆으로
  assert.deepEqual(badgeSpots([at(2, 3), at(2, 3)], 0.5), [[1.75, 3], [2.25, 3]]);
  // 셋이 겹치고 하나는 따로: 겹친 것끼리만 벌린다 (번호 차례가 왼쪽부터)
  assert.deepEqual(badgeSpots([at(2, 3), at(6, 3), at(2.1, 3), at(2, 3.1)], 0.4), [[1.6, 3], [6, 3], [2, 3], [2.4, 3]]);
  assert.deepEqual(badgeSpots([], 0.5), []);
});

test("치수 숫자를 확인하지 못한 도면은 크기 손잡이를 보이고, 문장이 크기를 맞추라고 말한다", () => {
  assert.equal(canResize({ scale_from: "dimensions", dims_checked: true }), false);
  assert.equal(canResize({ scale_from: "dimensions" }), false);                       // 이 표시가 없던 때 올린 도면
  assert.equal(canResize({ scale_from: "dimensions", dims_checked: false }), true);
  assert.equal(canResize({ scale_from: "door_width" }), true);
  assert.equal(dimsUnchecked({ scale_from: "door_width", dims_checked: false }), false); // 치수 없는 도면은 원래 어림이다
  assert.equal(dimsUnchecked({ scale_from: "dimensions", dims_checked: false }), true);
  assert.match(missSentence({ status: "ambiguous" }, true), /치수를 확인하지 못했어요.*크기/);
  assert.match(missSentence({ status: "none" }, true), /치수를 확인하지 못했어요.*크기/);
  assert.match(matchSay({ state: "none", tap: true, unchecked: true }), /네모 손잡이로 크기/);
  assert.match(matchSay({ state: "ambiguous", n: 2, shown: 2, tap: true, unchecked: true }), /네모 손잡이로 크기/);
  assert.doesNotMatch(matchSay({ state: "ambiguous", n: 2, shown: 2, tap: true }), /네모 손잡이/);
  assert.equal(sizeNote({ scale_from: "dimensions", applied: { size: "plan" } }), "");
  assert.match(sizeNote({ scale_from: "dimensions", applied: { size: "scan" } }), /치수를 확인하지 못해 크기는 스캔/);
  assert.match(sizeNote({ scale_from: "door_width", applied: { size: "scan" } }), /치수가 없어 크기는 스캔/);
});
