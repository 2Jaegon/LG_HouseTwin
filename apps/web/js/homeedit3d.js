// 3D에서 영역·설비를 고칠 때 바닥에 그리는 것: 영역 테두리, 고른 영역의 꼭짓점 손잡이, 그리는 중인 점과 선,
// 붙을 자리 표시. 핀·보유 가전에는 누를 자리(보이지 않는 공)만 둔다 (모양은 viewer.setHomeMarks가 그린다).
// 손잡이는 userData.mark = "v:<번호>" · "p:<핀 id>" · "o:<보유 가전 id>"로 viewer가 찾아 끌게 한다.
import { labelAt, zoneName, zoneRings } from "./areas.js";

const RED = "#a50034", GRAY = "#6b655d";

export function makeHomeEditLayer(THREE, { label } = {}) {
  const group = new THREE.Group();
  group.name = "home-edit"; group.visible = false;
  const mats = {
    fill: new THREE.MeshBasicMaterial({ color: GRAY, transparent: true, opacity: 0.06, depthWrite: false, side: THREE.DoubleSide }),
    fillSel: new THREE.MeshBasicMaterial({ color: RED, transparent: true, opacity: 0.14, depthWrite: false, side: THREE.DoubleSide }),
    edge: new THREE.MeshBasicMaterial({ color: GRAY, transparent: true, opacity: 0.7, depthTest: false, depthWrite: false }),
    edgeSel: new THREE.MeshBasicMaterial({ color: RED, transparent: true, opacity: 0.95, depthTest: false, depthWrite: false }),
    dot: new THREE.MeshBasicMaterial({ color: "#ffffff", depthTest: false, depthWrite: false, transparent: true }),
    grip: new THREE.MeshBasicMaterial({ transparent: true, opacity: 0, depthWrite: false, colorWrite: false }),
  };
  const tones = new Map(); // 용도 색 → {fill, edge}
  const toneOf = (hex) => {
    if (!tones.has(hex)) tones.set(hex, {
      fill: new THREE.MeshBasicMaterial({ color: hex, transparent: true, opacity: 0.4, depthWrite: false, side: THREE.DoubleSide }),
      edge: new THREE.MeshBasicMaterial({ color: hex, transparent: true, opacity: 0.95, depthWrite: false }),
    });
    return tones.get(hex);
  };
  const handles = [];
  let key = null;
  const add = (geometry, material, [x, y, z], order, mark) => {
    const m = new THREE.Mesh(geometry, material);
    m.position.set(x, y, z); m.renderOrder = order;
    if (mark) { m.userData.mark = mark; handles.push(m); } else m.raycast = () => {};
    group.add(m); return m;
  };
  const edge = (a, b, mat, y, w) => {
    const L = Math.hypot(b[0] - a[0], b[1] - a[1]);
    if (L < 1e-6) return;
    add(new THREE.BoxGeometry(L, 0.01, w), mat, [(a[0] + b[0]) / 2, y, (a[1] + b[1]) / 2], 50).rotation.y = -Math.atan2(b[1] - a[1], b[0] - a[0]);
  };
  const ring = (x, z, r, mat, y, order, mark) => add(new THREE.CylinderGeometry(r, r, 0.014, 24), mat, [x, y, z], order, mark);
  const clear = () => {
    handles.length = 0;
    group.children.forEach((c) => { c.geometry?.dispose(); if (c.isSprite) { c.material.map?.dispose(); c.material.dispose(); } });
    group.clear();
  };
  /** state: { zones:[{id, polygon, name, purpose, sel, hex}] (hex = 용도 색으로 칠하기: 하우니 공간 고르기), draft:[[x,z]], snap:{point, close}, marks:[{mark, xz, y}] }. null이면 지운다 */
  const set = (state) => {
    const next = state ? JSON.stringify(state) : null;
    if (next === key) return false;
    key = next; clear();
    group.visible = !!state;
    if (!state) return true;
    for (const z of state.zones || []) {
      const poly = z.polygon;
      if (!poly || poly.length < 3) continue;
      const shape = new THREE.Shape(poly.map(([x, zz]) => new THREE.Vector2(x, -zz)));
      const tone = z.hex && !z.sel ? toneOf(z.hex) : null;
      add(new THREE.ShapeGeometry(shape).rotateX(-Math.PI / 2), z.sel ? mats.fillSel : tone?.fill || mats.fill, [0, z.sel ? 0.02 : 0.015, 0], 42);
      zoneRings(poly).forEach((r) => r.forEach((p, i) => edge(p, r[(i + 1) % r.length], z.sel ? mats.edgeSel : tone?.edge || mats.edge, 0.026, z.sel ? 0.035 : tone ? 0.05 : 0.02)));
      if (z.sel) poly.forEach(([x, zz], i) => { // 꼭짓점 손잡이: 누를 자리는 눈에 보이는 점보다 넓게
        ring(x, zz, 0.08, mats.edgeSel, 0.03, 51);
        ring(x, zz, 0.05, mats.dot, 0.032, 52);
        ring(x, zz, 0.16, mats.grip, 0.03, 0, `v:${i}`);
      });
      if (label && z.name) {
        const c = labelAt(poly);
        const t = label(zoneName(z), { h: tone ? 0.6 : z.sel ? 0.4 : 0.3, bold: !!(z.sel || tone) });
        t.material.depthTest = false; t.renderOrder = 60; t.raycast = () => {};
        t.position.set(c[0], 0.12, c[1]);
        group.add(t);
      }
    }
    const d = state.draft || [], s = state.snap;
    d.forEach((p, i) => { if (i) edge(d[i - 1], p, mats.edgeSel, 0.03, 0.03); ring(p[0], p[1], i === 0 && d.length >= 3 ? 0.09 : 0.06, mats.edgeSel, 0.034, 53); });
    if (s?.point) {
      if (d.length) edge(d[d.length - 1], s.point, mats.edgeSel, 0.03, 0.018);
      ring(s.point[0], s.point[1], s.close ? 0.1 : 0.05, s.close ? mats.edgeSel : mats.dot, 0.036, 54);
    }
    for (const m of state.marks || []) if (m.sel) { ring(m.xz[0], m.xz[1], 0.16, mats.edgeSel, 0.03, 51); ring(m.xz[0], m.xz[1], 0.12, mats.dot, 0.032, 52); } // 고른 핀·가전 바닥 표시
    for (const m of state.marks || []) add(new THREE.SphereGeometry(m.r || 0.12, 10, 8), mats.grip, [m.xz[0], m.y ?? 0.3, m.xz[1]], 0, m.mark);
    return true;
  };
  return { group, set, handles: () => handles, active: () => group.visible };
}
