// 도면에서 스캔 자리 찾기 결과(floorplan.match)를 화면 말과 요청으로 바꾼다.
// 자리를 찾고 고르는 계산은 서버가 한다 (worker/plan_match.py, docs/specs/plan-match.md). 여기는 문장과 모양만.

/** 화면이 보는 상태: found 확정 · unsure 한 곳이지만 확인 필요 · ambiguous 비슷한 곳 여럿 · none 없음 · manual 사람이 직접 맞춤 */
export function matchState(view) {
  const pl = view?.place, m = view?.match;
  if (pl?.found && pl.auto === false) return "manual";
  if (m?.status) return m.status;
  return pl?.found ? "found" : "none";
}

/** 짚어서 찾기는 치수가 적힌 도면에서만 된다 (서버도 같은 조건으로 막는다) */
export const canTap = (view) => view?.scale_from === "dimensions";

/** 번호로 보여 줄 후보: 둘 이상일 때만 */
export const shownCandidates = (match) => ((match?.candidates || []).length >= 2 ? match.candidates : []);

/** 화면을 열거나 다시 찾은 직후 골라져 있는 번호: 번호를 보여 줄 때는 1번이 놓여 있다 (서버가 좋은 순서로 준다).
 *  사람이 직접 맞췄거나 확정한 자리는 후보가 아니다 */
export const startPick = (state, match) => (shownCandidates(match).length && state !== "manual" && state !== "found" ? 0 : null);

/** 번호 동그라미를 그릴 자리 (도면 m). 스캔 가운데에 그리되, 가운데가 gap 안으로 겹치는 후보끼리는
 *  (같은 곳에 방향만 다른 자리) 첫 후보 가운데를 사이에 두고 번호 차례로 옆으로 나란히 놓는다 */
export function badgeSpots(cands, gap) {
  const groups = [];
  cands.forEach((c, i) => {
    const g = groups.find((h) => Math.hypot(h.at[0] - c.center[0], h.at[1] - c.center[1]) < gap);
    if (g) g.ids.push(i); else groups.push({ at: c.center, ids: [i] });
  });
  const out = [];
  const r6 = (v) => Math.round(v * 1e6) / 1e6;
  for (const g of groups) g.ids.forEach((i, j) => { out[i] = [r6(g.at[0] + (j - (g.ids.length - 1) / 2) * gap), g.at[1]]; });
  return out;
}

/** 후보 하나를 화면 자리로. 저장은 '이 자리로 맞추기'를 눌러야 된다 */
export const placeOf = (c) => ({ rot_deg: c.rot_deg, scale: c.scale, tx: c.tx, ty: c.ty, found: true, auto: false });

/** 도면에서 짚은 점 (도면 좌표 m) → 다시 찾기 요청. 반경은 서버 기본값을 쓴다 */
export const tapBody = (p) => ({ at: [Math.round(p[0] * 1000) / 1000, Math.round(p[1] * 1000) / 1000] });

const TAP = "'스캔한 곳 짚기'";
const SAVE = "'이 자리로 맞추기'";

/** 맞추기 화면 맨 위 한 문장. 하는 중인 일(찾는 중·짚는 중·옮기는 중)이 상태보다 먼저다.
 *  state: matchState 값, n: 남은 자리 수, shown: 번호로 보여 준 후보 수 (확인 필요인데 둘 이상이면 한 곳에서 방향만 못 가린 것), tap: 짚기 버튼이 있는 도면인가, picked: 고른 후보 (0부터) */
export function matchSay({ state, n = 0, shown = n, tap = false, dirty = false, tapping = false, working = false, picked = null, unchecked = false }) {
  if (working) return "스캔한 곳을 도면에서 찾고 있어요";
  if (tapping) return "도면에서 스캔한 곳 가운데쯤을 눌러 주세요";
  if (dirty && picked != null) return `${picked + 1}번 자리예요. 맞으면 ${SAVE}를, 아니면 다른 번호를 눌러 주세요`;
  if (dirty) return `빨간 선이 도면 벽선에 겹치면 ${SAVE}를 눌러 주세요`;
  if (state === "found") return "스캔한 곳을 도면에서 찾았어요. 자리가 다르면 빨간 평면을 끌어 옮겨 주세요";
  if (state === "manual") return "직접 맞춘 자리예요. 다르면 빨간 평면을 끌어 옮겨 주세요";
  if (state === "unsure" && shown >= 2) return `스캔한 곳이 여기로 보여요. 맞으면 ${SAVE}를, 방향이나 자리가 다르면 다른 번호를 눌러 주세요`;
  if (state === "unsure") return `스캔한 곳이 여기로 보여요. 맞으면 ${SAVE}를${tap ? `, 다르면 ${TAP}를` : ""} 눌러 주세요`;
  const size = unchecked ? ". 도면 치수를 확인하지 못했어요. 스캔과 크기가 다르면 네모 손잡이로 크기도 맞춰 주세요" : "";
  if (state === "ambiguous") {
    const many = n > shown ? "여러 곳" : `${n}곳`;
    return `비슷한 자리가 ${many}이에요. 번호를 눌러 맞는 자리를 고르거나${tap ? ` ${TAP}로 도면에서 스캔한 곳을 눌러 주세요` : " 빨간 평면을 끌어 놓아 주세요"}${size}`;
  }
  return (tap ? `스캔한 곳을 도면에서 찾지 못했어요. ${TAP}로 스캔한 곳을 누르거나 빨간 평면을 끌어 놓아 주세요`
    : "스캔한 곳을 도면에서 찾지 못했어요. 빨간 평면을 끌어 스캔한 자리에 놓아 주세요") + size;
}

/** 도면을 올린 뒤 알림 한 문장: 자리를 정하지 못해 3D가 스캔 그대로일 때 */
export function missSentence(match, unchecked = false) {
  const size = unchecked ? ". 도면 치수를 확인하지 못했어요. 스캔과 크기가 다르면 그 창에서 크기도 맞춰 주세요" : "";
  if (match?.status === "ambiguous") return `스캔한 곳과 비슷한 자리가 여러 곳이에요. '도면에 맞추기'에서 맞는 자리를 골라 주세요${size}`;
  return `스캔한 곳을 도면에서 찾지 못했어요. '도면에 맞추기'에서 자리를 놓아 주세요${size}`;
}

/** 치수가 적힌 도면인데 숫자를 그림 눈금과 맞춰 보지 못했다 (AI가 그림 전체를 보고 어림한 좌표). 이 표시가 없던 때 올린 도면은 믿는다 */
export function dimsUnchecked(v) {
  return v?.scale_from === "dimensions" && v?.dims_checked === false;
}

/** 맞추기 화면에 크기 손잡이를 보일지: 치수 없는 도면과 치수를 확인하지 못한 도면 */
export function canResize(v) {
  return v?.scale_from !== "dimensions" || dimsUnchecked(v);
}

/** 합친 결과 문장 끝에 붙일 크기 안내. 크기를 스캔에 맞췄을 때만 (applied.size가 없던 때는 치수 없는 도면이 그랬다) */
export function sizeNote(fp) {
  const size = fp?.applied?.size ?? (fp?.scale_from === "dimensions" ? "plan" : "scan");
  if (size !== "scan") return "";
  return fp?.scale_from === "dimensions" ? ". 도면 치수를 확인하지 못해 크기는 스캔에 맞췄어요" : ". 도면에 치수가 없어 크기는 스캔에 맞췄어요";
}
