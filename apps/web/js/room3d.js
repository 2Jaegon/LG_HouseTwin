// 스캔한 방 다듬기: 마루 바닥, 걸레받이, 창 유리·창틀, 문틀 + 스캔 가구를 Blender 모델로 바꾸기
// 방 glb(glb.py)는 노드마다 단위 상자를 scale로 늘린 모양이다. 노드 scale = (폭, 높이, 깊이).
import * as THREE from "three";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";
import { mergeGeometries } from "three/addons/utils/BufferGeometryUtils.js";
import { finishTexture, tileMeters, BUMP, ROUGH } from "./finishes.js";
import { partsOf, partColours, lookOf, sharesTop } from "./furncolors.js";
import { rowXs } from "./repeat.js";
import { builtinFurniture } from "./planbuiltins.js";
import { ceilingHeight, doorHang, isSliding, SLIDE_LAP_M, SLIDE_TRACK_M, slideReach } from "./walk.js";

const FURN_DIR = "models/furniture/";
const PLANK_M = 2.4;          // 바닥 무늬 한 장이 덮는 길이 (m)
const BASEBOARD_H = 0.08;
const FRAME_W = 0.05;

// ---------- 스캔 가구 모델 ----------
const loader = new GLTFLoader();
let furnIndex = null;
const furnTemplates = new Map();
/** 가구 모델 한 벌 (models/furniture/<cat>.glb + 기준 크기). 없으면 null */
export function furnitureTemplate(cat) {
  furnIndex ??= fetch(FURN_DIR + "index.json").then((r) => (r.ok ? r.json() : { models: {} })).catch(() => ({ models: {} }));
  if (!furnTemplates.has(cat)) {
    furnTemplates.set(cat, furnIndex.then((idx) => {
      const e = idx.models?.[cat];
      if (!e) return null;
      return loader.loadAsync(FURN_DIR + e.file).then((g) => {
        g.scene.traverse((o) => { if (o.isMesh) dressMaterial(o.material, o.material.userData.tex); });
        return { scene: g.scene, ref: e.ref_m };
      }, () => null);
    }));
  }
  return furnTemplates.get(cat);
}

/** 부품별 rig(s/p/e)로 기준 크기 모델을 스캔 크기 size(Vector3)에 맞춘다. 바닥 가운데 원점. */
export function fitFurniture(tmpl, ref, size) {
  const g = tmpl.clone(true);
  const R = [ref.w, ref.h, ref.d], T = [size.x, size.y, size.z], AX = ["x", "y", "z"];
  g.traverse((o) => {
    if (!o.isMesh) return;
    const rig = o.userData.rig || "sss";
    const c = o.position.clone();
    AX.forEach((ax, i) => {
      const k = T[i] / R[i];
      if (rig[i] === "s") { o.position[ax] = c[ax] * k; o.scale[ax] = k; }
      else if (rig[i] === "p") o.position[ax] = c[ax] * k;
      else if (i === 1) o.position.y = c.y < R[1] / 2 ? c.y : T[1] - (R[1] - c.y); // 높이: 바닥 또는 위 모서리 기준
      else o.position[ax] = (Math.sign(c[ax]) || 1) * (T[i] / 2 - (R[i] / 2 - Math.abs(c[ax])));
    });
    o.castShadow = true;
    o.receiveShadow = true;
    o.userData.shared = true;
  });
  repeatRows(g, ref.w, size.x);
  return g;
}

/** 방문 모델(door.glb): fitFurniture로 맞춘 뒤 문짝 판(leaf)과 문짝에 단 부품(leaf_*)을 다시 맞춘다.
 *  fitFurniture는 부품마다 모델 바깥 모서리를 따라가서, 깊이가 기준보다 크면 가운데보다 뒤에 있는 뒤 레버가 문틀 뒷면을 따라가
 *  문짝에서 떨어지고(문을 열면 손잡이가 허공에 뜬다), 폭이 다르면 문짝이 문틀 턱에 파고든다.
 *  문짝 판은 문틀과의 틈을 그대로 두고 늘리고, 문짝 부품은 모델 대신 문짝 판을 기준 상자로 rig를 적용한다 (판·손잡이·경첩이 한 덩어리) */
export function fitDoor(tmpl, ref, size) {
  const g = fitFurniture(tmpl, ref, size), src = new Map();
  tmpl.traverse((o) => { if (o.isMesh) src.set(o.name, o); });
  const slab = g.getObjectByName("leaf"), slab0 = src.get("leaf");
  if (!slab?.isMesh || !slab0) return g;
  const R = [ref.w, ref.h, ref.d], T = [size.x, size.y, size.z], AX = ["x", "y", "z"];
  const span = (o) => { // 부모 안에서 본 가운데와 반 크기
    o.geometry.computeBoundingBox();
    const b = o.geometry.boundingBox, mid = b.getCenter(new THREE.Vector3());
    return { mid, c: mid.clone().multiply(o.scale).add(o.position), h: b.getSize(new THREE.Vector3()).multiply(o.scale).multiplyScalar(0.5) };
  };
  const s0 = span(slab0), rig = slab0.userData.rig || "sss";
  AX.forEach((ax, i) => {
    if (rig[i] !== "s") return;
    const lo = (L) => (i === 1 ? 0 : -L / 2), hi = (L) => (i === 1 ? L : L / 2);
    const a = s0.c[ax] - s0.h[ax] + lo(T[i]) - lo(R[i]), b = s0.c[ax] + s0.h[ax] + hi(T[i]) - hi(R[i]);
    slab.scale[ax] = slab0.scale[ax] * (b - a) / (2 * s0.h[ax]);
    slab.position[ax] = (a + b) / 2 - s0.mid[ax] * slab.scale[ax];
  });
  const s1 = span(slab);
  g.traverse((o) => {
    if (!o.isMesh || !o.name.startsWith("leaf_") || !src.has(o.name)) return;
    const t = src.get(o.name), p = span(t), r = t.userData.rig || "sss";
    AX.forEach((ax, i) => {
      const d = p.c[ax] - s0.c[ax], k = s1.h[ax] / s0.h[ax];
      if (r[i] === "s") o.scale[ax] = t.scale[ax] * k;
      const c = r[i] === "e" ? s1.c[ax] + (Math.sign(d) || 1) * (s1.h[ax] - (s0.h[ax] - Math.abs(d))) : s1.c[ax] + d * k;
      o.position[ax] = c - p.mid[ax] * o.scale[ax];
    });
  });
  return g;
}

// 폭 방향으로 같은 간격으로 늘어선 부품(파티션 살 slat0, slat1 …): 늘리면 간격은 그대로 두고 개수를 늘린다
const ROW = /^(slat)\d+$/;
function repeatRows(g, refW, w) {
  if (Math.abs(w - refW) < 1e-4) return;
  const rows = new Map();
  g.traverse((o) => { const m = o.isMesh && ROW.exec(o.name); if (m) rows.set(m[1], [...(rows.get(m[1]) || []), o]); });
  for (const [, parts] of rows) {
    const k = w / refW, sorted = parts.sort((a, b) => a.position.x - b.position.x);
    const xs = rowXs(sorted.map((o) => o.position.x / k), refW, w); // rig가 비율로 옮긴 자리를 기준 자리로 되돌려 본다
    const proto = sorted[0], parent = proto.parent;
    sorted.slice(xs.length).forEach((o) => parent.remove(o));
    xs.forEach((x, i) => {
      let o = sorted[i];
      if (!o) { o = proto.clone(); o.name = `${proto.name.replace(/\d+$/, "")}${i}`; parent.add(o); }
      o.position.x = x;
    });
  }
}

// ---------- 가구 무늬: 나뭇결과 천 짜임 (작은 그림 두 장을 모든 가구가 같이 쓴다) ----------
let woodTex = null, clothTex = null;
function canvasTexture(size, draw, colour) {
  const cv = document.createElement("canvas");
  cv.width = cv.height = size;
  draw(cv.getContext("2d"), size);
  const t = new THREE.CanvasTexture(cv);
  t.wrapS = t.wrapT = THREE.RepeatWrapping;
  if (colour) t.colorSpace = THREE.SRGBColorSpace;
  t.anisotropy = 4;
  return t;
}
/** 밝은 회색 나뭇결: 재질 색에 곱해져서 어떤 나무 색에도 쓴다. 결은 가로(U)로 흐른다 */
function woodTexture() {
  return (woodTex ??= canvasTexture(512, (g, n) => {
    g.fillStyle = "#f4f4f4";
    g.fillRect(0, 0, n, n);
    let seed = 11;
    const rnd = () => ((seed = (seed * 16807) % 2147483647) / 2147483647);
    for (let i = 0; i < 150; i++) { // 가는 결
      const y = rnd() * n, a = 0.03 + rnd() * 0.09, wob = 1 + rnd() * 5, ph = rnd() * 6.28;
      g.strokeStyle = `rgba(70,50,30,${a})`;
      g.lineWidth = 0.6 + rnd() * 1.6;
      g.beginPath();
      for (let x = 0; x <= n; x += 16) g.lineTo(x, y + Math.sin((x / n) * 6.283 + ph) * wob);
      g.stroke();
    }
    for (let i = 0; i < 9; i++) { // 넓은 띠: 판재마다 조금씩 다른 밝기
      const y = rnd() * n, h = 18 + rnd() * 50;
      g.fillStyle = rnd() > 0.5 ? "rgba(255,255,255,0.10)" : "rgba(60,40,20,0.05)";
      g.fillRect(0, y, n, h);
      if (y + h > n) g.fillRect(0, y - n, n, h); // 위아래가 이어지게
    }
  }, true));
}
/** 천 짜임: 씨줄·날줄이 엇갈린 옅은 무늬. 재질 색에 곱해진다 (울퉁불퉁 효과보다 가볍고 멀리서도 자글거리지 않는다) */
function clothTexture() {
  return (clothTex ??= canvasTexture(128, (g, n) => {
    g.fillStyle = "#f6f6f6";
    g.fillRect(0, 0, n, n);
    const c = 8;
    for (let y = 0; y < n; y += c) for (let x = 0; x < n; x += c) {
      const over = ((x + y) / c) % 2 === 0;
      const gr = over ? g.createLinearGradient(x, 0, x + c, 0) : g.createLinearGradient(0, y, 0, y + c);
      gr.addColorStop(0, "rgba(40,36,30,0.16)"); gr.addColorStop(0.5, over ? "rgba(255,255,255,0.10)" : "rgba(40,36,30,0.03)"); gr.addColorStop(1, "rgba(40,36,30,0.16)");
      g.fillStyle = gr;
      g.fillRect(x, y, c, c);
    }
  }, true));
}
/** 재질에 무늬를 입힌다. tex: "wood" 나뭇결 · "fabric" 천 짜임 · 그 밖은 민무늬. metal: 금속 느낌 */
export function dressMaterial(m, tex, metal = null) {
  m.userData.base ??= { roughness: m.roughness, metalness: m.metalness };
  const map = tex === "wood" ? woodTexture() : tex === "fabric" ? clothTexture() : null;
  if (m.map !== map) { m.map = map; m.needsUpdate = true; }
  if (metal !== null) {
    m.metalness = metal ? 0.9 : Math.min(m.userData.base.metalness, 0.3);
    m.roughness = metal ? 0.3 : m.userData.base.metalness > 0.5 ? 0.5 : m.userData.base.roughness;
  }
}

/** 고른 색을 가구의 부위별로 입힌다 (천·문짝·상판·다리 등). 재질은 가구마다 따로 쓴다.
 *  hex = 대표 부위 색, partColors = {부위: hex}. 나무 색을 고르면 나뭇결도 같이 입는다 */
export function tintFurniture(group, look, hex, partColors = null, topHex = null) {
  const chosen = partColours(look, hex, partColors, topHex);
  const todo = partsOf(look).filter((q) => chosen[q.key]);
  if (!todo.length) return;
  group.traverse((o) => {
    if (!o.isMesh) return;
    const q = todo.find((t) => t.mats.includes(o.material.name));
    if (!q) return;
    if (!o.userData.ownMaterial) { o.material = o.material.clone(); o.userData.ownMaterial = true; }
    const c = q.colours.find((x) => x.hex === chosen[q.key]);
    o.material.color.set(chosen[q.key]);
    // 팔레트에 없는 예전 색은 무늬를 그대로 둔다
    if (c) dressMaterial(o.material, c.tex || (o.material.userData.tex === "fabric" ? "fabric" : null), !!c.metal);
  });
}

/** 붙박이장 하나를 새 디자인으로 바꿔 그린다. 자리는 지금 보이는 곳 그대로. 아직 안 그려졌으면 false */
export function swapCloset(box, closet) {
  const old = box.parent?.children.find((o) => o.userData.objectId === box.name);
  if (!old || !closet.parts.length) return false;
  const now = builtinFurniture(closet.parts, closet);
  now.position.copy(old.position);
  now.quaternion.copy(old.quaternion);
  now.visible = old.visible;
  now.traverse((o) => { if (o.isMesh) { o.userData.kind = "object"; o.name = box.name; } });
  Object.assign(now.userData, old.userData);
  box.parent.add(now);
  old.removeFromParent();
  return true;
}

/** 스캔 가구 상자를 모델로 바꾼다. 상자는 안 보이게 두고 고르기(raycast)에만 쓴다. */
/** lookFor(id) = 그 가구를 그릴 모양을 따로 정할 때 (욕실 개수대는 세면대 basin). 없으면 종류·크기로 고른다 */
export function furnish(model, isCurrent, categoryOf = () => null, colorOf = () => null, partColorsOf = () => null, lookFor = () => null, closetOf = () => null) {
  const boxes = [];
  let ceiling = 0; // 천장 높이 = 가장 높은 벽
  model.traverse((o) => { if (o.isMesh && o.userData?.kind === "object") boxes.push(o); else if (o.isMesh && o.userData?.kind === "wall") ceiling = Math.max(ceiling, o.scale.y); });
  for (const box of boxes) {
    // 예전에 만든 집의 3D 파일에는 종류가 없다 → room.json의 종류로 채운다
    const cat = box.userData.category || categoryOf(box.name);
    if (!cat) continue;
    // 허리 높이 수납장은 주방 하부장(상판 있는 모델), 천장까지 닿거나 벽에 걸린 장은 민문 장 (furncolors.lookOf)
    // 바닥에 놓인 작은 상자(box)는 모델이 없어 아래에서 그냥 돌아가고, 스캔한 상자가 잰 치수 그대로 보인다
    const look = box.userData.builtin_parts?.length ? "storage" : lookFor(box.name) || lookOf(cat, box.scale.y, { base: box.position.y - box.scale.y / 2, ceiling, width: box.scale.x, depth: box.scale.z });
    // 스캔 레인지가 몇 cm 두께면 상판에 얹힌 쿡탑이다: 서 있는 레인지 모델을 눌러 담지 않고 검은 유리판으로
    const flat = cat === "stove" && box.scale.y < COOKTOP_MAX_M;
    const closet = closetOf(box.name), built = closet?.parts || box.userData.builtin_parts;
    (built?.length ? Promise.resolve({ builtin: built }) : flat ? Promise.resolve({ cooktop: true }) : furnitureTemplate(look)).then((t) => {
      if (!t || !isCurrent()) return;
      const fitted = t.builtin ? builtinFurniture(t.builtin, closet || box.userData.builtin_design) : t.cooktop ? cooktop(box.scale) : fitFurniture(t.scene, t.ref, box.scale);
      if (sharesTop(box.userData.joined, look)) flatTop(fitted);
      fitted.position.set(box.position.x, box.position.y - box.scale.y / 2, box.position.z);
      fitted.quaternion.copy(box.quaternion);
      if (!t.builtin) tintFurniture(fitted, look, colorOf(box.name), partColorsOf(box.name)); // 붙박이장 마감은 디자인에 들어 있다
      fitted.traverse((o) => { if (o.isMesh) { o.userData.kind = "object"; o.name = box.name; } });
      fitted.userData.objectId = box.name; // 집어 들 때 상자와 같이 움직인다
      box.material.visible = false;   // 그리지는 않고 고르기에만
      box.castShadow = false;
      (box.parent || model).add(fitted);
    });
  }
}

/** 맞붙은 하부장 상판: 모서리를 굴린 상판 대신 모서리 없는 판을 같은 자리·재질로 둔다. 옆 장 판과 면이 이어져 한 장으로 보인다 */
function flatTop(g) {
  const tops = [];
  g.traverse((o) => { if (o.isMesh && o.material?.name === "stone") tops.push(o); });
  for (const o of tops) {
    o.geometry.computeBoundingBox();
    const b = o.geometry.boundingBox, size = b.getSize(new THREE.Vector3()).multiply(o.scale);
    const slab = new THREE.Mesh(new THREE.BoxGeometry(size.x, size.y, size.z), o.material);
    slab.position.copy(b.getCenter(new THREE.Vector3()).multiply(o.scale).add(o.position));
    slab.quaternion.copy(o.quaternion);
    slab.name = o.name;
    slab.castShadow = slab.receiveShadow = true;
    slab.userData = { ...o.userData };
    o.parent.add(slab);
    o.removeFromParent();
  }
}

const COOKTOP_MAX_M = 0.2;
let cooktopMat = null;
function cooktop(size) {
  cooktopMat ||= new THREE.MeshStandardMaterial({ color: 0x18191b, roughness: 0.22, metalness: 0.1 });
  const g = new THREE.Group(), m = new THREE.Mesh(new THREE.BoxGeometry(1, 1, 1), cooktopMat);
  m.scale.copy(size);
  m.position.y = size.y / 2;
  m.castShadow = m.receiveShadow = true;
  m.userData.shared = true;
  g.add(m);
  return g;
}

// ---------- 방 다듬기 ----------
let plankTex = null;
function plankTexture() {
  if (plankTex) return plankTex;
  // 밝은 회색조 마루 무늬: 재질 색(마감재에서 고른 바닥 색)이 곱해져 색이 정해진다
  const cv = document.createElement("canvas");
  cv.width = cv.height = 1024;
  const g = cv.getContext("2d");
  const rows = 13, rowH = 1024 / rows;
  let seed = 7;
  const rnd = () => ((seed = (seed * 16807) % 2147483647) / 2147483647);
  for (let r = 0; r < rows; r++) {
    let x = -rnd() * 400;
    while (x < 1024) {
      const len = 300 + rnd() * 260, v = 215 + rnd() * 40;
      g.fillStyle = `rgb(${v},${v - 6},${v - 14})`;
      g.fillRect(x, r * rowH, len, rowH);
      for (let k = 0; k < 6; k++) { // 나뭇결
        g.strokeStyle = `rgba(90,60,30,${0.04 + rnd() * 0.05})`;
        g.beginPath();
        const y = r * rowH + rnd() * rowH;
        g.moveTo(x, y);
        g.bezierCurveTo(x + len * 0.3, y + (rnd() - 0.5) * 8, x + len * 0.7, y + (rnd() - 0.5) * 8, x + len, y);
        g.stroke();
      }
      g.fillStyle = "rgba(60,40,20,.35)";
      g.fillRect(x, r * rowH, 2, rowH);       // 판 이음
      x += len;
    }
    g.fillStyle = "rgba(60,40,20,.3)";
    g.fillRect(0, r * rowH, 1024, 2);
  }
  plankTex = new THREE.CanvasTexture(cv);
  plankTex.colorSpace = THREE.SRGBColorSpace;
  plankTex.wrapS = plankTex.wrapT = THREE.RepeatWrapping;
  plankTex.anisotropy = 8;
  return plankTex;
}

const worldBox = (src, w, h, d, mat, y) => {
  const m = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), mat);
  m.position.copy(src.position);
  if (y !== undefined) m.position.y = y;
  m.quaternion.copy(src.quaternion);
  m.castShadow = false;
  m.receiveShadow = true;
  return m;
};

// ---------- 실제 채광용 그림자 껍데기 ----------
// 화면에는 안 그리고(colorWrite 끔) 해 그림자만 낸다: 창 자리를 뺀 벽 조각 + 천장.
// 그래서 해는 창으로만 들어오고, 컷어웨이로 흐리게 한 앞벽도 그림자는 그대로 낸다.
const SHADOW_ONLY = new THREE.MeshBasicMaterial({ colorWrite: false, depthWrite: false });

/** 벽 하나(단위 상자 × scale)에서 창·문 구멍을 뺀 조각들 [u0, u1, v0, v1] (벽 가운데 기준, m) */
export function wallPieces(L, H, holes) {
  // 구멍 가장자리마다 벽을 세로로 자르고, 칸마다 그 칸에 걸친 구멍들의 높이를 합친 나머지만 벽으로 둔다.
  // 구멍이 겹쳐도(창 자리에 단 문) 한 구멍의 창턱 밑 벽이 다른 구멍을 메우지 않는다
  const hs = holes.map(([a, b, c, d]) => [Math.max(-L / 2, a), Math.min(L / 2, b), Math.max(-H / 2, c), Math.min(H / 2, d)])
    .filter(([a, b, c, d]) => b - a > 1e-6 && d - c > 1e-6);
  const xs = [...new Set([-L / 2, L / 2, ...hs.flatMap(([a, b]) => [a, b])])].sort((a, b) => a - b), out = [];
  for (let i = 0; i + 1 < xs.length; i++) {
    const a = xs[i], b = xs[i + 1];
    if (b - a < 1e-6) continue;
    const spans = hs.filter((h) => h[0] < b - 1e-6 && h[1] > a + 1e-6).map((h) => [h[2], h[3]]).sort((p, q) => p[0] - q[0]);
    let v = -H / 2;
    const solid = [];
    for (const [c, d] of spans) { if (c > v + 1e-3) solid.push([v, c]); v = Math.max(v, d); }
    if (v < H / 2 - 1e-3) solid.push([v, H / 2]);
    for (const [c, d] of solid) { // 바로 왼쪽 조각과 높이가 같으면 이어 붙인다 (조각 수를 예전처럼 적게)
      const last = out.find((p) => Math.abs(p[1] - a) < 1e-9 && Math.abs(p[2] - c) < 1e-9 && Math.abs(p[3] - d) < 1e-9);
      if (last) last[1] = b; else out.push([a, b, c, d]);
    }
  }
  return out;
}

/** 조각들을 벽 한 장의 모양으로 합친다 (벽은 1×1×1 상자를 늘린 것이라 0~1 좌표로 만든다). */
export function piecesGeometry(pieces, L, H) {
  const pos = [], nor = [], uv = [];
  for (const [u0, u1, v0, v1] of pieces) {
    const b = new THREE.BoxGeometry((u1 - u0) / L, (v1 - v0) / H, 1).toNonIndexed();
    b.translate((u0 + u1) / 2 / L, (v0 + v1) / 2 / H, 0);
    const P = b.attributes.position.array;
    pos.push(...P);
    nor.push(...b.attributes.normal.array);
    for (let i = 0; i < P.length; i += 3) uv.push(P[i] + 0.5, P[i + 1] + 0.5); // 벽지 무늬가 조각마다 끊기지 않게
    b.dispose();
  }
  const g = new THREE.BufferGeometry();
  g.setAttribute("position", new THREE.Float32BufferAttribute(pos, 3));
  g.setAttribute("normal", new THREE.Float32BufferAttribute(nor, 3));
  g.setAttribute("uv", new THREE.Float32BufferAttribute(uv, 2));
  return g;
}

/** 방마다 벽지가 다른 벽: 창·문 구멍을 낸 조각을 방 경계에서 한 번 더 잘라, 면마다 그 구간 방의 재질 번호로 묶는다.
 *  userData.paint = [[u0, u1, 앞면(+z) 재질, 뒷면(-z) 재질]] (벽 가운데 기준 m). 옆·윗면은 앞면 재질 */
export function paintWall(w) {
  const parts = w.userData.paint;
  if (!parts) return;
  const L = w.scale.x, H = w.scale.y, pieces = [];
  for (const p of wallPieces(L, H, w.userData.holes || [])) {
    for (const [a, b] of parts) { const u0 = Math.max(p[0], a), u1 = Math.min(p[1], b); if (u1 - u0 > 1e-4) pieces.push([u0, u1, p[2], p[3]]); }
  }
  const geo = piecesGeometry(pieces, L, H), pos = geo.attributes.position, nor = geo.attributes.normal, tri = [];
  for (let t = 0; t < pos.count; t += 3) {
    const u = ((pos.getX(t) + pos.getX(t + 1) + pos.getX(t + 2)) / 3) * L;
    const c = parts.find(([a, b]) => u >= a - 1e-4 && u <= b + 1e-4) || parts[0];
    tri.push([nor.getZ(t) < -0.5 ? c[3] : c[2], t]);
  }
  tri.sort((x, y) => x[0] - y[0] || x[1] - y[1]);
  geo.setIndex(tri.flatMap(([, t]) => [t, t + 1, t + 2]));
  tri.forEach(([m], i) => { const g = geo.groups.at(-1); if (g?.materialIndex === m) g.count += 3; else geo.addGroup(i * 3, 3, m); });
  if (w.geometry !== w.userData.solid) w.geometry.dispose();
  w.userData.solid ??= w.geometry;
  w.geometry = geo;
}

/** 벽 기준으로 본 창 자리들. spots: [{x, y, z, w, h}] 창 가운데와 크기 (m) */
function holesOn(w, spots, inv, p) {
  const L = w.scale.x, T = w.scale.z, holes = [];
  inv.compose(w.position, w.quaternion, ONE).invert();
  for (const s of spots) {
    if (s.visualPocket && s.wall_id !== w.name) continue;
    p.set(s.x, s.y, s.z).applyMatrix4(inv);
    if (Math.abs(p.z) > T / 2 + 0.06 || Math.abs(p.x) > L / 2 + s.w / 2) continue;
    holes.push([p.x - s.w / 2, p.x + s.w / 2, p.y - s.h / 2, p.y + s.h / 2]);
  }
  return holes;
}
const ONE = new THREE.Vector3(1, 1, 1);
const REPLACE_MIN_M = 0.05; // 새 문이 원래 문·창과 이만큼은 겹쳐야 바꾼 것으로 본다 (walk.js replacedOpenings와 같다)
const spotsOf = (meshes) => meshes.map((o) => ({ x: o.position.x, y: o.position.y, z: o.position.z, w: o.scale.x, h: o.scale.y }));


/** 걸레받이: 바닥까지 내려오는 문·유리문 자리는 비운다. 벽이 뚫릴 때마다 다시 맞춘다 */
function fitBaseboard(w) {
  const bb = w.userData.baseboard;
  if (!bb) return;
  const L = w.scale.x, H = w.scale.y, cuts = (w.userData.holes || []).filter((h) => h[2] < -H / 2 + BASEBOARD_H + 0.02);
  const runs = wallPieces(L, H, cuts.map(([a, b]) => [a, b, -H / 2, H / 2])).filter(([a, b]) => b - a > 0.01);
  bb.geometry.dispose();
  bb.geometry = runs.length
    ? mergeGeometries(runs.map(([a, b]) => new THREE.BoxGeometry(b - a, BASEBOARD_H, w.scale.z + 0.024).translate((a + b) / 2, 0, 0)))
    : new THREE.BufferGeometry();
}

/** 창 유리: 그림 없이 맑게 비치고 방이 살짝 어린다 (겹유리라 여러 장이 겹쳐도 뿌옇지 않게 옅게) */
export const GLASS_OPACITY = 0.07;
export function glassLook(m) {
  if (m.map) { m.map = null; m.needsUpdate = true; } // 유리에는 그림을 두지 않는다
  m.color.set(0x56707a); // 어두운 청록: 밝은 조명에서도 유리가 하얗게 뜨지 않는다
  Object.assign(m, { transparent: true, opacity: GLASS_OPACITY, roughness: 0.85, metalness: 0, depthWrite: false, envMapIntensity: 0.2, forceSinglePass: true }); // 매끈하게 두면 조명이 흰 점으로 맺힌다
  return m;
}

/** 창·문이 있는 자리의 벽을 뚫는다. 유리 너머에는 그림을 두지 않는다: 맑은 유리로 바깥이 그대로 보인다.
 *  extra = 새로 단 문·창·유리문 자리 (바뀔 때마다 다시 부른다). block = 세운 벽 자리: 뚫지 않고 그 자리 원래 문·창만 없앤다.
 *  along = 단 것의 벽 방향 [x, z] (주면 나란한 벽의 문·창만 바꾼다) */
export function cutWalls(model, extra = []) {
  const walls = [], wins = [], doors = [];
  model.traverse((o) => {
    if (!o.isMesh) return;
    if (o.userData?.kind === "wall") walls.push(o);
    else if (o.userData?.kind === "window" && o.visible) wins.push(o);
    else if ((o.userData?.kind === "door" || o.userData?.kind === "opening") && o.visible) doors.push(o); // 트인 곳도 문처럼 뚫는다
  });
  // 예전에 붙이던 창밖 그림(하늘·구름·먼 동네)이 남아 있으면 치운다
  const old = model.getObjectByName("outside");
  if (old) { old.traverse((o) => { o.geometry?.dispose(); o.material?.dispose(); }); model.remove(old); }
  // 원래 문·창 자리에 새로 단 문·창·세운 벽(block): 새로 놓은 것이 그 자리를 차지한다 (지예, 2026-12-09).
  // 원래 문·창은 구멍도 모델도 없애고, 새 문·창 구멍만 뚫는다. 떼거나 되돌리면 원래 것이 돌아온다
  const inv = new THREE.Matrix4(), p = new THREE.Vector3(), ax = new THREE.Vector3();
  for (const o of [...wins, ...doors]) {
    inv.compose(o.position, o.quaternion, ONE).invert();
    ax.set(1, 0, 0).applyQuaternion(o.quaternion);
    const r = extra.some((s) => {
      if (s.visualPocket) return false;
      if (s.along && Math.abs(s.along[0] * ax.x + s.along[1] * ax.z) < 0.9) return false; // 그 벽에 나란히 단 것만
      p.set(s.x, s.y, s.z).applyMatrix4(inv);
      return Math.abs(p.z) < o.scale.z / 2 + 0.2 && (o.scale.x + s.w) / 2 - Math.abs(p.x) > REPLACE_MIN_M && (o.scale.y + s.h) / 2 - Math.abs(p.y) > REPLACE_MIN_M;
    });
    o.userData.replaced = r;
    const doorReplaced = model.userData.replacedOpenings?.has(o.name);
    for (const m of o.userData.drawn || []) m.visible = !r && !doorReplaced && !m.userData.gone;
    if (o.userData.drawn) o.material.visible = !r && !doorReplaced && !o.userData.fitted;
  }
  const kept = (list) => spotsOf(list.filter((o) => !o.userData.replaced)), cuts = extra.filter((s) => !s.block);
  // 문 자리도 벽을 뚫는다 (문짝이 그 자리를 채운다)
  const spots = [...kept(wins), ...cuts.filter((s) => !s.door)], doorSpots = [...kept(doors), ...cuts.filter((s) => s.door)];
  walls.forEach((w) => {
    const holes = [...holesOn(w, spots, inv, p), ...holesOn(w, doorSpots, inv, p)];
    const key = holes.map((h) => h.map((v) => v.toFixed(3)).join(",")).join("|");
    w.userData.solid ??= w.geometry;
    w.userData.holes = holes;
    if ((w.userData.holeKey ?? "") === key) return;
    fitBaseboard(w);
    if (w.geometry !== w.userData.solid) w.geometry.dispose();
    w.userData.holeKey = key;
    w.geometry = holes.length ? piecesGeometry(wallPieces(w.scale.x, w.scale.y, holes), w.scale.x, w.scale.y) : w.userData.solid;
    paintWall(w); // 방마다 벽지가 다르면 방 경계에서도 자른다
  });
}

/** 벽 고르기(철거·고치기)에서 광선이 처음 닿는 벽 메시. 문·창·트인 곳 구멍도 그 벽으로 친다:
 *  뚫기 전 벽 상자(userData.solid)로도 맞혀서, 구멍으로 빠져나가 뒤쪽 먼 벽이 골라지지 않게 한다.
 *  벽 조각이나 문·창 상자(openingWall(id) = 그 문·창이 달린 벽)가 상자 자리 바로 뒤에서 맞으면 그쪽:
 *  나란히 겹친 새시의 창을 누르면 안쪽 벽이 아니라 새시.
 *  seen(벽) = 그 벽 면이 눈에 막히는가: 흐린 벽(카메라 쪽, cutaway) 면은 비쳐 보이는 대로 건너뛰고 그 너머 벽·문·창을 고른다.
 *  문·창 상자는 벽이 흐려도 보이니 그대로 친다 (흐린 벽의 문을 누르면 그 벽, 흐린 벽 면 너머 문도 그 문의 벽).
 *  흐린 벽 면밖에 안 맞으면 흐린 벽도 막는 것으로 본다 */
const wallRay = new THREE.Ray(), wallInv = new THREE.Matrix4(), wallHitP = new THREE.Vector3(), wallCaster = new THREE.Raycaster();
const NEAR_HIT_M = 0.5;
export function wallUnderRay(model, ray, openingWall = null, out = null, seen = null) { // out.opening: 문·창 상자를 눌렀으면 그 id
  let best = null, bestD = Infinity, faded = false;
  const walls = [], boxes = [];
  model?.traverse((o) => {
    if (!o.isMesh || !o.visible) return;
    const k = o.userData?.kind;
    if (openingWall && !o.userData.shared && (k === "door" || k === "window" || k === "opening")) boxes.push(o);
    if (k !== "wall" || !o.name) return;
    walls.push(o);
    const g = o.userData.solid || o.geometry;
    if (!g.boundingBox) g.computeBoundingBox();
    wallRay.copy(ray).applyMatrix4(wallInv.copy(o.matrixWorld).invert());
    if (!wallRay.intersectBox(g.boundingBox, wallHitP)) return;
    const d = wallHitP.applyMatrix4(o.matrixWorld).distanceTo(ray.origin);
    if (seen && !seen(o)) { faded = true; return; }
    if (d < bestD) { bestD = d; best = o; }
  });
  if (out) out.opening = null;
  if (!best && !faded) return null;
  wallCaster.ray.copy(ray);
  const wallOf = (o) => (o.userData.kind === "wall" ? o : walls.find((w) => w.name === openingWall(o.name)));
  const blocks = (o) => o.userData.kind !== "wall" || !seen || seen(o);
  const h = wallCaster.intersectObjects([...walls, ...boxes], false).find((q) => blocks(q.object) && wallOf(q.object));
  if (!best) { // 흐린 벽뿐: 문·창을 눌렀으면 그 벽, 아니면 흐린 벽도 막는 것으로
    if (!h) return wallUnderRay(model, ray, openingWall, out);
    if (out) out.opening = h.object.name;
    return wallOf(h.object);
  }
  const near = h && h.distance <= bestD + NEAR_HIT_M;
  if (out && near && h.object.userData.kind !== "wall") out.opening = h.object.name;
  return near ? wallOf(h.object) : best;
}

/** 광선이 dist(m)보다 앞에서 보이는 벽 면에 막히는가: 누른 물건이 벽 건너편이면 고르지 않는다 (지예 12-22).
 *  뚫은 문·창 구멍은 지나가고, 숨긴 벽과 seen(벽)이 false인 흐린 벽은 안 막는다.
 *  벽에 바짝 붙거나 조금 박힌 물건(벽 앞면 뒤 5 cm 안)은 가린 것으로 안 친다 */
const BLOCK_SLACK_M = 0.05, blockHits = [];
export function wallBlocks(model, ray, dist, seen = null) {
  const drawn = (o) => [].concat(o.material).some((m) => m && m.visible !== false && m.colorWrite !== false); // 그림자만 내는 벽 조각 등은 안 막는다
  const shown = (o) => { if (!drawn(o)) return false; for (let n = o; n && n !== model; n = n.parent) if (!n.visible) return false; return true; };
  let blocked = false;
  wallCaster.ray.copy(ray);
  model?.traverse((o) => {
    if (blocked || !o.isMesh || o.userData?.kind !== "wall" || !shown(o) || (seen && !seen(o))) return;
    blockHits.length = 0;
    o.raycast(wallCaster, blockHits);
    blocked = blockHits.some((h) => h.distance < dist - BLOCK_SLACK_M);
  });
  return blocked;
}

export function shadowShell(model, extra = []) {
  const g = new THREE.Group();
  g.name = "shadowShell";
  const walls = [], ops = [];
  let floor = null;
  model.traverse((o) => {
    const k = o.userData?.kind;
    if (!o.isMesh) return;
    if (k === "wall") walls.push(o);
    else if ((k === "window" || k === "door" || k === "opening") && !o.userData.replaced) ops.push(o); // 새로 단 것으로 바뀐 문·창은 빼고
    else if (k === "floor") floor = o;
  });
  const inv = new THREE.Matrix4(), p = new THREE.Vector3();
  const top = walls.length ? ceilingHeight(walls.map((w) => w.position.y + w.scale.y / 2)) : 0; // 낮은 벽 위로 틈이 안 생기게 (walk.js)
  for (const w of walls) {
    const L = w.scale.x, H = w.scale.y, T = w.scale.z;
    inv.compose(w.position, w.quaternion, new THREE.Vector3(1, 1, 1)).invert();
    const holes = holesOn(w, [...spotsOf(ops), ...extra], inv, p);
    const frame = new THREE.Group();
    frame.position.copy(w.position);
    frame.quaternion.copy(w.quaternion);
    for (const [u0, u1, v0, v1] of wallPieces(L, H, holes)) {
      const m = new THREE.Mesh(new THREE.BoxGeometry(u1 - u0, v1 - v0, T), SHADOW_ONLY);
      m.position.set((u0 + u1) / 2, (v0 + v1) / 2, 0);
      m.castShadow = true;
      m.userData.shadowOnly = true;
      frame.add(m);
    }
    g.add(frame);
  }
  if (floor) {
    const c = new THREE.Mesh(new THREE.BoxGeometry(floor.scale.x + 0.4, 0.06, floor.scale.z + 0.4), SHADOW_ONLY);
    c.position.set(floor.position.x, (top || 2.4) + 0.03, floor.position.z);
    c.castShadow = true;
    c.userData.shadowOnly = true;
    g.add(c);
    // 1인칭 둘러보기에서 보이는 천장 자리
    g.userData.ceiling = { x: floor.position.x, z: floor.position.z, w: floor.scale.x, d: floor.scale.z, y: top || 2.4 };
  }
  g.traverse((o) => { o.raycast = () => {}; }); // 고르기에 안 잡히게
  return g;
}

/** 고른 실제 벽지·바닥재 질감을 입힌다. size = 덮을 면의 (가로, 세로) m */
function finishMaterial(finish, color, w, h, extra = {}) {
  const map = finishTexture(finish), tm = tileMeters(finish);
  map.repeat.set(Math.max(1, w / tm), Math.max(1, h / tm));
  return new THREE.MeshStandardMaterial({ color, map, bumpMap: map, bumpScale: BUMP[finish.texture] ?? 0.004,
    roughness: ROUGH[finish.texture] ?? 0.9, envMapIntensity: finish.texture === "stone" ? 0.6 : 0.3, ...extra });
}

/** 바닥 모양 [[x, z], ...] → 눕히면 그 자리에 오는 면. 무늬는 네모 바닥과 같은 크기로 깔린다 */
export function outlineGeometry(outline) {
  const rings = Array.isArray(outline[0]?.[0]) ? outline : [outline]; // 방마다 따로인 스캔 바닥은 여러 모양
  const geo = new THREE.ShapeGeometry(rings.map((r) => new THREE.Shape(r.map(([x, z]) => new THREE.Vector2(x, -z)))));
  const xs = rings.flat().map((p) => p[0]), zs = rings.flat().map((p) => p[1]);
  const x0 = Math.min(...xs), z0 = Math.min(...zs), w = Math.max(...xs) - x0 || 1, d = Math.max(...zs) - z0 || 1;
  const pos = geo.attributes.position, uv = geo.attributes.uv;
  for (let i = 0; i < pos.count; i++) uv.setXY(i, (pos.getX(i) - x0) / w, (-pos.getY(i) - z0) / d);
  return geo;
}

const polyArea = (q) => Math.abs(q.reduce((s, [x, z], i) => { const [x2, z2] = q[(i + 1) % q.length]; return s + x * z2 - x2 * z; }, 0)) / 2;
const inPoly = ([x, z], q) => { let c = false; for (let i = 0, j = q.length - 1; i < q.length; j = i++) { const [ax, az] = q[i], [bx, bz] = q[j]; if ((az > z) !== (bz > z) && x < ax + ((z - az) * (bx - ax)) / (bz - az)) c = !c; } return c; };
/** (x, z)가 들어 있는 칠한 방·영역 id (finishes.rooms[id].polygon, 겹치면 작은 것). 없으면 null: 보처럼 벽면 구간이 없는 것의 벽지 */
export function paintedRoomAt(finishes, x, z) {
  const hit = Object.entries(finishes.rooms || {}).filter(([, v]) => v.polygon?.length >= 3 && inPoly([x, z], v.polygon));
  return hit.sort((a, b) => polyArea(a[1].polygon) - polyArea(b[1].polygon))[0]?.[0] ?? null;
}

/** 직접 세운 벽(decor:wall)에 바를 벽지 {finish, tone}: 양쪽 면 앞 자리 중 칠한 방·영역 것, 없으면 집 전체 벽지(finishes.wall·wallTone).
 *  그 벽에 직접 고른 색(hex·부위 색)이 있으면 null (고른 색 그대로). 벽지를 새로 칠하면 서버가 그 색을 지운다
 *  shortcut: 벽 하나에 벽지 하나 (두 방 사이에 세운 벽도 먼저 찾은 쪽 방 것). 면마다 다르게 하려면 wall 메시를 면별 재질로 나눈다 */
export function builtWallLook(finishes, p) {
  if (p.hex || p.part_colors) return null;
  const a = (p.yaw_rad ?? Math.PI / 2) - Math.PI / 2, off = (p.size_m?.[2] || 0.1) / 2 + 0.15, [x, z] = p.center_xz;
  for (const k of [1, -1]) {
    const rid = paintedRoomAt(finishes, x - Math.sin(a) * off * k, z + Math.cos(a) * off * k);
    if (rid) return finishes.rooms[rid];
  }
  return finishes.wall ? { finish: finishes.wall, tone: finishes.wallTone } : null;
}

export { finishMaterial };

/** 바닥 마루, 벽 걸레받이, 창 유리·창틀, 문 나무·문틀. 반환: 컷어웨이(앞쪽 벽 흐리게)에 넣을 메시들
 *  finishes = { wall?: 마감재, floor?: 마감재, rooms?: {room_id: {finish, tone}}, sides?: {wall_id: {left, right}}, floors?: {id: {finish, tone, polygon}} }
 *  (마감재 = data/finishes의 항목. rooms·sides는 방·영역마다 칠한 벽지: GET /rooms, floors는 방·영역마다 깐 바닥재)
 *  문·창 모델은 늦게 온다: 오면 later(메시들)로 알려 준다 (컷어웨이에 넣게) */
export function dressRoom(model, finishes = {}, isCurrent = () => true, later = () => {}) {
  const extra = [], add = [], openings = [];
  const trim = new THREE.MeshStandardMaterial({ color: 0xf3f2ee, roughness: 0.45 });
  model.traverse((o) => {
    if (!o.isMesh) return;
    const kind = o.userData?.kind, s = o.scale;
    if (kind === "floor") {
      let mat;
      if (finishes.floor) mat = finishMaterial(finishes.floor, o.material.color, s.x, s.z);
      else {
        const tex = plankTexture().clone();
        tex.needsUpdate = true;
        tex.repeat.set(s.x / PLANK_M, s.z / PLANK_M);
        mat = new THREE.MeshStandardMaterial({ color: o.material.color, map: tex, roughness: 0.62, envMapIntensity: 0.35 });
      }
      const outline = o.userData.outlines || o.userData.outline; // 스캔 바닥 모양(방마다 여럿) 또는 바깥벽을 따라 깐다 (서버 glb.py floor_rings)
      const floor = new THREE.Mesh(outline ? outlineGeometry(outline) : new THREE.PlaneGeometry(s.x, s.z), mat);
      floor.rotation.x = -Math.PI / 2;
      if (outline) floor.position.y = 0.0005;
      else floor.position.set(o.position.x, 0.0005, o.position.z);
      floor.receiveShadow = true;
      floor.userData.kind = "floor";
      o.material.visible = false;
      add.push(floor);
    } else if (kind === "wall") {
      const old = o.material, keep = { transparent: old.transparent, opacity: old.opacity, depthWrite: old.depthWrite };
      // 방마다 벽지: 벽 면을 방 경계에서 잘라 구간마다 그 방 벽지를 바른다 (앞면 +z = 벽 start→end의 왼쪽)
      const whole = finishes.wall ? { finish: finishes.wall, tone: old.color } : null;
      const look = (rid) => (rid && finishes.rooms?.[rid]) || whole;
      const key = (f) => (f ? `${f.finish.id}|${new THREE.Color(f.tone).getHexString()}` : "");
      const side = finishes.rooms ? finishes.sides?.[o.name] : null;
      const at = (segs, t) => (Array.isArray(segs) ? segs : []).find(([a, b]) => t >= a - 1e-6 && t <= b + 1e-6)?.[2];
      const ts = [...new Set([0, 1, ...[...(side?.left || []), ...(side?.right || [])].flatMap(([a, b]) => [a, b])])].sort((x, y) => x - y);
      const cuts = ts.slice(1).map((t1, i) => {
        const t0 = ts[i], m = (t0 + t1) / 2, l = at(side?.left, m), r = at(side?.right, m);
        return [t0, t1, look(l || r), look(r || l)]; // 집 밖을 보는 면은 안쪽 면과 같게
      }).filter(([t0, t1]) => t1 - t0 > 1e-4);
      const looks = [], idx = (f) => { const k = key(f); let i = looks.findIndex((x) => key(x) === k); if (i < 0) { looks.push(f); i = looks.length - 1; } return i; };
      const parts = cuts.map(([t0, t1, l, r]) => [(t0 - 0.5) * s.x, (t1 - 0.5) * s.x, idx(l), idx(r)]);
      const make = (f) => (f ? finishMaterial(f.finish, f.tone, s.x, s.y, keep) : Object.assign(old.clone(), { roughness: 0.92 }));
      if (looks.length <= 1) { if (looks[0]) { o.material = make(looks[0]); old.dispose(); } else Object.assign(old, { roughness: 0.92 }); }
      else {
        o.material = looks.map(make);
        o.userData.paint = parts;
        paintWall(o);
        old.dispose();
      }
      const bb = worldBox(o, 1, 1, 1, trim.clone(), o.position.y - s.y / 2 + BASEBOARD_H / 2);
      o.userData.baseboard = bb;
      fitBaseboard(o);
      add.push(bb);
      extra.push(bb);
    } else if (kind === "beam") { // 보: 그 자리 방 벽지(방마다 칠했으면), 아니면 집 전체 벽지. 걸레받이 없음
      const old = o.material, room = finishes.rooms?.[paintedRoomAt(finishes, o.position.x, o.position.z)];
      if (room) { o.material = finishMaterial(room.finish, room.tone, s.x, s.y); old.dispose(); }
      else if (finishes.wall) { o.material = finishMaterial(finishes.wall, old.color, s.x, s.y); old.dispose(); }
      else old.roughness = 0.92;
    } else if (kind === "window" || kind === "door") {
      openings.push(o);
    } else if (kind === "opening") {
      o.material.visible = false; // 문 없이 트인 곳: 벽만 뚫고(cutWalls) 아무것도 안 단다. 상자는 고르기에만
    }
  });
  // 영역(방)마다 깐 바닥재: 그 모양대로 집 바닥 바로 위에 한 장 더 (finishes.floors = {id: {finish, tone, polygon}})
  for (const f of Object.values(finishes.floors || {})) {
    if (!(f.polygon?.length >= 3)) continue;
    const xs = f.polygon.map((p) => p[0]), zs = f.polygon.map((p) => p[1]);
    const zone = new THREE.Mesh(outlineGeometry(f.polygon), finishMaterial(f.finish, f.tone, Math.max(...xs) - Math.min(...xs), Math.max(...zs) - Math.min(...zs), { polygonOffset: true, polygonOffsetFactor: -1 })); // 집 바닥과 겹쳐 깜빡이지 않게
    zone.rotation.x = -Math.PI / 2;
    zone.position.y = 0.001;
    zone.receiveShadow = true;
    zone.userData.kind = "floor";
    add.push(zone);
  }
  add.forEach((m) => model.add(m));
  // 스캔한 문·창: 꾸미기의 문·창과 같은 모델을 그 자리 크기에 맞춰 단다. 원래 상자는 안 그리고 고르기에만 쓴다
  const mid = new THREE.Vector3(), house = new THREE.Vector3();
  let gotHouse = false; // glb.py 바닥 상자 가운데 = 벽 끝점 상자의 가운데 (평면도 문 기호와 같은 기준). 새로 깐 바닥보다 먼저 나온다
  model.traverse((o) => { if (!gotHouse && o.isMesh && o.userData?.kind === "floor") { house.copy(o.position); gotHouse = true; } });
  model.userData.doors = []; // 방문 문짝: 걸어 보기에서 다가가면 연다 (viewer.js)
  let nWalls = 0;
  model.traverse((o) => { if (o.isMesh && o.userData?.kind === "wall") { mid.add(o.position); nWalls += 1; } });
  mid.divideScalar(nWalls || 1);
  for (const o of openings) {
    const look = openingLook(o);
    const plain = plainOpening(o, trim); // 모델이 오기 전, 또는 못 받았을 때. 고정창·통창은 이것 그대로 (유리 한 장 + 틀)
    plain.forEach((m) => { m.userData.openingId = o.name; m.visible = !model.userData.replacedOpenings?.has(o.name); model.add(m); });
    extra.push(...plain);
    o.userData.drawn = [...plain]; // 이 문·창을 그린 것들: 새 문으로 바뀌면 cutWalls가 숨긴다
    if (!look) continue;
    furnitureTemplate(look).then((t) => {
      if (!t || !isCurrent() || !o.parent) return;
      const made = fittedOpening(o, t, mid, house, model.userData.doors);
      made.forEach(m => { m.userData.openingId = o.name; if (model.userData.replacedOpenings?.has(o.name)) m.visible = false; });
      plain.forEach((m) => { m.visible = false; m.userData.gone = true; });
      o.material.visible = false;
      o.userData.fitted = true;
      o.userData.drawn.push(...made);
      if (o.userData.replaced) made.forEach((m) => { m.visible = false; });
      new Set(made.map((m) => m.userData.root || m)).forEach((m) => model.add(m));
      later(made);
    });
  }
  return extra;
}

/** 스캔한 문·창 자리에 맞는 모델 종류: 바닥까지 내려오는 큰 창은 베란다 유리문, 넓으면 네 짝.
 *  편집기에서 고른 창 종류(glb extras style)가 있으면 그것을 따른다: 고정창·통창은 null(모델 없이 유리 + 틀), 미닫이는 2짝·4짝 */
export function openingLook(o) {
  const s = o.scale, low = o.position.y - s.y / 2, style = o.userData.style;
  if (o.userData.kind === "door") return "door";
  if (style === "fixed") return null;
  const floor = low < 0.4 && s.y >= 1.7;
  const four = style ? style === "sliding4" : s.x >= (floor ? WIDE_DOOR_M : WIDE_WINDOW_M);
  if (floor) return four ? "glassdoor4" : "glassdoor";
  return four ? "window4" : "window";
}
export const WIDE_DOOR_M = 3.2, WIDE_WINDOW_M = 2.4;
const SLIDE_OPEN = 0.92; // 미닫이 문짝이 다 열렸을 때 제 폭의 이만큼 비켜난다 (손잡이 쪽 끝은 문틀에 남는다)

/** 모델을 스캔한 자리 크기에 맞추고, 같은 재질끼리 한 덩이로 합친다 (창 하나에 그리는 횟수 서너 번). 안쪽 면이 방을 본다.
 *  방문은 문짝(leaf*)을 따로 떼어 경첩에 단다: 도면에서 읽은 문은 그린 대로, 모르는 것은 문 시작 쪽이 경첩이고 집 가운데 쪽으로 열린다 (walk.js doorHang).
 *  양개문(hinge both, 열리는 쪽을 몰라도)은 반 폭 문짝 두 장을 양 끝 경첩에 단다. doors에 문짝마다 {pivot, hinge, mid}를 넣어 둔다.
 *  미닫이문(walk.js isSliding)은 반 폭 문짝 두 장을 앞뒤 레일에 가운데가 겹치게 세운다. 돌지 않고 벽 줄을 따라 제 끝 쪽으로 비켜난다 (slide = 비켜나는 길이. 옆 벽이 있는 만큼만: walk.js slideReach) */
export function fittedOpening(o, t, roomMid, house, doors) {
  const s = o.scale, depth = Math.max(t.ref.d, s.z + 0.04), isDoor = o.userData.kind === "door";
  const g = (isDoor ? fitDoor : fitFurniture)(t.scene, t.ref, new THREE.Vector3(s.x, s.y, depth));
  const q = o.quaternion.clone(), front = new THREE.Vector3(0, 0, 1).applyQuaternion(q);
  const along = new THREE.Vector3(1, 0, 0).applyQuaternion(o.quaternion); // 벽 start → end (glb.py yaw)
  // 경첩 끝과 열리는 쪽은 walk.js doorHang 하나로 정한다: 도면에서 읽은 값(glb.py extras의 hinge·swing)은 그대로,
  // 모르는 것(스캔한 문, 도면에서 열리는 쪽을 못 읽은 문)은 문 시작 쪽 경첩·집 가운데 쪽
  const first = o.position.clone().addScaledVector(along, -s.x / 2), last = o.position.clone().addScaledVector(along, s.x / 2);
  const hang = isDoor ? doorHang(o.userData, [first.x, first.z], [last.x, last.z], [house.x, house.z]) : null;
  const atEnd = hang?.ends[0] === "end";
  const hinge = atEnd ? last : first;
  let mirror = false;
  if (isDoor) {
    const n = new THREE.Vector3(hang.n[0], 0, hang.n[1]); // 열리는 쪽 (평면 (x, y) = 3D (x, z))
    if (front.dot(n) < 0) q.multiply(new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(0, 1, 0), Math.PI));
    const x = new THREE.Vector3(1, 0, 0).applyQuaternion(q).dot(along);
    mirror = atEnd ? x > 0 : x < 0; // 모델 경첩(왼쪽 -x)을 경첩 끝으로
  } else if (front.dot(roomMid.clone().sub(o.position)) < 0) q.multiply(new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(0, 1, 0), Math.PI));
  const byMat = new Map(), leafMat = new Map();
  g.updateMatrixWorld(true);
  g.traverse((m) => {
    if (!m.isMesh) return;
    const geo = m.geometry.clone().applyMatrix4(m.matrixWorld);
    for (const k of Object.keys(geo.attributes)) if (!["position", "normal", "uv"].includes(k)) geo.deleteAttribute(k);
    const into = isDoor && m.name.startsWith("leaf") ? leafMat : byMat;
    if (!into.has(m.material.name)) into.set(m.material.name, { mat: m.material, geos: [] });
    into.get(m.material.name).geos.push(geo);
  });
  const merge = (groups) => {
    const out = [];
    for (const [name, { mat, geos }] of groups) {
      const merged = mergeGeometries(geos);
      geos.forEach((x) => x.dispose());
      if (!merged) continue;
      const m = new THREE.Mesh(merged, mat.clone());
      m.material.name = name;
      if (name === "glass") { glassLook(m.material); m.userData.baseOpacity = GLASS_OPACITY; m.renderOrder = 2; }
      else m.castShadow = true;
      m.receiveShadow = name !== "glass";
      m.userData.shared = true;
      m.raycast = () => {}; // 고르기는 원래 상자가 맡는다
      out.push(m);
    }
    return out;
  };
  const out = merge(byMat), leaf = merge(leafMat);
  if (!isDoor || !leaf.length) {
    for (const m of [...out, ...leaf]) { m.position.set(o.position.x, o.position.y - s.y / 2, o.position.z); m.quaternion.copy(q); }
    return [...out, ...leaf];
  }
  const root = new THREE.Group();
  root.position.set(o.position.x, o.position.y - s.y / 2, o.position.z);
  root.quaternion.copy(q);
  if (mirror) root.scale.x = -1;
  const box = new THREE.Box3();
  // 축 자리는 문짝 판(door_leaf)으로만 잰다: 손잡이·경첩까지 넣으면 앞으로 튀어나온 손잡이 끝이 축이 되어 열 때 문틀에서 떨어진다
  const slab = leaf.filter((m) => m.material.name === "door_leaf");
  (slab.length ? slab : leaf).forEach((m) => { m.geometry.computeBoundingBox(); box.union(m.geometry.boundingBox); });
  // 양개문(hinge both): 문짝을 경첩 쪽에서 문 가운데(모델 원점)까지 폭으로 줄여 두 장. 두 번째 장은 문 가운데를 두고
  // 거울로 뒤집어 반대 끝 경첩에 단다 (같은 쪽으로 열림, 두 장이 가운데에서 맞닿음)
  const sliding = isSliding(o.userData), both = sliding || hang.ends.length === 2, far = last;
  const leaves = both ? [leaf, leaf.map((m) => Object.assign(m.clone(), { raycast: m.raycast }))] : [leaf];
  leaves.forEach((meshes, i) => {
    const pivot = new THREE.Group(); // 경첩 축: 문짝 앞면 왼쪽 모서리
    pivot.position.set(box.min.x, 0, box.max.z);
    const full = box.max.x - box.min.x;
    let k = !both ? 1 : box.min.x < 0 ? Math.min(1, -box.min.x / full) : 0.5;
    if (sliding) { // 가운데에서 겹치게 조금 넓히고, 두 장을 앞뒤 레일로 나눈다
      k = Math.min(1, k + SLIDE_LAP_M / 2 / full);
      pivot.position.z += (i === 1 ? -1 : 1) * SLIDE_TRACK_M;
    }
    meshes.forEach((m) => {
      if (!slab.length || m.material.name === "door_leaf") m.scale.x = k, m.position.set(-box.min.x * k, 0, -box.max.z);
      else { // 손잡이·경첩은 문짝 폭을 줄여도 찌그러뜨리지 않고, 가까운 문짝 끝에서 같은 거리에 둔다
        m.geometry.computeBoundingBox();
        const right = m.geometry.boundingBox.getCenter(new THREE.Vector3()).x > (box.min.x + box.max.x) / 2;
        m.position.set(right ? k * (box.max.x - box.min.x) - box.max.x : -box.min.x, 0, -box.max.z);
      }
      pivot.add(m);
    });
    let hold = pivot;
    if (i === 1) { hold = new THREE.Group(); hold.scale.x = -1; hold.add(pivot); }
    root.add(hold);
    const at = i === 1 ? far : hinge;
    doors.push({ pivot, opening: o, hinge: [at.x, at.z], mid: [o.position.x, o.position.z], open: 0, ...(sliding ? { slide: slideReach(o.userData, (i === 0) === !atEnd ? "start" : "end", full * k * SLIDE_OPEN), x0: pivot.position.x } : {}) });
  });
  root.add(...out);
  const all = [...out, ...leaves.flat()];
  all.forEach((m) => { m.userData.root = root; });
  return all;
}

/** 모델 없이 그리는 단순한 문·창 (유리 한 장 + 틀). 모델을 못 받았을 때만 남는다 */
function plainOpening(o, trim) {
  const s = o.scale, isWin = o.userData.kind === "window", depth = s.z + 0.03, out = [];
  o.material = isWin
    ? glassLook(new THREE.MeshStandardMaterial())
    : new THREE.MeshStandardMaterial({ color: 0xbdb5a7, roughness: 0.6 });
  o.userData.baseOpacity = isWin ? GLASS_OPACITY : 1;
  const local = new THREE.Vector3();
  const piece = (w, h, dx, dy) => {
    const m = worldBox(o, w, h, depth, trim.clone());
    local.set(dx, dy, 0).applyQuaternion(o.quaternion);
    m.position.add(local);
    out.push(m);
  };
  piece(s.x, FRAME_W, 0, s.y / 2 - FRAME_W / 2);
  if (isWin) piece(s.x, FRAME_W, 0, -s.y / 2 + FRAME_W / 2);
  piece(FRAME_W, s.y, -s.x / 2 + FRAME_W / 2, 0);
  piece(FRAME_W, s.y, s.x / 2 - FRAME_W / 2, 0);
  return out;
}

/** 고를 수 있는 놓은 물건 면 → 그 물건 id. 리그 달린 가전은 그룹에만 id가 있어 면에서 위로 따라가 찾는다 (보이는 것만) */
export function placementMeshes(root) {
  const out = new Map();
  root.traverseVisible((o) => {
    if (!o.isMesh) return;
    let p = o;
    while (p && p !== root && !p.userData?.placementId) p = p.parent;
    if (p?.userData?.placementId) out.set(o, p.userData.placementId);
  });
  return out;
}
