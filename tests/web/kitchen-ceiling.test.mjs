import test from "node:test";
import assert from "node:assert/strict";
import { ceilingSurface, ceilingRings } from "../../apps/web/js/ceiling.js";

const polygon_m = [[1,1],[5,1],[5,2],[3,2],[3,4],[1,4]];
const asm = { zone_id:"chosen", zone_polygon_m:polygon_m, runs:[{run_id:"r"}] };
const placements = [{ cab:{ run:{id:"r"}, ceiling_finish:{ceiling:{mm:2800,ok:true,origin:"scan",confirmed:false}}} }];
test("선택 영역의 천장 출처와 실제 높이를 사용하고 전집 천장은 영역만 비운다", () => {
  const s = ceilingSurface(asm, placements);
  assert.deepEqual(s.polygon_m, polygon_m);
  assert.equal(s.height_m, 2.8);
  assert.equal(s.confirmed,false);
  const rings = ceilingRings({x:4,z:3,w:8,d:6},s);
  assert.deepEqual(rings.holes,[polygon_m]);
  assert.deepEqual(rings.outer,[[0,0],[8,0],[8,6],[0,6]]);
});
test("미확인 높이 또는 벽한면 legacy에 영역천장을 만들지 않는다", () => {
  assert.equal(ceilingSurface(asm,[]), null);
  assert.equal(ceilingSurface({runs:asm.runs},placements),null);
});
