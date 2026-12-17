// 설치 판정 흐름 (서버 recommender/install_flow.py가 놓은 가전마다 measure = {need, done, stage}를 붙인다)
// 가전 배치 → 1차 판정(모델 치수) → 실측 대상이면 하우니가 알리고 잴 곳을 3D에 띄움 → 잰 값으로 최종 판정 → 구매 검토/보류
// 지예 화면 규칙: 숫자 나열 없이 한 문장.
import { josa } from "./josa.js";

const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

export const STAGE_KO = { hold: "배치 보류", measure: "실측 필요", ready: "구매 검토", final_hold: "구매 보류" };
const TONE = { hold: "bad", final_hold: "bad", measure: "cond", ready: "ok" };
const WHY = { in_cab: "가구장 안에 넣는 제품이라", built_in: "빌트인 제품이라", niche: "벽 사이에 들어가는 자리라", tight: "옆이나 위가 바짝 붙는 자리라" };
export const GUIDE_KO = { w_mm: "폭 재기", h_mm: "높이 재기", d_mm: "깊이 재기" };

/** 단계마다 한 문장 */
export function stageLine(m) {
  if (!m) return "";
  if (m.stage === "hold") return "지금 자리에 맞지 않아 배치를 보류했어요. 이유와 대안 제품을 확인해 주세요.";
  if (m.stage === "measure") return `${WHY[m.need] || ""} 주변 공간을 재야 해요. 3D에 표시한 곳을 줄자로 재서 넣어 주세요.`.trim();
  if (m.stage === "final_hold") return "잰 치수로도 맞지 않아 구매를 보류했어요. 설치 상담을 받아 보세요.";
  return m.done ? "잰 치수로 다시 봐도 들어가요. 구매를 검토해 보세요." : "모델 치수로 들어가요. 구매를 검토해 보세요.";
}

/** 판정 기준: 잰 적 있으면 최종(실측 치수), 아니면 1차(모델 치수) */
export const basisKo = (m) => (m?.need && m.done ? "최종 판정 · 잰 치수 기준" : "1차 판정 · 모델 치수 기준");

/** 오른쪽 칸 한 줄 */
export function flowStepHtml(m) {
  if (!m?.stage) return "";
  // 할 일이 있는 단계(실측 필요)만 문장을 보이고, 나머지는 단계 이름 + 기준만 (문장은 마우스를 올리면, 지예 12-17)
  const say = m.stage === "measure";
  return `<div class="flow-step t-${TONE[m.stage]}" data-stage="${esc(m.stage)}"${say ? "" : ` title="${esc(stageLine(m))}"`}><b>${STAGE_KO[m.stage]}</b>${say ? `<span>${esc(stageLine(m))}</span>` : ""}<small>${basisKo(m)}</small></div>`;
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

/** 새로 실측 대상이 된 가전 (하우니가 한 번만 알린다). seen: 알린 placement_id 모음 */
export function newTargets(placements, seen) {
  return (placements || []).filter((x) => x.measure?.stage === "measure" && !seen.has(x.placement_id));
}

/** 하우니 말: 한 문장 + 잴 곳 보기 */
export function hauniMeasureText(name, m) {
  return `${name}${josa(name, "은")} ${WHY[m.need] || ""} 주변 공간을 재야 해요.`.replace(/\s+/g, " ");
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
