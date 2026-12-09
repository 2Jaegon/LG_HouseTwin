// v2 가구 문·서랍 (catalog.json의 motions). 문서: docs/furniture-v2.md
// 전달본 furniture-controls.js setDoorOpen과 같은 규칙: hinge는 노드 rotation[axis], slide는 노드 position[axis]를
// closed에서 open까지 열린 정도만큼 옮긴다. 아래 경첩 플랩 문(pivot "bottom_flap")은 부모 Door_XX_axis를 미리 돌려 두어
// 노드의 로컬 Y가 가구 X축과 같다 (worldAxis "X") → 같은 rotation.y로 앞으로 젖혀진다.
// 화면이 부르는 모양은 rigs/handoff.js 컨트롤러와 같다 (setDoor·setDrawer·openAll·closeAll·update·dispose). 판정에는 쓰지 않는다
const DEG = 180 / Math.PI;
const SPEED = 1.6; // 열린 정도(0~1)가 1초에 바뀌는 양: 끝까지 0.6초쯤
const clamp01 = (x) => Math.max(0, Math.min(1, Number(x) || 0));

// 서랍: 앞으로(z) 빼는 slide. 옆으로(x) 미는 slide는 미닫이 문
const isDrawer = (m) => m.type === "slide" && String(m.axis).toUpperCase() === "Z";

/** 부위 이름: Door_00 → 문 1 (플랩 문 1), Sliding_upper_0 → 위 미닫이 문 1, Lower_drawer_0 → 아래 서랍 1 */
function labelOf(m) {
  const n = /(\d+)$/.exec(m.node), num = n ? Number(n[1]) + 1 : "";
  if (/^Door_/i.test(m.node)) return `${m.pivot === "bottom_flap" ? "플랩 문" : "문"} ${num}`.trim();
  const level = /upper/i.test(m.node) ? "위 " : /lower/i.test(m.node) ? "아래 " : "";
  if (isDrawer(m)) return `${level}서랍 ${num}`.trim();
  if (m.type === "slide") return `${level}미닫이 문 ${num}`.trim();
  return m.node;
}

/** motions → 문 열어 보기 부위 목록 (rigs/parts.js driveRig이 받는 모양). 경첩 문은 °, 미닫이·서랍은 0~1 */
export function f2Parts(motions = []) {
  const stops = (max) => [{ key: "closed", value: 0 }, { key: "mid", value: max / 2 }, { key: "full", value: max }];
  return motions.map((m) => {
    if (isDrawer(m)) {
      return { id: m.node, kind: "drawer", label: labelOf(m), max: 1, official: false, officialMm: null, door: null, needDeg: 0, parent: null, needFrac: 0, stops: stops(1) };
    }
    const max = m.type === "hinge" ? Math.round(Math.abs(m.open - m.closed) * DEG) : 1;
    return { id: m.node, kind: "door", label: labelOf(m), max, official: false, officialDeg: null, stops: stops(max) };
  });
}

/** 배치 하나의 컨트롤러. root = 그 배치의 모델 (노드 이름 그대로). 모델에 없는 노드는 건너뛴다 */
export function createF2Controller(root, motions = []) {
  const parts = f2Parts(motions);
  const items = motions.map((m, i) => {
    const node = root.getObjectByName(m.node);
    if (!node) return null;
    const axis = String(m.axis || "Y").toLowerCase();
    const prop = m.type === "slide" ? "position" : "rotation";
    return { m, node, axis, prop, rest: node[prop][axis] - Number(m.closed || 0), max: parts[i].max, now: 0, goal: 0 };
  }).filter(Boolean);
  const byNode = new Map(items.map((it) => [it.m.node, it]));
  const apply = (it) => { it.node[it.prop][it.axis] = it.rest + Number(it.m.closed || 0) + (it.m.open - it.m.closed) * it.now; };
  const move = (id, frac, animate) => {
    const it = byNode.get(id);
    if (!it) return null;
    it.goal = clamp01(frac);
    if (!animate) { it.now = it.goal; apply(it); }
    return it.goal;
  };
  // 경첩 문은 °(0~최대각), 미닫이 문은 0~1을 받는다. 돌려주는 값도 같은 단위
  function setDoor(id, value, { animate = false } = {}) {
    const it = byNode.get(id);
    if (!it || isDrawer(it.m)) return null;
    const f = move(id, it.max > 1 ? Number(value) / it.max : value, animate);
    return f == null ? null : f * it.max;
  }
  const setDrawer = (id, frac, { animate = false } = {}) => (byNode.get(id) && isDrawer(byNode.get(id).m) ? move(id, frac, animate) : null);
  const all = (f, o = {}) => { for (const it of items) if (!isDrawer(it.m)) move(it.m.node, f, o.animate); };
  function update(dt) {
    const step = SPEED * Math.max(0, Math.min(0.05, dt));
    for (const it of items) {
      if (it.now === it.goal) continue;
      it.now = it.now < it.goal ? Math.min(it.goal, it.now + step) : Math.max(it.goal, it.now - step);
      apply(it);
    }
  }
  function dispose() { for (const it of items) { it.now = it.goal = 0; apply(it); } }
  return { setDoor, setDrawer, openAll: (o) => all(1, o), closeAll: (o) => all(0, o), update, dispose, snapshot: () => Object.fromEntries(items.map((it) => [it.m.node, it.now])) };
}
