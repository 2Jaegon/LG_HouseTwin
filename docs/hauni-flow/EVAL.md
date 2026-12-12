# 배치안 평가표

`scripts/layout_eval.py`가 만든 표다. 집 다섯 채(가로×세로 mm: narrow 4500×2000, tiny 2800×1800, mid 3800×3000, square 3200×3200, wide 6000×4500)에
열여덟 가지 요청을 넣고, 요청마다 기대하는 것이 지켜졌는지 본다. 사례 번호는 팀 규칙집(`hauni-kitchen-rules v0.2`)의 CASE·규칙 번호다.

다시 만들기: `uv run python scripts/layout_eval.py --md docs/hauni-flow/EVAL_latest.md` (1분쯤).
회귀 테스트: `uv run pytest tests/integration/test_layout_eval.py -n0` (느린 테스트라 `uv run pytest --all`에서 돈다).

## 요약

| | 개편 전 (jaegon e5abf1c4) | 개편 후 |
|---|---|---|
| 기대를 지킨 항목 | 8 / 29 | 29 / 29 |
| 처음에 3개 이하만 보인 사례 | 10 / 18 | 18 / 18 |
| 앞 3개가 서로 다른 사례 | 10 / 11 | 16 / 16 |
| 시간 합계 · 가장 긴 사례 | 50.2초 · 10.5초 | 70.9초 · 9.3초 |

시간이 20초쯤 는 것은 가전 순서 변형 후보(보관 구역 분리 최대 8개, 식기세척기 좌우 최대 4개)를 더 계산해서다.

## 개편 후

| 번호 | 사례 | 집 | 후보 | 처음 보이는 수 | 앞 3개가 서로 다름 | 기대 | 본 것 | 시간(초) |
|---|---|---|---|---|---|---|---|---|
| E01 | CASE01·48 | mid | 16 | 3 | 예 | 모두 지킴 | 처음에 3개; 역할 ['main', 'better', 'other'] | 3.5 |
| E02 | CASE03 | mid | 11 | 3 | 예 | 모두 지킴 | 처음에 3개; 후보 11개 | 2.8 |
| E03 | CASE08·09 | wide | 16 | 3 | 예 | 모두 지킴 | 처음에 3개; 역할 ['main', 'better', 'other'] | 9.1 |
| E04 | CASE03·24 | wide | 16 | 3 | 예 | 모두 지킴 | 처음에 3개; 보관 분리안 3개 | 8.3 |
| E05 | CASE06 | square | 10 | 3 | 예 | 모두 지킴 | 처음에 3개; 후보 10개 | 2.3 |
| E06 | CASE02 | square | 5 | 3 | 예 | 모두 지킴 | 후보 5개; 보관 분리안 5개 | 1.6 |
| E07 | CASE07·34 | narrow | 0 | 0 | - | 모두 지킴 | 부딪치는 조건 2개, 풀 방법 1개 | 5.1 |
| E08 | CASE01 | narrow | 7 | 3 | 예 | 모두 지킴 | 처음에 3개 | 1.2 |
| E09 | CASE34 | tiny | 0 | 0 | - | 모두 지킴 | 부딪치는 조건 2개, 풀 방법 1개 | 1.6 |
| E10 | CASE01 | mid | 2 | 1 | 예 | 모두 지킴 | 처음에 1개; 후보 2개 | 0.1 |
| E11 | CASE23 | wide | 2 | 2 | 예 | 모두 지킴 | 처음에 2개; 후보 2개 | 0.2 |
| E12 | CASE19·35 | mid | 11 | 3 | 예 | 모두 지킴 | 후보 11개; 작업 지점 ['cooktop', 'dishwasher', 'fridge', 'prep', 'sink'] | 2.5 |
| E13 | CASE04·35 | mid | 16 | 3 | 예 | 모두 지킴 | 앞쪽 공사안 0개, 공사 검토안 2개 | 3.6 |
| E14 | CASE10 | mid | 16 | 3 | 예 | 모두 지킴 | 후보 안 공사안 4개 | 3.7 |
| E15 | N03 | wide | 16 | 3 | 예 | 모두 지킴 | 처음에 3개; 주 추천 수납 6288 L, 최대 6288 L | 9.3 |
| E16 | N03 | wide | 16 | 3 | 예 | 모두 지킴 | 처음에 3개; 주 추천 걷는 거리 37.0 m, 최소 37.0 m | 9.0 |
| E17 | CASE05 | mid | 16 | 3 | 예 | 모두 지킴 | 식세기 반대쪽 안 4개 | 3.5 |
| E18 | N10 | mid | 16 | 3 | 예 | 모두 지킴 | 바뀌는 것 ['furniture', 'kept', 'moved', 'new', 'utilities'] | 3.5 |

## 개편 전 (기준 숫자)

| 번호 | 사례 | 집 | 후보 | 처음 보이는 수 | 앞 3개가 서로 다름 | 기대 | 본 것 | 시간(초) |
|---|---|---|---|---|---|---|---|---|
| E01 | CASE01·48 | mid | 12 | 12 | 예 | 못 지킴: few, roles_named | 처음에 12개; 역할 [None, None, None, None, None, None, None, None, None, None, None, None] | 4.0 |
| E02 | CASE03 | mid | 3 | 3 | 예 | 모두 지킴 | 처음에 3개; 후보 3개 | 1.7 |
| E03 | CASE08·09 | wide | 16 | 16 | 아니오 | 못 지킴: few, roles_named | 처음에 16개; 역할 [None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None] | 10.5 |
| E04 | CASE03·24 | wide | 16 | 16 | 예 | 못 지킴: few, storage_split | 처음에 16개; 보관 분리안 0개 | 7.6 |
| E05 | CASE06 | square | 6 | 6 | 예 | 못 지킴: few | 처음에 6개; 후보 6개 | 1.9 |
| E06 | CASE02 | square | 0 | 0 | - | 못 지킴: has_candidate, storage_split | 후보 0개; 보관 분리안 0개 | 5.1 |
| E07 | CASE07·34 | narrow | 0 | 0 | - | 못 지킴: explains_conflict | 부딪치는 조건 0개, 풀 방법 0개 | 5.2 |
| E08 | CASE01 | narrow | 4 | 4 | 예 | 못 지킴: few | 처음에 4개 | 0.9 |
| E09 | CASE34 | tiny | 0 | 0 | - | 못 지킴: explains_conflict | 부딪치는 조건 0개, 풀 방법 0개 | 1.8 |
| E10 | CASE01 | mid | 2 | 2 | 예 | 모두 지킴 | 처음에 2개; 후보 2개 | 0.1 |
| E11 | CASE23 | wide | 2 | 2 | 예 | 모두 지킴 | 처음에 2개; 후보 2개 | 0.2 |
| E12 | CASE19·35 | mid | 15 | 15 | 예 | 못 지킴: fridge_in_flow | 후보 15개; 작업 지점 ['cooktop', 'dishwasher', 'sink'] | 3.0 |
| E13 | CASE04·35 | mid | 0 | 0 | - | 못 지킴: no_work_in_top | HTTP 422 | 0.0 |
| E14 | CASE10 | mid | 0 | 0 | - | 못 지킴: work_allowed | HTTP 422 | 0.0 |
| E15 | N03 | wide | 0 | 0 | - | 못 지킴: few, storage_first | HTTP 422; HTTP 422 | 0.0 |
| E16 | N03 | wide | 0 | 0 | - | 못 지킴: few, flow_first | HTTP 422; HTTP 422 | 0.0 |
| E17 | CASE05 | mid | 12 | 12 | 예 | 못 지킴: dw_both_sides | 식세기 반대쪽 안 0개 | 4.2 |
| E18 | N10 | mid | 12 | 12 | 예 | 못 지킴: changes_listed | 바뀌는 것 [] | 4.0 |
