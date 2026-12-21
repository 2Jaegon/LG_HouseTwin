// 맞춤장 3D: cabinet.js layout의 부재를 상자로 쌓고, 부위별 마감(무광·유광·나뭇결·돌·금속·유리)을 입힌다.
// 늘이거나 줄이지 않고 부재 자리로 크기를 바꾼다. 가전 모델은 따로 그 자리에 놓인다 (viewer.js).
import * as THREE from "three";
import { drawerFronts, regions } from "./cabinner.js";
import { layout } from "./cabinet.js";
import { finishRole, matSpec, withSurfaceTint } from "./cabinetfinish.js";
import { ADDON_HEX, VOLUME_HEX, cylinderPose, motionAt, movesWith } from "./cabaddons.js";

let palette = { panel: [], top: [], handle: [], glass: [] };
let kinds = {};
/** 서버 /api/cabinet/kinds를 받으면 한 번 부른다: 마감(LG 가전 색과 따로 쓰는 미리보기 마감)과 장 종류 기본 부재 */
export function setCabinetKinds(data) {
  if (data?.finishes) palette = data.finishes;
  for (const k of data?.kinds || []) kinds[k.kind] = k;
  mats.clear();
}
export const CAB_PREFIX = "decor:cab_";
/** 배치의 장 설정. 놓기 전 미리 보기(cab이 아직 없음)는 그 종류의 기본 부재로 */
export function cabOf(p) {
  if (p?.cab) return p.cab;
  if (!p?.sku?.startsWith(CAB_PREFIX) || !p.size_m) return null;
  const k = kinds[p.sku.slice(CAB_PREFIX.length)];
  if (!k) return null;
  return { kind: k.kind, mode: "new", outer_mm: { w: p.size_m[0] * 1000, h: p.size_m[1] * 1000, d: p.size_m[2] * 1000 }, parts: { ...k.parts },
    finish: { front: "warmwhite_matte", body: "warmwhite_matte", top: "stone_white", handle: "steel" }, ...(k.glass ? { glass: "clear" } : {}) };
}
const find = (group, id) => palette[group]?.find((f) => f.id === id) || palette[group]?.[0] || null;

// ---------- 무늬: 나뭇결·돌결·골유리 (한 번만 그리고 모든 장이 같이 쓴다) ----------
const texCache = {};
function canvasTex(key, size, draw, colour = true) {
  if (texCache[key]) return texCache[key];
  if (typeof document === "undefined") return null;
  const cv = document.createElement("canvas");
  cv.width = cv.height = size;
  draw(cv.getContext("2d"), size);
  const t = new THREE.CanvasTexture(cv);
  t.wrapS = t.wrapT = THREE.RepeatWrapping;
  if (colour) t.colorSpace = THREE.SRGBColorSpace;
  t.anisotropy = 8;
  return (texCache[key] = t);
}
const rng = (seed) => () => ((seed = (seed * 16807) % 2147483647) / 2147483647);
// 세로로 흐르는 나뭇결 (밝은 회색 바탕이라 재질 색과 곱해진다). 가로 결은 같은 무늬를 90° 돌려 그린다
const grainAngle = grain => grain === "h" ? Math.PI / 2 : grain === "diag" ? Math.PI / 4 : 0;
const orientGrain = (g, n, grain) => {
  g.translate(n/2, n/2); g.rotate(grainAngle(grain)); g.translate(-n/2, -n/2);
};
const woodTex = (grain, f) => canvasTex(`wood|${grain}|${f.pattern}|${f.hex}|${f.grain_hex}`, 512, (g, n) => {
  const {pattern} = f;
  const luminance = hex => {
    const [r, g, b] = [1, 3, 5].map(i => parseInt(hex.slice(i, i+2), 16));
    return .2126*r + .7152*g + .0722*b;
  };
  const contrast = f.grain_hex ? Math.max(.08, Math.min(.42, 1 - luminance(f.grain_hex) / Math.max(1, luminance(f.hex)))) : .20;
  g.fillStyle = f.grain_hex ? "#fcfcfc" : "#efefef"; g.fillRect(0, 0, n, n);
  orientGrain(g, n, grain);
  const r = rng(7);
  const range = grain === "diag" ? .25 * n : 0;
  const stroke = pattern === "fine" ? .65 : pattern === "bold" ? 1.55 : 1;
  for (let i = 0; i < 220; i++) {
    const x = r() * (n + 2*range) - range, w = (0.6 + r() * 2.4) * stroke, a = contrast * (.25 + r() * .8);
    g.strokeStyle = `rgba(70,45,25,${a})`; g.lineWidth = w;
    const turns = 1 + Math.floor(r() * 3), amp = 2 + r() * 4; // 위아래가 이어지게 무늬 높이 안에서 몇 번 딱 맞게 굽는다
    g.beginPath(); g.moveTo(x + Math.sin(i) * amp, -range);
    for (let y = -range; y <= n + range; y += 16) g.lineTo(x + Math.sin((y / n) * 2 * Math.PI * turns + i) * amp, y);
    g.stroke();
  }
  for (let k = 0; k < (pattern === "fine" ? 0 : 2); k++) { // 옹이 결
    const cx = 30 + r() * (n - 60), cy = 130 + r() * (n - 260); // 무늬 끝에서 잘리지 않게
    for (let j = 1; j < 9; j++) { g.strokeStyle = `rgba(80,50,30,${0.05 + 0.02 * (9 - j)})`; g.beginPath(); g.ellipse(cx, cy, j * 3, j * 14, 0, 0, Math.PI * 2); g.stroke(); }
  }
});
const brushTex = (grain) => canvasTex(`brushed|${grain}`, 512, (g, n) => {
  g.fillStyle = "#f5f5f5"; g.fillRect(0, 0, n, n);
  orientGrain(g, n, grain);
  const r = rng(23);
  for (let i = 0; i < 470; i++) {
    const x = -n / 4 + r() * n * 1.5;
    g.fillStyle = `rgba(55,59,62,${.025 + r() * .11})`;
    g.fillRect(x, -n/4, .35 + r(), n*1.5);
  }
});
// 돌결: 고운 알갱이 + 옅은 물결 무늬
const stoneTex = () => canvasTex("stone", 512, (g, n) => {
  g.fillStyle = "#f2f2f2"; g.fillRect(0, 0, n, n);
  const r = rng(29), img = g.getImageData(0, 0, n, n);
  for (let i = 0; i < img.data.length; i += 4) { const v = 236 + (r() - 0.5) * 22; img.data[i] = img.data[i + 1] = img.data[i + 2] = v; }
  g.putImageData(img, 0, 0);
  for (let k = 0; k < 9; k++) {
    g.strokeStyle = `rgba(120,115,108,${0.08 + r() * 0.12})`; g.lineWidth = 0.6 + r() * 1.6;
    g.beginPath(); let x = r() * n, y = r() * n; g.moveTo(x, y);
    for (let s = 0; s < 30; s++) { x += (r() - 0.3) * 40; y += (r() - 0.5) * 22; g.lineTo(x, y); }
    g.stroke();
  }
});
// 결 대리석: 마감 색 바탕에 결 색(vein_hex)으로 굵고 가는 결이 이어진다. 색을 직접 그려 재질 색은 흰색으로 둔다
const veinTex = (f) => canvasTex(`vein|${f.id}|${f.hex}|${f.vein_hex}|${f.grain}|${f.pattern}`, 1024, (g, n) => {
  g.fillStyle = f.hex || "#eeeeee"; g.fillRect(0, 0, n, n);
  const r = rng(53), vein = f.vein_hex || "#8e8984";
  const img = g.getImageData(0, 0, n, n);
  for (let i = 0; i < img.data.length; i += 4) { const d = (r() - 0.5) * 8; img.data[i] += d; img.data[i + 1] += d; img.data[i + 2] += d; }
  g.putImageData(img, 0, 0);
  orientGrain(g, n, f.grain);
  g.strokeStyle = vein; g.lineCap = "round";
  const stroke = f.pattern === "fine" ? .55 : f.pattern === "bold" ? 1.65 : 1;
  for (let k = 0; k < 14; k++) {
    const main = k < 4;
    g.globalAlpha = main ? 0.55 + r() * 0.3 : 0.18 + r() * 0.22; g.lineWidth = (main ? 1.6 + r() * 2.4 : 0.5 + r() * 1.1) * stroke;
    let x = r() * n, y = r() * n * 0.3 - n * 0.1; g.beginPath(); g.moveTo(x, y);
    while (y < n * 1.1) { x += (r() - 0.45) * 46; y += 14 + r() * 30; g.lineTo(x, y); }
    g.stroke();
  }
  g.globalAlpha = 1;
});
// 트래버틴: 가로로 흐르는 옅은 띠 + 작은 구멍
const travTex = () => canvasTex("travertine", 512, (g, n) => {
  g.fillStyle = "#f0f0f0"; g.fillRect(0, 0, n, n);
  const r = rng(71);
  for (let k = 0; k < 40; k++) { const y = r() * n, h = 2 + r() * 10; g.fillStyle = `rgba(110,100,85,${0.04 + r() * 0.08})`; g.fillRect(0, y, n, h); }
  for (let k = 0; k < 160; k++) { const x = r() * n, y = r() * n; g.fillStyle = `rgba(90,80,70,${0.15 + r() * 0.25})`; g.beginPath(); g.ellipse(x, y, 1 + r() * 4, 0.6 + r() * 1.2, 0, 0, Math.PI * 2); g.fill(); }
});
// 미장: 결 없이 구름처럼 번지는 얼룩
const plasterTex = () => canvasTex("plaster", 512, (g, n) => {
  g.fillStyle = "#f1f1f1"; g.fillRect(0, 0, n, n);
  const r = rng(97);
  for (let k = 0; k < 90; k++) {
    const x = r() * n, y = r() * n, rad = 20 + r() * 90, a = 0.025 + r() * 0.05, dark = r() < 0.5;
    const grd = g.createRadialGradient(x, y, 0, x, y, rad);
    grd.addColorStop(0, dark ? `rgba(90,85,78,${a})` : `rgba(255,255,255,${a * 1.5})`); grd.addColorStop(1, "rgba(0,0,0,0)");
    g.fillStyle = grd; g.fillRect(x - rad, y - rad, rad * 2, rad * 2);
  }
});
const TEX = { wood: f => woodTex(f.grain || "v", f), wood_h: f => woodTex("h", f),
  brushed: f => brushTex(f.grain || "h"), stone: () => stoneTex(), travertine: () => travTex(),
  plaster: () => plasterTex(), rib: () => ribTex() };
// 골유리: 세로 골 (밝고 어두운 줄)
const ribTex = () => canvasTex("rib", 256, (g, n) => {
  for (let x = 0; x < n; x++) { const v = 200 + 55 * Math.sin((x / n) * Math.PI * 2 * 16); g.fillStyle = `rgb(${v},${v},${v})`; g.fillRect(x, 0, 1, n); }
});

// ---------- 재질 ----------
const mats = new Map();
export function finishMat(f, role) {
  const key = `${role}|${f?.id}|${f?.hex}|${f?.grain}|${f?.pattern}|${f?.vein_hex}|${f?.grain_hex}|${f?.sampled}`;
  if (mats.has(key)) return mats.get(key);
  const hex = f?.hex || "#eeeeee";
  const spec = matSpec(f);
  const map = spec.map === "vein" ? veinTex(f) : spec.map ? TEX[spec.map](f) : null;
  const base = { color: spec.map === "vein" ? "#ffffff" : hex, roughness: spec.roughness, metalness: spec.metalness, ...(map ? { map } : {}) };
  let m;
  if (spec.transparent) {
    m = new THREE.MeshPhysicalMaterial({ ...base, transparent: true, opacity: spec.opacity, depthWrite: false, envMapIntensity: 0.8, side: THREE.DoubleSide, forceSinglePass: true }); // 양면 반투명을 두 번에 나눠 그리면 매 장 재질을 다시 맞춘다 (glass.js)
  } else if (spec.emissive) {
    m = new THREE.MeshStandardMaterial({ ...base, emissive: hex, emissiveIntensity: 0.65 });
  } else if (spec.type === "physical") {
    const gloss = f?.kind === "gloss";
    const brush = spec.anisotropy ? { anisotropy: spec.anisotropy,
      anisotropyRotation: grainAngle(f.grain || "h"), ...(map ? { roughnessMap: map } : {}) } : {};
    m = new THREE.MeshPhysicalMaterial({ ...base, ...brush, clearcoat: spec.clearcoat,
      clearcoatRoughness: gloss ? 0.06 : 0.2, envMapIntensity: spec.anisotropy ? 1.2 : gloss ? 1.0 : 0.7 });
  } else {
    m = new THREE.MeshStandardMaterial({ ...base, envMapIntensity: spec.metalness > 0.5 ? 1 : f?.kind === "metal" ? 1 : f?.kind === "wood" ? 0.4 : 0.25 });
  }
  m.name = `cab_${role}`;
  m.userData.cabFinish = f?.id;
  mats.set(key, m);
  return m;
}
const STEEL = { id: "steel_fix", hex: "#C9CBCC", kind: "metal" };
const SHADOW_GAP = { id: "gap", hex: "#2b2a28", kind: "matte" };
function matFor(cab, role, partName) {
  if (role === "light") return finishMat({id:"display_light_proposal",hex:"#FFD6A0",kind:"light"},"light");
  if (role === "frame" && cab.parts?.display) return finishMat({id:"black",hex:"#1F1F1F",kind:"metal"},"frame");
  if (role === "bowl" || role === "faucet" || role === "rod") return finishMat(STEEL, "metal");
  if (role === "gap" || role === "cable") return finishMat(SHADOW_GAP, "gap");
  const { group, id } = finishRole(cab, role, partName);
  const slot = group === "panel" ? (role === "front" ? "front" : role === "kick" ? "kick" : "body") : group;
  return finishMat(withSurfaceTint(cab, slot, find(group, id)), slot);
}

// 상자 면 UV를 실제 크기(m)에 맞춘다: 나뭇결·돌결이 늘어나지 않는다 (0.6 m마다 무늬 한 번)
function scaleUv(geo, w, h, d) {
  const uv = geo.attributes.uv, T = 0.6;
  const faces = [[d, h], [d, h], [w, d], [w, d], [w, h], [w, h]]; // +x −x +y −y +z −z
  for (let f = 0; f < 6; f++) for (let i = 0; i < 4; i++) {
    const k = f * 4 + i;
    uv.setXY(k, uv.getX(k) * faces[f][0] / T, uv.getY(k) * faces[f][1] / T);
  }
  uv.needsUpdate = true;
}

// 안쪽 보기: 문·서랍 앞판과 손잡이를 떼고, 서랍은 칸 깊이만큼의 통으로 그린다 ('안쪽' 탭을 보는 동안만. 저장되는 모양은 그대로)
function insideParts(cab) {
  const body = layout(cab).parts.filter((p) => !p.door && !(p.role === "handle" && !/^hood/.test(p.name)));
  const T = 12, boxes = [];
  for (const [key, r] of Object.entries(regions(cab))) {
    if (r.type !== "drawer") continue;
    for (const f of drawerFronts(cab, key, r)) {
      const [x0, y0, , x1, y1] = f.box, a = x0 + 12, b = x1 - 12, lo = y0 + 10, hi = y0 + Math.max(40, (y1 - y0) * 0.7), front = r.dir > 0;
      const zf = front ? r.box[5] : r.box[2], zb = front ? zf - f.d : zf + f.d, z0 = Math.min(zf, zb), z1 = Math.max(zf, zb);
      const add = (n, box) => boxes.push({ name: `${f.name}_${n}`, role: "shelf", box });
      add("bottom", [a, lo, z0, b, lo + T, z1]); add("l", [a, lo, z0, a + T, hi, z1]); add("r", [b - T, lo, z0, b, hi, z1]);
      add("in", [a, lo, z0, b, hi, z0 + T]); add("out", [a, lo, z1 - T, b, hi, z1]);
    }
  }
  return [...body, ...boxes];
}

/** 장 하나의 3D (단위 m, 바닥 가운데 원점, 정면 +z). 부재마다 메시 하나: userData {cabPart, role} */
export function buildCabinet(cab, { preview = false, inside = false } = {}) {
  const g = new THREE.Group();
  const parts = inside ? insideParts(cab) : layout(cab).parts;
  for (const p of parts) {
    const [x0, y0, z0, x1, y1, z1] = p.box.map((v) => v / 1000);
    const w = Math.max(x1 - x0, 0.001), h = Math.max(y1 - y0, 0.001), d = Math.max(z1 - z0, 0.001);
    const pose = p.cyl ? cylinderPose(p.cyl) : null; // 관: 두 끝점을 잇는 원통 (추가 부품)
    const geo = pose ? new THREE.CylinderGeometry(pose.radius, pose.radius, pose.length, 16) : new THREE.BoxGeometry(w, h, d);
    if (!pose) scaleUv(geo, w, h, d);
    let mat = p.role === "addon" ? finishMat({ id: `addon_${p.material}`, hex: ADDON_HEX[p.material] || ADDON_HEX.steel, kind: p.material === "steel" || p.material === "brass" ? "metal" : "matte" }, "addon") : matFor(cab, p.role, p.name);
    if (preview) { mat = mat.clone(); Object.assign(mat, { transparent: true, opacity: Math.min(mat.opacity ?? 1, 0.5), depthWrite: false }); }
    const m = new THREE.Mesh(geo, mat);
    m.position.set((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2);
    if (pose) { m.position.fromArray(pose.center); m.quaternion.setFromUnitVectors(Y_UP, new THREE.Vector3().fromArray(pose.dir)); }
    const glassy = p.role === "glass";
    m.castShadow = !preview && !glassy;
    m.receiveShadow = !glassy;
    if (glassy) m.renderOrder = 2;
    m.userData = p.role === "addon" ? { role: "addon", addon: p.addon_id, addonGroup: p.group, shared: false, ownMaterial: preview }
      : { cabPart: p.name, role: p.role, shared: false, ownMaterial: preview };
    g.add(m);
  }
  // 문짝 사이 그림자 줄: 문짝마다 바로 뒤에 조금 큰 어두운 판 (유리문·옆을 보는 문은 빼고). TV월 빈 칸처럼 문 사이가 넓어도 칸을 덮지 않는다
  for (const p of parts) {
    if (!p.door || p.role !== "front" || p.face) continue;
    const [x0, y0, z0, x1, y1, z1] = p.box.map((v) => v / 1000);
    const back = new THREE.Mesh(new THREE.PlaneGeometry(x1 - x0 + 0.003, y1 - y0 + 0.003), matFor(cab, "gap"));
    const zBack = (p.dir ?? 1) > 0 ? z0 - 0.0015 : z1 + 0.0015;
    back.position.set((x0 + x1) / 2, (y0 + y1) / 2, zBack);
    if ((p.dir ?? 1) < 0) back.rotation.y = Math.PI;
    back.userData = { cabPart: "gap", role: "gap" };
    g.add(back);
  }
  g.userData.cab = true;
  g.userData.cabCfg = cab;
  return g;
}

const Y_UP = new THREE.Vector3(0, 1, 0);
/** 검사 공간(빈 자리)을 반투명 상자로. 개발용 '검사 공간 보기'에서만 붙인다. 고르기(raycast)에 걸리지 않는다 */
function addonVolumes(cab) {
  const g = new THREE.Group();
  g.name = "reservedVolumes";
  for (const v of cab.reserved_volumes || []) {
    const [x0, y0, z0, x1, y1, z1] = v.box.map((n) => n / 1000);
    const geo = new THREE.BoxGeometry(x1 - x0, y1 - y0, z1 - z0), colour = VOLUME_HEX[v.kind] || "#888888";
    const fill = new THREE.Mesh(geo, new THREE.MeshBasicMaterial({ color: colour, transparent: true, opacity: 0.14, depthWrite: false }));
    const edge = new THREE.LineSegments(new THREE.EdgesGeometry(geo), new THREE.LineBasicMaterial({ color: colour }));
    for (const o of [fill, edge]) {
      o.position.set((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2);
      o.raycast = () => {};
      o.renderOrder = 30;
      o.userData = { reserved: v.id, kind: v.kind, ownMaterial: true };
      g.add(o);
    }
  }
  return g;
}

/** 개발용 보기: 검사 공간 켜기·끄기, 움직임(open 0~1). 장 하나(buildCabinet 결과)에만 쓴다. 부재를 새로 만들지 않고 자리만 옮긴다 */
export function setAddonView(g, { volumes = false, open = 0 } = {}) {
  const cab = g.userData.cabCfg;
  if (!cab?.addons?.length) return;
  let vg = g.getObjectByName("reservedVolumes");
  if (volumes && !vg) { vg = addonVolumes(cab); g.add(vg); }
  if (vg) vg.visible = !!volumes;
  for (const o of g.children) {
    if (o === vg) continue;
    const u = o.userData, motion = (cab.addon_motions || []).find((x) => movesWith(x, u));
    if (!motion) continue;
    u.rest ||= { p: o.position.clone(), q: o.quaternion.clone() };
    const at = motionAt(motion, open);
    if (at.type === "translation") { o.position.copy(u.rest.p).add(new THREE.Vector3().fromArray(at.offset)); continue; }
    const turn = new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3().fromArray(at.axis), at.angle), pivot = new THREE.Vector3().fromArray(at.pivot);
    o.position.copy(u.rest.p).sub(pivot).applyQuaternion(turn).add(pivot);
    o.quaternion.copy(turn).multiply(u.rest.q);
  }
}

/** 문 열림 경고: 꼭짓점 8개(아래 넷 → 위 넷)로 된 문짝 모양 */
export function leafMesh(corners, colour = 0xb3261e, opacity = 0.35) {
  const pos = new Float32Array(corners.flat());
  const idx = [0, 1, 2, 0, 2, 3, 4, 6, 5, 4, 7, 6, 0, 4, 5, 0, 5, 1, 1, 5, 6, 1, 6, 2, 2, 6, 7, 2, 7, 3, 3, 7, 4, 3, 4, 0];
  const geo = new THREE.BufferGeometry();
  geo.setAttribute("position", new THREE.BufferAttribute(pos, 3));
  geo.setIndex(idx);
  geo.computeVertexNormals();
  const m = new THREE.Mesh(geo, new THREE.MeshBasicMaterial({ color: colour, transparent: true, opacity, depthWrite: false, side: THREE.DoubleSide }));
  m.renderOrder = 3;
  m.userData.doorWarn = true;
  return m;
}
