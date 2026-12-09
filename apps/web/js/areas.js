// 영역(주방·거실·베란다…) 화면용 작은 도움 함수. 규칙은 서버(recommender/areas.py)가 정하고 여기서는 글자만 고른다.

export const PURPOSE = { kitchen: "주방", living: "거실", bedroom: "침실", utility: "다용도실", entrance: "현관", veranda: "베란다", other: "기타" };

/** 영역 이름: 따로 붙인 이름이 없으면(서버가 용도 키를 이름으로 넣어 둔다) 용도 이름 */
export const zoneName = (z) => (!z.name || z.name === z.purpose ? PURPOSE[z.purpose] || z.purpose : z.name);

/** 배치하기 결과 알림 한 줄. what = '냉장고를', area = auto-place 응답의 {kind, name, missed}. 예전 서버(area 없음)는 예전 문구 */
export function placedText(what, area) {
  const tail = "위에 뜬 메뉴로 옮기거나 돌릴 수 있어요";
  if (area?.kind === "in" && area.name) return `${area.name}에 놓았어요. ${tail}`;
  if (area?.missed) return `${area.missed} 영역에 자리가 없어 다른 곳에 놓았어요`;
  return `${what} 공간에 놓았어요. ${tail}`;
}

/** 다각형 가운데(꼭짓점 평균). 이름표 자리 */
export function centroid(poly) {
  const n = poly.length || 1;
  return [poly.reduce((a, p) => a + p[0], 0) / n, poly.reduce((a, p) => a + p[1], 0) / n];
}

/** 점을 찍는 중인 영역: 첫 점 가까이(tol m)를 누르면 닫는다. 꼭짓점 3개 이상일 때만 */
export const closesAt = (pts, at, tol = 0.3) => pts.length >= 3 && Math.hypot(at[0] - pts[0][0], at[1] - pts[0][1]) <= tol;
