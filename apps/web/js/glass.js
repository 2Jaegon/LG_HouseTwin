// 제품 모델의 유리(냉장고 칸막이·김치통·노크온 창)를 가볍게 그린다.
// 투과(transmission) 재질이 하나라도 보이면 three.js가 매 장 장면 전체를 한 번 더 그리고,
// 양면 반투명 재질은 앞뒷면을 따로 그리며 매 장 재질을 두 번씩 다시 맞춘다.
// 들고 옮기는 동안(매 장 그림) 내장 그래픽에서 한 장 52 ms → 17 ms (2026-12-11 UHD 770 실측)
const DOUBLE_SIDE = 2; // THREE.DoubleSide (노드 시험에서도 three 없이 쓰려고 숫자로)

export function cheapGlass(root) {
  const seen = new Set();
  root.traverse((o) => {
    if (!o.material) return;
    for (const m of [].concat(o.material)) {
      if (seen.has(m)) continue;
      seen.add(m);
      if (m.transmission > 0) {
        if (!m.transparent) { m.transparent = true; m.opacity = Math.min(m.opacity, 1 - 0.65 * m.transmission); }
        m.transmission = 0;
      }
      if (m.transparent && m.side === DOUBLE_SIDE) m.forceSinglePass = true;
    }
  });
  return root;
}
