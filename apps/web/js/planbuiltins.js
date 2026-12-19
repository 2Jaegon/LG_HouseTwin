// 서버에서 계산한 동일 부재를 웹에서도 사용한다. 원점은 장의 바닥 가운데, 전면은 +Z.
// 문짝·테두리·손잡이가 수십 개라 재질마다 한 덩어리로 묶어 그린다.
import * as THREE from 'three';
import { finishMat } from './cabinet3d.js';

const WHITE = { id: 'warmwhite_matte', hex: '#F3EFE7', kind: 'matte' };
const FIXED = {
  niche: { id: 'closet_in', hex: '#ded9cd', kind: 'matte' },
  gap: { id: 'gap', hex: '#2b2a28', kind: 'matte' },
  glass: { id: 'bronze', hex: '#8C6A4A', opacity: 0.4, kind: 'glass' },
};
let mirror = null;
const dim = (f) => ({ id: `shade_${f.id}`, kind: 'matte', hex: `#${new THREE.Color(f.hex).multiplyScalar(0.5).getHexString()}` }); // 테두리 안쪽 그늘
const looks = (name, design) => {
  // 진짜 비추면 방을 한 번 더 그려야 해서 느리다: 흐리게 비친 밝은 면으로
  if (name === 'mirror') return (mirror ||= new THREE.MeshStandardMaterial({ color: '#dfe9ec', roughness: 0.2, metalness: 0.7, envMapIntensity: 1.3 }));
  if (name === 'shade') return finishMat(dim(design?.front || WHITE), 'closet');
  if (name === 'metal') return finishMat(design?.metal || { id: 'black', hex: '#262626', kind: 'metal' }, 'handle');
  return finishMat(FIXED[name] || design?.front || WHITE, FIXED[name] ? 'closet' : 'front');
};

const GRAIN_M = 0.6; // 무늬 한 번의 실제 크기 (맞춤장과 같다)
/** 네모난 면 하나. 무늬는 자리(m)로 맞춰 늘어나지 않는다 */
function quad(out, a, b, c, d) { // out.shift: 문마다 무늬 자리를 달리해 같은 옹이가 줄지어 보이지 않게
  const u = b.map((v, i) => v - a[i]), v = c.map((w, i) => w - a[i]);
  const n = [u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0]], len = Math.hypot(...n) || 1;
  const flat = Math.abs(n[1]) / len > 0.9, side = Math.abs(n[0]) / len > 0.9;
  for (const p of [a, b, c, a, c, d]) {
    out.pos.push(...p);
    out.nor.push(n[0] / len, n[1] / len, n[2] / len);
    out.uv.push((side ? p[2] : p[0]) / GRAIN_M + out.shift * 0.37, (flat ? p[2] : p[1]) / GRAIN_M + out.shift * 0.41);
  }
}
function slab(out, [x0, y0, z0], [x1, y1, z1]) {
  quad(out, [x0, y0, z1], [x1, y0, z1], [x1, y1, z1], [x0, y1, z1]);
  quad(out, [x1, y0, z0], [x0, y0, z0], [x0, y1, z0], [x1, y1, z0]);
  quad(out, [x1, y0, z1], [x1, y0, z0], [x1, y1, z0], [x1, y1, z1]);
  quad(out, [x0, y0, z0], [x0, y0, z1], [x0, y1, z1], [x0, y1, z0]);
  quad(out, [x0, y1, z1], [x1, y1, z1], [x1, y1, z0], [x0, y1, z0]);
  quad(out, [x0, y0, z0], [x1, y0, z0], [x1, y0, z1], [x0, y0, z1]);
}
/** 세로 살: 옆을 비스듬히 깎은 살이 같은 간격으로 선다 */
function ribs(out, [x0, y0, z0], [x1, y1, z1], count) {
  const w = (x1 - x0) / count;
  for (let i = 0; i < count; i++) {
    const at = [0, 0.16, 0.84, 1].map((k) => x0 + w * (i + k));
    quad(out, [at[0], y0, z0], [at[1], y0, z1], [at[1], y1, z1], [at[0], y1, z0]);
    quad(out, [at[1], y0, z1], [at[2], y0, z1], [at[2], y1, z1], [at[1], y1, z1]);
    quad(out, [at[2], y0, z1], [at[3], y0, z0], [at[3], y1, z0], [at[2], y1, z1]);
  }
}
function ball(out, lo, hi) {
  const mid = lo.map((v, i) => (v + hi[i]) / 2), half = lo.map((v, i) => (hi[i] - v) / 2), N = 12;
  const at = (i, j) => { const t = (i / N) * Math.PI, f = (j / N) * 2 * Math.PI; return [mid[0] + half[0] * Math.sin(t) * Math.cos(f), mid[1] + half[1] * Math.cos(t), mid[2] + half[2] * Math.sin(t) * Math.sin(f)]; };
  for (let i = 0; i < N; i++) for (let j = 0; j < N; j++) quad(out, at(i + 1, j), at(i, j), at(i, j + 1), at(i + 1, j + 1));
}

// shortcut: 한 번 만든 모양은 화면을 떠날 때까지 둔다. 디자인을 수백 번 바꾸는 쓰임이 생기면 오래된 것부터 버린다
const shapes = new Map(); // 같은 부재 목록은 한 번만 만든다 (집을 다시 불러올 때마다 새로 만들지 않게)
function shapeOf(parts) {
  const key = JSON.stringify(parts);
  if (shapes.has(key)) return shapes.get(key);
  const groups = {};
  for (const p of parts) {
    const out = (groups[p.material] ||= { pos: [], nor: [], uv: [] });
    const lo = p.center.map((c, i) => c - p.size[i] / 2), hi = p.center.map((c, i) => c + p.size[i] / 2);
    out.shift = Number(/_(\d+)/.exec(p.key)?.[1] || 0);
    if (p.ribs) ribs(out, lo, hi, p.ribs); else if (p.round) ball(out, lo, hi); else slab(out, lo, hi);
  }
  const made = Object.entries(groups).map(([name, g]) => {
    const geo = new THREE.BufferGeometry();
    geo.setAttribute('position', new THREE.BufferAttribute(new Float32Array(g.pos), 3));
    geo.setAttribute('normal', new THREE.BufferAttribute(new Float32Array(g.nor), 3));
    geo.setAttribute('uv', new THREE.BufferAttribute(new Float32Array(g.uv), 2));
    return [name, geo];
  });
  shapes.set(key, made);
  return made;
}

export function builtinFurniture(parts, design = null) {
  const group = new THREE.Group();
  for (const [name, geo] of shapeOf(parts)) {
    const mesh = new THREE.Mesh(geo, looks(name, design));
    const glassy = name === 'glass';
    mesh.castShadow = !glassy;
    mesh.receiveShadow = !glassy;
    if (glassy) mesh.renderOrder = 2;
    mesh.userData.shared = true;
    mesh.userData.builtinPart = name;
    group.add(mesh);
  }
  return group;
}
