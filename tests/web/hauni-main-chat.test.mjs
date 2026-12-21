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
  return vm.runInNewContext(`${remodel.slice(start, end + 5)};${name}`, env);
}

test('a main typed design request goes to the model before any legacy automatic opening', async () => {
  const requests = [], replies = [], wait = { innerHTML: '' };
  const ask = editorFunction('ask', {
    botForm: { dataset: {} }, bot: { classList: { add() {}, remove() {} } }, botLog: {},
    aimAt: {}, runEd: null, cabSession: { wall_id: 'w1' }, mainFocus: { hash: '1ac0b' },
    mainApplying: false, mainPreviousTurn: 'previous', mainTurnNumber: 1,
    say: () => wait, esc: String, DOTS: '…', project: { version: 5 }, studio: { isConnected: true }, photoEpoch: 0,
    readMainContext: () => ({ drafts: [{ zone_id: 'kitchen', appliances_confirmed: true }] }),
    kit: { active: () => false }, lastCombos: null, pid: 'copy', waitingPhoto: null,
    openHauniDesign: () => assert.fail('legacy keyword route bypassed the model'),
    post: async (_url, body) => { requests.push(body); return { type: 'main_hauni', status: 'design_handoff', stage: 'construction' }; },
    showMainReply: async (_wait, reply) => replies.push(reply),
  });
  await ask('주방을 리모델링 설계하고 싶어요', null, {}, null, null, true);
  assert.equal(requests[0].main_chat.previous_turn, 'previous');
  assert.equal(requests[0].main_chat.focus_hash, '1ac0b');
  assert.equal(requests[0].main_chat.current_combo_count, undefined);
  assert.equal(requests[0].cab, undefined);
  assert.equal(requests[0].main_chat.drafts[0].appliances_confirmed, true);
  assert.equal(replies[0].stage, 'construction');
});

test('the main arrow selects one individual placement without inserting a house hash into the text', () => {
  const env = {
    aimPick: null, mainApplying: false, botPhoto: null, runEd: null,
    aimBtn: { setAttribute() {} }, studio: { classList: { add() {} } }, viewer: { setAimWalls() {} },
    document: { addEventListener() {} }, aimEsc() {}, setHint() {}, syncZones() {}, stopAim() {},
    aimSet: () => assert.fail('the main pointer must not select a group'),
    aimTarget: hit => [hit.type, hit.id], hashOf: (kind, id) => `${kind}-${id}`,
    aimLabel: () => '놓은 의자', setMainFocus: focus => { env.focus = focus; },
  };
  const start = remodel.indexOf('\n  aimBtn.onclick =');
  const end = remodel.indexOf('\n  };', start);
  vm.runInNewContext(remodel.slice(start, end + 5), env);
  env.aimBtn.onclick();
  env.aimPick({ type: 'placement', id: 'chair-in-group' });
  assert.equal(env.focus.hash, 'placement-chair-in-group');
  assert.equal(env.focus.label, '놓은 의자');
});

test('reference photos from file, paste or drop are accepted only in the design editor', async () => {
  const shown = [], messages = [];
  const file = { name: 'reference.jpg' };
  const env = {
    runEd: null, photoLoad: 0, photoEpoch: 0, toast: m => messages.push(m),
    shrinkPhoto: async () => 'data:image/jpeg;base64,fixture', setPhoto: (url, original) => shown.push([url, original]),
    botIn: { focus() {} },
  };
  const take = editorFunction('takePhoto', env);
  await take(file);
  assert.match(messages[0], /하우니와 설계하기/);
  assert.deepEqual(shown, []);
  env.runEd = { hauni: () => true };
  await take(file);
  assert.deepEqual(shown, [['data:image/jpeg;base64,fixture', file]]);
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
    OPT_SHORT: editorFunction('OPT_SHORT', {}), openDetail: sku => opened.push(sku),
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
