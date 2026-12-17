// 3D에서 영역 꼭짓점을 끌어 고칠 때 쓰는 계산 (homeinfo.js·remodel.js). 평면 m 좌표 [x, z].
// 순수 계산이라 node 테스트로 본다: tests/web/zonevertex.test.mjs

const MIN_GAP = 0.05;   // 옆 꼭짓점과 이보다 가까우면 겹친 것으로 본다 (m)
const MIN_AREA = 0.05;  // 이보다 좁으면 영역이 아니다 (㎡)

/** 누른 자리 p에서 tol 안에 있는 가장 가까운 꼭짓점 번호. 없으면 -1 */
export function nearestVertex(poly, p, tol = 0.25) {
  let best = -1, bd = tol;
  (poly || []).forEach(([x, z], i) => { const d = Math.hypot(x - p[0], z - p[1]); if (d <= bd) { bd = d; best = i; } });
  return best;
}

const area = (poly) => Math.abs(poly.reduce((a, [x, z], i) => { const [nx, nz] = poly[(i + 1) % poly.length]; return a + x * nz - nx * z; }, 0)) / 2;
const cross = (a, b, c) => (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]);
const crosses = (a, b, c, d) => cross(a, b, c) * cross(a, b, d) < 0 && cross(c, d, a) * cross(c, d, b) < 0;

/** i번 꼭짓점을 p로 옮긴 새 다각형. 변끼리 엇갈리거나, 옆 점과 겹치거나, 넓이가 없어지면 null */
export function moveVertex(poly, i, p) {
  const out = poly.map((q, j) => (j === i ? [p[0], p[1]] : [q[0], q[1]]));
  const n = out.length;
  if (n < 3 || area(out) < MIN_AREA) return null;
  for (const j of [(i + n - 1) % n, (i + 1) % n]) if (Math.hypot(out[j][0] - p[0], out[j][1] - p[1]) < MIN_GAP) return null;
  for (let a = 0; a < n; a++) for (let b = a + 2; b < n; b++) {
    if (a === 0 && b === n - 1) continue; // 맞붙은 변
    if (crosses(out[a], out[(a + 1) % n], out[b], out[(b + 1) % n])) return null;
  }
  return out;
}

/** 다각형이 변끼리 엇갈리지 않고 넓이가 있는지 (옆 점이 MIN_GAP보다 가까워도 안 된다) */
function valid(out) {
  const n = out.length;
  if (n < 3 || area(out) < MIN_AREA) return false;
  for (let a = 0; a < n; a++) if (Math.hypot(out[a][0] - out[(a + 1) % n][0], out[a][1] - out[(a + 1) % n][1]) < MIN_GAP) return false;
  for (let a = 0; a < n; a++) for (let b = a + 2; b < n; b++) {
    if (a === 0 && b === n - 1) continue;
    if (crosses(out[a], out[(a + 1) % n], out[b], out[(b + 1) % n])) return false;
  }
  return true;
}

/** i번 변(i → i+1) 사이에 p를 끼운 새 다각형. 엇갈리면 null */
export function insertVertex(poly, i, p) {
  const out = poly.map((q) => [q[0], q[1]]);
  out.splice(i + 1, 0, [p[0], p[1]]);
  return valid(out) ? out : null;
}

/** i번 꼭짓점을 지운 새 다각형. 셋만 남았거나 지워서 엇갈리면 null */
export function removeVertex(poly, i) {
  if (poly.length <= 3) return null;
  const out = poly.filter((_, j) => j !== i).map((q) => [q[0], q[1]]);
  return valid(out) ? out : null;
}

/** 꼭짓점을 고칠 수 있는 영역인지: 구멍을 다리로 이은 영역(같은 점이 두 번 나옴)은 고치지 않는다 */
export function editable(poly) {
  const seen = new Set();
  for (const [x, z] of poly || []) { const k = `${x.toFixed(4)},${z.toFixed(4)}`; if (seen.has(k)) return false; seen.add(k); }
  return (poly || []).length >= 3;
}

const STRAIGHT = 0.02; // 앞뒤 점을 잇는 줄에서 이만큼 안이면 일직선 위 점 (m)

/** 일직선 위 점(벽 이음매마다 찍힌 점)을 뺀 모서리만. 손잡이와 고친 모양 저장에 쓴다 */
export function corners(poly) {
  let out = (poly || []).map((q) => [q[0], q[1]]);
  for (let k = 0; k < out.length && out.length > 3;) {
    const a = out[(k + out.length - 1) % out.length], b = out[k], c = out[(k + 1) % out.length], L = Math.hypot(c[0] - a[0], c[1] - a[1]);
    const off = L ? Math.abs(cross(a, c, b)) / L : 0, between = (b[0] - a[0]) * (c[0] - a[0]) + (b[1] - a[1]) * (c[1] - a[1]) > 0;
    if (off < STRAIGHT && between) out.splice(k, 1); else k++;
  }
  return out;
}

/** 핀·보유 가전 [{id, xz}] 중 누른 자리에서 tol 안의 가장 가까운 것. 없으면 null */
export function nearestMark(marks, p, tol = 0.3) {
  let best = null, bd = tol;
  for (const m of marks || []) { const d = Math.hypot(m.xz[0] - p[0], m.xz[1] - p[1]); if (d <= bd) { bd = d; best = m; } }
  return best;
}
