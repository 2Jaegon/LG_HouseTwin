// 3D 뷰어 (three.js, glb) + 3D 안에서 바로 배치하기
// 평면 좌표 (x, y) = 3D (x, z), Y-up. 제품 yaw = 정면 방향, 상자 회전 = -(yaw - 90°) (glb.py와 같은 규칙)
import * as THREE from "three";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";
import { MeshoptDecoder } from "../vendor/meshopt/meshopt_decoder.module.js";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";
import { clickLocks, freeSpot, isClick, lookRadPerPx, setDoors, walkHint } from "./walk.js";
import { wantVelocity, ease, isMoving } from "./camkeys.js";
import { PointerLockControls } from "three/addons/controls/PointerLockControls.js";
import { EYE_H, RUN, WALK, easeVel, isBlocked, moveVector, spawnPoint, step } from "./walk.js";
import { lookYaw } from "./stops.js";
import { viewToWorld } from "./planmath.js";
import { wallFade } from "./cutaway.js";
import { selectableWallChains, faceSpan } from "./wallspan.js";
import { pointerAngle, turnTo, snapTurn, degLabel } from "./rotring.js";
import { reachOf, HANDLE_OUT_M } from "./stretch.js";
import { alongWallMm } from "./wallsection.js";
import { DOOR_BACK_M } from "./slot.js";
import { onPlane, grabOffset } from "./surfmove.js";
import { PRODUCT_SURFACE_MAX_M, SCANNED_TOPS, hostAt, placementTops, topAt } from "./stacktops.js";
import { RoomEnvironment } from "three/addons/environments/RoomEnvironment.js";
import { coversCase, finishPart, materialLabel, surfaceKind, surfaceLook } from "./surface.js";
import { MODEL_INDEXES, mergeModelIndex } from "./modelindex.js";
import { EffectComposer } from "three/addons/postprocessing/EffectComposer.js";
import { RenderPass } from "three/addons/postprocessing/RenderPass.js";
import { GTAOPass } from "three/addons/postprocessing/GTAOPass.js";
import { OutputPass } from "three/addons/postprocessing/OutputPass.js";
import { clone as cloneSkinned } from "three/addons/utils/SkeletonUtils.js";
import { toast } from "./core.js";
import { announceScene, shaderGate } from "./sceneready.js";
import { WALK_SPEED, pathLength, poseAt, smoothPath, tourClock } from "./walker.js";
import { makeWifiLayer, textSprite } from "./wifi/heat3d.js";
import { buildCabinet, leafMesh, cabOf, setAddonView } from "./cabinet3d.js";
import { cheapGlass } from "./glass.js";
import { counterHoles } from "./cabinet.js";
import { ceilingSurface, ceilingRings, ceilingGeometry } from "./ceiling.js";
import { makeKitchenAreaLayer } from "./kitchenarea3d.js";
import { makeHomeEditLayer } from "./homeedit3d.js";
import { buildReferenceInterior } from "./referenceinterior3d.js";
import { makeDiningHintLayer } from "./dininghint3d.js";
import { createLightLayer } from "./pendant3d.js";
import { makeDoorLayer } from "./door3d.js";
import { createCurtainLayer } from "./curtain3d.js";
import { RIG_MAKERS } from "./rigs/handoff.js";
import { driveRig, partOf, rigParts } from "./rigs/parts.js";
import { drawerAt, inspectRigSweep as inspectClonedRigSweep, rigSweepStateKey as actualRigSweepStateKey } from "./rigs/sweep.js";
import { ensureF2, f2Of } from "./furniture2.js";
import { createF2Controller, f2Parts } from "./rigs/furniture2.js";
import { sunLevels } from "./sunlight.js";
import { coveredSkip, quietSkip } from "./framegate.js";
import { createEdgePan, nearOffset, perspectiveWorldPerPixel } from "./edgepan.js";
import { createVisibleFloorOrigin } from "./previeworigin.js";
import { longPress } from "./boxselect.js";
import { endGrow, slab, slabOfPlacement } from "./wallcorner.js";
import { builtWallLook, finishMaterial, dressRoom, furnish, swapCloset, shadowShell, cutWalls, wallUnderRay, wallBlocks, wallPieces, piecesGeometry, outlineGeometry, furnitureTemplate, fitFurniture, fitDoor, tintFurniture, glassLook, WIDE_DOOR_M, WIDE_WINDOW_M } from "./room3d.js";

// 가구 모델·무늬를 받는 중인지 (3D를 다 그렸는지 알릴 때 쓴다)
let assetsLoading = false;
THREE.DefaultLoadingManager.onStart = () => { assetsLoading = true; };
THREE.DefaultLoadingManager.onLoad = () => { assetsLoading = false; };

const VERDICT_HEX = { fit: 0x1e7a4f, conditional: 0x1e7a4f, no_fit: 0xb3261e, unknown: 0x5b6370 };
// 고른 것도 판정 색 그대로 (빨강 = 안 들어감으로 읽히므로 선택·필요 공간에 LG 레드를 쓰지 않는다)
const SELECT_HEX = 0x5b6370;
const CLICK_PX = 6; // 이 이하로 움직이면 클릭으로 본다
const SURFACE_MAX_M = 2.2; // 공유기를 올릴 수 있는 가장 높은 윗면 (선반 꼭대기까지). 서버 Service.SURFACE_MAX_M과 같게
const NOT_SURFACE = new Set(["decor:wall", "decor:partition", "decor:rug", "decor:plant", "decor:lamp"]); // 서버 NOT_SURFACE와 같게
// 작은 가전(전자레인지·정수기 등)을 올려 둘 수 있는 가구와 높이. 서버 Service.HOSTS, pose.SURFACE_MAX_M과 같게
const skuOf = (o) => { while (o && !o.userData?.sku) o = o.parent; return o?.userData?.sku; };
const GHOST_NEAR_M = 0.8; // 미리 보기 상자가 카메라와 이만큼 가까우면 그리지 않는다
// 바닥 텍스처용 SVG에는 페이지 CSS가 안 먹으므로 오버레이 스타일을 같이 넣는다 (style.css의 .plan 오버레이와 같은 색)
const OVERLAY_CSS = `.sunpatch{fill:#ffd54a;fill-opacity:.55;stroke:#e0a800}.route{fill:none;stroke:#4b45b0;stroke-linecap:round;stroke-linejoin:round;stroke-opacity:.9}
.narrow{fill:none;stroke:#b3261e;stroke-opacity:.9}.tag rect{fill:#1c2024;fill-opacity:.82}.tag text{fill:#fff;font-weight:600}.router-sym rect{fill:#1c2024}.router-sym path{stroke:#1c2024}.start-dot{fill:#4b45b0;fill-opacity:.28;stroke:#4b45b0;stroke-width:.03px}text{font-family:Pretendard,sans-serif}`;

// 공유기·사람 모델 (Blender: build_router.py, build_person.py). 한 번만 받는다
const assets = new Map();
const loadAsset = (url) => {
  if (!assets.has(url)) assets.set(url, new GLTFLoader().loadAsync(url).catch(() => null));
  return assets.get(url);
};
const ROUTER_URL = "models/devices/router.glb", PERSON_URL = "models/people/walker.glb";
const MAX_TURN_RAD_S = 3.2; // 사람이 제자리에서 도는 빠르기 (반 바퀴에 1초쯤)
const WALK_EASE_S = 0.6, LOOK_AHEAD_M = 0.35, TURN_S = 0.3; // 출발·정지 가감속, 몸이 보는 앞쪽, 도는 시간
const STRIDE_M = 1.3823; // walker.glb에 적어 둔 값(stride_m)이 없을 때: walk 한 주기(모션 캡처 두 걸음)에 가는 거리
const GLAZED = new Set(["decor:window", "decor:glassdoor"]); // 벽에 다는 창: 그 자리 벽을 뚫고 유리는 비치게
// 넓게 늘린 창은 네 짝짜리 모델로 그린다 (두 짝을 늘리면 한 짝이 너무 넓어진다)
const modelKey = (p) => (p.sku === "decor:glassdoor" && p.size_m?.[0] >= WIDE_DOOR_M ? "decor:glassdoor4"
  : p.sku === "decor:window" && p.size_m?.[0] >= WIDE_WINDOW_M ? "decor:window4" : p.sku);
const BLOCK_SKUS = new Set(["decor:wall", "decor:partition"]); // 세운 벽: 그 자리 원래 문·창을 벽으로 바꾼다
const WALL_SKU = "decor:wall", DOOR_SKU = "decor:door", DOOR_JAMB_M = 0.036, DOOR_FACE_M = 0.018, DOOR_OPEN_RAD = (78 * Math.PI) / 180; // 문짝 왼쪽 끝과 앞면 자리: build_furniture.py door와 같게

// 제품 모델: 한 번 받아 두고 배치마다 복제한다 (화면을 바꿔도 다시 받지 않는다)
const MODEL_DIR = "models/products/";
const templates = new Map();
const pending = new Map();
let modelIndex = null;
let companionIndex = null;
const gltf = new GLTFLoader();
gltf.setMeshoptDecoder(MeshoptDecoder); // 제품 모델은 meshopt로 눌러 담겨 있다
// 색만 다른 모델은 파일 하나를 같이 쓴다: 파일은 한 번만 받고, 모델명에 맞는 색(KHR_materials_variants, 이름 = 묶음 SKU)을 복사본에 입힌다
const files = new Map();
function loadVariant(file, variant) {
  if (!files.has(file)) files.set(file, gltf.loadAsync(MODEL_DIR + file));
  return files.get(file).then(async (g) => {
    const scene = g.scene.clone(true);
    const i = variant ? (g.parser.json.extensions?.KHR_materials_variants?.variants ?? []).findIndex((v) => v.name === variant) : -1;
    if (i < 0) return scene;
    const jobs = [];
    scene.traverse((o) => {
      const hit = o.isMesh && o.userData.gltfExtensions?.KHR_materials_variants?.mappings?.find((m) => m.variants.includes(i));
      if (hit) jobs.push(g.parser.getDependency("material", hit.material).then((m) => { o.material = m; }));
    });
    await Promise.all(jobs);
    return scene;
  });
}
// 제품 겉면: 카탈로그의 재질(메탈·스테인리스·글라스)대로 문짝과 몸통이 빛나고 주변이 비치게 한다 (surface.js)
const surfaces = new Map();
// 문이 열리는 모델 (index.json의 rig): 경첩·서랍 정보. 배치마다 컨트롤러를 하나씩 붙인다
const rigSpecs = new Map();
const glossy = new Set(); // 재질을 입힌 문짝·몸통 재질 (방 안 모습이 비치는 면)
function dressModel(sku, root) {
  const kind = surfaces.get(sku), look = surfaceLook(kind);
  if (!look || root.userData.surface === kind) return;
  const done = new Map();
  root.traverse((o) => {
    if (!o.isMesh) return;
    const part = finishPart(o.material.name);
    if (!part || (part === "case" && !coversCase(kind))) return;
    if (!done.has(o.material)) {
      // 색만 다른 모델끼리 재질을 같이 쓰니 늘 복사본에 입힌다. 맑은 겉칠은 MeshPhysicalMaterial에만 있다. 모델이 표준 재질로 왔으면 색·무늬를 옮겨 바꾼다
      const m = o.material.isMeshPhysicalMaterial ? o.material.clone() : new THREE.MeshPhysicalMaterial({ name: o.material.name, color: o.material.color, map: o.material.map, normalMap: o.material.normalMap });
      Object.assign(m, look);
      m.needsUpdate = true;
      glossy.add(m);
      done.set(o.material, m);
    }
    o.material = done.get(o.material);
  });
  root.userData.surface = kind;
}
/** 카탈로그를 받으면 한 번 부른다. 이미 받아 둔 모델에도 바로 입힌다 */
export function setProductSurfaces(products) {
  for (const p of products || []) {
    const kind = surfaceKind(materialLabel(p), p.cmf_options?.[0]?.color);
    if (kind) surfaces.set(p.sku, kind);
  }
  templates.forEach((t, sku) => { if (t.isObject3D) dressModel(sku, t); });
}
function loadModel(sku) {
  if (templates.has(sku)) return Promise.resolve(true);
  if (pending.has(sku)) return pending.get(sku);
  if (sku.startsWith("decor:")) {
    // 공간 꾸미기 가구: 기준 크기 모델을 배치 크기에 맞춰 부품별로 늘린다 (room3d.fitFurniture)
    // 기본 가구에 없으면 v2 가구 (furniture2.js): 크기마다 모델 하나, 늘이지 않고 그대로 그린다
    const job = furnitureTemplate(sku.slice(6)).then(async (t) => {
      if (t) {
        templates.set(sku, { decor: true, scene: t.scene, ref: t.ref });
        return true;
      }
      await ensureF2();
      const f2 = f2Of(sku);
      if (!f2) return false;
      const g = await gltf.loadAsync(f2.v2.glb);
      templates.set(sku, { f2, scene: cheapGlass(g.scene) });
      return true;
    }).catch((e) => { console.warn(`가구 모델을 못 불러와 치수 상자로 그려요: ${sku}`, e); return false; });
    pending.set(sku, job);
    return job;
  }
  // 전달받은 제품 모델 목록 + 시연용 가상 제품 모델 목록 (modelindex.js)
  modelIndex ??= Promise.all(MODEL_INDEXES.map((u) => fetch(u).then((r) => (r.ok ? r.json() : { models: {} })).catch(() => ({ models: {} })))).then(([idx, demo]) => mergeModelIndex(idx, demo));
  // 본체와 떨어져 같이 놓이는 부품 (정수기 파우셋 등). offset_m = 본체 바닥 가운데 기준 [x, 위, 앞]
  companionIndex ??= fetch(MODEL_DIR + "companions.json").then((r) => (r.ok ? r.json() : { models: {} })).catch(() => ({ models: {} }));
  const job = Promise.all([modelIndex, companionIndex]).then(([idx, comps]) => {
    const entry = idx.models?.[sku];
    if (!entry) return false; // 모델이 없으면 치수 상자로 둔다
    const comp = comps.models?.[sku];
    return Promise.all([
      loadVariant(entry.file, entry.variant),
      comp ? loadVariant(comp.file, comp.variant).catch(() => null) : null,
      entry.rig && RIG_MAKERS[sku] ? fetch(MODEL_DIR + entry.rig).then((r) => (r.ok ? r.json() : null)).catch(() => null) : null,
    ]).then(async ([scene, part, rig]) => {
      // 클립으로 움직이는 모델(김치냉장고)의 컨트롤러가 GLB 클립을 받는다
      if (rig) rigSpecs.set(sku, Object.assign(rig, { clips: (await files.get(entry.file)).animations }));
      if (part) {
        part.position.fromArray(comp.offset_m);
        part.userData.companion = true;
        scene.add(part);
      }
      dressModel(sku, cheapGlass(scene)); // 유리 투과를 끈다: 들고 옮기는 동안 매 장 장면을 두 번 그려 마우스를 늦게 따라왔다
      templates.set(sku, scene);
      return true;
    }).catch((e) => { console.warn(`제품 모델을 못 불러와 치수 상자로 그려요: ${sku}`, e); return false; });
  });
  pending.set(sku, job);
  return job;
}

/** 제품 3D 모델을 불러왔는지 (true) 못 불러와 치수 상자로 그리는지 (false). 같은 요청을 다시 쓰므로 여러 번 불러도 된다 */
export const modelReady = (sku) => loadModel(sku).catch(() => false);

export function makeViewer(el, handlers = {}) {
  const renderer = new THREE.WebGLRenderer({ antialias: true });
  const shaders = shaderGate();
  renderer.setPixelRatio(Math.min(devicePixelRatio, 1.5));
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.toneMapping = THREE.ACESFilmicToneMapping; // OutputPass가 마지막에 한 번 적용
  renderer.toneMappingExposure = 0.95;
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFSoftShadowMap;
  el.appendChild(renderer.domElement);
  const scene = new THREE.Scene();
  const ROOM_ENV_SKY = new THREE.Color("#f3efe8"); // 벽이 열린 쪽으로 비치는 바깥: 밝은 천장빛
  const STAGE_BG = new THREE.Color("#ffe6c4"), STAGE_BG_SHOWN = new THREE.Color("#e1d8ca");
  scene.background = STAGE_BG.clone(); // 톤 매핑을 거치면 따뜻한 회색(#e1d8ca)으로 보인다
  // 실내 반사(유리·메탈 앞판이 살아 보이게) + 부드러운 하늘빛 + 그림자 내는 해
  const pmrem = new THREE.PMREMGenerator(renderer);
  const envTex = pmrem.fromScene(new RoomEnvironment(renderer), 0.04).texture;
  scene.environment = envTex;
  const hemi = new THREE.HemisphereLight(0xf4f6ff, 0x9c9184, 0.45);
  scene.add(hemi);
  // 기본 해는 중립 흰빛. 채광을 켜면 setSun()으로 실제 해(날짜·시각·위치·북쪽) 방향·색·세기로 바뀐다
  const STUDIO = { color: 0xfffbf6, intensity: 2.2, hemi: 0.45 };
  const sun = new THREE.DirectionalLight(STUDIO.color, STUDIO.intensity);
  sun.position.set(-4, 8, 6);
  sun.castShadow = true;
  sun.shadow.mapSize.set(2048, 2048);
  sun.shadow.bias = -0.0003;
  sun.shadow.normalBias = 0.04; // 둥근 쿠션 면에 줄무늬(그림자 얼룩)가 생기지 않게
  scene.add(sun, sun.target);
  const cam = new THREE.PerspectiveCamera(45, 1, 0.05, 200);

  // 후처리: 장면(MSAA) → GTAO(가구 다리·벽 모서리 접촉 그림자) → 톤 매핑·sRGB
  const composer = new EffectComposer(renderer, new THREE.WebGLRenderTarget(1, 1, { type: THREE.HalfFloatType, samples: 4 }));
  composer.addPass(new RenderPass(scene, cam));
  const gtao = new GTAOPass(scene, cam, 1, 1);
  // 반경을 크게 잡으면 샘플이 모자라 바닥·벽에 점 노이즈가 생긴다. 반경은 접촉 그림자 정도(0.35 m)로 좁히고
  // 샘플·디노이즈를 넉넉히 줘서 매끈하게 만든다
  gtao.blendIntensity = 0.85;
  gtao.updateGtaoMaterial({ radius: 0.35, distanceExponent: 1.0, thickness: 1.0, distanceFallOff: 1.0, scale: 1.2, samples: 16 });
  gtao.updatePdMaterial({ lumaPhi: 10, depthPhi: 2, normalPhi: 3, radius: 10, rings: 3, samples: 16 });
  // 고르기용 투명 상자, 반투명(컷어웨이 벽·유리·미리 보기), 바닥 오버레이, 글자 판은 AO에서 뺀다
  // (글자 판(Sprite)은 AO의 법선 그리기에서 화면을 안 보는 불투명 사각형이 돼서 이름 둘레에 검은 네모 그림자가 졌다)
  const baseHide = gtao.overrideVisibility.bind(gtao);
  gtao.overrideVisibility = () => {
    baseHide();
    scene.traverse((o) => {
      if (o.isSprite && o.visible) { o.visible = false; return; }
      if (!o.isMesh || !o.visible) return;
      const m = [].concat(o.material)[0];
      if (!m || m.visible === false || m.colorWrite === false || (m.transparent && (m.opacity < 0.6 || m.depthWrite === false))) o.visible = false;
    });
  };
  // AO는 그림자 껍데기(벽·천장)를 숨기고 한 번 더 그린다. 그때 그림자 지도까지 다시 만들면 벽·천장 그림자가 빠진 지도가 남아서,
  // 느린 PC가 화면을 돌리는 동안(그림자를 다시 안 만드는 가벼운 그리기) 볕 든 자리가 사라지고 방 전체가 환해진다. AO에서는 그림자를 건드리지 않는다
  const gtaoRender = gtao.render.bind(gtao);
  gtao.render = (...args) => {
    const sm = renderer.shadowMap, auto = sm.autoUpdate, need = sm.needsUpdate;
    sm.autoUpdate = false; sm.needsUpdate = false;
    try { gtaoRender(...args); } finally { sm.autoUpdate = auto; sm.needsUpdate = need; }
  };
  composer.addPass(gtao);
  composer.addPass(new OutputPass());
  const ctl = new OrbitControls(cam, renderer.domElement);
  // 관성 없음: 끈 만큼만 바로 돌고 손을 떼면 그 자리에 선다. 켜 두면(0.14) 장면마다 조금씩 따라가서 손을 뗀 뒤에도 0.5초쯤 더 돌아 느리게 따라오는 느낌이 났다
  ctl.enableDamping = false;
  ctl.maxPolarAngle = Math.PI * 0.49; // 바닥 아래로는 못 내려가게
  ctl.minDistance = 1.2;                // 가구 속으로 파고들지 않게
  // 휠을 누른 채 끌면 화면 중심을 옮긴다 (CAD·Blender처럼). 확대는 휠 굴리기, 오른쪽 끌기도 이동
  ctl.mouseButtons = { LEFT: THREE.MOUSE.ROTATE, MIDDLE: THREE.MOUSE.PAN, RIGHT: THREE.MOUSE.PAN };
  ctl.screenSpacePanning = false; // 바닥과 나란히 움직여 시점이 바닥 아래로 빠지지 않게
  ctl.addEventListener("start", () => { camGlide = null; }); // 직접 돌리거나 확대하면 데려가던 시점 옮기기는 멈춘다 (안 그러면 되돌아간다)
  ctl.zoomToCursor = true; // 휠로 확대하면 커서가 가리키는 곳으로 다가간다 (Planner 5D·지도처럼)
  let grid = null, held = null; // 집어 든 물건 (건축 모드)
  let objectCats = {};           // 스캔 가구 id → 종류 (room.json)
  let objectLooks = {};          // 스캔 가구 id → 그릴 모양 (욕실 개수대는 basin)
  let objectColors = {};         // 스캔 가구 id → 고른 색
  let objectPartColors = {};     // 스캔 가구 id → {부위: 색}
  let closets = {};              // 붙박이장 id → 고른 디자인과 부재 (서버 /closets)
  let model = null, framed = false, keepCam = false, alive = true, walls = [], center = new THREE.Vector3();
  let sceneVisibility = { objects: new Set(), walls: new Set(), openings: new Set() }, sceneVisibilityKey = "";
  const hiddenVisibility = new WeakMap();
  let doorSpots = [];
  const openingDoors = makeDoorLayer({
    onChange: ({cuts}) => { if (!alive) return; doorSpots = cuts; openWalls(last.list); openingDoors.attach(model); invalidateOcclusion(); wake(); },
    onError: e => { if (alive) toast(e.message || '문 모델을 불러오지 못했어요. 기본 문을 유지합니다',true); },
  });
  scene.add(openingDoors.group);
  const isSceneNodeHidden = (node) => {
    const kind = node.userData?.kind ?? node.parent?.userData?.kind;
    if (node.userData?.objectId && sceneVisibility.objects.has(node.userData.objectId)) return true;
    return kind === "object" ? sceneVisibility.objects.has(node.name)
      : kind === "wall" ? sceneVisibility.walls.has(node.name)
      : ["door", "window", "opening"].includes(kind) && sceneVisibility.openings.has(node.name);
  };
  const syncRoomVisibility = (root = model) => {
    if (!root) return false;
    let changed = false;
    const attached = new Set();
    root.traverse((node) => { if (isSceneNodeHidden(node) && node.userData?.baseboard) attached.add(node.userData.baseboard); });
    root.traverse((node) => {
      if (isSceneNodeHidden(node) || attached.has(node)) {
        if (!hiddenVisibility.has(node)) hiddenVisibility.set(node, node.visible);
        if (node.visible) { node.visible = false; changed = true; }
      } else if (hiddenVisibility.has(node)) {
        const visible = hiddenVisibility.get(node); hiddenVisibility.delete(node);
        if (node.visible !== visible) { node.visible = visible; changed = true; }
      }
    });
    return changed;
  };
  const tmp = new THREE.Vector3(), toCam = new THREE.Vector3();

  // 화면에서 그리는 층: 바닥 오버레이 → 놓은 제품 → 미리 보기
  const overlay = new THREE.Mesh(new THREE.PlaneGeometry(1, 1), new THREE.MeshBasicMaterial({ transparent: true, depthWrite: false }));
  overlay.rotation.x = -Math.PI / 2;
  overlay.position.y = 0.004;
  overlay.visible = false;
  let overlayTurn = 0;
  overlay.renderOrder = 1;
  scene.add(overlay);
  const kitchenAreaLayer = makeKitchenAreaLayer(THREE);
  scene.add(kitchenAreaLayer.group);
  const homeEdit = makeHomeEditLayer(THREE, { label: textSprite }); // 3D에서 영역·설비 고치기 (homeinfo.js 붙인 창)
  scene.add(homeEdit.group);
  const diningHintLayer=makeDiningHintLayer(THREE,{label:textSprite});
  scene.add(diningHintLayer.group);
  const wifiLayer = makeWifiLayer(scene); // 와이파이: 연속 히트맵 + 등고선 + 탐침 (wifi/heat3d.js)
  const products = new THREE.Group();
  // 빌트인 설계안의 연속 상판·걸레받이 (고르기 대상이 아니라 products와 따로 둔다)
  const asmG = new THREE.Group();
  let asmSig = "";
  /** 3D 상자 → 화면 자리 [x0,y0,x1,y1] (0~1, 위가 0). 카메라 뒤거나 너무 작으면 null */
  const screenBox = (bb) => {
    const v = new THREE.Vector3();
    let x0 = 1, y0 = 1, x1 = 0, y1 = 0;
    for (let i = 0; i < 8; i++) {
      v.set(i & 1 ? bb.max.x : bb.min.x, i & 2 ? bb.max.y : bb.min.y, i & 4 ? bb.max.z : bb.min.z).project(cam);
      if (v.z > 1) return null;
      const x = (v.x + 1) / 2, y = (1 - v.y) / 2;
      x0 = Math.min(x0, x); x1 = Math.max(x1, x); y0 = Math.min(y0, y); y1 = Math.max(y1, y);
    }
    const c = (n) => Math.round(Math.max(0, Math.min(1, n)) * 1e4) / 1e4;
    [x0, y0, x1, y1] = [c(x0), c(y0), c(x1), c(y1)];
    return x1 - x0 < 0.01 || y1 - y0 < 0.01 ? null : [x0, y0, x1, y1];
  };
  const meshBox = (g) => {
    const bb = new THREE.Box3();
    g.traverse((o) => { if (o.isMesh && o.visible && !o.userData.verdictPlate) bb.expandByObject(o); });
    return bb.isEmpty() ? null : screenBox(bb);
  };
  /** 화면에 보이는 LG 제품의 화면 자리 [{sku, box}]. 서버가 그 제품의 LGE.COM 사진을 이미지 AI에 참고로 보낸다 */
  const productBoxes = () => {
    const out = [];
    for (const g of products.children) {
      const sku = g.userData.sku;
      if (!g.visible || !sku || sku.startsWith("decor:")) continue;
      const box = meshBox(g);
      if (box) out.push({ sku, box });
    }
    return out.slice(0, 24);
  };
  /** 화면에 보이는 물건 전부 [{ref, box}]: 놓은 것(배치 id), 스캔 가구("obj:id"), 공유기("router").
   *  서버가 이 목록을 이미지 AI에 적어 준다 (목록 밖은 빈 바닥, 더하지도 빼지도 않게) */
  const objectBoxes = () => {
    const out = [];
    for (const g of products.children) {
      const ref = g.userData.placementId;
      if (!g.visible || !ref) continue;
      const box = meshBox(g);
      if (box) out.push({ ref, box });
    }
    model?.traverse((o) => { // 스캔 가구: 고르기용 단위 상자 (크기 = scale)
      if (!o.isMesh || o.userData.kind !== "object" || o.userData.shared || !o.visible || !/^[A-Za-z0-9_-]{1,40}$/.test(o.name)) return;
      const box = screenBox(new THREE.Box3().setFromObject(o));
      if (box) out.push({ ref: `obj:${o.name}`, box });
    });
    if (routerG.visible && routerG.children.length) {
      const box = meshBox(routerG);
      if (box) out.push({ ref: "router", box });
    }
    return out.slice(0, 120);
  };
  scene.add(products);
  scene.add(asmG);
  const ghost = new THREE.Group();
  scene.add(ghost);
  const need = new THREE.Group(); // 고른 제품이 차지하는 공간 표시
  scene.add(need);
  const doorWarnG = new THREE.Group(); // 맞춤장 안 가전 문 열림 3D 근사 검사: 걸리는 각도의 문짝 (빨강), 열어 본 범위 (옅은 회색)
  scene.add(doorWarnG);
  const hoodCandG = new THREE.Group(); // 후드 후보 (미확정): 놓은 물건이 아니라 점선 상자와 이름표만
  scene.add(hoodCandG);
  const homeG = new THREE.Group(); // 우리 집 정보: 보유 가전(회색 상자·이름표)과 설비 핀. 3D에서는 보여 주기만 (찍고 옮기는 건 2D)
  let lastHome = {}, homeKey = null; // 모델이 늦게 오면 마지막 표시로 다시 그린다. homeKey = 지금 그린 것 (같으면 다시 안 그림)
  scene.add(homeG);
  // 회전 고리: 고른 물건 둘레 바닥에 고리와 손잡이. 손잡이(또는 고리)를 끌면 커서 쪽으로 돈다 (Planner 5D·Houzz처럼)
  const RING_HEX = 0x6b6f76, RING_ON_HEX = 0x2f3236; // 빨강은 "안 들어감"으로 읽혀서 쓰지 않는다
  const ringMat = new THREE.MeshBasicMaterial({ color: RING_HEX, transparent: true, opacity: 0.55, depthTest: false, depthWrite: false });
  const knobMat = new THREE.MeshBasicMaterial({ color: 0xffffff, depthTest: false, depthWrite: false });
  const knobRimMat = new THREE.MeshBasicMaterial({ color: RING_HEX, depthTest: false, depthWrite: false });
  const rotRing = new THREE.Group();
  rotRing.visible = false;
  rotRing.renderOrder = 5;
  scene.add(rotRing);
  // 여러 개 고르기·그룹: 고른 가구마다 상자 윤곽 (그룹은 진한 빨강, 고르기만 한 것은 회색)
  const outlineG = new THREE.Group();
  outlineG.name = "multiOutline";
  scene.add(outlineG);
  const spotG = new THREE.Group(); // 들고 있는 가구의 제자리
  scene.add(spotG);
  const outlineMats = { group: new THREE.LineBasicMaterial({ color: 0xa50034, depthTest: false, transparent: true, opacity: 0.95 }),
    pick: new THREE.LineBasicMaterial({ color: 0x4a4a4a, depthTest: false, transparent: true, opacity: 0.9 }),
    // 드래그로 고르는 중인 후보(파랑)와 옮기거나 돌리면 막히는 것(빨강). 선택 모드에서 고른 것은 파랑 진하게
    cand: new THREE.LineBasicMaterial({ color: 0x2f7fd8, depthTest: false, transparent: true, opacity: 0.75 }),
    sel: new THREE.LineBasicMaterial({ color: 0x1f5fb8, depthTest: false, transparent: true, opacity: 0.95 }),
    bad: new THREE.LineBasicMaterial({ color: 0xd61f1f, depthTest: false, transparent: true, opacity: 0.95 }) };
  // 여러 개 돌리기 기준점: 고른 것 전체 바닥 윤곽 가운데에 둥근 표시와 십자
  const pivotG = new THREE.Group();
  pivotG.name = "selPivot"; pivotG.visible = false;
  {
    const m = new THREE.MeshBasicMaterial({ color: 0x1f5fb8, depthTest: false, transparent: true, opacity: 0.9, side: THREE.DoubleSide });
    const ring = new THREE.Mesh(new THREE.RingGeometry(0.09, 0.12, 40), m); ring.rotation.x = -Math.PI / 2; ring.renderOrder = 11;
    const bar = (w, d) => { const b = new THREE.Mesh(new THREE.PlaneGeometry(w, d), m); b.rotation.x = -Math.PI / 2; b.renderOrder = 11; return b; };
    pivotG.add(ring, bar(0.34, 0.02), bar(0.02, 0.34));
    pivotG.traverse((o) => { o.raycast = () => {}; });
  }
  scene.add(pivotG);
  let ringInfo = null, ringDrag = null, wasBusy = false;
  const ringChip = document.createElement("div");
  ringChip.className = "rot-chip";
  ringChip.hidden = true;
  const buildRing = (r) => {
    clear(rotRing);
    const band = new THREE.Mesh(new THREE.RingGeometry(r - 0.016, r + 0.016, 96), ringMat);
    const hit = new THREE.Mesh(new THREE.RingGeometry(r - 0.09, r + 0.09, 64), new THREE.MeshBasicMaterial({ visible: false }));
    hit.userData.ringPart = true;
    const arm = new THREE.Group(); // 손잡이: 앞쪽(0°)에 둔다
    const rim = new THREE.Mesh(new THREE.CircleGeometry(0.085, 32), knobRimMat);
    const knob = new THREE.Mesh(new THREE.CircleGeometry(0.06, 32), knobMat);
    const grip = new THREE.Mesh(new THREE.CircleGeometry(0.16, 24), new THREE.MeshBasicMaterial({ visible: false }));
    grip.userData.ringPart = true; grip.userData.knob = true;
    rim.position.y = 0.001; knob.position.y = 0.002;
    [rim, knob, grip].forEach((m, i) => { m.position.z = r; m.rotation.x = -Math.PI / 2; m.renderOrder = 6 + i; arm.add(m); }); // 테두리 위에 흰 손잡이
    [band, hit].forEach((m) => { m.rotation.x = -Math.PI / 2; m.renderOrder = 5; });
    arm.name = "arm";
    rotRing.add(band, hit, arm);
  };
  // 장 끝 손잡이: 고른 장의 양 끝 바닥에 좌우 화살표. 끌면 그 끝만 움직여 길이가 늘거나 준다 (IKEA 플래너처럼)
  // 아일랜드처럼 벽에서 떨어진 것(deep)은 앞뒤에도 손잡이가 있어 깊이도 늘린다. 손잡이 번호: 폭 ±1, 깊이 ±2 (+가 정면 쪽)
  const stretchG = new THREE.Group();
  stretchG.visible = false;
  stretchG.renderOrder = 5;
  scene.add(stretchG);
  let stretchInfo = null, stretchDrag = null;
  const buildStretch = () => {
    let order = 6; // 깊이를 안 보고 그리므로 테두리 → 흰 바탕 → 화살표 차례를 정해 준다
    const flat = (m, y) => { m.rotation.x = -Math.PI / 2; m.position.y = y; m.renderOrder = order++; return m; };
    const arrow = new THREE.Shape([new THREE.Vector2(0.05, 0), new THREE.Vector2(0.014, 0.03), new THREE.Vector2(0.014, -0.03)]);
    for (const side of [-1, 1, -2, 2]) {
      const h = new THREE.Group();
      order = 6;
      h.name = `end${side}`;
      if (Math.abs(side) === 2) h.rotation.y = Math.PI / 2; // 화살표가 앞뒤를 보게
      const grip = new THREE.Mesh(new THREE.CircleGeometry(0.17, 24), new THREE.MeshBasicMaterial({ visible: false }));
      grip.userData.stretch = side;
      const right = new THREE.Mesh(new THREE.ShapeGeometry(arrow), knobRimMat), left = new THREE.Mesh(new THREE.ShapeGeometry(arrow), knobRimMat);
      left.scale.x = -1;
      h.add(flat(new THREE.Mesh(new THREE.CircleGeometry(0.095, 32), knobRimMat), 0.001), flat(new THREE.Mesh(new THREE.CircleGeometry(0.078, 32), knobMat), 0.002),
        flat(right, 0.003), flat(left, 0.003), flat(grip, 0.004));
      stretchG.add(h);
    }
  };
  const placeStretch = () => {
    const i = stretchInfo;
    if (!i) return;
    stretchG.position.set(i.xz[0], (i.y || 0) + 0.014, i.xz[1]);
    stretchG.rotation.y = -(i.yaw - Math.PI / 2);
    for (const side of [-1, 1]) stretchG.getObjectByName(`end${side}`).position.x = side * (i.w / 2 + HANDLE_OUT_M);
    for (const side of [-1, 1]) {
      const h = stretchG.getObjectByName(`end${side * 2}`);
      h.visible = !!i.deep;
      h.position.z = side * (i.d / 2 + HANDLE_OUT_M);
    }
  };
  // 와이파이: 실제 크기 공유기 (집어 들어 옮기고 돌릴 수 있다)
  const routerG = new THREE.Group();
  routerG.visible = false;
  routerG.userData.router = true;
  scene.add(routerG);
  let routerPose = null;
  // 동선: 경로를 따라 걷는 사람
  const walkersG = new THREE.Group();
  scene.add(walkersG);
  let walkers = [], walkersKey = "", walkersPaused = false;
  // 동선 출발 자리 고르기: 마우스를 따라오는 사람 (발밑에 고리)
  const starter = new THREE.Group();
  starter.visible = false;
  scene.add(starter);
  let starterMixer = null, starterAsked = false;
  {
    const ring = new THREE.Mesh(new THREE.RingGeometry(0.3, 0.36, 48), new THREE.MeshBasicMaterial({ color: 0x4b45b0, transparent: true, opacity: 0.75, depthWrite: false }));
    ring.rotation.x = -Math.PI / 2;
    ring.position.y = 0.008;
    starter.add(ring);
  }

  // 화면의 벽은 흐리지 않는다 (지예 12-17). 추천 배치 사진(previewShot)만 카메라를 가리는 벽을 찍는 동안 숨긴다 (cutaway.js)
  const camSideWalls = (target) => {
    toCam.copy(cam.position).sub(target);
    const pitch = THREE.MathUtils.radToDeg(Math.atan2(toCam.y, Math.hypot(toCam.x, toCam.z)));
    return walls.filter((w) => {
      w.getWorldPosition(tmp);
      return w.visible && wallFade([tmp.x, tmp.z], [center.x, center.z], [cam.position.x, cam.position.z], pitch) < 1;
    });
  };
  let wakeAt = 0; // 이때까지는 서 있어도 계속 그린다 (화면 크기가 바뀌었거나 문이 움직일 때)
  const lightingLayer=createLightLayer(scene,{loadModel:loadAsset,wake:()=>{wakeAt=performance.now()+1000;warmNeeded=true;},onError:()=>toast('조명 3D 모델을 불러오지 못했어요',true)});
  // 커튼: 창에 단 이중 커튼. 움직이는 동안만 다시 그린다 (wake)
  const curtainLayer = createCurtainLayer(scene, { loadModel: loadAsset, wake: () => { wakeAt = performance.now() + 1000; }, onError: () => toast("커튼 3D 모델을 불러오지 못했어요", true) });
  const windowPickG = new THREE.Group(); windowPickG.name = "window-pick"; scene.add(windowPickG);
  const windowPickMat = new THREE.MeshBasicMaterial({ color: 0x1f7a8c, transparent: true, opacity: 0.28, depthWrite: false });
  let lightSetGeneration = 0, lightGeometrySig = "[]";
  const updateLightOcclusion = (lights) => {
    const models = new Map((lights || []).map((light) => [light.light_id, light.model]));
    const sig = JSON.stringify(lightingLayer.info().map((info) => [info.light_id, models.get(info.light_id), info.visible, info.bounds_m, info.lamps])
      .sort(([a], [b]) => a.localeCompare(b)));
    if (sig !== lightGeometrySig) { lightGeometrySig = sig; invalidateOcclusion(); }
  };
  const resize = () => {
    const w = el.clientWidth, h = el.clientHeight;
    if (!w || !h) return;
    wakeAt = performance.now();
    const pr = Math.min(devicePixelRatio, 1.5);
    if (renderer.getPixelRatio() !== pr) { renderer.setPixelRatio(pr); composer.setPixelRatio(pr); }
    renderer.setSize(w, h);
    composer.setSize(w, h);
    cam.aspect = w / h;
    applyInset();
  };
  // 휴대폰에서 아래 시트가 3D를 덮으면 그 높이의 반만큼 장면 가운데를 위로 올려, 고른 벽·영역이 시트 위 보이는 칸 가운데에 온다
  let insetB = 0;
  const applyInset = () => {
    const h = el.clientHeight;
    if (insetB > 0 && h) cam.setViewOffset(1, 1, 0, Math.min(insetB, h * 0.8) / 2 / h, 1, 1); else cam.clearViewOffset();
  };
  const ro = new ResizeObserver(resize);
  ro.observe(el);
  resize();
  // ---------- 1인칭 둘러보기 ----------
  // 눈높이 1.6 m에서 WASD로 걷고, 마우스를 고정해 움직이는 대로 둘러본다 (Esc 뒤에는 끌어서). 벽·가구·제품은 못 지나간다.
  const plc = new PointerLockControls(cam, renderer.domElement);
  plc.pointerSpeed = 0.8;
  let camKeys = {}, camVel = [0, 0, 0]; // 키보드로 화면 움직이기 (누르고 있는 동안)
  let camGlide = null; // 새로 놓은 제품 쪽으로 시점을 부드럽게 옮길 때
  let walk = null, lastT = performance.now(), stepSunFn = null; // 해 보간 함수는 아래 '해'에서 채운다
  const euler = new THREE.Euler(0, 0, 0, "YXZ");
  // W A S D로 걷고, 방향키로 고개를 돌린다
  const KEYS = { KeyW: "f", KeyS: "b", KeyA: "l", KeyD: "r", ArrowLeft: "tl", ArrowRight: "tr", ArrowUp: "tu", ArrowDown: "td" };
  const TURN_RAD_S = 1.5, NOD_RAD_S = 0.8;
  let lookVel = [0, 0, 0];
  const onWalkKey = (e) => {
    if (!walk || ["INPUT", "TEXTAREA", "SELECT"].includes(document.activeElement?.tagName)) return;
    const k = KEYS[e.code];
    if (e.key === "Shift") walk.keys.run = e.type === "keydown";
    if (!k) return;
    walk.keys[k] = e.type === "keydown";
    if (e.type === "keydown") stopGlide(); // 직접 걸으면 데려다주던 걸음은 멈춘다
    walkHud.hidden = true; // 걷기 시작하면 안내는 접는다
    e.preventDefault();
    e.stopImmediatePropagation(); // 건축 모드 키(WASD 카메라·R 돌리기)와 겹치지 않게
  };
  document.addEventListener("keydown", onWalkKey, true);
  document.addEventListener("keyup", onWalkKey, true);
  // 다른 창으로 갔다 오면 키를 뗀 것을 못 받아 혼자 계속 걷는다 → 창을 떠나면 다 뗀 것으로
  const dropWalkKeys = () => { if (walk) walk.keys = {}; };
  addEventListener("blur", dropWalkKeys);
  const walkHud = document.createElement("div");
  walkHud.className = "walk-hud";
  walkHud.hidden = true;
  Object.assign(walkHud.style, { position: "absolute", left: "50%", top: "16px", transform: "translateX(-50%)",
    background: "rgba(20,22,26,.72)", color: "#fff", padding: "10px 14px", borderRadius: "10px", font: "13px/1.5 sans-serif",
    pointerEvents: "none", textAlign: "center", zIndex: 3 });
  // 손으로 쓰는 화면에는 키보드 안내를 보이지 않는다
  const touchOnly = globalThis.matchMedia?.("(hover: none) and (pointer: coarse)").matches;
  walkHud.innerHTML = walkHint({ touch: touchOnly });
  // 마우스 고정: 걸어 보기에 들어가거나 화면을 한 번 누르면 마우스를 화면에 고정해 움직이는 대로 둘러본다.
  // Esc를 누르면 브라우저가 풀어 주고, 그때부터는 예전처럼 누른 채 끌어서 둘러본다
  const canLock = !touchOnly && typeof renderer.domElement.requestPointerLock === "function";
  const lockPointer = () => {
    if (!walk || !canLock || plc.isLocked) return;
    try { renderer.domElement.requestPointerLock()?.catch?.(() => {}); } catch { /* Esc 직후 잠깐은 브라우저가 거절한다: 다시 누르면 된다 */ }
  };
  const cross = document.createElement("div");
  cross.hidden = true;
  Object.assign(cross.style, { position: "absolute", left: "50%", top: "50%", width: "6px", height: "6px", margin: "-3px 0 0 -3px",
    borderRadius: "50%", background: "rgba(255,255,255,.85)", boxShadow: "0 0 0 1px rgba(0,0,0,.35)", pointerEvents: "none", zIndex: 3 });
  if (getComputedStyle(el).position === "static") el.style.position = "relative";
  el.append(walkHud, cross, ringChip);
  plc.addEventListener("lock", () => {
    if (!walk) { plc.unlock(); return; } // 고정 요청이 늦게 와서 이미 걸어 보기를 나온 뒤면 바로 푼다
    look = null;
    renderer.domElement.style.cursor = "";
    walkHud.innerHTML = walkHint({ locked: true });
    walkHud.hidden = !walk; cross.hidden = false;
  });
  plc.addEventListener("unlock", () => {
    walkHud.innerHTML = walkHint({ touch: touchOnly });
    if (walk) { walkHud.hidden = false; cross.hidden = true; renderer.domElement.style.cursor = "grab"; walk.keys = {}; }
  });
  // 들를 곳까지 데려다주기: 길을 따라 걸으면서 가는 쪽을 보고, 다 와서는 그곳에서 볼 방향으로 돈다
  const GLIDE_SPEED = 1.5, GLIDE_TURN = 3.5, GLIDE_AHEAD_M = 0.6, GLIDE_FACE_M = 0.7, GLIDE_PITCH = -0.06;
  // 들를 곳에 잠깐 서 있는 사이(걸음이 없을 때)에 눌러도 이어 보기는 멈춰야 한다
  const stopGlide = () => { if (!walk) return; walk.glide = null; handlers.onWalkStop?.(); };
  const glideTick = (dt) => {
    const g = walk.glide;
    euler.setFromQuaternion(cam.quaternion);
    let want = g.yaw;
    if (g.s < g.len) {
      const left = g.len - g.s;
      const v = GLIDE_SPEED * Math.max(0.2, Math.min(1, (g.s + 0.1) / 0.5, (left + 0.05) / 0.6)); // 천천히 떠나고 천천히 선다
      g.s = Math.min(g.len, g.s + v * dt);
      const p = poseAt(g.path, g.s).xz;
      cam.position.set(p[0], EYE_H, p[1]);
      if (left > GLIDE_FACE_M) {
        const a = poseAt(g.path, Math.min(g.len, g.s + GLIDE_AHEAD_M)).xz;
        if (Math.hypot(a[0] - p[0], a[1] - p[1]) > 0.05) want = lookYaw(p, a);
      }
    }
    const k = Math.min(1, dt * GLIDE_TURN), off = Math.atan2(Math.sin(want - euler.y), Math.cos(want - euler.y));
    euler.y += off * k;
    euler.x += (g.pitch - euler.x) * k;
    euler.z = 0;
    cam.quaternion.setFromEuler(euler);
    if (g.s >= g.len && Math.abs(off) < 0.03 && Math.abs(g.pitch - euler.x) < 0.03) { walk.glide = null; g.done?.(); }
  };
  const LOOK_TAU = 0.045; // 끌어서 둘러볼 때 화면이 따라오는 시간(초)
  // 걸어 보기에서 방문은 눌러야 열리고 다시 누르면 닫힌다 (지예 2026-12-15). 문짝 자리는 walk.js doorLeaves와 같다.
  // 데려다주기(들를 곳·작은 도면)만 지나는 길의 문을 가까이 가면 열어 둔다: 길 찾기는 문을 열고 지나가는 길로 본다
  const DOOR_NEAR_M = 1.2, DOOR_SWING_S = 0.25, DOOR_REACH_M = 4;
  let doorsBusy = false; // 문짝이 움직이는 중: 그림자도 같이 다시 그린다
  const doorId = (d) => d.opening?.name;
  /** 문 하나를 열거나 닫는다. 닫힌 문이 몸에 걸리면 비켜 서고, 비킬 수 없으면 그대로 둔다. 바꿨으면 true */
  const setDoorOpen = (id, open) => {
    if (!walk || !id || walk.open.has(id) === open) return false;
    walk.open[open ? "add" : "delete"](id);
    setDoors(walk.world, walk.open);
    if (walk.glide) { wake(); return true; } // 데려다주는 길은 부딪힘 없이 간다
    const p = freeSpot([cam.position.x, cam.position.z], walk.world);
    if (!p) { walk.open[open ? "delete" : "add"](id); setDoors(walk.world, walk.open); return false; }
    cam.position.set(p[0], EYE_H, p[1]);
    wake();
    return true;
  };
  const swingDoors = (dt, on) => {
    doorsBusy = false;
    for (const d of model?.userData.doors || []) {
      if (d.opening?.userData.replaced) continue; // 새로 단 문으로 바뀐 원래 문: 안 그리니 열지도 않는다
      const id = doorId(d);
      if (on && walk.glide && !walk.open.has(id) && Math.hypot(cam.position.x - d.mid[0], cam.position.z - d.mid[1]) < DOOR_NEAR_M) setDoorOpen(id, true);
      d.want = on && walk.open.has(id) ? 1 : 0;
      if (dt != null && Math.abs(d.want - d.open) < 1e-3) { if (d.open === d.want) continue; d.open = d.want; }
      else d.open += (d.want - d.open) * (dt == null ? 1 : Math.min(1, dt / DOOR_SWING_S));
      if (d.slide) d.pivot.position.x = d.x0 - d.slide * d.open; // 미닫이: 돌지 않고 벽 줄을 따라 제 끝 쪽으로
      else d.pivot.rotation.y = (-Math.PI / 2) * d.open;
      openingDoors.walkOpen(id, d.open); // 문 디자인으로 단 문도 같이 연다
      doorsBusy = true;
    }
  };
  const doorRay = new THREE.Raycaster(), doorHits = [];
  /** 화면 (x, y)(없으면 가운데 십자)에 보이는 가장 가까운 것이 문이면 { door: opening_id }, 놓은 제품이면 { id, part(누른 문·서랍) }.
   *  손 닿는 거리(DOOR_REACH_M) 안, 벽·가구 뒤는 안 된다 */
  const tapTarget = (x, y) => {
    if (!walk || !model) return null;
    const r = renderer.domElement.getBoundingClientRect();
    doorRay.setFromCamera(new THREE.Vector2(x == null ? 0 : ((x - r.left) / r.width) * 2 - 1, y == null ? 0 : -((y - r.top) / r.height) * 2 + 1), cam);
    doorRay.far = DOOR_REACH_M;
    const shown = (o) => { for (let n = o; n; n = n.parent) if (!n.visible) return false; return true; };
    const hits = doorRay.intersectObjects([model, products, openingDoors.group], true).filter((h) => h.object.isMesh && shown(h.object)
      && ([].concat(h.object.material).some((m) => m?.visible !== false) || h.object.userData?.kind === "door"));
    doorHits.length = 0; // 문짝은 고르기에서 빠져 있어(raycast 끔) 여기서만 직접 맞혀 본다
    for (const d of model.userData.doors) if (shown(d.pivot)) d.pivot.traverse((m) => {
      if (!m.isMesh) return;
      const n = doorHits.length;
      THREE.Mesh.prototype.raycast.call(m, doorRay, doorHits);
      for (let i = n; i < doorHits.length; i++) doorHits[i].door = doorId(d);
    });
    const h = [...hits, ...doorHits].sort((a, b) => a.distance - b.distance)[0];
    if (!h) return null;
    const id = h.door || openingDoors.openingOf(h.object) || (h.object.userData?.kind === "door" ? h.object.name : null);
    if (id) return walk.world.walls.some((w) => w.shut === id) ? { door: id } : null; // 닫을 수 있는 문만 (트인 곳·꾸미기로 단 문은 늘 열려 있다)
    let g = h.object;
    while (g && !g.userData.placementId) g = g.parent;
    if (!g) return null;
    const pid = g.userData.placementId;
    const rig = rigs.get(pid);
    return { id: pid, part: partOf(h.object, rig?.d.parts) || (rig && drawerAt(rig.root, rig.d.parts, doorRay.ray, h.distance)) };
  };
  /** 누른 방문을 여닫거나, 누른 가전은 편집기에 넘겨 문·서랍을 여닫는다 (지예 12-19). 썼으면 true */
  const tapWalk = (x, y) => {
    const t = tapTarget(x, y);
    return !t ? false : t.door ? setDoorOpen(t.door, !walk.open.has(t.door)) : !!handlers.onWalkTap?.(t.id, t.part);
  };
  const walkTick = (dt) => {
    swingDoors(dt, true);
    if (walk.glide) { walk.vel = [0, 0]; walk.lookPend = [0, 0]; glideTick(dt); return; }
    euler.setFromQuaternion(cam.quaternion);
    const k = walk.keys;
    lookVel = ease(lookVel, [((k.tl ? 1 : 0) - (k.tr ? 1 : 0)) * TURN_RAD_S, ((k.tu ? 1 : 0) - (k.td ? 1 : 0)) * NOD_RAD_S, 0], dt);
    // 끌어서 둘러보기: 마우스가 띄엄띄엄 알려 줘도 화면은 매끄럽게 따라 돈다
    const lk = 1 - Math.exp(-dt / LOOK_TAU), pend = walk.lookPend;
    const dy = pend[0] * lk + lookVel[0] * dt, dx = pend[1] * lk + lookVel[1] * dt;
    pend[0] -= pend[0] * lk; pend[1] -= pend[1] * lk;
    if (Math.abs(dy) > 1e-5 || Math.abs(dx) > 1e-5) {
      euler.y += dy;
      euler.x = Math.max(-1.4, Math.min(1.4, euler.x + dx));
      euler.z = 0;
      cam.quaternion.setFromEuler(euler);
    }
    // 걷기: 누르면 바로 최고 빠르기가 아니라 짧게 빨라지고, 떼면 짧게 선다
    walk.vel = easeVel(walk.vel, moveVector(euler.y, k, k.run ? RUN : WALK, 1), dt);
    const [vx, vz] = walk.vel;
    if (vx || vz) {
      const from = [cam.position.x, cam.position.z];
      const p = step(from, [vx * dt, vz * dt], walk.world);
      cam.position.set(p[0], EYE_H, p[1]);
      // 벽에 막혀 덜 갔으면 빠르기도 그만큼만 (벽에서 돌아설 때 밀리는 느낌이 없게)
      if (dt > 0 && Math.hypot(p[0] - from[0] - vx * dt, p[1] - from[1] - vz * dt) > 1e-5) walk.vel = [(p[0] - from[0]) / dt, (p[1] - from[1]) / dt];
    }
  };
  const ceilingMesh = new THREE.Mesh(new THREE.PlaneGeometry(1, 1), new THREE.MeshStandardMaterial({ color: 0xf6f6f3, roughness: 0.95 }));
  ceilingMesh.rotation.x = Math.PI / 2; // 아래를 본다
  ceilingMesh.receiveShadow = true;
  ceilingMesh.visible = false;
  scene.add(ceilingMesh);
  const kitchenCeiling = new THREE.Mesh(new THREE.BufferGeometry(), ceilingMesh.material);
  kitchenCeiling.receiveShadow = true;
  kitchenCeiling.visible = false;
  scene.add(kitchenCeiling);
  ceilingMesh.raycast = kitchenCeiling.raycast = () => {}; // 위에서 볼 때 숨은 천장이 누르기를 가로채지 않게
  let kitchenCeilingSurface = null;
  const refreshCeilings = () => {
    const c = shell?.userData.ceiling;
    if (!c) return;
    const rings = ceilingRings(c, kitchenCeilingSurface);
    ceilingMesh.geometry.dispose();
    ceilingMesh.geometry = ceilingGeometry(THREE, rings.outer, rings.holes);
    ceilingMesh.rotation.set(0,0,0);
    ceilingMesh.scale.set(1,1,1);
    ceilingMesh.position.set(0,c.y,0);
    ceilingMesh.material.side = THREE.DoubleSide;
    kitchenCeiling.geometry.dispose();
    kitchenCeiling.geometry = kitchenCeilingSurface ? ceilingGeometry(THREE,kitchenCeilingSurface.polygon_m) : new THREE.BufferGeometry();
    kitchenCeiling.position.y = kitchenCeilingSurface?.height_m || 0;
    kitchenCeiling.visible = !!walk && !!kitchenCeilingSurface;
    // shadowShell의 전집 천장도 같은 구멍을 둔다. 영역 밖 벽과 천장 높이는 그대로다.
    const roof = shell.children.find(o=>o.isMesh && (o.userData.ceilingRoof || Math.abs(o.position.y-c.y-.03)<.005));
    if (roof) {
      roof.geometry.dispose();
      roof.geometry = ceilingGeometry(THREE,rings.outer,rings.holes);
      roof.position.set(0,c.y,0); roof.userData.ceilingRoof = true;
      roof.material.side = THREE.DoubleSide;
      const old = shell.children.find(o=>o.userData.kitchenCeilingRoof);
      if (old) { shell.remove(old); old.geometry.dispose(); }
      if (kitchenCeilingSurface) {
        const patch = new THREE.Mesh(ceilingGeometry(THREE,kitchenCeilingSurface.polygon_m),roof.material);
        patch.position.y = kitchenCeilingSurface.height_m;
        patch.castShadow = true; patch.raycast = ()=>{};
        patch.userData.kitchenCeilingRoof = true;
        shell.add(patch);
      }
    }
  };

  let down = null, dragging = null, lightDrag = null; // lightDrag: 천장 조명을 천장 면을 따라 끌기
  let markDrag = null; // 영역 꼭짓점·핀·보유 가전 손잡이 끌기 ({id, moved})
  let wallDrag = null; // 발코니 확장: 고른 벽을 바닥을 따라 수직으로 끌기 ({id, moved})
  let opDrag = null; // 고른 창·문을 벽 따라 끌기 ({id, seg: 그 벽 {start, end}, t0: 누른 자리, moved})
  let grabbing = null, rotKey = false; // 누른 채 끌어 잡기, E를 누른 채 돌리기
  let longBox = null; // 휴대폰: 빈 곳을 길게 누르는 중 (boxselect longPress). 다 차면 boxDrag로
  let boxDrag = null; // Shift를 누른 채 빈 곳부터 끌어 사각형으로 고르기 ({id, x, y}). 화면(handlers.boxMode)이 허락할 때만
  const GRAB_PX = 6, SPIN_RAD_PER_PX = 0.012, SNAP_RAD = Math.PI / 4, WHEEL_RAD = Math.PI / 12;
  const edgePan = createEdgePan();
  const visibleFloorOrigin = createVisibleFloorOrigin(THREE);
  let catalogPreview = null, catalogDrag = null;
  let edgePointer = null, externalEdgeDrag = false;
  const rememberEdgePointer = (e) => {
    if (!e || !Number.isFinite(e.clientX) || !Number.isFinite(e.clientY)) return false;
    const point = { x: e.clientX, y: e.clientY, pointerId: e.pointerId };
    if (edgePan.active() && !edgePan.move(point)) return false;
    edgePointer = { clientX: e.clientX, clientY: e.clientY, pointerId: e.pointerId, buttons: e.buttons,
      pointerType: e.pointerType, shiftKey: !!e.shiftKey, altKey: !!e.altKey, ctrlKey: !!e.ctrlKey, metaKey: !!e.metaKey,
      movementX: 0, movementY: 0 };
    return true;
  };
  const stopEdgePan = () => {
    edgePan.stop(); externalEdgeDrag = false; edgePointer = null;
  };
  const startEdgePan = (e) => {
    stopEdgePan();
    if (!rememberEdgePointer(e)) return false;
    return edgePan.start({ x: edgePointer.clientX, y: edgePointer.clientY, pointerId: edgePointer.pointerId });
  };
  const edgePanTick = (dt) => {
    if (!edgePan.active()) return false;
    const moving = (held?.byDrag && !held.dropping) || dragging?.moved || externalEdgeDrag;
    if (!alive || walk || !moving || rotKey || ringDrag || stretchDrag || insideDrag || edgeDrag || lightDrag || wallDrag || markDrag || opDrag) { stopEdgePan(); return false; }
    if (!edgePointer) return false;
    const full = renderer.domElement.getBoundingClientRect(), viewport = handlers.editorViewport?.(full) || {};
    const usable = viewport.rect || viewport.usableRect || (viewport.left != null ? viewport : full);
    const delta = edgePan.tick(dt, usable, { exclusions: Array.isArray(viewport.exclusions) ? viewport.exclusions : [] });
    if (!delta.x && !delta.y) return false;
    const scale = perspectiveWorldPerPixel(cam.position.distanceTo(ctl.target), cam.fov, full.height, cam.zoom);
    if (!scale) return false;
    camGlide = null;
    api.panCamera(delta.x * scale, -delta.y * scale);
    // NDC는 축소한 작업 영역이 아닌 원래 renderer 사각형으로 계산한다. 이동 직후의 행렬을 레이에 쓴다.
    cam.updateMatrixWorld(true);
    const item = held, previous = item?.edgePanning;
    if (item) item.edgePanning = true;
    try { onMove({ ...edgePointer, edgePanning: true }); }
    finally { if (item) { if (previous === undefined) delete item.edgePanning; else item.edgePanning = previous; } }
    renderer.shadowMap.needsUpdate = true;
    wake();
    return true;
  };
  // 내장 그래픽처럼 느린 PC에서는 곱게 그린 한 장이 오래 걸려 둘러볼 때 뚝뚝 끊긴다.
  // 움직이는 동안에는 후처리(접촉 그림자)를 쉬고 가볍게 그리다가, 멈추면 다시 곱게 그린다. 빠른 PC는 늘 곱게 그린다.
  const SLOW_FRAME_MS = 28, SETTLE_MS = 220;
  const seenPos = new THREE.Vector3(), seenQuat = new THREE.Quaternion();
  const WALK_SLOW_FRAME_MS = 19; // 걸을 때는 60장에 못 미치면 바로 가볍게 그린다 (걷는 화면은 끊김이 더 잘 보인다)
  let fullMs = 0, lastBusy = 0, liteFrames = 0, forceLite = false;
  let warmNeeded = false, warmSig = "", warmCount = 0, drawnAt = 0, skipped = 0, fullRun = 0;
  let occlusionDirty = false, occlusionFrames = 0;
  const invalidateOcclusion = () => {
    occlusionDirty = true;
    renderer.shadowMap.needsUpdate = true;
    roomEnvDirty = true;
    warmNeeded = true;
    wakeAt = Math.max(wakeAt, performance.now() + 200);
  };
  // 처음 화면에 들어오는 물건은 그리는 준비(셰이더·그림 올리기)에 한참 걸려 걷다가 멈칫한다.
  // 걷기 시작할 때 안 보이는 것까지 한 번 그려 두면 돌아볼 때 멈칫하지 않는다.
  const warmUp = () => {
    warmNeeded = false; warmCount += 1;
    const culled = [];
    scene.traverse((o) => { if (o.frustumCulled && (o.isMesh || o.isLine || o.isPoints)) { o.frustumCulled = false; culled.push(o); } });
    const auto = renderer.shadowMap.autoUpdate;
    renderer.shadowMap.autoUpdate = true;
    composer.render();
    renderer.shadowMap.autoUpdate = false;
    renderer.setRenderTarget(null);
    renderer.render(scene, cam);
    renderer.shadowMap.autoUpdate = auto;
    culled.forEach((o) => { o.frustumCulled = true; });
  };
  let sunBusy = false; // 해가 새 자리로 옮겨 가는 중 (시각을 바꿨을 때)
  // 문짝에 방 안이 비치게: 방 가운데에서 둘러본 모습을 작게 한 번 찍어 반짝이는 면에만 입힌다.
  // 배치가 바뀌고 손을 뗀 뒤에만 다시 찍는다 (매 장면마다 찍지 않으니 느린 PC에서도 가볍다).
  const ROOM_ENV_PX = 128, ROOM_ENV_REST_MS = 700, ROOM_ENV_EVERY_MS = 2500;
  const myGloss = new Map(); // 모델 재질 → 이 화면 전용 복사본 (비친 그림은 화면마다 따로 가진다)
  const glossOf = (mat) => { if (!myGloss.has(mat)) { const m = mat.clone(); m.envMap = roomEnv?.texture || null; myGloss.set(mat, m); } return myGloss.get(mat); };
  let roomEnv = null, roomEnvDirty = true, roomEnvAt = -1e9, roomCube = null;
  const bakeRoomEnv = (now) => {
    roomEnvDirty = false; roomEnvAt = now;
    if (!model || !myGloss.size) return;
    const box = new THREE.Box3().setFromObject(model);
    if (box.isEmpty()) return;
    roomCube ??= new THREE.CubeCamera(0.05, 40, new THREE.WebGLCubeRenderTarget(ROOM_ENV_PX, { type: THREE.HalfFloatType }));
    roomCube.position.set((box.min.x + box.max.x) / 2, Math.min(1.3, box.max.y * 0.6), (box.min.z + box.max.z) / 2);
    const bg = scene.background, auto = renderer.shadowMap.autoUpdate;
    scene.background = ROOM_ENV_SKY; renderer.shadowMap.autoUpdate = false;
    roomCube.update(renderer, scene);
    scene.background = bg; renderer.shadowMap.autoUpdate = auto;
    const next = pmrem.fromCubemap(roomCube.renderTarget.texture);
    roomEnv?.dispose();
    roomEnv = next;
    myGloss.forEach((m) => { if (!m.envMap) m.needsUpdate = true; m.envMap = roomEnv.texture; });
  };
  const renderFrame = (now, dtMs) => {
    if (shaders.busy) return; // 셰이더를 따로 만드는 중. 끝나면 invalidateOcclusion으로 한 장 그린다
    if (coveredSkip(!!el.closest("[inert]"), now, drawnAt)) return;
    if (occlusionDirty) {
      occlusionDirty = false; occlusionFrames += 1; drawnAt = now; fullRun = 0;
      renderer.shadowMap.needsUpdate = true;
      composer.render();
      return;
    }
    if (roomEnvDirty && now - lastBusy > ROOM_ENV_REST_MS && now - roomEnvAt > ROOM_ENV_EVERY_MS) { bakeRoomEnv(now); wakeAt = Math.max(wakeAt, now); } // 찍고 나면 화면 그림이 지워진다. 이 장은 건너뛰지 않고 그린다
    if (fullRun >= 2) fullMs = fullMs ? fullMs * 0.8 + dtMs * 0.2 : dtMs; // 곱게 그린 장이 이어질 때 다음 장까지 걸린 시간
    const moves = !!held || !!dragging || doorsBusy || starter.visible || (walkers.length > 0 && !walkersPaused);
    if (moves || !cam.position.equals(seenPos) || !cam.quaternion.equals(seenQuat)) lastBusy = now;
    seenPos.copy(cam.position); seenQuat.copy(cam.quaternion);
    if (walk && warmNeeded && now - lastBusy > 120) { warmUp(); fullRun = 0; drawnAt = now; return; }
    // 바뀌는 것이 없으면 곱게 그린 화면을 그대로 둔다 (걸어 보기도 편집기도. 편집기는 아무것도 안 할 때 매 장 GTAO까지 그려 메인 스레드를 42% 쓰고 있었다)
    if (quietSkip({ walk: !!walk, forceLite, sunBusy, now, lastBusy, wakeAt, drawnAt })) { fullRun = 0; skipped += 1; return; }
    drawnAt = now;
    const lite = forceLite || (now - lastBusy < SETTLE_MS && fullMs > (walk ? WALK_SLOW_FRAME_MS : SLOW_FRAME_MS));
    fullRun = lite ? 0 : fullRun + 1;
    if (!lite) { renderer.shadowMap.autoUpdate = true; composer.render(); return; }
    liteFrames += 1;
    renderer.shadowMap.autoUpdate = moves || sunBusy; // 시점만 움직일 때는 그림자를 다시 만들 필요가 없다 (해가 움직이는 중이면 만든다)
    renderer.setRenderTarget(null);
    // 바로 그리면 배경색은 톤 매핑을 안 거쳐서 살구색(#ffe6c4)으로 번쩍인다. 곱게 그릴 때 보이는 색으로 잠깐 바꿔 그린다
    const bg = scene.background;
    if (bg?.isColor && bg.equals(STAGE_BG)) scene.background = STAGE_BG_SHOWN;
    renderer.render(scene, cam);
    scene.background = bg;
  };

  const rigs = new Map();    // 문 열리는 모델: placement_id → { c: 전달본 컨트롤러, d: 문·서랍별 운전자(rigs/parts.js) } (productBox에서 붙인다)
  const rigSeen = new Set(); // 처음 붙었을 때만 화면에 알린다 (모델이 늦게 와도 '문 열어 보기'가 뜨게)
  const rigState = new Map(); // placement_id → 문·서랍별 열린 정도. 다시 그려도(고르기·옮기기·돌리기) 그대로 이어진다. 저장하지는 않는다
  (function loop() {
    if (!alive) return;
    // 느린 PC에서도 걷는 빠르기가 같게 (한 번에 길게 가도 walk.step이 잘게 나눠 벽을 안 뚫는다)
    const now = performance.now(), dt = Math.min(0.25, (now - lastT) / 1000);
    lastT = now;
    if (walk) walkTick(dt);
    else {
      if (camGlide) {
        const k = Math.min(1, dt * 4);
        ctl.target.lerp(camGlide.target, k); cam.position.lerp(camGlide.pos, k);
        if (ctl.target.distanceTo(camGlide.target) < 0.01 && cam.position.distanceTo(camGlide.pos) < 0.01) camGlide = null; // 물러나기만 할 때도 다 간 뒤 멈춘다
      }
      camVel = ease(camVel, wantVelocity(camKeys), dt);
      if (isMoving(camVel)) { api.panCamera(camVel[0] * dt, camVel[1] * dt); api.orbitCamera(camVel[2] * dt); }
      ctl.update();
      edgePanTick(dt);
    }
    // 브라우저 확대·축소나 모니터 이동으로 화면 배율만 바뀌면 크기 변화가 안 잡혀 일부만 그려진다 → 매 프레임 배율을 확인
    if (renderer.getPixelRatio() !== Math.min(devicePixelRatio, 1.5)) resize();
    animateHeld();
    stepWalkers(dt);
    for (const r of rigs.values()) r.d.update(dt);
    curtainLayer.update(dt);
    if (starter.visible) starterMixer?.update(dt);
    stepSunFn?.(dt);
    lightingLayer.follow(cam.position); // 조명이 빛 수보다 많으면 보는 자리 가까운 것부터 비춘다
    renderFrame(now, dt * 1000);
    requestAnimationFrame(loop);
  })();
  // ---------- 해 ----------
  // realSun: null이면 보기 좋은 기본 해(카메라 왼쪽 위). 있으면 {direction:[x,y,z](해 쪽), color, intensity(0~1), up}
  let realSun = null, shell = null, roomR = 8;
  // 새로 단 창·유리문 자리: 벽을 뚫고, 볕도 그리로 든다. 세운 벽(block)은 뚫지 않고 그 자리 원래 문·창만 없앤다 (room3d.js cutWalls)
  const glazedSpots = (list) => (list || []).filter((p) => (GLAZED.has(p.sku) || p.sku === DOOR_SKU || BLOCK_SKUS.has(p.sku)) && p.size_m && p.center_xz)
    .map((p) => {
      const a = (p.yaw_rad ?? Math.PI / 2) - Math.PI / 2;
      return { x: p.center_xz[0], y: (p.base_m || 0) + p.size_m[1] / 2, z: p.center_xz[1], w: p.size_m[0], h: p.size_m[1], door: p.sku === DOOR_SKU,
        ...(BLOCK_SKUS.has(p.sku) ? { block: true } : {}), along: [+Math.cos(a).toFixed(4), +Math.sin(a).toFixed(4)] };
    });
  let spotKey = "", lastSpots = [];
  const openWalls = (list, force = false) => {
    if (!model) return;
    const spots = [...glazedSpots(list),...doorSpots], key = JSON.stringify(spots);
    if (!force && key === spotKey) return;
    spotKey = key;
    lastSpots = spots;
    cutWalls(model, spots);
    openingDoors.attach(model, id => {
      const wall = model.getObjectByName(id);
      return Array.isArray(wall?.material) ? wall.material[0] : wall?.material;
    });
    if (shell) { model.remove(shell); shell.traverse((o) => o.geometry?.dispose()); }
    shell = shadowShell({ traverse: (visit) => model.traverse((node) => { if (!isSceneNodeHidden(node)) visit(node); }) }, spots.filter((s) => !s.door && !s.block));
    shell.visible = !!realSun;
    model.add(shell);
    refreshCeilings();
    renderer.shadowMap.needsUpdate = true;
  };
  const roomC = new THREE.Vector3();
  // 해는 목표(goal)로 바로 바뀌지 않고 매 프레임 조금씩 다가간다(약 0.2초 시정수).
  // 시간 슬라이더를 움직이거나 하루를 재생해도 방향·색·세기·하늘빛이 끊김 없이 이어진다.
  const DEFAULT_DIR = new THREE.Vector3(-0.6, 1.6, 0.8).normalize();
  const goal = { dir: DEFAULT_DIR.clone(), color: new THREE.Color(STUDIO.color), sun: STUDIO.intensity, hemi: STUDIO.hemi, env: 1 };
  const cur = { dir: DEFAULT_DIR.clone(), color: new THREE.Color(STUDIO.color), sun: STUDIO.intensity, hemi: STUDIO.hemi, env: 1 };
  // 주변광(환경 반사) 세기. 실제 해일 때는 낮춘다: 가구·제품이 어디서나 똑같이 밝으면 볕이 닿은 면과 그늘이 구분되지 않는다.
  // 재질마다 처음 값(baseEnv)을 기억해 두고 곱한다. 새로 들어온 물체도 다음 프레임에 맞춰진다.
  let envApplied = -1, envCount = -1;
  const applyEnv = (k) => {
    let n = 0;
    scene.traverse((o) => {
      if (!o.isMesh || !o.material) return;
      for (const m of [].concat(o.material)) {
        if (m.envMapIntensity === undefined) continue;
        n++;
        if (m.userData.baseEnv === undefined) m.userData.baseEnv = m.envMapIntensity;
        m.envMapIntensity = m.userData.baseEnv * k;
      }
    });
    envApplied = k; envCount = n;
  };
  let envTick = 0;
  let snapSun = true;
  const placeSun = () => {
    sun.position.copy(roomC).addScaledVector(cur.dir, roomR * 2);
    sun.target.position.copy(roomC);
    sun.target.updateMatrixWorld();
  };
  const stepSun = (dt) => {
    const k = snapSun ? 1 : 1 - Math.exp(-dt / 0.2);
    snapSun = false;
    cur.dir.lerp(goal.dir, k).normalize();
    cur.color.lerp(goal.color, k); // 선형 색 공간에서 섞는다
    cur.sun += (goal.sun - cur.sun) * k;
    cur.hemi += (goal.hemi - cur.hemi) * k;
    sun.color.copy(cur.color);
    sun.intensity = cur.sun;
    hemi.intensity = cur.hemi;
    const cast = cur.sun > 0.01;
    if (cast !== sun.castShadow) renderer.shadowMap.needsUpdate = true;
    sun.castShadow = cast;
    sunBusy = cur.dir.distanceToSquared(goal.dir) > 1e-9 || Math.abs(goal.sun - cur.sun) > 1e-3;
    placeSun();
    cur.env += (goal.env - cur.env) * k;
    // 값이 바뀌었거나, 가끔(0.5초마다) 새로 들어온 물체가 있는지 보고 다시 맞춘다
    envTick += dt;
    if (Math.abs(cur.env - envApplied) > 0.01 || envTick > 0.5) { envTick = 0; applyEnv(cur.env); }
  };
  stepSunFn = stepSun;
  const applySun = (instant = false) => {
    if (shell) shell.visible = !!realSun; // 벽·천장 그림자: 실제 해일 때만 (창으로만 볕이 든다)
    renderer.shadowMap.needsUpdate = true; // 가볍게 그리는 중이어도 그림자는 한 번 다시 만든다
    if (!realSun) {
      goal.dir.copy(DEFAULT_DIR);
      goal.color.set(STUDIO.color);
      goal.sun = STUDIO.intensity;
      goal.hemi = STUDIO.hemi;
      goal.env = 1;
    } else {
      goal.dir.set(...realSun.direction).normalize();
      goal.color.set(realSun.color);
      Object.assign(goal, sunLevels(realSun)); // 직사광·하늘빛·주변 반사 세기 (sunlight.js)
    }
    if (instant) snapSun = true;
  };

  // 방 전체가 보이게 카메라를 잡는다 (화면 비율이 세로로 길면 더 멀리)
  // keep = true면 카메라는 그대로 두고 그림자 범위·격자만 방에 맞춘다 (저장해 둔 시점으로 돌아왔을 때)
  // 저장해 둔 시점이 쓸 만한지: 바닥에 붙었거나, 너무 가깝거나, 방 밖을 보고 있으면 방 전체 보기로 시작한다
  const sensibleCam = (box) => {
    const near = box.clone().expandByScalar(1);
    return cam.position.y >= 1.4 && cam.position.distanceTo(ctl.target) >= 2 && near.containsPoint(ctl.target);
  };
  let viewTurn = 0; // 평면도를 돌려 그리는 각도(°, planmath.viewTurnDeg)
  const frame = (keep = false) => {
    if (!model) return;
    const box = new THREE.Box3().setFromObject(model);
    const c = box.getCenter(new THREE.Vector3());
    const s = box.getSize(new THREE.Vector3()).length() * Math.max(1, 1.2 / cam.aspect);
    if (!keep || !sensibleCam(box)) {
      const [ox, oz] = viewToWorld([-0.35, 0.55], viewTurn); // 평면도를 돌려 그리는 집은 그 방향에서 본다
      cam.position.set(c.x + s * ox, c.y + s * 1.05, c.z + s * oz);
      ctl.target.copy(c);
    }
    // 그림자 범위를 방에 맞춘다
    const r = box.getSize(new THREE.Vector3()).length() / 2;
    roomC.copy(c);
    roomR = r;
    placeSun();
    Object.assign(sun.shadow.camera, { left: -r, right: r, top: r, bottom: -r, near: 0.1, far: r * 4 });
    sun.shadow.camera.updateProjectionMatrix();
    // 집어 들었을 때만 보이는 바닥 격자 (0.5 m 칸)
    const size = box.getSize(new THREE.Vector3());
    const n = Math.ceil(Math.max(size.x, size.z) / 0.5) + 2;
    if (grid) scene.remove(grid);
    grid = new THREE.GridHelper(n * 0.5, n, 0x1c2024, 0x1c2024);
    grid.material.transparent = true;
    grid.material.opacity = 0.14;
    grid.material.depthWrite = false;
    grid.position.set(Math.round(c.x * 2) / 2, 0.003, Math.round(c.z * 2) / 2);
    grid.visible = false;
    scene.add(grid);
  };

  // ---------- 집어 들기 (건축 모드) ----------
  // 고른 제품·스캔 가구가 커서를 따라오고, 다시 누르면 내려놓는다.
  // 들고 있어도 띄우지 않는다: 띄우면 비스듬히 볼 때 다른 자리에 있는 것처럼 보여서 놓으면 자리가 달라 보였다
  const heldNodes = (item) => {
    if (item.kind === "placement") return products.children.filter((c) => c.userData.placementId === item.id);
    if (item.kind === "router") return routerG.visible && routerG.children.length ? [routerG] : [];
    const out = [];
    model?.traverse((o) => {
      if (o.userData.objectId === item.id) out.push(o);                                    // Blender 가구 모델
      else if (o.isMesh && o.userData.kind === "object" && o.name === item.id && !o.userData.shared) out.push(o); // 고르기용 상자
    });
    return out;
  };
  let objectOffsets = {}, objectOffsetsKey = "{}";
  const objectOffsetOrigins = new Map();
  const objectOffsetUp = new THREE.Vector3(0, 1, 0);
  const restoreObjectOffsets = () => {
    for (const [node, {position, orientation}] of objectOffsetOrigins) {
      node.position.copy(position);
      node.quaternion.copy(orientation);
    }
    objectOffsetOrigins.clear();
  };
  const syncObjectOffsets = () => {
    restoreObjectOffsets();
    for (const [id, [dx, dz, yaw]] of Object.entries(objectOffsets)) {
      for (const node of heldNodes({ kind: "object", id })) {
        objectOffsetOrigins.set(node, {position: node.position.clone(), orientation: node.quaternion.clone()});
        node.position.x += dx;
        node.position.z += dz;
        if (yaw) node.rotateOnWorldAxis(objectOffsetUp, -yaw);
      }
    }
  };
  // 평면 yaw → 3D 회전: 제품은 -(yaw - 90°), 스캔 가구는 -yaw (glb.py와 같은 규칙)
  const rotY = (kind, yaw) => (kind === "placement" ? -(yaw - Math.PI / 2) : -yaw);
  // 공유기를 들고 다니면 아래 가구(책상·선반) 윗면에 올라간다. 놓으면 서버가 같은 규칙으로 높이를 저장한다
  const downRay = new THREE.Raycaster(), DOWN = new THREE.Vector3(0, -1, 0), rayFrom = new THREE.Vector3();
  const surfaceY = (xz) => {
    rayFrom.set(xz[0], SURFACE_MAX_M + 0.1, xz[1]);
    downRay.set(rayFrom, DOWN);
    const hit = downRay.intersectObjects(products.children, true).find((h) => h.object.isMesh && h.point.y <= SURFACE_MAX_M && !NOT_SURFACE.has(skuOf(h.object)));
    return hit ? hit.point.y : 0;
  };
  // 올려 두는 가전이 그 자리에서 올라설 윗면 높이 (없으면 바닥 0). 서버와 같은 규칙: 물건 가운데가 윗면 안에 있으면 올라간다
  const tmpP = new THREE.Vector3();
  const productTops = (skipId) => {
    const out = placementTops(last.list, skipId); // 놓은 가구·맞춤 하부장·식기세척기 위 상판 (js/stacktops.js)
    model?.traverse((o) => { // 스캔한 탁자·수납장 (고르기용 단위 상자: 크기 = scale)
      if (!o.isMesh || o.userData.kind !== "object" || o.userData.shared || !o.visible) return;
      if (!SCANNED_TOPS.has(o.userData.category || objectCats[o.name])) return;
      const top = o.position.y + o.scale.y / 2;
      if (top <= PRODUCT_SURFACE_MAX_M) out.push({ id: o.name, has: ([x, z]) => { o.worldToLocal(tmpP.set(x, o.position.y, z)); return Math.abs(tmpP.x) <= 0.5 && Math.abs(tmpP.z) <= 0.5; }, top });
    });
    return out;
  };
  const productTopY = (xz, skipId) => topAt(productTops(skipId), xz);
  const topY = (surface, xz, skipId) => (surface === "router" ? surfaceY(xz) : surface === "product" ? productTopY(xz, skipId) : null);
  // 들고 있는 것(그룹이면 구성원 모두)을 마지막으로 갈 수 있던 자리에서 to까지 옮길 때 실제로 갈 수 있는 자리
  const blockHeld = (to, want = to) => {
    if (!held || !handlers.block) return to;
    const at = handlers.block(held, held.valid || held.xz, to, held.yaw, want);
    held.valid = [...at];
    return at;
  };
  const placeHeld = () => {
    if (!held) return;
    const top = topY(held.surface, held.xz, held.id);
    const lift = held.surface === "wall" ? held.y - held.nodes[0].baseY : 0;
    for (const { node, baseY, off, rot, hung } of held.nodes) {
      // 벽에 건 것은 들어 올리지 않고 벽을 따라 그 높이 그대로 움직인다
      // 그룹으로 든 다른 구성원(off)은 처음 간격·방향 그대로 따라온다. 높이는 벽에 건 것만 같은 만큼 바뀐다
      node.position.set(held.xz[0] + (off?.[0] || 0), off ? baseY + (hung ? lift : 0) : held.surface === "wall" ? held.y : top ?? baseY, held.xz[1] + (off?.[1] || 0));
      node.rotation.set(0, off ? rot : rotY(held.kind, held.yaw), 0);
    }
  };
  function animateHeld() {
    need.visible = !held; // 들고 옮기는 동안에는 옛 자리 표시를 숨긴다
    rotRing.visible = !!ringInfo && !held && !walk && !dragging && !grabbing && !stretchDrag; // 옮기는 동안에는 고리를 숨긴다
    stretchG.visible = !!stretchInfo && !held && !walk && !dragging && !grabbing && !ringDrag;
    // 옮기거나 돌리는 동안에는 위에 뜨는 메뉴가 물건을 가리지 않게 (.canvas.moving-item)
    const busy = !!(held && !held.dropping) || !!ringDrag || !!stretchDrag || !!dragging?.moved;
    if (busy !== wasBusy) { wasBusy = busy; el.closest(".canvas")?.classList.toggle("moving-item", busy); }
    outlineG.visible = !held; spotG.visible = !!held;
    if (!held) return;
    placeHeld();
  }


  // 문: 열 수 있으면 문짝을 열어 두고, 못 열면 닫힌 채 바닥에 붉은 열림 자리를 깐다. 고르거나 놓는 중에는 열림 자리를 판정 색으로
  const doorExtras = (model, p, { selected, preview }) => {
    const [w, , d] = p.size_m, blocked = p.verdict === "no_fit";
    const hingeX = -w / 2 + DOOR_JAMB_M, leafW = w - 2 * DOOR_JAMB_M, out = [];
    const pivot = new THREE.Group();
    const hingeZ = d / 2 - DOOR_FACE_M; // 경첩 축: 문짝 앞면 왼쪽 모서리
    pivot.position.set(hingeX, 0, hingeZ);
    const leaf = [];
    model.traverse((o) => { if (o.isMesh && o.name.startsWith("leaf")) leaf.push(o); });
    leaf.forEach((o) => { o.position.x -= hingeX; o.position.z -= hingeZ; pivot.add(o); });
    pivot.rotation.y = blocked ? 0 : -DOOR_OPEN_RAD; // 경첩은 왼쪽, 앞(+z)으로 열린다
    out.push(pivot);
    if (blocked || selected || preview) {
      const fan = new THREE.Mesh(new THREE.CircleGeometry(leafW, 40, -Math.PI / 2, Math.PI / 2),
        new THREE.MeshBasicMaterial({ color: VERDICT_HEX[p.verdict] ?? VERDICT_HEX.unknown, transparent: true, opacity: 0.3, depthWrite: false, side: THREE.DoubleSide }));
      fan.rotation.x = -Math.PI / 2; // 바닥에 눕힌다: 원의 -y 쪽이 앞(+z)
      fan.position.set(hingeX, 0.007, d / 2);
      fan.userData.verdictPlate = true;
      out.push(fan);
    }
    return out;
  };
  // 이어지는 상판·가림판 재질: 옆 장 모델의 상판(stone)·몸통(white) 재질을 그대로 쓴다
  const coverMat = (look, hex, part = look === "tallcab" ? "white" : "stone") => {
    let m = null;
    const t = templates.get(`decor:${look}`);
    if (t) t.scene.traverse((o) => { if (!m && o.isMesh && o.material.name === part) m = o.material; });
    else requestModel(`decor:${look}`);
    m = m ? m.clone() : new THREE.MeshStandardMaterial({ color: part === "stone" ? 0xe8e4dc : 0xf2f2f0, roughness: 0.6 });
    if (hex) m.color.set(hex);
    return m;
  };
  // 장 칸에 끼운 빌트인 위를 덮는 판과, 제품 뒤가 비는 깊은 장(아일랜드)의 뒤 막음판. 제품 바닥 가운데 기준
  const coverParts = (w, h, d, c, id) => {
    const wide = w + c.left_m + c.right_m, tall = c.top_m - h, x = (c.right_m - c.left_m) / 2, out = [];
    const lid = new THREE.Mesh(new THREE.BoxGeometry(wide, tall, c.depth_m), coverMat(c.look, c.look === "tallcab" ? c.hex : c.top_hex));
    lid.position.set(x, h + tall / 2, c.off_m);
    out.push(lid);
    const back = c.off_m - c.depth_m / 2 + (c.back_m || 0), gap = -d / 2 - back; // 장 몸통 등에서 제품 등까지
    if (gap > 0.03) {
      const fill = new THREE.Mesh(new THREE.BoxGeometry(wide, h, gap), coverMat(c.look, c.hex, "white"));
      fill.position.set(x, h / 2, back + gap / 2);
      out.push(fill);
    }
    out.forEach((m) => { m.castShadow = m.receiveShadow = true; m.userData = { placementId: id, ownMaterial: true, cover: true }; });
    return out;
  };
  // 세운 벽에 단 문·창 자리 [u0, u1, v0, v1] (벽 가운데 기준 m): 스캔 벽처럼 그 자리를 뚫는다
  const builtWallHoles = (p, list) => {
    if (p.sku !== WALL_SKU || !p.size_m) return [];
    const [w, h, d] = p.size_m, a = (p.yaw_rad ?? Math.PI / 2) - Math.PI / 2, ux = Math.cos(a), uz = Math.sin(a), out = [];
    for (const q of list || []) {
      if (!(GLAZED.has(q.sku) || q.sku === DOOR_SKU) || !q.size_m || !q.center_xz) continue;
      const dx = q.center_xz[0] - p.center_xz[0], dz = q.center_xz[1] - p.center_xz[1];
      const u = dx * ux + dz * uz, off = Math.abs(-dx * uz + dz * ux), qa = (q.yaw_rad ?? Math.PI / 2) - Math.PI / 2;
      if (off > d / 2 + 0.15 || Math.abs(u) > w / 2 || Math.abs(Math.cos(qa) * ux + Math.sin(qa) * uz) < 0.95) continue;
      const y0 = q.base_m || 0;
      out.push([u - q.size_m[0] / 2, u + q.size_m[0] / 2, y0 - h / 2, y0 + q.size_m[1] - h / 2].map((v) => +v.toFixed(3)));
    }
    return out;
  };
  // 직접 그린 벽 끝이 집 벽·다른 그린 벽 몸 안(ㄱ·T자)이면 그 벽 먼 쪽 면까지 3D 모양만 늘인다 (꼭짓점이 파여 보이지 않게, 지예 12-21).
  // 그린 길이(size_m)는 그대로. 서버 worker/glb.py와 같은 규칙 (wallcorner.endGrow)
  const builtGrow = (p, list) => {
    if (p.sku !== WALL_SKU || !p.size_m) return [0, 0];
    const own = slabOfPlacement(p), others = [], seen = new Map(), at = new THREE.Vector3(), q = new THREE.Quaternion(), u = new THREE.Vector3();
    if (!own) return [0, 0];
    model?.traverse((o) => { if (o.isMesh && o.userData?.kind === "wall" && o.name && (seen.get(o.name)?.scale.x ?? -1) < o.scale.x) seen.set(o.name, o); });
    for (const o of seen.values()) {
      o.getWorldPosition(at); u.set(1, 0, 0).applyQuaternion(o.getWorldQuaternion(q));
      const L = o.scale.x;
      others.push(slab(o.name, [at.x - u.x * L / 2, at.z - u.z * L / 2], [at.x + u.x * L / 2, at.z + u.z * L / 2], o.scale.z / 2, o.scale.y));
    }
    for (const x of list || []) if (x !== p && x.sku === WALL_SKU && x.size_m) others.push(slabOfPlacement(x));
    return endGrow(own, others).map((v) => +v.toFixed(4));
  };
  const holeWall = (m, [w, h], holes) => {
    m.updateMatrixWorld(true);
    m.traverse((o) => {
      if (!o.isMesh || (o.name !== "wall" && o.name !== "skirt")) return;
      const box = new THREE.Box3().setFromObject(o), size = box.getSize(new THREE.Vector3()), mid = box.getCenter(new THREE.Vector3());
      const cut = o.name === "wall" ? holes : holes.filter((x) => x[2] <= -h / 2 + 0.05).map((x) => [x[0], x[1], -9, 9]); // 걸레받이는 문 자리만 끊는다
      if (!cut.length) return;
      o.geometry = piecesGeometry(wallPieces(w, size.y, cut.map((x) => [x[0], x[1], x[2] + h / 2 - mid.y, x[3] + h / 2 - mid.y])), w, size.y);
      o.userData.shared = false; // 이 벽만의 모양: 지울 때 같이 버린다
      o.position.copy(mid); o.scale.set(w, size.y, size.z); o.quaternion.identity();
    });
  };
  /** 제품 상자를 p의 자리·방향으로. 바뀌었으면 true. 가구 위에 올려 둔 것은 그 윗면 높이에 */
  const placeBox = (g, p) => {
    const x = p.center_xz[0], y = p.base_m || 0, z = p.center_xz[1], ry = -((p.yaw_rad ?? Math.PI / 2) - Math.PI / 2);
    if (g.position.x === x && g.position.y === y && g.position.z === z && g.rotation.y === ry) return false;
    g.position.set(x, y, z); g.rotation.y = ry;
    return true;
  };
  const floorPreviewLift = (root) => {
    root.updateMatrixWorld(true);
    const inverse=new THREE.Matrix4().copy(root.matrixWorld).invert(),matrix=new THREE.Matrix4(),bounds=new THREE.Box3(),part=new THREE.Box3();
    const visit=node=>{
      if(!node.visible || node.isLineSegments || node.userData?.verdictPlate)return;
      if(node.isMesh && node.geometry && [].concat(node.material).some(m=>m && m.visible!==false && (m.opacity ?? 1)>0)){
        if(!node.geometry.boundingBox)node.geometry.computeBoundingBox();
        if(node.geometry.boundingBox)bounds.union(part.copy(node.geometry.boundingBox).applyMatrix4(matrix.multiplyMatrices(inverse,node.matrixWorld)));
      }
      node.children.forEach(visit);
    };
    visit(root);return bounds.isEmpty() || !Number.isFinite(bounds.min.y)?0:-bounds.min.y;
  };
  let addonView = { volumes: false, open: 0 };
  let insideId = null, insideBox = null; // '안쪽' 탭에서 보는 장과 고른 칸 (장 좌표 mm)
  let insideAxes = null, insideOnAxis = null, insideDrag = null; // 고른 칸의 X·Y·Z 축 손잡이 (cabinnerpanel.js innerAxes)와 끌 때 부를 함수
  const insideGrips = [];
  const AXIS_HEX = { w: 0xd9363e, h: 0x2a9d5c, d: 0x2f6fde }, AXIS_KO = { w: "너비", h: "높이", d: "깊이" };
  const drawInsideAxes = (o) => { // 고른 칸의 움직이는 면마다 화살표 (X 빨강·Y 초록·Z 파랑). 가려도 보이게 맨 위에 그린다
    const old = o.getObjectByName("insideAxes");
    if (old) { old.removeFromParent(); old.traverse((m) => { m.geometry?.dispose(); m.material?.dispose(); }); }
    if (!insideBox || !insideAxes || !insideOnAxis) return;
    const g = new THREE.Group(), up = new THREE.Vector3(0, 1, 0);
    g.name = "insideAxes";
    for (const a of ["w", "h", "d"]) {
      const ax = insideAxes[a];
      if (!ax) continue;
      const hg = new THREE.Group(), mat = new THREE.MeshBasicMaterial({ color: AXIS_HEX[a], depthTest: false, depthWrite: false, transparent: true });
      hg.position.set(...ax.at.map((v) => v / 1000));
      hg.quaternion.setFromUnitVectors(up, new THREE.Vector3(...ax.dir));
      const shaft = new THREE.Mesh(new THREE.CylinderGeometry(0.01, 0.01, 0.17, 12), mat), tip = new THREE.Mesh(new THREE.ConeGeometry(0.034, 0.07, 18), mat);
      const dot = new THREE.Mesh(new THREE.SphereGeometry(0.022, 16, 12), mat), grip = new THREE.Mesh(new THREE.CylinderGeometry(0.06, 0.06, 0.28, 8), new THREE.MeshBasicMaterial({ visible: false }));
      shaft.position.y = 0.085; tip.position.y = 0.205; grip.position.y = 0.13;
      grip.userData.innerAxis = a;
      for (const m of [shaft, tip, dot, grip]) { m.raycast = () => {}; m.renderOrder = 8; m.userData.ownMaterial = true; } // 고르기에는 안 걸리고 insideAxisAt만 본다
      hg.add(shaft, tip, dot, grip);
      g.add(hg);
      insideGrips.push(grip);
    }
    o.add(g);
  };
  const drawInsideCell = () => { // 고른 칸을 옅은 상자로. 고르기(raycast)에 걸리지 않는다
    insideGrips.length = 0;
    products.traverse((o) => {
      if (!o.userData.cab || !o.userData.inside) return;
      const old = o.getObjectByName("insideCell");
      if (old) { old.removeFromParent(); old.geometry.dispose(); old.material.dispose(); }
      drawInsideAxes(o);
      if (!insideBox) return;
      const [x0, y0, z0, x1, y1, z1] = insideBox.map((v) => v / 1000);
      const m = new THREE.Mesh(new THREE.BoxGeometry(x1 - x0 - 0.004, y1 - y0 - 0.004, z1 - z0 - 0.004),
        new THREE.MeshBasicMaterial({ color: 0xa50034, transparent: true, opacity: 0.22, depthWrite: false }));
      m.name = "insideCell"; m.raycast = () => {}; m.renderOrder = 4; m.userData = { ownMaterial: true };
      m.position.set((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2);
      o.add(m);
    });
    wakeAt = performance.now() + 500;
  };
  const closedCab = (shoot) => { // 사진에는 '안쪽' 탭에서 떼어 둔 문을 달고 찍는다
    const id = insideId, box = insideBox, axes = insideAxes, onAxis = insideOnAxis;
    if (!id) return shoot();
    api.setCabInside(null);
    try { return shoot(); } finally { api.setCabInside(id, box, axes, onAxis); }
  };
  const productBox = (p, { selected = false, preview = false } = {}) => {
    const [w, h, d] = p.size_m;
    const g = new THREE.Group();
    const vhex = VERDICT_HEX[p.verdict] ?? VERDICT_HEX.unknown;
    const cab = cabOf(p); // 빌트인 주방 맞춤장: 모델 파일 없이 부재로 만든다
    const tmpl = cab ? true : p.sku && templates.get(modelKey(p));
    if (cab) {
      const inside = !preview && !!insideId && p.placement_id === insideId;
      const m = buildCabinet(cab, { preview, inside });
      m.userData.inside = inside;
      m.traverse((o) => { if (o.isMesh) o.userData.placementId = p.placement_id; });
      if (!preview) setAddonView(m, addonView); // 추가 부품(개발용 데모): 검사 공간 보기·움직임 보기 상태를 다시 그릴 때도 지킨다
      g.add(m);
    } else if (tmpl) {
      // Blender로 만든 제품 모델 (models/products/<sku>.glb, 바닥 가운데 원점, 정면 +Z). 꾸미기 가구는 크기에 맞춰 늘린다
      const [g0, g1] = preview ? [0, 0] : builtGrow(p, last.list), wl = w + g0 + g1, shift = (g1 - g0) / 2; // 그린 벽 꼭짓점 (builtGrow)
      const m = tmpl.decor ? (p.sku === DOOR_SKU ? fitDoor : fitFurniture)(tmpl.scene, tmpl.ref, new THREE.Vector3(wl, h, d)) : tmpl.f2 ? f2Model(tmpl, w, h, d) : tmpl.clone(true);
      m.position.x += shift;
      m.traverse((o) => {
        if (!o.isMesh) return;
        o.userData.shared = true;
        o.castShadow = !preview;
        o.receiveShadow = true;
        o.userData.placementId = p.placement_id;
        if (tmpl.decor) o.material = o.material.clone(), o.userData.ownMaterial = true;
        else if (glossy.has(o.material)) o.material = glossOf(o.material);
        if (o.material.name === "glass") { // 창 유리
          glassLook(o.material);
          o.castShadow = false;
          o.receiveShadow = false;
        }
        const isFinish = o.material.name === "finish";
        if (preview || (isFinish && p.hex)) {
          o.material = o.material.clone();
          o.userData.ownMaterial = true;
          if (isFinish && p.hex) o.material.color.set(p.hex);
          if (preview) Object.assign(o.material, { transparent: true, opacity: 0.5, depthWrite: false });
        }
      });
      if (tmpl.decor && !preview) tintFurniture(m, p.sku.slice(p.sku.indexOf(":") + 1), p.hex, p.part_colors, p.top_hex); // 고른 가구 색 (부위별)
      const wallLook = p.sku === WALL_SKU && !preview ? builtWallLook(finishSet, p) : null; // 세운 벽도 방·집 벽지 (지예 12-17)
      if (wallLook) m.traverse((o) => { if (o.isMesh && o.name === "wall") { o.material.dispose(); o.material = finishMaterial(wallLook.finish, wallLook.tone, wl, h); } });
      if (!preview) bindRig(m, p, g);
      // 스펙보다 깊은 모델(env_m.front, 서버 model_datum.env_m): 가운데가 원점이라 그대로면 등이 벽 속으로 들어간다. 등을 본체 등에 맞춘다
      if (!tmpl.decor && p.env_m?.front) m.position.z += p.env_m.front / 2;
      g.add(m);
      if (p.sku === DOOR_SKU) g.add(...doorExtras(m, p, { selected, preview }));
      const holes = preview ? [] : builtWallHoles(p, last.list);
      if (holes.length) holeWall(m, [wl, h], holes.map(([u0, u1, v0, v1]) => [u0 - shift, u1 - shift, v0, v1]));
    } else {
      if (p.sku) requestModel(modelKey(p));
      const body = new THREE.Mesh(
        new THREE.BoxGeometry(w, h, d),
        new THREE.MeshStandardMaterial({ color: new THREE.Color(p.hex || "#f2f2f0"), roughness: 0.55, metalness: 0.05,
          transparent: preview, opacity: preview ? 0.55 : 1 }),
      );
      body.position.y = h / 2 - (p.drop_m || 0); // 판정 상자와 같은 높이 (상판에 묻힌 인덕션은 drop_m만큼 아래)
      body.castShadow = !preview;
      body.userData = { placementId: p.placement_id };
      // 정면 표시: 앞쪽 아래 굵은 띠
      const front = new THREE.Mesh(new THREE.BoxGeometry(w * 0.9, 0.025, 0.012), new THREE.MeshBasicMaterial({ color: 0x1c2024 }));
      front.position.set(0, 0.05, d / 2 + 0.007);
      g.add(body, front);
      if (p.sku) g.userData.placeholder = true; // 모델을 아직 못 불러온 임시 상자: 화면 외곽으로 재지 않는다 (drawnBoxes)
    }
    // 판정 색 테두리: 상자 모양일 때와 고른 제품·미리 보기일 때만 (모델 위에 늘 그리면 지저분하다)
    if (!tmpl || selected || preview) {
      // 테두리 = 겹침 검사 외곽 (collide.js body와 같은 상자: 본체 + 손잡이·마감판·수전·스펙보다 큰 모델, 상판에 묻힌 만큼 아래로)
      const e = { front: p.env_m?.front || 0, top: p.env_m?.top || 0, left: p.env_m?.left || 0, right: p.env_m?.right || 0 };
      const ew = w + e.left + e.right, eh = h + e.top, ed = d + e.front;
      const edges = new THREE.LineSegments(new THREE.EdgesGeometry(new THREE.BoxGeometry(ew + 0.01, eh + 0.01, ed + 0.01)),
        new THREE.LineBasicMaterial({ color: !tmpl || preview || p.verdict === "no_fit" ? vhex : SELECT_HEX }));
      edges.position.set((e.right - e.left) / 2, eh / 2 - (p.drop_m || 0), e.front / 2);
      g.add(edges);
    }
    // 장 칸에 끼운 빌트인: 옆 장 상판이 그 위로 이어진다 (키큰장 줄이면 위 가림판)
    if (p.slot && !preview) g.add(...coverParts(w, h, d, p.slot, p.placement_id));
    // 바닥 판: 판정 색. 놓고 난 뒤에는 안 들어갈 때만 보이고, 들어가는 것은 옮기는 동안에만 보인다 (setDragVerdict)
    const plate = new THREE.Mesh(new THREE.PlaneGeometry(w + 0.08, d + 0.08),
      new THREE.MeshBasicMaterial({ color: vhex, transparent: true, opacity: selected ? 0.55 : 0.35, depthWrite: false }));
    plate.rotation.x = -Math.PI / 2;
    plate.position.y = 0.006;
    plate.userData.verdictPlate = true;
    plate.visible = preview || p.verdict === "no_fit";
    if (selected || plate.visible) g.add(plate);
    // 치수선은 그리지 않는다: 놓을 때는 판정 색 테두리만 (치수는 제품 상세에서)
    placeBox(g, p);
    Object.assign(g.userData, { placementId: p.placement_id, sku: p.sku, surface: p.hung ? "wall" : p.tabletop ? "product" : null }); // 문 컨트롤러(rig·rigId)는 남긴다
    return g;
  };
  // v2 가구 (furniture2.js): 모델을 그대로 복제한다. 판정 상자가 카탈로그 치수와 다를 때만(옛 배치 등) 그 상자에 맞춘다
  const f2Model = (tmpl, w, h, d) => {
    const m = tmpl.scene.clone(true), s = tmpl.f2.size_mm;
    m.scale.set(w / (s.w / 1000), h / (s.h / 1000), d / (s.d / 1000));
    return m;
  };
  // 문 열리는 모델: 배치마다 컨트롤러 하나. 다시 그려도(고르기·옮기기) 문 상태는 배치 id로 이어진다
  // LG 가전은 전달본 rig(rigs/handoff.js), v2 가구는 카탈로그 motions(rigs/furniture2.js)
  const bindRig = (m, p, g) => {
    const spec = rigSpecs.get(modelKey(p)), make = RIG_MAKERS[modelKey(p)];
    const motions = f2Of(p.sku)?.v2.motions;
    if (!(spec && make) && !motions?.length) return;
    try {
      const c = spec && make ? make(m, spec) : createF2Controller(m, motions);
      m.traverse((o) => { o.userData.rest = { p: o.position.clone(), q: o.quaternion.clone() }; }); // 문을 닫은 처음 자세: 화면 모델 크기는 이 자세로 잰다 (drawnBoxes)
      // 문 위치·경첩 궤적은 전달본 컨트롤러가 정한다 (옆판을 파고들지 않게 안쪽으로 비켜 여는 모델도 있다). 판정에는 쓰지 않는다
      const r = { c, d: driveRig(c, spec && make ? rigParts(spec) : f2Parts(motions)),
        root: m, spec: spec && make ? spec : null, make, template: spec && make ? templates.get(modelKey(p)) : null };
      if (rigState.has(p.placement_id)) r.d.restore(rigState.get(p.placement_id));
      rigs.set(p.placement_id, r);
      g.userData.rig = r;
      g.userData.rigId = p.placement_id;
      if (!rigSeen.has(p.placement_id)) { rigSeen.add(p.placement_id); setTimeout(() => handlers.onRig?.(p.placement_id), 0); }
    } catch (e) { console.warn("문 컨트롤러를 못 붙였어요", e); }
  };
  // 다시 그린 새 묶음이 먼저 붙고 옛 묶음은 나중에 지워지니, 지금 쓰는 컨트롤러가 그 묶음 것일 때만 목록에서 뺀다
  const keepRig = (id, r) => { if (walk && !walk.rigs.has(id)) walk.rigs.set(id, r.d.state()); }; // 걸어 보기에서 처음 건드리기 전 문 상태
  const dropRig = (g) => { if (rigs.get(g.userData.rigId) === g.userData.rig) rigs.delete(g.userData.rigId); g.userData.rig.c.dispose(); };
  const clear = (grp) => {
    for (const c of [...grp.children]) {
      grp.remove(c);
      if (c.userData.rig) dropRig(c);
      c.traverse((o) => {
        if (o.userData.ownTexture) o.material.map?.dispose();
        if (!o.userData.shared) o.geometry?.dispose();
        if (!o.userData.shared || o.userData.ownMaterial) o.material?.dispose?.();
      });
    }
  };
  // 모델이 늦게 도착하면 마지막 상태로 다시 그린다
  let last = { list: [], selectedId: null, ghost: null };
  const requestModel = (sku) => loadModel(sku).then((ok) => {
    if (!ok || !alive || dragging) return;
    api.setPlacements(last.list, last.selectedId);
    api.setGhost(last.ghost);
  });

  // ---------- 포인터 ----------
  const ray = new THREE.Raycaster(), ndc = new THREE.Vector2();
  const floor = new THREE.Plane(new THREE.Vector3(0, 1, 0), 0);
  const setNdc = (e) => {
    const r = renderer.domElement.getBoundingClientRect();
    ndc.set(((e.clientX - r.left) / r.width) * 2 - 1, -((e.clientY - r.top) / r.height) * 2 + 1);
    ray.setFromCamera(ndc, cam);
  };
  const floorPoint = (e, step = 0.05) => {
    setNdc(e);
    const hit = ray.ray.intersectPlane(floor, new THREE.Vector3());
    if (!hit) return null;
    const snap = (v) => Math.round(v / step) * step;
    return [snap(hit.x), snap(hit.z)];
  };
  const previewFloorTargets = () => {
    const floors=[],opaqueWalls=[];
    model?.traverse(o=>{if(!o.isMesh || !o.visible || isSceneNodeHidden(o))return;
      if(o.userData.kind==='floor')floors.push(o);
      else if(o.userData.kind==='wall')opaqueWalls.push(o);
    });
    for(const p of products.children)if(['decor:wall','decor:partition'].includes(p.userData.sku))opaqueWalls.push(p);
    return {floors,walls:opaqueWalls};
  };
  const cancelPreviewDrag = (e) => {
    if(!catalogDrag)return;
    if(e?.pointerId!=null && catalogDrag.pointerId!=null && e.pointerId!==catalogDrag.pointerId)return;
    const original=catalogDrag.original;catalogDrag=null;down=null;stopEdgePan();ctl.enabled=true;
    handlers.onPreviewCancel?.({center_xz:original.pose.center_xz,yaw_rad:original.pose.yaw_rad,base_m:original.base_m || 0});
  };
  // 벽 seg를 따라 커서가 가리키는 자리 (벽 시작에서 m). 벽 면(세로 판)을 맞히고, 벽을 거의 옆에서 보면 바닥 자리로
  const _wn = new THREE.Vector3(), _wp = new THREE.Plane(), _wh = new THREE.Vector3();
  const alongWall = (e, seg) => {
    setNdc(e);
    const [ax, az] = seg.start, dx = seg.end[0] - ax, dz = seg.end[1] - az, L = Math.hypot(dx, dz) || 1;
    _wn.set(-dz / L, 0, dx / L);
    _wp.setFromNormalAndCoplanarPoint(_wn, _wh.set(ax, 0, az));
    const hit = Math.abs(ray.ray.direction.dot(_wn)) > 0.15 ? ray.ray.intersectPlane(_wp, _wh) : ray.ray.intersectPlane(floor, _wh);
    return hit ? ((hit.x - ax) * dx + (hit.z - az) * dz) / L : null;
  };
  // 창·문을 끄는 동안 커서 밑 벽: 다른 벽이면 그 벽으로 옮겨 놓는다 (지예 12-16). 고르는 것과 같은 벽 찾기(문·창 구멍도 그 벽)
  const opHop = (e) => {
    if (!model) return {};
    setNdc(e);
    const w = wallUnderRay(model, ray.ray, handlers.openingWall, null, wallSeen()); // 흐린 벽 너머도 보이는 대로
    return w?.name ? { wall: w.name, o: ray.ray.origin.toArray(), d: ray.ray.direction.toArray() } : {};
  };
  // 가구 윗면(책상·선반·식탁)을 가리키면 그 윗면 자리. 공유기·작은 가전처럼 위에 올려놓는 물건을 놓거나 옮길 때 쓴다
  // surface: "router"(선반 꼭대기까지) | "product"(식탁·아일랜드·하부장 높이까지), skipId: 지금 들고 있는 것(자기 자신은 받침이 아니다)
  const surfaceHit = (e, surface, skipId) => {
    setNdc(e);
    const max = surface === "product" ? PRODUCT_SURFACE_MAX_M : SURFACE_MAX_M;
    const hosts = surface === "product" ? new Set(placementTops(last.list, skipId).map((t) => t.id)) : null; // 서버가 받침으로 보는 것만
    const targets = products.children.filter((c) => c.userData.placementId !== skipId && (hosts ? hosts.has(c.userData.placementId) : !NOT_SURFACE.has(c.userData.sku)));
    if (surface === "product" && model) model.traverse((o) => {
      if (o.isMesh && o.userData.kind === "object" && !o.userData.shared && o.visible && SCANNED_TOPS.has(o.userData.category || objectCats[o.name])) targets.push(o);
    });
    const hit = ray.intersectObjects(targets, true).find((h) => h.object.isMesh && h.face && h.point.y <= max + 0.01
      && tmp.copy(h.face.normal).transformDirection(h.object.matrixWorld).y > 0.7);
    return hit ? hit.point : null;
  };
  const surfacePoint = (e, surface = "router", skipId = null) => {
    const pt = surfaceHit(e, surface, skipId);
    if (!pt) return floorPoint(e);
    const snap = (v) => Math.round(v / 0.05) * 0.05;
    return surface === "product" ? [snap(pt.x), snap(pt.z)] : [pt.x, pt.z];
  };
  // 높이 h인 수평면에서 커서가 가리키는 점. 위에 올린 물건은 잡은 높이의 평면을 따라가야 바닥 먼 곳으로 튀지 않는다
  const planePoint = (e, h) => { setNdc(e); return onPlane(ray.ray.origin.toArray(), ray.ray.direction.toArray(), h); };
  // 벽걸이 제품은 마우스가 가리키는 벽 자리를 따라간다 (계산은 handlers.hangPoint → js/wallmount.js)
  const wallPoint = (e) => { const p = floorPoint(e, 0.01); return handlers.hangPoint?.(ray.ray.origin.toArray(), ray.ray.direction.toArray(), p, !!e.altKey) || p; };
  // 장 칸에 끼우는 빌트인은 가리킨 장이 선 자리를 따라간다 (비스듬히 보면 장 윗면 너머 바닥은 벽 뒤다)
  const cabPoint = (e) => {
    setNdc(e);
    const hit = ray.intersectObjects([...products.children.filter((c) => c.userData.sku in DOOR_BACK_M), carveG], true).find((h) => h.object.isMesh);
    return hit ? [hit.point.x, hit.point.z] : null;
  };
  // 숫자면 그 높이(m) 평면에서 가리킨 자리 (든 조명: 천장·벽등 높이)
  const pointFor = (e) => { const sf = handlers.onSurface?.(); return typeof sf === "number" ? planePoint(e, sf) || floorPoint(e) : sf === "wall" ? wallPoint(e) : sf === "slot" ? cabPoint(e) || floorPoint(e) : sf ? surfacePoint(e, sf === true ? "router" : sf) : floorPoint(e); };
  // 반투명한 면(창 유리 등, 벽은 이제 안 흐림)은 내려다볼 때는 그 너머를 누른 것으로 치고, 눈높이로 볼 때는 그 벽을 누른 것으로 친다.
  // 벽 고르기(철거·벽 고치기·맞춤가구)와 빈 곳 누르기가 모두 이것으로 본다: 보이는 대로 골라진다
  const wallSeen = () => {
    toCam.copy(cam.position).sub(ctl.target);
    const level = Math.atan2(toCam.y, Math.hypot(toCam.x, toCam.z)) < THREE.MathUtils.degToRad(25);
    return (o) => level || [].concat(o.material).every((m) => (m.opacity ?? 1) > 0.5);
  };
  const markAt = (e) => { setNdc(e); return ray.intersectObjects(homeEdit.handles(), false)[0]?.object.userData.mark || null; };
  const pick = (e) => {
    setNdc(e);
    const targets = [...products.children,lightingLayer.group,curtainLayer.group,openingDoors.group,...(catalogPreview?[ghost]:[])];
    if (routerG.visible) targets.push(routerG);
    if (model) model.traverse((o) => { if (o.isMesh && o.userData?.kind === "object" && o.visible) targets.push(o); });
    // 스캔한 문·창도 눌러서 고른다 (폭 바꾸기). 원래 상자는 안 보이지만 고르는 데 쓴다. 붙박이장 앞면은 문이 아니라 뒤 수납장이 잡히게 뺀다
    if (model && !wallPick) model.traverse((o) => { if (o.isMesh && o.visible && !o.userData.shared && !o.userData.replaced && !o.userData.closet && ['door','window','opening'].includes(o.userData?.kind)) targets.push(o); });
    if (wallPick && model) {
      // 벽 철거 고르기: 벽만 맞힌다. 문·창·트인 곳 구멍을 눌러도 그 벽, 문·창 상자는 handlers.openingWall로 그 벽 (room3d.wallUnderRay)
      const at = {}, w = wallUnderRay(model, ray.ray, handlers.openingWall, at, wallSeen()), name = w?.name;
      if (at.opening && handlers.openingDrag?.(at.opening)) return { type: "opening", id: at.opening }; // 벽 고치기에서 고른 창·문은 잡아 끈다
      if (!name) return null;
      const xz = wallSide(w);
      return { type: "wall", id: wallChainMode ? faceOf(name, xz, true).wall_id : name, opening: at.opening, xz };
    }
    // 면만 맞힌다: 고른 물건의 테두리 선은 1 m 밖에서도 맞은 것으로 쳐서, 옆 물건을 눌러도 고른 물건이 다시 잡혔다
    let hit = ray.intersectObjects(targets, true).find((h) => {
      if(!h.object.isMesh)return false;
      for(let node=h.object;node;node=node.parent)if(!node.visible)return false;
      return true;
    });
    if (hit && model && wallBlocks(model, ray.ray, hit.distance, wallSeen())) hit = null; // 벽에 가려진 건너편 물건은 안 골라진다 (지예 12-22)
    // 하우니 포인터: 벽도 고른다. 앞에 놓인 물건이 더 가까우면 그 물건, 문·창 구멍을 누르면 그 문·창
    const aimed = aimWalls && model && aimWall(hit);
    if (aimed) { const xz = wallSide(aimed.w); return { type: "wall", id: faceOf(aimed.w.name, xz, true).wall_id, opening: aimed.at.opening, xz }; }
    if (!hit) return null;
    let o = hit.object;
    for(let node=o;node;node=node.parent)if(node===ghost && catalogPreview)return {type:'preview',id:'catalog-preview'};
    // 누른 자리(평면): 0.25 m 보는 쪽으로 당긴다. 벽지·바닥 탭에서 세운 벽·가구·문을 눌러도 이쪽 영역이 골라지게 (roomPointAt과 같은 거리)
    const rd = ray.ray.direction, rh = Math.hypot(rd.x, rd.z) || 1, xz = [hit.point.x - (rd.x / rh) * 0.25, hit.point.z - (rd.z / rh) * 0.25];
    const attachedOpening = openingDoors.openingOf(o);
    if (attachedOpening) return {type:'opening',id:attachedOpening,xz};
    if(o.userData.curtainId)return {type:'curtain',id:o.userData.curtainId};
    if(o.userData.lightId)return {type:'light',id:o.userData.lightId};
    if (['door','window','opening'].includes(o.userData?.kind)) return { type: "opening", id: o.name, xz };
    while (o && !o.userData?.placementId && o.userData?.kind !== "object" && !o.userData?.router) o = o.parent;
    if (!o) return null;
    if (o.userData.router) return { type: "router", id: "router" };
    const mat = hit.object.material?.name || null; // 누른 면의 재질: 색 고르기에서 그 부위를 바로 고른다
    const y = hit.point.y; // 누른 점 높이: 끌면 이 높이 평면을 따라가야 누른 점이 커서에 붙어 있다
    if (o.userData.placementId) return { type: "placement", id: o.userData.placementId, mat, y, xz };
    return { type: "object", id: o.name, mat, y, xz };
  };
  // 벽을 누른 쪽: 맞은 벽 면에서 0.25 m 보는 쪽으로 당긴 점 (주방·방이 같이 쓰는 벽에서 어느 쪽인지, 지예 12-21).
  // 벽 뒤 바닥점(floorPoint)은 벽 너머라 쓰면 안 된다. 면을 못 맞히면(문 구멍 등) 카메라 자리
  const wallSide = (w) => {
    const h = ray.intersectObject(w, false)[0], rd = ray.ray.direction, rh = Math.hypot(rd.x, rd.z) || 1;
    return h ? [h.point.x - (rd.x / rh) * 0.25, h.point.z - (rd.z / rh) * 0.25] : [cam.position.x, cam.position.z];
  };
  // 하우니 포인터: 누르면 골라질 벽만 옅게 (앞에 물건이 있으면 안 칠한다)
  const aimHover = (e) => {
    if (!aimWalls || wallPick || wallHoverMode || !model || e.buttons || performance.now() - aimHoverAt < 60) return;
    aimHoverAt = performance.now();
    const h = pick(e);
    let w = null;
    if (h?.type === "wall") model.traverse((o) => { if (!w && o.isMesh && o.userData?.kind === "wall" && o.visible && o.name === h.id) w = o; });
    hoverWall(w, h?.xz);
  };
  // 포인터가 가리키는 벽 (물건이 벽보다 앞이면 null). 이어진 벽 토막은 맞춤가구 벽 고르기와 같은 한 벽면(faceOf)
  const aimWall = (hit) => {
    const at = {}, w = wallUnderRay(model, ray.ray, handlers.openingWall, at, wallSeen());
    if (!w) return null;
    const d = ray.intersectObject(w, false)[0]?.distance;
    return !hit || (d != null && d < hit.distance) ? { w, at } : null;
  };
  // 이어진 벽 토막 중 누른 쪽(xz) 벽면: 그 쪽으로 뻗은 벽(주방·발코니 사이 벽)에서 끊는다 (지예 12-22). 누른 벽면(picked)은 markWall이 쓴다
  let pickedFace = null;
  const faceOf = (name, xz, picked = false) => {
    const info = wallChainInfo(), chain = info.byId.get(name);
    const face = chain ? faceSpan(chain, info.data, xz) : { wall_id: name, wall_ids: [name] };
    if (picked) pickedFace = face;
    return face;
  };
  // 치우기에서 마우스가 올라간 스캔 가구·창. top = ✕를 띄울 자리(위쪽 가운데)
  const hoverHit = (e) => {
    setNdc(e);
    const targets = [];
    model?.traverse((o) => { if (o.isMesh && o.visible && !o.userData.shared && !o.userData.replaced && (o.userData?.kind === "object" || o.userData?.kind === "window")) targets.push(o); });
    products.traverse((o) => { if (o.isMesh && o.visible && o.userData.placementId) targets.push(o); }); // 놓은 가구도 (치울 수 있는지는 화면이 정한다)
    const h = ray.intersectObjects(targets, false)[0], o = h && !(model && wallBlocks(model, ray.ray, h.distance, wallSeen())) ? h.object : null; // 벽 건너편은 ✕ 안 띄움
    if (o?.userData.placementId) return { type: "placement", id: o.userData.placementId };
    return o ? { type: o.userData.kind, id: o.name, top: [o.position.x, o.position.y + o.scale.y / 2, o.position.z] } : null;
  };
  // ---- 회전 고리 끌기 ----
  const ringPlane = new THREE.Plane(new THREE.Vector3(0, 1, 0), 0);
  const ringPoint = (e) => {
    setNdc(e);
    ringPlane.constant = -(ringInfo?.y || 0);
    const v = ray.ray.intersectPlane(ringPlane, new THREE.Vector3());
    return v && [v.x, v.z];
  };
  const ringAt = (e) => {
    if (!rotRing.visible || !ringInfo || walk) return false;
    setNdc(e);
    const h = ray.intersectObjects(rotRing.children, true).find((x) => x.object.userData.ringPart);
    if (!h) return false;
    // 고리와 손잡이는 늘 맨 위에 그려진다: 보이는 대로 먼저 잡힌다 (옆 의자·책상 위에 걸쳐 있어도).
    // 손잡이는 언제나 잡힌다. 고리 줄만 고른 물건 몸통 너머면 몸통을 잡는다 (냉장고를 눌렀는데 돌아가면 안 된다)
    if (ray.intersectObjects(rotRing.children, true).some((x) => x.object.userData.knob)) return true;
    const mine = ray.intersectObjects(heldNodes(ringInfo), true).find((x) => x.object.visible && x.point.y > (ringInfo.y || 0) + 0.03);
    return !mine || h.distance <= mine.distance + 0.01;
  };
  const wrap = (a) => Math.atan2(Math.sin(a), Math.cos(a));
  const startRing = (e) => {
    const p = ringPoint(e);
    if (!p) return;
    const item = { kind: ringInfo.kind, id: ringInfo.id, xz: [...ringInfo.xz], yaw: ringInfo.yaw };
    const rot = rotY(item.kind, item.yaw);
    ringDrag = { item, nodes: heldNodes(item), rot, grab: pointerAngle(item.xz, p), a: rot, yaw: item.yaw, moved: false };
    ctl.enabled = false;
    renderer.domElement.setPointerCapture?.(e.pointerId);
    renderer.domElement.style.cursor = "grabbing";
    ringMat.color.setHex(RING_ON_HEX); knobRimMat.color.setHex(RING_ON_HEX); ringMat.opacity = 0.9;
  };
  const moveRing = (e) => {
    const p = ringPoint(e);
    if (!p) return;
    const g = ringDrag, now = pointerAngle(g.item.xz, p);
    // 커서가 뒤쪽(±180°)을 넘어가도 이어지게 잡은 각도를 따라 옮긴다
    const a = snapTurn(turnTo({ rot: g.rot, grab: g.grab }, g.grab + wrap(now - g.grab)), { fine: e.shiftKey, free: e.altKey });
    const yaw = wrap(g.item.kind === "placement" ? Math.PI / 2 - a : -a);
    if (handlers.canPose?.({ ...g.item, yaw }) === false) return;
    if (Math.abs(wrap(now - g.grab)) > Math.PI * 0.9) { g.rot = g.a; g.grab = now; } // 반 바퀴 넘게 돌리면 기준을 다시 잡는다
    g.a = a;
    g.moved = g.moved || Math.abs(wrap(a - rotY(g.item.kind, g.item.yaw))) > 1e-4;
    g.yaw = yaw;
    for (const n of g.nodes) n.rotation.y = a;
    rotRing.getObjectByName("arm").rotation.y = a;
    const r = el.getBoundingClientRect();
    ringChip.textContent = degLabel(a);
    ringChip.style.left = `${e.clientX - r.left + 16}px`;
    ringChip.style.top = `${e.clientY - r.top - 34}px`;
    ringChip.hidden = false;
    handlers.onRingMove?.({ ...g.item, yaw: g.yaw });
  };
  const endRing = () => {
    const g = ringDrag;
    ringDrag = null;
    ctl.enabled = true;
    ringChip.hidden = true;
    renderer.domElement.style.cursor = "";
    ringMat.color.setHex(RING_HEX); knobRimMat.color.setHex(RING_HEX); ringMat.opacity = 0.55;
    if (g.moved) { ringInfo = { ...ringInfo, yaw: g.yaw }; handlers.onRingEnd?.({ ...g.item, yaw: g.yaw }); }
  };
  // ---- 끼워 넣기 미리 보기: 끄는 동안 장이 칸을 내준 모습 (저장은 놓을 때 서버가) ----
  const carveG = new THREE.Group();
  scene.add(carveG);
  // 벽 길이 재기: 고른 벽 발치에 줄자처럼 긋는 선 (벽에 가려도 보인다)
  const tapeG = new THREE.Group();
  tapeG.visible = false;
  scene.add(tapeG);
  const tapeMat = new THREE.MeshBasicMaterial({ color: "#1f1f1f", depthTest: false, transparent: true });
  // 고른 벽 표시 (맞춤가구 배치안: 범위 → 벽): 벽 발치에 굵은 띠. 장면·저장과 상관없는 표시만
  const wallMarkG = new THREE.Group();
  wallMarkG.visible = false;
  scene.add(wallMarkG);
  const wallMarkMat = new THREE.MeshBasicMaterial({ color: "#A50034", depthTest: false, transparent: true, opacity: 0.85 });
  // 벽 옮기기 미리 보기: 끄는 동안 고른 벽(과 그 문·창)이 실제로 따라오고, 늘고 주는 옆 벽은 새 길이로, 바닥에 옮길 수 있는 범위 띠
  const wallPrevG = new THREE.Group();
  wallPrevG.visible = false;
  scene.add(wallPrevG);
  const bandMat = new THREE.MeshBasicMaterial({ color: "#A50034", depthTest: false, transparent: true, opacity: 0.08 });
  const bandEndMat = new THREE.MeshBasicMaterial({ color: "#A50034", depthTest: false, transparent: true, opacity: 0.75 });
  let opPrev = null; // 창·문 옮겨 보기 {model, shifted: [[obj, x, z]]}
  let wallPrev = null; // {model, shifted: [[obj, x, z]], hidden: [obj], mats: [material]}
  const clearWallPreview = () => {
    if (wallPrev?.model === model) {
      for (const [o, x, z] of wallPrev.shifted) { o.position.x = x; o.position.z = z; }
      for (const o of wallPrev.hidden) o.visible = true;
    }
    wallPrev?.mats.forEach((m) => m.dispose());
    wallPrevG.children.forEach((c) => c.geometry.dispose());
    wallPrevG.clear();
    wallPrevG.visible = false;
    wallPrev = null;
  };
  // 도면과 다른 벽: 3D 벽을 붉게, 빠진 벽은 바닥에 붉은 선
  const flagG = new THREE.Group();
  flagG.visible = false;
  scene.add(flagG);
  const flagMat = new THREE.MeshBasicMaterial({ color: "#A50034", depthTest: false, transparent: true, opacity: 0.85 });
  let flagged = null, flagLast = [null, null];
  // 벽지 칠할 방: 바닥에 옅게 깔고 테두리를 긋는다 (가구에 가려도 보인다)
  const roomMark = new THREE.Group();
  roomMark.visible = false;
  scene.add(roomMark);
  const markFill = new THREE.MeshBasicMaterial({ color: "#A50034", transparent: true, opacity: 0.07, depthWrite: false });
  const markLine = new THREE.LineBasicMaterial({ color: "#A50034", transparent: true, opacity: 0.85, depthTest: false });
  // 거는 장의 높이가 옆 장과 맞은 자리: 두 장에 걸친 가는 줄 {y, a, b} (지예 12-19)
  const rowLine = new THREE.Mesh(new THREE.BoxGeometry(1, 0.008, 0.008), new THREE.MeshBasicMaterial({ color: "#A50034", transparent: true, opacity: 0.9, depthTest: false }));
  rowLine.visible = false;
  rowLine.renderOrder = 20;
  scene.add(rowLine);
  const setRowLine = (l) => {
    rowLine.visible = !!l;
    if (!l) return;
    const dx = l.b[0] - l.a[0], dz = l.b[1] - l.a[1];
    rowLine.scale.x = Math.hypot(dx, dz);
    rowLine.position.set((l.a[0] + l.b[0]) / 2, l.y, (l.a[1] + l.b[1]) / 2);
    rowLine.rotation.y = -Math.atan2(dz, dx);
  };
  let carveKey = null, carveHid = [];
  const setCarve = (c) => {
    const key = c ? JSON.stringify(c) : null;
    if (key === carveKey) return;
    carveKey = key;
    carveHid.forEach((o) => { o.visible = true; });
    carveHid = [];
    clear(carveG);
    if (!c) return;
    for (const g of products.children) if (c.hide.includes(g.userData.placementId)) { g.visible = false; carveHid.push(g); }
    for (const id of c.hideObjects || []) for (const o of heldNodes({ kind: "object", id })) if (o.visible) { o.visible = false; carveHid.push(o); }
    for (const q of c.pieces) carveG.add(productBox(q));
    if (c.lid) {
      const g = new THREE.Group();
      g.add(...coverParts(c.lid.size_m[0], c.lid.size_m[1], c.lid.size_m[2], c.lid.slot, null));
      g.position.set(c.lid.xz[0], 0, c.lid.xz[1]);
      g.rotation.y = rotY("placement", c.lid.yaw);
      carveG.add(g);
    }
  };
  // ---- 장 끝 손잡이 끌기 ----
  const stretchAt = (e) => {
    if (!stretchG.visible || !stretchInfo || walk) return 0;
    setNdc(e);
    return ray.intersectObjects(stretchG.children.filter((h) => h.visible), true).find((x) => x.object.userData.stretch)?.object.userData.stretch || 0;
  };
  const stretchPoint = (e) => {
    setNdc(e);
    ringPlane.constant = -(stretchInfo?.y || 0);
    const v = ray.ray.intersectPlane(ringPlane, new THREE.Vector3());
    return v && [v.x, v.z];
  };
  const startStretch = (e, side) => {
    const p = stretchPoint(e);
    if (!p) return;
    // 깊이는 90° 돌려 놓은 장의 길이로 본다 (같은 계산을 쓴다)
    const axis = Math.abs(side) === 2 ? "d" : "w", i = stretchInfo;
    const base = axis === "d" ? { ...i, xz: [...i.xz], yaw: i.yaw + Math.PI / 2, w: i.d, d: i.w } : { ...i, xz: [...i.xz] };
    side = Math.sign(side);
    stretchDrag = { base, side, axis, off: reachOf(base, side, p) - base.w, now: null, moved: false };
    ctl.enabled = false;
    renderer.domElement.setPointerCapture?.(e.pointerId);
    renderer.domElement.style.cursor = axis === "d" ? "ns-resize" : "ew-resize";
    knobRimMat.color.setHex(RING_ON_HEX);
  };
  const moveStretch = (e) => {
    const p = stretchPoint(e), g = stretchDrag;
    if (!p) return;
    const r = handlers.stretch?.(g.base, g.side, reachOf(g.base, g.side, p) - g.off, e.altKey, g.axis);
    if (!r) return;
    g.now = r;
    g.moved = g.moved || Math.abs(r.w - g.base.w) > 1e-4;
    stretchInfo = { ...stretchInfo, xz: r.xz, [g.axis]: r.w };
    placeStretch();
    const box = el.getBoundingClientRect();
    ringChip.textContent = `${Math.round(r.w * 1000).toLocaleString("ko-KR")} mm`;
    ringChip.style.left = `${e.clientX - box.left + 16}px`;
    ringChip.style.top = `${e.clientY - box.top - 34}px`;
    ringChip.hidden = false;
    handlers.onStretchMove?.(g.base.id, r, g.axis);
  };
  const endStretch = () => {
    const g = stretchDrag;
    stretchDrag = null;
    ctl.enabled = true;
    ringChip.hidden = true;
    renderer.domElement.style.cursor = "";
    knobRimMat.color.setHex(RING_HEX);
    if (g.moved && g.now) handlers.onStretchEnd?.(g.base, g.now, g.axis);
  };
  // ---- 맞춤장 안쪽 칸 축 손잡이 끌기: 축을 따라 끈 거리만큼 그 치수가 바뀐다 (5 mm씩, Alt는 1 mm) ----
  const insideAxisAt = (e) => {
    if (!insideGrips.length || !insideOnAxis || walk) return null;
    setNdc(e);
    const hits = [];
    for (const g of insideGrips) if (g.parent?.parent?.parent) THREE.Mesh.prototype.raycast.call(g, ray, hits);
    hits.sort((p, q) => p.distance - q.distance);
    return hits[0]?.object.userData.innerAxis || null;
  };
  const axisT = (e, o, d) => { // 커서 광선과 축 직선이 가장 가까운 축 위 자리 (m). 축을 똑바로 보고 있으면 null
    setNdc(e);
    const r = ray.ray, w0 = r.origin.clone().sub(o), b = r.direction.dot(d), den = 1 - b * b;
    return den < 1e-4 ? null : (w0.dot(d) - b * w0.dot(r.direction)) / den;
  };
  const startInside = (e, a) => {
    const grip = insideGrips.find((g) => g.userData.innerAxis === a), ax = insideAxes?.[a];
    if (!grip || !ax) return;
    grip.updateWorldMatrix(true, false);
    const o = grip.parent.getWorldPosition(new THREE.Vector3()), d = new THREE.Vector3(0, 1, 0).applyQuaternion(grip.parent.getWorldQuaternion(new THREE.Quaternion())).normalize();
    const t0 = axisT(e, o, d);
    if (t0 == null) return;
    insideDrag = { a, o, d, t0, ax: { ...ax }, v: ax.mm, moved: false };
    ctl.enabled = false;
    renderer.domElement.setPointerCapture?.(e.pointerId);
    renderer.domElement.style.cursor = "grabbing";
  };
  const moveInside = (e) => {
    const g = insideDrag, t = axisT(e, g.o, g.d);
    if (t == null) return;
    const raw = g.ax.mm + (t - g.t0) * 1000, v = Math.min(g.ax.max, Math.max(g.ax.min, e.altKey ? Math.round(raw) : Math.round(raw / 5) * 5));
    const box = el.getBoundingClientRect(), f = (n) => Math.round(n).toLocaleString("ko-KR");
    ringChip.textContent = `${AXIS_KO[g.a]} ${f(v)} mm${v !== g.ax.orig ? ` · 원래 ${f(g.ax.orig)}` : ""}`;
    ringChip.style.left = `${e.clientX - box.left + 16}px`;
    ringChip.style.top = `${e.clientY - box.top - 34}px`;
    ringChip.hidden = false;
    if (v === g.v) return;
    g.v = v; g.moved = true;
    insideOnAxis?.(g.a, v, false);
  };
  const endInside = () => {
    const g = insideDrag;
    insideDrag = null;
    ctl.enabled = true;
    ringChip.hidden = true;
    renderer.domElement.style.cursor = "";
    if (g.moved) insideOnAxis?.(g.a, g.v, true);
  };
  // ---- 벽 고치기 테두리 손잡이: 고른 창·문·벽의 테두리를 잡고 끌어 크기를 바꾼다 (지예 12-15: 슬라이더 말고) ----
  // f: {key, start:[x,z], end:[x,z], thick, rect:{l,r,b,t} mm (벽 시작에서 벽 따라, 바닥에서), edges:["l","r","b","t"] 중 끌 수 있는 변}
  const edgeG = new THREE.Group();
  edgeG.visible = false;
  scene.add(edgeG);
  const edgeLineMat = new THREE.LineBasicMaterial({ color: RING_ON_HEX, depthTest: false, depthWrite: false, transparent: true });
  const edgeGripMat = new THREE.MeshBasicMaterial({ visible: false });
  const edgeFillMat = new THREE.MeshBasicMaterial({ color: RING_ON_HEX, transparent: true, opacity: 0.22, depthTest: false, depthWrite: false, side: THREE.DoubleSide });
  const edgePlane = new THREE.Plane();
  let edgeInfo = null, edgeDrag = null;
  const edgeAxes = (f) => {
    const L = Math.hypot(f.end[0] - f.start[0], f.end[1] - f.start[1]) || 1, d = [(f.end[0] - f.start[0]) / L, (f.end[1] - f.start[1]) / L];
    let n = [-d[1], d[0]];
    if ((cam.position.x - f.start[0]) * n[0] + (cam.position.z - f.start[1]) * n[1] < 0) n = [-n[0], -n[1]]; // 카메라 쪽 벽면에 그린다
    return { d, n };
  };
  const placeEdge = () => {
    for (const c of [...edgeG.children]) { edgeG.remove(c); c.traverse((o) => o.geometry?.dispose()); }
    const f = edgeInfo;
    edgeG.visible = !!f && !walk;
    if (!f) return;
    const { d, n } = edgeAxes(f), off = (f.thick || 0.1) / 2 + 0.01;
    const P = (u, y) => new THREE.Vector3(f.start[0] + (d[0] * u) / 1000 + n[0] * off, y / 1000, f.start[1] + (d[1] * u) / 1000 + n[1] * off);
    const { l, r, b, t } = f.rect;
    const line = new THREE.LineLoop(new THREE.BufferGeometry().setFromPoints([P(l, b), P(r, b), P(r, t), P(l, t)]), edgeLineMat);
    line.renderOrder = 7;
    edgeG.add(line);
    if (!f.edges.length) { // 손잡이 없는 테두리 = 넣기 전 자리 (창·문 모드): 옅게 채워 어디 들어갈지 보이게
      const fill = new THREE.Mesh(new THREE.PlaneGeometry(Math.max(r - l, 1) / 1000, Math.max(t - b, 1) / 1000), edgeFillMat);
      fill.position.copy(P((l + r) / 2, (b + t) / 2));
      fill.lookAt(fill.position.x + n[0], fill.position.y, fill.position.z + n[1]);
      fill.renderOrder = 6;
      edgeG.add(fill);
    }
    const mid = { l: [l, (b + t) / 2], r: [r, (b + t) / 2], b: [(l + r) / 2, b], t: [(l + r) / 2, t] };
    for (const k of f.edges) {
      const h = new THREE.Group();
      h.position.copy(P(...mid[k]));
      h.lookAt(h.position.x + n[0], h.position.y, h.position.z + n[1]);
      h.scale.setScalar(Math.max(1, cam.position.distanceTo(h.position) / 6)); // 멀리서 봐도 보일 만큼만 (지예 12-16: 점이 너무 컸다)
      const rim = new THREE.Mesh(new THREE.CircleGeometry(0.045, 24), knobRimMat), dot = new THREE.Mesh(new THREE.CircleGeometry(0.034, 24), knobMat);
      const grip = new THREE.Mesh(new THREE.CircleGeometry(0.13, 16), edgeGripMat); // 보이는 점보다 넓게 잡힌다 (휴대폰 손가락)
      rim.renderOrder = 8; dot.renderOrder = 9; dot.position.z = 0.001;
      grip.userData.edge = k;
      h.add(rim, dot, grip);
      edgeG.add(h);
    }
  };
  const edgeAt = (e) => {
    if (!edgeG.visible || !edgeInfo || walk) return null;
    setNdc(e);
    const k = ray.intersectObjects(edgeG.children, true).find((x) => x.object.userData.edge)?.object.userData.edge || null;
    const p = k && edgePoint(e), { l, r, b, t } = edgeInfo.rect;
    if (p && p.u > l + (r - l) / 4 && p.u < r - (r - l) / 4 && p.y > b + (t - b) / 4 && p.y < t - (t - b) / 4) return null; // 가운데는 손잡이가 아니라 몸통 (멀리서 봐 손잡이가 커져도 끌어 옮기기)
    return k;
  };
  const edgePoint = (e) => { // 벽 줄을 지나는 세로 면 위 (벽 시작에서 mm)
    const f = edgeInfo, { n } = edgeAxes(f);
    setNdc(e);
    edgePlane.setFromNormalAndCoplanarPoint(new THREE.Vector3(n[0], 0, n[1]), new THREE.Vector3(f.start[0], 0, f.start[1]));
    const v = ray.ray.intersectPlane(edgePlane, new THREE.Vector3());
    return v && alongWallMm(f, [v.x, v.y, v.z]);
  };
  const startEdge = (e, k) => {
    const p = edgePoint(e);
    if (!p) return;
    const across = k === "l" || k === "r";
    edgeDrag = { k, grab: (across ? p.u : p.y) - edgeInfo.rect[k], moved: false };
    ctl.enabled = false;
    renderer.domElement.setPointerCapture?.(e.pointerId);
    renderer.domElement.style.cursor = across ? "ew-resize" : "ns-resize";
    knobRimMat.color.setHex(RING_ON_HEX);
  };
  const moveEdge = (e) => {
    const g = edgeDrag, p = edgePoint(e);
    if (!p) return;
    const rect = handlers.edgeDrag?.(edgeInfo.key, g.k, (g.k === "l" || g.k === "r" ? p.u : p.y) - g.grab, e.shiftKey);
    if (!rect) return;
    g.moved = true;
    edgeInfo = { ...edgeInfo, rect };
    placeEdge();
    const box = el.getBoundingClientRect();
    ringChip.textContent = `${Math.round(rect.r - rect.l).toLocaleString("ko-KR")} × ${Math.round(rect.t - rect.b).toLocaleString("ko-KR")} mm`;
    ringChip.style.left = `${e.clientX - box.left + 16}px`;
    ringChip.style.top = `${e.clientY - box.top - 34}px`;
    ringChip.hidden = false;
  };
  const endEdge = () => {
    const g = edgeDrag;
    edgeDrag = null;
    ctl.enabled = true;
    ringChip.hidden = true;
    renderer.domElement.style.cursor = "";
    knobRimMat.color.setHex(RING_HEX);
    if (g.moved) handlers.onEdgeDrop?.(edgeInfo.key, g.k);
  };
  let wallPick = false; // 벽 철거: 벽을 눌러 고르는 중
  let aimWalls = false, aimHoverAt = 0; // 하우니 포인터: 물건과 함께 벽도 고른다 (setAimWalls)
  let wallHoverMode = false, wallChainMode = false, hovered = []; // 커서가 올라간 벽을 옅게. wallChainMode: 맞춤가구처럼 이어진 벽면 전체를 한 번에 고른다
  let chainCache = null;
  const wallChainInfo = () => {
    const meshes = [];
    model?.traverse((o) => { if (o.isMesh && o.userData?.kind === "wall" && o.visible) meshes.push(o); });
    const runs = [...new Map(last.list.filter((p) => p.cab?.run && p.wall_id).map((p) => [p.cab.run.id,
      { wall_id: p.wall_id, ...(p.cab.run.wall_ids ? { wall_ids: p.cab.run.wall_ids } : {}) }])).values()];
    const key = meshes.map((o) => [o.uuid, ...o.position.toArray(), ...o.scale.toArray(), ...o.quaternion.toArray()].join(",")).join(";") + JSON.stringify(runs);
    if (chainCache?.model === model && chainCache.key === key) return chainCache;
    const data = meshes.map((o) => {
      o.updateWorldMatrix(true, false);
      const a = o.localToWorld(new THREE.Vector3(-.5, 0, 0)), b = o.localToWorld(new THREE.Vector3(.5, 0, 0));
      const size = o.getWorldScale(new THREE.Vector3());
      return { wall_id: o.name, start: [a.x, a.z], end: [b.x, b.z], thickness_m: size.z, scanned: { height_m: size.y } };
    });
    const chains = selectableWallChains(data, runs), byId = new Map();
    for (const chain of chains) for (const id of chain.wall_ids) byId.set(id, chain);
    chainCache = { model, key, meshes, data, byId };
    return chainCache;
  };
  // 벽 물들이기: 원래 재질을 두고 복제본에 빛을 넣는다. k = 0이면 원래대로.
  // 철거는 붉게, 맞춤가구 벽 고르기는 경고로 보이지 않게 '놓을 수 있어요'와 같은 초록빛으로
  const wallGlow = (o, k, hex = "#A50034") => {
    if (k && !o.userData.pickMat) {
      o.userData.pickMat = o.material;
      o.material = [].concat(o.material).map((m) => { const c = m.clone(); c.emissive?.set(hex); c.emissiveIntensity = k; return c; });
      if (o.material.length === 1) o.material = o.material[0];
    }
    if (!k && o.userData.pickMat) { [].concat(o.material).forEach((m) => m.dispose()); o.material = o.userData.pickMat; delete o.userData.pickMat; }
  };
  const hoverWall = (o, xz = null) => {
    const info = o && wallChainMode ? wallChainInfo() : null;
    const ids = info ? faceOf(o.name, xz).wall_ids : [];
    const pieces = () => { const out = []; model?.traverse((m) => { if (m.isMesh && m.userData?.kind === "wall" && m.visible && m.name === o.name) out.push(m); }); return out; }; // 문·창 둘레로 나뉜 조각까지
    const next = info ? info.meshes.filter((m) => ids.includes(m.name)) : o && wallHoverMode ? pieces() : o ? [o] : [];
    if (hovered.length === next.length && hovered.every((m, i) => m === next[i])) return;
    hovered.forEach((m) => wallGlow(m, 0));
    hovered = next;
    const soft = wallHoverMode || aimWalls;
    hovered.forEach((m) => wallGlow(m, soft ? 0.26 : 0.22, soft ? "#4f8a5b" : undefined));
  };
  let look = null, lookFrom = null; // 마우스가 풀려 있을 때(Esc 뒤, 터치) 끌어서 둘러보기. lookFrom = 누른 자리
  const cancelBox = () => { if (!boxDrag) return; boxDrag = null; ctl.enabled = true; handlers.onBoxCancel?.(); };
  const onDown = (e) => {
    if(catalogDrag?.pointerId!=null && e.pointerId!=null && e.pointerId!==catalogDrag.pointerId)return;
    stopEdgePan();
    if (boxDrag && e.pointerId !== boxDrag.id) { cancelBox(); return; } // 두 손가락이면 고르기를 그만두고 화면을 돌린다
    if (walk) {
      e.stopPropagation(); // 둘러보기에서는 고르기·집어 들기·배치 없음
      stopGlide();
      if (plc.isLocked) { if (e.button === 0) tapWalk(); return; } // 고정 중에는 마우스를 움직이기만 하면 돈다. 누르면 십자가 가리킨 문·가전을 열고 닫는다
      walkHud.hidden = true;
      // 누른 채 끄는 동안 마우스가 가는 쪽으로 천천히 돈다. 끌지 않고 떼면 마우스를 고정한다 (onUp)
      look = lookFrom = { x: e.clientX, y: e.clientY };
      renderer.domElement.setPointerCapture?.(e.pointerId);
      renderer.domElement.style.cursor = "grabbing";
      return;
    }
    if (e.button !== undefined && e.button !== 0) return;
    if (held) { down = { x: e.clientX, y: e.clientY, hit: null, p: null, held: true }; return; }
    const edge = edgeAt(e);
    if (edge) { e.preventDefault(); startEdge(e, edge); return; }
    const axisHit = insideAxisAt(e);
    if (axisHit) { e.preventDefault(); startInside(e, axisHit); if (insideDrag) return; }
    const end = stretchAt(e);
    if (end) { e.preventDefault(); startStretch(e, end); return; }
    if (ringAt(e)) { e.preventDefault(); startRing(e); return; }
    const hit = pick(e);
    // Shift+끌기: 물건이 아닌 곳(바닥·벽·빈 곳)부터 끌면 사각형으로 고른다. 물건 위는 원래대로(고른 것은 잡아 옮기고, 누르면 넣고 빼기)
    if (handlers.boxMode?.(e) && hit?.type !== "placement" && hit?.type !== "object" && !held) {
      e.preventDefault();
      ctl.enabled = false;
      boxDrag = { id: e.pointerId, x: e.clientX, y: e.clientY };
      renderer.domElement.setPointerCapture?.(e.pointerId);
      handlers.onBoxStart?.(e);
      return;
    }
    down = { x: e.clientX, y: e.clientY, hit, p: floorPoint(e) };
    const mk = homeEdit.active() && markAt(e);
    if (mk && handlers.markDrag?.(mk)) { // 영역·설비 고치기: 손잡이를 누른 채 끌면 바닥을 따라온다 (놓으면 저장, 안 끌고 떼면 누르기)
      e.preventDefault();
      ctl.enabled = false;
      markDrag = { id: mk, moved: false };
      down.hit = { type: "mark", id: mk };
      renderer.domElement.setPointerCapture?.(e.pointerId);
      return;
    }
    if(hit?.type==='preview' && catalogPreview){
      const base=catalogPreview.base_m || 0,at=planePoint(e,base);
      if(at){
        e.preventDefault();ctl.enabled=false;
        catalogDrag={original:structuredClone(catalogPreview),grab:grabOffset(catalogPreview.pose.center_xz,at),moved:false,pointerId:e.pointerId};
        renderer.domElement.setPointerCapture?.(e.pointerId);
      }
      return;
    }
    if (e.ctrlKey || e.metaKey || e.shiftKey) return; // Ctrl(⌘)·Shift+클릭은 고르기에 더하기·빼기만 (잡거나 끌지 않는다)
    const opSeg = hit?.type === "opening" && handlers.openingDrag?.(hit.id);
    if (opSeg) { // 고른 창·문을 누른 채 끌면 벽을 따라 미끄러진다 (놓으면 저장)
      const t0 = alongWall(e, opSeg);
      if (t0 != null) {
        e.preventDefault();
        ctl.enabled = false;
        opDrag = { id: hit.id, seg: opSeg, t0, moved: false };
        renderer.domElement.setPointerCapture?.(e.pointerId);
        return;
      }
    }
    if (hit?.type === "wall" && handlers.wallDrag?.(hit.id)) { // 확장: 고른 벽을 누른 채 끌면 그 벽이 따라온다 (놓으면 저장)
      e.preventDefault();
      ctl.enabled = false;
      wallDrag = { id: hit.id, moved: false };
      renderer.domElement.setPointerCapture?.(e.pointerId);
      return;
    }
    const lp = hit?.type === "light" && handlers.lightDrag?.(hit.id);
    if (lp) {
      // 천장에 단 조명은 천장 높이 평면을 따라온다 (위에 올린 물건과 같은 surfmove 계산). 누른 자리 그대로 잡는다
      e.preventDefault();
      ctl.enabled = false;
      lightDrag = { id: hit.id, plane: lp.plane_m, xz: lp.center_xz, grab: grabOffset(lp.center_xz, planePoint(e, lp.plane_m)), moved: false };
      renderer.domElement.setPointerCapture?.(e.pointerId);
      return;
    }
    if ((hit?.type === "placement" || hit?.type === "object" || hit?.type === "router") && handlers.canGrab?.(hit)) {
      // 고른 물건 위에서 누르고 끌면 잡혀서 따라온다 (잡아도 되는지는 canGrab이 정한다). 놓으면 그 자리에 내려놓는다
      e.preventDefault(); // 끄는 동안 화면 글자가 파랗게 잡히지 않게
      ctl.enabled = false;
      grabbing = { hit, p: down.p };
      renderer.domElement.setPointerCapture?.(e.pointerId);
    } else if (hit?.type === "placement" && handlers.canDrag?.(hit.id)) {
      // 제품 위에서 누르면 카메라 회전을 멈추고 끌기
      ctl.enabled = false;
      const g = products.children.find((c) => c.userData.placementId === hit.id);
      if (g) g.userData.dirty = true;
      dragging = { id: hit.id, start: down.p, orig: g ? [g.position.x, g.position.z] : down.p, group: g, moved: false, surface: g?.userData.surface };
      renderer.domElement.setPointerCapture?.(e.pointerId);
    }
  };
  const onMove = (e) => {
    if (!rememberEdgePointer(e)) return;
    if(catalogDrag && catalogPreview){
      if(catalogDrag.pointerId!=null && e.pointerId!==catalogDrag.pointerId)return;
      if(!catalogDrag.moved && Math.hypot(e.clientX-down.x,e.clientY-down.y)>CLICK_PX){catalogDrag.moved=true;api.edgeDrag(true,e);}
      if(catalogDrag.moved){
        // 올려 두는 가전: 커서가 가리키는 장·탁자 윗면으로 올라가고, 벗어나면 바닥으로 (화면 높이 = 확정 때 보낼 받침·높이)
        const tt=catalogPreview.tabletop,up=tt?surfaceHit(e,"product",null):null;
        const base=catalogPreview.base_m || 0,p=up?[up.x,up.z]:tt?floorPoint(e,0.01):planePoint(e,base);
        if(p){
          const wanted=tt?p:[p[0]+catalogDrag.grab[0],p[1]+catalogDrag.grab[1]];
          const sn=e.altKey||tt?null:handlers.previewSnap?.(wanted,catalogPreview.pose.yaw_rad); // 벽에 붙는 자리는 방향도 준다 (등이 벽)
          const target=sn?.xz || wanted,yaw=sn?.yaw ?? catalogPreview.pose.yaw_rad;
          const host=tt?hostAt(productTops(null),target):null,y=tt?host?.top ?? 0:base;
          const at=handlers.previewBlock?.(catalogPreview.pose.center_xz,target,yaw,y) || target;
          handlers.onPreviewMove?.({center_xz:at,yaw_rad:yaw,base_m:y,...(tt?{surface:host?{kind:'countertop',id:host.id}:null}:{})},wanted);
        }
      }
      return;
    }
    if (boxDrag) { if (e.pointerId === boxDrag.id) handlers.onBoxMove?.(e, boxDrag); return; }
    if (walk) {
      if (look) {
        const perPx = lookRadPerPx(cam.fov, renderer.domElement.clientHeight); // 끈 만큼만 돈다
        walk.lookPend[0] -= (e.clientX - look.x) * perPx; // 마우스가 가는 쪽을 본다 (돌리는 것은 walkTick이 매끄럽게)
        walk.lookPend[1] -= (e.clientY - look.y) * perPx;
        look = { x: e.clientX, y: e.clientY };
      }
      return;
    }
    if (wallHoverMode && model && !e.buttons) {
      setNdc(e);
      // 누를 때(pick)와 같이 문·창 구멍도 그 벽으로 본다: 새시처럼 거의 창인 벽도 가리키면 그 벽 (안 그러면 미리 보기와 누른 결과가 다르다)
      const w = wallUnderRay(model, ray.ray, handlers.openingWall, null, wallSeen()), name = w?.name, xz = w ? wallSide(w) : null;
      hoverWall(w, xz);
      handlers.onWallHover?.(name ? (wallChainMode ? faceOf(name, xz).wall_id : name) : null);
    }
    if (edgeDrag) { moveEdge(e); return; }
    if (insideDrag) { moveInside(e); return; }
    if (stretchDrag) { moveStretch(e); return; }
    if (ringDrag) { moveRing(e); return; }
    if (lightDrag) {
      if (!lightDrag.moved && Math.hypot(e.clientX - down.x, e.clientY - down.y) > CLICK_PX) lightDrag.moved = true;
      const q = lightDrag.moved && (planePoint(e, lightDrag.plane) || floorPoint(e, 0.01)); // 천장보다 아래에서 올려다보면 평면이 없다: 바닥으로
      if (q) { lightDrag.xz = [q[0] + lightDrag.grab[0], q[1] + lightDrag.grab[1]]; lightingLayer.moveTo(lightDrag.id, lightDrag.xz); }
      return;
    }
    if (grabbing && !held && Math.hypot(e.clientX - down.x, e.clientY - down.y) > GRAB_PX) {
      const g = grabbing;
      grabbing = null;
      handlers.onGrab?.(g.hit, g.p);
      if (held) {
        held.byDrag = true;
        startEdgePan(e);
        // 누른 자리 그대로 잡는다. 바닥 물건도 바닥이 아니라 누른 점 높이의 평면을 따라간다
        // (바닥 평면을 따라가면 냉장고 위쪽을 잡았을 때 원근 때문에 잡은 점이 커서에서 점점 멀어졌다)
        if (!held.surface && g.hit.y > 0.01) held.plane = g.hit.y;
        if (held.surface === "wall") { setNdc({ clientX: down.x, clientY: down.y }); held.hangGrab = handlers.hangGrab?.(held, ray.ray.origin.toArray(), ray.ray.direction.toArray()) || null; }
        else if (held.surface || held.plane) held.grab = grabOffset(held.xz, planePoint({ clientX: down.x, clientY: down.y }, held.plane));
      } else ctl.enabled = true;
    }
    if (held && !held.dropping && rotKey && held.surface !== "wall" && !held.group) { // E를 누른 채 마우스를 좌우로: 잡은 물건이 돈다 (Shift는 45°씩)
      const spin = (held.spin ?? held.yaw) + e.movementX * SPIN_RAD_PER_PX;
      const yaw = e.shiftKey ? Math.round(spin / SNAP_RAD) * SNAP_RAD : spin;
      if (handlers.canPose?.({ ...held, yaw }) === false) return;
      held.spin = spin; held.yaw = yaw;
      held.turned = true;
      held.freeYaw = undefined;
      handlers.onHoldMove?.(held, held.xz);
      return;
    }
    if (held) held.spin = undefined;
    if (held && !held.dropping && held.surface === "wall") {
      // 벽걸이: 가리키는 벽 자리로. 위아래로 움직이면 높이가 바뀐다
      const p = floorPoint(e, 0.01);
      const m = handlers.hang?.(held, ray.ray.origin.toArray(), ray.ray.direction.toArray(), p, !!e.altKey);
      setRowLine(m?.line || null);
      if (m) { held.yaw = m.yaw; held.y = m.base; held.xz = blockHeld(m.xz); handlers.onHoldMove?.(held, held.xz); }
      return;
    }
    if (held && !held.dropping) {
      // 들고 있으면 커서를 그대로 따라온다 (1 cm). 칸 단위로 뚝뚝 끊기면 손에 안 붙는다. 맞추는 건 벽·가전 붙기가 한다
      // 올려 두는 물건은 커서가 가리키는 가구 윗면을 따라간다 (식탁 위를 가리키면 식탁 위로)
      // 바닥에서 들고 책상 윗면을 가리키면 그 윗면으로 올라탄다 (전에는 바닥 평면만 따라가서 책상 뒤 바닥으로 갔다)
      const up = held.surface && held.surface !== "wall" ? surfaceHit(e, held.surface, held.id) : null;
      if (up && Math.abs(up.y - held.plane) > 0.01) { held.plane = up.y; held.grab = [0, 0]; }
      else if (!up && held.surface === "product" && held.plane > 0.01) { held.plane = 0; held.grab = [0, 0]; } // 윗면을 벗어나면 바닥을 따라간다
      const q = (held.surface || held.plane) && planePoint(e, held.plane) || floorPoint(e, 0.01);
      if (q) {
        held.xz = [q[0] + held.grab[0], q[1] + held.grab[1]];
        const want = held.xz; // 포인터가 정한 자리 (붙기 전). 벽 넘어가기는 이 자리로 잰다
        // 벽·가전 옆에 가까이 가면 착 붙는다 (Alt를 누르고 있으면 붙지 않는다)
        // 벽에 붙으면서 돌아간 방향은 벽에서 떼면 원래대로 돌아온다 (지나가다 붙었다고 방향이 바뀐 채 남지 않게)
        // 그룹은 방향을 바꾸지 않고 통째로만 붙는다 (구성원 간격·방향 그대로 평행 이동)
        const sn = !held.surface && !e.altKey && handlers.snap?.(held, held.xz, held.freeYaw ?? held.yaw);
        setCarve(sn?.carve || null);
        if (sn) { held.freeYaw ??= held.yaw; held.xz = sn.xz; held.yaw = sn.yaw; }
        else if (held.freeYaw !== undefined) { held.yaw = held.freeYaw; held.freeYaw = undefined; }
        held.xz = blockHeld(held.xz, want); // 다른 가구·벽을 지나가지 않게: 처음 닿는 자리에서 멈추고 맞닿은 면을 따라 미끄러진다
        handlers.onHoldMove?.(held, held.xz);
      }
      return;
    }
    if (opDrag) {
      if (!opDrag.moved && Math.hypot(e.clientX - down.x, e.clientY - down.y) > CLICK_PX) opDrag.moved = true;
      const t = opDrag.moved && alongWall(e, opDrag.seg);
      if (opDrag.moved) handlers.onOpeningDrag?.(opDrag.id, t == null || t === false ? null : t - opDrag.t0, { fine: e.shiftKey, ...opHop(e) });
      return;
    }
    if (markDrag) {
      if (!markDrag.moved && Math.hypot(e.clientX - down.x, e.clientY - down.y) > CLICK_PX) markDrag.moved = true;
      const p = markDrag.moved && floorPoint(e, 0.001);
      if (p) handlers.onMarkDrag?.(markDrag.id, p, { free: e.altKey });
      return;
    }
    if (wallDrag) {
      if (!wallDrag.moved && Math.hypot(e.clientX - down.x, e.clientY - down.y) > CLICK_PX) wallDrag.moved = true;
      const p = wallDrag.moved && floorPoint(e, 0.001);
      if (p) handlers.onWallDrag?.(wallDrag.id, p, { free: e.altKey });
      return;
    }
    const p = floorPoint(e, dragging ? 0.01 : 0.05);
    if (!p) return;
    if (dragging && dragging.start) {
      const c = dragging.surface ? surfacePoint(e, dragging.surface, dragging.id) || p
        : [dragging.orig[0] + p[0] - dragging.start[0], dragging.orig[1] + p[1] - dragging.start[1]];
      if (!dragging.moved && Math.hypot(e.clientX - down.x, e.clientY - down.y) > CLICK_PX) { dragging.moved = true; startEdgePan(e); }
      if (dragging.moved) {
        const sn = !dragging.surface && !e.altKey && handlers.snap?.({ kind: "placement", id: dragging.id, valid: dragging.valid || dragging.orig }, c, undefined);
        const at0 = sn ? sn.xz : c;
        const at = handlers.block ? handlers.block({ kind: "placement", id: dragging.id, surface: dragging.surface, edgePanning: !!e.edgePanning }, dragging.valid || dragging.orig, at0, sn ? sn.yaw : undefined, c) : at0;
        dragging.valid = at;
        setCarve(sn?.carve || null);
        dragging.yaw = sn ? sn.yaw : undefined;
        if (sn && dragging.group) dragging.group.rotation.y = rotY("placement", sn.yaw);
        dragging.group?.position.set(at[0], topY(dragging.surface, at, dragging.id) ?? 0, at[1]);
        handlers.onDragMove?.(dragging.id, at, dragging.yaw);
      }
      return;
    }
    if (!down) renderer.domElement.style.cursor = Math.abs(stretchAt(e)) === 2 ? "ns-resize" : stretchAt(e) ? "ew-resize" : ringAt(e) ? "grab" : "";
    handlers.onHover?.(pointFor(e) || p, e);
    if (handlers.wantHoverHit?.()) handlers.onHoverHit?.(hoverHit(e));
  };
  const onUp = (e) => {
    if(catalogDrag?.pointerId!=null && e.pointerId!=null && e.pointerId!==catalogDrag.pointerId)return;
    stopEdgePan();
    if(catalogDrag){catalogDrag=null;down=null;ctl.enabled=true;return;}
    if (boxDrag) {
      if (e.pointerId !== boxDrag.id) return;
      const b = boxDrag; boxDrag = null; ctl.enabled = true;
      handlers.onBoxEnd?.(e, b);
      return;
    }
    if (walk) {
      const up = { x: e.clientX, y: e.clientY }, tap = !!look && isClick(lookFrom, up);
      const click = !!look && clickLocks(lookFrom, up, e.pointerType);
      look = lookFrom = null;
      renderer.domElement.style.cursor = "grab";
      if (tap && tapWalk(e.clientX, e.clientY)) return; // 문·가전을 눌렀으면 그것만 열고 닫는다
      if (click) { renderer.domElement.releasePointerCapture?.(e.pointerId); lockPointer(); }
      return;
    }
    if (edgeDrag) { down = null; endEdge(); return; }
    if (insideDrag) { down = null; endInside(); return; }
    if (stretchDrag) { down = null; endStretch(); return; }
    if (ringDrag) { down = null; endRing(); return; }
    if (opDrag) {
      const g = opDrag;
      opDrag = null;
      ctl.enabled = true;
      if (g.moved) { down = null; const t = alongWall(e, g.seg); handlers.onOpeningDrop?.(g.id, t == null ? null : t - g.t0, { fine: e.shiftKey, ...opHop(e) }); return; }
    }
    if (markDrag) {
      const g = markDrag;
      markDrag = null;
      ctl.enabled = true;
      if (g.moved) { down = null; handlers.onMarkDrop?.(g.id, floorPoint(e, 0.001), { free: e.altKey }); return; }
    }
    if (wallDrag) {
      const g = wallDrag;
      wallDrag = null;
      ctl.enabled = true;
      if (g.moved) { down = null; handlers.onWallDrop?.(g.id, floorPoint(e, 0.001), { free: e.altKey }); return; }
    }
    if (lightDrag) {
      const g = lightDrag;
      lightDrag = null;
      if (g.moved) { down = null; ctl.enabled = true; handlers.onLightDrop?.(g.id, g.xz); return; } // 놓은 자리는 미리보기로 검사한 뒤 적용한다
    }
    const d = down;
    down = null;
    ctl.enabled = true;
    grabbing = null;
    if (held?.byDrag) { handlers.onHoldClick?.(held); return; } // 끌던 물건은 놓는 자리에 내려놓는다
    if (dragging) {
      const g = dragging;
      dragging = null;
      if (g.moved) { handlers.onDragEnd?.(g.id, [g.group?.position.x ?? 0, g.group?.position.z ?? 0], g.surface === "product" ? g.group?.position.y : undefined, g.yaw); return; }
    }
    if (!d || Math.hypot(e.clientX - d.x, e.clientY - d.y) > CLICK_PX) return; // 카메라를 돌린 것
    if (d.held) { handlers.onHoldClick?.(held); return; }
    handlers.onClick?.({ hit: d.hit, point: pointFor(e), event: e });
  };
  const dom = renderer.domElement;
  dom.style.touchAction = "none";
  el.addEventListener("pointerdown", onDown, { capture: true }); // OrbitControls보다 먼저
  dom.addEventListener("pointermove", onMove);
  dom.addEventListener("pointermove", aimHover);
  dom.addEventListener("pointerup", onUp);
  dom.addEventListener('pointercancel',cancelPreviewDrag);
  dom.addEventListener('lostpointercapture',cancelPreviewDrag);
  const stopEdgePointer = (e) => { if (edgePointer?.pointerId == null || e.pointerId === edgePointer.pointerId) stopEdgePan(); };
  const stopEdgeKey = (e) => { if (e.key === 'Escape') stopEdgePan(); };
  addEventListener("pointerup", stopEdgePointer, true);
  addEventListener("pointercancel", stopEdgePointer, true);
  addEventListener("blur", stopEdgePan);
  dom.addEventListener("lostpointercapture", stopEdgePointer);
  document.addEventListener("keydown", stopEdgeKey, true);
  dom.addEventListener("pointerleave", () => handlers.onLeave?.());
  dom.addEventListener("pointercancel", cancelBox);
  // 휴대폰: 빈 곳을 길게 누르면 사각형 고르기 (그 전에 끌면 그대로 화면 돌리기). onDown이 아무것도 잡지 않은 누르기에만
  const armLongBox = (e) => {
    longBox?.cancel(); longBox = null; // 두 번째 손가락이 오면 그만 (집기·확대)
    if (e.pointerType !== "touch" || e.button !== 0 || walk || held || boxDrag || grabbing || dragging || opDrag || wallDrag || lightDrag || markDrag || catalogDrag) return;
    if (!down || down.held || down.x !== e.clientX || down.y !== e.clientY || ["placement", "object"].includes(down.hit?.type) || !handlers.boxMode?.({ longPress: true })) return;
    longBox = longPress(e, (from) => {
      longBox = null;
      if (!handlers.boxMode?.(from) || boxDrag) return;
      ctl.enabled = false;
      boxDrag = { id: from.pointerId, x: from.clientX, y: from.clientY };
      navigator.vibrate?.(12);
      handlers.onBoxStart?.(from);
    });
  };
  const endLongBox = () => { longBox?.cancel(); longBox = null; };
  el.addEventListener("pointerdown", armLongBox);
  dom.addEventListener("pointermove", (e) => longBox?.move(e));
  dom.addEventListener("pointerup", endLongBox);
  dom.addEventListener("pointercancel", endLongBox);
  // 잡고 있는 동안 휠을 굴리면 15°씩 돈다 (화면 확대는 잠시 쉰다)
  el.addEventListener("wheel", (e) => {
    if (!held || held.dropping) return;
    e.preventDefault(); e.stopPropagation();
    api.rotateHeld((e.deltaY > 0 ? 1 : -1) * WHEEL_RAD);
  }, { capture: true, passive: false });
  dom.addEventListener("mousedown", (e) => { if (e.button === 1) e.preventDefault(); }); // 휠 누름: 브라우저 자동 스크롤 대신 화면 이동
  dom.addEventListener("dragover", (e) => { e.preventDefault(); const p = floorPoint(e); if (p) handlers.onHover?.(p); });
  dom.addEventListener("drop", (e) => {
    e.preventDefault();
    const sku = e.dataTransfer.getData("text/sku");
    const p = (handlers.slots?.(sku) && cabPoint(e)) || floorPoint(e);
    if (sku && p) handlers.onDropSku?.(sku, p);
  });

  // ---------- 동선을 걷는 사람 ----------
  const angleTo = (a, b) => Math.atan2(Math.sin(b - a), Math.cos(b - a));
  function stepWalkers(dt) {
    if (walkersPaused) return;
    for (const w of walkers) {
      w.t += dt;
      const { leg, s, moving, v, dir = 1 } = w.clock(w.t);
      if (leg !== w.leg) { w.leg = leg; w.path = w.paths[leg]; w.len = w.lens[leg]; w.onLeg?.(leg); }
      const p = poseAt(w.path, s);
      w.node.position.set(p.xz[0], 0, p.xz[1]);
      // 몸은 발밑이 아니라 조금 앞(0.35 m)을 보고 0.3초쯤에 걸쳐 돈다 (모퉁이에서 휙 돌지 않게)
      // 끝에서 쉬는 동안에는 돌아갈 쪽으로 천천히 돌아선다
      const ahead = poseAt(w.path, Math.max(0, Math.min(w.len, s + dir * LOOK_AHEAD_M)));
      const far = Math.hypot(ahead.xz[0] - p.xz[0], ahead.xz[1] - p.xz[1]) > 0.05;
      const want = far ? Math.atan2(ahead.xz[0] - p.xz[0], ahead.xz[1] - p.xz[1]) : w.heading;
      const turn = angleTo(w.heading, want) * Math.min(1, dt / TURN_S), cap = MAX_TURN_RAD_S * dt;
      w.heading += Math.max(-cap, Math.min(cap, turn));
      if (moving) w.walk.timeScale = Math.max(v, 0.25) * w.stepRate; // 가속·감속할 때 걸음도 같이
      w.node.rotation.y = w.heading;
      if (moving !== w.moving) {
        w.moving = moving;
        const [from, to] = moving ? [w.idle, w.walk] : [w.walk, w.idle];
        to.reset().play();
        from.crossFadeTo(to, 0.25, false);
      }
      w.mixer.update(dt);
    }
  }
  const clearWalkers = () => {
    for (const w of walkers) w.mixer.stopAllAction();
    walkersG.clear();
    walkers = [];
  };

  const loader = new GLTFLoader();
  let sceneLoadGeneration = 0;
  let finishSet = {};
  const wallLookKey = (p) => { const l = p.sku === WALL_SKU && builtWallLook(finishSet, p); return l ? `${l.finish.id}|${l.tone}` : ""; }; // 세운 벽 벽지가 바뀌면 다시 만든다
  const api = {
    setBottomInset(px) { const v = Math.max(0, Math.round(px || 0)); if (v === insetB) return; insetB = v; applyInset(); },
    load(url) {
      const generation = ++sceneLoadGeneration;
      loader.load(url + (url.includes("?") ? "&" : "?") + "v=" + Date.now(), (g) => {
        if (!alive || generation !== sceneLoadGeneration) { clear(g.scene); return; }
        restoreObjectOffsets();
        if (model) scene.remove(model);
        if (held?.kind === "object") { held = null; if (grid) grid.visible = false; } // 들고 있던 가구는 새 방으로 바뀜
        model = g.scene;
        walls = [];
        model.traverse((o) => {
          if (o.isMesh) o.material = o.material.clone();
          const kind = o.userData?.kind ?? o.parent?.userData?.kind;
          if (o.isMesh) {
            o.receiveShadow = true;
            o.castShadow = kind === "object";
            o.material.envMapIntensity = 0.25; // 방은 반사를 약하게: 해 그림자가 보이게
          }
          if (o.isMesh && (kind === "wall" || kind === "door" || kind === "window" || kind === "beam")) walls.push(o);
          if (kind === "product" || kind === "ceiling" || kind?.startsWith("reference_")) o.visible = false; // 상태 기반 미리보기와 이중 표시하지 않는다
        });
        shell = null;
        openWalls(last.list, true); // 창 자리 벽을 뚫고 그림자용 벽을 만든다 (dressRoom이 창 두께를 바꾸기 전에)
        const mine = model;
        openingDoors.attach(model);
        walls.push(...dressRoom(model, finishSet, () => alive && model === mine, (made) => {
          walls = walls.filter((w) => !w.userData.gone);
          walls.push(...made);
          syncRoomVisibility(mine); openingDoors.attach(mine); invalidateOcclusion();
          if (flagLast[0]) { flagged = null; api.flagWall(...flagLast); } // 벽을 다시 입혔으면 강조도 다시
        }));
        furnish(model, () => {
          if (!alive || model !== mine) return false;
          // furnish는 이 확인 직후 동기적으로 메시를 붙인다. 같은 작업의 마이크로태스크에서 다음 그림 전에 숨김 상태를 적용한다.
          // 가구 모델은 원본 상자의 위치에서 만든 뒤 임시 이동을 다시 입힌다.
          restoreObjectOffsets();
          queueMicrotask(() => { if (alive && model === mine) { syncRoomVisibility(mine); syncObjectOffsets(); openingDoors.attach(mine); invalidateOcclusion(); } });
          return true;
        }, (id) => objectCats[id], (id) => objectColors[id], (id) => objectPartColors[id], (id) => objectLooks[id], (id) => closets[id]);
        syncRoomVisibility(model);
        scene.add(model);
        syncObjectOffsets();
        shaders.prepare(renderer, model, cam, scene).then(() => alive && invalidateOcclusion()); // 처음 그릴 때 셰이더 만들기로 화면이 멈추지 않게 (방만: 제품은 다시 그리며 지워진다)
        new THREE.Box3().setFromObject(model).getCenter(center);
        if (!framed) { frame(keepCam); framed = true; }
        applySun();
        invalidateOcclusion();
        if (flagLast[0]) { flagged = null; api.flagWall(...flagLast); }
        announceScene(url, true, () => assetsLoading || shaders.busy); // 만드는 중 화면이 3D가 다 그려지길 기다린다
      }, undefined, () => { if (!alive || generation !== sceneLoadGeneration) return; announceScene(url, false); toast("3D 파일을 불러오지 못했습니다", true); });
    },
    /** 미리보기에서만 스캔 가구의 위치와 방향을 바꾼다. 실제 장면을 받으면 원래 자세를 복원한다. */
    setObjectOffsets(offsets) {
      const key = JSON.stringify(offsets);
      if (key === objectOffsetsKey) return;
      objectOffsetsKey = key;
      objectOffsets = offsets;
      syncObjectOffsets();
      invalidateOcclusion();
    },
    /** 서버 GLB를 기다리지 않고 치운 스캔 가구·벽을 숨긴다. 새 GLB와 늦게 온 가구에도 같은 상태를 적용한다. */
    setSceneVisibility(state = {}) {
      doorSpots = openingDoors.setVisibility(state);
      const next = { objects: new Set(state.hidden_objects || []), walls: new Set(state.hidden_walls || []), openings: new Set(state.hidden_openings || []) };
      const key = JSON.stringify(Object.values(next).map((ids) => [...ids].sort()));
      if (key === sceneVisibilityKey) return false;
      const wallsChanged = JSON.stringify([...next.walls].sort()) !== JSON.stringify([...sceneVisibility.walls].sort());
      sceneVisibility = next; sceneVisibilityKey = key;
      const changed = syncRoomVisibility();
      if (wallsChanged && model) openWalls(last.list, true);
      if (changed || wallsChanged) invalidateOcclusion();
      return changed;
    },
    /** 놓은 제품을 다시 그린다. 끌고 있는 중이면 건너뛴다. */
    setDoors(entries = []) {
      doorSpots = openingDoors.set(entries);
      openWalls(last.list);
      invalidateOcclusion();
    },
    async prepareDoor(url, key) {
      await openingDoors.prepare(url);
      if (key) { openingDoors.retry(key); await openingDoors.awaitReady(key); }
      return true;
    },
    openingDoorInfo: key => openingDoors.info(key),
    openingDoorKeys: () => openingDoors.keys(),
    setPlacements(list, selectedId) {
      last = { ...last, list, selectedId };
      roomEnvDirty = true;
      const sig = `${list.length}:${templates.size}`; // 새 물건이나 새 모델이 왔을 때만 미리 그려 둔다
      if (sig !== warmSig) { warmSig = sig; warmNeeded = true; }
      openWalls(list);
      if (dragging || (held?.kind === "placement" && !held.dropping)) return;
      if (!last.ghost) setCarve(null); // 놓았거나 그만뒀으면 미리 보던 칸은 지운다
      // 바뀐 것만 다시 만든다. 놓을 때마다 전부 새로 만들면 가구가 많을수록 버벅인다
      const keep = new Map();
      let moved = false;
      for (const c of products.children) if (c.userData.key && !c.userData.dirty) keep.set(c.userData.key, c);
      const next = [];
      for (const p of list) {
        if (!p.size_m) continue;
        const selected = p.placement_id === selectedId;
        // 자리·방향은 열쇠에 넣지 않는다: 옮기거나 돌리기만 했으면 새로 만들지 않고 그 자리로 옮긴다 (방향키·R이 바로 보이게)
        const key = JSON.stringify([p.placement_id, p.sku, p.size_m, p.verdict, p.hex, p.part_colors, p.top_hex, selected, templates.has(modelKey(p)), p.cab || 0, p.placement_id === insideId,
          p.slot ? [p.slot, templates.has(`decor:${p.slot.look}`)] : 0, builtWallHoles(p, list), builtGrow(p, list), wallLookKey(p)]);
        const old = keep.get(key);
        if (old) { keep.delete(key); next.push(old); if (placeBox(old, p)) moved = true; continue; }
        const g = productBox(p, { selected });
        g.userData.key = key;
        next.push(g);
      }
      const stay = new Set(next);
      const gone = products.children.filter((c) => !stay.has(c));
      const changed = gone.length || next.some((g) => g.parent !== products);
      if (gone.length) { const tmpG = new THREE.Group(); gone.forEach((c) => tmpG.add(c)); clear(tmpG); }
      next.forEach((g) => { if (g.parent !== products) products.add(g); });
      if (changed || moved) invalidateOcclusion();
      if (insideId && changed) drawInsideCell();
    },
    /** 맞춤장 하나를 문·서랍 앞판 없이 보여 주고 고른 칸(box, 장 좌표 mm)을 표시한다. id가 null이면 원래대로.
     *  axes(cabinnerpanel.js innerAxes)와 onAxis(축, mm, 놓았나)가 있으면 칸에 X·Y·Z 축 손잡이를 달아 끌어서 고친다 (지예 12-22) */
    setCabInside(id, box = null, axes = null, onAxis = null) {
      insideOnAxis = id ? onAxis : null;
      if (id === insideId && JSON.stringify(box) === JSON.stringify(insideBox) && JSON.stringify(axes) === JSON.stringify(insideAxes)) return;
      const swap = id !== insideId;
      insideId = id; insideBox = box; insideAxes = id ? axes : null;
      if (swap && last?.list) this.setPlacements(last.list, last.selectedId);
      drawInsideCell();
    },
    /** 빌트인 설계안(kitchen_assembly)의 연속 상판·걸레받이를 그린다. 장마다 따로 있던 상판·걸레받이는 cabinet.js가 숨긴다.
     *  마감 색은 그 구간 첫 장의 상판·몸통 마감을 따른다. asm이 없으면 지운다. */
    setAssembly(asm, list = []) {
      diningHintLayer.set(asm?.dining_reservation || null);
      kitchenCeilingSurface = ceilingSurface(asm,list);
      refreshCeilings();
      const runs = asm?.runs || [];
      const byId = new Map(list.map((p) => [p.placement_id, p]));
      const items = [];
      for (const r of runs) {
        const f = r.finishes || {};
        const sourceCab = (s0, s1) => {
          const c = (r.cabinets || []).find((q) => q.tier === "base" && q.s0 >= s0 - 0.5 && q.s0 < s1 - 0.5 && byId.get(q.placement_id)?.cab);
          return byId.get(c?.placement_id)?.cab || {};
        };
        // 싱크볼·인덕션 타공 자리는 상판을 비운다 (구멍 없는 상판이 싱크볼을 덮던 것)
        const under = (r.cabinets || []).map((q) => byId.get(q.placement_id)).filter((p) => p?.cab);
        for (const ct of f.countertops || []) if (ct.box) {
          const cab = sourceCab(ct.s0, ct.s1);
          items.push({ kind: "counter", box: ct.box, finish: cab.finish || {}, tint: cab.finish_tints?.top, holes: counterHoles(ct.box, under) });
        }
        for (const pl of f.plinths || []) if (pl.box) items.push({ kind: "filler", box: pl.box, finish: sourceCab(pl.s0, pl.s1).finish || {} });
      }
      const sig = JSON.stringify({items,reference:asm?.reference_design});
      if (sig === asmSig) return;
      asmSig = sig;
      clear(asmG);
      for (const it of items) {
        const [w, h, d] = it.box.size_m;
        const cab = { kind: it.kind, outer_mm: { w: w * 1000, h: h * 1000, d: d * 1000 }, parts: it.holes?.length ? { holes: it.holes } : {},
          finish: it.kind === "counter" ? { top: it.finish.top } : { body: it.finish.accent || it.finish.body },
          ...(it.tint ? { finish_tints: { top: it.tint } } : {}) }; // 걸레받이: 포인트 마감(accent) 우선
        const m = buildCabinet(cab);
        const g = new THREE.Group();
        g.add(m);
        g.position.set(it.box.center_xz[0], it.box.base_m || 0, it.box.center_xz[1]);
        g.rotation.y = -((it.box.yaw_rad ?? Math.PI / 2) - Math.PI / 2);
        g.userData = { asmFinish: it.kind };
        asmG.add(g);
      }
      asmG.add(buildReferenceInterior(asm?.reference_design));
      invalidateOcclusion();
    },
    /** 고른 제품이 차지하는 공간(본체 + 문 여는 공간 + 이격)을 바닥에 점선으로. null이면 지운다. pts: 평면 좌표 [[x, y], …] */
    setNeed(pts, baseY = 0) {
      clear(need);
      need.position.y = baseY; // 가구 위에 올려 둔 것은 그 윗면에 그린다
      if (!pts?.length) return;
      const v = pts.map(([x, y]) => new THREE.Vector3(x, 0.012, y));
      const ln = new THREE.LineLoop(new THREE.BufferGeometry().setFromPoints(v),
        new THREE.LineDashedMaterial({ color: SELECT_HEX, dashSize: 0.12, gapSize: 0.08, depthTest: false, transparent: true }));
      ln.computeLineDistances();
      ln.renderOrder = 18;
      const shape = new THREE.Shape(pts.map(([x, y]) => new THREE.Vector2(x, -y)));
      const fill = new THREE.Mesh(new THREE.ShapeGeometry(shape),
        new THREE.MeshBasicMaterial({ color: SELECT_HEX, transparent: true, opacity: 0.08, depthWrite: false }));
      fill.rotation.x = -Math.PI / 2;
      fill.position.y = 0.004;
      need.add(fill, ln);
    },
    /** 문 열림 3D 근사 검사 표시. items [{corners: 꼭짓점 8개, hit: 걸림}]. 빈 배열이면 지운다 */
    setDoorWarn(items = []) {
      clear(doorWarnG);
      for (const it of items) doorWarnG.add(leafMesh(it.corners, it.hit ? 0xb3261e : 0x5b6370, it.hit ? 0.42 : 0.1));
    },
    /** 후드 후보 미리 보기: [{id, center_xz, yaw_rad, size_m, base_m}]. 옅은 상자 + 점선 테두리 + '후드 후보 · 미확정' 이름표.
     *  놓은 후드처럼 보이지 않게 모델은 쓰지 않는다. 빈 목록이면 지운다 */
    setHoodCandidates(list) {
      for (const c of [...hoodCandG.children]) { hoodCandG.remove(c); c.traverse((o) => { o.geometry?.dispose(); if (!o.isSprite) o.material?.dispose(); }); }
      for (const c of list || []) {
        const [w, h, d] = c.size_m, g = new THREE.Group();
        const box = new THREE.BoxGeometry(w, h, d);
        const fill = new THREE.Mesh(box, new THREE.MeshBasicMaterial({ color: 0x5b6370, transparent: true, opacity: 0.1, depthWrite: false }));
        const edge = new THREE.LineSegments(new THREE.EdgesGeometry(box), new THREE.LineDashedMaterial({ color: 0x3a4047, dashSize: 0.05, gapSize: 0.035 }));
        edge.computeLineDistances();
        fill.position.y = edge.position.y = h / 2;
        const tag = textSprite("후드 후보 · 미확정", { h: 0.11, bg: "rgba(28,32,36,.86)", fg: "#fff" });
        tag.position.set(0, -0.09, d / 2 + 0.02);
        g.add(fill, edge, tag);
        g.position.set(c.center_xz[0], c.base_m || 0, c.center_xz[1]);
        g.rotation.y = -((c.yaw_rad ?? Math.PI / 2) - Math.PI / 2);
        g.userData.hoodCandidate = c.id;
        hoodCandG.add(g);
      }
    },
    /** 보유 가전·설비 핀 표시. owned: [{center_xz, yaw_rad, size_m, label, keep}], pins: [{xz, height_m, kind, status, label}] */
    setHomeMarks(marks = {}, force = false) {
      const { owned = [], pins = [] } = marks;
      const key = JSON.stringify(marks);
      if (!force && key === homeKey) return; // 3D 영역·설비 창은 끄는 동안 자주 부른다: 같은 것이면 다시 짓지 않는다
      homeKey = key;
      lastHome = marks;
      for (const c of [...homeG.children]) {
        homeG.remove(c);
        c.traverse((o) => { if (o.userData.shared) return; o.geometry?.dispose(); if (!o.isSprite) o.material?.dispose(); });
      }
      for (const o of owned) {
        const [w, h, d] = o.size_m, g = new THREE.Group();
        // 모델을 알면 그 LG 모델로 (같은 판정 상자 크기), 모르면 회색 상자. 이름표는 늘 '보유 …'
        const tmpl = o.sku && templates.get(o.sku);
        if (tmpl?.isObject3D) {
          const m = tmpl.clone(true);
          m.traverse((q) => { if (q.isMesh) { q.userData.shared = true; q.castShadow = true; q.receiveShadow = true; } });
          g.add(m);
        } else {
          if (o.sku && !tmpl) loadModel(o.sku).then((ok) => { if (ok && alive && lastHome === marks) api.setHomeMarks(marks, true); }).catch(() => {});
          const box = new THREE.BoxGeometry(w, h, d);
          const fill = new THREE.Mesh(box, new THREE.MeshStandardMaterial({ color: 0xb9b4ac, roughness: 0.8, transparent: true, opacity: o.keep ? 0.85 : 0.45 }));
          const edge = new THREE.LineSegments(new THREE.EdgesGeometry(box), new THREE.LineBasicMaterial({ color: 0x6b655d }));
          fill.position.y = edge.position.y = h / 2;
          g.add(fill, edge);
        }
        const tag = textSprite(o.label, { h: 0.1, bg: "rgba(59,54,51,.88)", fg: "#fff" });
        tag.position.set(0, h + 0.12, 0);
        g.add(tag);
        g.position.set(o.center_xz[0], 0, o.center_xz[1]);
        g.rotation.y = -((o.yaw_rad ?? Math.PI / 2) - Math.PI / 2);
        g.userData.owned = o.id;
        homeG.add(g);
      }
      const COL = { power: 0xc28a00, water: 0x2f6fb3, drain: 0x4d5b66 };
      for (const p of pins) {
        const y = p.height_m ?? 0.3, g = new THREE.Group();
        const ball = new THREE.Mesh(new THREE.SphereGeometry(0.045, 16, 12),
          new THREE.MeshBasicMaterial({ color: COL[p.kind] || 0x666666, transparent: p.status !== "existing", opacity: p.status === "existing" ? 1 : 0.55 }));
        ball.position.y = y;
        const stem = new THREE.Mesh(new THREE.CylinderGeometry(0.006, 0.006, y, 6), new THREE.MeshBasicMaterial({ color: 0x6b655d }));
        stem.position.y = y / 2;
        const tag = textSprite(p.label, { h: 0.085, bg: p.status === "candidate" ? "rgba(255,255,255,.92)" : "rgba(59,54,51,.88)", fg: p.status === "candidate" ? "#3b3633" : "#fff" });
        tag.position.y = y + 0.11;
        // 가전·가구 뒤에 가려도 핀이 보이게: 흐린 공을 깊이 무시하고 한 번 더 그리고, 이름표는 늘 맨 위
        const ghost = new THREE.Mesh(ball.geometry, new THREE.MeshBasicMaterial({ color: COL[p.kind] || 0x666666, transparent: true, opacity: 0.45, depthTest: false, depthWrite: false }));
        ghost.position.y = y;
        ghost.renderOrder = 7;
        ghost.raycast = () => {};
        tag.material.depthTest = false;
        tag.renderOrder = 8;
        g.add(ball, ghost, stem, tag);
        g.position.set(p.xz[0], 0, p.xz[1]);
        g.userData.pin = p.pin_id;
        homeG.add(g);
      }
    },
    /** 3D에서 영역·설비 고치기: 영역 테두리·꼭짓점·그리는 점·핀 손잡이 (homeedit3d.js). null이면 지운다 */
    setHomeEdit(state) { if (homeEdit.set(state)) wakeAt = performance.now() + 200; },
    homeMarks: () => homeG.children.map((g) => g.userData.owned || g.userData.pin),
    /** 지금 그려 둔 후드 후보의 인덕션 id들 (점검용) */
    hoodCandidates: () => hoodCandG.children.map((g) => g.userData.hoodCandidate),
    /** 미리 보기 상자 (pose-check 결과). null이면 지운다. */
    previewOrigin() {
      const full=renderer.domElement.getBoundingClientRect(),viewport=handlers.editorViewport?.(full) || {},targets=previewFloorTargets();
      return visibleFloorOrigin(cam,full,targets.floors,targets.walls,viewport.exclusions || [],viewport.rect || viewport.usableRect || full);
    },
    previewFloorAt(event) {
      const full=renderer.domElement.getBoundingClientRect(),viewport=handlers.editorViewport?.(full) || {},targets=previewFloorTargets(),r=viewport.rect || full;
      if(event.clientX<r.left || event.clientX>r.left+r.width || event.clientY<r.top || event.clientY>r.top+r.height)return null;
      return visibleFloorOrigin(cam,full,targets.floors,targets.walls,viewport.exclusions || [],{left:event.clientX-.25,top:event.clientY-.25,width:.5,height:.5});
    },
    setPlacementPreview(res) {
      catalogPreview=res?structuredClone(res):null;
      if(!res){catalogDrag=null;stopEdgePan();ctl.enabled=true;}
      api.setGhost(res ? {...res,catalog_preview:true}:null);
      if(res)ghost.visible=true;
    },
    cancelPlacementDrag() {
      cancelPreviewDrag();
    },
    placementPreviewInfo() {
      const g=ghost.children[0];return catalogPreview?{sku:catalogPreview.sku,pose:catalogPreview.pose,base_m:catalogPreview.base_m,
        visible:ghost.visible,children:ghost.children.length,dragging:!!catalogDrag?.moved,position:g?.position.toArray(),yaw:g?.rotation.y,floorLift:g?.userData.floorPreviewLift,bodyBottomY:g?g.position.y-floorPreviewLift(g):null}:null;
    },
    previewSurfaceAt(event,kind) {
      if(kind==='wall'){
        const id=api.wallAt(event);if(!id)return null;setNdc(event);
        return {wall_id:id,ray:{origin:ray.ray.origin.toArray(),direction:ray.ray.direction.toArray()}};
      }
      if(kind==='opening'){
        const hit=pick(event);return hit?.type==='opening'?{surface:{kind:'opening',id:hit.id}}:null;
      }
      if(kind!=='countertop')return null;
      setNdc(event);
      const roots=products.children.filter(g=>{
        const p=last.list.find(p=>p.placement_id===g.userData.placementId);
        return p && (['decor:basecab','decor:island','decor:islandtable'].includes(p.sku) || (p.cab && p.size_m?.[1]<=1.2));
      });
      model?.traverse(o=>{if(o.isMesh && o.visible && o.userData.kind==='object' && !o.userData.shared && ['storage','table'].includes(o.userData.category || objectCats[o.name]))roots.push(o);});
      const hit=ray.intersectObjects(roots,true).find(h=>h.object.isMesh && h.face && h.point.y<=1.3 && tmp.copy(h.face.normal).transformDirection(h.object.matrixWorld).y>.7);
      if(!hit)return null;
      let root=hit.object;while(root.parent && !root.userData.placementId && root.userData.kind!=='object')root=root.parent;
      const id=root.userData.placementId || root.name;if(!id)return null;
      return {center_xz:[hit.point.x,hit.point.z],base_m:hit.point.y,surface:{kind:'countertop',id}};
    },
    setRowLine,
    /** 맞은 높이 줄이 떠 있으면 그 높이 (점검용) */
    rowLineY: () => (rowLine.visible ? rowLine.position.y : null),
    setGhost(res) {
      last = { ...last, ghost: res };
      if (!res?.size_m) { clear(ghost); setCarve(null); return; }
      setCarve(res.carve || null);
      // 카메라 바로 앞(화면 아래 끝)에 오면 반투명 상자가 화면을 하얗게 덮는다 → 그때는 그리지 않는다
      const [gx, gz] = res.pose.center_xz;
      const reach = Math.hypot(res.size_m[0], res.size_m[2]) / 2 + GHOST_NEAR_M;
      // 고정한 카탈로그 미리보기는 늦게 GLB를 받아 다시 그릴 때도 유지한다.
      ghost.visible = res.catalog_preview === true || walk || Math.hypot(cam.position.x - gx, cam.position.z - gz) >= reach;
      // 마우스를 따라갈 때는 같은 모양이면 자리·방향만 옮긴다 (매번 새로 만들면 버벅인다)
      const key = JSON.stringify([res.sku,res.size_m,res.verdict,res.hex,templates.has(modelKey(res)),res.floor_preview===true,res.drop_m,res.env_m,res.cab]);
      const cur = ghost.children[0];
      // 올려 두는 가전은 서버 답을 기다리지 않고 지금 가리키는 윗면 높이로 바로 올린다
      const gy = res.surface ? topY(res.surface, [gx, gz], null) : res.base_m || 0;
      if (cur && cur.userData.ghostKey === key) {
        cur.position.set(gx, gy+(cur.userData.floorPreviewLift || 0), gz);
        cur.rotation.y = -((res.pose.yaw_rad ?? Math.PI / 2) - Math.PI / 2);
        return;
      }
      clear(ghost);
      const built=productBox({center_xz:res.pose.center_xz,yaw_rad:res.pose.yaw_rad,size_m:res.size_m,verdict:res.verdict,hex:res.hex,sku:res.sku,base_m:gy,drop_m:res.drop_m,env_m:res.env_m,cab:res.cab},{preview:true});
      built.userData.floorPreviewLift=res.floor_preview===true?floorPreviewLift(built):0;
      if(res.floor_preview===true){
        const lift=built.userData.floorPreviewLift;
        built.position.y=gy+lift;
        for(const mark of built.children){
          if(mark.userData.verdictPlate)mark.position.y-=lift;
          else if(mark.isLineSegments)mark.position.y+=(res.drop_m || 0)-lift;
        }
      }
      ghost.add(built);
      ghost.children[0].userData.ghostKey = key;
    },
    /** 끄는 동안 판정 색만 바꾼다 */
    setDragVerdict(id, verdict) {
      const g = products.children.find((c) => c.userData.placementId === id);
      if (!g) return;
      g.userData.dirty = true; // 색을 바꿨으니 다음 그리기에서 새로 만든다
      const hex = VERDICT_HEX[verdict] ?? VERDICT_HEX.unknown;
      g.children.forEach((c) => {
        if ((c.isLineSegments && !c.userData.dim) || c.userData.verdictPlate) c.material.color.setHex(hex);
        if (c.userData.verdictPlate) c.visible = true; // 옮기는 동안에는 들어가는지 바닥 색으로 보여 준다
      });
    },
    /** 공유기 자리 {center_xz, yaw_rad}. null이면 숨긴다. 들고 있는 동안에는 자리를 덮지 않는다 */
    setRouter(rt) {
      routerPose = rt ? { xz: [...rt.center_xz], yaw: rt.yaw_rad ?? 0, y: rt.height_m ?? 0 } : null;
      if (!rt) { if (held?.kind === "router") api.cancelHold(); routerG.visible = false; return; }
      loadAsset(ROUTER_URL).then((g) => {
        if (!g || !alive) return;
        if (!routerG.children.length) {
          const m = g.scene.clone(true);
          m.traverse((o) => { if (o.isMesh) { o.castShadow = true; o.receiveShadow = true; } });
          routerG.add(m);
        }
        if (!routerPose || held?.kind === "router") return;
        routerG.position.set(routerPose.xz[0], routerPose.y, routerPose.xz[1]);
        routerG.rotation.set(0, -routerPose.yaw, 0);
        routerG.visible = true;
      });
    },
    /** 공유기 놓기: 마우스를 따라다니는 공유기. null이면 원래 자리로 (없으면 숨김) */
    routerFollow(xz) {
      loadAsset(ROUTER_URL).then((g) => {
        if (!g || !alive) return;
        if (!routerG.children.length) {
          const m = g.scene.clone(true);
          m.traverse((o) => { if (o.isMesh) { o.castShadow = true; o.receiveShadow = true; } });
          routerG.add(m);
        }
        if (xz) {
          routerG.position.set(xz[0], surfaceY(xz), xz[1]);
          routerG.visible = true;
        } else if (routerPose) {
          routerG.position.set(routerPose.xz[0], routerPose.y, routerPose.xz[1]);
        } else routerG.visible = false;
      });
    },
    /** 동선 경로들([[x,y],...] 목록)을 사람 한 명이 차례로 걷는다 (가전 앞까지 갔다가 출발 자리로).
     *  onLeg(i): 사람이 i번째 길을 걷기 시작할 때 (지금 걷는 길만 바닥에 그리려고). 빈 목록이면 지운다 */
    setWalkers(paths, onLeg) {
      const keep = (paths || []).map((p, i) => [p, i]).filter(([p]) => p?.length >= 2 && pathLength(p) > 0.3);
      const key = JSON.stringify(keep);
      if (key === walkersKey) { if (walkers[0]) walkers[0].onLeg = onLeg && ((k) => onLeg(keep[k][1])); return; }
      walkersKey = key;
      clearWalkers();
      if (!keep.length) return;
      loadAsset(PERSON_URL).then((g) => {
        if (!g || !alive || walkersKey !== key) return;
        const walkClip = g.animations.find((a) => a.name === "walk"), idleClip = g.animations.find((a) => a.name === "idle");
        const node = cloneSkinned(g.scene);
        node.traverse((o) => { if (o.isMesh) { o.castShadow = true; o.frustumCulled = false; } });
        const mixer = new THREE.AnimationMixer(node);
        const walk = mixer.clipAction(walkClip), idle = mixer.clipAction(idleClip);
        let stride = STRIDE_M;
        g.scene.traverse((o) => { if (o.userData?.stride_m > 0.5) stride = o.userData.stride_m; });
        const stepRate = walkClip.duration / stride; // 1 m 갈 때 도는 동작 길이: 발이 미끄러지지 않게 빠르기에 맞춘다
        walk.timeScale = WALK_SPEED * stepRate;
        idle.play();
        walkersG.add(node);
        const paths = keep.map(([p]) => smoothPath(p)), lens = paths.map(pathLength); // 격자 계단을 펴고 모퉁이는 둥글게
        walkers.push({ node, mixer, walk, idle, paths, lens, path: paths[0], len: lens[0], leg: -1, moving: false,
          heading: poseAt(paths[0], 0.3).heading, stepRate, onLeg: onLeg && ((k) => onLeg(keep[k][1])),
          clock: tourClock(lens, { speed: WALK_SPEED, pause: 1.6, ease: WALK_EASE_S }), t: 0 });
      });
    },
    /** 동선 출발 자리 고르기: 마우스를 따라오는 사람. null이면 숨긴다 */
    personFollow(xz) {
      if (!xz) { starter.visible = false; return; }
      starter.position.set(xz[0], 0, xz[1]);
      starter.visible = true;
      if (starterAsked) return;
      starterAsked = true;
      loadAsset(PERSON_URL).then((g) => {
        if (!g || !alive) return;
        const node = cloneSkinned(g.scene);
        node.traverse((o) => { if (o.isMesh) { o.castShadow = true; o.frustumCulled = false; } });
        const idle = g.animations.find((a) => a.name === "idle");
        if (idle) { starterMixer = new THREE.AnimationMixer(node); starterMixer.clipAction(idle).play(); }
        starter.add(node);
      });
    },
    starterInfo() { return { visible: starter.visible, loaded: starter.children.length > 1, pos: [+starter.position.x.toFixed(3), +starter.position.z.toFixed(3)] }; },
    /** 걷는 사람 멈추기/다시 걷기 (화면 캡처용) */
    pauseWalkers(on = true) { walkersPaused = !!on; },
    /** 걷는 사람 (E2E 확인용) */
    walkersInfo() { return walkers.map((w) => ({ pos: [+w.node.position.x.toFixed(3), +w.node.position.z.toFixed(3)], moving: w.moving, leg: w.leg, legs: w.paths.length })); },
    routerInfo() { return { visible: routerG.visible && routerG.children.length > 0, pos: [+routerG.position.x.toFixed(3), +routerG.position.z.toFixed(3)], y: +routerG.position.y.toFixed(3), yaw: +(-routerG.rotation.y).toFixed(3) }; },
    /** 평면 오버레이(SVG, 단위 m)를 바닥 텍스처로 깐다. svg가 비면 끈다. */
    /** 와이파이 히트맵 (wifi/heat3d.js setHeat). f가 null이면 끈다 */
    setWifiHeat(f, values, opts) { if (!f) wifiLayer.clear(); else wifiLayer.setHeat(f, values, opts); },
    setWifiProbe(p) { wifiLayer.setProbe(p); },
    setWifiPins(list) { wifiLayer.setPins(list); },
    setOverlay(inner, box) {
      const turn = ++overlayTurn; // 그림은 늦게 뜬다: 그 사이 지우거나 새로 그렸으면 늦게 온 것은 버린다 (끈 동선이 다시 뜨던 문제)
      if (!inner || !box) { overlay.visible = false; return; }
      const [x0, y0, w, h] = box;
      const px = 1024, k = px / Math.max(w, h);
      const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="${Math.round(w * k)}" height="${Math.round(h * k)}" viewBox="${x0} ${y0} ${w} ${h}"><style>${OVERLAY_CSS}</style>${inner}</svg>`;
      const img = new Image();
      img.onload = () => {
        if (turn !== overlayTurn) return;
        const cv = document.createElement("canvas");
        cv.width = img.width; cv.height = img.height;
        cv.getContext("2d").drawImage(img, 0, 0);
        overlay.material.map?.dispose();
        overlay.material.map = new THREE.CanvasTexture(cv);
        overlay.material.map.colorSpace = THREE.SRGBColorSpace;
        overlay.material.needsUpdate = true;
        overlay.scale.set(w, h, 1);
        overlay.position.set(x0 + w / 2, 0.004, y0 + h / 2);
        overlay.visible = true;
      };
      img.src = "data:image/svg+xml;charset=utf-8," + encodeURIComponent(svg);
    },
    /** 바닥 점 [x, z]의 화면 좌표 (E2E 확인용) */
    /** 지금 보이는 판정 색 바닥 판 수 (점검용) */
    /** 끄는 동안 미리 보이는 칸 조각 수 (점검용) */
    carved: () => ({ pieces: carveG.children.length, hidden: carveHid.length }),
    /** 점검용: 놓은 가구 모델의 부품 이름들 (파티션 살 개수 등) */
    /** 점검용: 그 배치의 문·서랍 노드 자세(제품 기준)와 세계 좌표, 본체 자리. 없으면 null */
    doorNode(id, part) {
      let g = null;
      products.traverse((o) => { if (!g && o.userData.rigId === id) g = o; });
      const n = g?.getObjectByName(part);
      if (!n) return null;
      n.updateWorldMatrix(true, false);
      const w = new THREE.Vector3().setFromMatrixPosition(n.matrixWorld);
      return { rot: [n.rotation.x, n.rotation.y, n.rotation.z], pos: n.position.toArray(), world: w.toArray(), body: { pos: g.position.toArray(), yaw: g.rotation.y } };
    },
    partNames: (id) => { const out = []; products.traverse((o) => { if (o.isMesh && o.name && o.userData.placementId === id) out.push(o.name); }); return out; },
    /** 방문 문짝마다 경첩 자리(walk.js doorLeaves와 같은 값)와 3D 경첩 축이 실제로 놓인 자리 (평면 좌표). 확인용 */
    roomDoors() {
      return (model?.userData.doors || []).map((d) => {
        const at = new THREE.Vector3().setFromMatrixPosition(d.pivot.matrixWorld);
        return { hinge: d.hinge, pivot: [at.x, at.z], open: d.open, ...(d.slide ? { slide: d.slide } : {}) };
      });
    },
    shownPlates() { let n = 0; products.traverse((o) => { if (o.userData.verdictPlate && o.visible) n += 1; }); return n; },
    /** 문이 열리는 모델인지, 지금 열려 있는지, 조작할 부위(문·서랍)와 열린 정도. 아니면 null */
    /** 추가 부품(개발용 데모) 보기: {volumes: 검사 공간, open: 움직임 0~1}. 추가 부품이 붙은 장만 바뀐다 */
    setAddonView(view = {}) {
      addonView = { volumes: !!view.volumes, open: +view.open || 0 };
      products.traverse((o) => { if (o.userData.cab && o.userData.cabCfg) setAddonView(o, addonView); });
      wakeAt = performance.now() + 500;
    },
    rigSweepStateKey() { return actualRigSweepStateKey(rigs, openingDoors.group, [products, model]); },
    /** 실제 리그 복제본의 개폐 간섭 후보. 현재 화면·목표 상태와 공식 설치 판정은 바꾸지 않는다. */
    inspectRigSweep(id, options = {}) {
      const r = rigs.get(id);
      if (!r?.spec || !r?.template?.isObject3D)
        return { status: "needs_verification", approximate: true, physical_unverified: true, path_verified: false,
          physical_installation: "needs_verification", reason: "rig_not_ready", parts: [], candidate_count: 0 };
      const obstacles = options.obstacles || [];
      if (!options.obstacles) {
        // 숨긴 장·바닥·테두리·검사 볼륨은 빼고, 투명 유리를 포함한 실제 부재는 남긴다.
        const add = (mesh, ref) => {
          if (!mesh.isMesh || isSceneNodeHidden(mesh) || mesh.userData.verdictPlate || mesh.userData.doorWarn
              || mesh.userData.reserved || mesh.userData.role === "gap" || mesh.userData.print_only
              || mesh.userData.gone || mesh.userData.replaced || mesh.userData.fitted) return;
          mesh.updateWorldMatrix(true, false);
          mesh.geometry.computeBoundingBox();
          if (mesh.geometry.boundingBox?.isEmpty() === false)
            obstacles.push({ id: ref, mesh: mesh.name, box: mesh.geometry.boundingBox.clone().applyMatrix4(mesh.matrixWorld) });
        };
        model?.updateWorldMatrix(true, true);
        model?.traverse(mesh => {
          const kind = mesh.userData?.kind;
          if (kind === "wall" && mesh.isMesh && !isSceneNodeHidden(mesh)) {
            // 전체 벽 상자는 문·창을 다시 막으므로 실제로 남아 있는 벽 조각을 사용한다.
            const L = mesh.scale.x, H = mesh.scale.y;
            for (const [i, [x0, x1, y0, y1]] of wallPieces(L, H, mesh.userData.holes || []).entries()) {
              if (!(L > 0 && H > 0)) continue;
              const box = new THREE.Box3(new THREE.Vector3(x0 / L, y0 / H, -.5), new THREE.Vector3(x1 / L, y1 / H, .5));
              obstacles.push({ id: mesh.name, mesh: `wall-piece-${i}`, box: box.applyMatrix4(mesh.matrixWorld) });
            }
          } else if (["object", "door", "window", "beam"].includes(kind)) {
            const openingId = mesh.userData.openingId || mesh.name;
            if (!model.userData.replacedOpenings?.has(openingId)) add(mesh, mesh.name);
          }
        });
        openingDoors.group.updateWorldMatrix(true, true);
        openingDoors.group.traverse(mesh => {
          const openingId = openingDoors.openingOf(mesh);
          if (!openingId || sceneVisibility.openings.has(openingId)) return;
          for (let node = mesh; node; node = node.parent) if (node.visible === false) return;
          add(mesh, openingId);
        });
        for (const group of products.children) if (group.userData.placementId !== id && group.userData.sku !== "decor:rug")
          group.traverse(mesh => add(mesh, group.userData.placementId));
      }
      r.root.updateWorldMatrix(true, true);
      return inspectClonedRigSweep({ ...options, template: r.template, spec: r.spec, makeController: r.make,
        parts: r.d.parts, worldMatrix: r.root.matrixWorld.clone(), obstacles });
    },
    doorsOf(id) {
      const r = rigs.get(id);
      return r ? { open: r.d.anyOpen(), knock: typeof r.c.setKnockOn === "function", parts: r.d.parts, state: r.d.state() } : null;
    },
    setCeilingLights(lights,catalog){
      const generation = ++lightSetGeneration;
      const pending = lightingLayer.set(lights,catalog);
      updateLightOcclusion(lights); // 삭제와 이미 받은 모델의 길이 변경은 같은 작업에서 바로 반영한다.
      return Promise.resolve(pending).then(() => { if (alive && generation === lightSetGeneration) updateLightOcclusion(lights); });
    },
    selectCeilingLight(id){lightingLayer.select(id);},
    /** 든 조명 미리보기를 가리킨 자리로 옮겨 보인다 (저장 안 함) */
    moveCeilingLight(id,xz){lightingLayer.moveTo(id,xz);},
    lightInfo(id){return lightingLayer.info(id);},
    /** 이중 커튼 (scene_state.curtains, /api/curtains/models). 이미 있는 커튼은 저장값 쪽으로 천천히 움직인다 */
    setCurtains(curtains, models) { return Promise.resolve(curtainLayer.set(curtains, models)).then(() => { warmNeeded = true; }); },
    setCurtainOpen(id, v) { curtainLayer.setOpen(id, v); },
    selectCurtain(id) { curtainLayer.select(id); },
    curtainInfo(id) { return curtainLayer.info(id); },
    curtainNode(id, name) { return curtainLayer.node(id, name); },
    /** 커튼 달 창 고르기: 스캔 창과 직접 넣은 창(decor:window)에 옅은 상자를 씌운다. 끄면 지운다 */
    setWindowPick(on) {
      windowPickG.children.forEach((c) => c.geometry.dispose());
      windowPickG.clear();
      dom.style.cursor = on ? "crosshair" : "";
      wakeAt = performance.now() + 1000;
      if (!on) return;
      const up = new THREE.Vector3(0, 1, 0);
      const mark = (o) => {
        const rot = o.rotation.y, at = o.getWorldPosition(new THREE.Vector3());
        o.rotation.y = 0; o.updateMatrixWorld(true);
        const box = new THREE.Box3().setFromObject(o);
        o.rotation.y = rot; o.updateMatrixWorld(true);
        if (box.isEmpty()) return;
        const size = box.getSize(new THREE.Vector3()), off = box.getCenter(new THREE.Vector3()).sub(at).applyAxisAngle(up, rot);
        const m = new THREE.Mesh(new THREE.BoxGeometry(size.x + 0.03, size.y + 0.03, size.z + 0.03), windowPickMat);
        m.position.copy(at).add(off); m.rotation.y = rot; m.raycast = () => {}; m.renderOrder = 40;
        windowPickG.add(m);
      };
      model?.traverse((o) => { if (o.isMesh && o.visible && !o.userData.shared && o.userData?.kind === "window") mark(o); });
      for (const g of products.children) if (g.visible && g.userData.sku === "decor:window") mark(g);
    },
    lightGlow(){return lightingLayer.glow();},
    /** 문 모두 열기·닫기 (천천히). 각도는 모델마다 전달본 사양대로 (공식 각도 또는 임시 상한) */
    setDoorsOpen(id, open) {
      const r = rigs.get(id);
      if (!r) return false;
      keepRig(id, r);
      wakeAt = performance.now() + 1800; // 문이 움직이는 동안은 계속 그린다
      r.d.setAll(open);
      rigState.set(id, r.d.state());
      return true;
    },
    /** 문 하나·서랍 하나만 여닫기. value = 문은 각도(°), 서랍은 0~1. 서랍은 붙은 문을 먼저 연다. 이 배치(placement)만 움직인다 */
    setDoorPart(id, part, value) {
      const r = rigs.get(id);
      if (!r) return null;
      keepRig(id, r);
      wakeAt = performance.now() + 2500;
      const v = r.d.set(part, value);
      rigState.set(id, r.d.state());
      return v;
    },
    /** 노크온: 안쪽 조명이 켜지고 10초 뒤 꺼진다 */
    knockOn(id) { const c = rigs.get(id)?.c; wakeAt = performance.now() + 500; if (c?.setKnockOn) c.setKnockOn(true); return !!c?.setKnockOn; },
    /** 화면에서 누르면 그 벽이 골라지는 점 (E2E가 3D 클릭으로 벽을 고를 때, 벽 고르기와 같은 계산). 없으면 null */
    wallSpot(id) {
      const w = model?.getObjectByName(id);
      if (!w?.isMesh) return null;
      const seen = wallSeen(), bb = new THREE.Box3().setFromObject(w), r = dom.getBoundingClientRect(), v = new THREE.Vector3();
      for (const ty of [0.5, 0.3, 0.7]) for (const t of [0.5, 0.3, 0.7, 0.15, 0.85]) {
        v.set(bb.min.x + (bb.max.x - bb.min.x) * t, bb.min.y + (bb.max.y - bb.min.y) * ty, bb.min.z + (bb.max.z - bb.min.z) * t).project(cam);
        if (Math.abs(v.x) > 0.95 || Math.abs(v.y) > 0.95) continue;
        ray.setFromCamera(new THREE.Vector2(v.x, v.y), cam);
        if (wallUnderRay(model, ray.ray, handlers.openingWall, null, seen)?.name === id) return [r.left + ((v.x + 1) / 2) * r.width, r.top + ((1 - v.y) / 2) * r.height];
      }
      return null;
    },
    /** 3D 점의 화면 좌표. strict면 카메라 뒤·화면 가장자리 밖·벽에 가린 곳은 null (하우니 커서가 안 보이는 곳을 누르지 않게) */
    toScreen([x, z], y = 0, strict = false) {
      cam.updateMatrixWorld(); // 방금 옮긴 시점도 그리기 전에 바로 반영
      const p = new THREE.Vector3(x, y, z), v = p.clone().project(cam), r = dom.getBoundingClientRect();
      if (strict && (v.z > 1 || Math.abs(v.x) > 0.94 || Math.abs(v.y) > 0.94)) return null;
      if (strict && model) { const d = p.clone().sub(cam.position), len = d.length(); if (len > 1e-6 && wallBlocks(model, new THREE.Ray(cam.position.clone(), d.divideScalar(len)), len, wallSeen())) return null; }
      return [r.left + ((v.x + 1) / 2) * r.width, r.top + ((1 - v.y) / 2) * r.height];
    },
    /** 여러 점이 다 보이게: 가운데를 보고, 다 들어올 만큼 물러나거나 다가간다 (하우니가 꾸미는 자리 전체).
     *  dir [x, z]: 그 쪽에서 본다 (장 앞면들이 보는 방향). 높이 각은 지금 것을 35~55°로 */
    lookAtAll(xzs, dir = null) {
      const ps = (xzs || []).filter((p) => Number.isFinite(p?.[0]) && Number.isFinite(p?.[1]));
      if (walk || !ps.length) return;
      const cx = ps.reduce((s, p) => s + p[0], 0) / ps.length, cz = ps.reduce((s, p) => s + p[1], 0) / ps.length;
      const r = Math.max(1.3, ...ps.map((p) => Math.hypot(p[0] - cx, p[1] - cz))); // 1.3: 장 높이(2.3 m)도 들어오게
      const need = (r * 1.2) / (Math.tan(THREE.MathUtils.degToRad(cam.fov / 2)) * Math.min(1, cam.aspect));
      const target = new THREE.Vector3(cx, 0.9, cz), off = cam.position.clone().sub(ctl.target);
      if (dir && Number.isFinite(dir[0]) && Number.isFinite(dir[1]) && Math.hypot(dir[0], dir[1]) > 1e-6) {
        const el = THREE.MathUtils.clamp(Math.asin(off.y / Math.max(0.01, off.length())), THREE.MathUtils.degToRad(35), THREE.MathUtils.degToRad(55)), h = Math.hypot(dir[0], dir[1]); // 앞 벽 너머로 장 아랫단까지 보이게
        off.set((dir[0] / h) * Math.cos(el), Math.sin(el), (dir[1] / h) * Math.cos(el));
      }
      camGlide = { target, pos: target.clone().add(off.multiplyScalar(need / Math.max(0.01, off.length()))) };
    },
    /** 화면 (x, y)에 보이는 가구·놓은 제품 (벽 너머는 null). 하우니 커서가 누른 자리 점검용 */
    hitAt: (x, y) => hoverHit({ clientX: x, clientY: y }),
    /** lookAt으로 시점을 옮기는 중인지 (다 옮긴 뒤에 화면 좌표를 재야 맞는다) */
    gliding: () => !!camGlide,
    /** 여러 개 고른 가구·그룹 윤곽. boxes = [{xz, yaw, w, h, d, y0, group}] */
    setHomeOutline(box) { api.setOutlines(box ? [box] : [], spotG); },
    setOutlines(boxes, into = outlineG) {
      for (const c of [...into.children]) { into.remove(c); c.geometry.dispose(); }
      for (const b of boxes || []) {
        const pad = 0.015, g = new THREE.EdgesGeometry(new THREE.BoxGeometry(b.w + pad * 2, b.h + pad * 2, b.d + pad * 2));
        const ln = new THREE.LineSegments(g, outlineMats[b.tone] || (b.group ? outlineMats.group : outlineMats.pick));
        ln.position.set(b.xz[0], (b.y0 || 0) + b.h / 2, b.xz[1]);
        ln.rotation.y = rotY("placement", b.yaw);
        ln.renderOrder = 10;
        ln.userData.outlineOf = b.id;
        into.add(ln);
      }
    },
    /** 여러 개 돌리기 기준점 표시 (xz 또는 null) */
    setPivot(xz) {
      pivotG.visible = !!xz && !walk;
      if (xz) pivotG.position.set(xz[0], 0.02, xz[1]);
    },
    boxing: () => !!boxDrag,
    cancelBoxSelection: cancelBox,
    /** 화면에 비친 놓은 물건·스캔 가구: 물건마다 돌린 상자 8꼭짓점의 화면 좌표(clientX/Y)와 보이는지.
     *  한 제품의 문·손잡이·다리는 한 상자로 묶는다. 보이는지: 물건 안쪽 몇 점으로 카메라에서 광선을 쏴서
     *  처음 맞는 것이 그 물건인 점이 하나라도 있으면 보인다 (벽 뒤·다른 가구 밑에 완전히 가린 것은 빠진다). */
    screenItems() {
      const r = renderer.domElement.getBoundingClientRect();
      cam.updateMatrixWorld();
      const toPx = (v) => { const q = v.clone().project(cam); return [r.left + (q.x + 1) / 2 * r.width, r.top + (1 - q.y) / 2 * r.height, q.z]; };
      const shown = (o) => { for (let n = o; n; n = n.parent) if (!n.visible) return false; return !o.material || (Array.isArray(o.material) ? o.material.some(m => m.visible !== false) : o.material.visible !== false); };
      const ownerOf = (o) => { for (let n = o; n; n = n.parent) { if (n.userData?.placementId) return n.userData.placementId; if (n.userData?.objectId) return n.userData.objectId; if (n.userData?.kind === "object" && n.isMesh && !n.userData.shared) return n.name; } return null; };
      const occ = [];
      model?.traverse((o) => { if (o.isMesh && shown(o)) occ.push(o); });
      products.traverse((o) => { if (o.isMesh && shown(o)) occ.push(o); });
      openingDoors.group.traverse((o) => { if (o.isMesh && shown(o)) occ.push(o); });
      curtainLayer.group.traverse((o) => { if (o.isMesh && shown(o)) occ.push(o); });
      const rc = new THREE.Raycaster(), eye = cam.getWorldPosition(new THREE.Vector3());
      const seen = (id, pts) => pts.some((p) => {
        const dir = p.clone().sub(eye), dist = dir.length();
        rc.set(eye, dir.normalize()); rc.far = dist + 0.01;
        const h = rc.intersectObjects(occ, false)[0];
        return !h || h.distance >= dist - 0.02 || ownerOf(h.object) === id;
      });
      const out = [];
      const add = (kind, id, root, nodes) => {
        const inv = new THREE.Matrix4().copy(root.matrixWorld).invert(), box = new THREE.Box3(), tmp = new THREE.Box3();
        for (const n of nodes) n.traverse((o) => {
          if (!o.isMesh || !shown(o) || !o.geometry) return;
          if (!o.geometry.boundingBox) o.geometry.computeBoundingBox();
          tmp.copy(o.geometry.boundingBox).applyMatrix4(new THREE.Matrix4().multiplyMatrices(inv, o.matrixWorld));
          box.union(tmp);
        });
        if (box.isEmpty()) return;
        const { min: a, max: b } = box, c = box.getCenter(new THREE.Vector3());
        const corners = [];
        for (const x of [a.x, b.x]) for (const y of [a.y, b.y]) for (const z of [a.z, b.z]) corners.push(new THREE.Vector3(x, y, z).applyMatrix4(root.matrixWorld));
        const px = corners.map(toPx);
        if (px.some((q) => q[2] > 1 || q[2] < -1)) return; // 카메라 뒤
        const inner = [c, new THREE.Vector3(c.x, b.y - 0.01, c.z), ...[[0.7, 0.7], [-0.7, 0.7], [0.7, -0.7], [-0.7, -0.7]].map(([u, w]) =>
          new THREE.Vector3(c.x + (b.x - a.x) / 2 * u, b.y - 0.01, c.z + (b.z - a.z) / 2 * w))].map((v) => v.applyMatrix4(root.matrixWorld));
        out.push({ kind, id, pts: px.map((q) => [q[0], q[1]]), visible: seen(id, inner) });
      };
      for (const g of products.children) if (g.userData.placementId && shown(g)) add("placement", g.userData.placementId, g, [g]);
      const objs = new Map();
      model?.traverse((o) => {
        const id = o.userData.objectId || (o.isMesh && o.userData.kind === "object" && !o.userData.shared ? o.name : null);
        if (id && shown(o)) { if (!objs.has(id)) objs.set(id, []); objs.get(id).push(o); }
      });
      for (const [id, nodes] of objs) add("object", id, nodes[0], nodes);
      return out;
    },
    /** 집어 들기. item = {kind: "placement"|"object", id, xz, yaw}. grab = 누른 점과 물건 중심의 차이 */
    hold(item, grabPoint, members = []) {
      api.cancelHold();
      const nodes = heldNodes(item);
      if (!nodes.length) return false;
      // 그룹: 같이 드는 구성원 노드 (처음 간격 off). 형상을 합치지 않고 각자 따로 그린 그대로 옮긴다
      const more = members.flatMap((m) => heldNodes(m).map((n) => ({ node: n, baseY: n.position.y, orig: n.position.clone(), rot: n.rotation.y, hung: m.hung,
        off: [n.position.x - item.xz[0], n.position.z - item.xz[1]] })));
      [...nodes, ...more.map((m) => m.node)].forEach((n) => { if (n.userData.placementId) n.userData.dirty = true; }); // 들어 옮긴 것은 다시 그릴 때 새로 만든다
      held = { ...item, group: members.length > 0, start: [...item.xz], valid: [...item.xz],
        nodes: [...nodes.map((n) => ({ node: n, baseY: n.position.y, orig: n.position.clone(), rot: n.rotation.y })), ...more],
        dropping: false, y: nodes[0].position.y,
        // 윗면에 올린 물건은 잡은 높이의 평면을 따라간다 (끌어서 잡으면 누른 자리 차이는 onMove에서 잰다)
        // 바닥 물건을 버튼으로 집으면(누른 점 없음) 물건 가운데 높이를 따라간다: 커서가 물건 한가운데에 붙는다
        plane: item.surface ? nodes[0].position.y : grabPoint ? 0 : new THREE.Box3().setFromObject(nodes[0]).getCenter(new THREE.Vector3()).y,
        grab: item.surface ? [0, 0] : grabOffset(item.xz, grabPoint) };
      return true; // 50 cm 격자는 안 띄운다: 1 cm로 따라오는데 칸이 보이면 칸에 맞춰야 할 것 같고 방 밖까지 깔려 어지럽다
    },
    /** 회전 고리를 고른 물건 둘레에 깐다. info = {kind, id, xz, yaw, r, y} 또는 null */
    setRotateRing(info) {
      if (ringDrag) return; // 돌리는 중에는 그대로
      const same = ringInfo && info && ringInfo.r === info.r;
      ringInfo = info || null;
      rotRing.visible = !!info && !walk;
      if (!info) return;
      if (!same) buildRing(info.r);
      rotRing.position.set(info.xz[0], (info.y || 0) + 0.012, info.xz[1]);
      rotRing.getObjectByName("arm").rotation.y = rotY(info.kind, info.yaw);
    },
    ringDragging: () => !!ringDrag,
    /** 스캔 가구 크기를 끄는 동안 바로 보여 준다 (놓으면 서버가 3D를 새로 만든다). xz 가운데, size [폭, 높이, 깊이] m.
     *  고르기용 상자는 크기를 그대로, 그 위에 씌운 가구 모델은 처음 크기에서 늘어난 비율만큼 늘린다. 바닥 높이는 그대로 */
    sizeObject(id, xz, size) {
      const nodes = heldNodes({ kind: "object", id }), box = nodes.find((o) => o.isMesh && !o.userData.objectId);
      if (!box) return;
      const b0 = (box.userData.size0 ||= { s: box.scale.clone(), y: box.position.y });
      box.scale.set(size[0], size[1], size[2]);
      box.position.set(xz[0], b0.y - b0.s.y / 2 + size[1] / 2, xz[1]);
      for (const o of nodes) {
        if (o === box) continue;
        const f0 = (o.userData.size0 ||= o.scale.clone());
        o.scale.set((f0.x * size[0]) / b0.s.x, (f0.y * size[1]) / b0.s.y, (f0.z * size[2]) / b0.s.z);
        o.position.x = xz[0]; o.position.z = xz[1];
      }
      renderer.shadowMap.needsUpdate = true;
    },
    /** 장 끝 손잡이 {id, xz, yaw, w, d, y, deep}. null이면 숨긴다. deep이면 앞뒤 손잡이도 낸다 */
    setStretch(info) {
      if (stretchDrag) return; // 늘리는 중에는 그대로
      stretchInfo = info || null;
      stretchG.visible = !!info && !walk;
      if (!info) return;
      if (!stretchG.children.length) buildStretch();
      placeStretch();
    },
    stretching: () => !!stretchDrag,
    /** 테두리 손잡이 지금 모양 (점검용) {key, rect, edges}. 없으면 null */
    edgeFrameInfo() { return edgeInfo && edgeG.visible ? { key: edgeInfo.key, rect: { ...edgeInfo.rect }, edges: [...edgeInfo.edges] } : null; },
    /** 벽 고치기 테두리 손잡이 (위 edgeInfo 모양). null이면 없앤다. 끄는 중에는 그대로 */
    setEdgeFrame(f) {
      if (edgeDrag) return;
      edgeInfo = f || null;
      placeEdge();
    },
    held: () => held && { kind: held.kind, id: held.id, xz: [...held.xz], start: [...held.start], group: held.group, yaw: held.yaw, surface: held.surface, y: held.nodes[0]?.node.position.y ?? 0 },
    /** E를 누르고 있는지 (잡은 물건을 마우스로 돌리는 중) */
    spinKey(on) { rotKey = !!on && !!held; },
    moveHeld(dx, dz) { if (held && held.surface !== "wall") { held.xz = blockHeld([held.xz[0] + dx, held.xz[1] + dz]); handlers.onHoldMove?.(held, held.xz); } },
    rotateHeld(dyaw) {
      if (held && held.surface !== "wall" && !held.group) {
        const yaw = held.yaw + dyaw;
        if (handlers.canPose?.({ ...held, yaw }) === false) return;
        held.yaw = yaw; held.turned = true; held.freeYaw = undefined;
        handlers.onHoldMove?.(held, held.xz);
      }
    }, // 직접 돌렸으면 벽이 다시 돌려놓지 않는다
    /** 내려놓기: 마지막 자리를 돌려준다 (저장은 부르는 쪽이) */
    dropHold() {
      stopEdgePan();
      setRowLine(null);
      if (!held) return null;
      const out = { kind: held.kind, id: held.id, xz: [...held.xz], start: [...held.start], group: held.group, yaw: held.yaw, turned: !!held.turned, baseY: held.surface === "wall" ? held.y : held.surface === "product" ? productTopY(held.xz, held.id) : undefined };
      held.dropping = true;
      const h = held;
      setTimeout(() => {
        if (held !== h) return;
        held = null;
        if (grid) grid.visible = false;
        if (h.kind === "placement") api.setPlacements(last.list, last.selectedId); // 내려놓는 동안 미뤄 둔 다시 그리기
      }, 180);
      return out;
    },
    /** 취소: 원래 자리로 */
    cancelHold() {
      stopEdgePan();
      if (!held) return;
      for (const { node, orig, rot } of held.nodes) { node.position.copy(orig); node.rotation.set(0, rot, 0); }
      held = null;
      setCarve(null); setRowLine(null);
      if (grid) grid.visible = false;
    },
    /** 들고 있는 물건 바닥 판 색 (판정) */
    holdVerdict(verdict) {
      if (held?.kind === "placement") api.setDragVerdict(held.id, verdict);
    },
    /** 키보드 카메라: 화면 기준 앞뒤·좌우로 이동, 대상 둘레로 돌기 */
    /** 화면 움직이는 키를 눌렀다·뗐다 (w a s d q e). 누르고 있는 동안 부드럽게 움직인다 */
    camKey(k, on) { camKeys = { ...camKeys, [k]: !!on }; if (on) camGlide = null; },
    camKeysOff() { camKeys = {}; },
    /** 카탈로그에서 실제로 끄는 새 가구 등 외부 드래그. 선택만 했을 때는 false, 임계값을 넘긴 뒤 true. */
    edgeDrag(active, event) {
      if (!active || walk) { stopEdgePan(); return false; }
      const point = event || edgePointer;
      if (!edgePan.active()) { if (!startEdgePan(point)) return false; }
      else if (event && !rememberEdgePointer(event)) return false;
      externalEdgeDrag = true;
      return true;
    },
    panCamera(right, fwd) {
      const f = new THREE.Vector3().subVectors(ctl.target, cam.position).setY(0).normalize();
      const r = new THREE.Vector3().crossVectors(f, new THREE.Vector3(0, 1, 0));
      const d = r.multiplyScalar(right).add(f.multiplyScalar(fwd));
      cam.position.add(d);
      ctl.target.add(d);
    },
    orbitCamera(deg) {
      const v = new THREE.Vector3().subVectors(cam.position, ctl.target).applyAxisAngle(new THREE.Vector3(0, 1, 0), (deg * Math.PI) / 180);
      cam.position.copy(ctl.target).add(v);
    },
    /** 카메라가 보는 방향 기준 바닥 단위 벡터 (방향키로 옮길 때) */
    screenAxes() {
      const f = new THREE.Vector3().subVectors(ctl.target, cam.position).setY(0).normalize();
      return { fwd: [f.x, f.z], right: [-f.z, f.x] };
    },
    /** 지금 시점 (서버의 Blender가 같은 자리에서 그릴 때 쓴다). fov는 세로 화각(도) */
    cameraPose() {
      const r3 = (v) => v.toArray().map((n) => Math.round(n * 1000) / 1000);
      const dir = cam.getWorldDirection(new THREE.Vector3());
      return { pos: r3(cam.position), target: r3(cam.position.clone().add(dir)), fov: cam.fov };
    },
    /** 실사로 보기: 지금 시점을 1536x1024로 찍고, 같은 시점에서 LG 제품만 흰색인 마스크도 찍는다.
     *  판정 판·테두리·미리 보기·사람 같은 표시는 빼고 찍는다.
     *  화면에 보이는 LG 제품마다 자리(0~1 상자)도 같이 준다: 서버가 그 제품의 LGE.COM 사진을 이미지 AI에 참고로 보낸다 */
    snapshot(W = 1536, H = 1024) { return closedCab(() => this.shootScene(W, H)); },
    shootScene(W, H) {
      const size = renderer.getSize(new THREE.Vector2()), pr = renderer.getPixelRatio(), aspect = cam.aspect;
      if (cam.view) cam.view.enabled = false; // 사진은 시트와 상관없이 가운데로
      const hidden = [];
      const hide = (o) => { if (o?.visible) { o.visible = false; hidden.push(o); } };
      [overlay, kitchenAreaLayer.group, homeEdit.group, diningHintLayer.group, wifiLayer.group, ghost, need, walkersG, starter, grid, rotRing, stretchG, carveG, hoodCandG].forEach(hide); // 채광·와이파이·동선 표시와 고르기 손잡이는 빼고
      products.traverse((o) => { if (o.userData.verdictPlate || o.isLineSegments) hide(o); });
      // 화면에 보이는 그대로(같은 비율·같은 구도)를 찍고, 이미지 AI가 받는 3:2 판 가운데에 둔다. 남는 위아래(또는 양옆)는
      // 바탕색으로 채우고, 서버가 결과를 이 자리(frame)만 잘라 돌려준다
      const cw = aspect >= W / H ? W : Math.round(H * aspect), ch = aspect >= W / H ? Math.round(W / aspect) : H;
      const ox = Math.round((W - cw) / 2), oy = Math.round((H - ch) / 2);
      const onBoard = (fill) => {
        const c = Object.assign(document.createElement("canvas"), { width: W, height: H }), g = c.getContext("2d");
        g.drawImage(renderer.domElement, 0, 0, cw, ch, ox, oy, cw, ch);
        if (fill === "edge") { // 바탕색: 찍은 그림의 왼쪽 위 구석 색 (톤 매핑 뒤 색)
          const [r, gg, b] = g.getImageData(ox + 2, oy + 2, 1, 1).data;
          fill = `rgb(${r},${gg},${b})`;
        }
        g.fillStyle = fill;
        if (oy > 0) { g.fillRect(0, 0, W, oy); g.fillRect(0, oy + ch, W, H - oy - ch); }
        if (ox > 0) { g.fillRect(0, 0, ox, H); g.fillRect(ox + cw, 0, W - ox - cw, H); }
        return c.toDataURL("image/png");
      };
      const toBoard = (b) => [(ox + b[0] * cw) / W, (oy + b[1] * ch) / H, (ox + b[2] * cw) / W, (oy + b[3] * ch) / H].map((n) => Math.round(n * 1e4) / 1e4);
      renderer.setPixelRatio(1); composer.setPixelRatio(1);
      renderer.setSize(cw, ch, false); composer.setSize(cw, ch);
      cam.updateProjectionMatrix();
      let image, mask, boxes = [], objects = [];
      const swapped = [], prevBg = scene.background, prevTm = renderer.toneMapping;
      let black = null, white = null;
      try {
        composer.render();
        image = onBoard("edge");
        boxes = productBoxes().map((x) => ({ ...x, box: toBoard(x.box) }));
        objects = objectBoxes().map((x) => ({ ...x, box: toBoard(x.box) }));
        black = new THREE.MeshBasicMaterial({ color: 0x000000 });
        white = new THREE.MeshBasicMaterial({ color: 0xffffff });
        const lgOf = (o) => { for (let q = o; q && q !== scene; q = q.parent) if (q.parent === products) return !!q.userData.sku && !q.userData.sku.startsWith("decor:"); return false; };
        scene.traverse((o) => {
          if (!o.visible) return;
          if (o.isMesh) {
            const mats = [].concat(o.material);
            // 비쳐 보이는 벽(카메라 쪽 컷어웨이)·유리는 마스크에서 가리지 않는다 (뒤의 제품이 보이니까)
            if (!lgOf(o) && mats.every((m) => m.transparent && (m.opacity ?? 1) < 0.9)) { hide(o); return; }
            swapped.push([o, o.material]); o.material = lgOf(o) ? white : black;
          } else if (o.isLine || o.isPoints || o.isSprite) hide(o);
        });
        scene.background = new THREE.Color(0x000000); renderer.toneMapping = THREE.NoToneMapping;
        renderer.render(scene, cam);
        mask = onBoard("#000");
      } finally {
        swapped.forEach(([o, m]) => { o.material = m; });
        scene.background = prevBg; renderer.toneMapping = prevTm;
        black?.dispose(); white?.dispose();
        hidden.forEach((o) => (o.visible = true));
        renderer.setPixelRatio(pr); composer.setPixelRatio(pr);
        cam.aspect = aspect; applyInset();
        renderer.setSize(size.x, size.y); composer.setSize(size.x, size.y);
        composer.render(); // 크기를 되돌리면 화면이 비니 바로 채워 둔다 (깜빡임 없이)
      }
      const frame = [ox / W, oy / H, (ox + cw) / W, (oy + ch) / H].map((n) => Math.round(n * 1e4) / 1e4);
      return { image, mask, products: boxes, objects, frame };
    },
    /** 추천 배치 미리보기: 이 목록대로 놓았을 때의 모습을 한 장 찍는다 (JPEG data URL).
     *  화면에 보이는 장면은 건드리지 않는다: 같은 틱 안에서 바꿔 놓고 찍은 뒤 되돌린다.
     *  focus: 눈여겨볼 자리들 [[x, z], …]. tones: { wall, floor } 색을 잠깐 입혀 본다. */
    async previewShot(list, focus = [], tones = {}, W = 480, H = 320) {
      if (!model) return null;
      const skus = [...new Set(list.filter((p) => p.size_m).map((p) => p.sku))];
      await Promise.all(skus.map((k) => loadModel(k).catch(() => false)));
      if (!alive || !model) return null;
      const size = renderer.getSize(new THREE.Vector2()), pr = renderer.getPixelRatio(), aspect = cam.aspect;
      if (cam.view) cam.view.enabled = false; // 사진은 시트와 상관없이 가운데로
      const pos0 = cam.position.clone(), quat0 = cam.quaternion.clone();
      const mine = [...products.children], temp = [], hidden = [], tinted = [];
      mine.forEach((c) => products.remove(c));
      try {
        for (const p of list) {
          if (!p.size_m) continue;
          const g = productBox(p, {});
          g.traverse((o) => { if (o.userData.verdictPlate || o.isLineSegments) o.visible = false; });
          products.add(g); temp.push(g);
        }
        [overlay, kitchenAreaLayer.group, homeEdit.group, diningHintLayer.group, wifiLayer.group, ghost, need, walkersG, starter, grid, routerG, rotRing, stretchG, carveG].forEach((o) => { if (o?.visible) { o.visible = false; hidden.push(o); } });
        model.traverse((o) => {
          const tone = o.isMesh && tones[o.userData?.kind];
          if (!tone || !o.material?.color) return;
          tinted.push([o.material, o.material.color.getHex()]);
          o.material.color.set(tone);
        });
        // 놓인 것들을 방 안쪽에서 비스듬히 내려다본다 (등진 벽이 뒤에 보이게)
        const pts = focus.length ? focus : [[center.x, center.z]];
        const t = new THREE.Vector3(pts.reduce((a, q) => a + q[0], 0) / pts.length, 0.5, pts.reduce((a, q) => a + q[1], 0) / pts.length);
        const reach = Math.max(...pts.map((q) => Math.hypot(q[0] - t.x, q[1] - t.z)), 1.2);
        const dir = new THREE.Vector3(center.x - t.x, 0, center.z - t.z);
        if (dir.length() < 0.4) dir.set(-0.5, 0, 0.7);
        dir.normalize().multiplyScalar(0.8).setY(0.62).normalize();
        cam.position.copy(t).addScaledVector(dir, Math.min(Math.max(reach * 2.6, 4.6), 11));
        cam.lookAt(t);
        renderer.setPixelRatio(1); composer.setPixelRatio(1);
        renderer.setSize(W, H, false); composer.setSize(W, H);
        cam.aspect = W / H; cam.updateProjectionMatrix();
        for (const w of camSideWalls(t)) { w.visible = false; hidden.push(w); }
        renderer.shadowMap.needsUpdate = true;
        composer.render();
        return renderer.domElement.toDataURL("image/jpeg", 0.82);
      } finally {
        tinted.forEach(([m, hex]) => m.color.setHex(hex));
        hidden.forEach((o) => (o.visible = true));
        if (temp.length) { const bin = new THREE.Group(); temp.forEach((c) => bin.add(c)); clear(bin); }
        mine.forEach((c) => products.add(c));
        cam.position.copy(pos0); cam.quaternion.copy(quat0);
        renderer.setPixelRatio(pr); composer.setPixelRatio(pr);
        cam.aspect = aspect; applyInset();
        renderer.setSize(size.x, size.y); composer.setSize(size.x, size.y);
        renderer.shadowMap.needsUpdate = true;
        composer.render(); // 다음 그리기 전에 원래 장면으로 채워 둔다 (깜빡임 없이)
      }
    },
    /** 스캔 가구 종류 (3D 파일에 종류가 없을 때 씀). load 전에 부른다 */
    /** 3D에 입힐 실제 벽지·바닥재 { wall?, floor? }. 다음 load부터 반영 */
    setFinishes(f) { finishSet = f || {}; if (last.list.length) api.setPlacements(last.list, last.selectedId); }, // 세운 벽 벽지도 다시
    setObjects(objects, colors, partColors, looks) { objectCats = Object.fromEntries((objects || []).map((o) => [o.object_id, o.category])); objectColors = colors || {}; objectPartColors = partColors || {}; objectLooks = looks || {}; },
    /** 붙박이장 디자인과 부재 {id: {parts, front, …}}. 달라진 장만 그 자리에서 바꿔 그린다 (집을 다시 불러오지 않는다) */
    setClosets(next) {
      const old = closets, boxes = [];
      closets = next || {};
      restoreObjectOffsets(); // 잠깐 비켜 둔 자리를 새 장의 제자리로 알지 않게
      model?.traverse((o) => { if (o.isMesh && closets[o.name] && !o.userData.shared && o.userData.kind === "object") boxes.push(o); });
      const changed = boxes.filter((b) => JSON.stringify(old[b.name]) !== JSON.stringify(closets[b.name]) && swapCloset(b, closets[b.name]));
      syncObjectOffsets();
      if (changed.length) { openingDoors.attach(model); invalidateOcclusion(); }
    },
    /** 화면에 그린 것 세기 (E2E 확인용) */
    stats() {
      let furniture = 0;
      model?.traverse((o) => { if (o.isMesh && o.userData.shared && o.userData.kind === "object") furniture++; });
      return { furniture, products: products.children.length };
    },
    /** 평면 좌표 [x, z] 쪽으로 시점을 부드럽게 옮긴다 (보는 각도·거리는 그대로) */
    /** 누른 자리에서 처음 맞는 것이 (흐려지지 않은) 벽이면 그 벽 id. 바닥이나 흐린 벽 너머면 null.
     *  평소 클릭은 벽을 고르지 않는다(가구 고르기용). 빈 곳을 눌렀을 때 벽 고치기 카드를 열려고 따로 본다 */
    wallAt(e) {
      if (!model || walk) return null;
      setNdc(e);
      const solid = wallSeen();
      const hits = [];
      model.traverse((o) => { if (o.isMesh && o.visible && (o.userData?.kind === "floor" || (o.userData?.kind === "wall" && solid(o)))) hits.push(o); });
      const h = ray.intersectObjects(hits, false)[0];
      return h && h.object.userData?.kind === "wall" ? h.object.name : null;
    },
    /** 벽 고르기 켜기/끄기. tint: true = 모든 벽을 붉게(철거), false = 그대로(길이 재기), "hover" = 커서가 올라간 이어진 벽면 전체를 옅게(맞춤가구 벽 고르기),
     *  "one" = 커서가 올라간 벽 하나만 옅게(벽 고치기).
     *  켜면 클릭이 벽({type:"wall", id})을 맞히고, 벽 위에서 커서가 바뀐다 */
    /** 하우니 포인터: 켜면 클릭이 물건과 함께 벽({type:"wall", id: 이어진 한 벽})도 맞히고, 가리킨 벽을 옅게 칠한다 */
    setAimWalls(on) {
      aimWalls = !!on;
      if (!wallPick) { wallChainMode = aimWalls; hoverWall(null); }
    },
    setWallPick(on, tint = true) {
      wallPick = !!on;
      wallHoverMode = !!on && (tint === "hover" || tint === "one");
      wallChainMode = !!on && tint === "hover";
      hoverWall(null);
      dom.style.cursor = on ? "crosshair" : "";
      model?.traverse((o) => {
        if (!o.isMesh || o.userData?.kind !== "wall") return;
        if (on && tint === true) wallGlow(o, 0.18);
        if (!on) wallGlow(o, 0);
      });
    },
    /** 벽 발치에 줄자 선을 긋는다. seg = {start: [x, z], end: [x, z]}, 없으면 지운다 */
    setTape(seg) {
      tapeG.clear();
      tapeG.visible = !!seg;
      if (!seg) return;
      const [ax, az] = seg.start, [bx, bz] = seg.end, len = Math.hypot(bx - ax, bz - az);
      const bar = (l, w) => { const m = new THREE.Mesh(new THREE.BoxGeometry(l, 0.012, w), tapeMat); m.renderOrder = 50; return m; };
      const line = bar(len, 0.035);
      tapeG.add(line);
      for (const x of [-len / 2, len / 2]) { const tick = bar(0.035, 0.3); tick.position.x = x; tapeG.add(tick); } // 양 끝 눈금
      tapeG.position.set((ax + bx) / 2, 0.02, (az + bz) / 2);
      tapeG.rotation.y = -Math.atan2(bz - az, bx - ax);
    },
    tapeShown: () => tapeG.visible,
    /** 고른 벽 표시. seg = {start: [x, z], end: [x, z]}, 없으면 지운다 */
    markWall(seg) {
      wallMarkG.children.forEach((c) => c.geometry.dispose());
      wallMarkG.clear();
      wallMarkG.visible = !!seg;
      if (!seg) return;
      if (wallChainMode) {
        const info = wallChainInfo(), near = (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1]) < .002;
        const member = info.data.find((w) => (near(w.start, seg.start) && near(w.end, seg.end)) || (near(w.start, seg.end) && near(w.end, seg.start)));
        seg = member && (pickedFace?.wall_ids.includes(member.wall_id) && pickedFace.start ? pickedFace : info.byId.get(member.wall_id)) || seg;
      }
      const [ax, az] = seg.start, [bx, bz] = seg.end, len = Math.hypot(bx - ax, bz - az);
      const m = new THREE.Mesh(new THREE.BoxGeometry(len, 0.02, 0.12), wallMarkMat);
      m.renderOrder = 51;
      m.raycast = () => {};
      wallMarkG.add(m);
      wallMarkG.position.set((ax + bx) / 2, 0.03, (az + bz) / 2);
      wallMarkG.rotation.y = -Math.atan2(bz - az, bx - ax);
    },
    /** 벽 옮기기 미리 보기. p = {walls: wallmove.movedWalls 결과 + height_m·thickness_m, delta: [dx, dz], openings: [옮긴 벽의 문·창 id],
     *  band: {start, end, n: [nx, nz], min, max, limit: "min" | "max" | null}}. null이면 원래대로 */
    setWallPreview(p) {
      const had = !!wallPrev;
      clearWallPreview();
      if (!p || !model) { if (had) invalidateOcclusion(); return; }
      wallPrev = { model, shifted: [], hidden: [], mats: [] };
      const byName = new Map(p.walls.map((w) => [w.wall_id, w])), ops = new Set(p.openings || []), [dx, dz] = p.delta;
      const meshes = [], moving = new Set();
      model.traverse((o) => {
        const w = o.userData?.kind === "wall" && o.isMesh ? byName.get(o.name) : null;
        if (w?.moved || (ops.has(o.name) && !ops.has(o.parent?.name))) moving.add(o);
        else if (w && o.visible) meshes.push([o, w]);
      });
      for (const o of [...moving]) for (const m of o.userData.drawn || []) moving.add(m); // 창틀·문짝 모델도 같이
      for (const o of moving) {
        if (moving.has(o.parent)) continue;
        wallPrev.shifted.push([o, o.position.x, o.position.z]);
        o.position.x += dx; o.position.z += dz;
      }
      for (const [o, w] of meshes) { // 늘고 주는 옆 벽은 새 자리에 같은 색 상자로 (문·창 구멍은 놓은 뒤 다시 그린다)
        o.visible = false;
        wallPrev.hidden.push(o);
        if (w.gone) continue;
        const [ax, az] = w.start, [bx, bz] = w.end, len = Math.hypot(bx - ax, bz - az), h = w.height_m || 2.4;
        const src = [].concat(o.material)[0], mat = new THREE.MeshStandardMaterial({ color: src?.color?.clone?.() || 0xf2f0eb, roughness: 0.9 });
        wallPrev.mats.push(mat);
        const m = new THREE.Mesh(new THREE.BoxGeometry(len + (w.thickness_m || 0.1), h, w.thickness_m || 0.1), mat);
        m.position.set((ax + bx) / 2, h / 2, (az + bz) / 2);
        m.rotation.y = -Math.atan2(bz - az, bx - ax);
        m.raycast = () => {};
        m.castShadow = m.receiveShadow = true;
        wallPrevG.add(m);
      }
      const b = p.band;
      if (b) { // 바닥 띠: 벽 길이만큼, 안쪽 끝(min) ~ 바깥쪽 끝(max). 끝에 닿았으면 그 끝 선을 굵게
        const [ax, az] = b.start, [bx, bz] = b.end, len = Math.hypot(bx - ax, bz - az), [nx, nz] = b.n;
        const at = (d, depth, mat, y) => {
          const m = new THREE.Mesh(new THREE.BoxGeometry(len, 0.004, Math.max(depth, 0.001)), mat);
          m.position.set((ax + bx) / 2 + nx * d, y, (az + bz) / 2 + nz * d);
          m.rotation.y = -Math.atan2(bz - az, bx - ax);
          m.renderOrder = 49; m.raycast = () => {};
          wallPrevG.add(m);
        };
        at((b.min + b.max) / 2, b.max - b.min, bandMat, 0.012);
        at(b.min, b.limit === "min" ? 0.07 : 0.025, bandEndMat, 0.014);
        at(b.max, b.limit === "max" ? 0.07 : 0.025, bandEndMat, 0.014);
      }
      wallPrevG.visible = true;
      occlusionDirty = true;
      renderer.shadowMap.needsUpdate = true;
    },
    /** 창·문 하나를 벽 따라 옮겨 보인다 (끄는 동안·방향키). delta = [dx, dz] m, null이면 제자리로. 벽 구멍도 따라 뚫는다 */
    setOpeningPreview(id, delta) {
      if (opPrev && opPrev.model === model) for (const [o, x, z] of opPrev.shifted) { o.position.x = x; o.position.z = z; }
      opPrev = null;
      if (id && delta && model) {
        const top = model.getObjectByName(id), moving = new Set(top ? [top, ...(top.userData.drawn || [])] : []);
        opPrev = { model, shifted: [...moving].filter((o) => !moving.has(o.parent)).map((o) => [o, o.position.x, o.position.z]) };
        for (const [o] of opPrev.shifted) { o.position.x += delta[0]; o.position.z += delta[1]; }
      }
      if (model) cutWalls(model, lastSpots);
      occlusionDirty = true;
      renderer.shadowMap.needsUpdate = true;
    },
    /** 도면과 다른 벽 강조: id = 3D 벽 id(그 벽을 붉게), line = [[x, z], [x, z]](빠진 벽 자리를 바닥에 붉은 선으로). 둘 다 없으면 지운다 */
    flagWall(id, line) {
      flagLast = [id, line];
      if (flagged) { wallGlow(flagged, 0); flagged = null; }
      flagG.clear();
      flagG.visible = !!line;
      if (id) model?.traverse((o) => { if (!flagged && o.isMesh && o.userData?.kind === "wall" && o.name === id) flagged = o; });
      if (flagged) wallGlow(flagged, 0.45);
      if (!line) return;
      const [[ax, az], [bx, bz]] = line, len = Math.hypot(bx - ax, bz - az);
      const m = new THREE.Mesh(new THREE.BoxGeometry(len, 0.012, 0.08), flagMat);
      m.renderOrder = 50;
      m.raycast = () => {};
      flagG.add(m);
      flagG.position.set((ax + bx) / 2, 0.02, (az + bz) / 2);
      flagG.rotation.y = -Math.atan2(bz - az, bx - ax);
    },
    /** 방 테두리 표시. poly = [[x, z], ...] (평면 좌표), 없으면 지운다 */
    markKitchenArea(poly) { if (kitchenAreaLayer.set(poly)) wakeAt = performance.now() + 200; },
    roomMarked() { return roomMark.visible; },
    markRoom(poly, label) { // label: 가운데 바닥 위에 띄울 이름 (바닥 누른 영역)
      roomMark.children.forEach((c) => (c.isSprite ? c.material : c.geometry).dispose());
      roomMark.clear();
      wakeAt = performance.now() + 200; // 가만히 쉬던 3D가 바뀐 테두리를 다시 그리게
      roomMark.visible = !!poly?.length;
      if (!roomMark.visible) return;
      const fill = new THREE.Mesh(outlineGeometry(poly), markFill);
      fill.rotation.x = -Math.PI / 2;
      fill.position.y = 0.004;
      fill.renderOrder = 40;
      const line = new THREE.LineLoop(new THREE.BufferGeometry().setFromPoints(poly.map(([x, z]) => new THREE.Vector3(x, 0.01, z))), markLine);
      line.renderOrder = 50;
      [fill, line].forEach((m) => { m.raycast = () => {}; roomMark.add(m); });
      if (label) {
        const tag = textSprite(label, { h: 0.42, bold: true }), [cx, cz] = poly.reduce((a, p) => [a[0] + p[0] / poly.length, a[1] + p[1] / poly.length], [0, 0]);
        tag.material.depthTest = false; // 가구·벽에 가리지 않게 맨 위에
        tag.renderOrder = 60;
        tag.position.set(cx, 0.15, cz);
        tag.raycast = () => {};
        roomMark.add(tag);
      }
    },
    /** 누른 자리가 어느 방인지 볼 평면 점 [x, z]. 벽 면을 눌렀으면 그 면 앞(면이 보는 방), 아니면 바닥.
     *  exact = 영역·설비를 찍을 자리: 비치는 벽(카메라 쪽)은 그 너머 바닥, 벽 면은 앞으로 띄우지 않고 그 면 */
    roomPointAt(e, exact = false) {
      setNdc(e);
      const ws = [];
      model?.traverse((o) => { if (o.isMesh && o.userData?.kind === "wall" && o.visible && ([].concat(o.material)[0].opacity ?? 1) > (exact ? 0.99 : 0.5)) ws.push(o); });
      const h = ray.intersectObjects(ws, false)[0], f = ray.ray.intersectPlane(floor, new THREE.Vector3());
      if (h?.face && (!f || h.distance < ray.ray.origin.distanceTo(f))) {
        const n = h.face.normal.clone().transformDirection(h.object.matrixWorld);
        const off = exact ? 0 : 0.25;
        return [h.point.x + n.x * off, h.point.z + n.z * off];
      }
      return f ? [f.x, f.z] : null;
    },
    lookAt([x, z], near = Infinity) { // near(m): 그보다 멀리서 보고 있었으면 그 거리까지 다가간다
      if (walk || !Number.isFinite(x) || !Number.isFinite(z)) return;
      const target = new THREE.Vector3(x, 0.8, z);
      camGlide = { target, pos: target.clone().add(new THREE.Vector3(...nearOffset(cam.position.clone().sub(ctl.target).toArray(), near))) };
    },
    /** 방 전체 보기의 방향을 평면도와 맞춘다. 아직 방을 안 잡았으면 처음 잡을 때 쓰고, 이미 잡았는데 각도가 바뀌면 다시 잡는다 */
    setTurn(deg) { if (deg === viewTurn) return; viewTurn = deg; if (framed && !keepCam && !walk) frame(); },
    reframe(keep = false) { if (!keep) keepCam = false; setTimeout(() => { resize(); if (!walk) frame(keep && keepCam); }, 280); },
    /** 지금 카메라 자리 (다시 왔을 때 같은 눈높이로 보이게 저장용) */
    camera() { const c = walk ? walk.saved : { pos: cam.position, target: ctl.target };
      return { pos: c.pos.toArray().map((v) => +v.toFixed(3)), target: c.target.toArray().map((v) => +v.toFixed(3)) }; },
    /** 저장해 둔 카메라 자리로. 방을 처음 불러와도 방 전체 보기로 덮지 않는다 */
    setCamera(c) {
      const ok = (a) => Array.isArray(a) && a.length === 3 && a.every(Number.isFinite);
      if (!c || !ok(c.pos) || !ok(c.target)) return false;
      cam.position.fromArray(c.pos); ctl.target.fromArray(c.target); ctl.update();
      keepCam = true;
      return true;
    },
    /** 1인칭 둘러보기 켜기/끄기. world = walk.buildWorld(room, placements, hidden), null이면 끄기 */
    setWalk(world) {
      stopEdgePan();
      if (world && !walk) {
        if (held) api.cancelHold();
        walk = { world: setDoors(world, new Set()), open: new Set(), rigs: new Map(), keys: {}, vel: [0, 0], lookPend: [0, 0], saved: { pos: cam.position.clone(), target: ctl.target.clone(), fov: cam.fov } };
        openingDoors.walkMode(true); // 문은 닫고 시작한다
        ctl.enabled = false;
        if (grid) grid.visible = false;
        const c = shell?.userData.ceiling;
        if (c) { refreshCeilings(); ceilingMesh.visible = true; kitchenCeiling.visible = !!kitchenCeilingSurface; }
        const s = spawnPoint(world);
        // 가장 멀리 트인 쪽을 보고 선다
        let bestYaw = 0, best = -1;
        for (let i = 0; i < 16; i++) {
          const yaw = (i / 16) * Math.PI * 2;
          const p = step(s, [-Math.sin(yaw) * 20, -Math.cos(yaw) * 20], world);
          const dist = Math.hypot(p[0] - s[0], p[1] - s[1]);
          if (dist > best) { best = dist; bestYaw = yaw; }
        }
        cam.fov = 70;
        cam.updateProjectionMatrix();
        cam.position.set(s[0], EYE_H, s[1]);
        cam.quaternion.setFromEuler(new THREE.Euler(-0.08, bestYaw, 0, "YXZ"));
        walkHud.innerHTML = walkHint({ touch: touchOnly });
        walkHud.hidden = false;
        renderer.domElement.style.cursor = canLock ? "grab" : "";
        warmNeeded = true;
        lockPointer(); // 걸어 보기 단추를 누른 그 손짓으로 바로 고정한다 (브라우저가 거절하면 화면을 한 번 누르면 된다)
      } else if (world && walk) {
        walk.world = setDoors(world, walk.open); // 제품을 옮기거나 가구를 치웠을 때 (연 문은 연 채로)
        if (isBlocked([cam.position.x, cam.position.z], world)) {
          const s = spawnPoint(world);
          cam.position.set(s[0], EYE_H, s[1]);
        }
      } else if (!world && walk) {
        const sv = walk.saved, rigsBefore = walk.rigs;
        walk = null;
        for (const [id, state] of rigsBefore) { // 걸어 보며 연 가전 문도 들어올 때대로 되돌린다
          api.setDoorsOpen(id, false);
          rigs.get(id)?.d.restore(state);
          rigState.set(id, state);
        }
        swingDoors(null, false); // 나오면 문은 다시 닫아 둔다 (위에서 보기·실사는 닫힌 문)
        openingDoors.walkMode(false); // 문 디자인으로 단 문은 저장한 열림으로
        doorsBusy = false;
        renderer.shadowMap.needsUpdate = true;
        look = lookFrom = null;
        if (plc.isLocked) plc.unlock();
        renderer.domElement.style.cursor = "";
        walkHud.hidden = cross.hidden = true;
        ceilingMesh.visible = false;
        kitchenCeiling.visible = false;
        cam.fov = sv.fov;
        cam.updateProjectionMatrix();
        cam.position.copy(sv.pos);
        ctl.target.copy(sv.target);
        cam.lookAt(sv.target);
        ctl.enabled = true;
      }
      return !!walk;
    },
    walking() { return !!walk; },
    /** 걸어 보기에서 길(평면 점들)을 따라 걸어가 yaw 쪽을 보고 선다. 다 오면 done. 길이 없으면 그 자리에서 돌기만 */
    walkTo(path, yaw, done, pitch = GLIDE_PITCH) {
      if (!walk) return false;
      if (plc.isLocked) plc.unlock();
      const pts = path?.length ? path : [[cam.position.x, cam.position.z]];
      walk.glide = { path: pts, len: pathLength(pts), s: 0, yaw, pitch, done };
      walk.keys = {}; walk.vel = [0, 0]; walk.lookPend = [0, 0];
      walkHud.hidden = true;
      return true;
    },
    /** 걸어 보기에서 그 자리에 바로 선다 (처음 들어갈 때) */
    walkPlace(pos, yaw, pitch = GLIDE_PITCH) {
      if (!walk) return false;
      walk.glide = null; walk.vel = [0, 0]; walk.lookPend = [0, 0];
      cam.position.set(pos[0], EYE_H, pos[1]);
      cam.quaternion.setFromEuler(new THREE.Euler(pitch, yaw, 0, "YXZ"));
      return true;
    },
    walkStop() { stopGlide(); },
    /** 화면에 실제로 그린 크기 (점검용). 배치마다 모델 부재만 모아 배치 기준(가운데·정면 +Z)으로 잰 폭·높이·깊이(m)와 바닥에서 잰 밑·윗면.
     *  판정 테두리·바닥 판·장 칸 덮개는 빼고, 숨긴 부재(연속 상판이 대신 그리는 장 상판 등)도 뺀다 */
    drawnBoxes() {
      const out = [], inv = new THREE.Matrix4(), m = new THREE.Matrix4(), restM = new THREE.Matrix4(), part = new THREE.Box3();
      for (const g of products.children) {
        if (!g.userData.placementId || g.userData.placeholder) continue;
        g.updateMatrixWorld(true);
        inv.copy(g.matrixWorld).invert();
        const box = new THREE.Box3();
        // 문·서랍이 있는 모델은 열어 둔 채여도 닫은 처음 자세(userData.rest)로 잰다: 연 문까지 재면 겹침 검사 외곽과 다르다고 잘못 나온다
        const rigged = !!g.userData.rig;
        const walk = (o, pw) => {
          if (!o.visible || o.isLineSegments || o.userData.verdictPlate || o.userData.cover) return;
          if (o.userData.reserved || o.userData.addon || o.name === "reservedVolumes") return; // 추가 부품·검사 공간(개발용 데모)은 장 외곽이 아니다
          const rest = rigged && o.userData.rest;
          const world = new THREE.Matrix4().multiplyMatrices(pw, rest ? restM.compose(rest.p, rest.q, o.scale) : o.matrix);
          if (o.isMesh && o.geometry) {
            if (!o.geometry.boundingBox) o.geometry.computeBoundingBox();
            box.union(part.copy(o.geometry.boundingBox).applyMatrix4(m.multiplyMatrices(inv, world)));
          }
          o.children.forEach((k) => walk(k, world));
        };
        g.children.forEach((k) => walk(k, g.matrixWorld));
        if (box.isEmpty()) continue;
        const r = (v) => +v.toFixed(4);
        out.push({ placement_id: g.userData.placementId, sku: g.userData.sku, w: r(box.max.x - box.min.x), h: r(box.max.y - box.min.y), d: r(box.max.z - box.min.z),
          y0: r(g.position.y + box.min.y), y1: r(g.position.y + box.max.y), cx: r((box.max.x + box.min.x) / 2), cz: r((box.max.z + box.min.z) / 2) });
      }
      return out;
    },
    /** 배치 하나의 화면 외곽 (검사 치수 칸이 견준다). 아직 안 그렸으면 null */
    drawnBox(id) { return api.drawnBoxes().find((b) => b.placement_id === id) || null; },
    /** 점검용: 지금 그린 제품 밑면 높이와 따라오는 미리 보기 상자 자리 (끄는 동안 윗면에 올라탔는지) */
    nodeY: (id) => products.children.find((c) => c.userData.placementId === id)?.position.y ?? null,
    ghostPos: () => (ghost.visible && ghost.children[0] ? ghost.children[0].position.toArray() : null),
    /** 그리기 상태 (점검용): 곱게 그린 한 장에 걸리는 시간(ms), 가볍게 그린 장 수 */
    renderInfo() { return { fullMs: Math.round(fullMs), liteFrames, warmCount, skipped, occlusionDirty, occlusionFrames }; },
    /** 느린 PC에서 움직일 때 쓰는 가벼운 그리기를 계속 켜 둔다 (점검용) */
    setLite(on) { forceLite = !!on; },
    walkInfo() {
      if (!walk) return null;
      euler.setFromQuaternion(cam.quaternion);
      return { pos: cam.position.toArray().map((v) => +v.toFixed(3)), yaw: +euler.y.toFixed(3), locked: plc.isLocked, gliding: !!walk.glide,
        blocked: isBlocked([cam.position.x, cam.position.z], walk.world), open: [...walk.open] };
    },
    /** 실제 해로 비춘다 (채광 API의 sun). null이면 기본 해. */
    /** 해 바꾸기. 기본은 부드럽게 이어서, instant면 바로 */
    setSun(s, { instant = false } = {}) { realSun = s && s.direction ? s : null; applySun(instant); },
    /** 지금 해 (E2E 확인용) */
    sunInfo() {
      return { real: !!realSun, color: "#" + sun.color.getHexString(), intensity: sun.intensity, hemi: hemi.intensity, env: +cur.env.toFixed(3), shell: !!shell?.visible,
        position: sun.position.toArray().map((v) => +v.toFixed(3)), target: sun.target.position.toArray().map((v) => +v.toFixed(3)) };
    },
    /** 접촉 그림자(GTAO) 켜고 끄기. 느린 PC용. mode: true | false | "debug"(AO 버퍼만 보기) */
    setAO(mode) {
      gtao.enabled = mode !== false;
      gtao.output = mode === "debug" ? GTAOPass.OUTPUT.Denoise : GTAOPass.OUTPUT.Default;
      return gtao.enabled;
    },
    dispose() { alive = false; stopEdgePan(); removeEventListener("pointerup", stopEdgePointer, true); removeEventListener("pointercancel", stopEdgePointer, true); removeEventListener("blur", stopEdgePan); dom.removeEventListener("lostpointercapture", stopEdgePointer); document.removeEventListener("keydown", stopEdgeKey, true); openingDoors.dispose(); lightingLayer.dispose(); curtainLayer.dispose(); windowPickMat.dispose(); kitchenAreaLayer.dispose(); diningHintLayer.dispose(); clearWalkers(); ro.disconnect(); plc.dispose(); document.removeEventListener("keydown", onWalkKey, true); document.removeEventListener("keyup", onWalkKey, true); document.removeEventListener("keydown", wake); removeEventListener("blur", dropWalkKeys); el.removeEventListener("pointerdown", onDown, { capture: true }); envTex.dispose(); roomEnv?.dispose(); roomCube?.renderTarget.dispose(); myGloss.forEach((m) => m.dispose()); pmrem.dispose(); gtao.dispose(); composer.dispose(); renderer.dispose(); el.innerHTML = ""; },
  };
  // 쉬던 3D를 깨운다: 화면을 바꾸는 것은 모두 이 API를 거치거나(편집기 상태) 손으로 하는 입력이다
  const wake = () => { wakeAt = Math.max(wakeAt, performance.now()); };
  const READS = /^(\w+Info|toScreen|screenAxes|cameraPose|camera|held|walking|drawnBoxe?s?|doorNode|roomDoors|shownPlates|doorsOf|wallSpot|wallAt|roomPointAt|stats|lightGlow|snapshot|dispose)$/; // 매 장 부르는 읽기는 깨우지 않는다
  for (const k of Object.keys(api)) if (typeof api[k] === "function" && !READS.test(k)) { const f = api[k]; api[k] = function (...a) { wake(); return f.apply(this, a); }; }
  for (const t of ["pointermove", "pointerdown", "pointerup", "wheel", "keydown", "keyup"]) el.addEventListener(t, wake, { capture: true, passive: true });
  document.addEventListener("keydown", wake, { passive: true });
  api.scene = scene; // 점검 스크립트가 부재·재질을 본다
  el.viewer = api;
  return api;
}
