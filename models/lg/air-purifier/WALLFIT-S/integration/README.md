# WALLFIT-S 전달 묶음 (v01)

LG 공기청정기 형상 그룹 `WALLFIT-S` 의 웹용 GLB 와 메타데이터입니다. 웹개발자 안내는 `WEB-DEVELOPER-KO.md` 를 보세요.

| GLB | 종류 | variant (전체 SKU) | 크기 (W×H×D) | 바이트 |
|---|---|---|---|---|
| `web/WALLFIT-S-perf-stand.glb` | 스탠드형(월핏, 바닥에 하단 스탠드) | AS186LSAA.AKOR | 560×624×180 mm | 586,724 B |
| `web/WALLFIT-S-slat-stand.glb` | 스탠드형(월핏, 바닥에 하단 스탠드) | AS185LGAA.AKOR | 560×624×180 mm | 580,780 B |

- 크기 근거: 몸체 560 x 540 x 180 = 사양표·설명서, 높이 624 = 몸체 540 + 하단 스탠드 84(제품 페이지 갤러리 치수 그림 large-m02, 설명서 p8 스탠드 조립 필수); 몸체 560 x 540 x 180 = 사양표·설명서, 높이 624 = 몸체 540 + 하단 스탠드 84(제품 페이지 갤러리 치수 그림 large-m02, 설명서 p8 스탠드 조립 필수).
- 치수 최대 편차 0 mm, 외관 점수 AS186LSAA 90, AS185LGAA 90 (90점 이상 기준).
- 웹 검수: 통과(로더 검사, 스탠드형 첫 그룹) — 편집기 배치는 미실시. 자세한 내용은 `qa/web-check.json`.
- index.json 등록 방법은 **제안**입니다(`housetwin-index-entry.json`).
