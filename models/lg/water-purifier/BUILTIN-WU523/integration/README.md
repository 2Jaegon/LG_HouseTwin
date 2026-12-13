# BUILTIN-WU523 전달 묶음 (v01)

LG 정수기 형상 그룹 `BUILTIN-WU523` 의 웹용 GLB 와 메타데이터입니다. 웹개발자 안내는 `WEB-DEVELOPER-KO.md` 를 보세요.

| GLB | 종류 | variant (전체 SKU) | 크기 (W×H×D) | 바이트 |
|---|---|---|---|---|
| `web/BUILTIN-WU523-body.glb` | 빌트인 본체(싱크대 아래) | WU523AWB.AKOR, WU523ACB.AKOR | 170×420×410 mm | 144,192 B |
| `web/BUILTIN-WU523-faucet.glb` | 빌트인 파우셋(상판) | WU523AWB.AKOR, WU523ACB.AKOR | 48×264×188 mm | 210,516 B |

- 크기 근거: 폭 170·높이 420·깊이 410 모두 사양표(설치가이드 그림과 같음). 본체만(파우셋은 따로 GLB); 폭 48(기둥 지름)·높이 264·깊이 188(머리 길이, 출수 방향) 사양표. 데코링 Ø52 는 상판 위 링이라 만들지 않음(사양표 지름 48 이 bbox).
- 치수 최대 편차 0 mm, 외관 점수 WU523AWB 90, WU523ACB 90 (90점 이상 기준).
- 웹 검수: 통과(로더 검사, 빌트인 첫 그룹: 본체 index.json + 파우셋 companions.json) — 편집기 배치는 미실시. 자세한 내용은 `qa/web-check.json`.
- index.json 등록 방법은 **제안**입니다(`housetwin-index-entry.json`).
