// 지예 12-15: 창·문도 벽처럼 '벽 고치기'를 켰을 때만 고친다. 평소 3D·평면도에서 누르거나 끌어도 크기 막대·문 디자인 창이 뜨지 않는다.
// 문 디자인 창도 벽 고치기 카드 안에서 연다. 실행: node --test tests/web/
import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";

const read = (p) => fs.readFileSync(new URL(`../../apps/web/js/${p}`, import.meta.url), "utf8").replace(/\r\n/g, "\n");
const src = read("remodel.js"), doors = read("doors.js");
const line = (needle, s = src) => s.split("\n").find((l) => l.includes(needle)) || "";

test("평소 3D에서 창·문을 눌러도 고르지 않고 문 디자인 창도 열지 않는다", () => {
  assert.doesNotMatch(src, /selOp = hit\.id/);
  assert.doesNotMatch(src, /pickedOpening/);
  assert.match(line('hit?.type === "opening" && mode === "move"'), /벽 고치기/); // 대신 어디서 고치는지 알려 준다
});

test("창·문 크기 막대(opBar)는 없어졌다. 고치는 곳은 벽 고치기 카드 하나", () => {
  assert.doesNotMatch(src, /const opBar = /);
  assert.doesNotMatch(src, /\bselOp\b/);
});

test("창·문 끌기는 벽 고치기에서 고른 창·문만", () => {
  assert.match(src, /openingDrag: \(id\) => \{[^\n]*\n\s*if \(!wallMove \|\| wallMove\.op !== id\) return null;/);
  assert.match(line("onOpeningDrag:"), /slideShow\(/);
  assert.doesNotMatch(line("onOpeningDrag:"), /selOp/);
});

test("벽 고치기에서 창·문을 누르면 그 벽과 그 창·문을 같이 고른다 (3D·평면도)", () => {
  assert.match(line("if (wallMove) { if (hit?.type"), /moveWallHandlers\.pick\?\.\(hit\.id, hit\.opening\)/);
  assert.match(src, /pick: \(id, opId\) => \{\n\s*if \(!wallMove[^\n]*\n\s*if \(opId &&/);
  assert.match(src, /if \(opHit\) \{ moveWallHandlers\.pick\(wallHit, opHit\.opening_id\);/);
});

test("평면도에서 평소에 창·문을 누르면 고르거나 끌지 않는다", () => {
  assert.doesNotMatch(src, /selOp = opHit\.opening_id/);
});

test("방향키로 창·문 옮기기는 벽 고치기에서 고른 창·문", () => {
  assert.match(line("const opDir ="), /wallMove\?\.op/);
});

test("벽 고치기 카드에 고른 창·문의 종류·안팎·경첩·없애기·문 디자인이 있다", () => {
  for (const id of ["wmOpGone", "wmOpDoor"]) assert.match(src, new RegExp(`id="${id}"`));
  assert.match(src, /data-wm-flip=/);
  assert.match(src, /data-wm-style=/);
  assert.match(line('$("wmOpDoor")'), /openingDoors\?\.open\(wsSel\.opening_id\)/);
});

test("새로 넣은 창·문은 벽 고치기 카드에서 고른다", () => {
  assert.doesNotMatch(src, /selOp = r\.opening_id/);
  assert.equal((src.match(/wallMove\.op = r\.opening_id/g) || []).length, 2);
});

test("벽 고치기를 켜고 끌 때 문 디자인 창을 닫는다", () => {
  const set = src.slice(src.indexOf("  moveWallHandlers = {\n"), src.indexOf("    pick: (id"));
  assert.match(set, /openingDoors\.close\(\)/);
});

test("문 디자인 창을 열기만 하면 3D 문은 원래 모양 그대로 (고를 때만 바뀐다)", () => {
  assert.match(doors, /if \(draft && openId\) \{[\s\S]{0,300}if \(!draft\.auto && m && res/);
  assert.match(line("const res = openId && draft", doors), /!draft\.auto/);
});
