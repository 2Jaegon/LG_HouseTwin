// 개구부 전용 문 레이어. 판정/pose는 doorfit.js가 계산하며 여기서는 검증된 GLB만 표시한다.
// LeafGeom만 크기를 맞추고 Leaf만 움직인다. 기본 문 숨김과 포켓 벽 표현은 로딩 성공 뒤에만 한다.
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { pose as doorPose } from './doorfit.js';

const MM = .001;
const descendants = (node, parent) => { for (let p = node?.parent; p; p = p.parent) if (p === parent) return true; return false; };
const finite = (values) => values.every(Number.isFinite);
const pocketConfirmed = (p) => !!(p && p.length_mm > 0 && p.depth_mm > 0 && p.structure_ok === true && p.services_ok === true && p.by);
const world = (F, x, z) => [F.origin[0] + F.ex[0] * x + F.ez[0] * z, F.origin[1] + F.ex[1] * x + F.ez[1] * z];
const topOf = (fit) => Math.max(...fit.moving.map((p) => p.y[1])) + .005;
const signature = (e) => JSON.stringify([e.pose, e.pocket, e.res.operation, e.res.fit, e.res.railLen]);

function validate(scene, operation) {
  if (!scene?.isObject3D) throw new Error('문 GLB에 장면이 없어요');
  const found = new Map();
  scene.traverse((o) => { if (['DoorAnchor', 'Leaf', 'LeafGeom', 'Rail', 'Frame', 'SidePanel'].includes(o.name)) {
    if (found.has(o.name)) throw new Error(`문 GLB ${o.name} 노드가 중복되어 있어요`); found.set(o.name, o);
  } });
  const anchor = found.get('DoorAnchor'), leaf = found.get('Leaf'), geom = found.get('LeafGeom');
  if (!anchor || !leaf || !geom) throw new Error('문 GLB의 DoorAnchor · Leaf · LeafGeom 노드를 확인해 주세요');
  if (leaf.parent !== anchor || geom.parent !== leaf) throw new Error('문 GLB LeafGeom은 Leaf 바로 아래, Leaf는 DoorAnchor 바로 아래여야 해요');
  if (anchor.position.length() > 1e-6 || anchor.quaternion.angleTo(new THREE.Quaternion()) > 1e-6 || anchor.scale.distanceTo(new THREE.Vector3(1, 1, 1)) > 1e-6) {
    throw new Error('문 GLB DoorAnchor 기준점·회전·단위 크기를 확인해 주세요');
  }
  let geometry = false; geom.traverse((o) => { if (o.isMesh) geometry = true; });
  if (!geometry) throw new Error('문 GLB LeafGeom에 문짝 형상이 없어요');
  for (const name of ['Rail', 'Frame', 'SidePanel']) {
    const fixed = found.get(name); if (fixed && (fixed.parent !== anchor || descendants(fixed, leaf))) throw new Error(`문 GLB ${name}은 움직이는 Leaf 밖에 있어야 해요`);
  }
  if (operation === 'wall_slide' && !found.has('Rail')) throw new Error('벽면형 문 GLB의 Rail 노드가 없어요');
  if (['pocket', 'swing'].includes(operation) && !found.has('Frame')) throw new Error('문 GLB의 Frame 노드가 없어요');
  return found;
}

function addPocketSkins(root, entry, material) {
  const { F, fit } = entry.res, len = entry.pocket.length_mm * MM;
  const dep = entry.pocket.depth_mm * MM, skin = (F.T - dep) / 2;
  // 판정과 다른 얇은 포켓을 임의로 만들지 않는다.
  if (!(skin > 0) || !(len > 0)) throw new Error('확인한 포켓 안쪽 폭이 벽 두께보다 작아야 해요');
  const top = topOf(fit), group = new THREE.Group(); group.name = 'PocketSkins'; group.userData.pocket = true;
  const mat = material?.clone() || new THREE.MeshStandardMaterial({ color: 0xe9e5de, roughness: .9 });
  for (const [z0, z1] of [[-skin, 0], [-F.T, -F.T + skin]]) {
    const mesh = new THREE.Mesh(new THREE.BoxGeometry(len, top, z1 - z0), mat);
    mesh.position.set(fit.W / 2 + len / 2, top / 2, (z0 + z1) / 2);
    mesh.castShadow = mesh.receiveShadow = true; mesh.userData.pocketSkin = true; group.add(mesh);
  }
  root.add(group);
}
function removeSkins(root) {
  for (const child of [...root.children]) if (child.userData.pocket) {
    root.remove(child); const materials = new Set();
    child.traverse((o) => { o.geometry?.dispose(); if (o.material) materials.add(o.material); }); materials.forEach((m) => m.dispose());
  }
}

/** options.load는 GLTFLoader.loadAsync와 같은 계약이며 테스트에서 느린/실패한 로딩을 재현할 수 있다. */
export function makeDoorLayer({ load = (url) => new GLTFLoader().loadAsync(url), onChange = () => {}, onError = () => {} } = {}) {
  const group = new THREE.Group(); group.name = 'opening-doors';
  const live = new Map(), templates = new Map(), hidden = new Map();
  let model = null, wallMatOf = null, alive = true, visibility = { openings: new Set(), walls: new Set() };
  let walking = null; // 걸어 보기 중: opening_id → 연 정도(0 닫힘 … 1 공간이 허락하는 만큼, 여닫이는 90°까지). null이면 저장한 열림
  /** 걸어 보기에서 Leaf를 t만큼 연 자리 (판정이 막힌 문은 안 열린다) */
  const walkLeaf = (root, e, t) => {
    if (e.res.F?.opening?.type !== 'door') return; // 트인 곳에 단 문은 걸어 보기가 지나가는 길로 보니 저장한 열림 그대로
    const r = e.res, top = r.fit.operation === 'swing' ? Math.min(r.limit || 0, 90) : r.limit || 0, q = doorPose(r, t * top);
    const leaf = root.getObjectByName('Leaf'); leaf.position.set(...q.leaf); leaf.rotation.set(0, q.rotY, 0);
  };
  const invisible = (e) => visibility.openings.has(e.opening_id) || visibility.walls.has(e.res.F.wall.wall_id);
  const renderable = (e) => e?.key && e.url && e.opening_id && e.res?.fit && !['hold', 'invalid'].includes(e.res.status)
    && ['door', 'opening'].includes(e.res.F?.opening?.type) && (e.res.operation !== 'pocket' || pocketConfirmed(e.pocket));
  const source = (o) => ['door', 'opening'].includes(o.userData?.kind) && o.isMesh;
  const hiddenSource = (o) => !!o.userData?.gone || !!o.userData?.replaced;

  // 감추기 전 가시성만 되돌리고 새로 교체되거나 폐기된 기본 문은 살리지 않는다.
  const restore = () => {
    for (const [o, prior] of hidden) {
      if (prior.material !== undefined) {
        if (o.material === prior.hiddenMaterial) {
          o.material = prior.material;
          // 기본 GLB가 늦게 온 경우 원본 스캔 상자는 계속 숨기고 새 기본 모델만 복원한다.
          if (o.userData.fitted) (Array.isArray(o.material) ? o.material : [o.material]).forEach((m) => { m.visible = false; });
        }
        const mats = Array.isArray(prior.hiddenMaterial) ? prior.hiddenMaterial : [prior.hiddenMaterial]; mats.forEach((m) => m.dispose());
      } else o.visible = hiddenSource(o) ? false : prior.visible;
    }
    hidden.clear();
  };
  const hide = (o, materialOnly, newlyHidden = false) => {
    if (hidden.has(o)) return;
    if (materialOnly) {
      const original = o.material, copy = Array.isArray(original) ? original.map((m) => m.clone()) : original.clone();
      (Array.isArray(copy) ? copy : [copy]).forEach((m) => { m.visible = false; });
      hidden.set(o, { material: original, hiddenMaterial: copy }); o.material = copy;
    } else { hidden.set(o, { visible: newlyHidden || o.visible }); o.visible = false; }
  };
  const mark = () => {
    restore();
    if (!model) return;
    const previous = model.userData.replacedOpenings || new Set();
    const active = new Set([...live.values()].filter((v) => v.root && !invisible(v.entry)).map((v) => v.entry.opening_id));
    const blocked = new Set([...live.values()].filter((v) => invisible(v.entry)).map((v) => v.entry.opening_id));
    model.userData.replacedOpenings = active;
    model.traverse((o) => {
      if (o === model) return;
      const id = o.userData?.openingId;
      if (id && (active.has(id) || blocked.has(id) || visibility.openings.has(id))) {
        // room3d가 replacedOpenings를 보고 처음부터 숨겨 붙인 기본 GLB도 제거 시 되살린다.
        hide(o, false, previous.has(id) && !hiddenSource(o) && !visibility.openings.has(id));
      }
      else if (source(o) && (blocked.has(o.name) || visibility.openings.has(o.name))) hide(o, false);
      else if (source(o) && active.has(o.name)) hide(o, true);
    });
  };
  const emit = () => { if (alive) onChange({ cuts: cuts(), ready: [...live].filter(([, v]) => v.root).map(([key]) => key) }); };
  const place = (root, e) => {
    const p = e.pose, { fit, operation } = e.res;
    if (!p || !finite([p.root.x, p.root.y, p.root.z, p.root.yaw, ...p.leaf, p.rotY, ...p.leafScale])) throw new Error('문 위치·크기 값이 올바르지 않아요');
    const nodes = validate(root, operation);
    root.position.set(p.root.x, p.root.y, p.root.z); root.rotation.set(0, p.root.yaw, 0); root.scale.set(p.root.mirror ? -1 : 1, 1, 1);
    const leaf = nodes.get('Leaf'); leaf.position.set(...p.leaf); leaf.rotation.set(0, p.rotY, 0);
    nodes.get('LeafGeom').scale.set(...p.leafScale);
    const rail = nodes.get('Rail'), frame = nodes.get('Frame'), side = nodes.get('SidePanel');
    if (rail) {
      rail.visible = operation === 'wall_slide';
      if (rail.visible) { const r = fit.rail; rail.position.set(r.x0, r.y0, 0); rail.scale.set(e.res.railLen * MM / r.nativeLen, 1, 1); }
    }
    if (frame) { frame.visible = operation !== 'wall_slide'; if (fit.frameScale) frame.scale.set(...fit.frameScale); }
    if (side && fit.frameScale) side.scale.set(fit.frameScale[0], fit.frameScale[1], 1);
    removeSkins(root);
    if (operation === 'pocket') addPocketSkins(root, e, wallMatOf?.(e.res.F.wall.wall_id));
    root.visible = !invisible(e);
    if (walking) walkLeaf(root, e, walking.get(e.opening_id) || 0);
  };
  const fail = (slot, error) => {
    if (!alive || live.get(slot.entry.key) !== slot) return;
    if (slot.root) { group.remove(slot.root); removeSkins(slot.root); slot.root = null; }
    templates.delete(slot.url); slot.error = error instanceof Error ? error : new Error(String(error));
    mark(); onError({ key: slot.entry.key, opening_id: slot.entry.opening_id, url: slot.url, message: slot.error.message }); emit();
  };
  const prepare = async (url, operation) => {
    if (!alive) throw new Error('문 미리보기가 닫혔어요');
    const gltf = templates.get(url) || await load(url);
    validate(gltf?.scene, operation);
    if (!alive) throw new Error('문 미리보기가 닫혔어요');
    templates.set(url, gltf); return gltf;
  };
  const start = (slot) => {
    slot.error = null;
    slot.pending = prepare(slot.url, slot.entry.res.operation).then((gltf) => {
      if (!alive || live.get(slot.entry.key) !== slot) return;
      const root = new THREE.Group(); root.name = `door:${slot.entry.key}`; root.userData.doorKey = slot.entry.key;
      const body = gltf.scene.clone(true); body.traverse((o) => { if (o.isMesh) { o.castShadow = o.receiveShadow = true; } }); root.add(body);
      try { place(root, slot.entry); } catch (e) { removeSkins(root); throw e; }
      slot.root = root; group.add(root); mark(); emit();
    }).catch((error) => fail(slot, error));
  };
  function cuts() {
    return [...live.values()].filter((v) => v.root && v.entry.res.operation === 'pocket' && !invisible(v.entry)).map(({ entry: e }) => {
      const { F, fit } = e.res, len = e.pocket.length_mm * MM, top = topOf(fit), c = world(F, fit.W / 2 + len / 2, -F.T / 2);
      return { x: c[0], y: F.sill + top / 2, z: c[1], w: len, h: top, door: true, along: [...F.ex],
        wall_id: F.wall.wall_id, opening_id: e.opening_id, visualPocket: true };
    });
  }
  const api = {
    group,
    attach(next, wallMaterial) {
      if (!alive) return;
      if (next !== model) { restore(); if (model) model.userData.replacedOpenings = new Set(); model = next || null; }
      if (wallMaterial) wallMatOf = wallMaterial;
      mark();
    },
    set(entries = []) {
      if (!alive) return [];
      const want = new Map(entries.filter(renderable).map((e) => [e.key, e]));
      for (const [key, slot] of live) if (!want.has(key) || want.get(key).url !== slot.url) {
        if (slot.root) { group.remove(slot.root); removeSkins(slot.root); } live.delete(key);
      }
      for (const e of want.values()) {
        const slot = live.get(e.key);
        if (slot) {
          const changed = slot.signature !== signature(e); slot.entry = e; slot.signature = signature(e);
          if (slot.root) { try { place(slot.root, e); } catch (error) { fail(slot, error); } }
          else if (slot.error && changed) start(slot);
        } else {
          const made = { entry: e, url: e.url, root: null, error: null, pending: null, signature: signature(e) }; live.set(e.key, made); start(made);
        }
      }
      mark(); return cuts();
    },
    setVisibility(state = {}) {
      visibility = { openings: new Set(state.hidden_openings || []), walls: new Set(state.hidden_walls || []) };
      for (const slot of live.values()) if (slot.root) slot.root.visible = !invisible(slot.entry);
      mark(); return cuts();
    },
    prepare,
    async awaitReady(key) {
      const slot = live.get(key); if (!slot) throw new Error('문 미리보기가 없어요');
      await slot.pending;
      if (!alive || live.get(key) !== slot) throw new Error('문 미리보기가 바뀌었어요');
      if (slot.error) throw slot.error; if (!slot.root) throw new Error('문 모델을 불러오는 중이에요'); return true;
    },
    retry(key) { const slot = live.get(key); if (alive && slot?.error) start(slot); },
    cuts,
    info(key) {
      const slot = live.get(key); if (!slot) return null;
      if (!slot.root) return { status: slot.error ? 'error' : 'loading', url: slot.url, error: slot.error?.message || null };
      const leaf = slot.root.getObjectByName('Leaf'), wp = new THREE.Vector3(); slot.root.updateMatrixWorld(true); leaf.getWorldPosition(wp);
      const rail = slot.root.getObjectByName('Rail'); let skins = 0, defaultHidden = 0;
      slot.root.traverse((o) => { if (o.userData.pocketSkin) skins++; });
      model?.traverse((o) => { if (o.userData?.openingId === slot.entry.opening_id && !o.visible) defaultHidden++; });
      return { status: 'ready', url: slot.url, leaf: wp.toArray().map((x) => Math.round(x * 1000) / 1000), leafLocalX_mm: Math.round(leaf.position.x * 1000),
        leafRotY_deg: Math.round(leaf.rotation.y * 1800 / Math.PI) / 10, mirror: slot.root.scale.x < 0,
        railScale: rail?.visible ? Math.round(rail.scale.x * 1000) / 1000 : null, defaultHidden, pocketSkins: skins };
    },
    openingOf(o) { while (o) { if (o.userData?.doorKey) return live.get(o.userData.doorKey)?.entry.opening_id || null; o = o.parent; } return null; },
    keys: () => [...live.keys()],
    /** 걸어 보기 들어갈 때 문을 다 닫고, 나올 때 저장한 열림으로 되돌린다 */
    walkMode(on) {
      walking = on ? new Map() : null;
      for (const slot of live.values()) if (slot.root) { try { place(slot.root, slot.entry); } catch (error) { fail(slot, error); } }
    },
    /** 걸어 보기에서 그 출입구에 단 문을 t(0 … 1)만큼 연다 */
    walkOpen(openingId, t) {
      if (!walking || walking.get(openingId) === t) return;
      walking.set(openingId, t);
      for (const slot of live.values()) if (slot.root && slot.entry.opening_id === openingId) walkLeaf(slot.root, slot.entry, t);
    },
    dispose() {
      if (!alive) return;
      alive = false; restore(); if (model) model.userData.replacedOpenings = new Set(); model = null;
      for (const slot of live.values()) if (slot.root) removeSkins(slot.root);
      live.clear(); group.clear(); templates.clear();
    },
  };
  return api;
}
