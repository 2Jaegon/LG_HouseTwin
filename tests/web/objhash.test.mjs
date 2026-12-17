import test from 'node:test';
import assert from 'node:assert/strict';
import { fnv1a, shorten, houseHashes } from '../../apps/web/js/objhash.js';

test('FNV-1a 표준 시험값과 서버(tests/unit/test_objhash.py)와 같은 값', () => {
  assert.equal(fnv1a(''), '811c9dc5');
  assert.equal(fnv1a('a'), 'e40c292c');
  assert.equal(fnv1a('foobar'), 'bf9cf968');
  assert.equal(fnv1a('placement:pl_001'), '866c2faa');
});

test('기본 5자리, 앞자리가 겹치면 늘린다', () => {
  const got = shorten(new Map([['a', 'abcde111'], ['b', 'abcde222'], ['c', '12345678']]));
  assert.deepEqual(Object.fromEntries(got), { a: 'abcde1', b: 'abcde2', c: '12345' });
});

test('houseHashes는 종류:id 키로 돌려준다', () => {
  assert.equal(houseHashes([['placement', 'pl_001']]).get('placement:pl_001'), '866c2');
});
