// 맞춤장 추가 부품·검사 공간 (팀원 키트 1단계, 개발용 데모). three.js 없이 계산과 패널 글만 만든다.
// 좌표 변환·붙일 수 있는 장 검사는 서버(recommender/cab_addons.py)가 한다. 여기서는 서버가 준 장 좌표(mm)를 그대로 쓴다.
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const m = (v) => +(v / 1000).toFixed(6);

/** 부품 재질 → 미리보기 색 (장 마감과 따로: 부품은 고객이 고르는 마감이 아니다) */
export const ADDON_HEX = { steel: "#B9BDC1", wood: "#D8C3A0", white: "#F2F1EC", black: "#2B2B2B", brass: "#B08D57" };
/** 검사 공간 종류 → 표시 색. 빈 자리라서 반투명 상자로만 보인다 */
export const VOLUME_HEX = { service: "#2F7BD6", airflow: "#27A7A0", utility: "#8A5BD1", appliance_opening: "#7A7F87", operation: "#E08A1E",
  mechanism: "#E08A1E", heat_steam: "#D9483B", structure: "#5E6B3A", cutout_template: "#C2409A" };
export const VOLUME_KO = { service: "손 넣는 자리", airflow: "통풍 경로", utility: "배관·배선 자리", appliance_opening: "가전 자리", operation: "움직이는 자리",
  mechanism: "움직이는 자리", heat_steam: "열·김 자리", structure: "지지 구조", cutout_template: "타공 자리" };

/** 움직임 t(0~1) → 옮길 양. 길이는 m. 서랍은 {offset}, 문짝·회전선반은 {pivot, axis, angle(rad)} */
export function motionAt(motion, t) {
  const k = Math.min(1, Math.max(0, +t || 0));
  if (motion.type === "translation") return { type: "translation", offset: motion.axis.map((a) => m(a * motion.travel_mm * k)) };
  return { type: "rotation", pivot: motion.pivot_mm.map(m), axis: [...motion.axis], angle: (motion.angle_deg * Math.PI / 180) * k };
}

/** 이 움직임에 딸려 움직이는 메시인지: 그 부품의 가동 그룹, 그리고 같이 움직이기로 한 기존 부재(서랍 앞판·손잡이) */
export function movesWith(motion, userData = {}) {
  if (userData.addon) return userData.addon === motion.addon_id && userData.addonGroup === motion.group;
  return !!userData.cabPart && (motion.with || []).includes(userData.cabPart);
}

/** 관(원통): 두 끝점(mm) → 가운데·길이·반지름(m)과 방향 */
export function cylinderPose(cyl) {
  const d = cyl.b.map((v, i) => v - cyl.a[i]), len = Math.hypot(...d) || 1;
  return { center: cyl.a.map((v, i) => m((v + cyl.b[i]) / 2)), length: m(len), radius: m(cyl.r), dir: d.map((v) => +(v / len).toFixed(6)) };
}

/** 장 패널의 개발용 칸. 붙일 수 있는 부품이 없거나, 서버에서 꺼져 있고 붙인 것도 없으면 빈 문자열 */
export function addonPanelHtml({ cab, catalog, view = {} }) {
  const on = new Set((cab?.addons || []).map((a) => a.addon));
  const list = (catalog?.addons || []).filter((a) => a.hosts.includes(cab?.kind));
  if (!list.length || (!catalog?.enabled && !on.size)) return "";
  const rows = list.map((a) => `<label class="ad-row"><input type="checkbox" data-ad-toggle="${esc(a.id)}"${on.has(a.id) ? " checked" : ""}${catalog.enabled ? "" : " disabled"}> ${esc(a.title)}${a.moves ? " <small>움직임</small>" : ""}</label>`).join("");
  const vols = cab.reserved_volumes || [], kinds = [...new Set(vols.map((v) => v.kind))];
  const viewRow = !on.size ? "" : `<div class="ad-view">
    <label><input type="checkbox" data-ad-volumes${view.volumes ? " checked" : ""}> 검사 공간 보기 <small>검사 공간 ${vols.length}곳</small></label>
    ${(cab.addon_motions || []).length ? `<label><input type="checkbox" data-ad-open${view.open ? " checked" : ""}> 움직임 보기</label>` : ""}
    ${view.volumes ? `<p class="ad-legend">${kinds.map((k) => `<span><i style="background:${VOLUME_HEX[k]}"></i>${esc(VOLUME_KO[k] || k)}</span>`).join("")}</p>` : ""}</div>`;
  const notes = (cab.addon_notes || []).map((n) => `<p class="hint-sm ad-note">${esc(n)}</p>`).join("");
  return `<details class="ad-box"${on.size ? " open" : ""}><summary>추가 부품 (개발용 데모)</summary>
    <p class="hint-sm">${esc(catalog.note || "검사용 데모 치수예요.")} 구매 목록에 들어가지 않아요.${catalog.enabled ? "" : " 지금 서버에서는 붙이기가 꺼져 있어요."}</p>
    ${rows}${viewRow}${notes}</details>`;
}
