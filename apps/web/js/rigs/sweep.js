// 전달본의 실제 노드·컨트롤러를 복제본에서 구동하는 3D 개폐 근사 검사.
// 수치 샘플/메시 상자 후보는 미리보기 한계다. 공식 설치 적합성이나 실물 경첩 검증이 아니다.
import * as THREE from "three";
import { allMeshBoxes } from "./kimchi-controller.js";
import { rigParts } from "./parts.js";

const EPS = 1e-6;
const resultBase = () => ({ status: "needs_verification", approximate: true, physical_unverified: true,
  path_verified: false, physical_installation: "needs_verification", candidate_count: 0, parts: [],
  method: "actual_rig_sampled_mesh_envelopes",
  limitations: ["실제 리그 메시의 상자 근사이며 곡면·빈 공간은 과포함될 수 있어요", "표시 한계는 공식 설치 각도·실물 허용오차가 아니에요",
    "독립된 여러 문·서랍의 모든 동시 동작 조합과 실물 경첩 경로는 확인하지 않았어요"] });
const unavailable = (part, reason) => ({ id: part.id, kind: part.kind, max: part.max,
  official_max_deg: part.official ? part.officialDeg ?? null : null, reference_deg: part.referenceDeg ?? null,
  complete: false, reason, mesh_count: 0, first_collision: null,
  preview_travel_mm: null, preview_limit_mm: null, official_travel_mm: part.officialMm ?? null,
  preview_limit: { value: null, unit: part.kind === "door" ? "deg" : "fraction" } });
function drawerTravel(part, spec) {
  if (part.kind !== "drawer") return null;
  const source = spec?.drawers?.[part.id] || spec?.nodes?.[part.id] || (spec?.tray?.node === part.id ? spec.tray : null);
  const value = source?.travel_mm ?? (source?.travel_m == null ? null : source.travel_m * 1000);
  return Number.isFinite(value) && value >= 0 ? value : null;
}
const boxOf = p => p.box.clone().applyMatrix4(p.node.matrixWorld);
const validBox = box => box?.isBox3 && !box.isEmpty() && [...box.min.toArray(), ...box.max.toArray()].every(Number.isFinite);
const changed = (a, b) => a.elements.some((v, i) => Math.abs(v - b.elements[i]) > 1e-9);
const overlap = (a, b) => ["x", "y", "z"].every(k => a.max[k] > b.min[k] + EPS && b.max[k] > a.min[k] + EPS);

/** 실제 메시별 외곽을 사용해 장 내부의 빈 칸을 하나의 큰 상자로 메우지 않는다. */
function obstacleBoxes(rows) {
  const out = [];
  for (const row of rows || []) {
    if (validBox(row?.box)) out.push({ id: row.id, mesh: row.mesh || null, box: row.box.clone() });
    else if (row?.root?.isObject3D) {
      for (const p of allMeshBoxes(row.root)) if (!p.box.isEmpty()) {
        const box = boxOf(p);
        if (!validBox(box)) throw new Error("invalid_obstacle");
        out.push({ id: row.id, mesh: p.node.name, box });
      }
    } else throw new Error("invalid_obstacle");
  }
  return out;
}
/** ray가 far(m)보다 가까이에서 지나는 래크·서랍 id, 없으면 null. 철망 래크는 살 사이로 안쪽 몸통이 먼저 맞아 외곽 상자로 본다.
 *  상자는 제품 기준(root)으로 잰다: 세계 축으로 재면 비스듬히 놓은 제품에서 몸통 밖까지 커진다 */
export function drawerAt(root, parts, ray, far) {
  const inv = new THREE.Matrix4(), local = ray.clone(), at = new THREE.Vector3();
  root.updateWorldMatrix(true, true);
  local.applyMatrix4(inv.copy(root.matrixWorld).invert());
  let id = null;
  for (const part of parts || []) {
    const node = part.kind === "drawer" && root.getObjectByName(part.id);
    if (!node) continue;
    const box = new THREE.Box3();
    for (const p of allMeshBoxes(node)) box.union(p.box.applyMatrix4(p.node.matrixWorld.clone().premultiply(inv)));
    if (box.isEmpty() || !local.intersectBox(box, at)) continue;
    const d = at.applyMatrix4(root.matrixWorld).distanceTo(ray.origin);
    if (d < far) { far = d; id = part.id; }
  }
  return id;
}
function materialClone(root) {
  const copies = new Map();
  root.traverse(node => {
    if (!node.material) return;
    const clone = m => { if (!copies.has(m)) copies.set(m, m.clone()); return copies.get(m); };
    node.material = Array.isArray(node.material) ? node.material.map(clone) : clone(node.material);
  });
  return () => { for (const m of copies.values()) m.dispose(); };
}

/**
 * template은 닫힌 전달본 템플릿이다. 현재 화면 컨트롤러는 전달하지 않는다.
 * worldMatrix는 그 제품 루트의 실제 세계 변환(m, Y-up). 반환값으로 문 상태를 자동 제한하지 않는다.
 */
export function inspectRigSweep({ template, spec, makeController, parts = rigParts(spec), obstacles = [], worldMatrix,
  partIds = null, stepDeg = 3, stepMm = 5, maxSamples = 4097 } = {}) {
  const result = resultBase();
  const chosen = parts.filter(p => !partIds || partIds.includes(p.id));
  if (!template?.isObject3D || typeof makeController !== "function")
    return { ...result, reason: "rig_not_ready", parts: chosen.map(p => unavailable(p, "rig_not_ready")) };
  let obs;
  try { obs = obstacleBoxes(obstacles); }
  catch (e) { return { ...result, reason: e.message, parts: chosen.map(p => unavailable(p, e.message)) }; }
  const clone = template.clone(true), disposeMaterials = materialClone(clone);
  let controller;
  try {
    if (worldMatrix) {
      clone.matrixAutoUpdate = false;
      clone.matrix.copy(worldMatrix.isMatrix4 ? worldMatrix : new THREE.Matrix4().fromArray(worldMatrix));
    }
    clone.updateMatrixWorld(true);
    controller = makeController(clone, spec);
    const meshes = allMeshBoxes(clone), byId = new Map(parts.map(p => [p.id, p]));
    const close = () => {
      if (controller.closeAll) controller.closeAll({ animate: false });
      else controller.reset?.();
    };
    function prepare(part, visiting = new Set()) {
      if (visiting.has(part.id)) throw new Error("cyclic_prerequisite");
      visiting.add(part.id);
      const door = part.door || spec?.hinges?.[part.id]?.parent;
      if (door) {
        const parent = byId.get(door);
        if (!parent) throw new Error("missing_prerequisite");
        prepare(parent, visiting);
        if (controller.setDoor(door, parent.max, { animate: false }) === null) throw new Error("prerequisite_rejected");
      }
      if (part.parent) {
        const parent = byId.get(part.parent);
        if (!parent) throw new Error("missing_prerequisite");
        prepare(parent, visiting);
        if (controller.setDrawer?.(parent.id, parent.max, { animate: false }) === null) throw new Error("prerequisite_rejected");
      }
      visiting.delete(part.id);
    }
    function apply(part, value) {
      close(); prepare(part);
      const fn = part.kind === "door" ? controller.setDoor : controller.setDrawer;
      if (typeof fn !== "function") throw new Error("unsupported_part");
      if (fn.call(controller, part.id, value, { animate: false }) === null) throw new Error("controller_rejected");
      controller.update?.(0);
      clone.updateMatrixWorld(true);
    }
    for (const part of chosen) {
      const row = unavailable(part, "unavailable"), unit = row.preview_limit.unit;
      row.preview_travel_mm = drawerTravel(part, spec);
      result.parts.push(row);
      try {
        const pivot = clone.getObjectByName(part.id);
        if (!pivot || !(Number(part.max) > 0)) throw new Error("missing_part");
        apply(part, 0);
        const start = meshes.map(p => p.node.matrixWorld.clone());
        const boxes0 = meshes.map(boxOf), origin = pivot.getWorldPosition(new THREE.Vector3());
        apply(part, part.max / 2);
        const middle = meshes.map(p => p.node.matrixWorld.clone());
        apply(part, part.max);
        const moving = meshes.filter((p, i) => changed(start[i], middle[i]) || changed(start[i], p.node.matrixWorld));
        if (!moving.length) throw new Error("no_verified_moving_mesh");
        row.mesh_count = moving.length;
        let radius = 0, displacement = 0;
        const reach = new THREE.Box3();
        for (const p of moving) {
          const at0 = boxes0[meshes.indexOf(p)], at1 = boxOf(p);
          reach.union(at0).union(at1);
          displacement = Math.max(displacement, at0.getCenter(new THREE.Vector3()).distanceTo(at1.getCenter(new THREE.Vector3())));
          for (const x of [at0.min.x, at0.max.x]) for (const y of [at0.min.y, at0.max.y]) for (const z of [at0.min.z, at0.max.z])
            radius = Math.max(radius, new THREE.Vector3(x, y, z).distanceTo(origin));
        }
        const radians = part.kind === "door" ? part.max * Math.PI / 180 : 0;
        const segments = Math.max(1, Math.ceil(part.kind === "door" ? part.max / Math.max(.1, stepDeg) : 1),
          Math.ceil((radians * radius + displacement) / Math.max(.001, stepMm / 1000)));
        row.required_samples = 2 * segments + 1;
        if (row.required_samples > maxSamples) throw new Error("sampling_budget_exceeded");
        // 샘플 사이의 회전 곡률과 재현 경로의 굽음을 포함하는 보수적 외피. 실물 검증으로 승격하지 않는다.
        const padding = radius * (radians / segments) ** 2 / 8 + displacement * Math.PI ** 2 / (8 * segments ** 2) + EPS;
        const near = obs.filter(o => overlap(o.box, reach.clone().expandByScalar(radius + displacement)));
        const hits = new Map();
        apply(part, 0); let previous = moving.map(boxOf);
        for (let i = 1; i <= segments && near.length; i++) {
          apply(part, part.max * (i - .5) / segments); const mid = moving.map(boxOf);
          apply(part, part.max * i / segments); const next = moving.map(boxOf);
          for (let j = 0; j < moving.length; j++) {
            const sweep = previous[j].clone().union(mid[j]).union(next[j]).expandByScalar(padding);
            for (const ob of near) if (overlap(sweep, ob.box)) {
              const key = `${moving[j].node.uuid}|${ob.id}|${ob.mesh || ""}`;
              if (!hits.has(key)) hits.set(key, { obstacle: ob.id, obstacle_mesh: ob.mesh || null, mesh: moving[j].node.name,
                at: part.max * (i - .5) / segments, interval: [part.max * (i - 1) / segments, part.max * i / segments] });
            }
          }
          previous = next;
        }
        const candidates = [...hits.values()].sort((a, b) => a.interval[0] - b.interval[0]);
        row.complete = true; delete row.reason;
        row.first_collision = candidates[0] || null;
        row.candidates = candidates.slice(0, 40);
        row.preview_limit = { value: row.first_collision ? row.first_collision.interval[0] : part.max, unit };
        row.preview_limit_mm = row.preview_travel_mm == null ? null : row.preview_limit.value * row.preview_travel_mm;
        row.samples = near.length ? row.required_samples : 3;
        result.candidate_count += hits.size;
      } catch (e) { row.reason = e.message; }
    }
  } catch (e) {
    result.reason = e.message;
    if (!result.parts.length) result.parts = chosen.map(p => unavailable(p, e.message));
  } finally {
    let failed = false;
    try { controller?.dispose?.(); } catch { failed = true; }
    try { disposeMaterials(); } catch { failed = true; }
    if (failed) {
      result.reason = "cleanup_failed";
      for (const part of result.parts) { part.complete = false; part.reason = "cleanup_failed"; part.preview_limit.value = null; part.preview_limit_mm = null; }
    }
  }
  return result;
}
/** 실제 개폐값과 새 문 레이어 자세만으로 만든 캐시 키. 목표값은 읽지 않는다. 실패하면 재검사를 위해 null. */
export function rigSweepStateKey(rigs = new Map(), openingRoot = null, obstacleRoots = null) {
  function transforms(root) {
    if (!root?.isObject3D) return null;
    root.updateWorldMatrix(true, true);
    const rows = [];
    root.traverse(node => rows.push([node.uuid, node.visible, node.matrixWorld.elements.slice()]));
    return rows;
  }
  function obstacleGeometry(roots) {
    const rows = [];
    for (const root of Array.isArray(roots) ? roots : [roots]) {
      if (!root?.isObject3D) continue;
      root.updateWorldMatrix(true, true);
      root.traverse(node => {
        if (!node.isMesh || !node.geometry || node.userData.verdictPlate || node.userData.reserved || node.userData.role === "gap") return;
        // 비리그 가구도 임시 상자에서 실제 GLB로 바뀐다. 저장 배치가 같아도 실제 메시 세대가 다르면 다시 검사한다.
        rows.push([node.uuid, node.geometry.uuid, node.geometry.attributes.position?.version ?? 0,
          node.geometry.index?.version ?? 0, node.visible, node.matrixWorld.elements.slice()]);
      });
    }
    return rows;
  }
  function stable(value) {
    if (Array.isArray(value)) return value.map(stable);
    if (value && typeof value === "object") return Object.fromEntries(Object.keys(value).sort().map(key => [key, stable(value[key])]));
    return value;
  }
  try {
    const states = [...rigs.entries()].sort(([a], [b]) => String(a).localeCompare(String(b))).map(([id, rig]) => {
      const controller = rig.c || rig;
      return [id, typeof controller.snapshot === "function" ? controller.snapshot() : transforms(rig.root)];
    });
    return JSON.stringify(stable({ rigs: states, openings: transforms(openingRoot), obstacle_geometry: obstacleGeometry(obstacleRoots) }));
  } catch { return null; }
}
