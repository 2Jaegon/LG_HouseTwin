// 문 열리는 냉장고(LG-fridges-all-handoff-20261202): 모델명 → 전달받은 컨트롤러.
// 컨트롤러 파일은 전달본 그대로 두고(tools/catalog/import_fridge_induction_handoff.mjs가 옮긴다), 화면이 부르는 모양만 여기서 맞춘다.
//   화면이 쓰는 것: setDoor(문 id, 도), openAll/closeAll({animate}), update(초), dispose(), setKnockOn(켬) (노크온 있는 모델만)
// 문 하나짜리(냉동고 A202, 일반냉장고 B053·B103)는 컨트롤러가 setDoor(도)만 받는다. 화면은 문 id를 door_main으로 부른다 (rigs/<모델>.json의 hinges)
// 식기세척기 21개(LG-dishwashers-21-web-20261203)는 문 id DoorHinge 하나와 래크(drawers)를 dishwasher.js가 움직인다
// 김치냉장고 20개(LG-fridges-and-kimchi-47-handoff-20261203)는 GLB 클립으로 움직이는 kimchi.js. 문 id는 rigs/<모델>.json의 nodes 이름 그대로
// 광파오븐 14개(LG-ovens-20-web-20261203-r2)는 문 id OvenDoorHinge 하나와 트레이를 oven.js가 움직인다
// 세탁기·건조기 4개(HouseTwin-LG-laundry 2026-12-03)는 문 id DoorHinge 하나를 laundry.js가 Y축으로 돌린다
// 문 각도·서랍 이동량은 전달본의 화면 재현값이다. 설치 판정에는 쓰지 않는다
import { createG646Controller } from "./g646.js";
import { createM876Controller } from "./m876.js";
import { createP606Controller } from "./p606.js";
import { createA202Controller } from "./a202.js";
import { createB053Controller as createB053S } from "./b053.js";
import { createB053Controller as createB053W } from "./b053-b053w14.js";
import { createB103Controller } from "./b103.js";
import { createFridgeController as createT876 } from "./t876.js";
import { createFridgeController as createD646 } from "./d646.js";
import { createFridgeController as createG031 } from "./g031.js";
import { createFridgeController as createSelected } from "./selected.js";
import { createDishwasherController } from "./dishwasher.js";
import { createKimchiController } from "./kimchi.js";
import { createOvenController } from "./oven.js";
import { createLaundryController } from "./laundry.js";
import { LAUNDRY_R6_SKUS } from "./laundry-r6-models.js";

/** 다시 그릴 때 열어 둔 각도를 되살리다가 순서 조건(바깥 문 먼저 등)에 걸려도 컨트롤러 전체를 잃지 않게 한다 */
const host = (c, setDoor) => ({
  ...c,
  setDoor(id, deg, opts) {
    try { return setDoor(id, deg, opts); } catch (e) { console.warn(`문을 그 각도로 못 열어요: ${id}`, e.message); return null; }
  },
});
const many = (make) => (root, spec) => { const c = make(root, spec); return host(c, (id, deg, o) => c.setDoor(id, deg, o)); };
const oneDoor = (make) => (root, spec) => { const c = make(root, spec); return host(c, (_id, deg, o) => c.setDoor(deg, o)); };

export const RIG_MAKERS = {
  G646GBB341: many(createG646Controller),
  M876GBB582: many(createM876Controller),
  P606GBB092: many(createP606Controller),
  A202S: oneDoor(createA202Controller),
  A202W: oneDoor(createA202Controller),
  B053S14: oneDoor(createB053S),
  B053W14: oneDoor(createB053W),
  B103S14: oneDoor(createB103Controller),
  T876MEE1H1: many(createT876),
  D646GBB041: many(createD646),
  G646GBB031: many(createG031),
  ...Object.fromEntries(["G646GBB021", "G646MEE021", "D646MEE021", "D646SLL041", "H876GBB011", "H876GBB111", "M616GBB0M1", "M876GBB231",
    "Q405MEE131", "Q405MEE133", "S834MEE111", "S836MDS002", "S836MEE022", "T873MEE111", "T876MEE012", "T876MQQ1H1"]
    .map((sku) => [sku, many(createSelected)])),
  ...Object.fromEntries(["DEE6BGE", "DEE6EWE", "DUB61TBE", "DUE1BGL1E", "DUE1BGLE", "DUE4BGE", "DUE4BGL1E", "DUE5BGE", "DUE5BGHE", "DUE5BGL1E",
    "DUE5BGL2E", "DUE5MBL2E", "DUE6BGE", "DUE6BGL1E", "DUE6BGL2E", "DUE6BGL3E", "DUE6BGLE", "DUE6EWL2E", "DUE6GLE", "DUE6GLHE", "DUE6PFL3E"]
    .map((sku) => [sku, oneDoor(createDishwasherController)])),
  ...Object.fromEntries(["K135LW123", "K220S111", "K225MB131", "Z135MEE123", "Z225MEE151", "Z330MEEF11", "Z386GBB221", "Z386GBB281", "Z386GQQ261",
    "Z386MEE241", "Z386MQQ221", "Z386SLL261", "Z386SLL281", "Z386SVV261", "Z386SVV281", "Z484GBB172", "Z484GBB173", "Z490MPSF11",
    "Z495GBB261", "Z495GBB271"]
    .map((sku) => [sku, many(createKimchiController)])),
  ...Object.fromEntries(["MLJ39HW", "MLJ39KR", "MLJ39PR", "MLJ39ER", "MLJ32EWSO", "MLJ32PWSO", "MLJ32HWS", "MLJ32ERS", "MLJ32HRS", "MLJ32MRS",
    "MLJ39EWO", "MLJ39WW", "MLJ39EW", "ML39BW"]
    .map((sku) => [sku, oneDoor(createOvenController)])),
  ...Object.fromEntries(["FX25GAR", "FX25EAR", "RD20ENER", "FG24EN"].map((sku) => [sku, oneDoor(createLaundryController)])),
  ...Object.fromEntries(LAUNDRY_R6_SKUS.map(sku=>[sku,many(createLaundryController)])),
};
