// 설치 판정 응답의 실측·기준·부족량을 바닥 표시와 판정 카드에서 같은 문장으로 보여 준다.
const DIRECTIONS = { left: "왼쪽", right: "오른쪽", back: "뒤", top: "위" };
const WITH_OBSTACLE = { wall: "벽과", placement: "제품과", object: "가구와", cabinet: "장과" };
const OBSTACLES = { wall: "벽", placement: "제품", object: "가구", cabinet: "장", ceiling: "천장" };
const number = new Intl.NumberFormat("ko-KR", { maximumFractionDigits: 1 });
const mm = value => number.format(value);
const finite = Number.isFinite;
const note = (key, headline, detail, status, line = null) => ({
  key, headline, detail, text: detail ? headline + " " + detail : headline, status, line,
});

function gapWarning(key, q, openingAssumed) {
  if (!q) return null;
  const assumed = q.basis === "assumed";
  if (key === "front" && (q.basis === "unknown" || (assumed && q.ok !== false))) {
    const current = finite(q.mm) ? `문 앞 거리 ${mm(q.mm)} mm · ` : "문 앞 공간 · ";
    const basis = assumed && finite(q.need_mm) ? ` (추정 ${mm(q.need_mm)} mm)` : "";
    return note(key, current + "개폐 기준 확인 필요" + basis, "", "check");
  }
  if (!finite(q.mm) || !finite(q.need_mm) || q.ok !== false) return null;
  const have = Math.max(q.mm, 0), short = Math.max(q.need_mm - have, 0);
  const deficit = Math.max(0.1, Math.ceil((short - 1e-7) * 10) / 10);
  const need = assumed ? "추정" : "필요";
  let basis = assumed ? " · 기준 확인 필요" : "";
  if (key === "passage" && q.basis === "design") {
    basis = openingAssumed ? " · 일반 통행 기준 · 문 열림 추정 적용" : " · 일반 통행 기준";
  }
  const detail = `(현재 ${mm(have)} / ${need} ${mm(q.need_mm)} mm${basis})`;
  const obstacle = OBSTACLES[q.kind];
  let headline;
  if (key === "front") {
    headline = `${obstacle ? `문 앞 ${obstacle}까지` : "문 앞 공간이"} ${mm(deficit)} mm 더 필요해요`;
  } else if (key === "passage") {
    headline = `${q.after_opening === false ? "제품 앞 통로" : "문을 연 뒤 통로"}가 ${mm(deficit)} mm 부족해요`;
  } else if (key === "side_any") {
    headline = `왼쪽이나 오른쪽 한쪽에 ${mm(deficit)} mm 더 확보해야 해요`;
  } else {
    const direction = DIRECTIONS[key];
    const kind = key === "top" && q.kind === "placement" ? "object" : q.kind;
    const what = kind === "ceiling" ? "천장과" : WITH_OBSTACLE[kind] ? `${direction} ${WITH_OBSTACLE[kind]}` : `${direction}에`;
    headline = `${what} ${mm(deficit)} mm 더 띄워야 해요`;
  }
  return note(key, headline, detail, assumed || key === "passage" ? "check" : "blocked", q.line || null);
}

export function gapNotes(gaps) {
  return ["left", "right", "back", "top", "front", "passage", "side_any"]
    .map(key => gapWarning(key, gaps?.[key], gaps?.front?.basis === "assumed")).filter(Boolean);
}

export function placementWarnings(result) {
  const gaps = gapNotes(result?.gaps);
  const checks = (result?.placement_checks || []).filter(row => {
    if (["ok", "fit", "na"].includes(row.status) || !(row.detail || row.label)) return false;
    if (row.code === "door_front") return !gaps.some(warning => warning.key === "front");
    const direction = row.code?.match(/^appliance_site_ventilation_(left|right|back|top)$/)?.[1];
    const sameGap = direction && result.gaps?.[direction];
    return !(sameGap?.ok === false && sameGap.mm === row.have_mm && sameGap.need_mm === row.need_mm);
  }).map(row => {
    const status = ["blocked", "fail", "no_fit"].includes(row.status) ? "blocked" : "check";
    const heading = row.detail || row.label;
    const quantified = finite(row.short_mm) && row.short_mm > 0 && finite(row.have_mm) && finite(row.need_mm);
    const figures = !quantified ? "" : heading.includes("현재")
      ? `(${mm(row.short_mm)} mm 부족)`
      : `(${mm(row.short_mm)} mm 부족 · 현재 ${mm(row.have_mm)} / 필요 ${mm(row.need_mm)} mm)`;
    return note(row.code, heading, figures, status);
  });
  const unknown = (result?.reasons || []).find(reason => reason.code === "clearance_unknown");
  if (unknown) checks.push(note("clearance_unknown", `설치 이격 기준 확인 필요 · ${unknown.label}`, "", "check"));
  const warnings = [...gaps, ...checks];
  return warnings.filter((row, index) => warnings.findIndex(other => other.text === row.text) === index);
}
