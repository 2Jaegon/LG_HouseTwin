# 책상 위 와인셀러 설치 여유 회귀

기준: 통합 `490f395c`를 `work/appliance-portable-clearance`에 합친 상태. 전체 검사에서 실패한 `test_on_top.py::test_mini_wine_cellar_sits_on_a_desk_but_auto_place_keeps_it_on_the_floor`를 조사했다.

## 원인

자동으로 배치한 책상은 `w8` 벽 앞에 붙는다. 책상 가운데의 W0082GLE은 상판 높이 0.73 m를 정상 인식하지만 뒤 여유가 **63 mm**다. 등록된 제조사 최소 뒤 여유는 **100 mm**이므로 미리보기와 실제 배치 모두 `clearance_blocked`·`appliance_site_ventilation_back`으로 불가를 알리는 것이 맞다. 기존 테스트가 설치 여유 부족 위치를 양성 사례로 사용했다.

## 변경

- 벽붙임 책상 음성 사례를 추가했다. 상판 인식은 유지되고, 뒤 여유가 100 mm 미만이며 실제 배치에 공식 뒤 여유 부족 경고가 남는지 확인한다.
- 기존 양성 사례는 책상을 앞쪽으로 200 mm 옮긴다. 미리보기에서 뒤 여유가 100 mm 이상이고, 실제 수동 배치는 상판 위에 놓이며 `no_fit`이 아닌지 확인한다. 이후 같은 모델의 자동 배치는 바닥을 쓰는 기존 단언도 유지한다.
- 생산 코드·카탈로그·공식 설치 기준을 바꾸지 않았다.

## 검증

- RED: 기존 실패를 재현했다. 음성 사례를 추가한 `cfbf8985`와 실제 응답 코드·부족 수치를 확인한 `71a2a525` 이후 `-k mini_wine`: **음성 1 통과, 기존 양성 1 실패**.
- GREEN: `.venv/Scripts/python.exe -m pytest tests/integration/test_on_top.py tests/integration/test_all_appliance_site_api.py tests/integration/test_appliance_site_answers_api.py tests/unit/test_all_appliance_site.py tests/unit/test_jiyeon_appliance_site.py -n0 -q --tb=short`: **133 통과**. 상판 배치 파일 전체 8건이 포함된다.
- `git diff --check` 통과. `graphify update .`로 테스트 변경을 반영한다. 테스트만 바꿔 별도 제품 코드 coverage·typecheck·빌드는 적용 대상이 아니다. 전체 회귀는 통합 담당이 이어서 수행한다.

사용한 스킬: ECC `tdd-workflow`, `verification-loop`, `git-workflow`. 사용한 도구: graphify, pytest, Git. 운영 배포는 하지 않았다.
