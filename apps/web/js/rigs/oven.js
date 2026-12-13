// 광파오븐 14개(LG-ovens-20-web-20261203-r2) 문 내리기·트레이 빼기.
// 전달본 tools/ovens/oven-controls.js의 applyOvenPose와 같은 규칙: 문(OvenDoorHinge)은 아래 경첩에서 X축으로 앞으로 내려오고,
// 트레이(OvenTray)는 문이 85° 이상 열렸을 때만 앞(+Z)으로 0.2 m 나온다. 사진 기반 미리보기 값이라 설치 판정에 쓰지 않는다 (rigs/<모델>.json)
const RAD = Math.PI / 180;
const clamp = (x, a, b) => Math.max(a, Math.min(b, Number(x) || 0));
const approach = (a, b, step) => (a < b ? Math.min(b, a + step) : Math.max(b, a - step));

export function createOvenController(root, spec) {
  const door = root.getObjectByName("OvenDoorHinge");
  if (!door) throw new Error("오븐 문(OvenDoorHinge)이 모델에 없어요");
  const max = spec.hinges.OvenDoorHinge.max_deg, rest = door.rotation.x;
  const t = spec.tray, tray = t && root.getObjectByName(t.node), trayZ = tray ? tray.position.z : 0;
  const now = { door: 0, tray: 0 }, goal = { door: 0, tray: 0 };
  const apply = () => {
    door.rotation.x = rest + now.door * RAD;
    if (tray) tray.position.z = trayZ + (now.door >= t.min_door_deg ? now.tray : 0) * t.travel_m;
  };
  const snap = () => { Object.assign(now, goal); apply(); };
  function setDoor(deg, { animate = false } = {}) {
    goal.door = clamp(deg, 0, max);
    if (tray && goal.door < t.min_door_deg) goal.tray = 0;
    if (!animate) snap();
    return goal.door;
  }
  // 트레이 하나만 빼기(0~1): 문이 min_door_deg 넘게 열려 있어야 한다. 넣기(0)는 언제나 된다
  function setDrawer(id, f, { animate = false } = {}) {
    if (!tray || id !== t.node) throw new Error(`없는 트레이: ${id}`);
    const v = clamp(f, 0, 1);
    if (v > 0 && goal.door < t.min_door_deg) throw new Error("문을 먼저 내려 주세요");
    goal.tray = v;
    if (!animate) snap();
    return v;
  }
  // '문 열어 보기': 문을 끝까지 내리고 트레이를 뺀다
  function openAll({ animate = false } = {}) { goal.door = max; goal.tray = tray ? 1 : 0; if (!animate) snap(); }
  function closeAll({ animate = false } = {}) { goal.door = 0; goal.tray = 0; if (!animate) snap(); }
  // 열 때는 문 먼저, 닫을 때는 트레이가 들어간 뒤 문을 올린다
  function update(dt) {
    dt = clamp(dt, 0, 0.05);
    const doorGoal = goal.door < now.door && now.tray > 1e-6 ? Math.max(goal.door, t.min_door_deg) : goal.door;
    now.door = approach(now.door, doorGoal, 150 * dt);
    now.tray = approach(now.tray, tray && now.door >= t.min_door_deg ? goal.tray : 0, 2 * dt);
    apply();
  }
  function dispose() { Object.assign(goal, { door: 0, tray: 0 }); snap(); }
  apply();
  return { setDoor, setDrawer, openAll, closeAll, update, snapshot: () => ({ door_deg: now.door, tray: now.tray }), dispose };
}
