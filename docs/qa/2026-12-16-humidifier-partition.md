# 가습기 가벽 이격 회귀 검증

- 기준: `d9543371`, 별도 브랜치 `work/appliance-wall-distance`.
- 증상: HW500DAS 앞 가벽까지 375mm인데 원래 외벽까지 2730mm만 계산해 벽 이격 조건을 통과시켰다.
- 변경: 기존 `WALL_LIKE`의 `decor:wall`, `decor:partition`만 실제 회전·높이를 가진 벽 외곽으로 포함한다. 일반 가구는 제외한다. 숨긴 가벽은 제외하고, 가벽 치수가 잘못되면 거리 검증을 완료 상태로 바꾸지 않는다. 모델·제조사 수치는 변경하지 않았다.

## 테스트 우선 기록

ECC `tdd-workflow`, `git-workflow`, `verification-loop`를 사용했다.

1. RED `ea72996d`: 신규 유닛 17개가 `placements` 미지원으로 실패했다(3.45초). API 원인은 별도 실제 요청으로 재현한 375mm 가벽 누락이다.
2. GREEN 명령: 기존 공유 가상환경의 Python으로 `-m pytest tests/unit/test_placed_wall_distance.py tests/integration/test_humidifier_partition_api.py tests/unit/test_directional_clearance.py tests/integration/test_all_appliance_site_api.py -n0 -q --tb=short -o faulthandler_timeout=60`.
3. 결과: **46 passed in 19.69s**. 999.9/1000mm 경계, 미리보기와 설치 보고, 가벽 이동·회전·삭제, 높이 차이, 숨김, 일반 가구 제외, 잘못된 가벽 치수를 포함한다. 모든 API 테스트는 임시 DB와 렌더링 대역을 사용했다.

샌드박스 안 실행은 Windows `socket._fallback_socketpair`의 `accept`에서 TestClient가 멈췄다. 해당 프로세스만 종료한 뒤 로컬 소켓이 허용되는 승격 실행에서 위 결과를 얻었다. 이 중단은 통과로 계산하지 않았다.

`coverage` 모듈이 공유 환경에 없어 별도 커버리지 백분율은 산출하지 않았다. 전체 테스트와 실제 편집기 검수는 부모 작업의 통합 검증 범위다. 이 검증은 벽 거리 조건에 관한 것이며 현장 최종 설치 승인을 의미하지 않는다.
