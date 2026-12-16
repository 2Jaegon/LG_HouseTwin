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

// 지예 (12-16): 누른 자리로 벽이 옮겨지는 게 불편하다. 옮기기는 잡고 끌 때만 (12-11 '누르면 그리로'를 뒤집음)
test("벽 고치기 중 바닥을 눌러도 벽은 옮겨지지 않는다 (닫지도 않는다)", () => {
  const click = line('if (wallMove) {');
  assert.match(click, /moveWallHandlers\.pick\?\.\(hit\.id, hit\.opening\)/);
  assert.doesNotMatch(click, /moveWallHandlers\.to\(/);
  assert.doesNotMatch(click, /set\(false\)/);
  assert.doesNotMatch(src, /^\s{4}to: \(p\) => \{/m);
});

test("고른 채 다른 벽을 누르면 그 벽을 고르기만 한다 (그 줄로 옮기지 않는다)", () => {
  const pick = src.slice(src.indexOf("    pick: (id, opId) => {"), src.indexOf("    hover: (p) => {"));
  assert.ok(pick.length > 0);
  assert.doesNotMatch(pick, /moveTo\(/);
  assert.doesNotMatch(pick, /moveTarget\(/);
});

test("마우스를 올리면 '누르면 옮겨요'가 아니라 끌어서 옮긴다고 알려 준다", () => {
  assert.match(line('onWallHover:'), /hoverWallId = id/);
  assert.match(line('onHover: (p'), /moveWallHandlers\.hover/);
  assert.doesNotMatch(src, /누르면 여기로 옮겨요/);
  assert.doesNotMatch(src, /옮길 자리\(나란한 벽이나 바닥\)를 누르면/);
  assert.match(line('const PICKED_HINT = '), /끌면/);
});

test("벽 카드: '옮기기' 아래 '바깥쪽으로'와 '단면' 아래 '벽 높이' 글은 보이지 않는다 (읽어 주기 이름만)", () => {
  assert.doesNotMatch(src, /class="sz-f">바깥쪽으로</);
  assert.doesNotMatch(src, /wsRow\("h", "벽 높이"/);
});

test("벽 고치기 중에는 3D 위 안내 한 줄이 보인다 (평소엔 숨김)", () => {
  const css = fs.readFileSync(new URL('../../apps/web/studio.css', import.meta.url), 'utf8');
  assert.match(css, /\.studio:not\(\.app\)\.wall-sel \.canvas \.hint:not\(:empty\) \{ display: block; \}/);
});

test("마우스를 올려도 고른 벽이 따라오지 않는다 (지예 12-11: 안내 글만, 옮기기는 끌 때)", () => {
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

// 지예 (12-16): 놓인 것 옮기기는 잡고 끌기가 기본. 공유기도 누르면 들리던 것을 끌어 옮기기로
test("공유기는 누르기만으로 들지 않고, 누른 채 끌면 잡혀 따라온다", () => {
  assert.doesNotMatch(line('if (hit?.type === "router")'), /pickUp\(/);
  assert.match(line('onGrab: (hit, point) => {') + src.slice(src.indexOf('onGrab: (hit, point) => {'), src.indexOf('onGrab: (hit, point) => {') + 200), /hit\.type === "router"\) \{ pickUp\(hit, point\)/);
  assert.match(line('&& (hit.type === "router" ||'), /isLocked/);
  const viewer = fs.readFileSync(new URL('../../apps/web/js/viewer.js', import.meta.url), 'utf8');
  assert.match(viewer, /hit\?\.type === "router"\) && handlers\.canGrab\?\.\(hit\)/);
});

// 지예 (12-16, 집도면+스캔): 벽 고치기·벽 수정하기에서 여전히 문·창이 골라지는 것 같았다.
// 평면도에서 그려진 문짝·여는 호를 눌러도 그 문의 벽, 벽 카드 단면의 문·창은 눌리는 것처럼 보이지 않게
const css = (f) => fs.readFileSync(new URL(`../../apps/web/${f}`, import.meta.url), 'utf8').replace(/\r\n/g, '\n');

test("벽을 고르는 동안 평면도의 문짝·여는 호 안을 눌러도 문 묶음(data-op)으로 잡혀 그 벽이 된다", () => {
  assert.match(src, /svg\.classList\.toggle\("wall-pick", !!\(wallMove \|\| wallPicking\)\)/);
  assert.match(css('style.css'), /\.plan\.wall-pick \[data-op\] \.swing \{[^}]*pointer-events: all/);
  assert.match(css('style.css'), /\.plan\.wall-pick :is\(\[data-obj\], \[data-pl\]\) \{ pointer-events: none; \}/); // 휴대폰: 가구가 문짝 위를 먼저 잡지 않게
});

test("벽 카드 단면의 문·창은 그림만: 손가락 모양·올렸을 때 색이 없다", () => {
  const s = css('studio.css');
  assert.match(s, /\.ws-svg \.ws-op \{[^}]*pointer-events: none/);
  assert.doesNotMatch(s, /\.ws-svg \.ws-op \{[^}]*cursor: pointer/);
  assert.doesNotMatch(s, /\.ws-svg \.ws-op:hover/);
});

// 지예 (12-16): 벽 제거에서 문·창이 달린 벽을 누르면(어디를 누르든) 벽/창1/문1 … 중 지울 것을 고른다 (3D·평면도 모두)
test("벽 제거는 3D·평면도 모두 removeAt으로: 그 벽에 문·창이 있으면 목록 메뉴, 없으면 바로 벽", () => {
  assert.match(line('if (wallPicking) { if (hit?.type === "wall")'), /removeAt\(hit\.id, hit\.opening, event\)/);
  assert.match(line('if (wallPicking) { if (wallHit)'), /removeAt\(wallHit, opHit\?\.opening_id, e\)/);
  assert.match(src, /wallPicking = on;\n    viewer\.setWallPick\(on\);\n    document\.getElementById\("plan"\)\?\.classList\.toggle\("wall-pick", !!\(wallMove \|\| on\)\)/); // 벽 제거를 켜자마자 평면도 문짝·호도 눌린다
  assert.match(src, /removeAt = async \(wid, opId, ev\) => \{[\s\S]{0,400}o\.wall_id === wid[\s\S]{0,900}askRemove\(\{ x: ev\.clientX, y: ev\.clientY, items: removeItems\(/);
  assert.match(src, /const removeOpening = guard\(async \(op\) => \{[\s\S]{0,200}openings\/\$\{op\.opening_id\}\/hidden`, \{ hidden: true \}\)[\s\S]{0,80}remember\(\{ kind: "winShow"/);
});
