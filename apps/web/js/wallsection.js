// 고른 벽 단면: 벽을 방 안에서 앞으로 본 모습(가로 = 벽 시작에서 mm, 세로 = 바닥에서 mm).
// 벽 높이와 문·창 크기·자리는 슬라이더와 mm 칸으로 고치고, 이 그림이 바로 따라 바뀐다. 저장은 편집기(remodel.js)가 한다.
const HEAD_MM = 50;                // 문·창 위로 남기는 벽 (서버 wall_edit.HEAD_GAP)
const OP_MIN = { w: 400, h: 300 }; // 편집기 창 막대와 같다
const WALL_H = [100, 5000];        // 서버 set_wall_height 범위

const r1 = (v) => Math.round(v * 10) / 10;

export const wallHeightLimits = () => [...WALL_H];

/** 문·창 슬라이더 범위 [min, max] mm. 문은 창 아래 높이(sill)가 없다 */
export function opLimits(op, wallHmm, lengthMm) {
  const w = Math.round(op.width_m * 1000), h = Math.round(op.height_m * 1000), sill = Math.round((op.sill_m || 0) * 1000);
  return {
    w: [OP_MIN.w, Math.max(OP_MIN.w, Math.round(lengthMm))],
    h: [OP_MIN.h, Math.max(OP_MIN.h, wallHmm - HEAD_MM - sill)],
    sill: op.type === "window" ? [0, Math.max(0, wallHmm - HEAD_MM - h)] : null,
    off: [0, Math.max(0, Math.round(lengthMm) - w)],
  };
}

/** 단면 SVG. opts: heightMm(그릴 벽 높이), sel(고른 문·창 id), over({id: {w,h,sill,off} mm} 끄는 중인 값), W·H(그림 크기 px) */
export function sectionSvg(w, openings, { heightMm, sel = null, over = {}, W = 296, H = 150 } = {}) {
  const L = Math.hypot(w.end[0] - w.start[0], w.end[1] - w.start[1]) * 1000;
  const top = Math.max(heightMm, ...openings.map((o) => ((o.sill_m || 0) + o.height_m) * 1000 + HEAD_MM), 2400);
  const pad = 6, k = Math.min((W - pad * 2) / L, (H - pad * 2) / top), x0 = (W - L * k) / 2, y0 = H - pad;
  const rect = (x, y, wd, ht, attrs, inner = "") => `<rect ${attrs} x="${r1(x0 + x * k)}" y="${r1(y0 - (y + ht) * k)}" width="${r1(wd * k)}" height="${r1(ht * k)}"${inner ? `>${inner}</rect>` : "/>"}`;
  const ops = openings.map((o) => {
    const v = { w: o.width_m * 1000, h: o.height_m * 1000, sill: (o.sill_m || 0) * 1000, off: o.offset_m * 1000, ...over[o.opening_id] };
    return rect(v.off, v.sill, v.w, v.h, `class="ws-op${o.opening_id === sel ? " on" : ""}" data-op="${o.opening_id}" rx="1.5"`, `<title>${o.type === "door" ? "문" : "창"}</title>`);
  }).join("");
  return `<svg class="ws-svg" viewBox="0 0 ${W} ${H}" width="${W}" height="${H}" role="img" aria-label="고른 벽 단면">`
    + `<line class="ws-floor" x1="0" y1="${y0}" x2="${W}" y2="${y0}"/>`
    + rect(0, 0, L, heightMm, `class="ws-wall"`) + ops + `</svg>`;
}
