// 설치 판정 흐름 (서버 recommender/install_flow.py가 놓은 가전마다 measure = {need, done, stage}를 붙인다)
// 가전 배치 → 1차 판정(모델 치수) → 실측 대상이면 하우니가 알리고 잴 곳을 3D에 띄움 → 잰 값으로 최종 판정 → 구매 검토/보류
// 지예 화면 규칙: 숫자 나열 없이 한 문장.
import { josa } from "./josa.js";

const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

export const STAGE_KO = { hold: "배치 보류", measure: "실측 필요", ready: "구매 검토", final_hold: "구매 보류", consult: "설치 상담" };
const TONE = { hold: "bad", final_hold: "bad", measure: "cond", ready: "ok", consult: "cond" };
const WHY = { in_cab: "가구장 안에 넣는 제품이라", built_in: "빌트인 제품이라", niche: "벽 사이에 들어가는 자리라", tight: "옆이나 위가 바짝 붙는 자리라" };
export const GUIDE_KO = { w_mm: "폭 재기", h_mm: "높이 재기", d_mm: "깊이 재기" };

// 무엇을 재는지: 장 안 가전은 그 장 안쪽, 나머지는 가전 둘레 (벽 앞 자리 실측)
const WHAT = (m) => (m?.need === "in_cab" ? "장 안쪽 폭·높이·깊이를" : "주변 공간을");

/** 단계마다 한 문장. verdict: 그 가전 판정 (잰 뒤 조건부면 확인할 것이 남았다고 한다) */
export function stageLine(m, verdict = null) {
  if (!m) return "";
  if (m.stage === "hold") return "지금 자리에 맞지 않아 배치를 보류했어요. 이유와 대안 제품을 확인해 주세요.";
  if (m.stage === "measure") return `${WHY[m.need] || ""} ${WHAT(m)} 재야 해요. 3D에 표시한 곳을 줄자로 재서 넣어 주세요.`.trim();
  if (m.stage === "final_hold") return "잰 치수로도 맞지 않아 구매를 보류했어요. 설치 상담을 받아 보세요.";
  if (m.stage === "consult") return "잰 치수로도 공식 설치 기준을 다 확인하지 못했어요. 설치 상담을 받아 보세요.";
  if (m.done && verdict === "conditional") return "잰 치수로 들어가지만 확인할 것이 남았어요. 판정 이유를 보고 구매를 검토해 주세요.";
  return m.done ? "잰 치수로 다시 봐도 들어가요. 구매를 검토해 보세요." : "모델 치수로 들어가요. 구매를 검토해 보세요.";
}

/** 판정 기준: 잰 적 있으면 최종(실측 치수), 아니면 1차(모델 치수) */
export const basisKo = (m) => (m?.need && m.done ? "최종 판정 · 잰 치수 기준" : "1차 판정 · 모델 치수 기준");

/** 오른쪽 칸 한 줄 */
export function flowStepHtml(m, verdict = null) {
  if (!m?.stage) return "";
  // 할 일이 있는 단계(실측 필요)만 문장을 보이고, 나머지는 단계 이름 + 기준만 (문장은 마우스를 올리면, 지예 12-17)
  const say = m.stage === "measure";
  return `<div class="flow-step t-${TONE[m.stage]}" data-stage="${esc(m.stage)}"${say ? "" : ` title="${esc(stageLine(m, verdict))}"`}><b>${STAGE_KO[m.stage]}</b>${say ? `<span>${esc(stageLine(m, verdict))}</span>` : ""}<small>${basisKo(m)}</small></div>`;
}

/** 구매 창 한 줄: 무엇을 할 수 있는지 단추 하나 (실측 먼저 · 설치 상담). 구매 검토면 빈 문자열 */
export function orderStepHtml(x) {
  const m = x.measure;
  if (!m || m.stage === "ready" || m.stage === "hold") return ""; // 배치 보류는 기존 '자리 옮기기'
  const id = esc(x.placement_id);
  return m.stage === "measure"
    ? `<button class="btn small order-measure" data-measure="${id}">실측 먼저</button>`
    : `<button class="btn small order-consult" data-consult="${id}">설치 상담</button>`;
}

/** 구매 링크를 보여도 되는지: 실측 대상인데 아직 안 쟀거나 보류면 아직 */
export const canBuy = (x) => !x.measure || x.measure.stage === "ready";

/** 하우니가 알린 것 표시: 같은 장 자리(같은 배치 id)에 다른 제품을 넣으면 다시 알린다 */
export const toldKey = (x) => `${x.placement_id}:${x.sku}`;

/** 새로 실측 대상이 된 가전 (하우니가 한 번만 알린다). seen: 알린 toldKey 모음 */
export function newTargets(placements, seen) {
  return (placements || []).filter((x) => x.measure?.stage === "measure" && !seen.has(toldKey(x)));
}

/** 잴 곳 보기·실측 먼저가 갈 곳: 장 안 가전은 그 장(치수 칸), 나머지는 그 가전(자리 실측 칸) */
export function measureGoal(x) {
  const cab = x?.measure?.cab || x?.in_cab;
  return cab ? { id: cab, cab: true } : { id: x?.placement_id, cab: false };
}

/** 하우니 말: 한 문장 + 잴 곳 보기 */
export function hauniMeasureText(name, m) {
  return `${name}${josa(name, "은")} ${WHY[m.need] || ""} ${WHAT(m)} 재야 해요.`.replace(/\s+/g, " ");
}

/** 설비 경고 (서버 recommender/utility.py warn_lines): 근처에 표시한 콘센트·급수·배수가 없거나 신설 후보뿐일 때 한 줄씩 */
export function utilityWarnHtml(lines) {
  return (lines || []).map((t) => {
    const a = utilityWarnAct(t); // 판에는 짧은 판정과 바로 찍는 단추만, 서버 문장은 툴팁으로 (지예: 사이드바엔 숫자·판정만)
    return a ? `<div class="flow-step t-cond" data-utility-warn><b>설비 확인</b><span title="${esc(t)}. 놓기·판정은 막지 않아요">${esc(a.short)}</span><button type="button" class="chip" data-pin-kind="${a.kind}">${a.label}</button></div>`
      : `<div class="flow-step t-cond" data-utility-warn><b>설비 확인</b><span>${esc(t)}</span></div>`;
  }).join("");
}

const PIN_WORDS = [["콘센트", "power"], ["급수", "water"], ["배수", "drain"]];
/** 설비 경고 한 줄(utility.py warn_lines)의 짧은 판정과 단추: 빠진 설비 첫 종류의 영역·설비 탭을 연다. 설비 말이 없으면 null */
export function utilityWarnAct(line) {
  const t = String(line || ""), hit = PIN_WORDS.filter(([w]) => t.includes(w)).sort((a, b) => t.indexOf(a[0]) - t.indexOf(b[0]));
  if (!hit.length) return null;
  const names = hit.map(([w]) => w).join("·"), cand = t.includes("후보");
  return { kind: hit[0][1], short: cand ? `${names} 신설 필요` : `${names} 표시 없음`, label: `${hit[0][0]} ${cand ? "보기" : "찍기"}` };
}

/** 새로 생긴 설비 경고 (한 번만 알린다). 경고 문장이 바뀌면(콘센트는 찍었는데 급수가 남음 등) 다시 알린다.
 * placements: 배치 목록, objectWarn: {스캔 가구 id: [문장]}, seen: 알린 키 모음 → [{key, id, line}] */
export function newUtilityWarns(placements, objectWarn, seen) {
  const rows = [...(placements || []).map((x) => [x.placement_id, x.utility_warn]), ...Object.entries(objectWarn || {})];
  return rows.filter(([, w]) => w?.length).map(([id, w]) => ({ key: `${id}:${w.join("|")}`, id, line: w[0] })).filter((r) => !seen.has(r.key));
}

/** 3D 위 글자(화면 x·y, 대략 너비 w px)가 서로 겹치면 뒤의 것을 아래로 비킨 y 목록. 레이아웃을 읽지 않는다 (매 프레임 부름) */
export function spreadTags(pts, h = 26) {
  const placed = [];
  return pts.map((p) => {
    let y = p.y;
    // 위에서 아래로 한 번만 검사한다. 옮긴 좌표를 빼서 간격을 다시 재면 소수점 오차로 같은 자리를 반복할 수 있다.
    for (const q of placed) {
      if (Math.abs(p.x - q.x) < (p.w + q.w) / 2 && y > q.y - h && y < q.y + h) y = q.y + h;
    }
    placed.push({ x: p.x, y, w: p.w });
    placed.sort((a, b) => a.y - b.y);
    return y;
  });
}

/** 설비 경고 알림 한 줄. 방금 놓은 제품(placed = {id, text})의 경고면 '놓았어요' 뒤에 붙인다 (알림 칸이 하나라 덮이면 안 놓인 줄 안다) */
export function utilityToast(placed, r, name) {
  return placed?.id === r.id ? `${placed.text} · ${r.line}` : `${name}: ${r.line}`;
}

/** 고른 제품 판정 카드용: 자리 판정(pose-check)은 공간만 보니, 저장된 배치의 설비 핀 없음(설치 불가, utility_missing)을 얹는다.
 * 핀을 찍으면 서버가 이 이유를 떼므로 그때는 r 그대로 */
export function withUtility(r, x) {
  const u = (x?.reasons || []).find((q) => q.code === "utility_missing");
  return u && r ? { ...r, verdict: "no_fit", reasons: [...(r.reasons || []), u] } : r;
}
