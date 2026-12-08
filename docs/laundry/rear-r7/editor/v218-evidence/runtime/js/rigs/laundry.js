// R6 세탁기·건조기·원바디 워시타워의 문 열기. 각도는 시각화 추정이며 설치 판정에 쓰지 않는다.
// 전달본 tools/laundry/laundry-controls.js의 applyLaundryPose와 같은 규칙: 왼쪽 경첩(DoorHinge)이 Y축으로 -각도만큼 돈다.
// 전달본 파일은 다른 저장소 구조(core.js·세트 구매 화면)를 불러서 그대로 쓰지 못한다.
// 각도는 전달본이 "공식 열린 사진에 맞춘 시각화 추정, 최대각 아님"이라 밝힌 값이다 (rigs/<모델>.json). 설치 판정에는 쓰지 않는다
const RAD = Math.PI / 180;
const clamp = (x, a, b) => Math.max(a, Math.min(b, Number(x) || 0));
const approach = (a, b, step) => (a < b ? Math.min(b, a + step) : Math.max(b, a - step));

export function createLaundryController(root, spec) {
  const ids=Object.keys(spec.hinges||{}),doors=new Map();
  if(!ids.length)throw new Error('세탁 제품의 문 사양이 없어요');
  for(const id of ids){
    const node=root.getObjectByName(id);
    if(!node)throw new Error(`세탁 제품 문(${id})이 모델에 없어요`);
    const max=spec.hinges[id].max_deg;
    if(!Number.isFinite(max)||max<=0)throw new Error(`${id}: 표시용 문 각도 확인 필요`);
    doors.set(id,{node,max,rest:node.rotation.y,now:0,goal:0});
  }
  const apply=door=>{door.node.rotation.y=door.rest-door.now*RAD;};
  function setDoor(id,deg,options={}) {
    if(typeof id!=='string'){options=deg||{};deg=id;id=ids[0];}
    const door=doors.get(id);
    if(!door)throw new Error(`모르는 문: ${id}`);
    door.goal=clamp(deg,0,door.max);
    if(!options.animate){door.now=door.goal;apply(door);}
    return door.goal;
  }
  const openAll = options => {for(const [id,door] of doors)setDoor(id,door.max,options);};
  const closeAll = options => {for(const id of ids)setDoor(id,0,options);};
  function update(dt) {
    for(const door of doors.values()){door.now=approach(door.now,door.goal,150*clamp(dt,0,.05));apply(door);}
  }
  const snapshot = () => ids.length===1?{door_deg:doors.get(ids[0]).now}:{doors:Object.fromEntries([...doors].map(([id,door])=>[id,door.now]))};
  function dispose() {for(const door of doors.values()){door.goal=door.now=0;apply(door);}}
  for(const door of doors.values())apply(door);
  return { setDoor, openAll, closeAll, update, snapshot, dispose };
}
