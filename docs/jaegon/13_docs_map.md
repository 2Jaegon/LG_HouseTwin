# ⑬ 문서 지도 — LG HouseTwin `docs/` 전체 안내

- 기준: `origin/jaegon` `628ef342` (2026-12-14). 이 시점의 `docs/` 파일은 332개다.
- 성격: 길 찾기용 목차다. 새 요구사항·결정은 담지 않는다. 문서 내용은 각 문서의 제목과 첫 문단에서 가져왔고, 본문을 다시 검증하지는 않았다.
- 날짜는 해당 파일을 마지막으로 바꾼 git 커밋일이다. 문서 안에 적힌 기준일과 다를 수 있다.
- 지도 자체는 갱신 규칙이 없다. 폴더가 바뀌면 이 문서도 같이 고친다.

## 1. 처음 온 사람은 이 순서로 읽는다

| 순서 | 알고 싶은 것 | 문서 |
|---|---|---|
| 1 | 서비스가 뭔지, 지금 어디까지 됐는지 | [../../PROJECT_GUIDE.md](../../PROJECT_GUIDE.md) → [../STATUS.md](../STATUS.md) |
| 2 | 팀 규칙·브랜치·AI 도구 설치 | [../../AGENTS.md](../../AGENTS.md), [../team.md](../team.md), [../ai-setup.md](../ai-setup.md), [../workflow.md](../workflow.md) |
| 3 | 최종 제출용 산출물 5종 | [../산출물/v2/README.md](../산출물/v2/README.md) |
| 4 | 기능 하나가 어떻게 동작하는지 | [../specs/README.md](../specs/README.md) |
| 5 | 화면을 고칠 때 지킬 규칙 | [../ui-rules.md](../ui-rules.md) |
| 6 | 배포 | [../deploy.md](../deploy.md) |

## 2. 문서가 세 겹으로 쌓여 있다 (산출물)

같은 주제(요구사항·화면·아키텍처·DB·AI)가 세 곳에 있고 ID 체계가 다르다. 어느 것이 정본인지는 [확인 필요]다.

| 위치 | 시점 | 쓴 근거 | ID 체계 | 성격 |
|---|---|---|---|---|
| [`docs/jaegon/01~10`](.) | 2026-11-30 | CX 보고서(`docs/00_source/report.md`, 저장소에 없음)와 앞 단계 산출물 | PP → REQ → UC → FR/NFR → SCR·API·TBL·AI | 특강 형식 DX 초안 |
| [`docs/산출물/01~05`](../산출물/) (v1) | 2026-12-09, 요구사항만 12-13 | 만든 코드(API 경로·파일까지) | `HT_` 유스케이스, `FR-AD-`·`FR-UU-` | 근거를 다 적은 자세한 본 |
| [`docs/산출물/v2/`](../산출물/v2/README.md) | 2026-12-13 | 코드 `661d11b2`(PR #162) | 위와 같음, 화면은 `SCR_이름_번호` | 최종산출문서에 넣을 짧은 본. v1은 고치지 않는다고 적혀 있다 |

## 3. 폴더별 안내

### 3.1 루트 파일 (`docs/*.md`)

| 구분 | 문서 | 내용 | 마지막 변경 |
|---|---|---|---|
| 진행 | [STATUS.md](../STATUS.md) | 최근 한 일·진행 중·남은 일. 맨 위에 "마지막 정리 12-13"이라 적혀 있으나 12-14 항목이 있다 | 12-14 |
| 규칙 | [ui-rules.md](../ui-rules.md) | 편집기와 위에 뜨는 판을 고칠 때 지킬 화면 규칙 | 12-14 |
| 규칙 | [team.md](../team.md) | 브랜치·push/pull 방식. "네 명" 기준으로 쓰여 있다 | 12-07 |
| 규칙 | [workflow.md](../workflow.md), [ai-setup.md](../ai-setup.md) | AI가 일하는 순서, AI 도구 설치·확인 | 12-08, 12-09 |
| 운영 | [deploy.md](../deploy.md) | 웹(Cloudflare Pages)·API(AWS Lightsail) 배포 | 12-13 |
| 데이터 출처 | [catalog-sources.md](../catalog-sources.md), [catalog-sources-lgecom-all.md](../catalog-sources-lgecom-all.md) | 제품 데이터 출처, LGE.COM 1,097종 | 12-09, 11-20 |
| 데이터 출처 | [model-sources.md](../model-sources.md), [finish-trends-2026.md](../finish-trends-2026.md), [door-support.md](../door-support.md) | 3D 모델 출처, 마감 트렌드, 문 열림 지원 표 | 11-26, 11-20, 12-04 |
| 가구·모델 | [furniture-looks.md](../furniture-looks.md), [furniture-v2.md](../furniture-v2.md), [furniture-living-ref-2026-12-08.md](../furniture-living-ref-2026-12-08.md) | 가구 모양과 색, v2 가구, 거실 참고 16종 | 12-09, 12-08, 12-08 |
| 기능 기록 | [curtain-double-2026-12-09.md](../curtain-double-2026-12-09.md) (+ `.design`, `.plan`), [uploaded-appliances-2026-12-07.md](../uploaded-appliances-2026-12-07.md) | 이중 커튼 설계·계획·검수, 첨부 가전 80개 적용 | 12-11, 12-07 |
| 점검 | [verification-2026-11-19.md](../verification-2026-11-19.md) | 초기 기능 점검 기록 | 11-19 |
| 기획 초기(11월) | [LG_HouseTwin_프로젝트_개요.md](../LG_HouseTwin_프로젝트_개요.md), [HouseTwin_기획서_CX_초안.md](../HouseTwin_기획서_CX_초안.md), [리모델링_기획.md](../리모델링_기획.md), [LG_HouseTwin_기획서_양식_v0.1.docx](../LG_HouseTwin_기획서_양식_v0.1.docx) | 프로젝트 개요, CX 기획서 초안, 리모델링 서비스 기획, 기획서 양식 | 11-25~30 |
| 코드·3D 탐색 | [HouseTwin_코드구조_탐색.md](../HouseTwin_코드구조_탐색.md), [HouseTwin_3D생성_도면스캔매칭.md](../HouseTwin_3D생성_도면스캔매칭.md), [HouseTwin_AI사용_부분스캔매칭.md](../HouseTwin_AI사용_부분스캔매칭.md) | 코드 구조, 도면·스캔 → 3D, 도면+스캔에서 AI 쓰임. 기준 커밋이 `8395cf94`(12-07)라 이후 변경은 반영 안 됨 | 12-08 |
| 다른 주제(AI 안경) | [AI안경_분실물_기획.md](../AI안경_분실물_기획.md), [AI 안경 분실물 찾기 실현 가능성.md](<../AI 안경 분실물 찾기 실현 가능성.md>), [SERVICE_OVERVIEW.md](../SERVICE_OVERVIEW.md), [문헌고찰_사전등록-주기촬영-서버인식_실현가능성.md](../문헌고찰_사전등록-주기촬영-서버인식_실현가능성.md), [LG가전_3D모델_무료확보_가이드.md](../LG가전_3D모델_무료확보_가이드.md) | HouseTwin이 아니라 앞선 주제(AI 안경 분실물)와 3D 모델 확보 조사 | 11-25 |
| 사전조사 | [로봇청소기 오염도 히트맵 사전조사.md](<../로봇청소기 오염도 히트맵 사전조사.md>), [리모델링 + 시뮬레이터 사전조사.md](<../리모델링 + 시뮬레이터 사전조사.md>), [분석 보고서 v1.html](<../분석 보고서 v1.html>) | 주제 선정 전 조사 | 11-25 |
| 멘토링·행정 | [멘토링_2차_발표대본.md](../멘토링_2차_발표대본.md), [멘토링_2차_질문.md](../멘토링_2차_질문.md), [멘토링_2차_활동일지.md](../멘토링_2차_활동일지.md), [비용지원_사용계획.md](../비용지원_사용계획.md) | 2차 멘토링 자료, 비용 지원 사용 계획 | 11-30, 12-09 |

### 3.2 `jaegon/` — 특강 형식 DX 초안 (14개)

| 번호 | 문서 | 내용 |
|---|---|---|
| ① | [01_prd_mvp.md](01_prd_mvp.md) | PRD·MVP |
| ② | [02_requirements.md](02_requirements.md) | 요구사항 정의서 |
| ③ | [03_usecase_core.puml](03_usecase_core.puml), [03_usecase_spec.md](03_usecase_spec.md) | 유스케이스 다이어그램, 명세서 |
| ④ | [04_fr_nfr.md](04_fr_nfr.md) | 기능·비기능 요구사항 |
| ⑤ | [05_service_flow.md](05_service_flow.md) | 서비스 흐름도 |
| ⑥ | [06_menu_structure.md](06_menu_structure.md) | 메뉴 구조도 |
| ⑦ | [07_screen_spec.md](07_screen_spec.md) | 화면 설계서(핵심 5종) |
| ⑧ | [08_system_architecture.md](08_system_architecture.md) | 시스템 아키텍처 초안·API 요약 |
| ⑨ | [09_erd.dbml](09_erd.dbml), [09_erd_tables.md](09_erd_tables.md) | ERD, 테이블 정의서 |
| ⑩ | [10_ai_spec_search.md](10_ai_spec_search.md) | AI 기능 명세서 `AI-01` 자연어 제품 검색 |
| ⑪ | [11_benefit_agent_integration.md](11_benefit_agent_integration.md) | 할인 수집 에이전트(`LG_benefits`) 연동 설계 |
| ⑫ | [12_astryx_design_tokens.md](12_astryx_design_tokens.md) | 디자인 토큰·UI/UX 개선 가이드 |
| ⑬ | 13_docs_map.md | 이 문서 |

### 3.3 `산출물/` — 코드 기준 산출물 (116개)

| 하위 | 내용 |
|---|---|
| [`01~05`](../산출물/) | v1: 요구사항 정의서, 화면설계서, 시스템 아키텍처, DB 요구사항 분석서, AI 기능 구현 명세서 |
| [`v2/`](../산출물/v2/README.md) | v2 같은 5종 + [README](../산출물/v2/README.md)(공통 기준, 팀이 정한 것, 아직 정하지 않은 것). 그림은 `v2/그림/`(PNG 28장, `.drawio.svg`, 생성 스크립트 `src/`) |
| [`계획/`](../산출물/계획/) | 작성 계획: `00_공통.md`, 01~05, [06_v2_갱신계획.md](../산출물/계획/06_v2_갱신계획.md) |
| `그림/` | v1 그림과 생성 스크립트(`src/`) |
| `평가/` | AI 평가 스크립트·결과(`measure_hauni.py`, `measure_plan.py`, `results/`) |

### 3.4 `specs/` — 기능별 스펙 (31개)

목차는 [specs/README.md](../specs/README.md). 아래는 주제별 묶음이다.

| 주제 | 문서 |
|---|---|
| API·웹·계정 | [api.md](../specs/api.md), [web.md](../specs/web.md), [accounts.md](../specs/accounts.md), [mcp-tools.md](../specs/mcp-tools.md) |
| 집 만들기(스캔·도면) | [room-json.md](../specs/room-json.md), [usdz-converter.md](../specs/usdz-converter.md), [usdz-analysis-2026-11-18.md](../specs/usdz-analysis-2026-11-18.md), [plan-match.md](../specs/plan-match.md), [areas.md](../specs/areas.md), [scene.md](../specs/scene.md) |
| 빌트인·맞춤가구 | [builtin-kitchen.md](../specs/builtin-kitchen.md), [appliance-bay.md](../specs/appliance-bay.md), [wall-run.md](../specs/wall-run.md), [cooktop-hood.md](../specs/cooktop-hood.md), [fit-rules.md](../specs/fit-rules.md) |
| 배치·편집 | [catalog-placement.md](../specs/catalog-placement.md), [collide.md](../specs/collide.md), [doors.md](../specs/doors.md), [doors-model-review.md](../specs/doors-model-review.md), [ceiling-lights.md](../specs/ceiling-lights.md), [utility-pins.md](../specs/utility-pins.md) |
| 추천·꾸미기 | [catalog.md](../specs/catalog.md), [cmf.md](../specs/cmf.md), [finishes.md](../specs/finishes.md), [lifestyle.md](../specs/lifestyle.md), [hauni-kitchen.md](../specs/hauni-kitchen.md), [sim.md](../specs/sim.md) |
| 제작·점검 | [drawings.md](../specs/drawings.md), [manual-qa.md](../specs/manual-qa.md) |

### 3.5 하우니(AI) 추천 — `hauni-flow/` (11개)

[PLAN.md](../hauni-flow/PLAN.md)·[TDD.md](../hauni-flow/TDD.md)(12-10 추천 흐름), [LAYOUT_PLAN.md](../hauni-flow/LAYOUT_PLAN.md)(배치 생성 최종 계획), [RECOMMEND_REDESIGN.md](../hauni-flow/RECOMMEND_REDESIGN.md)(초안, 코드 미반영이라 적혀 있음), [REFERENCE_PLAN.md](../hauni-flow/REFERENCE_PLAN.md)(레퍼런스 342장 반영), [RULE_MAP.md](../hauni-flow/RULE_MAP.md)(팀원 규칙 대조), [ADDON_STAGE1.md](../hauni-flow/ADDON_STAGE1.md), [EVAL.md](../hauni-flow/EVAL.md), [READ_EVAL.md](../hauni-flow/READ_EVAL.md)(평가표), [HANDOFF.md](../hauni-flow/HANDOFF.md)(색·마감 연결 인수인계), [TEAM_REQUEST.txt](../hauni-flow/TEAM_REQUEST.txt)(팀원 요청)

### 3.6 빌트인 자동 설계 — `builtin-layout/` (28개)

- 계획·규칙: [PLAN.md](../builtin-layout/PLAN.md), [RULES.md](../builtin-layout/RULES.md), [PROGRESS.md](../builtin-layout/PROGRESS.md)(진행 기록, 12-13), [LAYOUT-RECOVERY.md](../builtin-layout/LAYOUT-RECOVERY.md)
- 주방 설계 TDD·검증(12-07~12-08): `kitchen-*.tdd.md`·`kitchen-*-2026-12-07.md`, `appliance-first`, `dining-wall-clearance`, `dw-front-clearance`, `install-sources`, `pantry-l-scenario-regression`, `worker-cabinet-parts`
- 사진 레퍼런스(12-08): `kitchen-photo-refs-2026-12-08` (`.md`·`.design.md`·`.plan.md`), `photo-references`, `reference-furniture`, `reference-wall-regeneration`, `refs/ref_1~5.png`
- 이 폴더는 주방 맞춤가구 작업(`feat/jaegon/kitchen-special-layouts`)과 주제가 겹쳐 같이 바뀔 수 있다.

### 3.7 이어받기·검수 기록

| 폴더 | 개수 | 내용 |
|---|---|---|
| [`handoff/`](../handoff/) | 25 | 작업별 인수인계 메모(11-20 ~ 12-10). 도면·스캔 3D(`2026-12-07/08-plan-*`), 세탁·조명(`laundry-*`), 편집기 시작(`2026-12-09-editor-startup`) 등. 오래된 것은 브랜치가 이미 머지됐을 수 있다 |
| [`qa/`](../qa/) | 10 | 12-11 ~ 12-13 개발 검수 기록(빌트인 카탈로그, 문 8종, 영역 먼저 하우니, 색·마감 프로필, 몰딩 도어) + 편집기 결과 JSON |
| [`verification/`](../verification/) | 10 | 가구원 비교 검증(12-09) + 11월 스크린샷 |
| [`edit-controls/`](../edit-controls/) | 3 | 벽·창·가구 조작 개선 계획, 여러 개 선택 검수, 플래너 앱 조사 |
| [`plan-dims/`](../plan-dims/README.md) | 10 | 도면 치수 맞추기 + 시험 스크립트(`bench/`) |
| [`plan-match/`](../plan-match/PLAN.md) | 1 | 도면에서 스캔 자리 찾기 구현 계획 |
| [`scan3d/`](../scan3d/README.md) | 3 | 스캔 3D 정확도 재기 |
| [`superpowers/`](../superpowers/) | 5 | 설계·계획 5건(12-09): 발코니 확장, 가전 자리 실측, 방문 스캔 신청·배정, 방별 벽면 세트 |

### 3.8 3D 모델 제작 — `modeling/` (22개)

가전 종류마다 폴더가 하나씩 있고 구성이 같다(`HANDOFF-v01.md`, `NEXT.md`, 후보·목록 `.md`, `targets.json`, `progress.json`).

- [air-purifier](../modeling/air-purifier/HANDOFF-v01.md) 12-07, [induction](../modeling/induction/HANDOFF-v01.md) 12-03, [tv](../modeling/tv/HANDOFF-v01.md) 12-05, [water-purifier](../modeling/water-purifier/HANDOFF-v01.md) 12-06 (각 20 SKU)

### 3.9 기타

| 위치 | 내용 |
|---|---|
| `images/` | 가전 라인업·제품 모델 이미지 4장(11월) |
| `00_source/` | `README.md`만 있다. CX 보고서 원본과 `report.md`는 저장소 규칙상 커밋하지 않는다 |

## 4. 이 지도를 만들며 눈에 띈 점 (고치지는 않았다)

1. 산출물이 세 겹이다(2절). 어느 것을 제출용 정본으로 보는지 문서에 적혀 있지 않다. v2 README는 "최종산출문서에 넣을 본"이라고만 한다.
2. `docs/jaegon/01~10`은 11-30에 멈춰 있다. 이후 도면·스캔 3D, 하우니, 맞춤가구 기능이 늘었지만 이 초안에는 없다.
3. `STATUS.md` 머리말 날짜(12-13)와 본문 최신 항목(12-14)이 다르다.
4. `team.md`는 "네 명"이고 `AGENTS.md` 팀원 표는 5명이다.
5. 루트 `docs/README.md`와 `docs/templates/`는 `origin/main`에만 있고 `jaegon`에는 없다. 그 README가 안내하는 `docs/members/`는 두 브랜치 어디에도 없다.
6. 코드 기준일이 문서마다 다르다(`1dd3a46`, `cc272656`, `8395cf94`, `661d11b2`, `628ef342`). 오래된 기준의 설명은 현재 코드와 다를 수 있다.
7. `handoff/`와 `builtin-layout/`의 `.plan.md` 일부는 에이전트용 작업 계획서(체크박스 포함)라 사람이 읽을 문서는 아니다.
