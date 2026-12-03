// 식기세척기 21개(LG-dishwashers-21-web-20261203) 문 내리기·래크 빼기.
// 전달본 tools/dishwashers/dishwasher-controls.js의 applyDishwasherPose와 같은 규칙: 문은 아래 경첩(DoorHinge)에서 X축으로 앞으로 내려오고,
// 래크(Rack_lower·Rack_upper·Rack_cutlery)는 문이 풀림 각도(rack_unlock_deg) 이상 열렸을 때만 +Z로 travel_m만큼 나온다.
// 각도·이동량은 전달본이 밝힌 시각화 추정값이다 (rigs/<모델>.json). 설치 판정에는 쓰지 않는다
const RAD = Math.PI / 180;
const clamp = (x, a, b) => Math.max(a, Math.min(b, Number(x) || 0));
const approach = (a, b, step) => (a < b ? Math.min(b, a + step) : Math.max(b, a - step));

export function createDishwasherController(root, spec) {
  const door = root.getObjectByName("DoorHinge");
  if (!door) throw new Error("식기세척기 문(DoorHinge)이 모델에 없어요");
  const max = spec.hinges.DoorHinge.max_deg, unlock = spec.rack_unlock_deg;
  const doorRest = door.rotation.x;
  const racks = Object.entries(spec.drawers).flatMap(([id, d]) => {
    const node = root.getObjectByName(id);
    return node ? [{ id, node, rest: node.position.z, travel: d.travel_m }] : [];
  });
  const now = { door: 0, racks: Object.fromEntries(racks.map((r) => [r.id, 0])) };
  const goal = { door: 0, racks: { ...now.racks } };
  const apply = () => {
    door.rotation.x = doorRest + now.door * RAD;
    for (const r of racks) r.node.position.z = r.rest + (now.door >= unlock ? now.racks[r.id] : 0) * r.travel;
  };
  const snap = () => { now.door = goal.door; Object.assign(now.racks, goal.racks); apply(); };
  function setDoor(deg, { animate = false } = {}) {
    goal.door = clamp(deg, 0, max);
    if (goal.door < unlock) for (const id in goal.racks) goal.racks[id] = 0;
    if (!animate) snap();
    return goal.door;
  }
  function setDrawer(id, f, { animate = false } = {}) {
    if (!(id in goal.racks)) throw new Error(`없는 래크: ${id}`);
    goal.racks[id] = goal.door >= unlock ? clamp(f, 0, 1) : 0;
    if (!animate) snap();
    return goal.racks[id];
  }
  // '문 열어 보기': 문을 끝까지 내리고 아래 래크를 뺀다
  function openAll({ animate = false } = {}) {
    setDoor(max, { animate });
    if ("Rack_lower" in goal.racks) goal.racks.Rack_lower = 1;
    if (!animate) snap();
  }
  function closeAll({ animate = false } = {}) {
    for (const id in goal.racks) goal.racks[id] = 0;
    goal.door = 0;
    if (!animate) snap();
  }
  // 열 때는 문 먼저, 닫을 때는 래크가 다 들어간 뒤 문을 올린다
  function update(dt) {
    dt = clamp(dt, 0, 0.05);
    const racksIn = Object.values(now.racks).every((v) => v < 1e-6);
    const doorGoal = goal.door < now.door && !racksIn ? Math.max(goal.door, unlock) : goal.door;
    now.door = approach(now.door, doorGoal, 150 * dt);
    for (const id in now.racks) now.racks[id] = approach(now.racks[id], now.door >= unlock ? goal.racks[id] : 0, 1.6 * dt);
    apply();
  }
  const snapshot = () => ({ door_deg: now.door, racks: { ...now.racks } });
  function dispose() { goal.door = 0; for (const id in goal.racks) goal.racks[id] = 0; snap(); }
  apply();
  return { setDoor, setDrawer, openAll, closeAll, update, snapshot, dispose };
}
