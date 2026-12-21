// 창·문 모드 '넣을 창·문' 버튼 그림 (지예 12-22): 벽 한 장에 난 창·문을 비스듬히 본 선 그림.
// Hairline 방식: 채움·글자 없이 선만, 모서리는 둥글게, 밝은 선은 창·문 하나(oi-h), 벽 윤곽(oi-s), 안쪽 접힌 선은 흐리게(oi-c)
const C = Math.cos(Math.PI / 12), S = Math.sin(Math.PI / 12);
const L = 40, H = 26, T = 3; // 벽 길이·높이·두께 (그림 단위)

const P = ([u, d, z]) => [(u + d) * C, (u - d) * S - z]; // 벽 따라 u, 벽 안쪽으로 d, 위로 z
const f = (v) => +v.toFixed(2);
const path = (cls, pts, close = false) => `<path class="${cls}" d="M${pts.map((q) => P(q).map(f).join(" ")).join("L")}${close ? "Z" : ""}"/>`;
const rect = (o, s, w, h, d = 0) => [[o, d, s], [o + w, d, s], [o + w, d, s + h], [o, d, s + h]];

/** 버튼 그림. k: { type: "window" | "door", style, sill(mm), h(mm 또는 "top"), w(mm) } — WIN_PRESETS 한 줄이나 복사한 창·문(opclip) */
export function opIcon(k) {
  const door = k.type === "door";
  const wide = Math.min(1, (k.w || 900) / 3000);
  // 크기는 실제 비율을 따르되 작은 창도 보이게: 폭은 벽 길이의 1/4 ~ 거의 전부, 바닥까지 창은 천장 밑까지
  const w = door ? 13 : Math.max(10, Math.round(34 * wide));
  const sill = door ? 0 : Math.min(15, Math.round((k.sill || 0) / 90));
  const h = door ? 21 : k.h === "top" || !k.sill ? H - 2 - sill : Math.max(6, Math.min(H - 3 - sill, Math.round(k.h / 100)));
  const o = Math.round((L - w) / 2);
  const back = [[o, 0, sill + h], [o, T, sill + h], [o, T, sill], [o + w, T, sill], [o + w, 0, sill]]; // 구멍 안쪽 (보이는 왼쪽 벽면·밑면)
  const parts = [
    path("oi-s", [[0, 0, 0], [L, 0, 0], [L, T, 0], [L, T, H], [0, T, H], [0, 0, H]], true),
    path("oi-c", [[0, 0, H], [L, 0, H], [L, T, H]]),
    path("oi-c", back),
    path("oi-h", rect(o, sill, w, h), true),
  ];
  if (door) { // 문짝이 방 쪽으로 열려 있다. 손잡이는 점 하나
    const a = 1.15, fx = o + w * Math.cos(a), fd = -w * Math.sin(a);
    parts.push(path("oi-h oi-f", [[o, 0, 0], [fx, fd, 0], [fx, fd, h], [o, 0, h]], true)); // 문짝은 뒤 벽 선을 가린다
    const [kx, ky] = P([o + (w - 2) * Math.cos(a), -(w - 2) * Math.sin(a), h * 0.48]);
    parts.push(`<circle class="oi-h" cx="${f(kx)}" cy="${f(ky)}" r=".9"/>`);
  } else { // 유리 안 창틀: 통창은 안쪽 틀 하나, 미닫이는 짝 수만큼 나눈 선 (가운데는 겹친 두 짝)
    const d = T / 2, z0 = sill + 1.2, z1 = sill + h - 1.2;
    const style = k.style || (w >= 20 ? "sliding4" : "sliding2");
    if (style === "fixed") parts.push(path("oi-h", rect(o + 1.2, z0, w - 2.4, z1 - z0, d), true));
    const cuts = style === "sliding4" ? [w / 4, w / 2 - 0.6, w / 2 + 0.6, (3 * w) / 4] : style === "fixed" ? [] : [w / 2 - 0.6, w / 2 + 0.6];
    for (const c of cuts) parts.push(path("oi-h", [[o + c, d, sill], [o + c, d, sill + h]]));
  }
  const pts = [[0, 0, 0], [L, 0, 0], [L, T, 0], [L, T, H], [0, T, H], [0, 0, H], [13.5, -13, 0]].map(P); // 문짝이 나올 자리까지. 모든 버튼이 같은 틀이라 벽이 줄을 맞춘다
  const xs = pts.map((q) => q[0]), ys = pts.map((q) => q[1]), x0 = Math.min(...xs) - 1.5, y0 = Math.min(...ys) - 1.5;
  return `<svg class="op-ic" viewBox="${f(x0)} ${f(y0)} ${f(Math.max(...xs) + 1.5 - x0)} ${f(Math.max(...ys) + 1.5 - y0)}" aria-hidden="true">${parts.join("")}</svg>`;
}
