# 도면에서 스캔 자리 찾기: 구현 계획

부분 스캔(방 하나, 거실과 주방 등)이 집 전체 도면의 어디인지 찾는 방식을 바꾼다.
규칙은 `docs/specs/plan-match.md`, 코드는 `services/blender-worker/worker/plan_match.py`.

## 왜 바꾸나

- 지금 방식(`worker/plan_place.py`)은 가장 잘 겹치는 자리 하나를 골라 바로 합친다. 스캔이 작으면 비슷하게 겹치는 자리가 여럿인데도 하나를 골라 틀린 자리에 합쳐질 수 있다.
- 새 방식은 후보 자리를 모두 뽑고, 근거로 지운 뒤, 하나만 남을 때만 합친다. 여럿 남으면 사람에게 묻는다.
- 실제 집 2곳(건축물현황도 + 스캔)과 가상 집 290건으로 실험했다. 한 곳으로 좁힌 결과 가운데 틀린 것은 없었다. 벽 2 ~ 3개짜리 스캔은 자동으로 정하지 못해 사람의 선택이 필요했다.

## 범위

| 넣는 것 | 안 넣는 것 |
|---|---|
| 치수가 적힌 도면(`scale_from = "dimensions"`)에서 자리 찾기 | 치수 없는 도면(문 폭 어림). 예전 `plan_place.place` 그대로 |
| 결과 네 가지(확정·한 곳·여럿·없음)와 후보 목록 저장 | 건축물현황도 그림을 AI 없이 읽는 코드 (실험만 했고 저장소에는 아직 없다) |
| 도면에서 스캔한 곳을 짚으면 그 둘레만 다시 찾기 | MCP 도구 추가 |
| '도면에 맞추기' 화면에 후보 고르기·짚기 | |

## 흐름

1. 도면을 올리면 자동으로 찾는다 (`Service.apply_floorplan`).
2. 결과는 `floorplan.match.status`에 적는다.
   - `found` 확정: 그 자리로 합친다.
   - `unsure` 한 곳: 그 자리로 합치고, 화면에서 맞는지 묻는다.
   - `ambiguous` 여럿: 합치지 않는다. 후보를 좋은 순서로 4개까지 적는다.
   - `none` 없음: 합치지 않는다.
3. 여럿·없음이면 화면에서 "스캔한 곳 짚기"를 누르고 도면을 짚는다. 짚은 점 반경 2 m 안에 스캔 가운데가 오는 자리만 다시 찾는다 (`POST /floorplan/search`).
4. 다시 찾은 결과가 확정이면 바로 합친다. 아니면 후보를 보여 주고, 고른 후보를 `PUT /floorplan/place`로 보낸다.
5. 후보에 없으면 지금처럼 손으로 끌어 놓는다.

## 단계

| # | 할 일 | 파일 | 테스트 |
|---|---|---|---|
| 1 | 매칭 계산 (후보 뽑기, 근거 재기, 판정, 다듬기) | `worker/plan_match.py` (새 파일) | `tests/unit/test_plan_match.py` |
| 2 | 서비스 연결: 자동 찾기, 짚고 다시 찾기, 후보 저장 | `core/service.py` | `tests/integration/test_plan_match_flow.py` |
| 3 | API: `POST /floorplan/search`, `GET /floorplan/place`에 `match` | `api/main.py` | 위 통합 테스트 |
| 4 | 화면: 상태 문장, 후보 버튼, 짚기 | `apps/web/js/planfit.js`, `planmatch.js`(새 파일), `style.css`, `sw.js` | `tests/web/planmatch.test.mjs` |
| 5 | 문서: 규칙 명세, fit-rules·api 명세 고침 | `docs/specs/plan-match.md`, `fit-rules.md`, `api.md` | |

테스트를 먼저 쓰고(RED) 코드를 넣는다(GREEN). 예전 `plan_place.place`는 지우지 않는다.

## 정한 것

- 자리 값은 예전과 같은 규칙으로 적는다: `도면 좌표 = scale · R(rot_deg) · 스캔 좌표 + (tx, ty)`.
- 매칭은 2.5 cm 칸 그림 위에서 하므로 찾은 자리가 몇 cm 어긋날 수 있다. 합치기 전에 도면 벽 면에 점-선 맞춤으로 다듬는다. 다듬은 자리가 35 cm·2° 넘게 움직이면 버린다.
- 한 곳(`unsure`)은 먼저 합쳐서 보여 준다. 도면을 올리면 '도면에 맞추기' 창이 한 번 열리므로 거기서 확인을 받는다.
- 스캔에 문·창·방 이름·가구가 하나도 없으면 방향이 달라도 합친 결과가 같다. 같은 자리에 방향만 다른 후보가 남으면 하나로 친다.
- 사람이 짚은 점은 도면 좌표(m)로 받는다. 반경은 0.5 ~ 5 m.

## 구현하면서 더한 규칙

실험본을 저장소로 옮긴 뒤 기존 테스트(`tests/integration/test_plan_structure.py`)와 실제 집 스캔으로 다시 보다가 세 가지를 더했다. 모두 `docs/specs/plan-match.md`에 적었다.

| 규칙 | 왜 |
|---|---|
| **한 곳 규칙**: 남은 자리가 모두 75 cm 안이면 여러 곳이 아니라 한 곳이다. `unsure`로 합치고 확인을 받는다. 차례는 근거가 같으면 덜 돌린 쪽 | 문·창을 안 그린 도면에 네모난 방을 맞추면 같은 곳에 180° 뒤집힌 자리가 남는다. 실험본대로면 '여럿'이라 합치지 않는데, 예전 방식은 합쳤고 기존 테스트 3건이 그 결과에 기대고 있었다. 어느 곳인지는 정해졌으니 합치고 방향만 확인받는 쪽이 낫다 |
| **안 그린 종류는 견주지 않는다**: 도면에 문(또는 창)이 하나도 없으면 스캔 문(창)을 '막힌 벽 위'로 세지 않는다 | 문을 못 읽은 도면에서는 스캔 문이 전부 어긋남으로 세어져 정답 자리가 지워지고, 옆으로 밀린 엉뚱한 자세가 살아남았다 |
| **집 안팎 가르기**: 바깥벽이 1.1 m까지 끊긴 데는 막힌 것으로 본다 | 실험본은 그림에서 읽은 도면에만 이렇게 했다. 저장소 길(벽을 이어 그린 도면)은 5 cm만 메워서, 바깥벽이 한 토막 빠지면 '밖'이 집 안까지 번져 모든 자리가 지워졌다 |

## 검증 기록 (2026-12-09)

### 테스트 먼저 (RED → GREEN)

| 보장하는 것 | 테스트 | RED에서 본 것 |
|---|---|---|
| 한 곳에서 방향만 못 가리면 합치고 확인받는다 (덜 돌린 쪽 먼저) | `test_plan_match.py::test_one_spot_with_only_the_direction_undecided_is_placed_for_confirmation`, `test_same_spot_with_only_the_direction_undecided_is_one_place_to_confirm`, `test_places_a_wall_thickness_apart_are_one_spot_but_farther_ones_are_not` | `'ambiguous' != 'unsure'` |
| 도면이 안 그린 종류의 문·창은 견주지 않는다 | `test_scan_openings_are_checked_only_against_the_kinds_the_plan_drew`, `test_plan_that_drew_no_doors_or_windows_does_not_count_scan_openings_against_the_place` | `'none' == 'found'` 실패 |
| 바깥벽이 문 너비만큼 끊겨도 집 안이 '밖'이 되지 않는다 | `test_door_sized_gap_in_the_outer_wall_does_not_turn_the_house_inside_out` | 정답 자리의 집 밖 몫 `0.745` |
| 확인 필요인데 후보가 여럿이면 1번이 놓인 채 번호를 보여 준다 | `planmatch.test.mjs` '한 곳인데 방향만 못 가린 결과…' | `startPick` 없음 |
| 가운데가 겹치는 번호 동그라미는 옆으로 벌린다 | `planmatch.test.mjs` '번호 동그라미…' | `badgeSpots` 없음 |
| 예전 방식으로 합쳐지던 집이 그대로 합쳐진다 | `tests/integration/test_plan_structure.py` (기존 테스트, 고치지 않음) | 3건 실패 (`applied.by == 'none'`) |

### 전체 테스트

| 명령 | 결과 |
|---|---|
| `uv run --no-sync pytest --all` | 5416 통과, 1 건너뜀, 3 예상된 실패(xfail). 실패 0. 14분 29초 (다른 작업이 PC를 같이 쓰는 중이라 평소보다 길다. 느린 순서 25개에 자리 찾기 테스트는 없다) |
| `node --test tests/web/*.test.mjs` | 1022건 중 1015 통과, 4 건너뜀, 3 실패. 실패는 `stops.test.mjs`·`wifi.test.mjs`의 시간 제한 테스트이고 이번에 고친 파일과 무관하다 (PC가 바쁠 때 실패하고, 돌릴 때마다 실패하는 것이 바뀐다). `planmatch.test.mjs`·`planmath.test.mjs` 21건은 통과 |

기존 테스트의 기대값은 고치지 않았다 (`planmath.test.mjs`는 import 한 줄을 넓히고 테스트 2건을 더했다). 새로 넣은 것은 `tests/unit/test_plan_match.py` 38건, `tests/integration/test_plan_match_flow.py` 7건, `tests/web/planmatch.test.mjs` 12건, `tests/web/planmath.test.mjs`에 2건이다.

### 실제 집 2곳, 스캔 17건

저장소 코드(`worker.plan_match.match`)를 실험 때와 같은 도면·스캔으로 다시 돌렸다. 자료는 저장소 밖 임시 폴더에만 두었고, 이 문서에는 결과 숫자만 적는다. 정답은 사람이 맞춘 자리에서 50 cm 안이다.

| | 짚지 않음 | 스캔한 곳을 짚음 (정답에서 1 m 빗나가게) |
|---|---|---|
| 확정 (`found`) | 4건, 모두 정답 | 4건, 모두 정답 |
| 확인 필요 (`unsure`) | 2건, 모두 정답 | 3건. 2건 정답, 1건은 정답이 2번 후보 (네모난 침실의 180° 방향) |
| 여럿 (`ambiguous`) | 11건. 보여 준 후보 4곳 안에 정답이 있는 것 8건 | 10건. 후보 안에 정답이 있는 것 9건 (그중 8건은 1번) |
| 없음 (`none`) | 0건 | 0건 |

- 틀린 자리를 확정한 것은 없다. 실험본의 결과(확정·확인 6건)와 같다.
- 여럿으로 남은 것은 대부분 벽 2개짜리 구석 스캔이다.
- 도면은 건축물현황도 그림에서 벽 띠를 읽은 것이라, 저장소에 넣으려면 그 읽기 코드가 따로 필요하다 (`docs/specs/plan-match.md` 한계).

### 화면

임시 저장소에 가상 집 3채를 만들어 브라우저에서 봤다.

- 구석 스캔: 후보 4곳이 번호로 나오고, 번호를 누르면 빨간 평면이 그 자리로 간다. '스캔한 곳 짚기' 뒤 도면을 누르면 그 둘레만 다시 찾아 확정되면 합쳐진다.
- 거실 전체: 바로 확정.
- 문·창을 안 그린 도면 + 네모난 방: 확인 필요, 후보 2곳(90°·270°), 1번이 골라진 채 열린다. 2번을 누르고 '이 자리로 맞추기'를 누르면 270°로 합쳐진다 (`place.auto = false`).

## 남은 한계

- 규칙의 기준값은 실제 집 2곳을 보고 정했다. 다른 집으로 따로 검증하지 못했다.
- 벽 2개짜리 구석 스캔은 짚어도 후보가 여럿 남는다.
- 붙박이장·상부장 앞면이 벽으로 스캔되면 자리가 30 cm쯤 밀릴 수 있다.
- 네모난 방은 방향(180°)을 근거로 못 가릴 수 있다. 첫 후보는 덜 돌린 쪽일 뿐이라 틀릴 수 있고, 그래서 확인을 받는다.
- 실제 크기 집에서는 한 번 찾는 데 7 ~ 16초 걸렸다.
