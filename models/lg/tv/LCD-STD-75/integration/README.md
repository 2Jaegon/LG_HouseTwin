# LCD-STD-75 전달 묶음 (v01)

LG TV 형상 그룹 `LCD-STD-75` 의 웹용 GLB 와 메타데이터입니다. 웹개발자 안내는 `WEB-DEVELOPER-KO.md` 를 보세요.

| GLB | 종류 | variant (전체 SKU) | 크기 (W×H×D) | 바이트 |
|---|---|---|---|---|
| `web/LCD-STD-75-stand.glb` | 75형 스탠드형 | 75NU850BES.AKRG, 75QNED8MBES.AKRG | 1669×1026×361 mm | 87,192 B |
| `web/LCD-STD-75-wall.glb` | 75형 벽걸이형 | 75NU850BEW.AKRG, 75QNED8MBEW.AKRG, 75QNED65BBW.AKRG | 1669×963×72.15 mm | 73,548 B |

- 크기는 사양표 공식값입니다(벽걸이형 깊이 72.15 는 로고 데칼 0.05 mm 포함, 몸체는 72.1).
- 치수 최대 편차 0.05 mm, 외관 점수 75NU850BES 91, 75QNED8MBES 91, 75NU850BEW 91, 75QNED8MBEW 91, 75QNED65BBW 91 (90점 이상 기준).
- 웹 검수: 부분 통과(로더 검사 통과, 편집기 배치 미실시). 자세한 내용은 `qa/web-check.json`.
- index.json 등록 방법은 **제안**입니다(`housetwin-index-entry.json`). 키 규칙은 웹개발자가 정합니다.
