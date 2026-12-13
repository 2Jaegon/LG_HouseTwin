// 가입 설문 답을 화면에 쓰는 계산. DOM 없음 (account.js·pages.js·remodel.js·homeinfo.js가 쓴다). 테스트: tests/web/prefs.test.mjs
// 서버 값(core/accounts.py PURPOSES)과 같다. 답이 화면을 바꾸지 않는 질문은 두지 않는다.
export const PURPOSES = [["move", "이사·입주"], ["remodel", "리모델링"], ["appliance", "가전 바꾸기"], ["browse", "둘러보기"]];

/** 새 고객 계정에만 묻는다. prefs가 있으면 답했거나 건너뛴 것 */
export const needsSurvey = (user) => user?.role === "customer" && !user.prefs;

/** 첫 화면: 둘러보기면 샘플 집을 앞에, 이사·입주면 도면만으로 된다고 알려 준다 */
export function startPlan(prefs) {
  return {
    sampleFirst: prefs?.purpose === "browse",
    note: prefs?.purpose === "move" ? "아직 들어가기 전이면 도면만 올려도 돼요. 치수가 적힌 평면도면 충분해요." : null,
  };
}

/** 관심 가전이면 1 (제품 목록 정렬에 쓴다) */
export const wants = (prefs, category) => (prefs?.interests?.includes(category) ? 1 : 0);

/** 새 집 설문의 '살 가전': 아직 안 마친 집이고 비어 있으면 관심 가전을 미리 골라 둔다 */
export function plannedFor(planned, pending, prefs) {
  if (planned?.length) return planned.map((o) => ({ category: o.category, sku: o.sku || null }));
  if (!pending) return [];
  return (prefs?.interests || []).map((category) => ({ category, sku: null }));
}

/** 설문 칩을 눌렀을 때의 답: 목적은 하나(다시 누르면 해제), 가전은 여러 개. pick = 누른 단추의 dataset */
export function pickAnswer(state, { purpose, cat }) {
  if (purpose) return { ...state, purpose: state.purpose === purpose ? null : purpose };
  const interests = state.interests.includes(cat) ? state.interests.filter((c) => c !== cat) : [...state.interests, cat];
  return { ...state, interests };
}

/** 눌림 표시만 바꾼다. 창을 새로 그리면 누른 단추의 키보드 초점이 사라진다 */
export function paintChips(chips, state) {
  for (const b of chips) {
    const on = b.dataset.purpose ? state.purpose === b.dataset.purpose : state.interests.includes(b.dataset.cat);
    b.classList.toggle("on", on);
    b.setAttribute("aria-pressed", String(on));
  }
}

/** 설문 창 내용. groups = core.js CATEGORY_GROUP, name(category) = 가전 이름 (우리 코드의 글자라 그대로 넣는다) */
export function surveyHtml(state, groups, name) {
  const chip = (on, attr, label) => `<button type="button" class="onb-chip${on ? " on" : ""}" aria-pressed="${on}" ${attr}>${label}</button>`;
  return `<div class="survey-in">
    <h2 id="surveyH">두 가지만 알려 주세요</h2>
    <p class="auth-reason">화면과 제품 목록을 맞춰 드려요.</p>
    <h3>어떤 일로 오셨어요?</h3>
    <div class="onb-chips">${PURPOSES.map(([k, label]) => chip(state.purpose === k, `data-purpose="${k}"`, label)).join("")}</div>
    <h3>눈여겨보는 가전 <span class="muted">여러 개 골라도 돼요</span></h3>
    ${groups.map(([, label, cats]) => `<p class="survey-grp">${label}</p>
      <div class="onb-chips">${cats.map((c) => chip(state.interests.includes(c), `data-cat="${c}"`, name(c))).join("")}</div>`).join("")}
    <p class="auth-err" role="alert" hidden></p>
    <div class="survey-foot"><button type="button" class="link" data-skip>나중에 할게요</button><button type="button" class="primary" data-save>저장</button></div>
  </div>`;
}
