// 지예: 위 '벽 고치기'를 누르면 2D 평면도 편집으로 넘어간다. 3D 그대로 고치는 게 기본이고, 원하면 평면도로 바꿔 고친다.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';

const src = fs.readFileSync(new URL('../../apps/web/js/remodel.js', import.meta.url), 'utf8').replace(/\r\n/g, '\n');
const line = (needle) => src.split('\n').find((l) => l.includes(needle)) || '';

test("위 '벽 고치기'는 3D 벽 고치기를 켜고 끈다 (평면도 편집을 바로 열지 않는다)", () => {
  const click = line('getElementById("wallFixBtn").onclick');
  assert.match(click, /moveWallHandlers\.set\(/);
  assert.doesNotMatch(click, /openWallCheck/);
});

test("벽 카드의 '평면도에서 고치기'는 벽 고치기를 켠 채 본 화면만 바꾼다 (처음 만들 때 나오는 벽 확인 창을 열지 않는다)", () => {
  assert.match(line('id="wmPlan"'), /"3D에서 고치기" : "평면도에서 고치기"/);
  assert.match(line('const swapEditView = '), /setView\(studio\.dataset\.view === "plan" \? "3d" : "plan"\)/);
  assert.match(line('$("wmPlan").onclick'), /swapEditView/);
  // 벽 확인 창은 막 만든 집 첫 안내의 '벽 수정'(openPlanEdit)에서만 연다 (#201)
  assert.equal(src.match(/openWallCheck\(/g).length, 1);
  assert.match(line('openWallCheck({'), /again: true/);
});

test("'벽 고치기' 버튼은 스캔 집에서도 보인다 (3D 옮기기·높이는 스캔 벽도 된다)", () => {
  assert.doesNotMatch(line('id="wallFixBtn"'), /\shidden>/);
});

// 지예: 옮길 벽을 고르고 어디로 옮길지 누르면 그리로 가야 하는데 아무 일도 없었다 (빈 바닥을 누르면 벽 고치기가 닫혔다)
test("벽 고치기 중 바닥을 누르면 고른 벽을 그 자리로 옮긴다 (닫지 않는다)", () => {
  const click = line('if (wallMove) {');
  assert.match(click, /moveWallHandlers\.to\(/);
  assert.doesNotMatch(click, /set\(false\)/);
});

test("옮길 자리에 마우스를 올리면 미리 보여 준다 (벽·바닥 둘 다)", () => {
  assert.match(line('onWallHover:'), /hoverWallId = id/);
  assert.match(line('onHover: (p'), /moveWallHandlers\.hover/);
  assert.match(src, /moveTarget\(/);
});

test("벽 카드: '옮기기' 아래 '바깥쪽으로'와 '단면' 아래 '벽 높이' 글은 보이지 않는다 (읽어 주기 이름만)", () => {
  assert.doesNotMatch(src, /class="sz-f">바깥쪽으로</);
  assert.doesNotMatch(src, /wsRow\("h", "벽 높이"/);
});

test("벽 고치기 중에는 3D 위 안내 한 줄이 보인다 (평소엔 숨김)", () => {
  const css = fs.readFileSync(new URL('../../apps/web/studio.css', import.meta.url), 'utf8');
  assert.match(css, /\.studio:not\(\.app\)\.wall-sel \.canvas \.hint:not\(:empty\) \{ display: block; \}/);
});

test("마우스를 올려도 고른 벽이 따라오지 않는다 (지예 12-11: 안내 글만, 옮기기는 누를 때)", () => {
  const hover = src.slice(src.indexOf("    hover: (p) => {"), src.indexOf("    drag: (p, o = {}) => {"));
  assert.ok(hover.length > 0);
  assert.doesNotMatch(hover, /showMove\(/);
  assert.match(hover, /setHint\(/);
});

test("벽 카드: 옮길 거리 슬라이더, 벽 길이 양 끝 슬라이더(끝에 붙은 벽을 옮긴다)", () => {
  assert.match(src, /id="wmR"/);
  assert.match(src, /endsHtml\("len", "길이"/);
  assert.match(src, /lengthMove\(w, e, len\[k\]\)/);
});

test("벽 길이 손잡이를 제자리 가까이(1 cm 안) 돌려놓고 놓으면 옮기지 않는다", () => {
  assert.match(src, /if \(Math\.abs\(m\.d\) < 0\.01\) \{/);
});

test("평소에 벽을 눌러도 벽 고치기로 들어가지 않는다 (위 '벽 고치기'를 켰을 때만, 지예 12-11)", () => {
  assert.doesNotMatch(src, /if \(wallHit && wallById\(wallHit\)\) \{ moveWallHandlers\.set\(true\)/);
});

// 지예 (12-15): 본 화면 벽 고치기에 벽 제거가 없다. 고른 벽 카드에서 바로 철거한다 (철거 타일과 같은 removeWall: 숨기기 + 되돌리기)
test("벽 카드에 '이 벽 철거하기'가 있고 removeWall로 그 벽을 숨긴다", () => {
  assert.match(src, /id="wmRemove"[^>]*>이 벽 철거하기</);
  const h = src.slice(src.indexOf('$("wmRemove").onclick'), src.indexOf('$("wmRemove").onclick') + 500);
  assert.match(h, /removeWall\(/);
  assert.match(h, /setWallPick\(true, "one"\)/); // 철거 뒤에도 벽 고치기로 다음 벽을 고른다
});
