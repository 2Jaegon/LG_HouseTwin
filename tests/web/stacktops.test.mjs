import test from "node:test";
import assert from "node:assert/strict";
import { placementTops, topAt } from "../../apps/web/js/stacktops.js";

const H = Math.PI / 2;
const cab = { placement_id: "cab", sku: "decor:cab_base", center_xz: [2, 1], yaw_rad: H, size_m: [1.2, 0.9, 0.6] };

test("맞춤 하부장 위를 지나가면 장 윗면 높이로 올라간다", () => {
  assert.equal(topAt(placementTops([cab]), [2.5, 1.2]), 0.9);
  assert.equal(topAt(placementTops([cab]), [2.7, 1]), 0); // 장 밖은 바닥
});

test("들고 있는 자기 자신과 받침이 아닌 것·너무 높은 장은 받침이 아니다", () => {
  const fridge = { placement_id: "f", sku: "F873", center_xz: [0, 0], yaw_rad: H, size_m: [0.9, 1.8, 0.9] };
  const tall = { ...cab, placement_id: "t", size_m: [1.2, 2.1, 0.6] };
  assert.equal(topAt(placementTops([cab], "cab"), [2, 1]), 0);
  assert.equal(topAt(placementTops([fridge, tall]), [0, 0]), 0);
  assert.equal(topAt(placementTops([tall]), [2, 1]), 0);
});

test("위에 걸어 둔 장은 걸린 높이만큼 윗면이 높다 (서버처럼 base_m + 높이)", () => {
  const raised = { ...cab, base_m: 0.1 };
  assert.equal(topAt(placementTops([raised]), [2, 1]), 1);
});

test("식기세척기 위로 이어진 상판도 받침이다", () => {
  const dw = { placement_id: "dw", sku: "DW", center_xz: [0, 0], yaw_rad: H, size_m: [0.6, 0.82, 0.6],
    slot: { look: "basecab", top_m: 0.85, left_m: 0, right_m: 0.6, depth_m: 0.6, off_m: 0 } };
  const tops = placementTops([dw]);
  assert.equal(topAt(tops, [0.5, 0]), 0.85); // 오른쪽으로 이어진 상판 위
  assert.equal(tops[0].id, "dw");
  assert.equal(topAt(placementTops([{ ...dw, slot: { ...dw.slot, look: "tallcab" } }]), [0, 0]), 0);
});
