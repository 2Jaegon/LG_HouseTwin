// 가구 밀착·충돌 막기 (docs/specs/collide.md). 서버 recommender/collide.py와 같은 계산이다 (tests/unit/test_collide.py가 견준다).
// 상자 = {id, xz: [x, y], yaw, w, d, y0, y1}. 폭 축 u = (sin yaw, -cos yaw), 깊이 축 v = (cos yaw, sin yaw) — snap.js와 같다.
//  - 맞닿음은 겹침이 아니다. 높이가 안 겹치면(상부장 ↔ 하부장) 평면에서 겹쳐도 된다.
//  - 처음부터 겹쳐 있던 것은 빼낼 수는 있고 더 넣을 수는 없다.
//  - 막히면 그 자리에서 맞닿은 면을 따라 남은 만큼 미끄러진다 (한 번).
//  - 문·트인 곳은 벽이 아니다 (그 위 윗벽만 막는다). 막힌 자리와 포인터가 많이 벌어지면 벽 너머로 넘긴다 (moveThrough).
import { passable } from "./walk.js";
import { roomOutline } from "./symbols.js";

export const EPS_M = 1e-6, STEP_M = 0.01;
export const CONTACT_M = 2e-4; // 옮길 때 이 깊이까지는 막지 않는다 (저장할 때 0.1 mm로 반올림한 자리. collide.py와 같은 값)
const JOIN_M = 0.005; // 바닥 테두리: 이만큼 어긋난 벽 끝은 이어진 것으로 본다 (옮긴 벽은 mm 반올림이라 1 mm 안쪽으로 어긋난다)
/** 식탁과 의자는 서로 막지 않는다: 의자는 식탁 밑으로, 식탁은 밑에 넣은 의자 위로 (서버 recommender/collide.tucks와 같다) */
export const tucks = (a, b) => (a === "table" && b === "chair") || (a === "chair" && b === "table");
const GAP_M = 1e-5; // 막혀 멈출 때는 이만큼 덜 가서 선다 (판정 pose.overlaps가 맞닿음으로 보게)
const WALL_SLACK_M = 0.002; // 집에 원래 있던 가구가 벽에 이만큼 걸치는 것은 막지 않는다 (도면·스캔 자리의 mm 반올림)
const MAX_STEPS = 4000, BISECT = 40, WALL_H_M = 100;

const axes = (yaw) => [[Math.sin(yaw), -Math.cos(yaw)], [Math.cos(yaw), Math.sin(yaw)]];
const r12 = (x) => Math.round(x * 1e12) / 1e12 + 0; // +0: -0을 0으로

/** 본체 밖으로 그린 만큼 (m): front 손잡이·스펙보다 깊은 모델, top 천장 마감판·수전, left·right */
export const envOf = (x) => { const e = x.env_m || {}; return { front: Number(e.front || 0), top: Number(e.top || 0), left: Number(e.left || 0), right: Number(e.right || 0) }; };
/** 밑면·윗면 높이. base_m = 놓는 면, drop_m = 몸통이 그 면 아래로 들어간 깊이 (상판에 묻힌 빌트인 인덕션). 화면 모델과 같은 상자.
 *  outer면 본체 위로 나온 부재(env_m.top)까지 */
export const span = (x, outer = false) => {
  const y0 = Number(x.base_m || 0) - Number(x.drop_m || 0);
  return [y0, y0 + Number(x.size_m[1]) + (outer ? envOf(x).top : 0)];
};
/** 겹침은 화면에 그린 외곽으로 본다: 본체 + 손잡이·마감판·수전(env_m). 등은 그대로, 앞으로만 는다 (서버 collide.body와 같다) */
export const body = (x) => {
  const [w, , d] = x.size_m, [y0, y1] = span(x, true), e = envOf(x);
  const [[ux, uy], [vx, vy]] = axes(Number(x.yaw_rad)), du = (e.right - e.left) / 2, dv = e.front / 2;
  return { id: x.placement_id, xz: [Number(x.center_xz[0]) + ux * du + vx * dv, Number(x.center_xz[1]) + uy * du + vy * dv], yaw: Number(x.yaw_rad),
    w: Number(w) + e.left + e.right, d: Number(d) + e.front, y0, y1 };
};
/** 벽 → 막는 상자들. 지나다니는 문 자리(openings)는 비우고 그 위 윗벽만 남긴다. 같은 벽 토막은 key로 가린다 */
const wallBodies = (wl, openings) => {
  const [sx, sy] = wl.start, [ex, ey] = wl.end, dx = ex - sx, dy = ey - sy, L = Math.hypot(dx, dy);
  if (L < 1e-6) return [];
  const out = [];
  const piece = (u0, u1, y0) => {
    if (u1 - u0 <= EPS_M) return;
    const m = (u0 + u1) / 2 / L;
    out.push({ id: wl.wall_id, key: `${wl.wall_id}#${out.length}`, xz: [sx + dx * m, sy + dy * m], yaw: Math.atan2(dy, dx) + Math.PI / 2,
      w: u1 - u0, d: Number(wl.thickness_m || 0.1), y0, y1: WALL_H_M });
  };
  const holes = openings.filter((o) => o.wall_id === wl.wall_id && passable(o)).sort((a, b) => a.offset_m - b.offset_m);
  let u = 0;
  for (const o of holes) {
    const u0 = Math.max(u, Number(o.offset_m)), u1 = Math.min(L, Number(o.offset_m) + Number(o.width_m));
    if (u1 - u0 <= EPS_M) continue;
    piece(u, u0, 0);
    piece(u0, u1, Number(o.sill_m || 0) + Number(o.height_m));
    u = u1;
  }
  piece(u, L, 0);
  return out;
};
// 스캔 가구는 3D에서 -yaw로 돌려 그린다 (폭 = 3D x축) → 배치 yaw로는 +90°
const objectBody = (o) => {
  const bb = o.bbox_m, p = o.position;
  return { id: o.object_id, xz: [Number(p[0]), Number(p[2])], yaw: Number(o.yaw_rad || 0) + Math.PI / 2, w: Number(bb.w), d: Number(bb.d), y0: Number(p[1]) - bb.h / 2, y1: Number(p[1]) + bb.h / 2 };
};

/** 끄는 것(movers)이 부딪힐 수 있는 상자들. 빼는 규칙은 collide.py bodies_from과 같다 */
export function bodiesFrom(placements, walls, objects, movers, { flat = [], hidden = [], slot_hosts = [], scan_hosts = [], openings = [] } = {}) {
  const move = new Set(movers), byId = new Map(placements.map((x) => [x.placement_id, x]));
  const linked = new Set();
  for (const i of movers) { const m = byId.get(i); if (m) for (const k of ["on", "in_cab", "host_of"]) if (m[k]) linked.add(m[k]); }
  const gone = new Set(hidden), flats = new Set(flat), hosts = new Set(slot_hosts), scans = new Set(scan_hosts);
  const out = [];
  for (const x of placements) {
    const i = x.placement_id;
    if (move.has(i) || linked.has(i) || !x.size_m || flats.has(x.sku) || x.in_cab) continue;
    if (move.has(x.on) || move.has(x.host_of)) continue;
    if (hosts.has(x.sku)) continue;
    out.push(body(x));
  }
  for (const wl of walls) { if (!gone.has(wl.wall_id)) out.push(...wallBodies(wl, openings)); }
  for (const o of objects) { if (gone.has(o.object_id) || (hosts.size && scans.has(o.object_id))) continue; out.push(objectBody(o)); }
  return out;
}

/** 집에 원래 있던 가구를 옮길 때: 벽 상자를 사방 m만큼 얇게 본다 (칸에 꼭 맞는 붙박이장이 mm 반올림만으로 옆벽에 걸리지 않게) */
export const thinWalls = (obstacles, m = WALL_SLACK_M) => obstacles.map((o) => (o.key ? { ...o, w: Math.max(0, o.w - 2 * m), d: Math.max(0, o.d - 2 * m) } : o));

/** a가 b에 들어간 깊이와 b → a 방향. 음수면 떨어져 있다. 높이가 안 겹치면 [-1, null] */
export function penetration(a, b) {
  if (Math.min(a.y1, b.y1) - Math.max(a.y0, b.y0) <= EPS_M) return [-1, null];
  const [ua, va] = axes(a.yaw), [ub, vb] = axes(b.yaw);
  const dx = a.xz[0] - b.xz[0], dy = a.xz[1] - b.xz[1];
  let best = Infinity, normal = null;
  for (const ax of [ua, va, ub, vb]) {
    const ra = (a.w / 2) * Math.abs(ua[0] * ax[0] + ua[1] * ax[1]) + (a.d / 2) * Math.abs(va[0] * ax[0] + va[1] * ax[1]);
    const rb = (b.w / 2) * Math.abs(ub[0] * ax[0] + ub[1] * ax[1]) + (b.d / 2) * Math.abs(vb[0] * ax[0] + vb[1] * ax[1]);
    const dist = dx * ax[0] + dy * ax[1], ov = ra + rb - Math.abs(dist);
    if (ov < best) { best = ov; normal = dist >= 0 ? [ax[0], ax[1]] : [-ax[0], -ax[1]]; }
  }
  return [best, normal];
}

const at = (b, dx, dy) => ({ ...b, xz: [b.xz[0] + dx, b.xz[1] + dy] });

function near(movers, delta, obstacles) {
  const L = Math.hypot(delta[0], delta[1]), out = [];
  for (const o of obstacles) {
    const ro = Math.hypot(o.w, o.d) / 2;
    for (const m of movers) {
      const rm = Math.hypot(m.w, m.d) / 2, mid = [m.xz[0] + delta[0] / 2, m.xz[1] + delta[1] / 2];
      if (Math.hypot(mid[0] - o.xz[0], mid[1] - o.xz[1]) <= rm + ro + L / 2 + 1e-6) { out.push(o); break; }
    }
  }
  return out;
}

function firstHit(movers, base, obstacles, dx, dy, stop = false, slack = 0) {
  for (const m of movers) for (const o of obstacles) {
    const [pen] = penetration(at(m, dx, dy), o);
    const was = base.get(m.id + "\u0000" + (o.key || o.id));
    if (pen > (stop ? was - GAP_M : Math.max(was + EPS_M, slack))) return [m, o]; // 겹친 만큼 더해 주면 조금씩 밀어 파고든다
  }
  return null;
}

function run(movers, delta, obstacles, base, slack = 0) {
  const L = Math.hypot(delta[0], delta[1]);
  if (L < 1e-9) return [[0, 0], null];
  const n = Math.min(MAX_STEPS, Math.max(1, Math.ceil(L / STEP_M)));
  let lo = 0;
  for (let i = 1; i <= n; i++) {
    const t = i / n;
    let hit = firstHit(movers, base, obstacles, delta[0] * t, delta[1] * t, false, slack);
    if (hit) {
      let hi = t;
      for (let k = 0; k < BISECT; k++) {
        const mid = (lo + hi) / 2, h2 = firstHit(movers, base, obstacles, delta[0] * mid, delta[1] * mid, true);
        if (h2) { hi = mid; hit = h2; } else lo = mid;
      }
      return [[delta[0] * lo, delta[1] * lo], hit];
    }
    lo = t;
  }
  return [[delta[0], delta[1]], null];
}

/** movers를 delta만큼 옮길 때 실제로 갈 수 있는 이동 {delta, hit, by, normal} */
function obstacleSweep(movers, delta, obstacles) {
  delta = [Number(delta[0]), Number(delta[1])];
  const obs = near(movers, delta, obstacles), base = new Map();
  for (const m of movers) for (const o of obs) base.set(m.id + "\u0000" + (o.key || o.id), Math.max(0, penetration(m, o)[0]));
  let [[dx, dy], hit] = run(movers, delta, obs, base);
  if (!hit) return { delta: [r12(dx), r12(dy)], hit: null, by: null, normal: null };
  const [m, o] = hit;
  const tOver = 1e-4 / Math.max(Math.hypot(delta[0], delta[1]), 1e-9);
  const [, n] = penetration(at(m, dx + delta[0] * tOver, dy + delta[1] * tOver), o);
  if (n) {
    const rx = delta[0] - dx, ry = delta[1] - dy, along = rx * n[0] + ry * n[1];
    const tx = rx - along * n[0], ty = ry - along * n[1];
    if (Math.hypot(tx, ty) > 1e-6) {
      const [[sx, sy]] = run(movers.map((mm) => at(mm, dx, dy)), [tx, ty], obs, base);
      dx += sx; dy += sy;
    }
  }
  // 반올림만큼 빠듯한 틈 어귀에서 선 것이면 CONTACT_M까지 봐주고 끝까지 간다. 옆 장에 밀어 붙인 것(목표 코앞에서 선 것)은 닿기 전에 선 그대로
  if (Math.hypot(delta[0] - dx, delta[1] - dy) > 1e-3 && !run(movers, delta, obs, base, CONTACT_M)[1]) return { delta: [r12(delta[0]), r12(delta[1])], hit: null, by: null, normal: null };
  return { delta: [r12(dx), r12(dy)], hit: o.id, by: m.id, normal: n ? [r12(n[0]), r12(n[1])] : null };
}

/** 선택한 주방이 아닌 집 전체의 실제 바닥 합집합. 닫힌 실제 벽 외곽만 fallback으로 쓴다. */
export function floorsFrom(room) {
  const floors=(room?.floors || []).filter(f=>f?.length>=3);
  if(floors.length) return floors;
  if(room?.floor?.length>=3) return [room.floor];
  const outline=roomOutline(room?.walls || [],JOIN_M) || roomOutline(room?.walls || []);
  return outline ? [outline] : [];
}
const cross=(a,b)=>a[0]*b[1]-a[1]*b[0];
const edges=(p)=>p.map((a,i)=>[a,p[(i+1)%p.length]]);
function cuts(a,b,c,d) {
  const u=[b[0]-a[0],b[1]-a[1]],v=[d[0]-c[0],d[1]-c[1]],ca=[c[0]-a[0],c[1]-a[1]],den=cross(u,v);
  if(Math.abs(den)<1e-12) {
    if(Math.abs(cross(ca,u))>1e-10) return [];
    const n=u[0]**2+u[1]**2 || 1e-12;
    const [lo,hi]=[c,d].map(p=>((p[0]-a[0])*u[0]+(p[1]-a[1])*u[1])/n).sort((x,y)=>x-y);
    return Math.max(0,lo)<=Math.min(1,hi) ? [Math.max(0,lo),Math.min(1,hi)] : [];
  }
  const t=cross(ca,v)/den,s=cross(ca,u)/den;
  return t>=-1e-10&&t<=1+1e-10&&s>=-1e-10&&s<=1+1e-10 ? [Math.max(0,Math.min(1,t))] : [];
}
function inside(p,poly,tol=EPS_M) {
  let result=false;
  for(const [a,b] of edges(poly)) {
    const dx=b[0]-a[0],dy=b[1]-a[1],t=Math.max(0,Math.min(1,((p[0]-a[0])*dx+(p[1]-a[1])*dy)/(dx*dx+dy*dy || 1e-12)));
    if(Math.hypot(p[0]-a[0]-t*dx,p[1]-a[1]-t*dy)<=tol) return true;
    if((a[1]>p[1])!==(b[1]>p[1]) && p[0]<a[0]+dx*(p[1]-a[1])/dy) result=!result;
  }
  return result;
}
function pieces(a,b,es) {
  const ts=[...new Set([0,1,...es.flatMap(([c,d])=>cuts(a,b,c,d))])].sort((x,y)=>x-y),out=[];
  for(let i=1;i<ts.length;i++) if(ts[i]-ts[i-1]>1e-12) {
    const t=(ts[i]+ts[i-1])/2;out.push([a[0]+(b[0]-a[0])*t,a[1]+(b[1]-a[1])*t]);
  }
  return out;
}
function inFloors(poly,floors) {
  if(!floors.length) return true;
  const covered=p=>floors.some(f=>inside(p,f)),es=floors.flatMap(edges);
  for(const f of floors) if(poly.every(p=>inside(p,f))&&edges(poly).every(([a,b])=>pieces(a,b,edges(f)).every(p=>inside(p,f)))) return true;
  if(!poly.every(covered)) return false;
  if(edges(poly).some(([a,b])=>pieces(a,b,es).some(p=>!covered(p)))) return false;
  for(const [a,b] of es) {
    if(Math.max(a[0],b[0])<Math.min(...poly.map(p=>p[0]))-EPS_M||Math.min(a[0],b[0])>Math.max(...poly.map(p=>p[0]))+EPS_M||
       Math.max(a[1],b[1])<Math.min(...poly.map(p=>p[1]))-EPS_M||Math.min(a[1],b[1])>Math.max(...poly.map(p=>p[1]))+EPS_M) continue;
    const dx=b[0]-a[0],dy=b[1]-a[1],len=Math.hypot(dx,dy);
    if(len<1e-12) continue;
    for(const p of pieces(a,b,[...es,...edges(poly)])) for(const sign of [-1,1]) {
      const q=[p[0]-dy/len*EPS_M*4*sign,p[1]+dx/len*EPS_M*4*sign];
      if(inside(q,poly,0)&&!covered(q)) return false;
    }
  }
  return true;
}
function corners(m) {
  const [u,v]=axes(m.yaw);
  return [[-1,-1],[1,-1],[1,1],[-1,1]].map(([a,b])=>[m.xz[0]+u[0]*m.w/2*a+v[0]*m.d/2*b,m.xz[1]+u[1]*m.w/2*a+v[1]*m.d/2*b]);
}
/** 높이와 관계없이 회전한 표시 외곽 전체가 집 바닥 안인지. */
export function fitsFloor(movers,delta,floors=[]) {
  return movers.every(m=>inFloors(corners(at(m,...delta)),floors));
}
function hull(points) {
  const pts=[...new Map(points.map(p=>[p.join(','),p])).values()].sort((a,b)=>a[0]-b[0]||a[1]-b[1]);
  const half=seq=>{const out=[];for(const p of seq){while(out.length>1){const a=out.at(-2),b=out.at(-1);if(cross([b[0]-a[0],b[1]-a[1]],[p[0]-b[0],p[1]-b[1]])>0)break;out.pop();}out.push(p);}return out;};
  return [...half(pts).slice(0,-1),...half([...pts].reverse()).slice(0,-1)];
}
function floorSweep(movers,delta,floors) {
  if(!floors.length) return null;
  for(const m of movers) if(!fitsFloor([m],[0,0],floors)&&!fitsFloor([m],delta,floors))
    return {delta:[0,0],hit:'__floor__',by:m.id,normal:null};
  const es=floors.flatMap(edges),starts=movers.map(m=>{
    let entry=0;
    if(!fitsFloor([m],[0,0],floors)) {
      const cs=corners(m),ts=[...new Set([0,1,...cs.flatMap(p=>es.flatMap(([a,b])=>cuts(p,[p[0]+delta[0],p[1]+delta[1]],a,b))),
        ...floors.flatMap(f=>f.flatMap(p=>edges(cs).flatMap(([a,b])=>cuts(p,[p[0]-delta[0],p[1]-delta[1]],a,b))))])].sort((a,b)=>a-b);
      entry=1;
      for(let i=1;i<ts.length;i++) if(fitsFloor([m],delta.map(d=>d*(ts[i-1]+ts[i])/2),floors)){entry=ts[i-1];break;}
    }
    return [m,entry];
  });
  const memberValid=(m,entry,t)=>t<entry||inFloors(hull([...corners(at(m,delta[0]*entry,delta[1]*entry)),...corners(at(m,delta[0]*t,delta[1]*t))]),floors);
  const valid=t=>starts.every(([m,entry])=>memberValid(m,entry,t));
  if(valid(1)) return null;
  let lo=0,hi=1;
  for(let i=0;i<BISECT;i++){const mid=(lo+hi)/2;if(valid(mid))lo=mid;else hi=mid;}
  const t=Math.max(0,lo-GAP_M/Math.max(Math.hypot(...delta),GAP_M));
  const failed=(starts.find(([m,entry])=>!memberValid(m,entry,hi)) || starts[0])[0];
  return {delta:delta.map(d=>r12(d*t)),hit:'__floor__',by:failed.id,normal:null};
}
/** 벽·가구 충돌과 집 바닥 외곽 중 먼저 닿는 곳에서 멈춘다. */
export function sweep(movers,delta,obstacles,{floors=[]}={}) {
  const boundary=floorSweep(movers,delta,floors),limited=boundary?.delta || delta;
  const result=obstacleSweep(movers,limited,obstacles),clipped=floorSweep(movers,result.delta,floors);
  return clipped || (boundary&&!result.hit ? boundary : result);
}

// ---- 벽 넘어가기 (지예, 2026-12-08). 화면에서만 쓴다: 서버는 도착 자리만 다시 본다 (check "end") ----
export const PASS_WALL_M = 0.5; // 막힌 자리와 포인터가 이만큼 넘게 벌어지면 벽 너머로 넘긴다
const PASS_STEP_M = 0.02, PASS_WALL_T_M = 0.4; // 건너편 빈 자리를 찾는 간격, 포인터 너머로 더 찾는 벽 두께

/** 벽 가운데 줄 [[시작, 끝]]. 문은 닫힌 것으로 본다. 양 끝은 두께 반만큼 늘여 모서리 틈을 메우고, 세운 벽(decor:wall)도 넣는다 */
export function wallLines(walls, hidden = [], placements = []) {
  const gone = new Set(hidden);
  const built = placements.filter((p) => p.sku === "decor:wall" && p.size_m).map((p) => {
    const [[ux, uy]] = axes(Number(p.yaw_rad)), h = p.size_m[0] / 2, [x, y] = p.center_xz;
    return { start: [x - ux * h, y - uy * h], end: [x + ux * h, y + uy * h], thickness_m: p.size_m[2] };
  });
  return [...walls.filter((w) => !gone.has(w.wall_id)), ...built].map(({ start: a, end: b, thickness_m: t }) => {
    const dx = b[0] - a[0], dy = b[1] - a[1], L = Math.hypot(dx, dy) || 1, k = (t || 0.1) / 2 / L;
    return [[a[0] - dx * k, a[1] - dy * k], [b[0] + dx * k, b[1] + dy * k]];
  });
}

/** p에서 d 쪽으로 간 거리(d의 배수)와 선분 [a, b]가 만나는 곳. 안 만나면 null */
function meet(p, d, [a, b]) {
  const ex = b[0] - a[0], ey = b[1] - a[1], den = d[0] * ey - d[1] * ex;
  if (Math.abs(den) < 1e-12) return null;
  const t = ((a[0] - p[0]) * ey - (a[1] - p[1]) * ex) / den, u = ((a[0] - p[0]) * d[1] - (a[1] - p[1]) * d[0]) / den;
  return u >= 0 && u <= 1 && t >= 0 ? t : null;
}
const crosses = (p, q, lines) => lines.some((l) => { const t = meet(p, [q[0] - p[0], q[1] - p[1]], l); return t !== null && t <= 1; });
/** 집 안: 8방향으로 그은 선이 모두 벽에 닿는다 */
const indoors = (p, lines) => Array.from({ length: 8 }, (_, i) => [Math.cos((i * Math.PI) / 4), Math.sin((i * Math.PI) / 4)])
  .every((d) => lines.some((l) => meet(p, d, l) !== null));

/** sweep처럼 옮기되, 벽에 막혀 선 자리와 포인터(want)가 PASS_WALL_M 넘게 벌어지고 그 사이에 벽이 있으면 벽 너머로 넘긴다.
 *  넘어갈 자리는 목표(delta), 아니면 포인터 쪽의 첫 빈 자리: 집 안이고, 아무것도 안 겹치고, 지금 선 자리보다 포인터에 가깝다.
 *  그런 자리가 없으면(벽 너머가 집 밖) 벽에 붙은 채로 둔다. delta·want는 movers 자리에서 잰 이동, movers[0]이 끄는 것.
 *  search: false(벽에 건 것)면 목표 자리만 본다. 벽에서 뜬 자리로는 보내지 않는다 */
export function moveThrough(movers, delta, want, obstacles, lines, { search = true, floors = [] } = {}) {
  const r = sweep(movers, delta, obstacles, {floors}), stop = r.delta, lead = movers[0].xz;
  if(r.hit==='__floor__') return r; // 도면 밖 목표를 다른 방으로 넘기지 않는다.
  const gap = (d) => Math.hypot(want[0] - d[0], want[1] - d[1]), far = gap(stop);
  const from = [lead[0] + stop[0], lead[1] + stop[1]];
  const beyond = (d) => crosses(from, [lead[0] + d[0], lead[1] + d[1]], lines);
  if (far <= PASS_WALL_M || !beyond(want)) return r;
  const free = (d) => fitsFloor(movers,d,floors) && !floorSweep(movers,d,floors) && gap(d) < far && beyond(d) && movers.every((m) => {
    const b = at(m, d[0], d[1]);
    return indoors(b.xz, lines) && obstacles.every((o) => penetration(b, o)[0] <= EPS_M);
  });
  let spot = free(delta) ? delta : null;
  const reach = far + Math.max(...movers.map((m) => Math.hypot(m.w, m.d))) + PASS_WALL_T_M;
  for (let s = PASS_STEP_M; search && !spot && s <= reach; s += PASS_STEP_M) {
    const d = [stop[0] + ((want[0] - stop[0]) * s) / far, stop[1] + ((want[1] - stop[1]) * s) / far];
    if (free(d)) spot = d;
  }
  if (!spot) return r;
  // 빈 자리를 간격으로 찾았으니 목표 쪽으로 마저 붙인다 (벽 면에 딱)
  const rest = sweep(movers.map((m) => at(m, spot[0], spot[1])), [delta[0] - spot[0], delta[1] - spot[1]], obstacles, {floors});
  return { delta: [r12(spot[0] + rest.delta[0]), r12(spot[1] + rest.delta[1])], hit: null, by: null, normal: null };
}
