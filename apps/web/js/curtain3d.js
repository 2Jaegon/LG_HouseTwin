// 이중 커튼 3D. 커튼마다 GLB를 복제하고 레일 길이·칸 위치·모양 키 가중치만 바꾼다 (원단을 납작하게 줄이거나 숨기지 않는다).
// 판정·치수는 서버(scene_state.curtains[])가 정하고, 여기서는 그 값대로 그리기만 한다.
// 재질은 커튼마다 복제해서 겉 색은 그 커튼에만 바뀐다. 그림자를 드리우지 않아 조명·다른 가구에는 영향이 없다.
import * as THREE from '../vendor/three/three.module.min.js';

const HIDDEN = new Set(['relink', 'need_ceiling', 'blocked']);  // 그리지 않는 상태 (다시 연결·천장 높이 입력·못 놓음)
const LAYERS = ['inner', 'outer'];
const pad = (i) => String(i).padStart(2, '0');
const clamp = (v, a, b) => Math.min(b, Math.max(a, v));
const nodeIndex = new WeakMap();
const byName = (root) => {
  let map = nodeIndex.get(root);
  if (!map) { map = new Map(); root.traverse((o) => { if (o.name && !map.has(o.name)) map.set(o.name, o); }); nodeIndex.set(root, map); }
  return map;
};

/** 열림 f(0 닫힘 ~ 1 열림)일 때 한쪽 패널의 칸 위치(레일 가운데 기준 mm)와 stack 가중치. */
export function panelPose(panel, layer, f) {
  const lead = panel.lead_closed_mm + (panel.lead_open_mm - panel.lead_closed_mm) * f;
  const left = panel.fixed_mm < panel.lead_closed_mm;
  const p = Math.abs(lead - panel.fixed_mm) / panel.count;
  const weight = clamp((layer.pitch_closed_mm - p) / (layer.pitch_closed_mm - layer.pitch_stack_mm), -0.25, 1);
  const modules = Array.from({length: panel.count}, (_, i) => ({x_mm: left ? lead - (i + 1) * p : lead + i * p}));
  return {pitch_mm: p, weight, modules};
}

/** 지금 값에서 목표 쪽으로 한 프레임 (dur 동안 0→1). 넘치지 않고, 목표가 바뀌면 지금 자리에서 이어 간다. */
export function stepOpen(cur, target, dtMs, durMs = 1200) {
  const step = Math.max(0, dtMs) / durMs;
  return Math.abs(target - cur) <= step ? target : cur + Math.sign(target - cur) * step;
}

/** 복제한 GLB 장면에 레일·칸 상태를 적용한다. state = {inner, outer} 지금 열림 값. */
export function applyCurtainPose(root, spec, curtain, state) {
  const rail = curtain.rail, panels = curtain.panels;
  if (!rail || !panels) return;
  const n = byName(root), cap = spec.rail.cap_mm, len = rail.length_mm;
  const dy = (rail.y_mm - spec.ref.rail_top_mm) / 1000;
  (n.get('CurtainSet') || root).position.y = dy;
  const body = n.get('Rail_Body');
  if (body) body.scale.x = (len - 2 * cap) / 1000;
  for (const [s, sign] of [['L', -1], ['R', 1]]) { const c = n.get('Rail_Cap_' + s); if (c) c.position.x = sign * (len / 2 - cap / 2) / 1000; }
  const brackets = rail.mount === 'wall_top' ? rail.brackets || [] : [];
  for (let i = 0; i < spec.rail.brackets_max; i++) {
    const b = n.get('Rail_Bracket_' + pad(i + 1));
    if (!b) continue;
    b.visible = i < brackets.length;
    if (b.visible) b.position.x = brackets[i] / 1000;
  }
  for (const key of LAYERS) {
    const L = spec.layers[key];
    for (const side of ['L', 'R']) {
      const P = panels[key]?.[side];
      if (!P) continue;
      const pose = panelPose(P, L, clamp(state?.[key] ?? 0, 0, 1));
      for (let i = 0; i < L.modules_max; i++) {
        const m = n.get(`${L.prefix}_${side}_M${pad(i)}`);
        if (!m) continue;
        m.visible = i < P.count;  // 칸 수는 창 크기로 정해진 값: 여닫는 동안에는 바뀌지 않는다
        if (!m.visible) continue;
        m.position.x = pose.modules[i].x_mm / 1000;
        if (m.morphTargetInfluences) {
          const d = m.morphTargetDictionary || {};
          m.morphTargetInfluences[d.stack ?? 0] = pose.weight;
          m.morphTargetInfluences[d.drop ?? 1] = dy;  // 레일이 오른 만큼 밑단을 내려 바닥 틈을 그대로 둔다
        }
      }
    }
  }
}

export function createCurtainLayer(scene, {loadModel, wake = () => {}, onError = () => {}} = {}) {
  const group = new THREE.Group(); group.name = 'curtains'; scene.add(group);
  const items = new Map(), cache = new Map();
  let generation = 0, selected = null, disposed = false, highlight = null;
  const clearHighlight = () => { if (highlight) { group.remove(highlight); highlight.geometry.dispose(); highlight.material.dispose(); highlight = null; } };
  const mark = () => {
    clearHighlight();
    const it = items.get(selected);
    if (it?.wrap.visible) { highlight = new THREE.BoxHelper(it.wrap, 0x7357aa); highlight.userData.curtainId = selected; group.add(highlight); }
  };
  const remove = (id) => { const it = items.get(id); if (!it) return; group.remove(it.wrap); it.materials.forEach((m) => m.dispose()); items.delete(id); };
  const load = (url) => {
    if (!cache.has(url)) cache.set(url, Promise.resolve().then(() => loadModel(url)).catch((error) => { cache.delete(url); throw error; }));
    return cache.get(url);
  };
  const build = (asset, spec, id) => {
    const root = asset.scene.clone(true), wrap = new THREE.Group(), own = new Map();
    wrap.name = 'curtain:' + id; wrap.userData.curtainId = id; wrap.add(root);
    root.traverse((node) => {
      node.userData = {...node.userData, curtainId: id};
      if (!node.isMesh) return;
      const one = (m) => { if (!own.has(m)) own.set(m, m.clone()); return own.get(m); };  // 커튼마다 재질 한 벌
      node.material = Array.isArray(node.material) ? node.material.map(one) : one(node.material);
      node.castShadow = false; node.receiveShadow = true;
    });
    const materials = [...own.values()];
    return {root, wrap, spec, materials, outer: materials.filter((m) => m.name === 'Outer_Fabric'), record: null, cur: null, target: null};
  };
  const paint = (it) => {
    const hex = (it.spec.colors.find((c) => c.id === it.record.outer_color) || it.spec.colors.find((c) => c.id === it.spec.default_color))?.hex;
    if (hex) for (const m of it.outer) m.color.set(hex);
  };
  const draw = (it) => {
    const C = it.record, ok = !HIDDEN.has(C.geometry_state) && !!C.rail && !!C.panels;
    it.wrap.visible = ok;
    if (!ok) return;
    it.wrap.position.set(C.rail.origin_xz[0], 0, C.rail.origin_xz[1]);
    it.wrap.rotation.y = Math.atan2(C.rail.normal_xz[0], C.rail.normal_xz[1]);  // GLB +Z(실내) → 창의 실내 법선
    applyCurtainPose(it.root, it.spec, C, it.cur);
  };
  return {
    group,
    async set(curtains, modelCatalog) {
      if (disposed) return;
      const mine = ++generation;
      const specs = new Map((Array.isArray(modelCatalog) ? modelCatalog : modelCatalog?.models || []).map((m) => [m.key, m]));
      const wanted = new Map((curtains || []).map((c) => [c.curtain_id, c]));
      clearHighlight();
      for (const [id, it] of items) if (!wanted.has(id) || it.spec.key !== wanted.get(id).model) remove(id);
      for (const C of curtains || []) {
        const spec = specs.get(C.model);
        if (!spec) continue;
        let it = items.get(C.curtain_id);
        if (!it) {
          try {
            const asset = await load(spec.glb);
            if (disposed || mine !== generation) return;
            if (!asset?.scene || items.has(C.curtain_id)) continue;
            it = build(asset, spec, C.curtain_id); items.set(C.curtain_id, it); group.add(it.wrap);
            it.cur = {inner: C.inner_open ?? 0, outer: C.outer_open ?? 0};  // 처음 받은 커튼은 저장값 그대로
          } catch (error) { onError(error); continue; }
        }
        it.record = C;
        it.target = {inner: C.inner_open ?? 0, outer: C.outer_open ?? 0};  // 이미 있는 커튼은 목표만 바꾼다 (순간 이동 없음)
        paint(it); draw(it);
      }
      if (mine === generation) { mark(); wake(); }
    },
    setOpen(id, v) {
      const it = items.get(id);
      if (!it) return;
      for (const k of LAYERS) if (v?.[k] != null && Number.isFinite(+v[k])) it.target[k] = clamp(+v[k], 0, 1);
      wake();
    },
    update(dt) {
      let moving = false;
      for (const it of items.values()) {
        if (!it.wrap.visible) { it.cur = {...it.target}; continue; }
        let changed = false;
        for (const k of LAYERS) if (it.cur[k] !== it.target[k]) { it.cur[k] = stepOpen(it.cur[k], it.target[k], dt * 1000); changed = true; }
        if (changed) { applyCurtainPose(it.root, it.spec, it.record, it.cur); moving = true; }
      }
      if (moving) wake();
    },
    select(id) { selected = id; mark(); wake(); },
    pick(raycaster) {
      for (const hit of raycaster.intersectObject(group, true)) {
        let visible = true;
        for (let p = hit.object; p; p = p.parent) if (!p.visible) { visible = false; break; }
        if (!visible || !hit.object.isMesh) continue;
        let node = hit.object;
        while (node && !node.userData?.curtainId) node = node.parent;
        if (node?.userData?.curtainId) return node.userData.curtainId;
      }
      return null;
    },
    info(id) {
      const one = (key) => {
        const it = items.get(key);
        if (!it) return null;
        return {curtain_id: key, visible: it.wrap.visible, inner: it.cur.inner, outer: it.cur.outer, target: {...it.target},
          outer_color: it.outer[0] ? '#' + it.outer[0].color.getHexString() : null, geometry_state: it.record.geometry_state};
      };
      return id ? one(id) : [...items.keys()].map(one);
    },
    node(id, name) {  // 읽기 전용: 편집기 검수·e2e가 GLB 노드가 실제로 움직였는지 본다
      const o = items.get(id)?.root.getObjectByName(name);
      if (!o) return null;
      let visible = true;
      for (let p = o; p; p = p.parent) if (!p.visible) { visible = false; break; }
      const stack = o.morphTargetInfluences ? o.morphTargetInfluences[o.morphTargetDictionary?.stack ?? 0] : null;
      return {x: o.position.x, y: o.position.y, z: o.position.z, visible, stack};
    },
    dispose() {
      if (disposed) return;
      disposed = true; ++generation; clearHighlight();
      for (const id of [...items.keys()]) remove(id);
      cache.clear(); scene.remove(group); wake();
    },
  };
}
