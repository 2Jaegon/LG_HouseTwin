# 가구원·영역 입력과 가전 비교 검증

## 동작

- 제품 목록의 정보 상자는 제목과 입력 버튼으로 시작한다. 입력 후에는 정확한 가구원 수, 리모델링 대상 한 곳, 선택 영역의 평수·㎡, 편집 버튼을 표시한다.
- 짧은 입력 순서는 가구원 수 → 리모델링 공간 한 곳 → 기존 영역 선택 또는 새 영역 그리기다. 집 전체 면적은 다시 묻지 않고 기존 프로필 값을 유지한다.
- 기존 영역 편집기의 비정형 꼭짓점·치수·끌기를 재사용한다. 선택 범위는 3D 바닥에도 표시하고 취소 시 표시를 해제한다. 다른 영역을 합치거나 시작 벽을 요구하지 않는다.
- 마지막 영역 확정에서만 영역과 프로필을 저장하고 같은 제품 목록으로 돌아온다. 프로필 저장 실패 시 영역 변경을 복원한다. 모델·수량은 전송하거나 자동 변경하지 않는다.
- 서버가 계산한 추천 SKU 순서를 기본 목록의 최우선 정렬로 사용한다. 사용자가 가격·크기 순서를 고르면 유지한다. 카드의 긴 추천 근거는 제거하고 추천 배지와 명시적인 설치 확인/불가 상태를 표시한다.
- 선택한 주방 영역은 맞춤가구 설계의 초기 영역으로 전달한다. 일반 공간은 `scope: space` 추천 요청을 사용한다.
- 기존 전체 온보딩의 인원 칩을 바꾸면 정확한 인원 값을 함께 갱신한다. 4인 이상과 모름은 정확한 4명으로 확정하지 않는다.

## 변경 위치

- `apps/web/js/comparisonbrief.js`: 초안, 간결한 요약, 기존 영역 편집기 연결, 세 단계 모달.
- `apps/web/js/remodel.js`: 저장/복원과 제품 목록·선택 영역·3D 표시 연결.
- `apps/web/js/kitchenrecommendations.js`: 서버 추천 순서에 따른 제품군 정렬.
- `apps/web/js/applianceentry.js`: 정확 인원·선택 영역 보존, 간결한 카드.
- `apps/web/js/wallrun.js`: 이전 화면에서 선택한 주방 영역 재사용.
- `apps/web/js/homeinfo.js`: 기존 인원 칩 변경과 정확 인원 값의 일관성.
- `apps/web/studio.css`: 요약과 영역 모달의 배치.

## TDD 증거

| 단계 | 명령/결과 | 보장 |
| --- | --- | --- |
| RED `11c5f6e9` | `node --test tests/web/comparison-brief.test.mjs` 실패 (`comparisonbrief.js` 없음) | 새 흐름과 연결을 구현하기 전 테스트 추가 |
| GREEN `8719526b` | comparison-brief, inline-design, kitchen-v2, appliance-entry 42개 PASS | 정확 인원, 단일 영역, 비정형 보존, 실제 클릭 핸들러, 취소·재시도, 저장 실패 복원, 초기 주방 영역, 추천 정렬, 모델·수량 보존 |
| RED `fee3afa9` | `node --test tests/web/homeinfo.test.mjs` 8 PASS / 1 FAIL (`homePeoplePatch` 없음) | 구형 인원 칩 변경 시 정확 인원 충돌 회귀 |
| GREEN `7aa82ee6` | 같은 homeinfo 대상 9개 PASS | 변경한 인원 값만 갱신, 4인 이상을 확정 4명으로 해석하지 않음 |

실제 실행한 확대 검증:

```powershell
node --test tests/web/comparison-brief.test.mjs tests/web/inline-design.test.mjs tests/web/kitchen-v2.test.mjs tests/web/appliance-entry.test.mjs tests/web/homeinfo.test.mjs tests/web/kitchenarea.test.mjs tests/web/appliance-selection.test.mjs tests/web/appliance-first.test.mjs tests/web/appliance-editor.test.mjs tests/web/appliancepicker.test.mjs tests/web/planflow.test.mjs tests/web/panelstate.test.mjs
```

결과: **136 PASS / 0 FAIL / 0 SKIP**.

```powershell
node --test --experimental-test-coverage --test-coverage-include=apps/web/js/comparisonbrief.js tests/web/comparison-brief.test.mjs tests/web/inline-design.test.mjs tests/web/kitchen-v2.test.mjs tests/web/appliance-entry.test.mjs
```

최종 결과: **45 PASS**. 새 모듈의 줄 커버리지 **100%**, 분기 **95.62%**, 함수 **95.56%**. 저장 중 이동과 늦은 응답 정리 회귀까지 포함한다.

`GRAPHIFY_BACKEND=none`으로 `graphify update .`를 실행해 코드를 갱신했다. API 키나 LLM은 사용하지 않았다.

## 검증 범위

초기 UI 작업은 모델 자산 없는 sparse checkout에서 수행했고, 통합 작업 디렉토리에서 전체 모델 계약과 실제 Chrome을 추가 검증했다. DOM fixture 테스트는 실제 모달의 이벤트 등록·확정·실패·취소 콜백을 실행하며, SVG 좌표와 끌기는 기존 `kitchenarea` 테스트를 함께 실행했다. 실제 프로젝트 저장 데이터나 공개 공유 페이지에는 쓰지 않았다.

격리8014/p_001의 실제 Chrome에서 초기 제목·버튼만 표시, 4명 이상 추천 상단, 6명→다용도실→4×3m 영역 확정→동일 목록 복귀, 모델·수량 보존, 취소·스크롤·새로고침 복원을 통과했다. 프로필 저장 응답을 지연시킨 상태에서 다른 화면으로 이동해 입력창 제거와 늦은 응답 차단까지 확인했다. 브라우저 예외0·사용자 서버/공개 프로젝트 쓰기0.

최신 jaegon `c3408329` 통합 후 웹 전수 **953 PASS**. 서버는 자원 부족 때문에 완료된 `--all` 파일 묶음과 최신 변경 영향 검사82개를 대조했다. 최종 수집5,240개 중 **5,236 PASS / 1 SKIP / 3 XFAIL**, 누락0·미해결 실패0. 반복 실행을 중복 집계하지 않았다. 자세한 자산 계약·초기 I/O 실패·보존 절차는 [통합 인수인계](../handoff/2026-12-09-r7-comparison.md)에 기록했다.

설치 판정은 서버 결과를 그대로 표시한다. 가구원 수와 면적에 따른 참고 추천을 설치 적합 판정으로 바꾸지 않는다.
