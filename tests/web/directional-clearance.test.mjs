import test from 'node:test';
import assert from 'node:assert/strict';
import * as snap from '../../apps/web/js/snap.js';

test('snapping reserves explicit lateral requirements without inventing unknowns', () => {
  assert.equal(typeof snap.lateralPadding, 'function');
  assert.equal(snap.lateralPadding({left:30,right:40}), .04);
  assert.equal(snap.lateralPadding({side:50,left:30}), .05);
  assert.equal(snap.lateralPadding({side:50,left:0,right:0}), 0);
  assert.equal(snap.lateralPadding({side_total:100}), 0);
  assert.equal(snap.lateralPadding({}), 0);
});
