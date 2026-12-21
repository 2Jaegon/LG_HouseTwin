// 리모델링 화면 안내: 설치 적합성 검사 카드. 판정은 서버가 계산한 값만 쓴다.
import { esc, shownVerdict, SOFT_FIT_NOTES, CLEARANCE_OPEN, clearanceOpen } from "./core.js";
import { placementWarnings } from "./gapnote.js";

const WORST = { fit: 0, conditional: 1, unknown: 2, no_fit: 3 };
const worst = (list) => list.reduce((a, v) => (WORST[v] > WORST[a] ? v : a), "fit");

// 판정 코드 → 검사 카드의 줄. 데이터가 있는 것만 검사한다.
const GROUPS = [
  { label: "놓을 공간", codes: ["dims_unknown", "outside_room", "hits_wall", "clearance_blocked", "side_clearance_blocked", "side_clearance_unknown", "tight", "overlaps_object", "overlaps_placement", "surface_overhang", "needs_support_surface", "needs_counter", "needs_wall", "not_on_wall", "no_window_wall"] },
  { label: "제품 문 여는 공간", codes: ["front_blocked", "front_space_assumed", "lid_open_height", "lid_path_unknown", "open_envelope", "open_geometry_unknown", "open_path_unknown"] },
  { label: "통행 공간", codes: ["passage_narrow"] },
  // 아래는 걸릴 때만 줄을 보인다 (카드를 짧게)
  { label: "방문 여닫이", codes: ["door_blocked", "door_swing_assumed"], optional: true },
  { label: "방으로 들여오는 길", codes: ["entry_narrow"], optional: true },
  { label: "창 가림", codes: ["covers_window"], optional: true },
  { label: "천장 높이", codes: ["ceiling_low", "ceiling_tight", "ceiling_unknown"], optional: true },
  { label: "적용할 설치 기준", codes: ["installation_profile_unconfirmed"], optional: true },
  { label: "벽 길이", codes: ["plan_only"], optional: true }, // 도면에만 있는 벽 앞: 확인 필요 (2026-12-03)
];
// 판정을 바꾸지는 않고 안내만 하는 코드
const NOTES = ["clearance_unknown", "scan_based", "front_space_assumed"];
const VERDICT = { fit: "적합", conditional: "현장 점검", no_fit: "부적합", unknown: "판정 불가" };
const BODY = new Set(["left", "right", "back", "top", "side_any", "clearance_unknown"]);
const OPENING = new Set(["front", "door_front", "lid_open_height"]);
const warningGroup = key => BODY.has(key) ? "놓을 공간" : OPENING.has(key) ? "제품 문 여는 공간" : key === "passage" ? "통행 공간" : "모델별 설치 조건";
const warningVerdict = warning => warning.status === "blocked" ? "no_fit" : "conditional";

export function fitRows(placement, check = null) {
  const reasons = placement?.reasons || [];
  const warnings = placementWarnings(check);
  const superseded = new Set(warnings.flatMap(({ key }) => {
    if (key === "front") return ["front_blocked", "front_space_assumed"];
    if (key === "passage") return ["passage_narrow"];
    if (key === "side_any") return ["side_clearance_blocked"];
    if (BODY.has(key) && key !== "clearance_unknown") return ["clearance_blocked"];
    return [key];
  }));
  const buildRow = (label, mine) => {
    const detailed = warnings.filter(w => warningGroup(w.key) === label);
    const eff = mine.map(r => r.verdict === "conditional" && SOFT_FIT_NOTES.has(r.code) ? "fit" : r.verdict);
    const why = [...detailed.map(w => w.text), ...mine.filter(r => !superseded.has(r.code)).map(r => r.label)];
    return { label, verdict: worst([...eff, ...detailed.map(warningVerdict)]), why: [...new Set(why)].join(" · ") };
  };
  const rows = GROUPS.map(g => buildRow(g.label, reasons.filter(r => g.codes.includes(r.code))))
    .filter((r, index) => !GROUPS[index].optional || r.why);
  const site = buildRow("모델별 설치 조건", reasons.filter(r => r.code?.startsWith("appliance_site_")));
  if (site.why) rows.push(site);
  return rows;
}

const BANNER = { fit: "설치 가능합니다!", conditional: "현장 확인이 필요해요", no_fit: "이 자리에는 설치하기 어려워요", unknown: "판정할 정보가 부족해요" };

/** 놓은 제품 하나의 설치 확인 카드. life: 서버 life-check의 그 제품 값({daylight, wifi}), 없으면 그 줄을 뺀다 */
export function fitCardHtml(placement, life = null, check = null) {
  if (check) placement = { ...placement, verdict: check.verdict, reasons: check.reasons || placement.reasons };
  // 조건부는 사유를 보고 정한다 (옆·뒤 여유 모름 같은 가벼운 사유만 있으면 적합으로 보인다)
  let v = shownVerdict(placement.verdict in VERDICT ? placement.verdict : "unknown", placement.reasons);
  // 도면에만 있는 벽 앞은 들어가도 '확인 필요' (스캔이 못 본 곳이라 실제 길이를 재야 확정)
  const planOnly = v === "fit" && (placement?.reasons || []).some((r) => r.code === "plan_only");
  if (planOnly) v = "conditional";
  // 이격 자료가 없으면 들어가도 초록으로 말하지 않는다 (판정과 대안 추천 조건은 그대로)
  const open = !planOnly && v === "fit" ? clearanceOpen(placement?.reasons) : null;
  if (open) v = "conditional";
  // 들어가는 줄은 접고, 현장 점검·부적합 줄은 사유와 함께 보여 준다
  const rows = fitRows(placement, check).map((r) => {
    if (planOnly && r.label === "벽 길이") return { ...r, verdict: "conditional", word: "확인 필요" };
    const rv = r.verdict in VERDICT ? r.verdict : "unknown"; return { ...r, verdict: rv, why: rv === "fit" ? "" : r.why, word: VERDICT[rv] };
  }).filter((r) => r.verdict !== "fit");
  if (open && !(check && placementWarnings(check).some(w => w.key === "clearance_unknown"))) rows.push({ label: "설치 여유", verdict: "conditional", why: open.label, word: "확인 필요" });
  // 채광·와이파이는 판정이 아니라 그 자리 정보로만 보여 준다
  for (const [k, label] of [["daylight", "채광"], ["wifi", "와이파이"]]) {
    const x = life?.[k];
    if (x) rows.push({ label, verdict: x.status === "unknown" ? "unknown" : "info", why: x.label, word: "", life: x.status === "unknown" ? k : "" });
  }
  return `<section class="fit-card v-${v}" aria-label="설치 확인 결과">
    <header><span class="mark" aria-hidden="true">${v === "fit" ? "✓" : v === "no_fit" ? "✕" : "!"}</span><h3>${planOnly ? "벽 길이를 확인해야 해요" : open ? `${CLEARANCE_OPEN.head} · ${CLEARANCE_OPEN.why}` : BANNER[v]}</h3></header>
    ${rows.length ? `<ul>${rows.map((r) => `<li class="v-${r.verdict}"><span class="dot" aria-hidden="true"></span><span class="what">${esc(r.label)}${r.why ? `<small>${esc(r.why)}</small>` : ""}</span>${r.life ? `<button class="small ghost" data-life="${r.life}">정하기</button>` : `<b>${esc(r.word)}</b>`}</li>`).join("")}</ul>` : ""}
  </section>`;
}

export const VERDICT_LABEL = VERDICT;
// 전원·배관은 검사하지 않는다. 고르고 놓는 동안에는 띄우지 않고, 신청할 때 한 번만 알린다
export const INSTALL_NOTE = "전원·배관 위치는 설치 기사가 방문해서 확인해요";
