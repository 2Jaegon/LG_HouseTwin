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

test("창·문은 벽 고치기 카드가 아니라 따로 된 창·문 카드 (지예 12-16: 벽 고치기에 넣지 말고 따로)", () => {
  assert.match(src, /if \(opk\) \{ opCard\(box\); return; \}/);
  const wall = src.slice(src.indexOf("    card: (box) => {"), src.indexOf("  const opCard = (box) => {"));
  for (const bad of ["op-only", "wmDoor", "data-wm-win", "wmOpGone", "wmOpDoor", "data-wm-flip", "이 벽에 창·문 넣기"]) assert.ok(!wall.includes(bad), bad);
  const css = fs.readFileSync(new URL("../../apps/web/studio.css", import.meta.url), "utf8");
  assert.doesNotMatch(css, /\.op-only/);
});

test("창·문 카드는 벽 정보 없이 넣을 창·문 목록부터 (가전·가구 배치처럼 골라서 벽에 놓기)", () => {
  const op = src.slice(src.indexOf("  const opCard = (box) => {"), src.indexOf("  moveWallHandlers = {"));
  assert.ok(op.length > 100);
  assert.match(op, /WIN_PRESETS\.map/);
  assert.match(op, /data-op-arm="\$\{k\}"/);
  assert.match(op, /tile\("door", "문"/);
  assert.doesNotMatch(op, /두께/);
  assert.doesNotMatch(op, /평면도에서 고치기/);
});

test("창·문 모드에서는 벽에 색을 입히지 않는다 (벽 고치기처럼 보이지 않게). 놓을 창·문을 든 동안만 가리킨 벽을 옅게", () => {
  assert.match(src, /viewer\.setWallPick\(!!on, kind === "op" \? false : "one"\)/);
  assert.match(src, /viewer\.setWallPick\(true, wallMove\.arm \? "one" : false\)/);
});

test("든 창·문은 마우스가 가리키는 벽 자리를 따라오고, 누르면 그 자리에 들어간다", () => {
  assert.match(src, /onSurface: \(\) => \(wallMove\?\.arm \? "wall" :/);
  assert.match(src, /hangPoint: \(o, d, p, free\) => \{ if \(wallMove\?\.arm\) \{ opGhost\(o, d\); return p; \}/);
  assert.match(src, /newOpeningAt\(/);
  assert.match(src, /placeOpening\(w, wallMove\.ghost\?\.wall === id \? wallMove\.ghost\.off : null\)/);
  assert.match(src, /\.\.\.\(off != null \? \{ offset_m: off \} : \{\}\)/);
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
  const drag = src.slice(src.indexOf("    onOpeningDrag: (id, dt, o) => {"), src.indexOf("    edgeDrag: (key, k, mmv, fine) =>"));
  assert.match(drag, /slideShow\(/);
  assert.doesNotMatch(drag, /selOp/);
});

test("창·문 모드에서 창·문을 누르면 그 창·문, 든 것이 있으면 누른 벽에 넣기, 벽 고치기에서는 벽만 (3D·평면도)", () => {
  assert.match(line("if (wallMove) { if (hit?.type"), /moveWallHandlers\.pick\?\.\(hit\.id, hit\.opening\)/);
  assert.match(src, /if \(wallMove\.kind === "op"\) \{ opPick\(id, opId\); return true; \}/);
  assert.match(src, /if \(wallMove\.kind === "op"\) \{ moveWallHandlers\.pick\(wallHit, opHit\?\.opening_id\); if \(opHit\) startOpDrag\(e, opHit\); return; \}/);
});

test("평면도에서 평소에 창·문을 누르면 고르거나 끌지 않는다", () => {
  assert.doesNotMatch(src, /selOp = opHit\.opening_id/);
});

test("방향키로 창·문 옮기기는 창·문 모드에서 고른 창·문", () => {
  assert.match(line("const opDir ="), /wallMove\?\.op/);
});

test("고른 창·문은 한 카드 안에서 '위치 조정'·'디자인' 탭으로 오가고, 맨 아래 삭제 버튼 (지예 12-16)", () => {
  const op = src.slice(src.indexOf("  const opCard = (box) => {"), src.indexOf("  moveWallHandlers = {"));
  assert.match(op, /role="tablist"/);
  assert.match(op, /\["pos", "위치 조정"[^\]]*\], \["design", "디자인"\], \["add", "더 넣기"/); // 12-17: 더 넣기도 탭
  assert.match(op, /wallMove\.tab/);
  assert.match(op, /<button class="danger[^"]*" id="wmOpGone">삭제<\/button>/);
  assert.doesNotMatch(op, /없애기<\/button>/);
  assert.doesNotMatch(src, /id="wmOpDoor"/); // 문 디자인은 따로 창을 띄우지 않고 디자인 탭 안에
  assert.match(op, /data-wm-flip=/); // 안팎·경첩은 위치 조정 탭
  assert.match(op, /data-wm-style=/); // 창 종류는 디자인 탭
});

test("위치 조정 탭: 문·창 그림 위에 폭, 옆에 높이 칸. 3D에서 끌면 숫자도 같이 바뀐다 (슬라이더 없이)", () => {
  const op = src.slice(src.indexOf("  const opCard = (box) => {"), src.indexOf("  moveWallHandlers = {"));
  assert.match(op, /class="op-fig"/);
  assert.match(op, /cell\("w", "폭"\)[\s\S]*class="op-shape[\s\S]*cell\("h", "높이"\)/);
  assert.match(op, /onInput: \(e\) => \{ cur = e; shape\(e\); \}/);
});

test("문 디자인은 같은 카드의 디자인 탭 안에 그린다 (오른쪽 판 전체를 문 패널로 바꾸지 않는다)", () => {
  const op = src.slice(src.indexOf("  const opCard = (box) => {"), src.indexOf("  moveWallHandlers = {"));
  assert.match(op, /openingDoors\.panel\(box\.querySelector\("#opDesign"\), \{ embed: true \}\)/);
  assert.match(src, /if \(openingDoors\?\.active\(\) && wallMove\?\.kind !== "op"\) \{/);
  assert.match(doors, /panel = \(box, \{ embed = false \} = \{\}\) =>/);
  assert.match(doors, /embed \? "" : `<div class="dr-row"/);
});

test("새로 넣은 창·문은 바로 골라진다 (테두리로 크기, 가운데를 끌어 자리)", () => {
  assert.doesNotMatch(src, /selOp = r\.opening_id/);
  assert.equal((src.match(/wallMove\.op = r\.opening_id/g) || []).length, 1);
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

test("창·문 자리 계산은 모두 지운 창·문을 뺀 목록으로 (지예 12-22: 지운 창 자리에 새 창이 안 놓였다)", () => {
  assert.match(src, /const liveOps = \(\) => shownOpenings\(room\.openings, project\.scene_state\.hidden_openings\)/);
  for (const f of ["newOpeningAt", "slideOpening", "openingSpan"]) {
    const calls = src.split(`${f}(`).slice(1);
    assert.ok(calls.length, f);
    for (const c of calls) assert.doesNotMatch(c.slice(0, c.indexOf(";")), /room\.openings/, f);
  }
  assert.match(src.slice(src.indexOf("const opPick = (id, opId) =>"), src.indexOf("let opFrame = null")), /if \(opId && liveOps\(\)\.some/); // 지운 창을 눌러 고르지 않는다
});

test("창·문을 끌다가 다른 벽 위에 놓으면 그 벽으로 옮긴다 (지예 12-16: 옆벽 문이 앞뒤로만 움직였다)", () => {
  const viewer = read("viewer.js");
  assert.match(viewer, /const opHop = \(e\) =>/);
  assert.match(viewer, /handlers\.onOpeningDrag\?\.\(opDrag\.id, t == null \|\| t === false \? null : t - opDrag\.t0, \{ fine: e\.shiftKey, \.\.\.opHop\(e\) \}\)/);
  assert.match(src, /const hopShow = /);
  assert.match(src, /wall_id: hop\.wall/);
});
