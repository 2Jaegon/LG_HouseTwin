import test from 'node:test';
import assert from 'node:assert/strict';
import * as THREE from '../../apps/web/vendor/three/three.module.min.js';
import { cheapGlass } from '../../apps/web/js/glass.js';

// 냉장고 칸막이 유리처럼 양면·반투명·투과 재질 (전달본 모델 G031_clear 값)
const glassMesh = (o = {}) => new THREE.Mesh(new THREE.BoxGeometry(), new THREE.MeshPhysicalMaterial({ transmission: 0.25, transparent: true, opacity: 0.35, side: THREE.DoubleSide, ...o }));

test('유리는 투과 없이 그 투명도 그대로 한 번에 그린다 (투과는 매 장 장면을 한 번 더 그린다)', () => {
  const root = new THREE.Group(), m = glassMesh();
  root.add(m);
  cheapGlass(root);
  assert.equal(m.material.transmission, 0);
  assert.equal(m.material.transparent, true);
  assert.equal(m.material.opacity, 0.35);
  assert.equal(m.material.forceSinglePass, true); // 양면 반투명은 앞뒷면을 따로 그리며 매 장 재질을 두 번 고친다
});

test('불투명하게 온 투과 유리는 투과만큼 비치게 바꾼다', () => {
  const root = new THREE.Group(), m = glassMesh({ transmission: 0.8, transparent: false, opacity: 1 });
  root.add(m);
  cheapGlass(root);
  assert.equal(m.material.transmission, 0);
  assert.equal(m.material.transparent, true);
  assert.ok(m.material.opacity < 0.6 && m.material.opacity > 0.2);
});

test('불투명한 겉면과 한쪽 면만 그리는 재질은 건드리지 않는다', () => {
  const root = new THREE.Group();
  const body = new THREE.Mesh(new THREE.BoxGeometry(), new THREE.MeshStandardMaterial({ side: THREE.DoubleSide }));
  const film = new THREE.Mesh(new THREE.BoxGeometry(), new THREE.MeshStandardMaterial({ transparent: true, opacity: 0.5 }));
  root.add(body, film);
  const v = [body.material.version, film.material.version];
  cheapGlass(root);
  assert.equal(body.material.forceSinglePass, false);
  assert.equal(film.material.forceSinglePass, false);
  assert.deepEqual([body.material.version, film.material.version], v);
});
