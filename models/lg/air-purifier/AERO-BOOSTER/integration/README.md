# AERO-BOOSTER 전달 묶음 (v01)

LG 공기청정기 형상 그룹 `AERO-BOOSTER` 의 웹용 GLB 와 메타데이터입니다. 웹개발자 안내는 `WEB-DEVELOPER-KO.md` 를 보세요.

| GLB | 종류 | variant (전체 SKU) | 크기 (W×H×D) | 바이트 |
|---|---|---|---|---|
| `web/AERO-BOOSTER-floor.glb` | 바닥형(이동형) | AS155GWDL.AKOR | 266×997×265.96 mm | 1,083,828 B |

- 크기 근거: 높이 997 = 사양표·설명서. 폭·깊이 266 = 받침판(사진 추정). 공식 240 은 몸체 지름(설명서 p40 치수선이 몸체에서 시작).
- 치수 최대 편차 0.02 mm, 외관 점수 AS155GWDL 90 (90점 이상 기준).
- 웹 검수: GLB 검사로 대신함(통과) — 같은 설치 방식의 브라우저 로더 검사는 PLUS-2T 에서 통과, 편집기 배치는 미실시. 자세한 내용은 `qa/web-check.json`.
- index.json 등록 방법은 **제안**입니다(`housetwin-index-entry.json`).
