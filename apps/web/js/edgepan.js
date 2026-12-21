// 드래그 중 실제로 드러난 3D 영역의 가장자리에서만 카메라를 평행 이동하기 위한 순수 계산.
// 화면 좌표 x는 오른쪽, y는 아래. 카메라·줌·회전값이나 DOM은 이 모듈에서 다루지 않는다.
const ZERO = () => ({ x: 0, y: 0 });
const MAX_STEP_SECONDS = 1 / 30;
const validPoint = p => !!p && Number.isFinite(p.x) && Number.isFinite(p.y);
const clean = n => n === 0 ? 0 : n;

function bounds(rect) {
  if (!rect) return null;
  const { left, top } = rect;
  const right = rect.right ?? left + rect.width, bottom = rect.bottom ?? top + rect.height;
  if (![left, top, right, bottom].every(Number.isFinite) || right <= left || bottom <= top) return null;
  return { left, top, right, bottom };
}
const contains = (r, p) => p.x >= r.left && p.x <= r.right && p.y >= r.top && p.y <= r.bottom;
const ramp = (distance, band) => Math.max(0, 1 - distance / band) ** 2;

/**
 * pointer={x,y}; rect는 도구모음·카탈로그를 제외한 실제 3D 영역(DOMRect 또는 left/top/width/height).
 * exclusions는 영역 위에 떠 있는 도구·카드 사각형들이다. 반환 단위는 화면 px/초.
 */
export function edgePanVelocity(pointer, rect, { edgePx = 64, speedPx = 360, exclusions = [] } = {}) {
  const r = bounds(rect);
  if (!r || !validPoint(pointer) || !contains(r, pointer) || !(edgePx > 0) || !Number.isFinite(edgePx) || !(speedPx > 0) || !Number.isFinite(speedPx)) return ZERO();
  if (exclusions.some(box => { const b = bounds(box); return b && contains(b, pointer); })) return ZERO();
  // 작은 창에서도 서로 반대인 띠가 중앙을 덮지 않게 한다.
  const bx = Math.min(edgePx, (r.right - r.left) / 2), by = Math.min(edgePx, (r.bottom - r.top) / 2);
  let x = ramp(r.right - pointer.x, bx) - ramp(pointer.x - r.left, bx);
  let y = ramp(r.bottom - pointer.y, by) - ramp(pointer.y - r.top, by);
  const length = Math.hypot(x, y);
  if (length > 1) { x /= length; y /= length; }
  return { x: clean(x * speedPx), y: clean(y * speedPx) };
}

/**
 * start/move의 point={x,y,pointerId?}. pointerId는 DOM PointerEvent의 정수 ID이며 생략하면 ID 없이 추적한다.
 * start는 실제 드래그 임계값을 넘은 뒤 한 번 호출하고, pointerup/cancel/Esc/모드 종료에는 stop을 호출한다.
 * tick(dtSeconds, rect, {enabled,exclusions})의 반환은 이번 프레임 화면 이동량(px)이다.
 */
export function createEdgePan(options = {}) {
  let pointer = null, dragging = false, first = true;
  const stop = () => { pointer = null; dragging = false; first = true; };
  return {
    start(point) {
      stop();
      if (!validPoint(point) || (point.pointerId != null && (!Number.isInteger(point.pointerId) || point.pointerId < 0))) return false;
      pointer = { x: point.x, y: point.y, pointerId: point.pointerId ?? null }; dragging = true; return true;
    },
    move(point) {
      if (!dragging || !validPoint(point) || (pointer.pointerId != null && point.pointerId !== pointer.pointerId)) return false;
      pointer = { ...pointer, x: point.x, y: point.y }; return true;
    },
    stop,
    active: () => dragging,
    tick(dtSeconds, rect, { enabled = true, exclusions = [] } = {}) {
      if (!enabled) { stop(); return ZERO(); }
      if (!dragging) return ZERO();
      // 시작 전 프레임 지연을 새 드래그에 더하지 않는다. 정지 중 시간도 누적하지 않는다.
      if (first) { first = false; return ZERO(); }
      if (!Number.isFinite(dtSeconds) || dtSeconds <= 0) return ZERO();
      const dt = Math.min(dtSeconds, MAX_STEP_SECONDS), v = edgePanVelocity(pointer, rect, { ...options, exclusions });
      return { x: clean(v.x * dt), y: clean(v.y * dt) };
    },
  };
}

/** 원근 카메라의 target 거리에서 화면 한 픽셀에 해당하는 세계 단위. 세로 fov는 도 단위. */
export function perspectiveWorldPerPixel(distance, fovDeg, viewportHeight, zoom = 1) {
  if (![distance, fovDeg, viewportHeight, zoom].every(Number.isFinite) || distance <= 0 || fovDeg <= 0 || fovDeg >= 180 || viewportHeight <= 0 || zoom <= 0) return 0;
  return 2 * distance * Math.tan(fovDeg * Math.PI / 360) / zoom / viewportHeight;
}

/** right/up은 카메라 화면의 오른쪽/위 방향을 바닥(x,z)에 투영한 단위 벡터. 반환 [dx,dz]를 camera와 target에 똑같이 더한다. */
export function groundPanDelta(delta, { right, up, worldPerPixel } = {}) {
  if (!validPoint(delta) || !Array.isArray(right) || !Array.isArray(up) || right.length !== 2 || up.length !== 2 ||
    ![...right, ...up, worldPerPixel].every(Number.isFinite) || worldPerPixel <= 0) return [0, 0];
  return [clean((right[0] * delta.x - up[0] * delta.y) * worldPerPixel), clean((right[1] * delta.x - up[1] * delta.y) * worldPerPixel)];
}

/** 시점 옮기기: 보던 방향은 두고 대상과의 거리를 max(m) 안으로. off = 카메라 - 대상 [x, y, z] */
export function nearOffset(off, max = Infinity) {
  const d = Math.hypot(...off);
  return d > max ? off.map((v) => (v * max) / d) : off;
}
