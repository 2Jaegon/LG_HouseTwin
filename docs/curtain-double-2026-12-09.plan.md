# 이중 커튼 1세트 구현 계획

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 사진 3장으로 만든 이중 커튼 GLB 1개를 스캔·도면 창과 사용자가 넣은 창에 달아, 속·겉을 따로·함께 여닫고 겉 색만 창마다 바꾸며 새로고침 뒤에도 복원한다.

**Architecture:** 사양 숫자는 `designs.py` 한 곳에서 계산해 `data/curtains/double_wave.json`으로 쓴다. Blender·서버·웹은 모두 이 파일을 읽는다. 서버(`recommender/curtain.py` 순수 계산 + `core/service_curtains.py` mixin)가 창 틀·레일·패널·간섭을 계산해 `scene_state.curtains`에 저장하고, 저장할 때마다 다시 계산한다(조명과 같은 자리). 웹(`curtain3d.js` 레이어 + `curtain.js` 패널)은 저장값대로 GLB 노드 위치·모양 키 가중치만 바꾼다.

**Tech Stack:** Python 3.11 · pydantic · FastAPI · pytest / three.js 0.160 (ES 모듈, 빌드 없음) · node --test / Blender 5.3 (bpy, glTF 내보내기) / Fusion HouseTwinCab 애드인 / Pillow.

**Spec:** `docs/curtain-double-2026-12-09.design.md`

## Global Constraints
- 작업 위치: 워크트리 `.claude/worktrees/curtain-ref`, 브랜치 `taeboshim-curtain`. 커밋에 AI 서명 줄을 넣지 않는다.
- 사진(`C:/Users/aicam/Documents/HouseTwinCurtainRef/refs/1.png`~`3.png`)은 저장소·ZIP에 넣지 않는다. 사진이 들어간 비교 시트도 로컬에만 둔다.
- 기존 카탈로그(`data/catalog`, `apps/web/models/furniture2/catalog.json`, `data/lights`)는 건드리지 않는다. 운영 배포 안 함(초안 PR까지).
- room.json m, 사양·저장값 mm. 평면 (x, y) = 3D (x, z), Y-up. GLB +Z = 실내 쪽, +X = (n_z, 0, −n_x), 원점 = 레일 가운데 아래 벽 실내 면 바닥.
- 상태 변경은 `Service`를 거친다. `api/main.py`는 부르기만 한다.
- 웹 JS·CSS를 바꾸면 `apps/web/sw.js` VERSION을 올리고 새 파일을 SHELL에 넣는다.
- 외형·재질 점수는 따로 매긴다. 목표 80, 최소 70, 평균 금지.
- 테스트: `uv run pytest <파일> -n0`(작업 중), `node --test tests/web/<파일>`, 마지막에 `uv run pytest --all`.
- Blender: `"C:/Program Files/Blender Foundation/Blender 5.3/blender.exe" -b --factory-startup --python <스크립트> -- <인자>`. 산출 폴더 `OUT = C:/Users/aicam/Documents/HouseTwinCurtainRef/out`.

## Review Focus
1. 양옆에 여유가 전혀 없는 창(벽 끝에 딱 붙은 창): 놓을 수는 있고, 양쪽 모두 완전 개방 어려움과 남는 가림 폭이 나와야 한다 → Task 3 `test_no_side_room_limits_both_sides`.
2. 여는 중에 닫기를 누름: 순간이동 없이 지금 위치에서 되돌아가야 한다 → Task 7 `stepOpen continues from current value`.
3. 같은 GLB를 쓰는 두 커튼: A의 겉 색을 바꿔도 B 겉·A 속 재질은 그대로여야 한다 → Task 7 `outer colour is per curtain`.
4. 사용자 창을 다른 벽으로 옮긴 뒤 저장: 새 벽 기준으로 다시 계산해야 한다(옛 벽 값이 남으면 안 됨) → Task 5 `test_moving_user_window_recomputes_on_new_wall`.
5. 철거한 벽(hidden_walls)에 있던 창: 다시 연결 필요 상태가 되고, 3D에 그리지 않아야 한다 → Task 5 `test_window_on_removed_wall_needs_relink`.

---

### Task 1: 사양 숫자와 사양 파일

**Files:**
- Create: `tools/furniture/curtain_ref/__init__.py`(빈 파일), `tools/furniture/curtain_ref/designs.py`, `data/curtains/double_wave.json`
- Test: `tests/unit/test_curtain_designs.py`

**Interfaces:**
- Produces: `designs.sine_arc_mm(pitch_mm: float, amp_mm: float) -> float`(한 주기 사인 곡선 길이), `designs.amp_for_arc(pitch_mm: float, arc_mm: float) -> float`(이분법, 오차 0.01 mm), `designs.spec() -> dict`, `designs.write_spec(path: Path) -> None`.
- 사양 dict(= JSON) 키:
  - `key="double_wave"`, `label="이중 커튼 (속 시어 + 겉 웨이브)"`, `glb="models/curtains/double_wave.glb"`, `thumb="models/curtains/double_wave.png"`
  - `ref={rail_top_mm:2300, rail_len_mm:3000}`
  - `rail={h_mm:30, body_ref_len_mm:1000, cap_mm:15, inner_z_mm, outer_z_mm, len_min_mm:600, len_max_mm:6000, brackets_max:8, wall_top_above_window_mm:150, ceiling_margin_mm:30, panel_top_below_rail_mm:30}`
  - `floor_gap_mm:10`, `overlap_mm:20`, `morph={stack:0, drop:1, drop_ref_mm:1000}`
  - `layers.inner={prefix:"Inner", pitch_closed_mm:100, pitch_stack_mm:28, fullness:2.2, amp_closed_mm, amp_stack_mm, modules_max:40, material:"Inner_Sheer", mesh:"InnerModule"}`
  - `layers.outer={prefix:"Outer", pitch_closed_mm:120, pitch_stack_mm:32, fullness:2.0, …, modules_max:32, material:"Outer_Fabric", mesh:"OuterModule"}`
  - `colors=[{id,label,hex,basis}]` 6개, `default_color:"cream"`, `basis={항목: 근거 문장}`
- 계산 규칙: `amp_* = amp_for_arc(pitch, fullness × pitch_closed)`. `inner_z_mm = 5 mm 단위 올림(amp_stack_inner + 15)`. `outer_z_mm = 5 mm 단위 올림(inner_z + amp_stack_inner + amp_stack_outer + 10)`.
- 색:

  | id | 이름 | hex | 근거 |
  |---|---|---|---|
  | cream | 크림 | #E8DCC3 | photo2_estimate |
  | beige | 베이지 | #D8C6B0 | photo3_estimate |
  | ivory | 아이보리 | #EFE9DC | none |
  | light_grey | 라이트 그레이 | #CDCBC6 | none |
  | greige | 그레이지 | #B4AB9E | none |
  | charcoal | 차콜 | #4B4946 | none |

- [ ] **Step 1: 실패하는 테스트 작성** — `tests/unit/test_curtain_designs.py`. 위쪽에 `sys.path.insert(0, str(ROOT/"tools/furniture"))` 후 `from curtain_ref import designs`.
```python
def test_arc_of_flat_wave_is_pitch(): assert abs(designs.sine_arc_mm(120, 0) - 120) < 0.01
def test_amp_for_arc_inverts_arc():
    a = designs.amp_for_arc(32, 240); assert abs(designs.sine_arc_mm(32, a) - 240) < 0.05
def test_stacked_layers_do_not_touch_each_other_or_wall():
    s = designs.spec(); i, o = s["layers"]["inner"], s["layers"]["outer"]
    assert s["rail"]["inner_z_mm"] - i["amp_stack_mm"] >= 10
    assert s["rail"]["outer_z_mm"] - o["amp_stack_mm"] >= s["rail"]["inner_z_mm"] + i["amp_stack_mm"] + 10
def test_closed_is_shallower_than_stacked():
    for L in designs.spec()["layers"].values(): assert L["amp_closed_mm"] < L["amp_stack_mm"]
def test_spec_file_matches_designs():  # 손으로 고친 사양 파일 금지
    assert json.loads((ROOT/"data/curtains/double_wave.json").read_text(encoding="utf-8")) == designs.spec()
def test_colors_unique_and_default_present():
    s = designs.spec(); ids = [c["id"] for c in s["colors"]]
    assert len(ids) == len(set(ids)) == 6 and s["default_color"] == "cream" in ids
```
- [ ] **Step 2: 실패 확인** — `uv run pytest tests/unit/test_curtain_designs.py -n0` → ModuleNotFoundError / FileNotFoundError.
- [ ] **Step 3: `designs.py` 구현** — `sine_arc_mm`는 사인 한 주기를 400칸으로 나눈 꺾은선 길이로 계산한다. `python tools/furniture/curtain_ref/designs.py --write`가 `write_spec(ROOT/"data/curtains/double_wave.json")`를 부르게 한다(indent 1, ensure_ascii False, 끝 줄바꿈). 실행해 파일을 만든다.
- [ ] **Step 4: 통과 확인** — 같은 명령 → 6 passed.
- [ ] **Step 5: 설계 문서 표 갱신** — 계산된 `inner_z_mm`, `outer_z_mm` 값을 설계 문서 §5 표의 "처음 계산" 자리에 적는다.
- [ ] **Step 6: 커밋** — `git add tools/furniture/curtain_ref data/curtains tests/unit/test_curtain_designs.py docs/curtain-double-2026-12-09.design.md && git commit -m "feat: 이중 커튼 사양 숫자와 사양 파일"`

### Task 2: 창 틀 계산 (스캔 창·사용자 창)

**Files:**
- Create: `services/recommender/recommender/curtain.py`
- Test: `tests/unit/test_curtain_geometry.py`

**Interfaces:**
- Produces:
```python
class CurtainTargetError(ValueError):  # .code, .label
    def __init__(self, code: str, label: str): ...
@dataclass(frozen=True)
class WindowFrame:
    kind: str; id: str; wall_id: str | None
    center: tuple[float, float]   # 벽 실내 면 위 창 가운데 (m)
    n: tuple[float, float]        # 실내 쪽 단위 법선
    u: tuple[float, float]        # (n[1], -n[0]) = GLB +X
    width_m: float; sill_m: float; height_m: float
    free_left_m: float; free_right_m: float   # 창 가장자리에서 −u / +u 쪽 모서리·문까지
def frame_from_opening(room: Room, opening_id: str, hidden_walls=(), hidden_openings=()) -> WindowFrame
def frame_from_placement(room: Room, placement: dict, hidden_walls=()) -> WindowFrame
```
- 규칙:
  - 스캔 창: `pose._inward(room, wall)`의 `v_axis`가 n, 면 = 가운데 줄 + n × `_thick(wall)`/2.
  - 사용자 창(`sku == "decor:window"`): `wall_id`가 남아 있는 스캔 벽이면 그 벽의 n, 아니면 (cos yaw, sin yaw). 면 = `center_xz` + n × `size_m[2]`/2. 폭 `size_m[0]`, 높이 `size_m[1]`, 창턱 `base_m`.
  - 옆 여유: `recommender.wallspan.wall_chains`로 같은 줄 벽 묶음을 찾는다. 모서리 쪽 끝은 옆 벽 두께/2 + 0.02 m만큼 안으로. 같은 묶음 위 다른 개구부(문·창·opening)의 가장자리에서 멈춘다. 벽 묶음이 없는 사용자 창(가벽)은 여유 0.
  - 거부: 없는 id → `CurtainTargetError("window_missing", "연결한 창이 없어졌어요. 다시 연결해 주세요")`. 문·opening·유리문·기타 배치 → `("not_window", "창문을 골라 주세요")`. hidden_openings에 있거나 벽이 hidden_walls에 있으면 window_missing.

- [ ] **Step 1: 실패하는 테스트** — 방: 벽 w1 (0,0)→(6,0) 두께 0.2 높이 2.6, 바닥 [[0,0],[6,0],[6,5],[0,5]], 나머지 세 벽 포함. 창 o1: w1, offset 2.0, width 2.0, sill 0.4, height 1.8.
```python
def test_scan_window_frame_on_inner_face():
    f = frame_from_opening(room(), "o1")
    assert f.center == pytest.approx((3.0, 0.1)) and f.n == pytest.approx((0, 1)) and f.u == pytest.approx((1, 0))
    assert f.width_m == 2.0 and f.free_left_m == pytest.approx(2.0 - 0.1 - 0.02, abs=1e-6)
def test_free_space_stops_at_door_on_same_wall():  # 문 d1: w1 offset 4.6 width 0.9
    assert frame_from_opening(room(door=True), "o1").free_right_m == pytest.approx(0.6)
def test_user_window_on_scan_wall_uses_wall_normal():
    pl = {"placement_id": "pl1", "sku": "decor:window", "center_xz": [3, 0], "yaw_rad": 0.3, "size_m": [1.2, 1.2, 0.14], "base_m": 0.9, "wall_id": "w1"}
    f = frame_from_placement(room(), pl); assert f.n == pytest.approx((0, 1)) and f.center == pytest.approx((3, 0.07))
def test_door_and_unknown_are_rejected():
    with pytest.raises(CurtainTargetError) as e: frame_from_opening(room(door=True), "d1")
    assert e.value.code == "not_window"
    with pytest.raises(CurtainTargetError) as e: frame_from_opening(room(), "nope")
    assert e.value.code == "window_missing"
def test_hidden_opening_or_wall_is_missing():
    for kw in ({"hidden_openings": ["o1"]}, {"hidden_walls": ["w1"]}):
        with pytest.raises(CurtainTargetError): frame_from_opening(room(), "o1", **kw)
```
- [ ] **Step 2: 실패 확인** — `uv run pytest tests/unit/test_curtain_geometry.py -n0` → ImportError.
- [ ] **Step 3: 위 두 함수와 자료형 구현**
- [ ] **Step 4: 통과 확인** — 5 passed.
- [ ] **Step 5: 커밋** — `feat: 커튼 창 틀 계산 (스캔 창·사용자 창)`

### Task 3: 레일·패널·완전 개방 어려움

**Files:** Modify `services/recommender/recommender/curtain.py` · Test `tests/unit/test_curtain_geometry.py`

**Interfaces:**
- Consumes: Task 1 사양 dict, Task 2 `WindowFrame`.
- Produces: `solve(spec: dict, frame: WindowFrame, setup: dict, ceiling: dict, obstacles: list[dict] = ()) -> dict`
  - `setup = {mount: "ceiling"|"wall_top"}`, `ceiling = {mm: int|None, ok: bool, confirmed: bool, src: str|None}`. `obstacles`는 Task 4에서 쓴다.
  - 반환:
```
{geometry_state, installation_state: "unverified", open_limited: bool, issues: [{code, level: "no"|"check"|"info", label}],
 rail: {y_mm, length_mm, extend_left_mm, extend_right_mm, origin_xz, normal_xz, inner_z_mm, outer_z_mm, brackets: [x_mm...]},
 panels: {inner|outer: {L|R: {count, fixed_mm, lead_closed_mm, lead_open_mm, stack_mm}}},
 drop_mm, coverage_open_mm: {inner|outer: {L, R}}, ceiling}
```
  - 패널 x 값은 레일 가운데 기준 mm(+X = u).
- 계산(이 순서로):
  1. 레일 윗면 `y_mm`:
     - 천장형: 천장 mm. 천장을 모르면 `need_ceiling`으로 바로 돌려준다(rail·panels = None).
     - 벽 상단형: (창턱 + 창 높이) mm + 150. 천장을 알면 천장 − 30을 넘지 않게 한다.
  2. 확장:
     - 쪽마다 10 mm씩 늘려 가며 두 층 모두 `stack ≤ 확장`이 되는 가장 작은 값을 찾는다. `W = 확장 + 창폭/2 + overlap/2 − cap`, `count = clamp(round(W / pitch_closed), 2, modules_max)`, `stack = count × pitch_stack`.
     - 그 값을 옆 여유(mm)로 자른다.
  3. 길이 = 창폭 + 확장 L + 확장 R.
     - 600 미만이면 blocked(`too_narrow`, "창이 좁아 커튼을 달 수 없어요").
     - 6,000 초과이거나 `W / pitch_closed > modules_max + 0.5`이면 blocked(`too_long`, "6 m 넘는 레일은 아직 지원하지 않아요").
  4. 위치(레일 가운데 기준 mm): 창 가운데 `x_w = (확장 L − 확장 R)/2`, `fixed_L = −(길이/2 − cap)`, `lead_closed_L = x_w + overlap/2`, `lead_open_L = fixed_L + stack_L`. R은 부호를 바꾼다.
  5. 가림:
     - `coverage_open_mm[층][쪽] = max(0, stack − 확장)`.
     - 어느 하나라도 5 mm를 넘으면 `open_limited`, `limited`, 이슈 `open_limited`(check, "완전 개방 어려움: 열어도 왼쪽 {n} mm·오른쪽 {m} mm를 가려요"). n, m은 두 층 중 큰 값.
  6. `drop_mm = y_mm − panel_top_below_rail_mm − floor_gap_mm`. `origin_xz` = 창 가운데 면 + u × (확장 R − 확장 L)/2/1000. `normal_xz = n`.
  7. 브래킷: 벽 상단형만 `min(8, ceil(길이/1000)+1)`개를 −길이/2+100 ~ 길이/2−100에 고르게 둔다. 천장형은 [].
  8. 늘 붙는 이슈:
     - `sash_unknown`(check, "창짝 여는 방향·손잡이 위치 확인 필요")
     - `fixing_unknown`(check, "레일 고정 바탕(천장 보강·석고) 현장 확인 필요")
     - 천장 미확인이면 `ceiling_unconfirmed`(check, "천장 높이 확인 필요(스캔값)")
  9. 상태 우선순위: blocked > need_ceiling > conflict > limited > ok.

- [ ] **Step 1: 실패하는 테스트** (Task 2 방, 천장 `{mm:2600, ok:True, confirmed:True, src:"measured"}`)
```python
def test_rail_clears_glass_when_room_allows():
    r = solve(SPEC, frame_from_opening(room(), "o1"), {"mount": "ceiling"}, C)
    assert r["geometry_state"] == "ok" and r["rail"]["y_mm"] == 2600
    for L in ("inner", "outer"):
        for s in "LR": assert r["panels"][L][s]["stack_mm"] <= r["rail"][f"extend_{'left' if s == 'L' else 'right'}_mm"]
    assert r["coverage_open_mm"]["outer"] == {"L": 0, "R": 0}
def test_no_side_room_limits_both_sides():  # 창이 벽 전체 폭(offset 0.1, width 5.8)
    r = solve(SPEC, frame_from_opening(room(full=True), "o1"), {"mount": "ceiling"}, C)
    assert r["geometry_state"] == "limited" and r["open_limited"]
    assert r["coverage_open_mm"]["outer"]["L"] > 0 and r["coverage_open_mm"]["outer"]["R"] > 0
    assert "완전 개방 어려움" in next(i["label"] for i in r["issues"] if i["code"] == "open_limited")
def test_unknown_ceiling_is_not_drawn():
    r = solve(SPEC, frame_from_opening(room(), "o1"), {"mount": "ceiling"}, {"mm": None, "ok": False, "confirmed": False, "src": None})
    assert r["geometry_state"] == "need_ceiling" and r["rail"] is None
def test_wall_top_sits_above_window_with_brackets():
    r = solve(SPEC, frame_from_opening(room(), "o1"), {"mount": "wall_top"}, C)
    assert r["rail"]["y_mm"] == 2350 and 2 <= len(r["rail"]["brackets"]) <= 8
def test_too_narrow_and_too_long_are_blocked():
    assert solve(SPEC, tiny_frame(0.2), {"mount": "ceiling"}, C)["geometry_state"] == "blocked"
    assert solve(SPEC, tiny_frame(6.5), {"mount": "ceiling"}, C)["geometry_state"] == "blocked"
def test_open_lead_leaves_fabric_bundle():
    p = solve(SPEC, frame_from_opening(room(), "o1"), {"mount": "ceiling"}, C)["panels"]["outer"]["L"]
    assert p["lead_open_mm"] - p["fixed_mm"] == p["count"] * SPEC["layers"]["outer"]["pitch_stack_mm"] > 0
def test_scan_ceiling_adds_check():
    r = solve(SPEC, frame_from_opening(room(), "o1"), {"mount": "ceiling"}, {**C, "confirmed": False, "src": "scan"})
    assert any(i["code"] == "ceiling_unconfirmed" for i in r["issues"])
```
  - `tiny_frame(w)`: 넓은 여유(양쪽 3 m)를 가진 `WindowFrame`을 직접 만든다.
- [ ] **Step 2: 실패 확인** — `uv run pytest tests/unit/test_curtain_geometry.py -n0` → `solve` 없음.
- [ ] **Step 3: `solve` 구현**(위 계산 그대로)
- [ ] **Step 4: 통과 확인** — 12 passed.
- [ ] **Step 5: 커밋** — `feat: 커튼 레일·패널·완전 개방 어려움 계산`

### Task 4: 닫힘·열림 간섭

**Files:** Modify `services/recommender/recommender/curtain.py` · Test `tests/unit/test_curtain_geometry.py`

**Interfaces:**
- Consumes: `recommender.collide.penetration(a, b)`. 상자 형식은 `{xz, yaw(폭 축), w, d, y0, y1}`(m).
- Produces:
  - `solve(..., obstacles)`가 이슈 `closed_hit`(check, "닫으면 {label}에 닿아요")와 `open_hit`(check, "열면 {왼쪽|오른쪽} {label}에 걸려요")를 더하고, 하나라도 있으면 `conflict`.
  - `obstacles`는 `_light_env`의 `boxes + door_sweeps` 그대로다(`{id, label, c, yaw, w, d, z0_mm, z1_mm}`).
- 영역:
  - 닫힘 = 레일 전체 길이 × 깊이 [0, outer_z + amp_closed_outer] × 높이 [floor_gap, y_mm].
  - 열림 L·R = 쪽마다 [fixed, fixed ± max(두 층 stack)] × 깊이 [0, outer_z + amp_stack_outer] × 같은 높이.
  - 겹침 판정은 `penetration(...)[0] > 0.01`.
  - 같은 장애물이 닫힘에 이미 걸렸으면 open_hit로 또 쓰지 않는다.

- [ ] **Step 1: 실패하는 테스트**
```python
def test_cabinet_beside_window_hits_only_when_open():  # 상부장: 창 오른쪽 끝 바로 옆, 벽에서 0.2~0.55 m, 높이 1.4~2.2 m
    r = solve(SPEC, frame_from_opening(room(), "o1"), {"mount": "ceiling"}, C, [cab_right()])
    codes = [i["code"] for i in r["issues"]]
    assert "open_hit" in codes and "closed_hit" not in codes and r["geometry_state"] == "conflict"
    assert "오른쪽" in next(i["label"] for i in r["issues"] if i["code"] == "open_hit")
def test_sofa_against_window_hits_when_closed():
    r = solve(SPEC, frame_from_opening(room(), "o1"), {"mount": "ceiling"}, C, [sofa_under_window()])
    assert [i["code"] for i in r["issues"]].count("closed_hit") == 1 and "open_hit" not in [i["code"] for i in r["issues"]]
def test_far_furniture_is_ignored():
    assert solve(SPEC, frame_from_opening(room(), "o1"), {"mount": "ceiling"}, C, [far_table()])["geometry_state"] == "ok"
```
  - 고정 상자 세 개는 테스트 파일 안 함수로 둔다(`c`, `yaw=0`, `w`, `d`, `z0_mm`, `z1_mm`, `label`).
  - `cab_right`의 x 범위는 Task 3 계산의 [창 오른쪽 끝, 레일 오른쪽 끝] 안에 들어가고, 깊이(z)가 닫힘 영역보다 깊은 쪽에만 걸치게 둔다. 그래야 닫힘 깊이(amp_closed)에는 안 닿고 열림 깊이(amp_stack)에만 닿는다.
- [ ] **Step 2: 실패 확인** — 3 failed.
- [ ] **Step 3: 구현**
- [ ] **Step 4: 통과 확인** — 15 passed.
- [ ] **Step 5: 커밋** — `feat: 커튼 닫힘·열림 간섭 검사`

### Task 5: 서비스 mixin·저장 재계산·API

**Files:**
- Create: `services/core/core/service_curtains.py`
- Modify:
  - `services/core/core/service.py`: `CurtainMixin`을 import해 `Service` 상속 목록 맨 앞에 넣는다. `_save_project`에서 `self._sync_lights(p)` 바로 다음에 `self._sync_curtains(p)`를 부른다.
  - `services/api/api/main.py`: 조명 라우트 아래.
- Test: `tests/integration/test_curtain_service.py`, `tests/integration/test_curtain_routes.py`

**Interfaces:**
- Consumes: Task 2~4 함수, `LightMixin._light_env(p, room)`, `LightMixin._ceiling_data(p, room)`, `Service._standing(room, p)`.
- Produces(`class CurtainMixin`):
  - `curtain_models() -> {"models": [사양...]}`(`config.ROOT/"data/curtains"/*.json`, lru_cache)
  - `curtain_windows(pid) -> {"windows": [{kind, id, label, width_mm, wall_id, curtain_id|None}]}`
    - 스캔 창 label = "창 {폭 m:.1f} m", 사용자 창 label = "직접 넣은 창 {폭:.1f} m"
  - `place_curtain(pid, body) -> {applied, curtain, conflict?, scene_state, project?}`
    - body 키: model, target{kind,id}, mount="ceiling", outer_color=default, replace=False, dry_run=False
    - 같은 창에 커튼이 이미 있고 replace가 아니면 `{applied: False, conflict: {curtain_id}}`
  - `update_curtain(pid, cid, body)`
    - body 키: inner_open, outer_open(0~1), outer_color, mount, target(다시 연결), dry_run
  - `delete_curtain(pid, cid)`
  - `_curtain_ceiling(p, room, xz) -> {mm, ok, confirmed, src}`
    - `_ceiling_data` zones 중 kind "ceiling"이고 polygon_m이 점을 품은 것이 먼저, 없으면 base.
  - `_solve_curtain(p, room, C) -> None`(C를 제자리에서 갱신)
  - `_sync_curtains(p) -> None`
- 저장 레코드: `{curtain_id:"ct_"+hex10, model, target, mount, inner_open, outer_open, outer_color}` + `solve` 반환 키 전부.
  - 창을 못 찾으면 `geometry_state:"relink"`, `rail:None`, `panels:None`, 이슈 window_missing(no).
- 입력 오류는 `Invalid`. 메시지:
  - 모르는 키 "모르는 커튼 입력 항목이에요"
  - 열림 값 "열림 정도는 0~1 사이 숫자예요"
  - 색 "이 커튼에 없는 색이에요"
  - 개수 "커튼은 20개까지 달 수 있어요"
  - not_window는 그 label 그대로
- API(pydantic, extra forbid):
  - `GET /api/curtains/models`
  - `GET /api/projects/{pid}/curtains/windows`
  - `POST /api/projects/{pid}/curtains`(CurtainPlaceIn)
  - `PATCH /api/projects/{pid}/curtains/{cid}`(CurtainPatchIn, inner/outer_open `Field(None, ge=0, le=1)`)
  - `DELETE /api/projects/{pid}/curtains/{cid}`

- [ ] **Step 1: 실패하는 서비스 테스트** — `test_light_service.py`의 가짜 서비스 틀을 따르되 `class TestService(CurtainMixin, LightMixin)`로 만들고 `_standing = staticmethod(Service._standing)`. 방은 Task 2와 같고 창 o1. 천장은 `set_ceiling('p', {'base_mm':2600,'base_source':'measured','base_confirmed':True})`.
```python
def test_place_on_scan_window_saves_record():
    r = s.place_curtain("p", {"model": "double_wave", "target": {"kind": "opening", "id": "o1"}})
    C = r["curtain"]; assert r["applied"] and C["outer_color"] == "cream" and C["inner_open"] == 0 and C["geometry_state"] == "ok"
def test_place_on_user_window(): ...  # placements에 decor:window(pl1) 넣고 target placement → applied
def test_door_and_wall_are_rejected():  # target opening d1 → Invalid("창문을 골라 주세요"), target placement decor:wall → 같은 메시지
def test_second_set_on_same_window_asks_replace():
    a = place(); b = place()
    assert b["applied"] is False and b["conflict"]["curtain_id"] == a["curtain"]["curtain_id"]
    c = place(replace=True); assert c["applied"] and len(s.p["scene_state"]["curtains"]) == 1
def test_open_state_and_colour_are_saved_per_curtain():  # 창 o1, o2 각각 커튼 → A만 update outer_color="charcoal", inner_open=1
    assert A["outer_color"] == "charcoal" and B["outer_color"] == "cream" and A["outer_open"] == 0 and A["inner_open"] == 1
def test_resize_window_recomputes_rail():  # room의 o1 width 2.0 → 1.0 바꾸고 _save_project → rail.length_mm 줄어듦
def test_moving_user_window_recomputes_on_new_wall():  # pl1 wall_id w1 → w2로, center 이동 후 _save_project → normal_xz가 w2 법선
def test_deleted_or_hidden_window_needs_relink():  # placements에서 pl1 삭제 → geometry_state "relink", rail None, 레코드는 남음
def test_window_on_removed_wall_needs_relink():  # scene_state.hidden_walls=["w1"] 후 저장 → relink
def test_relink_to_other_window(): # update target o2 → geometry_state ok
def test_lower_kitchen_ceiling_zone_is_used():  # ceiling zone polygon이 창 앞을 품고 height_mm 2400 → rail.y_mm 2400
def test_windows_list_marks_existing_curtain(): # curtain_windows → o1 항목 curtain_id 채움, d1은 목록에 없음
```
- [ ] **Step 2: 실패하는 라우트 테스트** — `test_lighting_routes.py`의 `home` fixture를 그대로 쓴다(사각형 방에 o1 창 추가).
  - `GET /api/curtains/models` → 200, models[0].key == "double_wave"
  - POST → 200 applied
  - PATCH `{"inner_open": 2}` → 422
  - DELETE → curtains == []
- [ ] **Step 3: 실패 확인** — `uv run pytest tests/integration/test_curtain_service.py tests/integration/test_curtain_routes.py -n0` → ImportError / 404.
- [ ] **Step 4: mixin·라우트 구현**
- [ ] **Step 5: 통과 확인** — 두 파일 모두 pass. `uv run pytest -k "light or curtain" -n0`도 pass(조명 회귀 없음).
- [ ] **Step 6: 커밋** — `feat: 커튼 배치·개폐·색 저장 서비스와 API`

### Task 6: 텍스처·Fusion 장착 기준·Blender GLB

**Files:**
- Create: `tools/furniture/curtain_ref/make_textures.py`, `fusion_job.py`, `bl_build.py`, `bl_verify.py`
- Create(산출, 커밋함): `apps/web/models/curtains/double_wave.glb`
- Test: `tests/unit/test_curtain_fusion_job.py`, `bl_verify.py`가 GLB 검수 테스트를 겸한다(먼저 작성).

**Interfaces:**
- Consumes:
  - 사양 파일
  - `tools/furniture/living_ref/bl_common.py`의 `reset, new_collection, empty, material, mesh_obj, export_glb, patch_glb`(`sys.path`로 불러 쓴다. 고치지 않는다)
- Produces:
  - GLB 노드 이름(설계 §5): `CurtainSet`, `Rail`, `Rail_Body`, `Rail_Cap_L`, `Rail_Cap_R`, `Rail_Bracket_01..08`, `Inner_L`, `Inner_R`, `Outer_L`, `Outer_R`, `{prefix}_{L|R}_M{00..}`
  - 모양 키 순서 `stack`(0), `drop`(1)
  - 재질 `Rail_Metal`, `Inner_Sheer`(BLEND, 양면), `Outer_Fabric`(불투명, sheen)
  - `fusion_job.job_for_spec(spec: dict, job_id: str, out: Path) -> dict`(HouseTwinCab 작업 형식 `{job_id,label,params,parts:[{name,role,box}],export}`)
  - `fusion_job.box_overlaps(parts) -> list[tuple[str,str,float]]`(Python 쪽 사전 점검)
- 형상 규칙:
  - 주름 칸 = x [0, pitch_closed] 사인 한 주기(가로 24칸, 세로 32칸).
  - `stack` 키 = 같은 위상에서 pitch_stack·amp_stack. 패널 위 80 mm는 헤딩, 아래 60 mm는 밑단(두께 4 mm 접은 단).
  - `drop` 키 = 헤딩 아래부터 밑단 위까지는 비율로, 밑단 꼭짓점은 전부 −1,000 mm.
  - 칸 메쉬는 층마다 하나를 만들어 모든 칸 노드가 같이 쓴다. 기준 상태로 내보낼 때 칸은 기준 레일 3,000 mm·닫힘 위치에 두고, 쓰지 않는 칸은 숨기지 않고 레일 끝에 겹쳐 둔다(웹이 위치를 정함).
- 텍스처(`make_textures.py OUT/textures`):
  - `inner_weave.png`(1024², RGBA, 직조 + 알파 0.55~0.75)
  - `outer_weave.png`(1024², 흑백 직조, 평균 밝기 ≥ 0.92)
  - `outer_normal.png`
  - 노이즈만 쓰고 사진 픽셀은 안 쓴다.
- Fusion 부품(mm, 원점·축은 GLB와 같음, box `[x0,y0,z0,x1,y1,z1]`):
  - `wall`(z −100~0)
  - `rail_inner`, `rail_outer`(폭 28 mm, 높이 30 mm)
  - `stack_inner_L`·`stack_outer_L`(레일 밑면 아래 ~ floor_gap, 깊이 = 레일 z ± amp_stack, 폭 = 기준 레일의 stack)
  - 같은 R
  - 이 부품들끼리 겹치면 안 된다.

- [ ] **Step 1: 실패하는 Fusion 작업 테스트** — `tests/unit/test_curtain_fusion_job.py`: `job_for_spec(spec(), "t", tmp)`의 parts 이름 집합이 위 목록과 같다. `box_overlaps(parts) == []`.
- [ ] **Step 2: 실패 확인 → `fusion_job.py` 구현 → 통과 확인** — `uv run pytest tests/unit/test_curtain_fusion_job.py -n0`
- [ ] **Step 3: Fusion 실행**
  - `ls ~/Documents/HouseTwinFusionJobs/addin_status.json`으로 애드인이 켜져 있는지 확인한다.
  - 켜져 있으면 `uv run python tools/furniture/curtain_ref/fusion_job.py --out OUT/fusion`을 실행한다. 결과 `issues == []`이고 f3d·STEP이 `OUT/fusion`에 생기면 통과다.
  - 꺼져 있으면 `OUT/fusion/STATUS.txt`에 "Fusion 미검수(애드인 꺼짐)"라고 쓰고, 사용자에게 애드인을 켜 달라고 요청할 항목으로 남긴다.
- [ ] **Step 4: `bl_verify.py` 먼저 작성** — GLB를 glTF JSON으로 읽어 다음을 확인하고 `OUT/qa-glb.json`을 쓴다. 하나라도 어기면 exit 1.
  - 노드 이름 전부 있음
  - 칸 노드 수 = 사양 modules_max(층·쪽마다)
  - 칸 메쉬 morph target 2개(stack, drop)
  - 재질 3개와 Inner_Sheer alphaMode BLEND·doubleSided
  - Outer_Fabric baseColorTexture 있음
  - 기준 상태 경계 상자의 바닥 y ≈ floor_gap(±2 mm)·윗면 y ≈ 2,300(±2 mm)
  - 파일 크기 < 4 MB
- [ ] **Step 5: 실패 확인** — GLB가 없어서 exit 1.
- [ ] **Step 6: `make_textures.py`, `bl_build.py` 구현·실행**
  - `uv run python tools/furniture/curtain_ref/make_textures.py OUT/textures`
  - `blender ... bl_build.py -- --out OUT`: `OUT/double_wave.blend`, `OUT/double_wave.glb`를 만들고 `apps/web/models/curtains/`로 복사
- [ ] **Step 7: 통과 확인** — `blender ... bl_verify.py -- --out OUT` → exit 0, qa-glb.json `ok: true`.
- [ ] **Step 8: 커밋** — 스크립트 4개, 테스트, GLB. `feat: 이중 커튼 GLB와 텍스처·Fusion 장착 기준 도구`

### Task 7: 웹 3D 레이어

**Files:**
- Create: `apps/web/js/curtain3d.js`
- Modify: `apps/web/js/viewer.js`
- Test: `tests/web/curtain3d.test.mjs`

**Interfaces:**
- Consumes: Task 5 저장 레코드, 사양(models).
- Produces:
```js
export function panelPose(panel, layerSpec, f)        // → {pitch_mm, weight, modules: [{x_mm}]}
export function stepOpen(cur, target, dtMs, durMs = 1200) // → 다음 값 (한 프레임 최대 dt/dur 만큼, 넘치지 않음)
export function applyCurtainPose(root, spec, curtain, state) // state = {inner, outer} 지금 열림 값
export function createCurtainLayer(scene, {loadModel, wake, onError})
  // → {group, set(curtains, models), setOpen(id, {inner?, outer?}), update(dt), select(id), pick(raycaster), info(id), dispose()}
```
- `panelPose` 계산:
  - 앞끝 = lerp(lead_closed, lead_open, f), 간격 p = |앞끝 − fixed| / count, weight = clamp((pitch_closed − p)/(pitch_closed − pitch_stack), −0.25, 1).
  - L 칸 i의 x = 앞끝 − (i+1)·p, R 칸 i의 x = 앞끝 + i·p.
- `applyCurtainPose`:
  - `CurtainSet.position.y = (rail.y_mm − 2300)/1000`
  - Rail_Body scale.x = (length − 2·cap)/1000, 캡 x = ±(length/2 − cap/2)
  - 브래킷은 `rail.brackets` 수만 보이고 나머지는 숨김
  - 칸 0..count−1만 보이고 x는 panelPose, `morphTargetInfluences = [weight, (rail.y_mm − 2300)/1000]`
  - 칸은 레일 z(inner_z/outer_z)에 그대로 둔다
- `set`:
  - 커튼마다 GLB를 복제하고, 모든 메쉬 재질을 커튼마다 복제한다.
  - Outer_Fabric 복제본 color = outer_color hex.
  - wrap 위치 = origin_xz, rotation.y = atan2(n_x, n_z).
  - geometry_state가 relink·need_ceiling·blocked면 visible false.
  - 처음 받은 커튼은 지금 값 = 저장값. 이미 있는 커튼은 목표만 저장값으로 바꾼다(순간 이동 없음).
- `update(dt)`: 목표와 다른 것만 stepOpen으로 움직이고, 움직이는 동안 `wake()`를 부른다.
- viewer:
  - `createLightLayer` 옆에 `curtainLayer` 생성
  - loop에서 `for (const r of rigs.values())` 다음 줄에 `curtainLayer.update(dt)`
  - pick 대상에 `curtainLayer.group` 추가, `userData.curtainId` → `{type:'curtain', id}`
  - api에 `setCurtains(curtains, models)`, `setCurtainOpen(id, v)`, `selectCurtain(id)`, `curtainInfo(id)`, `setWindowPick(on)`
    - `setWindowPick`: kind window 메쉬와 decor:window 제품에 강조색, 끄면 원래대로
  - dispose에 `curtainLayer.dispose()`

- [ ] **Step 1: 실패하는 테스트** — `lighting.test.mjs`처럼 THREE로 가짜 GLB(노드 이름·morphTargetInfluences 2칸·재질 3개)를 만든다.
```js
test('closed panel spans fixed to lead and open leaves bundle', ...)       // f=0 → 칸 x 범위가 fixed~lead_closed, f=1 → 폭 = count*pitch_stack
test('modules only move along x and keep y/z', ...)
test('stepOpen continues from current value', ()=>{ let v=stepOpen(0,1,600); v=stepOpen(v,0,300); assert.ok(v>0.2&&v<0.5); })
test('outer colour is per curtain', ...)  // 두 커튼 set → A 색만 바꿈 → B Outer_Fabric·A Inner_Sheer color 그대로, 재질 객체가 서로 다름
test('relink curtain is not drawn', ...)
test('re-set with new target animates instead of jumping', ...) // set(open 0) → set(open 1) 직후 info().inner < 1, update 여러 번 → 1
```
- [ ] **Step 2: 실패 확인** — `node --test tests/web/curtain3d.test.mjs` → 모듈 없음.
- [ ] **Step 3: `curtain3d.js` 구현, viewer 연결**
- [ ] **Step 4: 통과 확인** — `node --test tests/web/curtain3d.test.mjs tests/web/lighting.test.mjs` pass.
- [ ] **Step 5: 커밋** — `feat: 커튼 3D 레이어 (노드 여닫기·커튼별 겉 색)`

### Task 8: 웹 패널·편집기 연결

**Files:**
- Create: `apps/web/js/curtain.js`
- Modify:
  - `apps/web/js/remodel.js`: `lightingLib` 옆에 `<section id="curtainLib" aria-label="커튼" hidden>`
  - 꾸미기 탭 보이기 규칙을 조명과 같게
  - `onPick`에서 `lightArm` 처리 바로 앞에 `if (curtainArm) { curtainArm(hit || {}); return; }`
  - 프로젝트를 다시 받을 때 `viewer.setCurtains(project.scene_state.curtains || [], curtainModels)`
  - `apps/web/style.css`(패널 스타일 몇 줄)
  - `apps/web/sw.js`: VERSION +1, SHELL에 `./js/curtain.js`, `./js/curtain3d.js`
- Test: `tests/web/curtain.test.mjs`

**Interfaces:**
- Consumes: Task 5 API, Task 7 viewer API.
- Produces:
  - `curtainPanelHtml({curtain, model, windows}) -> string`(순수)
  - `issueLines(curtain) -> [{level, text}]`(순수)
  - `mountCurtains(box, {pid, api, toast, viewer, getScene, onScene, arm, disarm}) -> {select(id), refresh(), dispose()}`
- 화면:
  - 카드 "이중 커튼" → `arm()`으로 창 고르기
    - 힌트: "커튼을 달 창을 눌러 주세요"
    - `viewer.setWindowPick(true)`
    - 창 목록 드롭다운
    - 창이 아닌 것을 누르면 toast "창문을 골라 주세요"
  - 고른 커튼:
    - 버튼 `data-ct="inner-open|inner-close|inner-half|outer-open|outer-close|outer-half|both-open|both-close"`(half = 0.5), 누르면 바로 `viewer.setCurtainOpen`을 부르고 PATCH
    - 색 견본 `data-ct-color`
    - 설치 방식 select
    - 이슈 목록(완전 개방 어려움·간섭·확인 필요)
    - 상태 배지("웹 배치 가능" / "완전 개방 어려움" / "간섭 있음" / "다시 연결 필요" / "천장 높이 입력 필요")와 "시공 확인 전"
    - 교체 확인(confirm 대화상자 대신 패널 안 버튼 두 개 "교체" / "그대로 두기")
    - 삭제
    - 다시 연결(창 목록)
  - need_ceiling: 천장 입력란 → 기존 `PUT /api/projects/{pid}/ceiling`

- [ ] **Step 1: 실패하는 테스트** — `curtainPanelHtml`이 다음을 지키는지 확인한다.
  - 버튼 8개가 있다.
  - 색 견본이 6개이고 지금 색에 `aria-pressed="true"`가 붙는다.
  - limited 커튼에서 "완전 개방 어려움"이 보인다.
  - relink 커튼에서 개폐 버튼은 disabled이고 "다시 연결"이 보인다.
  - 모든 상태에 "시공 확인 전"이 보인다.
  - `issueLines`가 check와 no를 구분한다.
- [ ] **Step 2: 실패 확인** — `node --test tests/web/curtain.test.mjs`
- [ ] **Step 3: 구현·연결**
- [ ] **Step 4: 통과 확인** — `node --test tests/web/*.test.mjs` 전체 pass(알려진 시간 민감 테스트 `wifi`, `stops`가 실패하면 따로 다시 돌려 확인하고 기록).
- [ ] **Step 5: 커밋** — `feat: 커튼 패널 (창만 고르기·속겉 개폐·겉 색·다시 연결)`

### Task 9: 비교 렌더·점수

**Files:**
- Create: `tools/furniture/curtain_ref/bl_render.py`, `review.py`, `scores.json`
- 산출(커밋 안 함): `OUT/renders/`, `OUT/sheets/`

**Interfaces:**
- Consumes: Task 6 GLB, Task 7의 `panelPose`와 같은 계산.
  - Python 쪽은 `curtain.py`에 `panel_pose(panel, layer_spec, f)`를 두고 Task 7 JS와 같은 값을 내는지 `tests/unit/test_curtain_geometry.py::test_panel_pose_matches_js_fixture`로 묶는다. fixture는 `tests/web/fixtures/curtain_pose.json`이고 JS 테스트도 같은 파일을 읽는다.
- 렌더 장면:
  - 벽(흰 무광)·창 구멍·바닥만 둔다. 조명은 거실과 같다(Khronos PBR Neutral, 노출 −0.7, 회색 스튜디오 HDRI).
  - 창 뒤에 밝은 면을 두어 비침을 본다.
- 상태: A 속만 닫힘(겉 다 열림) ↔ 사진 1, B 겉만 닫힘 ↔ 사진 2, C 속 닫힘 + 겉 열림 ↔ 사진 3, D 반 열림(사진 없음, 주름 모임 확인), 정면·사선 각각. 썸네일 `OUT/renders/thumb.png`(512², 상태 C 사선, 배경 투명)도 만든다 → Task 11이 `apps/web/models/curtains/double_wave.png`로 복사.
- `review.py compose --out OUT --refs <refs 폴더>`가 사진|렌더 나란히 시트를 만든다. `scores.json` 형식:

  `{"inner": {"look": n, "material": n, "note": "…"}, "outer": {...}, "set": {...}}`
- 판정: 각 점수 ≥ 70이면 통과, 목표는 80. 70 미만이면 Task 6 형상·재질을 고쳐 다시 렌더한다(최대 3회). 그래도 미달이면 미달 그대로 적는다.

- [ ] **Step 1: `panel_pose` 테스트 작성** — fixture 3개(f = 0, 0.5, 1)를 Python과 JS가 같은 값으로 내는지 확인한다(소수 3자리) → 실패 확인 → 구현 → 통과.
- [ ] **Step 2: 렌더 실행**
  - `blender ... bl_render.py -- --out OUT`
  - `uv run python tools/furniture/curtain_ref/review.py compose --out OUT --refs C:/Users/aicam/Documents/HouseTwinCurtainRef/refs`
- [ ] **Step 3: 시트를 직접 보고 점수 매기기** — 색은 사진 안의 흰 천장 대비 상대 밝기로 비교한다(원색 단정 금지).
  - cream·beige hex를 고치면 `designs.py`를 고치고 사양 파일을 다시 쓴다.
  - Task 1 테스트를 다시 돌린다.
- [ ] **Step 4: 커밋** — 스크립트·scores.json·fixture. `feat: 커튼 비교 렌더와 외형·재질 점수`

### Task 10: 실제 편집기 검수 ①~⑥

**Files:**
- Create: `tests/e2e/curtain_flow.js`(Playwright, 다른 PC에서 다시 돌릴 용도), `docs/curtain-double-2026-12-09.md`(결과 기록)

**Steps:**
- [ ] **Step 1:** 워크트리에서 `uv run lgb-api`를 실행한다(백그라운드, 포트는 `.env`의 API_PORT). 내장 브라우저로 샘플 집을 열고, 사각형 거실이 없으면 `data/samples/synthetic_room.usdz`로 만든다.
- [ ] **Step 2:** 내장 브라우저에서 다음을 차례로 확인하고, 항목마다 스크린샷 파일명과 결과를 기록 문서에 적는다.
  - ① 창에만 설치: 벽·문·가구를 누르면 "창문을 골라 주세요"가 나오고, 창을 누르면 달린다.
  - ② 속만 열기, 겉만 열기, 둘 다 열기·닫기. 연속으로 눌러도 순간이동하지 않는다(`viewer.curtainInfo` 값을 프레임마다 기록해 단조 증가·감소인지 확인).
  - ③ 폭이 다른 창 두 곳(스캔 창 + 직접 넣은 창 1.2 m)에 단다.
  - ④ 창 옆에 상부장(꾸미기 '벽 수납장')을 두면 "열면 … 걸려요"가 나온다.
  - ⑤ A창 겉 색만 바꾼다.
  - ⑥ 새로고침 뒤 색·개폐·연결이 복원된다.
  - 추가: 속커튼 비침을 정면·사선에서 보고, 겹침 깜빡임이 없는지 확인한다(카메라를 10° 단위로 돌려 스크린샷 5장).
  - 추가: 창 크기를 바꾸면 다시 계산되고, 창을 지우면 다시 연결 표시가 나온다.
- [ ] **Step 3:** 못 한 항목은 기록 문서에 **'GLB 검수 완료 / HouseTwin 편집기 미검수'**로 적고 이유를 쓴다.
- [ ] **Step 4:** `tests/e2e/curtain_flow.js`를 쓴다(① ② ⑤ ⑥ 자동화). Playwright가 설치돼 있으면 돌리고, 없으면 "미실행"이라고 적는다(설치·다운로드는 사용자 허락 없이 하지 않음).
- [ ] **Step 5: 커밋** — `test: 커튼 편집기 검수 기록과 e2e 스크립트`

### Task 11: 전달 ZIP·문서·초안 PR

**Files:**
- Create: `tools/furniture/curtain_ref/package.py`, `tools/furniture/curtain_ref/README.md`, `apps/web/models/curtains/double_wave.png`(썸네일)
- Modify: `docs/STATUS.md`(한 줄), `docs/curtain-double-2026-12-09.md`

**Interfaces:** `package.py --out OUT --dest C:/Users/aicam/Documents/HouseTwinCurtainRef/zip --date 20261209`
- 웹 ZIP `HouseTwin_Curtain_DoubleWave_web_20261209.zip`:
  - `double_wave.glb`, `double_wave.png`
  - `colors.json`(사양 colors)
  - `mount-spec.json`(장착 기준: 레일 z, 높이 규칙, 확장 규칙, 노드 매핑, 모양 키 순서)
  - `catalog-entry.json`(= 사양 파일)
  - `README.md`(적용 방법: 파일 위치, API, 웹 연결 항목, 아직 없는 것)
  - `QA.md`(qa-glb, Fusion 결과, 점수, 편집기 ①~⑥ 결과)
- 원본 ZIP `…_source_20261209.zip`:
  - `double_wave.blend`
  - `fusion/*.f3d, *.step, result.json`(또는 STATUS.txt)
  - `textures/*`
  - `REBUILD.md`(make_textures → bl_build → bl_verify → bl_render 순서와 명령)
- 두 ZIP 모두 사진·비교 시트를 넣지 않는다. `package.py`는 이름에 `refs`·`sheet`가 들어간 파일이 있으면 멈춘다.
- [ ] **Step 1:** `package.py` 작성. 위 규칙을 지키는지 `tests/unit/test_curtain_package.py`로 확인한다(빈 out 폴더에 가짜 파일, `sheet.png`가 있으면 SystemExit) → 실패 → 구현 → 통과.
- [ ] **Step 2:** 실행해 두 ZIP을 만들고 목록과 크기를 기록 문서에 적는다.
- [ ] **Step 3:** README·STATUS 갱신. `graphify update .` 실행.
- [ ] **Step 4:** `git merge origin/jaegon`(최신 합치기, 충돌 시 sw.js VERSION은 큰 값 + 1). `uv run pytest --all` 결과를 기록한다.
- [ ] **Step 5:** 커밋, `git push -u origin taeboshim-curtain`, `gh pr create --draft --base jaegon`. 본문에 다음을 적는다.
  - 설계·계획 링크
  - 검수 결과
  - 못 한 것
  - "운영 배포 안 함, 머지 전 확인 필요"
  - AI 서명 없음
