import test from "node:test";
import assert from "node:assert/strict";
import { layout } from "../../apps/web/js/cabinet.js";

const cab = { kind: "wall", outer_mm: { w: 600, h: 600, d: 370 }, parts: {}, top_fill_mm: 400 };
test("서버의 천장 부재를 그대로 사용하고 예전 통판을 중복 생성하지 않는다", () => {
  const parts = [
    { name: "ceiling_vent_0", role: "front", box: [-300,600,167,300,618,185], removable: true },
    { name: "ceiling_vent_1", role: "front", box: [-300,982,167,300,1000,185], removable: true },
  ];
  const got = layout({ ...cab, ceiling_finish: { state: "on", parts } }).parts;
  assert.deepEqual(got.filter(p=>p.ceiling_finish).map(({ceiling_finish,...p})=>p), parts);
  assert.equal(got.filter(p=>p.name === "top_fill").length, 0);
});
test("천장 미확인으로 부재가 비면 예전 top_fill 값으로 채우지 않는다", () => {
  const got = layout({ ...cab, ceiling_finish: { state: "need_ceiling", parts: [] } }).parts;
  assert.ok(!got.some(p=>p.name === "top_fill" || p.ceiling_finish));
});
test("이전 저장본 top_fill은 호환하며 기능형 아일랜드는 마감하지 않는다", () => {
  assert.ok(layout(cab).parts.some(p=>p.name === "top_fill"));
  assert.ok(!layout({...cab, parts:{island:true}}).parts.some(p=>p.name === "top_fill"));
});
