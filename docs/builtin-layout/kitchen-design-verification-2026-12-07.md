# 실제 주방 설계 검증 · 2026-12-07

시작 커밋 b519ea5에서 개발하고 최신 `origin/jaegon` 12c25994를 통합했다. 로컬 jiyeonson-app에 반영하는 작업이다. [계약과 단계](../../plans/kitchen-planning-e2e.plan.md), [설치 공식 출처](kitchen-install-sources-2026-12-07.md).

## 동작

- 전체: 범위 → 선택한 한 영역/새 영역 → 기존 가구·현장 조건 → 모델/대수 → 실제 배치안 → scene_state 3D → 최신 조건 재검증 후 저장. 시작 벽은 요구하지 않는다.
- 한 면: 실제 벽과 사용할 s 구간을 지정한다. 모델/수량을 모두 넣지 못하면 부족 공간·미배치 사유를 반환하며 부분안을 전체 선택으로 적용하지 않는다.
- 선택 경계와 실제 벽은 구분한다. 벽 교차 구간을 분리하고 가구·가전·사용 공간의 변 전체를 검사한다. 다른 영역을 합치지 않는다.
- 일자·ㄱ·ㄷ·11자·아일랜드·반도형을 실제 벽·문·창·유지 물건으로 검사한다. 아일랜드는 수납/싱크+식세기/인덕션/복합형이며 기능과 설비가 함께 이동한다. 가전 본체는 축소하지 않는다.
- 설치 상태 → 장애물을 피하는 보행 경로 → 미관의 사전식 순위다. 설치불가 안을 제외한다. 공사 의향·후드 도형은 설치 근거가 아니다. 확인 필요 상태를 저장했다고 적합으로 바꾸지 않는다.
- 천장 마감과 좌석 뒤 상판은 별도 실제 부재다. 웹·정면도·GLB·Blender가 동일 좌표를 사용한다. 실측/입력/스캔/미상 출처를 보존하고 주방 영역 밖 천장과 가전 치수는 변경하지 않는다.

## TDD 기록

각 RED는 구현 전 실행한 실패다. 원 작업트리 커밋은 통합 작업트리에 순서대로 cherry-pick했다.

| 범위 | RED | GREEN 실행 |
|---|---|---|
| 영역·시작 벽·수량·구간·stale·null | 8e6ce53, 12 failed | cd15211, 12 passed |
| 기능 프로그램·실제 경로·순위 | 2b901c4, 8 failed | ecac3a2, 8 passed |
| 후드·설비·in_cab·출처 | 8d69dcb, 34 failed; 추가 4018ee1/bcecb06 | 41e0001, 160 passed; a74ee72→32b33b5, 165 passed |
| 영역 우선 웹·수량·설비·저장 | 72165c3, 10 failed; 후속 70d2c6e | 68806fe/d262320, 웹 393 passed |
| 천장 부재·출처 전환·해제 | b8ce68b, Python22 failed/1 passed, JS3 failed | 059a679, Python89/API17/JS18 passed |
| 선택 영역 천장·출력 일치 | 1e397d1, 7 failed; 918bb3a | 276d827, Python103/API24/JS21 passed |
| 실제 섬 기능·후드 제외·저장 동등 | 252a86a, 3 failed | f173a91, 집중 23 passed |
| 벽 손질대·미상 출입구·기존 회귀 | 8f8f6fa, 2 failed | e5434d4, 42 passed |
| 실제 좌석 상판·토큰 제거 검사 | 1aa5e16, 1 failed/1 passed | e82d76d, API13 passed |
| 반도형·기존 추천 우선순위 | 9b8bd77, 2 failed | a465a4f, 29 passed/2 skipped |
| 좌석 수에 따른 가변 모듈 | 5ab3453, 1 failed | baba163, 10 passed |
| 조건 상세 접기·정렬 표시 | 3136061, 4 failed | 93613f3, 웹397 passed |
| 레퍼런스 순위·실제 식세기 높이·영역/적용 조건 | 79f8074, b282fe6; 식세기 높이 별도 RED | 5f8244e, 43 passed |
| 복수 영역과 벽 한 면 문맥 분리 | d580b12, RED | 6d911fd, 27 passed |
| 재생성 시 이전 배치 교체·다른 영역/섬 보존·소유권 | 918b205, b9ce7e2, 7cfe1a0, RED | d02fde8, 35 passed |
| 최신 영역·수량·설치 조건으로 재맞춤 | 70cdf5c, RED | 24d0b69, 관련30 passed |
| 공식 매입부 설치불가 재맞춤 차단 | 21ffbcd, RED | 4d70524, 관련9 passed |
| 후드 미상이어도 LG 공식 최소 높이 위반 차단 | 4d98486, 6 failed/5 passed | 9ef7b56(통합9fe9c7e), 관련182 passed, 128.76초 |
| 같은 직선 위의 떨어진 경계·유효 오목 영역 | c33002b, 12 failed/5 passed | a777109(통합1f53d21), 신규17/관련43 passed, 6.45초 |

최종 순수 모듈·설치·API 집중 측정 315 passed(91.17초): kitchen_design 98%, kitchen_island 99%, kitchen_area 89%, kitchen_install 98%, ceiling_finish 96%, 다섯 모듈 합계96%(536 statements/23 miss). kitchensite JS line100%/branch94.34%/function100%. 측정 범위가 달라 프로젝트 전체 커버리지로 표현하지 않는다.

## 실제 검증

첫 전체 회귀: 3,865 passed / 6 failed / 2 skipped / 3 xfailed, 723.02초. 새 추천 순서에 종속된 기존 fixture와 사용 공간을 허용하지 않던 얇은 영역 가정, 재맞춤 경로를 보정했다.

최신 jaegon을 통합한 a8bde9c에서 두 번째 전체 회귀: **3,902 passed / 0 failed / 2 skipped / 3 xfailed, 657.79초**. 이 전체 실행 뒤 후드 최소 높이와 평행선 교차의 두 순수 판정을 추가 보정했다. 마지막 소스1f53d21에서 설치·기하·천장·미리보기·적용 관련19파일 **315 passed / 0 failed, 91.17초**와 위 커버리지를 확인했다. 전체 결과를 이후 커밋에서 다시 실행한 것으로 표현하지 않는다.

- Python: 원 가상환경 + 작업트리 우선 경로, `tests --all -q -n6 --durations=10`. 실제 AI 키는 빈 값, 테스트 저장소는 임시 디렉토리.
- 최종 집중: `tests/unit/test_kitchen_{area,region_exact,collinear,functional,install,ceiling_surface}.py`, `test_cooktop_install.py`, `test_utility.py`, `test_ceiling_finish.py`와 통합 `test_kitchen_{install_adapter,zone_area,design_contract,plans,realism,reference_scope}.py`, `test_hood.py`, `test_home_utility.py`, `test_ceiling_finish_api.py`, `test_assembly_refit.py`; `--all -q -n6 --cov=core.kitchen_area --cov=core.kitchen_design --cov=core.kitchen_island --cov=recommender.kitchen_install --cov=recommender.ceiling_finish --cov-report=term-missing`.
- 웹: `node --test tests/web/*.test.mjs` → 417 passed / 0 failed, 1.94초.
- 브라우저 CUA: 로컬8011의 별도 검증 집에서 두 영역 중 둘째 선택 → 같은 G646MEE021 2대 + BEI3HRBLE 1대 → 16개 규칙 후보 → 실제 3D 모델 3개 표시 → 적용 → 편집기 종료/저장 장면을 확인했다. 원본 집을 수정하지 않았다.
- 브라우저 벽 한 면: 실제 벽 선택 → 끝 구간을 키보드로1500mm로 변경 → G646MEE021 2대 선택. 후보0개·466mm 부족·두 가전 이름·적용 버튼 없음으로 확인했다. 자바스크립트 콘솔 오류는 없었다.
- Blender5.3: `tests/manual/verify_kitchen_ceiling_blender.py` 실제 메시 검증. 오목 선택 천장8㎡·2800mm, 기존 천장에 같은 구멍·영역 밖 유지, 후드 마감12개와 800×30×300mm 좌석 상판의 실치수를 확인했다. THREE ShapeGeometry도 48−8=40㎡ 구멍 면적을 검증했다.
- Graphify: `GRAPHIFY_BACKEND=none`의 code-only extract/cluster, LLM 의미 추출 없음. 마지막 소스8507 nodes/22041 edges. `compileall`, `git diff --check`, 환경 파일 미추적·변경 없음 검사 통과.

## 현장 확인

검증된 국내 호환 후드 모델 규칙이 아직 없어 임의 LG 후드일체형이나 해외 SKS/타 브랜드로 대체하지 않았다. 후드 공식 설명서·호환·높이 범위·구조 지지·보/천장 단차·배기/배출구·전원과 접지·타공/지지·방열/정비 개방면적·급배수/호스 연결은 미확인일 때 check다. 현장에서 불가로 확인한 필수 조건은 blocked로 제외한다.

NKBA·Houzz·IKEA 한국·LX Z:IN 링크는 디자인 참고다. LG 공식 모델별 설치 치수와 섞지 않는다. 기존 HRBLE 설명서 URL의 이번 재접근 실패 및 기준면이 다른 식세기20mm/일반75mm는 출처 문서에 명시했다.

## 주요 파일

`api/main.py`, `core/service_plans.py`, `service_layouts.py`, `service_assembly.py`, `kitchen_area.py`, `kitchen_design.py`, `kitchen_island.py`, `service_cooktop.py`, `recommender/kitchen_install.py`, `ceiling_finish.py`, `runs.py`, `cabinet.py`; 웹 `planflow.js`, `wallrun.js`, `kitchenarea.js`, `planclient.js`, `kitchensite.js`, `ceiling.js`, `cabinet.js`, `viewer.js`, `sw.js`; worker GLB/Blender.

적용한 작업 지침: ECC blueprint, TDD workflow, verification-loop, git-workflow, codebase-onboarding 및 저장소 Graphify/분리 작업트리 규칙. 로컬 문서 형식과 컴퓨터 사용 절차를 유지했다.
