# LIGHTON-S 전달 묶음 (v01)

LG 정수기 형상 그룹 `LIGHTON-S` 의 웹용 GLB 와 메타데이터입니다. 웹개발자 안내는 `WEB-DEVELOPER-KO.md` 를 보세요.

| GLB | 종류 | variant (전체 SKU) | 크기 (W×H×D) | 바이트 |
|---|---|---|---|---|
| `web/LIGHTON-S-desk.glb` | 데스크형(카운터 위) | WD121MCB.AKOR, WD221MCB.AKOR | 132×358×292 mm | 446,596 B |

- 크기 근거: 폭 132·높이 358(사양표, 설치가이드) × 깊이 292 = 본체 230(사양표·설치가이드) + 출수 큐브 돌출 62(사진 추정).
- 치수 최대 편차 0 mm, 외관 점수 WD121MCB 92, WD221MCB 92 (90점 이상 기준).
- 웹 검수: GLB 검사로 대신함(통과) — 같은 설치 방식의 브라우저 로더 검사는 DESK-168 에서 통과, 편집기 배치는 미실시. 자세한 내용은 `qa/web-check.json`.
- index.json 등록 방법은 **제안**입니다(`housetwin-index-entry.json`).
