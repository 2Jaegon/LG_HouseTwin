// 창·문 복사·붙여넣기와 고른 창·문 정보 (지예 12-17). 창·문 모드(remodel.js opCard)가 쓴다.
// 복사: 고른 창·문의 크기·종류·여는 방식(문 디자인까지)을 기억 → 붙여넣기: 든 채 벽을 따라오다 누른 자리에 같은 것을 넣는다
import { wallTopMm } from "./wallmove.js";
import { OP_KO } from "./doorfit.js";

const mmText = (v) => Math.round(v).toLocaleString("ko-KR");
const MM = (m) => Math.round(m * 1000);
// room3d.js openingLook·WIDE_DOOR_M·WIDE_WINDOW_M과 같은 기준 (3D 모듈은 three를 불러 여기서 못 쓴다)
const WIDE_DOOR_M = 3.2, WIDE_WINDOW_M = 2.4;

/** 창·문 하나와 (문이면) 단 문 디자인을 붙여넣을 것으로 */
export function copyOpening(o, install = null) {
  // 포켓형은 벽 속 포켓 자리를 그 벽에서 다시 재야 해서 디자인은 옮기지 않는다 (기본 문으로 들어간다)
  const d = install && o.type === "door" && install.operation !== "pocket" ? { door_id: install.door_id, face: install.face, operation: install.operation, open_to: install.open_to ?? null, hinge: install.hinge ?? null } : null;
  return { type: o.type === "door" ? "door" : "window", w: MM(o.width_m), h: MM(o.height_m), sill: o.type === "door" ? 0 : MM(o.sill_m || 0),
    style: o.style || null, operation: o.operation || "swing", hinge: o.hinge || null, swing: o.swing || null, design: d };
}

/** 벽 w에 붙일 크기 mm. 벽보다 넓으면 벽에 맞추고(30 cm 남김), 천장을 넘으면 낮춘다 */
export function clipSize(c, w) {
  const room = Math.floor((Math.hypot(w.end[0] - w.start[0], w.end[1] - w.start[1]) - 0.3) * 100) * 10, top = wallTopMm(w);
  return { w: Math.min(c.w, room), sill: c.sill, h: Math.min(c.h, top - c.sill), style: c.style, name: c.type === "door" ? "문" : "창" };
}

/** POST walls/{id}/openings 몸통 */
export function clipBody(c, g, off) {
  const body = { type: c.type, width_m: g.w / 1000, height_m: g.h / 1000 };
  if (c.type === "door") Object.assign(body, { operation: c.operation }, c.hinge ? { hinge: c.hinge } : {}, c.swing ? { swing: c.swing } : {});
  else Object.assign(body, { sill_m: g.sill / 1000 }, c.style ? { style: c.style } : {});
  if (off != null) body.offset_m = off;
  return body;
}

export const clipLabel = (c) => `붙여넣기 · ${c.type === "door" ? "문" : "창"} ${mmText(c.w)}×${mmText(c.h)}`;

/** 고른 창·문이 어떤 것인지 [이름, 값] 줄들. install = 단 문 디자인, modelName(id) = 문 디자인 이름 */
export function openingInfo(o, install = null, modelName = () => null) {
  const size = `폭 ${mmText(MM(o.width_m))} · 높이 ${mmText(MM(o.height_m))}${o.type === "door" ? "" : ` · 창 아래 ${mmText(MM(o.sill_m || 0))}`} mm`;
  if (o.type === "door") {
    const how = install ? OP_KO[install.operation] || install.operation : o.operation === "sliding" ? "미닫이" : o.hinge === "both" ? "양개 여닫이" : "여닫이";
    const name = install && modelName(install.door_id);
    return [["여는 방식", how], ["디자인", install ? `${install.door_id}${name ? ` ${name}` : ""}` : "기본 문"], ["크기", size]];
  }
  const floor = (o.sill_m || 0) < 0.4 && o.height_m >= 1.7;
  const four = o.style ? o.style === "sliding4" : o.width_m >= (floor ? WIDE_DOOR_M : WIDE_WINDOW_M);
  const look = o.style === "fixed" ? "고정창·통창" : `${floor ? "바닥까지 미닫이" : "미닫이 창"} ${four ? 4 : 2}짝`;
  return [["종류", o.style ? look : `${look} (크기대로)`], ["크기", size]];
}
