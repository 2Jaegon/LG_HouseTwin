# 일반 냉장고 자동 생성 장 치수 회귀

작업 브랜치: `work/appliance-portable-clearance`. 기준 `e44023ee`에서 이어서 수정했다. 사용자가 고른 냉장고를 기존 배치에서 다시 쓰는 하우니 설계가 빈 주방안을 내는 전체 회귀 실패를 다뤘다.

통합 브랜치 `work/appliance-clearance-all`에서는 `8677a506`(RED)·`490f395c`(GREEN)으로 반영했고 동일 26건을 다시 통과했다. 아래 원본 커밋은 분리 작업 당시 기록이다.

## 원인과 수정

`M616GBB0M1`의 장은 기본 내폭 922 mm에서 끝 마감판 18 mm를 빼 904 mm가 됐다. 본체 914 mm보다 작아 올바른 본체 초과 판정에 걸렸고, 모든 주방 후보가 탈락했다. 공식 장 규칙이 없는 모델에서 `suggest(None)` 뒤 기본 외경을 그대로 쓰는 것이 원인이었다.

새 장이고 외경을 직접 지정하지 않은 일반 냉장고에 기존 `size_bay`를 적용했다. 모델 본체·등록된 설치 여유·측판·끝 마감판을 합쳐 외경을 계산한다. 공식 장 규칙이 있는 모델은 기존 `suggest`를 쓰고, 직접 지정한 외경과 기존 장 실측은 유지한다. Fit & Max, 식기세척기 예외, 본체 초과 판정, 영역 제한, 선택 모델·수량 코드는 바꾸지 않았다. 제조사 근거가 없는 설치 조건은 여전히 확인이 필요하다.

## 테스트 먼저 기록

| 단계 | 커밋 | 검사와 결과 |
|---|---|---|
| RED | `8ef2217e` | 새 회귀 13건과 기존 실패 1건: 12 실패, 2 통과. 내폭·깊이 부족 및 기존 냉장고 후보 소실을 재현했다. |
| GREEN | `e0115a82` | 새 회귀 13건과 `test_hauni_design.py` 전체 13건: 26 통과. |

재현 명령은 `.venv/Scripts/python.exe -m pytest tests/integration/test_ruleless_fridge_generated_size.py tests/integration/test_hauni_design.py::test_a_fridge_you_placed_goes_into_the_plan_instead_of_a_second_one -n0 -q --tb=short`다. GREEN은 두 번째 대상을 `tests/integration/test_hauni_design.py` 전체로 넓혔다.

새 테스트는 M616GBB0M1·D646GBB021·T873MEE111과 마감판 없음·왼쪽·오른쪽·양쪽 조합에서 생성된 폭·높이·깊이가 본체와 확인된 여유를 보존함을 검사한다. 기존 배치 모델이 모든 유효 후보에 남고 미리보기로 저장 배치가 바뀌지 않음도 검사한다.

## 추가 검증

- `test_runs_api.py`, `test_assembly_api.py`, `test_assembly_refit.py`, `test_kitchen_zone_area.py`, `test_appliance_preselection_api.py`, `test_cooktop_cabinet_dimensions_api.py`, `test_owned_dishwasher_cabinet_service.py`, `test_cabinet_fit.py`, `test_room_sets.py`, `test_cabinet_body_overflow.py`: 133 통과, 기존 스타일러 기대값 1 실패. SC5GMR80S에 등록된 설치 여유를 기존 테스트가 본체 치수와 비교한 실패이며, 통합 담당이 별도 `4e1fb787`에서 수정했다. 이 작업에서는 해당 테스트를 바꾸지 않았다.
- 변경 함수 실행문 확인: 새 회귀와 `test_runs_api.py` 28건 통과. 공유 환경에 coverage 패키지가 없어 표준 `sys.settrace`·`threading.settrace`와 `dis.findlinestarts`로 `_run_cfg`를 추적했다. 43개 실행문 중 40개 실행, **93.0%**. 미실행은 기존 오류 처리 149·153행과 기존 장의 실측 초기값 161행이다. 변경 분기는 실행됐다.
- `git diff --check` 통과. 변경 diff 검토와 `graphify update .` 완료. 카탈로그 데이터·판정 코드·환경·비밀값은 변경하지 않았다. Python 문법과 import는 pytest 실행으로 확인했다. 별도 lint/typecheck 설정과 도구는 이 검증에 추가하지 않았다.
- 전체 `--all` 검사는 통합 담당이 수행한다. 이 분리 작업에서는 push·merge·배포를 하지 않았다.

사용한 스킬: ECC `tdd-workflow`, `verification-loop`, `git-workflow`. 도구: graphify, pytest, Git, Python 표준 실행 추적.
