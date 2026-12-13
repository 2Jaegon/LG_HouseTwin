import test from "node:test";
import assert from "node:assert/strict";
import { ceilingSurface, ceilingRings, ceilingGeometry } from "../../apps/web/js/ceiling.js";
import * as THREE from "../../apps/web/vendor/three/three.module.min.js";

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
  assert.equal(ceilingSurface(asm,[...placements,{cab:{run:{id:"r"},ceiling_finish:{ceiling:{mm:null,ok:false}}}}]),null);
});
test("THREE 실제 천장 삼각형은 오목영역을 가로지르지 않고 전집 천장에서 같은 면적을 뺀다", () => {
  const surface = ceilingSurface(asm,placements);
  const rings = ceilingRings({x:4,z:3,w:8,d:6},surface);
  const area = geo=> {
    const p = geo.getAttribute("position"), idx = geo.index.array;
    let sum = 0;
    for(let i=0;i<idx.length;i+=3) {
      const [a,b,c]=[idx[i],idx[i+1],idx[i+2]].map(j=>[p.getX(j),p.getZ(j)]);
      sum+=Math.abs((b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0]))/2;
    }
    return sum;
  };
  assert.equal(area(ceilingGeometry(THREE,polygon_m)),8);
  assert.equal(area(ceilingGeometry(THREE,rings.outer,rings.holes)),40);
});
