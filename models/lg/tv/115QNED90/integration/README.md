# 115QNED90 전달 묶음 (v01)

LG TV 형상 그룹 `115QNED90` 의 웹용 GLB 와 메타데이터입니다. 웹개발자 안내는 `WEB-DEVELOPER-KO.md` 를 보세요.

| GLB | 종류 | variant (전체 SKU) | 크기 (W×H×D) | 바이트 |
|---|---|---|---|---|
| `web/115QNED90-stand.glb` | 115형 스탠드형 | 115QNED90BS.AKRQ | 2565×1524×465 mm | 82,496 B |
| `web/115QNED90-wall.glb` | 115형 벽걸이형 | 115QNED90BW.AKRQ | 2565×1469×58.95 mm | 60,364 B |

- 크기는 사양표 공식값입니다(벽걸이형 깊이 58.95 는 로고 데칼 0.05 mm 포함, 몸체는 58.9).
- 치수 최대 편차 0.05 mm, 외관 점수 115QNED90BS 90, 115QNED90BW 90 (90점 이상 기준).
- 웹 검수: GLB 검사로 대신함(통과) — 브라우저 로더 검사는 그룹 1 LCD-STD-75 에서 스탠드형·벽걸이형 모두 통과, 편집기 배치는 미실시. 자세한 내용은 `qa/web-check.json`.
- index.json 등록 방법은 **제안**입니다(`housetwin-index-entry.json`). 키 규칙은 웹개발자가 정합니다.
