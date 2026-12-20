import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import vm from 'node:vm';
import { gapNotes } from '../../apps/web/js/gapnote.js';

const source = readFileSync(new URL('../../apps/web/js/remodel.js', import.meta.url), 'utf8').replace(/\r\n/g, '\n');
const catalog = JSON.parse(readFileSync(new URL('../../data/catalog/products.json', import.meta.url))).products;
const fridge = 'G646GBB031', second = 'T873MEE111', noRule = 'X323MEF';

// Use the editor handlers, a stationary pointer and a controllable pose-check response.
function editor() {
  const pending = [], shown = [], models = [];
  const noop = () => {};
  const ctx = vm.createContext({
    pid: 'test', version: 1, project: {scene_state: {placements: []}}, viewer: {setNeed: noop, held: () => null},
    document: {getElementById: () => ({})}, studio: {isConnected: true},
    armed: null, selPl: null, selObj: null, drag: null, drag3d: null, hovering: true,
    armedYaw: 0, armedVerdict: 'unknown', mode: 'move', wallPicking: false, wallDraw: null,
    armedRouter: false, armedStart: false, lastHover: [1, 1], catalogDraft: null,
    flatSkus: () => ['decor:rug'], hangs: () => false, armedSize: () => [1, 2, 1], snapAt: (_sku, _size, xz, yaw) => ({xz, yaw}),
    slotArg: () => ({slot:false}), syncMode: noop, setHint: noop, renderLib: noop,
    renderAct: noop, renderInspector: noop, renderDecorLib: noop, guideInfo: null, ghost: noop,
    showGaps: r => shown.push(gapNotes(r?.gaps).map(n => n.text)),
    showFollow: (_xz, _yaw, _size, verdict, sku) => models.push({sku, verdict}),
    post: (_url, args) => new Promise(resolve => pending.push({args, resolve})),
  });
  const block = (start, end) => source.slice(source.indexOf(start), source.indexOf(end, source.indexOf(start)));
  vm.runInContext(block('  follow = (p)', '  // ---- 되돌리기') +
    block('  let needKey =', '  const overlays =') + '\nglobalThis.ui = {arm, follow, syncNeed};', ctx);
  function respond(index, top, side) {
    const {args, resolve} = pending[index];
    const rule = catalog.find(p => p.sku === args.sku).clearance_mm;
    const gap = (mm, need) => ({mm, need_mm: need, ok: need == null ? null : mm >= need, kind: 'placement'});
    const gaps = {top: gap(top, rule.top), right: gap(side, rule.side)};
    resolve({pose:args, size_m:[1,2,1], gaps, verdict:gapNotes(gaps).length ? 'no_fit' : 'fit'});
    return new Promise(done => setImmediate(done));
  }
  return {ctx, ui: ctx.ui, pending, respond, shown, models};
}

test('제품 교체 중 늦게 온 냉장고 판정을 새 모델에 칠하지 않는다', async () => {
  const {ui, pending, respond, shown, models} = editor();
  ui.arm(fridge);
  ui.arm(second);
  await respond(0, 0, 0);
  assert.ok(shown.every(notes => !notes.length));
  assert.ok(models.every(m => m.verdict === 'unknown'));
  assert.equal(pending[1].args.sku, second);
  await respond(1, 9, 4);
  assert.deepEqual(shown.at(-1).sort(), ['위 가구와 11 mm 더 띄워야 해요 (현재 9 / 필요 20 mm)', '오른쪽 제품과 46 mm 더 띄워야 해요 (현재 4 / 필요 50 mm)'].sort());
  ui.arm(noRule);
  assert.deepEqual(shown.at(-1), []);
  await respond(2, 0, 0);
  assert.deepEqual(shown.at(-1), []);
});

test('같은 모델을 빈 자리로 옮기면 전 자리의 9·4 mm를 즉시 거둔다', async () => {
  const {ui, respond, shown} = editor();
  ui.arm(fridge);
  await respond(0, 0, 0);
  assert.equal(shown.at(-1).length, 2);
  ui.follow([2, 2]);
  assert.deepEqual(shown.at(-1), []);
  await respond(1, 100, 100);
  assert.deepEqual(shown.at(-1), []);
});

test('이미 놓인 제품의 검사 응답도 새로 들고 있는 제품에 덮어쓰지 않는다', async () => {
  const {ctx, ui, respond, shown} = editor();
  ctx.selPl = 'saved';
  ctx.project.scene_state.placements.push({placement_id:'saved', sku:fridge, center_xz:[1,1], yaw_rad:0, size_m:[1,2,1]});
  const selection = ui.syncNeed();
  ui.arm(noRule);
  await respond(0, 0, 0);
  await selection;
  assert.deepEqual(shown.flat(), []);
  await respond(1, 0, 0);
  assert.deepEqual(shown.at(-1), []);
});

test('카탈로그 미리보기에서 옆에 붙일 때 두 모델 중 더 큰 측면 여유를 남긴다', async () => {
  const {snapPose} = await import('../../apps/web/js/snap.js');
  const state = {sku:fridge, size_m:[.914,1.86,.709]};
  const other = {sku:'decor:basecab', center_xz:[0,0], size_m:[.6,.9,.709], yaw_rad:Math.PI/2};
  const env = {catalogDraft:{state:()=>state},snapWalls:()=>[],snapSolids:()=>[],project:{scene_state:{placements:[other]}},
    snapPose,snapReach:()=>null,snappable:()=>true,SNAP_WALL_M:.2,prodOf:sku=>catalog.find(p=>p.sku===sku),
    flatSkus: () => [], sideNeed:sku=>(env.prodOf(sku)?.clearance_mm?.side || 0)/1000, placeClear:sku=>env.prodOf(sku)?.clearance_mm};
  const start=source.indexOf('  const snapCatalog ='), end=source.indexOf('\n  };', start);
  const snap=vm.runInNewContext(source.slice(start,end+5)+';snapCatalog',env);
  for(const [sku, neighbor, required] of [[fridge, 'decor:basecab', 4], [second, fridge, 50], [fridge, second, 50]]) {
    state.sku=sku; other.sku=neighbor;
    const snapped=snap([.3+.457+.01,0],Math.PI/2);
    assert.ok(Math.abs((snapped.xz[0]-.3-.457)*1000-required)<1e-6);
  }
  state.sku=second;
  env.project.scene_state.placements=[];
  env.snapWalls=()=>[{start:[-2,0],end:[2,0],t:.1}];
  const atWall=snap([0,.05+state.size_m[2]/2+.01],Math.PI/2);
  assert.ok(Math.abs((atWall.xz[1]-.05-state.size_m[2]/2)*1000-50)<1e-6);
});

test('맞춤장을 골라도 내부 가전의 최종 높이와 모델로 경고를 검사한다', async () => {
  const {ctx, ui, pending, respond, shown} = editor();
  ctx.selPl = 'cab';
  ctx.project.scene_state.placements.push(
    {placement_id:'cab', sku:'decor:cab_fridge', center_xz:[1,1], yaw_rad:0, cab:{}},
    {placement_id:'app', sku:fridge, center_xz:[1.2,1], yaw_rad:0, base_m:.05, size_m:[1,2,1], in_cab:'cab'},
  );
  const sync = ui.syncNeed();
  assert.equal(pending[0].args.placement_id, 'app');
  assert.equal(pending[0].args.cabinet_id, 'cab');
  assert.equal(pending[0].args.base_m, .05);
  await respond(0, 9, 1);
  await sync;
  assert.deepEqual(shown.at(-1), ['오른쪽 제품과 3 mm 더 띄워야 해요 (현재 1 / 필요 4 mm)']);
});

test('저장 제품을 다른 자리로 갔다 돌아와도 첫 검사 응답을 되살리지 않는다', async () => {
  const {ctx, ui, respond, shown} = editor();
  ctx.selPl = 'saved';
  const item = {placement_id:'saved', sku:fridge, center_xz:[1,1], yaw_rad:0, size_m:[1,2,1]};
  ctx.project.scene_state.placements.push(item);
  const before = ui.syncNeed();
  item.center_xz = [2,1];
  const moved = ui.syncNeed();
  item.center_xz = [1,1];
  const now = ui.syncNeed();
  await respond(0, 9, 1);
  await before;
  await respond(1, 9, 2);
  await moved;
  assert.deepEqual(shown.at(-1), []);
  await respond(2, 9, 3);
  await now;
  assert.deepEqual(shown.at(-1), ['오른쪽 제품과 1 mm 더 띄워야 해요 (현재 3 / 필요 4 mm)']);
});
