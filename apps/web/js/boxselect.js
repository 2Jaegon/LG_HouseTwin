// 드래그 사각형으로 여러 개 고르기와 고른 것 한꺼번에 편집 (docs/specs/collide.md '선택 묶음 편집')
// 화면(remodel.js)이 쓰는 계산만 모았다. 3D는 화면에 비친 외곽, 2D는 도면 바닥 윤곽을 화면 좌표로 바꿔 넣는다.
// 고르는 규칙(refuseReason)과 기준점(pivotOf)은 서버 core/service_select.py와 같다.
import { body as colBody, bodiesFrom, sweep } from "./collide.js";

/** 두 점으로 끈 사각형 (끈 방향과 상관없이) */
export const normRect = (a, b) => ({ x0: Math.min(a[0], b[0]), y0: Math.min(a[1], b[1]), x1: Math.max(a[0], b[0]), y1: Math.max(a[1], b[1]) });

/** 점이 모두 사각형 안에 있는가 (윤곽 전부가 들어와야 고른다. 테두리에 걸치거나 가운데만 들어온 것은 아니다) */
export const allInside = (r, pts) => pts.length > 0 && pts.every(([x, y]) => x >= r.x0 && x <= r.x1 && y >= r.y0 && y <= r.y1);

/** 상자 → 바닥 네 꼭짓점 (collide.py _corners와 같다) */
export const cornersOf = (b) => {
  const ux = Math.sin(b.yaw), uy = -Math.cos(b.yaw), vx = Math.cos(b.yaw), vy = Math.sin(b.yaw);
  return [[-1, -1], [1, -1], [1, 1], [-1, 1]].map(([a, c]) => [b.xz[0] + ux * b.w / 2 * a + vx * b.d / 2 * c, b.xz[1] + uy * b.w / 2 * a + vy * b.d / 2 * c]);
};

/** 고를 것의 상자: 놓은 것은 손잡이·마감판까지(env_m), 스캔 가구는 스캔 상자 */
export const bodyOf = (it) => (it.kind === "placement" ? colBody(it.x) : bodiesFrom([], [], [it.o], [])[0]);

/** 도면 바닥 윤곽 (집 좌표 네 꼭짓점) */
export const footprint = (it) => cornersOf(bodyOf(it));

/** 사각형 안에 다 들어오고 보이는 것. cands: [{kind, id, pts, visible?}] (한 제품의 부품 여럿이면 같은 id로 여러 줄) */
export function boxPick(cands, rect) {
  const byKey = new Map();
  for (const c of cands) {
    const k = `${c.kind}:${c.id}`, ok = c.visible !== false && allInside(rect, c.pts);
    byKey.set(k, byKey.has(k) ? byKey.get(k) && ok : ok);
  }
  const out = [];
  for (const [k, ok] of byKey) if (ok) { const i = k.indexOf(":"); out.push({ kind: k.slice(0, i), id: k.slice(i + 1) }); }
  return out;
}

const WALL_LIKE = new Set(["decor:wall", "decor:partition"]);
/** 여러 개 편집에서 빼는 것과 그 이유 (null이면 고를 수 있다). 서버 _sel_refuse와 같은 규칙.
 *  opts.locked: 고정한 id, opts.floorSkus: 바닥에 세우는 구조물(벽 기둥 등), opts.laundryLinked(id): 적층 세탁기 아래 */
export function refuseReason(x, chosen = new Set(), opts = {}) {
  if (!x) return "없는 물건이에요";
  if (WALL_LIKE.has(x.sku) || opts.floorSkus?.has?.(x.sku)) return "벽·기둥은 여러 개 편집에서 빠져요";
  if (x.cab?.run) return "벽면 맞춤가구 세트는 세트 편집에서 옮겨 주세요";
  if (x.zone_id) return "주방 영역에 넣은 제품은 영역에서 바꿔 주세요";
  if ((x.hung && !x.cab) || x.float) return "벽에 걸거나 매단 물건은 하나씩 옮겨 주세요";
  if (x.stack_on || opts.laundryLinked?.(x.placement_id)) return "적층 세탁·건조기는 하나씩 옮겨 주세요";
  if (x.on && !chosen.has(x.on)) return "위에 올린 물건은 아래 가구와 같이 골라 주세요";
  if (opts.locked?.has(x.placement_id)) return "고정한 물건이에요. 고정을 풀면 고를 수 있어요";
  return null;
}

/** 지울 것: 둘 이상 골랐으면 고른 것 전부 (저장한 그룹·맞춤장 세트와 같아도). 하나면 null (원래 하나 지우기).
 *  isPl(id): 놓은 것인가 (아니면 스캔 가구) */
export const deleteTargets = (multi, isPl) => (multi.size >= 2 ? { ids: [...multi].filter(isPl), objects: [...multi].filter((i) => !isPl(i)) } : null);

/** 누른 것 → 같이 골라야 하는 묶음. 장 속 가전은 그 장, 빌트인 정수기와 하부장은 둘 다 */
export function unitIds(id, placements) {
  const by = new Map(placements.map((q) => [q.placement_id, q]));
  let x = by.get(id);
  if (x?.in_cab && by.has(x.in_cab)) x = by.get(x.in_cab);
  if (!x) return [id];
  const mate = x.host_of ? by.get(x.host_of) : placements.find((q) => q.host_of === x.placement_id);
  return mate ? [x.placement_id, mate.placement_id] : [x.placement_id];
}

/** 하우니 포인터로 누른 것이 붙이기로 묶인 맞춤장이면 그 세트, 아니면 null (장 안 가전·묶은 가구는 누른 것 그대로) */
export const aimSet = (id, ss) => (ss.placements.find((q) => q.placement_id === id)?.cab && (ss.groups || []).find((g) => g.ids.includes(id))) || null;

/** 다시 누르면 빼고(묶음이 다 들어 있으면), 아니면 더한다 */
export function toggle(sel, ids) {
  const out = new Set(sel);
  if (ids.every((i) => out.has(i))) ids.forEach((i) => out.delete(i)); else ids.forEach((i) => out.add(i));
  return out;
}

/** 돌리기 기준점: 고른 것 전체 바닥 윤곽(꼭짓점들)을 감싸는 사각형의 가운데 */
export function pivotOf(footprints) {
  const pts = footprints.flat();
  if (!pts.length) return null;
  const xs = pts.map((p) => p[0]), ys = pts.map((p) => p[1]);
  return [(Math.min(...xs) + Math.max(...xs)) / 2, (Math.min(...ys) + Math.max(...ys)) / 2];
}

/** 함께 옮길 때 막히는 구성원과 막은 것 (구성원끼리는 같이 움직여 서로 안 막는다). obstaclesFor(mover) = 그 구성원이 부딪힐 상자들 */
export function moveBlocked(movers, delta, obstaclesFor, floors = []) {
  const out = [];
  for (const m of movers) {
    const r = sweep([m], delta, obstaclesFor(m), { floors });
    if (r.hit) out.push({ id: m.id, hit: r.hit });
  }
  return out;
}

/** 점들을 기준점 둘레로 돌린다 (서버 _sel_apply와 같은 방향: 평면 y가 아래로 늘면 화면에서 시계 방향) */
export const turnFootprint = (pts, pivot, ang) => {
  const c = Math.cos(ang), s = Math.sin(ang);
  return pts.map(([x, y]) => { const dx = x - pivot[0], dy = y - pivot[1]; return [pivot[0] + dx * c - dy * s, pivot[1] + dx * s + dy * c]; });
};

// 휴대폰은 Shift가 없으니 빈 곳을 길게 누른 뒤 끌면 사각형으로 고른다.
// 누른 채 거의 안 움직이고 LONG_PRESS_MS가 지나면 go(누른 자리). 그 전에 끌면 화면 돌리기로 보고 취소한다.
export const LONG_PRESS_MS = 450;
export const LONG_PRESS_SLOP_PX = 10;
export function longPress(e, go, { ms = LONG_PRESS_MS, slop = LONG_PRESS_SLOP_PX, timer = setTimeout, clear = clearTimeout } = {}) {
  const from = { clientX: e.clientX, clientY: e.clientY, pointerId: e.pointerId, pointerType: e.pointerType, longPress: true };
  let t = timer(() => { t = null; go(from); }, ms);
  const cancel = () => { if (t != null) clear(t); t = null; };
  const move = (m) => { if (t != null && m.pointerId === from.pointerId && Math.hypot(m.clientX - from.clientX, m.clientY - from.clientY) > slop) cancel(); };
  return { move, cancel, pending: () => t != null };
}
