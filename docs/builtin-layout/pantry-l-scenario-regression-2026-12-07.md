# 팬트리 L형 편집 시나리오 회귀

기준 `5796527`, ECC `tdd-workflow`·`verification-loop` 적용. 환경 파일·원본 clone·공유 서비스/renderer 소스는 이 후속 작업에서 변경하지 않았다.

## RED

`test_B_l_shape_ceiling_pantry_to_glass_colour_keeps_counter_and_corner`가 첫 추천 L형의 spec에 `pantry=True`를 덧붙인 뒤 HTTP 200만 확인했다. 실제 응답은 `ok=False`였으며, 저장되지 않은 `cab_runs`를 읽으며 KeyError가 났다. `40dd5d8` 체크포인트에서 응답의 실제 적용 성공도 확인하도록 추가하여 명확한 RED를 재현했다.

현재 우선순위로 고른 첫 L형은 3,800×3,000mm mid 주방의 유효 **2,580mm** 구간에 냉장고·600mm 팬트리·싱크·선택 DW를 요구한다. **464mm 부족**은 올바른 거부다. 테스트가 순위 변화에 따라 다른 설계를 만들던 문제와 구분한다.

긴 벽에 넣는 엔진 생성 팬트리 L형도 검사했다. 기존 세척 순서는 DW를 코너 끝에 두어 문 앞 **73mm**가 공식 **590mm**보다 부족했다. 팬트리만 400mm로 줄여도 잔여 수납이 싱크 앞에 배분되어 이 73mm는 유지됐다. 단순 폭 축소나 판정 완화로 해결하지 않았다.

## 통합 수정과 GREEN

별도 세척 코너 TDD `9507172 → f4201ee`를 통합했다. 0mm 코너에서 인접 싱크와 DW의 실제 순서를 바꾸어 DW 문 열림을 확보하는 한정된 planner 수정이며, 가전 모델·치수·수량·벽 구간을 바꾸지 않는다. 해당 구현의 6개 단위 검증은 별도 작업의 근거를 따른다.

이 편집 시나리오는 추천 순위와 독립적으로, 동일 엔진 `_all_candidates`에서 실제 생성되고 `blocking`이 없는 팬트리 L형을 고른 뒤 API로 적용한다. 상위 4개에 특정 기능이 항상 존재한다고 요구하거나 첫 L형을 검증 없이 다른 spec으로 바꾸지 않는다. 기존 천장 2,400mm 재조정 → 팬트리의 냉장고 높이 정렬 → 유리장 교체 후 깊이·높이 유지 → 전체 색 → 연속 상판·코너 유지 검증을 모두 유지했다.

별도 음성 시나리오는 엔진이 만든 짧은 벽 팬트리 L형의 적용이 `no_room`으로 거부되며 `scene_state`가 전혀 저장되지 않는지 확인한다. mid fixture 크기와 590mm 규칙은 그대로다.

```powershell
..\LG_HouseTwin\.venv\Scripts\python.exe ..\run_kitchen_tests.py --repo . tests/integration/test_builtin_scenarios.py tests/unit/test_kitchen_washing_corner.py -q -n0 --tb=short
```

실제 실행 **13 passed in 21.73s**: 고객 시나리오 7개와 세척 코너 단위 6개. 수정 Python 테스트 AST 파싱 및 `git diff --check`도 확인한다. 이 후속 변경은 테스트 선택·거부 보장과 근거 문서이며 새 pure production module이 없어 별도 신규 코드 coverage 산정 대상은 없다. 전체 프로젝트 회귀는 ROOT가 통합 검증한다.
