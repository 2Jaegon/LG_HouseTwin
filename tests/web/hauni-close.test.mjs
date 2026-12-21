// 하우니와 설계하기 닫기: 어느 X로 닫든 모드 전체(왼쪽 설계 판 + 오른쪽 하우니 칸)가 같이 끝나야 한다
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';

const read = (p) => fs.readFileSync(new URL(p, import.meta.url), 'utf8').replace(/\r\n/g, '\n');
const remodel = read('../../apps/web/js/remodel.js');
const wallrun = read('../../apps/web/js/wallrun.js');
const lineOf = (src, start) => { const i = src.indexOf(start); assert.ok(i >= 0, start); return src.slice(i, src.indexOf('\n', src.indexOf('};', i))); };

function classes(init) {
  const s = new Set(init);
  return { contains: (c) => s.has(c), add: (...c) => c.forEach((x) => s.add(x)), remove: (...c) => c.forEach((x) => s.delete(x)), toggle: (c, on) => (on ? s.add(c) : s.delete(c)), has: (c) => s.has(c) };
}

function runEndRun({ markWallThrows = false } = {}) {
  const studio = { classList: classes(['studio', 'run-on', 'hd-on', 'hd-chat']) };
  const removed = [];
  const botOpen = { classList: classes(['bot', 'open']) };
  let designTextCleared = false;
  const scope = {
    studio, runEd: {}, realState: {}, clearDesignTextTurn: () => { designTextCleared = true; },
    viewer: { setCabInside: () => {}, markWall: () => { if (markWallThrows) throw new TypeError("Cannot read properties of undefined (reading 'update')"); } },
    document: { getElementById: (id) => (id === 'bot' ? botOpen : id === 'hdToggle' ? { remove: () => removed.push(id) } : id === 'botClose' ? { click: () => botOpen.classList.remove('open') } : null) },
    syncHauniPrompt: () => {}, setHint: () => {}, syncUndo: () => {},
  };
  const src = lineOf(remodel, 'const endRun = () =>').replace('const endRun', 'endRun');
  try { vm.runInNewContext(`var endRun;${src}\nendRun();`, scope); } catch { /* 3D 쪽 오류가 나도 */ }
  return { studio, removed, botOpen, scope, designTextCleared };
}

test('설계 판을 닫으면 3D 표시 정리가 실패해도 하우니 모드 표시는 모두 풀린다', () => {
  const { studio, removed, botOpen, scope, designTextCleared } = runEndRun({ markWallThrows: true });
  for (const c of ['run-on', 'hd-on', 'hd-chat']) assert.equal(studio.classList.has(c), false, c);
  assert.deepEqual(removed, ['hdToggle']);
  assert.equal(botOpen.classList.has('open'), false, '같이 연 대화창도 닫힌다');
  assert.equal(scope.runEd, null);
  assert.equal(designTextCleared, true);
});

test('설계 판 restore는 다시 그리기가 실패해도 모드를 끝낸다', () => {
  const src = lineOf(remodel, 'restore: (end) =>');
  assert.match(src, /finally\s*\{\s*if \(end\) endRun\(\)/);
});

test('하우니 모드에서 오른쪽 대화창 X·Esc는 대화창만이 아니라 모드 전체를 닫는다', () => {
  const calls = [];
  const studio = { classList: classes(['studio', 'run-on', 'hd-on']) };
  const scope = { studio, runEd: { requestClose: () => calls.push('requestClose') }, openBot: (o) => calls.push(['openBot', o]), botBtn: { focus: () => {} } };
  const src = lineOf(remodel, 'const closeBot = () =>');
  vm.runInNewContext(`${src}\ncloseBot();`, scope);
  assert.deepEqual(calls, ['requestClose']);
  studio.classList.remove('hd-on');
  calls.length = 0;
  vm.runInNewContext(`${src}\ncloseBot();`, { ...scope });
  assert.deepEqual(calls, [['openBot', false]], '평소에는 대화창만 닫는다');
  assert.match(remodel, /getElementById\("botClose"\)\.onclick = closeBot/);
  assert.match(remodel, /e\.key === "Escape"\) \{ e\.stopPropagation\(\); closeBot\(\)/);
});

test('설계 판 머리: 접기 다음 맨 끝에 닫기 X 하나, 화면 읽기 이름이 있다', () => {
  const head = wallrun.slice(wallrun.indexOf('<div class="re-headbtn">'), wallrun.indexOf('</div></div>', wallrun.indexOf('<div class="re-headbtn">')));
  assert.ok(head.indexOf('id="reFold"') < head.indexOf('id="reCancel"'), 'X가 맨 끝');
  assert.match(head, /id="reCancel"[^>]*aria-label="[^"]*닫기"/);
  assert.match(wallrun, /requestClose: askClose/, '바깥 X도 같은 닫기 확인을 쓴다');
});

test('설계 판 X: 저장 안 한 변경 물음은 판을 아래로 내려 둔 채 눌러도 보이게 맨 위로 올리고 저장하고 닫기에 포커스', () => {
  let focused = null;
  const st = { writing: false, dirty: true, pending: null, folded: true, leaving: false };
  const mount = { scrollTop: 480, querySelector: (s) => (s === '#reLeaveSave' ? { focus: () => { focused = s; } } : null) };
  const scope = { closed: false, st, mount, onlyProposal: () => false, render: () => {}, close: () => assert.fail('묻지 않고 닫으면 안 된다'), dropPending: () => {} };
  vm.runInNewContext(`${lineOf(wallrun, 'const askClose = () =>')}\naskClose();`, scope);
  assert.equal(st.leaving, true, '저장 안 한 변경은 그대로 묻는다');
  assert.equal(mount.scrollTop, 0, '물음 줄이 판 맨 위(머리 바로 아래)에 보인다');
  assert.equal(focused, '#reLeaveSave');
});
