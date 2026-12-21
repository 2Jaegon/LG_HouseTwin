// 선택된 한 주방 영역의 천장. m 좌표를 사용하고 스캔/확인 상태를 그대로 전달한다.
export function ceilingSurface(asm, placements = []) {
  const poly = asm?.zone_polygon_m;
  if (!asm?.zone_id || !Array.isArray(poly) || poly.length < 3 || poly.some(p=>p.length!==2 || !p.every(Number.isFinite))) return null;
  const runs = new Set((asm.runs || []).map(r=>r.run_id));
  const ceilings = placements.filter(p=>runs.has(p.cab?.run?.id)).map(p=>p.cab?.ceiling_finish?.ceiling);
  if (!ceilings.length || ceilings.some(c=>!c?.ok || !Number.isFinite(c.mm) || c.mm <= 0)) return null;
  const c = ceilings.reduce((a,b)=>a.mm < b.mm ? a : b);
  return {zone_id:asm.zone_id,polygon_m:poly.map(p=>[...p]),height_m:c.mm/1000,
    origin:ceilings.some(c=>c.origin==="scan") ? "scan" : c.origin||"unknown",confirmed:ceilings.every(c=>c.confirmed)};
}

export function ceilingRings(bounds, surface) {
  const {x,z,w,d} = bounds;
  return {outer:[[x-w/2,z-d/2],[x+w/2,z-d/2],[x+w/2,z+d/2],[x-w/2,z+d/2]],
    holes:surface ? [surface.polygon_m] : []};
}

export function ceilingGeometry(THREE, outer, holes = []) {
  const points = ring=>ring.map(([x,z])=>new THREE.Vector2(x,-z));
  const shape = new THREE.Shape(points(outer));
  for (const ring of holes) shape.holes.push(new THREE.Path(points(ring)));
  const geometry = new THREE.ShapeGeometry(shape);
  geometry.rotateX(-Math.PI/2);
  return geometry;
}

// 집 천장 높이는 벽 고치기 > 천장 한 곳에서만 고친다 (지예 12-22). 조명·커튼·맞춤장 판은 이 한 줄과 바꾸러 가는 단추만
const CEIL_SRC = { measured: "실측", reported: "직접 입력", scan: "스캔", mixed: "스캔·실측" };
export const CEIL_TIP = "천장 높이는 벽 고치기 > 천장에서 바꿔요. 조명·커튼·맞춤장 천장 마감이 모두 이 값을 써요";
/** GET /ceiling 의 base → "천장 2,600 mm · 스캔 (확인 전)" */
export function ceilingLine(base) {
  if (!(base?.mm > 0)) return "천장 높이 모름";
  return `천장 ${Math.round(base.mm).toLocaleString("ko-KR")} mm · ${CEIL_SRC[base.src] || "스캔"}${base.confirmed ? "" : " (확인 전)"}`;
}
