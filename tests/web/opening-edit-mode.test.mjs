// 지예 12-15: 창·문도 벽처럼 '벽 고치기'를 켰을 때만 고친다. 평소 3D·평면도에서 누르거나 끌어도 크기 막대·문 디자인 창이 뜨지 않는다.
// 문 디자인 창도 벽 고치기 카드 안에서 연다. 실행: node --test tests/web/
import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";

const read = (p) => fs.readFileSync(new URL(`../../apps/web/js/${p}`, import.meta.url), "utf8").replace(/\r\n/g, "\n");
const src = read("remodel.js"), doors = read("doors.js");
const line = (needle, s = src) => s.split("\n").find((l) => l.includes(needle)) || "";

test("기본 화면에서 벽·창·문을 눌러도 아무 창(안내 포함)도 안 띄운다 (지예 12-15: 기본 화면은 배치·시뮬레이션만)", () => {
  assert.doesNotMatch(src, /selOp = hit\.id/);
  assert.doesNotMatch(src, /pickedOpening/);
  assert.doesNotMatch(src, /창·문은 위 '벽 고치기'를 켜고 고쳐요/);
  assert.match(src, /else \{ selPl = null; selObj = null; \}\n\s*\/\/ 기본 화면은 배치·시뮬레이션만/);
});

test("위에 '창·문' 모드 버튼이 따로 있고 벽 고치기와 서로 바뀐다", () => {
  assert.match(src, /<button class="furn-btn" id="opFixBtn"[^>]*>창·문<\/button>/);
  assert.match(src, /getElementById\("opFixBtn"\)\.onclick = \(\) => moveWallHandlers\.set\(wallMove\?\.kind !== "op", "op"\)/);
  assert.match(src, /getElementById\("wallFixBtn"\)\.onclick = \(\) => moveWallHandlers\.set\(wallMove\?\.kind !== "wall", "wall"\)/);
  assert.match(src, /wallMove = on \? \{ id: null, d: 0, stop: null, kind \} : null;/);
});

test("벽 고치기 카드에는 창·문 편집이 없고, 창·문 카드에는 벽 옮기기·높이·철거가 없다", () => {
  assert.match(src, /if \(!opk\) wallMove\.op = null;/);
  assert.match(src, /<section class="wm-sec op-only" aria-labelledby="wmWT">/);
  for (const id of ["wmMoveT", "wmRmT"]) assert.match(src, new RegExp(`<section class="wm-sec wall-only" aria-labelledby="${id}">`));
  const css = fs.readFileSync(new URL("../../apps/web/studio.css", import.meta.url), "utf8");
  assert.match(css, /\.wm\.opk \.wall-only, \.wm\.wallk \.op-only \{ display: none; \}/);
});

test("창·문 모드에서는 벽을 옮기지 않는다 (끌기·미리 보기. 바닥 누르기로 옮기는 것은 12-16에 없앰)", () => {
  assert.match(src, /wallDrag: \(id\) => wallMove\?\.kind === "wall" && wallMove\.id === id,/);
  for (const k of ["hover: (p) => {", "drag: (p, o = {}) => {"]) {
    const i = src.indexOf(`    ${k}`);
    assert.ok(i > 0, k);
    assert.match(src.slice(i, i + 200), /wallMove\?\.kind === "wall" && wallMove\.id/);
  }
});

test("창·문 크기 막대(opBar)는 없어졌다. 고치는 곳은 창·문 카드 하나", () => {
  assert.doesNotMatch(src, /const opBar = /);
  assert.doesNotMatch(src, /\bselOp\b/);
});

test("창·문 끌기는 창·문 모드에서 고른 창·문만", () => {
  assert.match(src, /openingDrag: \(id\) => \{[^\n]*\n\s*if \(!wallMove \|\| wallMove\.op !== id\) return null;/);
  assert.match(line("onOpeningDrag:"), /slideShow\(/);
  assert.doesNotMatch(line("onOpeningDrag:"), /selOp/);
});

test("창·문 모드에서 창·문을 누르면 그 벽과 그 창·문, 벽 고치기에서는 벽만 (3D·평면도)", () => {
  assert.match(line("if (wallMove) { if (hit?.type"), /moveWallHandlers\.pick\?\.\(hit\.id, hit\.opening\)/);
  assert.match(src, /pick: \(id, opId\) => \{\n\s*if \(!wallMove[^\n]*\n\s*if \(wallMove\.kind === "op"\) \{[^\n]*\n[^\n]*\n\s*wallMove\.op = opId &&/);
  assert.match(src, /if \(wallMove\.kind === "op"\) \{ moveWallHandlers\.pick\(wallHit, opHit\?\.opening_id\); if \(opHit\) startOpDrag\(e, opHit\); return; \}/);
});

test("평면도에서 평소에 창·문을 누르면 고르거나 끌지 않는다", () => {
  assert.doesNotMatch(src, /selOp = opHit\.opening_id/);
});

test("방향키로 창·문 옮기기는 창·문 모드에서 고른 창·문", () => {
  assert.match(line("const opDir ="), /wallMove\?\.op/);
});

test("창·문 카드에 고른 창·문의 종류·안팎·경첩·없애기·문 디자인이 있다", () => {
  for (const id of ["wmOpGone", "wmOpDoor"]) assert.match(src, new RegExp(`id="${id}"`));
  assert.match(src, /data-wm-flip=/);
  assert.match(src, /data-wm-style=/);
  assert.match(line('$("wmOpDoor")'), /openingDoors\?\.open\(wsSel\.opening_id\)/);
});

test("새로 넣은 창·문은 창·문 카드에서 고른다", () => {
  assert.doesNotMatch(src, /selOp = r\.opening_id/);
  assert.equal((src.match(/wallMove\.op = r\.opening_id/g) || []).length, 2);
});

test("벽 고치기·창·문을 켜고 끌 때 문 디자인 창을 닫는다", () => {
  const set = src.slice(src.indexOf("  moveWallHandlers = {\n"), src.indexOf("    pick: (id"));
  assert.match(set, /openingDoors\.close\(\)/);
});

test("문 디자인 창을 열기만 하면 3D 문은 원래 모양 그대로 (고를 때만 바뀐다)", () => {
  assert.match(doors, /if \(draft && openId\) \{[\s\S]{0,300}if \(!draft\.auto && m && res/);
  assert.match(line("const res = openId && draft", doors), /!draft\.auto/);
});

test("문 디자인 창에서 열림을 움직이면 그때부터 3D에 그 문을 보여 준다 (자동으로 고른 문이어도)", () => {
  assert.match(line("sl.oninput = () =>", doors), /auto: false/);
  assert.match(doors, /draft = \{ \.\.\.draft, state: to, auto: false \}/);
});

test("포켓 안내 글이 새 규칙과 맞다 (확인 전에도 열어 본다)", () => {
  assert.doesNotMatch(doors, /다 채우기 전에는 '설치 보류'예요/);
});
