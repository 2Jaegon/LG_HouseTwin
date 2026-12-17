// 3D 위에 떠서 물건을 따라다니는 막대가 화면 구석에 떠 있는 단추·카드(하우니·구매·설치·미니맵 등)와 겹치면 그 위로 올린 top.
// box는 {left, right, top, height}, obstacles는 {left, right, top, bottom} (같은 좌표계). 가장 아래 것부터 본다.
export function liftAbove(box, obstacles, gap = 8) {
  let top = box.top;
  for (const o of [...obstacles].sort((a, b) => b.top - a.top))
    if (box.left < o.right && box.right > o.left && top < o.bottom + gap && top + box.height + gap > o.top) top = o.top - gap - box.height;
  return top;
}
