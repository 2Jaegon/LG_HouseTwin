# 카탈로그 배치 확정: 서버 TDD 기록

API `POST /api/projects/{pid}/pose-check`와 `POST /api/projects/{pid}/placements`에 opt-in `strict: true`와 `installation_surface: {kind, id}`를 추가했다. kind는 `countertop`, `wall`, `ceiling`, `opening`이다. 기본값은 false이며 기존 자동 배치와 MCP 호출 인자는 유지한다.

strict 경로는 고른 모델의 위치·방향을 그대로 검사하고 한 개만 저장한다. snap·settle·slot 및 자동 하부장 생성을 쓰지 않는다. 최신 실제 지지면, 본체·손잡이·장 부재 외곽, 바닥 경계, 창, 보·천장과 충돌하면 확정은 422로 거절하고 프로젝트 상태를 바꾸지 않는다. 미리 보기는 판정만 돌려준다. 벽·장 연결이 아직 없는 빌트인 가전의 바닥 크기 비교는 조건부로 남긴다. 인덕션과 연속 상판은 실제 선택한 상판을 요구한다. 전원·타공·하부 설비·후드는 현장 확인 사항으로 남긴다.

맞춤장 SKU는 기존 `_cab_cfg`를 사용해 같은 한 배치 안에 cab/parts/finish를 만든다. 가전을 추가하지 않는다. 러그는 기존처럼 가구와 겹칠 수 있지만 벽과 도면 밖으로는 나가지 못한다.

## 실제 실행한 검사

- RED: `pytest tests/integration/test_catalog_strict.py -n0 --tb=short -q` → **9 failed, 4 passed, 9.43s**. 아직 strict 필드를 받지 않아 정상 미리보기/확정이 422로 실패함을 확인했다. 체크포인트 `9a8cb460`.
- 첫 GREEN: 같은 파일 **13 passed, 5.33s**.
- 맞춤장 부재/연속 상판 보완 RED: **2 failed, 4.12s**, cab 누락과 받침 없는 상판 배치를 재현한 뒤 수정했다.
- 러그 의미 보존 RED: **1 failed, 2.03s**, 기존 가구와의 겹침이 잘못 거절되는 사례를 재현한 뒤 수정했다.
- 최종: `pytest tests/integration/test_catalog_strict.py -n0 --tb=short -q --cov=core.service_catalog --cov-report=term-missing` → **20 passed, 8.14s**, 신규 모듈 line coverage **90%**.
- 기존 벽걸이·그룹 배치 회귀와 확장 중 카탈로그 테스트: **31 passed, 71.24s** (`test_wall_mount.py`, `test_collide_group.py` 포함).
- Python compileall·`git diff --check` 통과. `GRAPHIFY_BACKEND=none`으로 graphify 갱신.

검증 내용: 미리보기 무저장, 동일 위치/방향/선택 모델 한 개만 생성, 충돌/도면 이탈 시 무변경, 상판 돌출 시 자동 정렬하지 않고 거절, 지지면 삭제·이동 후 최신 재검증, 기존 개구부만 사용, 높이 자동 보정 금지, 후속 재판정에도 위치 유지, 기존 non-strict 호출 유지.

실제 브라우저의 드래그·확정 검수와 통합 전체 테스트는 통합 브랜치에서 수행한다. 조명 전용 API와 제품별 공식 설치 확인 절차는 변경하지 않았다. 원격 push·병합·운영 배포 없음. 사용 스킬: ECC `tdd-workflow`, `verification-loop`, `git-workflow`.

실제 3D 바닥 메시의 Z-fighting 방지 높이(0.5mm)가 설치면 누락으로 잘못 판정되는 회귀를 추가했다. 0.5mm·2mm 입력 RED **2 failed, 1.93s** (`a3e9b8de`)를 확인한 뒤 바닥 지지면 누락 판정에만 2mm 허용 오차를 적용했다. 좌표·방향과 실제 판정 바닥 높이 0m는 그대로 유지한다. 2mm 초과 입력은 여전히 거절한다. 같은 전체 카탈로그 검사로 **23 passed, 10.32s**, 신규 모듈 커버리지 **90%**를 확인했다.

실제 UI의 `decor:cab_island_storage` 상판 선택이 누락되던 문제는 원래 `_surfaces`의 고정 SKU 목록에서 원인을 확인했다. 실제 `BEI3QKBLOE`(580×59×520mm)와 `island_storage`·`base`·`cooktop_base`로 **3 failed, 1 passed, 4.44s**를 재현했다(`02421974`). 기존 맞춤장 KINDS의 실제 counter 부재를 지원 면 목록에 포함하고, 높이를 공통으로 base_m+몸체 높이로 계산했다. 상판 부재를 제거한 장은 인덕션 받침으로 인정하지 않는다. 공식 제품 규칙·치수는 바꾸지 않았고 추가 장/후드를 생성하지 않는다. 카탈로그 전체, 기존 표면·연속 상판·맞춤장 API 회귀를 합쳐 **52 passed, 25.78s**를 확인했다.

미리보기 응답의 모델 메타데이터도 실제 적용과 같은 공통 계산으로 통일했다. 기존 실제 handoff/index JSON을 읽고 `BEI3QKBLOE`의 `drop_m`(누락 vs 0.055), 수납 아일랜드의 `env_m`·`cab` 누락을 **2 failed, 4.34s**로 확인했다(`2e5a6b6c`). 표시/충돌/적용에 같은 `_catalog_model_metadata`를 사용하며 본체 치수는 유지한다. 전체 카탈로그 검사 **30 passed, 10.94s**로 미리보기와 저장의 `drop_m`, `env_m`, `cab`, `size_m` 일치를 확인했다.
