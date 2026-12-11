# 기존 문 8종: 서버 판정 TDD 기록

- 작업 기준: `832c0164d9576a0ddaee2eecee08bbb092027116` (`origin/jaegon`).
- 독립 브랜치: `work/doors-backend`. 원격 push·병합·운영 배포는 하지 않았다.
- ZIP의 `service_doors.py`는 참고만 했다. 브라우저의 `limit`를 그대로 저장하던 방식을 Python 공간 판정으로 바꿨다.
- 사용 스킬: ECC `tdd-workflow`, `verification-loop`, `git-workflow`.

## RED → GREEN

`pytest tests/integration/test_doors.py tests/unit/test_door_fit.py -n0 --tb=short -q`

- RED: 신규 API 404와 `core.door_fit` 부재로 **20 failed, 6.46s**.
- RED 체크포인트: `14ef042c`.
- 첫 GREEN: **20 passed, 9.51s**, 신규 모듈 합계 커버리지 84%.
- 사례를 확장한 뒤 최종 검사:

```
pytest tests/integration/test_doors.py tests/unit/test_door_fit.py tests/integration/test_light_service.py tests/integration/test_lighting_routes.py -n0 --tb=short -q --cov=core.door_fit --cov=core.service_doors --cov-report=term-missing
54 passed in 7.22s
core/door_fit.py: 96%, core/service_doors.py: 91%, 합계 94%
```

처음 조명 라우트 회귀 검사는 sparse checkout에서 샘플 USDZ가 빠져 6 setup errors가 발생했다. 필요한 기존 샘플 두 파일만 포함한 뒤 위 명령으로 모두 재검사했다. 제한 환경의 Windows 이벤트 루프 로컬 소켓이 멈춰 테스트는 격리된 임시 저장소를 사용한 허용된 로컬 실행에서 수행했다.

## 보장하는 동작

| 사례 | 검증 결과 |
|---|---|
| 문 전용 카탈로그 8종, 미확인 제품 하드웨어 최대값 | PASS |
| 미리 보기 무저장, 적용·다시 읽기·교체·빼기, 원본 벽과 개구부 보존 | PASS |
| 위조한 client limit 무시, 최신 장애물 재판정과 state clamp | PASS |
| 문 한 개구부당 1개, 숨김·창 변경·삭제 후 기존 ID 보존, 가구 그룹과 분리 | PASS |
| 같은 ID 개구부의 위치·크기 변경, 실제 그룹 이동 API, 스캔 object_poses | PASS |
| D02 미확인 보류, 확인 근거 없는 포켓 보류, 확인 후 길이·폭 재검사 | PASS |
| D03·D04 방식과 근거 명시, D05·D06·D07·D08 지원 방식 등록 | PASS |
| 손잡이 중간 회전 경로 충돌, 레일 고정 공간·벽 끝·보·다른 문 | PASS |
| 반대 면·방향, 숨긴 연장 벽을 레일 고정 면에서 제외 | PASS |
| 공유 링크 쓰기 문지기, 유한한 숫자·엄격한 확인 여부 입력 | PASS |
| 기존 조명 서비스와 API 라우트 | PASS |

슬라이딩 손계산 기준값: 무장애 980mm/통과 930mm, 수납장 320mm/통과 270mm, 반대 방향 450mm, 벽 끝 470mm, 상부 레일 70mm, 두께 200mm 보 270mm. 각도는 제품 경첩 최대값이 아니며 공간상 검사 상한이다.

## 추가 확인

- Python compileall 및 `git diff --check` 통과. graphify는 `GRAPHIFY_BACKEND=none`으로 생성·갱신했다.
- 본 서버 워크트리에서는 실제 브라우저·GLB 재질·썸네일·노드 재생 검사를 하지 않았다. 이 기록은 ZIP의 과거 e2e 기록 및 통합 브라우저 검수와 구분된다.
- 통합 브랜치 전체 `pytest --all`, 실제 3D 편집기 흐름 검사는 통합 담당자가 수행한다.
- 제품 최대 이동거리/각도, 레일·힌지 고정, 하중, 벽 내부 구조·급배선은 현장 확인 대상이다. 공간 판정으로 이를 확인 완료 처리하지 않는다.

## 저장본 복원 회귀 추가

리뷰에서 저장본의 문 상태를 복원 전 벽 실측으로 먼저 판정하던 문제를 찾았다. 2600mm 천장에 열림 980mm로 저장 → 현재 천장을 2270mm로 변경 → 저장본 복원 시 열림이 0으로 사라지는 테스트로 RED를 확인했다(1 failed, 3.61s, `eb92dce8`). 벽 실측과 영역 복구 뒤 프로젝트 상태를 최종 저장하도록 순서를 바꾼 뒤 같은 테스트 GREEN(1 passed, 4.12s). 신규 회귀와 기존 수동·자동 저장, 덮어쓰기·다른 이름 저장, 담당 기사 권한, 맞춤장·가전, 후드 연결 복원 검사를 합쳐 **6 passed, 26.63s**를 확인했다. 새 플래그나 API 입력은 추가하지 않았다.
