// 3D 시작 실패가 집·카탈로그 로딩을 막지 않게 한다. 평면 도형과 판정은 기존 편집기를 쓴다.
import { announceScene } from './sceneready.js';

const commands = `setObjects setClosets setFinishes setPlacements setAssembly setCeilingLights selectCeilingLight moveCeilingLight
setHoodCandidates setHomeMarks setHomeEdit setSceneVisibility setOutlines setOverlay setNeed setTape setGhost
setDoorWarn setDragVerdict setRotateRing setStretch setTurn setWallPick setWalkers pauseWalkers
setSun setWifiHeat setWifiPins setWifiProbe setRouter routerFollow personFollow markKitchenArea
markWall flagWall markRoom reframe lookAt cancelHold dropHold hold moveHeld rotateHeld holdVerdict
camKey camKeysOff panCamera orbitCamera spinKey walkStop walkTo walkPlace dispose`.split(/\s+/);
commands.push('setDoors');
commands.push('edgeDrag','setPlacementPreview','cancelPlacementDrag');
const noop = () => {};
const empty = () => null;

export function planViewer({ viewTurn = () => 0, announce = announceScene } = {}) {
  return {
    ...Object.fromEntries(commands.map(key => [key, noop])),
    planOnly: true,
    load(url) { announce(url, false); return Promise.resolve(false); },
    camera: () => ({ pos: [0, 4, 6], target: [0, 0, 0] }),
    setCamera: () => false,
    cameraPose: empty, snapshot: empty, previewShot: empty,
    drawnBoxes: () => [], drawnBox: empty, doorsOf: empty, doorNode: empty,
    roomDoors: () => [], lightInfo: empty, lightGlow: empty, routerInfo: empty,
    roomPointAt: empty, wallSpot: empty, toScreen: empty, held: empty,
    previewOrigin:empty,previewFloorAt:empty,previewSurfaceAt:empty,placementPreviewInfo:empty,
    setDoorsOpen: () => false, setDoorPart: () => false, knockOn: () => false,
    setWalk: () => false, walking: () => false, walkInfo: empty,
    screenAxes() {
      const radians = (Number(viewTurn()) || 0) * Math.PI / 180;
      const tidy = n => Math.abs(n) < 1e-12 ? 0 : n;
      return { fwd: [-Math.sin(radians), -Math.cos(radians)].map(tidy), right: [Math.cos(radians), -Math.sin(radians)].map(tidy) };
    },
  };
}

export function startEditorViewer(factory, element, handlers = {}, options = {}) {
  try { return factory(element, handlers); }
  catch (error) {
    if (!/webgl|gl context|gpu context/i.test(String(error?.message || error))) throw error;
    // HUD 등 편집기가 뒤에서 갱신할 DOM은 남기고 실패한 렌더러만 정리한다.
    element.querySelectorAll('canvas').forEach(canvas => canvas.remove());
    (options.report || (e => console.warn('3D를 시작하지 못해 평면 편집기로 전환했어요', e)))(error);
    return planViewer(options);
  }
}

export function planFallbackHtml() {
  return `<section class="viewer-fallback" role="status" aria-label="평면 편집 모드">
    <span><b>3D를 시작하지 못해 평면도로 열었어요.</b> 가전 선택과 평면 배치는 계속할 수 있어요.</span>
    <div><button type="button" class="ghost small" data-viewer-retry>3D 다시 시도</button><button type="button" class="ghost small" data-viewer-copy>집 주소 복사</button></div>
  </section>`;
}
