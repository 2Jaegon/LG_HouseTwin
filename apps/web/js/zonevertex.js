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

/** 핀·보유 가전 [{id, xz}] 중 누른 자리에서 tol 안의 가장 가까운 것. 없으면 null */
export function nearestMark(marks, p, tol = 0.3) {
  let best = null, bd = tol;
  for (const m of marks || []) { const d = Math.hypot(m.xz[0] - p[0], m.xz[1] - p[1]); if (d <= bd) { bd = d; best = m; } }
  return best;
}
