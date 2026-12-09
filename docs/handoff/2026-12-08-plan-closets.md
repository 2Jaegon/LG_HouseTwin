# 두 짝 문 수납장 이어받기 — 2026-12-08

브랜치 `claude/plan-closets` (worktree `.worktrees/plan-stage1`). [2026-12-08-plan-fixes3.md](2026-12-08-plan-fixes3.md)의 '남은 것' 첫 줄이다.
AI 없이 다시 만드는 법은 [2026-12-07-plan-fixes2.md](2026-12-07-plan-fixes2.md) 그대로.

## 증상과 원인
우리 집(집도면.jpg) 복도 쪽·침실 쪽 두 짝 문 수납장이 3D에서 빈 칸으로 나왔다.
- 문 줄에 벽 조각이 없다. 양 끝 4 px 토막과 두 짝 기호(양쪽 선 + 가운데 구분선)뿐이라 벽 찾기가 그 줄을 벽으로 잡지 못했다.
  끊긴 자리가 없으니 창으로도 문으로도 읽히지 않았고, 칸은 복도·침실 쪽으로 뚫린 채 남았다. (크기 기준이나 d5·d14처럼 문으로 읽힌 것이 아니었다.)
- 큰 침실 붙박이장은 문 줄 위아래에 벽이 있어 끊긴 자리로 잡혔고, 구분선이 일곱이라 붙박이장이 됐다.

## 고친 것
- `plan_doors.end_closets`: 벽 끝에 닿은 옆벽 너머가 옆벽에서 옆벽까지 두 짝 기호로 막힌 얕은 칸이면 벽을 칸 건너편까지 잇고 문 자리로 남긴다.
- `plan_doors.closet_back`: 두 짝이어도 그런 칸(문 두 짝 폭 안, 두 옆벽이 뒤 벽까지)이면 붙박이장. 뒤가 방이면 아니다.
- `plan_vector.vectorize`: 수납장 깊이를 3D에 서는 두 벽 자리(mm)에서 잰다. 그림 픽셀로 재면 복도 쪽 칸 뒤가 20 cm 남았다.
- `plan_room._closet_pairs`: 등을 맞댄 수납장은 문 자리에서 가까운 쪽을 나눈다 (처음 찾은 쪽만 두 번 나뉘었다).
- `plan_doors.balcony`: 붙박이장 문은 발코니 창 짝으로 보지 않는다.

## 우리 집 결과
| | 전 | 후 |
|---|---|---|
| 도면만 | 벽 93, 붙박이장 4칸 (큰 침실) | 벽 96, 붙박이장 6칸. 복도 쪽 1.622 × 0.762 m, 침실 쪽 1.622 × 0.588 m, 정면은 각각 복도·침실 |
| 스캔 + 도면 | 같음 | 같음 (복도 쪽·침실 쪽 모두 놓임) |
- 전실 d5(양쪽 경첩, 1.032 m)와 드레스룸 d14(양쪽 경첩, 1.071 m)는 그대로 문이다. 다른 문·창·벽은 바뀌지 않았다 (복도 벽 끝 8 cm 토막만 정리됨).
- Blender로 잰 glb: 수납장 6칸 모두 room.json과 0 mm, 문 줄·뒤 벽면까지 22 ~ 56 mm.

## 테스트
`tests/unit/test_plan_closet.py`
- `test_two_door_symbol_closing_a_shallow_niche_from_wall_to_wall_is_a_closet`
- `test_two_door_symbol_in_front_of_a_deep_room_stays_as_it_was`, `test_open_niche_without_a_door_symbol_stays_open`, `test_one_wide_pane_across_a_shallow_niche_is_not_a_closet`
- `test_two_door_closet_is_one_unit_filling_its_niche_with_the_front_at_the_door_line`, `test_closets_back_to_back_each_keep_their_own_unit`

## 남은 것
- 스캔 + 도면에서 도면 물건은 가운데가 스캔 바닥 밖일 때만 놓는다. 복도 쪽 수납장은 스캔 바닥 가장자리가 수납장 앞쪽 반을 지나간다
  (가운데는 밖, 앞 가장자리는 안). 스캔 자리 맞추기가 조금 달라지면 이 수납장이 빠질 수 있다. 붙박이장은 스캔 물건과 겹칠 때만 빼는 쪽이 맞는지 지예 확인.
- 문 옆에 벽이 남아 있는 두 짝 문 수납장은 여전히 창으로 읽는다 (우리 집에는 없다).
- `docs/STATUS.md` 84번째 줄('두 짝 문 수납장 둘…')은 다른 작업과 겹칠까 봐 고치지 않았다. 머지할 때 지운다.
- 이미 만든 집은 도면을 다시 올려야 바뀐다.
