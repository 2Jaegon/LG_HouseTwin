# 도면 3D(1단계) 마무리 이어받기 — 2026-12-08

브랜치 `claude/stage1-finish` (worktree `.worktrees/plan-stage1`). 무엇이 왜 틀렸고 어떻게 고쳤는지는 [plan-dims/README.md](../plan-dims/README.md) 맨 아래 표.

## 코드
- `worker/plan_vector.py`: `wall_lines`(눈금을 벽에 걸고 벽 줄 mm를 정한다), `_Axis.settle`·`free(px, near_lo)`(변마다 제 줄, 치수 받은 벽 줄 기준), `along_wall`(문·창 자리), `_axis`의 나눈 치수 합 맞추기(`MISCLOSE`), `wall_faces`(두께 mm).
- `worker/plan_faces.py`: 그림에서 벽 두 면 사이 재기 (`face_widths`). 가장 어두운 값의 절반이 되는 두 자리 사이, 잰 값이 촘촘히 모인 절반의 가운데.
- `worker/plan_room.py`: `PlanWall.thickness_mm` (없으면 200 / 100). `worker/tidy.py`: 면에서 면까지 그린 문.
- `worker/plan_spaces.py`: `name_entry` (현관 칸 찾기), `_shared_cells` (`drop_shared`에서 떼어 냄).
- `core/plan_read.py`: `_inner_point` (방 이름 자리).
- `worker/glb.py`: `slide_room`. `apps/web/js/walk.js`: `slideReach`, `wallGap`(벽 충돌을 상자로). `room3d.js`는 한 줄.

## 알아 둘 것
- 오른쪽 치수는 나눈 합이 전체보다 90 mm 모자라 여섯 칸에 비례해 나눴다: 800 → 805 (+5), 3,530 → 3,551 (+21), 2,300 → 2,314 (+14), 2,350 → 2,364 (+14), 4,420 → 4,446 (+26), 1,800 → 1,811 (+11). 전체 15,290은 그대로.
- 800 / 890 이야기: 전에는 덕트 아랫벽이 오른쪽 800 눈금을 받아 890 자리에 섰다 (그림에서는 주방 발코니 윗벽과 한 줄인데 435 mm 아래로 내려갔다).
  지금은 그 줄에 세운다. 그러면 오른쪽 800 눈금 자리에 선 벽이 없어 대조표가 800 칸을 454, 3,530 칸을 3,901로 알린다. 도면 숫자와 그림이 0.35 m 안 맞는 곳이라 둘 다 맞출 수는 없다.
  숫자를 따르려면 `plan_vector.SAME_LINE` 규칙(짧은 벽은 이어 그린 긴 벽 줄에)을 빼면 예전처럼 된다.
- 벽 두께는 벽마다 다르다 (우리 집 0.17 ~ 0.34 m). 0.34 m는 오른쪽 위 발코니 바깥벽 한 장(3.5 m)이다. 그림에 그렇게 그려져 있다.
- 방 넓이는 벽이 두꺼워진 만큼 조금 줄었다. 중심선은 안 바뀌었다.
- AI 없이 다시 만드는 법은 [2026-12-07-plan-fixes2.md](2026-12-07-plan-fixes2.md) 그대로. 저장한 읽기의 방 이름 자리는 예전 점이라, 새 자리를 보려면 칸마다 `_inner_point`로 다시 잡는다.
- 12-06에 저장된 읽기(`storage/projects/p_005/plan/read.json`)는 벽이 예전 것이라 현관이 거실과 한 칸이다. 그 읽기로는 현관 칸이 따로 안 생기고 현관 이름만 현관문 안쪽에 놓인다. 도면을 다시 올려야 한다.

## 남은 것
- 지예에게 물을 것: 오른쪽 맨 위 800이 어느 벽에서 어느 벽까지인지, 14,520 / 14,700 중 어느 쪽인지.
- 신발장(현관 빗금 띠), 이름 없는 칸 이름('방 1 ~ 6'), 위쪽 발코니 난간.
- 도면 겹쳐 보기(`service._plan_image`)의 바깥벽 두께 200 mm 가정.
- `tests/web/fixtures/house-plan.json`·`house-merged.json` 다시 만들기 (합친 집은 스캔 파일이 있어야 한다).
