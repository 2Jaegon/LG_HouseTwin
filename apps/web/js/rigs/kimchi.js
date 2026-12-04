// 김치냉장고 20개(LG-fridges-and-kimchi-47-handoff-20261203): 전달받은 kimchi-controller.js를 화면이 부르는 모양으로 맞춘다.
// 전달본 컨트롤러는 GLB 클립(<노드>_open)을 0~1로 감아 문·뚜껑·서랍을 움직인다 (set(노드, 0..1), all, reset, dispose)
// 화면이 쓰는 것: setDoor(문 id, 도), setDrawer(서랍 id, 0~1), openAll/closeAll({animate}), update(초), dispose()
// '문 열어 보기'는 문·뚜껑을 끝까지, 서랍을 끝까지 뺀다. 각도·이동량 중 공식 값이 아닌 것은 전달본 시각화 임시값이다 (rigs/<모델>.json)
import { createKimchiController as createRaw } from "./kimchi-controller.js";

const approach = (a, b, step) => (a < b ? Math.min(b, a + step) : Math.max(b, a - step));

export function createKimchiController(root, spec) {
  const c = createRaw(root, spec.clips || [], spec);
  const names = Object.keys(spec.nodes);
  const goal = Object.fromEntries(names.map((n) => [n, 0]));
  const maxDeg = (n) => spec.nodes[n].max_deg || 90;
  const snap = () => { for (const n of names) c.set(n, goal[n]); };
  function setDoor(id, deg, { animate = false } = {}) {
    if (!(id in goal)) throw new Error(`없는 문: ${id}`);
    goal[id] = Math.max(0, Math.min(1, (Number(deg) || 0) / maxDeg(id)));
    if (!animate) c.set(id, goal[id]);
    return goal[id] * maxDeg(id);
  }
  // 서랍 하나만 빼기(0~1). 김치냉장고 서랍은 앞으로 빼는 서랍이라 문 조건이 없다
  function setDrawer(id, f, { animate = false } = {}) {
    if (spec.nodes[id]?.kind !== "translation") throw new Error(`없는 서랍: ${id}`);
    goal[id] = Math.max(0, Math.min(1, Number(f) || 0));
    if (!animate) c.set(id, goal[id]);
    return goal[id];
  }
  function openAll({ animate = false } = {}) { for (const n of names) goal[n] = 1; if (!animate) snap(); }
  function closeAll({ animate = false } = {}) { for (const n of names) goal[n] = 0; if (!animate) snap(); }
  // 1초 남짓에 끝까지 열리고 닫힌다
  function update(dt) {
    dt = Math.max(0, Math.min(0.05, Number(dt) || 0));
    for (const n of names) if (c.values[n] !== goal[n]) c.set(n, approach(c.values[n], goal[n], 0.9 * dt));
  }
  return { setDoor, setDrawer, openAll, closeAll, update, snapshot: () => ({ ...c.values }), dispose: () => c.dispose() };
}
