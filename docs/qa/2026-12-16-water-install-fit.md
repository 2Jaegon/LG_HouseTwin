# 정수기 설치 판정 연결 검증 (2026-12-16)

대상 기준은 jaegon 69e60551이다. 제품 치수·가격·GLB는 변경하지 않았다.

## 바뀐 동작

- 기존 정수기 `needs_drain=true`를 실제 배치, 배치안, 대안, 주방 설치 검토의 설비 판정까지 전달한다. 배수가 필요한 모델은 배수 위치·연결 조건·실제 호스 경로가 빠지지 않는다.
- 신설 후보는 미충족, 경로·허용 길이 미확인은 현장 확인 상태다. 공사 검토나 핀 표시만으로 충족되지 않는다.
- WU523AWB·WU523ACB·WU923AS·WU923ACB·WU823AS·WU923AWB의 기존 공식 타공 지름 28mm를 최소값으로 취급하지 않는다. 27·29·52·80mm 등은 원래 설치 기준과 다른 구멍으로 판정한다. 보수·재시공 가능성은 별도 현장 검토다.
- 28mm 고객 실측도 확인 필요이며, 기사 확인은 그 타공 항목만 충족한다. 52mm 데코링 고정 자리·하부 102×70mm·전원·실제 배관 등은 별도 현장 확인으로 유지한다.
- 배수가 필수인 모델의 기사 확인이 ‘배수 없음’이면 부적격으로 남긴다. 배수 필요 여부가 null인 다른 모델에 옆 모델의 조건을 적용하지 않는다.

## 근거

기존 카탈로그 `install_mm`, `needs_drain`, `spec_notes`의 모델별 값을 재사용했다. [LG 공식 정수기 설치가이드](https://www.lge.co.kr/story/user-guide/lg-water-purifiers-install-guide)를 2026-12-16 다시 확인했다. 빌트인 출수구 설치 구간은 지름28mm 타공, 데코링52mm 고정 공간, 하부102×70mm 공간을 구분한다. 기존에 타공된 싱크볼은 설치 불가 예시다. 이를 제품 전체 설치 승인으로 확대하지 않는다.

## TDD와 검증

- RED: 새 단위 테스트 17실패·6통과. 실제 API 2실패. 80mm가 기사 확인 시 fit, 고객 입력 시 pending으로 남던 오판과 필수 배수 누락을 확인했다. 체크포인트 `0a46b4e7`.
- GREEN: 새 회귀 27개와 기존 정수기·설비·사전 적합성·주방 설치 검토·개발용 집 API를 합쳐 132개 통과.
- 실행: `uv run --offline --no-sync --with coverage python -m coverage run --source=recommender.feasibility,recommender.utility -m pytest tests/unit/test_water_install_audit.py tests/unit/test_water_purifier.py tests/unit/test_utility.py tests/unit/test_feasibility.py tests/unit/test_install_check.py tests/integration/test_water_install_audit_api.py tests/integration/test_home_utility.py tests/integration/test_kitchen_install_adapter.py -n0 -q --tb=short`
- coverage: feasibility 98%, utility 99%, 합계99% (208문장 중3미실행). 변경 Python 문법 검사 및 `git diff --check` 통과. graphify는 `GRAPHIFY_BACKEND=none`으로 갱신했다.
- API에서 설치 답변80mm 저장→다시 조회해도 no_fit 유지, 위치·수량·기존 배치는 동일했다. 실제 방문 신청이나 AI 공급자 호출은 없었다.

전체 Python·웹 통합 검증과 개발 브라우저 확인은 부모 작업 브랜치에서 수행한다. 이 하위 작업에서는 push·PR·머지·배포하지 않았다.
