import test from 'node:test';
import assert from 'node:assert/strict';
import { wallChains, selectableWallChains, faceSpan } from '../../apps/web/js/wallspan.js';

const wall = (wall_id, start, end, height = 2.4) => ({ wall_id, start, end, thickness_m: .1, scanned: { height_m: height } });

test('any piece of a continuous face maps to one full wall, including reversed segments', () => {
  const walls = [wall('a', [0, 0], [2, 0]), wall('b', [4, 0], [2, 0]), wall('c', [4, 0], [5, 0])];
  const before = structuredClone(walls), spans = wallChains(walls);
  assert.deepEqual(spans, [{ wall_id: 'a', wall_ids: ['a', 'b', 'c'], start: [0, 0], end: [5, 0] }]);
  assert.deepEqual(walls, before);
});
test('corners, missing sections, parallel walls and lower walls remain separate', () => {
  assert.equal(wallChains([wall('a', [0, 0], [2, 0]), wall('corner', [2, 0], [2, 2]),
    wall('gap', [2.2, 0], [4, 0]), wall('parallel', [0, .2], [2, .2]), wall('low', [-1, 0], [0, 0], 1.2)]).length, 5);
});
test('rounding seams join but local tolerances cannot make a bent wall', () => {
  assert.equal(wallChains([wall('a', [0, 0], [2, 0]), wall('b', [2.001, .001], [4, .001])]).length, 1);
  assert.equal(wallChains([wall('a', [0, 0], [2, 0]), wall('b', [2, .01], [4, .02]), wall('c', [4, .02], [6, .045])]).length, 2);
});
test('saved legacy furniture preserves its original wall and full spans keep their saved members', () => {
  const walls = [wall('a', [0, 0], [2, 0]), wall('b', [2, 0], [4, 0]), wall('new', [4, 0], [5, 0])];
  assert.deepEqual(selectableWallChains(walls, [{ wall_id: 'b' }]).map((w) => w.wall_ids), [['a'], ['b'], ['new']]);
  assert.deepEqual(selectableWallChains(walls, [{ wall_id: 'a', wall_ids: ['a', 'b'] }]).map((w) => w.wall_ids), [['a', 'b'], ['new']]);
});
// 주방 벽을 눌렀는데 발코니 쪽 토막까지 같이 골라지던 것 (지예 12-22). recommender/wallspan.py face_span과 같은 규칙
const kitchenLine = () => [wall('bal', [0, 0], [3, 0]), wall('k1', [3, 0], [5, 0]), wall('k2', [5, 0], [8, 0]),
  wall('divider', [3, 0], [3, 4]), wall('back', [5, 0], [5, -3])];
test('the picked face stops at a wall that reaches into the clicked side only', () => {
  const walls = kitchenLine(), chain = wallChains(walls).find((c) => c.wall_ids.includes('k1'));
  assert.deepEqual(chain.wall_ids, ['bal', 'k1', 'k2']);
  const face = faceSpan(chain, walls, [6, 1]);
  assert.deepEqual([face.wall_id, face.wall_ids, face.start, face.end], ['k1', ['k1', 'k2'], [3, 0], [8, 0]]);
  assert.deepEqual(faceSpan(chain, walls, [1, 1]).wall_ids, ['bal']);
  assert.deepEqual(faceSpan(chain, walls, [1, -1]).wall_ids, ['bal', 'k1']);
  assert.equal(faceSpan(chain, walls, null), chain);
});
test('short stubs and end corners do not split a face', () => {
  const walls = [wall('a', [0, 0], [4, 0]), wall('b', [4, 0], [8, 0]), wall('stub', [4, 0], [4, .2]), wall('corner', [8, 0], [8, 3])];
  assert.deepEqual(faceSpan(wallChains(walls)[0], walls, [2, 1]).wall_ids, ['a', 'b']);
});
