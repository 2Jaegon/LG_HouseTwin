# LCD-STD-55-65-85 전달 묶음 (v01)

LG TV 형상 그룹 `LCD-STD-55-65-85` 의 웹용 GLB 와 메타데이터입니다. 웹개발자 안내는 `WEB-DEVELOPER-KO.md` 를 보세요.

| GLB | 종류 | variant (전체 SKU) | 크기 (W×H×D) | 바이트 |
|---|---|---|---|---|
| `web/LCD-STD-55-65-85-55-stand.glb` | 55형 스탠드형 | 55NU850BES.AKRG | 1228×776×230 mm | 78,996 B |
| `web/LCD-STD-55-65-85-65-stand.glb` | 65형 스탠드형 | 65NU850BES.AKRG, 65QNED8MBES.AKRG, 65QNED65BBS.AKRG | 1447×901×269 mm | 86,244 B |
| `web/LCD-STD-55-65-85-65-wall.glb` | 65형 벽걸이형 | 65NU850BEW.AKRG, 65QNED8MBEW.AKRG | 1447×838×70.85 mm | 71,600 B |
| `web/LCD-STD-55-65-85-85-stand.glb` | 85형 스탠드형 | 85QNED8MBES.AKRG | 1890×1148×362 mm | 85,388 B |
| `web/LCD-STD-55-65-85-85-wall.glb` | 85형 벽걸이형 | 85NU850BEW.AKRG, 85QNED8MBEW.AKRG | 1890×1088×72.45 mm | 75,824 B |

- 크기는 사양표 공식값입니다(벽걸이형 깊이 70.85·72.45 는 로고 데칼 0.05 mm 포함, 몸체는 70.8·72.4).
- 치수 최대 편차 0.05 mm, 외관 점수 55NU850BES 91, 65NU850BES 91, 65QNED8MBES 91, 65QNED65BBS 91, 65NU850BEW 91, 65QNED8MBEW 91, 85QNED8MBES 90, 85NU850BEW 91, 85QNED8MBEW 91 (90점 이상 기준).
- 웹 검수: GLB 검사로 대신함(통과) — 브라우저 로더 검사는 그룹 1 LCD-STD-75 에서 스탠드형·벽걸이형 모두 통과, 편집기 배치는 미실시. 자세한 내용은 `qa/web-check.json`.
- index.json 등록 방법은 **제안**입니다(`housetwin-index-entry.json`). 키 규칙은 웹개발자가 정합니다.
