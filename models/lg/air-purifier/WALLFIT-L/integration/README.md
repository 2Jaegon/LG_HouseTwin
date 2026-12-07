# WALLFIT-L 전달 묶음 (v01)

LG 공기청정기 형상 그룹 `WALLFIT-L` 의 웹용 GLB 와 메타데이터입니다. 웹개발자 안내는 `WEB-DEVELOPER-KO.md` 를 보세요.

| GLB | 종류 | variant (전체 SKU) | 크기 (W×H×D) | 바이트 |
|---|---|---|---|---|
| `web/WALLFIT-L-stand.glb` | 스탠드형(월핏, 바닥에 하단 스탠드) | AS356LSAA.AKOR | 1011×624×180 mm | 613,580 B |

- 크기 근거: 몸체 1011 x 540 x 180 = 사양표·갤러리 치수 그림(설명서 폭 1010), 높이 624 = 몸체 540 + 하단 스탠드 84(갤러리 치수 그림, 설명서 p8 스탠드 조립 필수).
- 치수 최대 편차 0 mm, 외관 점수 AS356LSAA 90 (90점 이상 기준).
- 웹 검수: GLB 검사로 대신함(통과) — 같은 설치 방식의 브라우저 로더 검사는 WALLFIT-S 에서 통과, 편집기 배치는 미실시. 자세한 내용은 `qa/web-check.json`.
- index.json 등록 방법은 **제안**입니다(`housetwin-index-entry.json`).
