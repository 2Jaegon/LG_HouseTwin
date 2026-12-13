# AERO-CATTOWER 전달 묶음 (v01)

LG 공기청정기 형상 그룹 `AERO-CATTOWER` 의 웹용 GLB 와 메타데이터입니다. 웹개발자 안내는 `WEB-DEVELOPER-KO.md` 를 보세요.

| GLB | 종류 | variant (전체 SKU) | 크기 (W×H×D) | 바이트 |
|---|---|---|---|---|
| `web/AERO-CATTOWER-floor.glb` | 바닥형(이동형) | AS065CWHA.AKOR | 421.99×799.99×710 mm | 3,053,732 B |

- 크기 근거: 사양표 710 x 800 x 422 (W x H x D). GLB x 422 = 캣 돔 지름(설명서 그림 ②), z 710 = 전체 깊이(그림 ① 방향, 앞 = LG 로고·스툴 쪽), y 800 = 그림 ③.
- 치수 최대 편차 0.01 mm, 외관 점수 AS065CWHA 90 (90점 이상 기준).
- 웹 검수: GLB 검사로 대신함(통과) — 같은 설치 방식의 브라우저 로더 검사는 PLUS-2T 에서 통과, 편집기 배치는 미실시. 자세한 내용은 `qa/web-check.json`.
- index.json 등록 방법은 **제안**입니다(`housetwin-index-entry.json`).
