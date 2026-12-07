# AERO-TOWER 전달 묶음 (v01)

LG 공기청정기 형상 그룹 `AERO-TOWER` 의 웹용 GLB 와 메타데이터입니다. 웹개발자 안내는 `WEB-DEVELOPER-KO.md` 를 보세요.

| GLB | 종류 | variant (전체 SKU) | 크기 (W×H×D) | 바이트 |
|---|---|---|---|---|
| `web/AERO-TOWER-floor.glb` | 바닥형(이동형) | FS065PSKA.AKOR | 353.98×1140×353.99 mm | 768,608 B |

- 크기 근거: 세이프 플레이트를 끼운 설치 모습. 본체 265 x 1120 x 265 = 사양표·설명서, 폭·깊이 354 = 플레이트(추정), 높이 1140 = 본체 + 플레이트 위 20(추정).
- 치수 최대 편차 0.02 mm, 외관 점수 FS065PSKA 90 (90점 이상 기준).
- 웹 검수: GLB 검사로 대신함(통과) — 같은 설치 방식의 브라우저 로더 검사는 PLUS-2T 에서 통과, 편집기 배치는 미실시. 자세한 내용은 `qa/web-check.json`.
- index.json 등록 방법은 **제안**입니다(`housetwin-index-entry.json`).
