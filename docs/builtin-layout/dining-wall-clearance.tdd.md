# 식탁 추천의 실제 벽 침범 차단 (2026-12-08)

## 요청과 보장

사용자가 올린 3D 화면의 식탁 안내가 실제 벽을 관통했다. 선택 영역의 다각형과 가구/문은 검사했지만 `kitchen_dining.obstacles_for`에서 벽 부피를 빠뜨린 것이 원인이다. 이번 TDD 여정은 이 요청에서 도출했다.

- 식탁 본체와 의자 인출 공간을 모두 검사하며 벽 두께·사선·짧은 돌출벽·채워진 모서리 부피를 피한다. 중심/꼭짓점만 검사하지 않는다.
- `worker.wall_gaps`의 실제 렌더 벽 모서리 계산을 재사용한다. 두께 미상일 때의100mm는 기존3D와 같은 계산 가정이며 현장 실측 확정값이 아니다.
- 바닥에서 열린 문/통로는 벽 조각에서 빼고 기존 문 열림/출입 예약은 보존한다. 창과 그 아래 벽은 통과 가능한 빈자리로 보지 않는다. 시각적으로 숨긴 벽도 실제 철거의 근거가 아니다.
- 주방 영역 경계를 벽으로 취급하지 않고, 선택한 한 영역 안에서만 본체/의자 전체를 검사한다. 자리가 없으면 추천하지 않는다. 치수를 줄이거나 식탁 고려를 조용히 취소하지 않는다.
- 기존 공통 호출 경로를 유지해 생성→미리보기→적용과 벽 한 면 재설계가 같은 장애물 판정을 쓴다. 지문이 없는 구형 요청도 과거 식탁 위치를 다시 계산해 거부한다.
- 식탁/의자 실물을 추가하지 않는다. 가정 치수·`confirmed:false`와 제품 선택 후 실측 필요 상태를 유지한다.

## RED → GREEN 증거

- RED `14abd96`: `test_dining_wall_clearance.py`와 실제 API의 식탁 벽 침범/구형 후보 재판정을 추가했다. 최초 실행은10개의 의도한 벽 침범 실패와 의자 테스트1개의 잘못된 방향 전제 실패, 열린 경계 양성1통과였다. 전제 실패는 유효한RED에 세지 않았다.
- RED `66849de`: 회전된 식탁의 실제 긴 변/의자 방향을 사용하도록 재현을 바로잡고 수정 전 원본 코드에 실행했다. 본체는 벽과 겹치지 않고 의자만 겹친다는 전제가 통과한 뒤 실제 추천 침범으로1실패했다. 유효한 벽 침범RED는 총11사례다.
- GREEN `7a88902`: 같은 재현을 포함한 `tests/unit/test_dining_wall_clearance.py`, `tests/unit/test_kitchen_planning_context.py`, `tests/integration/test_kitchen_v2_planning.py` 실행: **39passed,39.19초**.
- coverage: 위 단위2파일에 `--cov=core.kitchen_dining --cov-report=term-missing` 실행:24passed, 식탁 모듈105문장 중8미실행, **92%**. 미실행은 빈 영역·0길이 벽과 일부 기존 제품 조회/일반문 분기다.
- 웹: `node --test tests/web/dininghint.test.mjs`: **4passed**. 2D/3D는 서버가 준 같은 안내를 그리며 식탁 실물을 만들거나 클릭을 가로채지 않는다.

| 보장 | 테스트 | 결과 |
|---|---|---|
| 수직/역방향/수평/사선/미상 두께 벽 전체를 피한다 | unit `test_table_and_chair_envelope_avoid_actual_wall_volume` 5종 | PASS |
| 꼭짓점 밖이 아닌 본체 내부의 짧은 벽도 피한다 | unit `test_short_wall_inside_table_is_detected_even_when_table_corners_are_clear` | PASS |
| 의자 인출만 막히는 곳도 제외한다 | unit `test_wall_hitting_only_chair_pullout_also_excludes_that_position` | PASS |
| 창 아래 벽을 통과하지 않는다 | unit `test_window_does_not_remove_the_wall_below_it_for_table_clearance` | PASS |
| 공간이 모두 막혔으면 빈 결과, 열린 영역에는 후보 유지 | unit `test_no_usable_space_returns_no_table_hint_instead_of_one_through_walls`, `test_selected_zone_open_edges_are_not_invented_walls` | PASS |
| API 후보에 벽 충돌 없음, 미리보기/적용 위치 일치 | integration `test_plans_preview_and_apply_never_recommend_a_table_through_real_walls` | PASS |
| 벽 변경 후 과거 위치의 미리보기/적용 거부 및 저장 없음 | integration `test_old_table_hint_is_rechecked_against_current_walls_before_preview_or_apply` | PASS |

## 실제 집과 실행 환경

로컬 `p_002`의 저장된 주방 영역6개를 합치지 않고 각각 읽기 전용으로 계산했다. 실제 렌더 벽8개의 부피와 대조해 기존 추천의 벽 침범 합계11건, 수정 후0건을 확인했다. 각 영역은11~16개의 새 유효 후보를 유지했다. 개인 집 좌표/원본은 커밋하지 않는다.

로컬8010 서버를 수정본으로 재시작하고 health정상/실제catalog1255/Blender사용가능을 확인했다. `.env`·`.env.ai` 해시, 기존 `.env.example` 미커밋 삭제, 사용자 편집 초안을 보존했다. 현재 화면의 기존 후보는 다시 생성해야 새 위치를 받는다. 전원·급배수·후드·천장 등 다른 설치 미확인을 이번 공간 판정으로 적합 처리하지 않는다.

## 전체 회귀

1차 전체 `pytest tests --all -n6`: **4610passed/2기존skipped/3기존xfailed,641.64초**. 그동안 추가된 `jaegon`07a3b15(벽 이동·문·천장·벽 이름/치수 표시)를 `cfba47f`로 통합했다.

최종 전체 `pytest tests --all -n4`: **4639passed/2기존skipped/3기존xfailed,565.34초**. 작업 중 PC 메모리 여유를 고려해 병렬 수를4로 제한했다. 전체 웹 `node --test --test-concurrency=1 tests/web/*.test.mjs`: **594passed/0failed,23.17초**. 기존 skip은 스캔별 레이아웃 예시2개, xfail은 빗금 벽 중심선 추출3개다. 판정/카탈로그/서비스/API/변환/렌더의 새 실패는 없다.

PR: [#59](https://github.com/2Jaegon/LG_HouseTwin/pull/59). 사람 브랜치 `jiyeonson-app`을 유지하고 일반 머지한다. 현재 요청에 대한 UI 간소화는 제안만 했으며 이 수정에 포함하지 않았다. 사용 스킬: ECC `tdd-workflow`, `verification-loop`, `git-workflow`.
