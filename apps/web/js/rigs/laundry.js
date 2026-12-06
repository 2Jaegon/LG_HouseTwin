// 세탁기·건조기 4개(HouseTwin-LG-laundry 2026-12-03 전달본) 문 열기.
// 전달본 tools/laundry/laundry-controls.js의 applyLaundryPose와 같은 규칙: 왼쪽 경첩(DoorHinge)이 Y축으로 -각도만큼 돈다.
// 전달본 파일은 다른 저장소 구조(core.js·세트 구매 화면)를 불러서 그대로 쓰지 못한다.
// 각도는 전달본이 "공식 열린 사진에 맞춘 시각화 추정, 최대각 아님"이라 밝힌 값이다 (rigs/<모델>.json). 설치 판정에는 쓰지 않는다
const RAD = Math.PI / 180;
const clamp = (x, a, b) => Math.max(a, Math.min(b, Number(x) || 0));
const approach = (a, b, step) => (a < b ? Math.min(b, a + step) : Math.max(b, a - step));

export function createLaundryController(root, spec) {
  const door = root.getObjectByName("DoorHinge");
  if (!door) throw new Error("세탁기·건조기 문(DoorHinge)이 모델에 없어요");
  const max = spec.hinges.DoorHinge.max_deg;
  const rest = door.rotation.y;
  let now = 0, goal = 0;
  const apply = () => { door.rotation.y = rest - now * RAD; };
  function setDoor(deg, { animate = false } = {}) {
    goal = clamp(deg, 0, max);
    if (!animate) { now = goal; apply(); }
    return goal;
  }
  const openAll = (o) => { setDoor(max, o); };
  const closeAll = (o) => { setDoor(0, o); };
  function update(dt) {
    now = approach(now, goal, 150 * clamp(dt, 0, 0.05));
    apply();
  }
  const snapshot = () => ({ door_deg: now });
  function dispose() { goal = now = 0; apply(); }
  apply();
  return { setDoor, openAll, closeAll, update, snapshot, dispose };
}
