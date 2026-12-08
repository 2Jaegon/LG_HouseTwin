R7 추가 회귀 테스트 원본이다. 적용 payload 49파일에는 테스트나 기존 테스트 수정이 포함되지 않는다.

최신 cc272656 HouseTwin의 새 격리 복사본에 R7 payload를 적용한 뒤 이 폴더의 `tests/` 파일만 같은 위치로 복사한다. 기존 `tests/integration/test_laundry_stack_service.py`의 격리 fixture를 재사용한다. 실제 프로젝트 storage를 테스트용으로 지정하지 않는다.

웹 검사는 `node --test tests/web/*.test.mjs`로 실행했다. 추가 `laundry-r7-motion.test.mjs`는 단품 0/중간, 원바디 2문 독립, GLB 지연 준비 및 공식 직렬 기존 두 ID의 문 조작을 검증한다. 실제 WebGL/8010 수용 검사는 별도다.

v216 문구 보강의 `laundry-r7-copy.test.mjs`는 건조기의 하단 세탁기 후보와 모순되는 빈 상단 후보 안내가 없는지, 15 mm 안내가 직렬 표시 상태에서만 나오는지 검사한다. 기존 `laundrypanel.test.mjs`는 미리보기 전에도 15 mm를 요구했으므로 `laundrypanel-copy-test-update.patch`를 격리 테스트 복사본에만 적용해 미리보기 전 없음/미리보기 후 추정 안내 있음을 검사한다. 실제 앱 테스트 파일이나 적용 payload에는 이 패치가 포함되지 않는다. 최종 전체 웹 검사는 `node --test --test-concurrency=4 tests/web/*.test.mjs`에서 899 PASS/4 기존 skip이었다. 첫 무제한 동시 실행의 기존 경로찾기 200 ms 성능 검사 1회 실패도 QA 로그에 남겼다.

Python은 기존 `run_kitchen_tests.py --repo <격리앱> tests/integration/test_host_r7_*.py --all -q` runner를 사용한다. Windows에서 USD를 포함한 전체 검사는 ASCII Windows Temp basetemp와 기존 Git Bash PATH가 필요했다. provider key는 runner가 비운다. `StrictFloat`의 JSON 정수 0·50·모델별 끝 각도를 실제 FastAPI TestClient로 검증하고 문 상태 저장 중 `_rebuild` 호출을 금지했다.

v217 `test_host_r7_site.py`는 읽기 응답의 DB 무저장·신규 ID 없는 판정·같은 검색 사유·공간 불가 우선·다른 가전 유지·핀/임의 승인으로 통과 금지를 검사한다. 현재 상품 판매 필터를 우회해 신규 구매 목록을 늘리지 않는다. `laundry-r7-site-ui.test.mjs`는 공통 카드의 unknown 사유, `open=false`인 중간 50°의 열림 처리, 표시 AABB의 중립 설명을 검사한다. 최종 집중 Python 102 PASS, 웹 902 PASS/4 skip이다. 실제 8010 문·좌표·프로젝트 보존 검수와 현장 승인 여부는 별도로 기록한다.

v218 `test_host_r7_height.py`는 1800/1970/1980/1990/1995/2000/2030 mm에서 미확인 장착 높이를 불가로 확정하지 않는지, 하단 단품 900 mm 외형 위반·평면/벽·공식 역방향 불가와 무저장을 유지하는지 검사한다. RED8→GREEN10, 기존 회귀 포함112 PASS다. 이전 `1800mm=불가` 및 `2020mm=추정간격+상부여유 때문에불가` 기대값을 `laundry-stack-height-test-update.patch`로 격리 QA에만 정정한다. 본체 높이 합은 공식 설치 최소 높이라는 근거가 아니다. v217 전체5073 PASS/잔여1건은 이전 manifest 증거로 명시하고, v218 전체 Python 재실행으로 표기하지 않는다.

`v218-evidence-reuse.json`은 v217 실제 호스트를 읽어 `_laundry_cap` 한 함수만 변경됐고 문 API·초기 복원·runtime JS·56 GLB가 그대로임을 증명한다. v217의56모션/20원바디 독립 증거는 해당 이전 manifest의 증거로 재사용하고, v218 cold56 복원·판정·새 높이 경계·4공식 직렬은 별도 실제 편집기 검수다. 서비스워커는 버전 문자열만218로 바뀌므로, sw를 포함한 파일6개가 전부 바이트 동일하다고 주장하지 않는다.

v219 구매 회귀는 JS3/서버3 RED를 먼저 확인했다. 같은 실제 pure pricing 함수의 false/0 표현·미지원필드 비추정·중복/unknown 가격·대표 냉장고/식기세척기 금액 및 기존 가구 제외를 검증한다. 서버는20초과 models:null 기본 경로와 명시 목록의 같은 제외·중복/unknown 보존을 검증했다. 집중 Python139 PASS, 전체 웹905 PASS/4 skip이다. `v219-evidence-reuse.json`에 service의 estimate_benefits만 변경됐고, remodel 변경7곳이 가격 범위에 제한되며 모션·복원·치수·설치/직렬 함수와56자산이 불변임을 기록한다. 새 실제58 cold복원·양 합계·혜택 입력·RG정보전용 행·다른 가전 검수는 별도다.

원본 전체 Python 결과와 A/B 후속 결과는 `docs/laundry/rear-r7/host/verification-summary.json`을 참조한다. 원본 GLB 36개 보존으로 정적 파일 집합 테스트 1건은 실패가 남는다. 기존 검사를 임의로 PASS로 바꾸지 않는다.
