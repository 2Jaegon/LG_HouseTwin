import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import vm from 'node:vm';
import * as guided from '../../apps/web/js/hauniguided.js';

const kitchen = { zone_id: 'kitchen', purpose: 'kitchen' };
const living = { zone_id: 'living', purpose: 'living' };

test('main chat carries each valid saved region including confirmed appliance quantities and design conditions', () => {
  const saved = { v: 2, zone_id: kitchen.zone_id, regions: {
    kitchen: { skus: ['R', 'R'], furniture_review_started: true, furniture_review_step: 'construction', priority: 'flow' },
    living: { no_appliances: true, finish: ['밝은 원목'] },
    deleted: { skus: ['D'] },
  } };
  const rows = guided.mainChatDrafts(saved, [kitchen, living], { zone_id: 'kitchen', skus: ['M'] });
  assert.deepEqual(rows, [
    { zone_id: 'kitchen', active: true, skus: ['R', 'R'], appliances_confirmed: true, furniture_review_started: true, furniture_review_step: 'construction', priority: 'flow' },
    { zone_id: 'living', active: false, skus: [], appliances_confirmed: true, no_appliances: true, finish: ['밝은 원목'] },
  ]);
  assert.deepEqual(saved.regions.kitchen.skus, ['R', 'R']);
});

test('confirmed shared appliance selection stays in its identified region', () => {
  const shared = { zone_id: kitchen.zone_id, skus: ['R'] };
  const rows = guided.mainChatDrafts({ v: 2, zone_id: 'living', regions: {} }, [kitchen, living], shared);
  assert.deepEqual(rows[0], { zone_id: 'living', active: true, skus: [], appliances_confirmed: false });
  assert.deepEqual(rows[1], { zone_id: 'kitchen', active: false, skus: ['R'], appliances_confirmed: true });
});

test('a kept-appliance-only region carries live saved placements and registered owned IDs', () => {
  const saved = { v: 2, zone_id: kitchen.zone_id, regions: {
    kitchen: { pickMode: 'keep', keepExisting: true, existing: { left: { mode: 'keep' }, deleted: { mode: 'keep' } } },
  } };
  const rows = guided.mainChatDrafts(saved, [kitchen, living], null, () => ({ placed: ['left', 'other'], owned: ['owned'] }));
  assert.deepEqual(rows, [{ zone_id: 'kitchen', active: true, skus: [], appliances_confirmed: true, existing_ids: ['left', 'owned'] }]);
});

test('handoff advances to the saved construction stage rather than repeating confirmed appliance selection', () => {
  const flow = { zone: kitchen, hauni: true, areaFirst: true, scope: 'kitchen', furniture_review_started: true, furniture_review_step: 'construction' };
  assert.equal(guided.safeHandoffStage(flow, 'appliances', true, true), 'construction');
  assert.equal(guided.safeHandoffStage(flow, 'preview', true, true), 'construction');
  assert.equal(guided.safeHandoffStage({ ...flow, construction: 'furniture', furniture_review_step: 'finish' }, 'preview', true, true), 'preview');
});

test('handoff uses the existing required stage when the requested stage would skip an unconfirmed dependency', () => {
  const flow = { zone: kitchen, hauni: true, areaFirst: true, scope: 'kitchen' };
  assert.equal(guided.safeHandoffStage(flow, 'preview', false, false), 'appliances');
  assert.equal(guided.safeHandoffStage({ ...flow, needs_wall: true }, 'preview', true, true), 'wall');
  assert.equal(guided.safeHandoffStage({ ...flow, zone: null }, 'preview', false, false), 'area');
  assert.equal(guided.safeHandoffStage(flow, 'appliances', true, true), 'furniture');
  assert.equal(guided.safeHandoffStage({ ...flow, zone: living }, 'finish', false, false), 'finish');
});

const remodel = readFileSync(new URL('../../apps/web/js/remodel.js', import.meta.url), 'utf8');

function editorFunction(name, env) {
  const start = remodel.indexOf(`\n  const ${name} =`);
  const end = remodel.indexOf('\n  };', start);
  return vm.runInNewContext(`${remodel.slice(start, end + 5)};${name}`, {
    scopeOf: async () => ({ ok: true }), isOutOfScope: reply => reply?.type === 'out_of_scope', ...env,
  });
}

test('a main typed design request goes to the model before any legacy automatic opening', async () => {
  const requests = [], replies = [], wait = { innerHTML: '' };
  const ask = editorFunction('ask', {
    botForm: { dataset: {} }, bot: { classList: { add() {}, remove() {} } }, botLog: {},
    aimAt: {}, aimKind: {}, runEd: null, cabSession: { wall_id: 'w1' }, mainFocus: { hash: '1ac0b' },
    mainApplying: false, mainPreviousTurn: 'previous', mainTurnNumber: 1,
    say: () => wait, esc: String, DOTS: '…', project: { version: 5 }, studio: { isConnected: true }, photoEpoch: 0,
    readMainContext: () => ({ drafts: [{ zone_id: 'kitchen', appliances_confirmed: true }] }),
    kit: { active: () => false }, lastCombos: null, pid: 'copy', waitingPhoto: null,
    openHauniDesign: () => assert.fail('legacy keyword route bypassed the model'),
    clearMainPreview() {},
    post: async (_url, body) => { requests.push(body); return { type: 'main_hauni', status: 'design_handoff', stage: 'construction' }; },
    showMainReply: async (_wait, reply) => replies.push(reply),
  });
  await ask('#1ac0b 주방을 리모델링 설계하고 싶어요', null, {}, null, null, true);
  assert.equal(requests[0].main_chat.previous_turn, 'previous');
  assert.equal(requests[0].main_chat.focus_hash, '1ac0b');
  assert.equal(requests[0].main_chat.current_combo_count, undefined);
  assert.equal(requests[0].cab, undefined);
  assert.equal(requests[0].main_chat.drafts[0].appliances_confirmed, true);
  assert.equal(replies[0].stage, 'construction');
});

test('the main arrow inserts one actual house number for a placed item and skips owned appliances', () => {
  const input = { value: '오른쪽으로 30cm 옮겨 줘', selectionStart: 0, selectionEnd: 0,
    setRangeText(text, from, to) { this.value = this.value.slice(0, from) + text + this.value.slice(to); } };
  const env = {
    aimPick: null, mainApplying: false, botPhoto: null, runEd: null,
    mainFocus: null, botIn: input, plOf: id => ({ sku: 'decor:chair', placement_id: id }), prodOf: () => null,
    homeInfo: { owned: [{ placement_id: 'owned-appliance' }] },
    decorOf: () => ({ group: 'furniture' }),
    aimBtn: { setAttribute() {} }, studio: { classList: { add() {} } }, viewer: { setAimWalls() {} },
    document: { addEventListener() {} }, aimEsc() {}, setHint() {}, syncZones() {}, stopAim() {},
    aimSet: () => assert.fail('the main pointer must not select a group'),
    aimTarget: hit => [hit.type, hit.id], hashOf: () => '1ac0b',
    aimLabel: () => '놓은 의자', setMainFocus: focus => { env.mainFocus = focus; },
  };
  const start = remodel.indexOf('\n  aimBtn.onclick =');
  const end = remodel.indexOf('\n  };', start);
  vm.runInNewContext(remodel.slice(start, end + 5), env);
  env.aimBtn.onclick();
  env.aimPick({ type: 'placement', id: 'owned-appliance' });
  assert.doesNotMatch(input.value, /#/);
  env.aimPick({ type: 'placement', id: 'chair-in-group' });
  assert.equal(env.mainFocus.hash, '1ac0b');
  assert.equal(env.mainFocus.label, '놓은 의자');
  assert.equal(input.value, '#1ac0b 오른쪽으로 30cm 옮겨 줘');
});

// 지예 12-22: 메인 화면 포인터로 아무것도 안 골라진다. 놓은 제품이 없는 집은 벽·창문·영역·스캔 가구가 전부라
// 메인 포인터도 이것들을 고르고(벽은 누른 쪽까지 aimAt에), 놓은 제품만 위처럼 메인 하우니 포커스로 둔다
test('the main arrow also picks walls and scanned furniture, and walls are hittable', () => {
  const input = { value: '주방 꾸며 줘', selectionStart: 0, selectionEnd: 0,
    setRangeText(text, from, to) { this.value = this.value.slice(0, from) + text + this.value.slice(to); } };
  const walls = [], toasts = [], hints = [];
  const env = {
    aimPick: null, mainApplying: false, runEd: null, kitReal: null, mainFocus: null, botIn: input, aimAt: {}, aimKind: {},
    aimBtn: { setAttribute() {} }, studio: { classList: { add() {} } }, viewer: { setAimWalls: on => walls.push(on) },
    document: { addEventListener() {} }, aimEsc() {}, setHint: h => hints.push(h), syncZones() {}, stopAim() {},
    toast: m => toasts.push(m), aimSet: () => null,
    aimTarget: (hit, point) => hit ? [hit.type, hit.id] : point ? ['zone', 'z1'] : null,
    hashOf: (kind, id) => ({ 'wall:w4': '2d9ab', 'object:chair': '0c1e3', 'zone:z1': '5f00a' })[`${kind}:${id}`],
    aimLabel: kind => ({ wall: '벽', object: '가구', zone: '주방' })[kind], setMainFocus: () => assert.fail('only placed items become the main focus'),
  };
  const start = remodel.indexOf('\n  aimBtn.onclick =');
  const end = remodel.indexOf('\n  };', start);
  vm.runInNewContext(remodel.slice(start, end + 5), env);
  env.aimBtn.onclick();
  assert.deepEqual(walls, [true]);
  env.aimPick({ type: 'wall', id: 'w4', xz: [1, 2] }, [1, 2.1]);
  assert.equal(input.value, '#2d9ab 주방 꾸며 줘');
  assert.deepEqual(env.aimAt['2d9ab'], [1, 2]);
  env.aimBtn.onclick();
  input.selectionStart = input.selectionEnd = input.value.length;
  env.aimPick({ type: 'object', id: 'chair' }, [3, 3]);
  assert.match(input.value, /#0c1e3 $/);
  env.aimBtn.onclick();
  input.selectionStart = input.selectionEnd = input.value.length;
  env.aimPick(null, [4, 4]);
  assert.match(input.value, /#5f00a $/);
  assert.equal(toasts.length, 3);
  // 무엇을 골랐는지 남긴다: 벽·영역·스캔 가구는 메인 하우니 목록(놓은 것)에 없어 고치기 길로 보낸다
  assert.equal(JSON.stringify(env.aimKind), JSON.stringify({ '2d9ab': 'wall', '0c1e3': 'object', '5f00a': 'zone' }));
});

// 포인터로 고른 벽에 '주방 꾸며 줘'·맞춤장 말은 메인 하우니 모델이 아니라 공간 꾸미기·맞춤장 길(/assist의 aim_at)로 간다
// 지예 12-22: 단어 목록에 없는 말('가구장', 벽지, 창)도 메인 하우니로 새면 "번호로 고른 물건은 지우기, 옮기기, 돌리기…"만 나왔다.
// 그래서 말이 아니라 포인터로 무엇을 골랐는지로 길을 고른다
for (const say of ['#2d9ab 해당 벽을 포함해서 주방 꾸미고 싶어. 현재 배치되어 있는 오브젝트는 제거하고 모두 너의 추천대로 배치해줘',
  '#2d9ab 냉장고장 짜 줘', '#2d9ab 여기에 가구장 넣어 줘', '#2d9ab 창문 제거하고 하나의 통창으로 바꿔 줘', '#2d9ab 벽지 밝게 바꿔 줘']) {
  test(`a pointer wall with kitchen or cabinet words skips the main model: ${say.slice(7, 20)}`, async () => {
    const requests = [], wait = { innerHTML: '' };
    const ask = editorFunction('ask', {
      botForm: { dataset: {} }, bot: { classList: { add() {}, remove() {} } }, botLog: {},
      aimAt: { '2d9ab': [1, 2] }, aimKind: { '2d9ab': 'wall' }, runEd: null, cabSession: null, mainFocus: null,
      mainApplying: false, mainPreviousTurn: null, mainTurnNumber: 1, toast() {},
      say: () => wait, esc: String, DOTS: '…', project: { version: 5 }, studio: { isConnected: true }, photoEpoch: 0,
      readMainContext: () => ({ drafts: [] }), kit: { active: () => false }, lastCombos: null, pid: 'p', waitingPhoto: null,
      openHauniDesign: () => assert.fail('the pointer wall flow must not open the design editor'),
      post: async (_url, body) => { requests.push(body); throw new Error('stop after the request'); },
      showMainReply: async () => assert.fail('not a main model reply'),
    });
    await ask(say, null, {}, null, null, true);
    assert.equal(requests.length, 1);
    assert.equal(requests[0].main_chat, undefined);
    assert.equal(JSON.stringify(requests[0].aim_at), JSON.stringify({ '2d9ab': [1, 2] })); // vm 안에서 만든 객체라 값으로 비교
  });
}

// 바닥(영역)·스캔 가구를 고른 말도 메인 하우니 목록에 없는 대상이라 고치기 길로 (영역 벽지, 스캔 가구 치우기)
for (const [say, kind] of [['#5f00a 벽지 따뜻하게 바꿔 줘', 'zone'], ['#0c1e3 치워 줘', 'object']]) {
  test(`a pointer ${kind} skips the main model`, async () => {
    const requests = [], wait = { innerHTML: '' };
    const ask = editorFunction('ask', {
      botForm: { dataset: {} }, bot: { classList: { add() {}, remove() {} } }, botLog: {},
      aimAt: {}, aimKind: { [say.slice(1, 6)]: kind }, runEd: null, cabSession: null, mainFocus: null,
      mainApplying: false, mainPreviousTurn: null, mainTurnNumber: 1, toast() {},
      say: () => wait, esc: String, DOTS: '…', project: { version: 5 }, studio: { isConnected: true }, photoEpoch: 0,
      readMainContext: () => ({ drafts: [] }), kit: { active: () => false }, lastCombos: null, pid: 'p', waitingPhoto: null,
      openHauniDesign: () => assert.fail('not a design request'),
      post: async (_url, body) => { requests.push(body); throw new Error('stop after the request'); },
      showMainReply: async () => assert.fail('not a main model reply'),
    });
    await ask(say, null, {}, null, null, true);
    assert.equal(requests.length, 1);
    assert.equal(requests[0].main_chat, undefined);
  });
}

test('the main editor and the design editor both accept existing photo attachment sources', async () => {
  const shown = [], messages = [];
  const file = { name: 'reference.jpg' };
  const env = {
    runEd: null, photoLoad: 0, photoEpoch: 0, toast: m => messages.push(m),
    shrinkPhoto: async () => 'data:image/jpeg;base64,fixture', setPhoto: (url, original) => shown.push([url, original]),
    botIn: { focus() {} },
  };
  const take = editorFunction('takePhoto', env);
  await take(file);
  assert.deepEqual(messages, []);
  assert.deepEqual(shown, [['data:image/jpeg;base64,fixture', file]]);
  env.runEd = { hauni: () => true };
  await take(file);
  assert.equal(shown.length, 2);
});

test('main photo-only input reaches the main model without the design parser', async () => {
  const requests = [], wait = { innerHTML: '' };
  const ask = editorFunction('ask', {
    botForm: { dataset: {} }, bot: { classList: { add() {}, remove() {} } }, botLog: {},
    aimAt: {}, runEd: null, mainFocus: null, mainApplying: false, mainPreviousTurn: null, mainTurnNumber: 0,
    say: () => wait, esc: String, DOTS: '…', project: { version: 5 }, studio: { isConnected: true }, photoEpoch: 1,
    readMainContext: () => ({ drafts: [] }), kit: { active: () => false }, pid: 'copy', waitingPhoto: null,
    post: async (_url, request) => { requests.push(request); return { type: 'main_hauni', status: 'preview' }; },
    showMainReply: async () => {}, clearMainPreview() {},
  });
  const photo = 'data:image/jpeg;base64,fixture';
  await ask('', photo, {}, null, null, true);
  assert.equal(requests[0].image, photo);
  assert.equal(requests[0].prompt, '');
  assert.equal(requests[0].main_chat.previous_turn, null);
  assert.equal(requests[0].design, undefined);
});

test('main product search presents verified capacity and opens detail without a placement action', async () => {
  const button = { dataset: { mainProduct: 'R600' } }, opened = [];
  const wait = { innerHTML: '', querySelectorAll: selector => selector === '[data-main-product]' ? [button] : [] };
  const ask = editorFunction('ask', {
    botForm: { dataset: {} }, bot: { classList: { add() {}, remove() {} } }, botLog: {},
    aimAt: {}, runEd: null, mainFocus: null, mainApplying: false, mainPreviousTurn: null, mainTurnNumber: 0,
    say: () => wait, esc: String, DOTS: '…', project: { version: 5 }, studio: { isConnected: true }, photoEpoch: 0,
    readMainContext: () => ({ drafts: [] }), kit: { active: () => false }, pid: 'copy', waitingPhoto: null,
    post: async () => ({ type: 'products', message: '카탈로그에서 찾았어요.', items: [
      { product: { sku: 'R600', name: '냉장고', options: { capacity_l: 601 } } },
    ] }),
    OPT_SHORT: editorFunction('OPT_SHORT', {}), openDetail: sku => opened.push(sku), clearMainPreview() {},
  });
  await ask('600리터대 냉장고 찾기', null, {}, null, null, true);
  assert.match(wait.innerHTML, /R600 · 601L/);
  assert.doesNotMatch(wait.innerHTML, /넣어 보기|data-try/);
  button.onclick();
  assert.deepEqual(opened, ['R600']);
});

test('main edit only posts the server receipt after the explicit confirmation button', async () => {
  const calls = [];
  const buttons = { '[data-main-apply]': {}, '[data-main-cancel]': {} };
  const show = editorFunction('showMainReply', {
    esc: String, pid: 'copy', runEd: null, mainTurnNumber: 1, mainApplying: false, botForm: { dataset: {} },
    post: async (route, body) => { calls.push([route, body.token]); return { changed: true, undo: true, message: '치웠어요.' }; },
    remember: item => calls.push(item.kind), refresh: async () => calls.push('refresh'),
  });
  const wait = { innerHTML: '', dataset: {}, querySelector: selector => buttons[selector] };
  const result = { status: 'edit_confirmation', message: '소파를 치울까요?', edit_action: 'remove',
    turn_token: 'verified-receipt', targets: [{ label: '거실 소파' }] };
  await show(wait, result, { current: () => true });
  assert.match(wait.innerHTML, /거실 소파/);
  buttons['[data-main-cancel]'].onclick();
  assert.deepEqual(calls, []);
  await show(wait, result, { current: () => true });
  await buttons['[data-main-apply]'].onclick();
  assert.deepEqual(calls, [['/api/projects/copy/assist/main/apply', 'verified-receipt'], 'asmUndo', 'refresh']);
});

test('blocked main edits report the preserved target and the actual reason', async () => {
  const show = editorFunction('showMainReply', { esc: String });
  const wait = { innerHTML: '', dataset: {} };
  await show(wait, { status: 'blocked', message: '치울 수 있는 물건이 없어요.',
    warnings: [{ label: '거실 소파', reason: '잠겨 있어요.' }] }, {});
  assert.match(wait.innerHTML, /거실 소파 · 잠겨 있어요/);
  assert.doesNotMatch(wait.innerHTML, /\[object Object\]|data-main-apply/);
});

test('guided appliance removal confirms first and refreshes the scene inside the same draft', async () => {
  const calls = [];
  const buttons = { '[data-main-apply]': {}, '[data-main-cancel]': {} };
  const editor = { skus: ['FRIDGE'], writing: () => false, refreshPlanningContext: () => calls.push('context') };
  const scene = { placements: [] };
  const show = editorFunction('showMainReply', {
    esc: String, pid: 'copy', runEd: editor, mainTurnNumber: 1, mainApplying: false, botForm: { dataset: {} },
    post: async (_path, body) => { calls.push(body.token); return { changed: true, undo: true, scene_state: scene }; },
    remember: item => calls.push(item.kind), refresh: () => assert.fail('saved scene can update the open editor'),
    clearDesignTextTurn: () => calls.push('cancel-preview'), saveRunScene: result => calls.push(result.scene_state),
    draw: () => calls.push('draw'),
  });
  const wait = { innerHTML: '', dataset: {}, querySelector: selector => buttons[selector] };
  await show(wait, { status: 'edit_confirmation', message: '주방 가전을 치울까요?', edit_action: 'bulk_remove',
    bulk_scope: 'appliances', turn_token: 'scoped' }, { guidedEditor: editor, current: () => true });
  assert.match(wait.innerHTML, />가전 치우기</);
  assert.deepEqual(calls, []);
  await buttons['[data-main-apply]'].onclick();
  assert.deepEqual(calls, ['scoped', 'asmUndo', 'cancel-preview', scene, 'context', 'draw']);
  assert.deepEqual(editor.skus, ['FRIDGE']);
});

test('a main 3D preview displays a transient scene and cancels without writing', async () => {
  const shown = [], dismissed = [], posts = [];
  const scene = { placements: [{ placement_id: 'selected' }] };
  const buttons = { '[data-main-apply]': {}, '[data-main-cancel]': {} };
  const show = editorFunction('showMainReply', {
    esc: String, mainTurnNumber: 1, mainApplying: false,
    showMainPreview: (_box, candidate) => { shown.push(candidate); return true; },
    clearMainPreview: box => dismissed.push(box), post: (...args) => posts.push(args),
  });
  const wait = { innerHTML: '', dataset: {}, querySelector: selector => buttons[selector] };
  await show(wait, { status: 'preview', message: '미리보기', scene_state: scene, turn_token: 'server' }, { current: () => true });
  assert.deepEqual(shown, [scene]);
  assert.match(wait.innerHTML, /이대로 바꾸기/);
  buttons['[data-main-cancel]'].onclick();
  assert.deepEqual(dismissed, [wait]);
  assert.deepEqual(posts, []);
});

// 지예 12-22: 하우니가 짠 맞춤장 카드에 '말로도 고쳐요 (예: 상부장 빼 줘)'라고 하는데, 설계 창 옆 대화에서 그렇게 말하면
// 메인 하우니 모델로 가서 "요청을 읽지 못했어요"만 나왔다. 그 벽 설계 창이 열린 동안의 말은 짜던 맞춤장(cab)으로 이어 고친다
test('a typed follow-up while the cabinet plan of that wall is open edits the plan, not the main model', async () => {
  const requests = [], wait = { innerHTML: '' };
  const ask = editorFunction('ask', {
    botForm: { dataset: {} }, bot: { classList: { add() {}, remove() {} } }, botLog: {},
    aimAt: {}, aimKind: {}, runEd: { wallId: () => 'w1', hauni: () => false }, cabSession: { wall_id: 'w1', answers: { fill: 'kitchen' } },
    mainFocus: null, mainApplying: false, mainPreviousTurn: null, mainTurnNumber: 1, toast() {},
    say: () => wait, esc: String, DOTS: '…', project: { version: 5 }, studio: { isConnected: true }, photoEpoch: 0,
    readMainContext: () => ({ drafts: [] }), kit: { active: () => false }, lastCombos: null, pid: 'p', waitingPhoto: null,
    openHauniDesign: () => assert.fail('a cabinet follow-up must not open the design editor'),
    post: async (_url, body) => { requests.push(body); throw new Error('stop after the request'); },
    showMainReply: async () => assert.fail('not a main model reply'),
  });
  await ask('상부장은 빼 줘', null, {}, null, null, true);
  assert.equal(requests.length, 1);
  assert.equal(requests[0].main_chat, undefined);
  assert.equal(requests[0].cab.wall_id, 'w1');
});
