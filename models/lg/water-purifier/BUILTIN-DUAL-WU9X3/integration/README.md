# BUILTIN-DUAL-WU9X3 전달 묶음 (v01)

LG 정수기 형상 그룹 `BUILTIN-DUAL-WU9X3` 의 웹용 GLB 와 메타데이터입니다. 웹개발자 안내는 `WEB-DEVELOPER-KO.md` 를 보세요.

| GLB | 종류 | variant (전체 SKU) | 크기 (W×H×D) | 바이트 |
|---|---|---|---|---|
| `web/BUILTIN-DUAL-WU9X3-body.glb` | 빌트인 본체(싱크대 아래) | WU923AS.AKOR, WU923ACB.AKOR, WU823AS.AKOR | 170×420×410 mm | 144,252 B |
| `web/BUILTIN-DUAL-WU9X3-faucet.glb` | 빌트인 파우셋(상판) | WU923AS.AKOR, WU923ACB.AKOR, WU823AS.AKOR | 48×264×188 mm | 418,396 B |

- 크기 근거: 폭 170·높이 420·깊이 410 모두 사양표(설치가이드 그림과 같음). 본체만(파우셋은 따로 GLB); 폭 48(기둥 지름)·높이 264·깊이 188(위 머리 길이) 사양표. 두 팔을 같은 방향으로 접은 자세(이때 폭이 지름 48 과 같음). 데코링 Ø52 는 만들지 않음.
- 치수 최대 편차 0 mm, 외관 점수 WU923AS 90, WU923ACB 90, WU823AS 90 (90점 이상 기준).
- 웹 검수: GLB 검사로 대신함(통과) — 같은 설치 방식의 브라우저 로더 검사는 BUILTIN-WU523 에서 통과, 편집기 배치는 미실시. 자세한 내용은 `qa/web-check.json`.
- index.json 등록 방법은 **제안**입니다(`housetwin-index-entry.json`).
