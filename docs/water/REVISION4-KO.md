# 정수기 추가 설치 판정 — 2026-12-04

상태: 개발 구현 및 자동 테스트 완료, 전체 납품 완료 기준 미충족.
기존 Fusion/STEP/BLEND/GLB와 부품 이름·제어 계약은 유지했습니다. 다른 가전 및 운영 사이트는 수정하지 않았습니다.

## 추가 구현

- `tools/water/installation_review.py`: 기존 규칙을 재사용하는 실행 함수 `evaluate_installation(model, site)`.
- 항목별 `space_fit` 공간 적합 / `work_required` 추가 작업 필요 / `blocked` 현재 조건 불가 / `unknown` 확인 필요. 기존 `verdict`도 유지합니다.
- 모든 결과에 `input_evidence`, `comparison`, `reason`, `measurement_point`, `prerequisite_work`, `rule_basis`, `work_scope`를 제공합니다. 공식 출처가 없는 경로 안전 검사는 프로젝트의 보수적 검사이며 LG 공식 수치로 표기하지 않습니다.
- 스캔 및 출처 없는 체크 입력은 적합을 확정하지 않습니다. 실측 또는 현장 확인 근거가 있어야 항목별 적합이 가능합니다.
- 급수 실제 폴리라인의 연속성, 아일랜드 단절, 통로 횡단과 보호 경로, 통로 박스와 경로 선분 교차를 검사합니다. 배수가 싱크 연결로 확인된 SKU에만 배수 경로 검사도 적용합니다. 현재 대상의 배수 미확인은 유지합니다.
- 경로 수정 및 본체 이동 이후 기존 경로 확인을 그대로 재사용하지 않습니다. 타공 통과 필요와 상부 출수부 고정 타공은 별도 항목입니다.
- 상판 재질·두께·고정 타공은 정확한 SKU 기준이 확인될 때만 비교합니다. 공개되지 않은 값은 비어 있어도, 현장값을 입력해도 확인 필요입니다.
- 기존 하부장 유효 공간·실측 장애물·별도 구성품·정비 공간 검사에 본체 인출과 필터 교환 경로 확인을 추가했습니다. 숨김은 렌더링만 변경합니다.
- 데스크 출수부 상하 이동 범위와 장애물의 추정 경로 간섭을 추가했습니다. 회전 및 상하 이동 피벗·외형이 추정인 경우 간섭 확정으로 승격하지 않습니다.

## 개발자 연결

기존 `water_service.py`는 새 함수를 호출합니다. `setup_editor.py` 실행 후 정수기 전용 편집기 오버레이에 새 제어기와 결과 카드를 반영합니다. 기존 원본 편집기 파일은 직접 덮어쓰지 않습니다.

추가 입력 UI: 공사 허용 범위, 입력 근거, 급수 연속성·횡단·보호 확인, 본체 인출·필터 교환, 통로 박스. 상판 세부값·항목별 작업 계획은 기존 상세 JSON 입력/API로 연결합니다. 작업 계획의 현장 타당성을 확인하는 절차는 자동화되어 있지 않습니다.

`site.work_scope`: `none` 무수정 / `furniture` 가구 일부 수정 / `utilities` 전기·배관 검토(가구 수정 포함) / `unknown` 모름.

`site.evidence[row_id]`: `{ "kind": "measured|site_verified|scan|unknown", "measurement_point": "실측 기준점" }`.

`site.work_plans[row_id]`: `{ "category": "furniture|electrical|plumbing", "action": "구체적 선행 작업", "feasibility": "verified|unknown", "completed": false }`.
허용 범위에 속하고 구체적인 작업의 타당성까지 확인된 불합격 항목만 추가 작업 필요로 표시합니다. 완료 체크만으로 적합으로 바뀌지 않으며 시공 후 새 실측을 입력해야 합니다. 종합 상태 우선순위는 현재 조건 불가 → 확인 필요 → 추가 작업 필요 → 공간 적합입니다.

`site.routes.supply`: 기존 `points_mm`, `confirmed`, `pose_revision`에 `continuous`, `crosses_walkway`, `protected_crossing`을 추가합니다. 값 미확인은 `null`. 경로는 세계 좌표 mm입니다. `walkway_volumes_mm`은 기존 박스 형식 `{id,min:[x,y,z],max:[x,y,z],verified}`입니다.

샘플 `review-samples.json`과 `test_installation_review.py`의 규격은 **합성 검수용**입니다. LG 제품 계약이나 카탈로그로 가져오지 마세요. 실제 SKU 계약은 `models/lg/water-purifiers/<SKU>/metadata/contract.json`에 있습니다. 공식 출처·적용 SKU·확인 범위는 기존 계약, sources.json 및 REVISION3-KO.md를 참조하세요.

## 검증 및 남은 범위

자동 검증: 기존 규칙 14, 형상 6, 추가 설치 규칙 12, 서비스 17, Three.js 동작 6 = 55개 통과. JS 4개 파일 구문 검사 통과. 숨김 유지, 같은 SKU 인스턴스 분리, 저장 후 서비스 재개, 중간각도 간섭은 자동 검증 범위입니다. 실제 편집기 버튼 조작·브라우저 새로고침으로 수행한 6대 시나리오 완료 증거는 아닙니다.

미완료: 실제 브라우저 UI/HTTP 검수(로컬 접속 실패), 제품별 정확한 피벗·연결 포트·필수 외장품 구성 및 치수, 정확한 정비 공간·배수 요구, 공식 도면에 의한 외관 90점 초과 검증, 실제 설치 검증. 본체 인출의 연속 3D 경로 해석과 상판 전체 지지면 다각형 해석은 현장 확인 입력을 필요로 합니다. 수치 없는 제품 조건을 다른 SKU에서 복사하지 않았습니다.

현장 확인: 실제 호스 경로와 길이·보호, 급배수·전원, 상판 재질·두께·타공 허용, 문을 연 개구부 및 유효 공간, 숨은 배관·트랩·서랍·보강대, 필터 교환과 본체 인출, 외장 옵션의 실재 여부와 치수. 공사 허용이나 하우니 설명만으로 설치 확정을 내리지 않습니다.
