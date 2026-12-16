# 모델별 설치 실측의 편집기 연결 (2026-12-16)

기준 앱은 jaegon 69e60551이다. 모델별 규칙 작업 f75a7dbe를 일반 로컬 merge한 뒤 연결했다. 판정 대상은 해당 자료에 있는 오븐14·세탁56 SKU이며, 그 밖의 SKU에는 새 판정·질문을 붙이지 않는다.

## 연결된 동작

- 기존 `Service`의 자유 배치·엄격 배치 미리보기와 저장 재판정이 같은 `evaluate_appliance_site`를 사용한다. 기존 공간 판정 위에 더 나쁜 설치 조건을 제한으로 붙이며, 기존 충돌·설치 판정을 지우지 않는다.
- 오븐의 실제 지지면이850mm보다 낮으면 실제 배치 이유와 설치 확인의 `support_height` 모두 no_fit이다. `oven_tall`의 최종 `_cabinets_sync` 이후에도 다시 적용하므로 장 판정이 이를 적합으로 덮지 않는다.
- 기존 설치 확인 화면에 수도 위치 선택, 실측 수치, 배수 방식, 키트 모델명, 현장 확인을 유형에 맞게 표시한다. 사진 첨부·기존 숫자 답변·고객 확인의 의미는 보존한다. 일반 하우니·카탈로그 진입은 변경하지 않는다.
- 기존 install-answer API가 짧은 선택 문자열을 받도록 확장했다. 정확한 현재 모델의 선택지·수치 타입을 저장 전에 검증한다. 잘못된 답은 기존 선택과 답변을 바꾸지 않는다.
- 고객이 수도 도면 방향을 고르면 그 도면의 실측 질문을 보여 주되 확인된 설치 조건으로 승격하지 않는다. 공식 미확인 문 각도·총 호스 길이·실제 직렬 체결 치수에는 임의 확인 양식을 만들지 않는다.
- 답변마다 현재 공간·배치·직렬 연결의 지문을 저장한다. 이동·회전·주변 조건·적층 변경 뒤 기존 실측은 현재 확인으로 사용하지 않는다. 기존 답변과 선택값은 보존하고 다시 확인하도록 표시한다.
- 사용자 입력은 고객 근거로 저장한다. 기사 확인이나 모델별 공식 미확인 조건을 고객 체크로 충족시키지 않는다. 키트의 문서상 조합 일치와 실제 체결·높이 검증을 분리한다.

## 검증

- RED: 실제 API5실패·1통과, 신규 입력 UI4실패, 고객 수도 방향 뒤 실측 질문 노출1실패. 체크포인트 bdc271bd.
- 기존 자유·엄격 배치·맞춤장·세탁 적층 API를 포함해170개 통과. 초기1건은 sparse checkout에 기존 handoff/index 메타데이터가 없어 생긴 실패였고, 원본 두 파일만 복원한 뒤 전부 통과했다.
- 최종 요약 중복 입력 정리 이후 관련 실측·정수기94개, UI5개 통과. 실제 API8개에는 오븐장750→850mm 재조정·같은 제품ID·재조회, 세탁56의 수도 방향/직렬 조합 변경/키트 수정/미확인 상태 보존을 포함한다.
- 커버리지: `core.service_appliance_install`87%, `recommender.appliance_site`98%, 합계93% (248문장 중17미실행).
- 실제API는 격리 SQLite·TestClient를 사용했다. 실제 방문 신청·AI 공급자 호출·운영 DB 변경은 없었다.
- Python/JS 문법 검사·diff 검사 통과. graphify는 `GRAPHIFY_BACKEND=none`으로 갱신했다.

실행 명령:

```
uv run --offline --no-sync --with coverage python -m coverage run --source=core.service_appliance_install,recommender.appliance_site -m pytest tests/integration/test_appliance_site_answers_api.py tests/unit/test_jiyeon_appliance_site.py tests/integration/test_water_install_audit_api.py tests/unit/test_water_install_audit.py -n0 -q --tb=short
node --test tests/web/installanswers.test.mjs
```

사용 스킬은 ECC codebase-onboarding, tdd-workflow, verification-loop다. 전체 통합 검사·브라우저 검수·SW 버전 갱신은 부모 작업 브랜치에서 수행한다. 이 하위 작업에서는 push·원격PR·머지·배포하지 않았다.

## 후속 독립 검토: 부적합 입력 재편집

WU523AWB의80mm 타공이 no_fit이 된 뒤에는 `feasibility.open`에서 빠져 수정 양식도 사라지던 문제를 고쳤다. 기존 `feasibility.checks`의 공개 질문 method만 재사용해 충족/불충족 여부와 관계없이 입력을 수정할 수 있게 한다. 충돌 이유·실제 공간 계산·공식 검토 전용 항목은 입력 양식으로 복제하지 않는다. `install-check` 응답은 모든 LG 제품의 기존 답변을 보존한다.

- RED: 입력UI1실패, 실제API1실패(`answers` 누락). 체크포인트 e6d2603f.
- GREEN: UI7개·관련실측/물API·규칙36개 통과. 실제API80→28수정 후 재조회값28, 고객 실측 항목pending 유지.
