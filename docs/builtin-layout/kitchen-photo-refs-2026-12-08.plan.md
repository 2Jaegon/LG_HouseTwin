# 주방 사진 레퍼런스 구현 계획

> 실행: superpowers:executing-plans (Native, 이 세션에서 직접). 단계는 `- [ ]` 체크박스로 표시한다.

**목표:** 주방 사진 12장(10곳)을 기존 파라메트릭 주방 시스템 위에 모듈·부위별 마감 팔레트·배치 프리셋으로 옮기고, 실제 편집기에서 검수하고, 웹·원본 ZIP으로 넘긴다.

**구조:** 장은 지금처럼 `decor:cab_<kind>` 파라메트릭 장이다. 새 형상은 홈 손잡이 하나뿐이다. 웹 `cabinet.js`와 worker `cabinet_parts.py`에 같이 넣는다. 마감은 `cabinet_finishes.json`에 항목과 무늬 종류를 더한다. 팔레트는 새 파일 `kitchen_palettes.json`에 두고 서비스 하나로 입힌다. 배치 프리셋은 `data/references/ref_k*.json`이다. 모듈 GLB는 같은 부재 좌표를 Blender로 내보낸다. 치수 기준과 겹침은 Fusion 애드인(`tools/fusion`)으로 확인한다.

**기술:** Python 3.11 · pydantic · FastAPI · 빌드 없는 ES 모듈 웹(three 0.160) · node:test · Playwright · Blender 5.3 백그라운드 · Fusion 2706 애드인 · numpy 절차 텍스처

**스펙:** `docs/builtin-layout/kitchen-photo-refs-2026-12-08.design.md` (요청서 원문 요약은 같은 문서 1~3장)

## 설계 문서와 달라진 점 (코드를 읽고 정함, 설계 문서 6·7장도 같이 고친다)

- 석재 측판(워터폴)은 새 부재가 아니다. 섬 빌더에 이미 있다 (`kitchen_island._build_shaped`, `island_shape: "waterfall"` → `worktop_extension_parts` `waterfall_±1`, 두께 30, 상판 마감). 레퍼런스가 `end_panel: "waterfall"`이면 이 모양을 고르게만 한다.
- 우드 띠(서랍 줄 사이)는 홈 손잡이를 우드로 칠한 것이다. 사진에서 홈 색만 다르다: K1 오크, K2 검정, K8 금속, K9 골드. 새 형상은 홈 손잡이 하나로 줄인다. 홈 색은 손잡이 마감 id(`groove_*`)가 정한다.
- `accent`(새 부위)는 걸레받이에만 쓴다. 장 걸레받이(`kick` 역할)와 설계안 연속 걸레받이 둘 다. 값은 panel 그룹에서 고른다 (새 그룹을 만들지 않는다).
- `island_storage` 한 덩어리 장은 쓰지 않는다. 엔진의 섬은 실제 장 여러 개(`asm.island.placement_ids`)라 worker로 옮길 필요가 없다.
- Fusion은 사용자가 켰다. 애드인이 job 폴더의 상자 JSON만 받아 바디·겹침·치수·f3d·STEP을 만든다 (코드 실행 없음).

## 전체 제약 (모든 작업에 적용)

- 기존 카탈로그 전체를 덮어쓰거나 다른 팀원의 모델을 건드리지 않는다. 기존 마감 id·프리셋 값은 바꾸지 않는다. 더하기만 한다.
- 운영 배포 금지. PR은 초안(`--draft --base jaegon`)까지만, 머지하지 않는다.
- 사진은 저장소·ZIP에 넣지 않는다. 사진 매핑표에는 파일 이름과 SHA-256만 둔다. 썸네일과 무늬는 우리가 만든 렌더와 절차 텍스처다.
- 조명·그림자를 텍스처에 굽지 않는다. 사진 HEX는 미리보기 근삿값이다 (`tone_basis: "photo_approx"`).
- 색을 바꿔도 `outer_mm`·위치·부재·판정이 바뀌면 안 된다.
- 폭을 바꾸면 문 분할만 바뀐다. 판 두께 18·홈 30·걸레받이 높이는 그대로다.
- 사용자가 승인하지 않은 가구를 자동으로 넣지 않는다. 빠진 필수 모듈은 이유와 함께 보고만 한다.
- 커밋·문서·PR에 AI 이름·자동 서명을 넣지 않는다 (`PROJECT_GUIDE.md` 9장). 짧은 한국어 평서문.
- 웹 JS·CSS를 바꾸면 `apps/web/sw.js` `VERSION`을 올린다. 코드를 바꾸면 `GRAPHIFY_BACKEND=none graphify update .`.
- 테스트 먼저(RED → GREEN). 판정·점수는 코드가 계산한다.

## 리뷰 초점 (테스트가 없으면 사람이 먼저 걸릴 것)

1. 저장된 예전 장(`finish`에 `accent` 없음, 손잡이 steel/push)이 그대로 보인다 → 작업 1·3에 회귀 테스트.
2. 홈 손잡이 장의 폭을 600 → 900으로 바꿔도 홈 높이·깊이가 그대로이고 문짝과 겹치지 않는다 → 작업 3 테스트 + Fusion 겹침 0.
3. 팔레트를 섬이 없는 설계안에 입히면 섬 그룹만 건너뛰고 나머지는 입힌다 (실패하지 않는다) → 작업 5 테스트.
4. 레퍼런스가 가리키는 팔레트 id가 없으면 서버가 시작할 때가 아니라 검증에서 이유와 함께 거부된다 → 작업 6 테스트.
5. 좁은 집(`tiny`)에 섬 레퍼런스를 적용하면 섬을 억지로 만들지 않고 "뺀 것"에 이유가 나온다 → 작업 6 통합 테스트, 작업 10 e2e.

---

### 작업 1: 마감 항목·무늬 종류·accent 부위 (데이터 + Python)

**파일**
- 수정: `data/finishes/cabinet_finishes.json` (항목 추가만)
- 수정: `services/recommender/recommender/cabinet.py` (`FINISH_PARTS`에 `"accent": "panel"`, `DEFAULT_FINISH`에는 넣지 않음)
- 수정: `services/blender-worker/worker/glb.py` (`_cabinet_material`, `assembly_finish_boxes`)
- 테스트: `tests/unit/test_kitchen_ref_finishes.py` (새 파일)

**인터페이스**
- 만든다: 마감 id (뒤 작업이 이 이름을 쓴다)
  - panel: `plaster_lightgreige`(plaster), `plaster_greige`(plaster), `smoked_oak`(wood), `wenge_dark`(wood, `"grain": "h"`), `charcoal_oak`(wood), `marble_white_panel`(stone_veined), `cream_matte`(matte), `oak_medium`(wood)
  - top: `marble_white`(stone_veined), `marble_darkvein`(stone_veined), `travertine_beige`(travertine), `stone_lightgreige`(stone), `steel_brushed`(metal)
  - handle: `groove_alu`(metal), `groove_black`(matte), `groove_brass`(metal), `groove_bronze`(metal), `groove_oak`(wood)
  - 새 항목마다 `tone_basis: "photo_approx"`, `photo_ids: [int]`. HEX는 사진 안 밝은 평면 크롭의 중앙값을 같은 사진의 흰 장과 상대 밝기로 맞춘 근삿값 (`scratchpad/kitchen_extract.py`로 뽑고 크롭 좌표는 작업 8 매핑표에 적는다).
- 만든다: `worker.glb.finish_role(cab: dict, role: str) -> tuple[str, str | None]` = (팔레트 그룹, 마감 id). `_cabinet_material`이 이것을 쓴다. 규칙: `kick` → `("panel", accent or body)`, 그 밖은 지금 규칙 그대로.

- [ ] **1단계: 실패하는 테스트**
```python
NEW = {"panel": {"plaster_lightgreige","plaster_greige","smoked_oak","wenge_dark","charcoal_oak","marble_white_panel","cream_matte","oak_medium"},
       "top": {"marble_white","marble_darkvein","travertine_beige","stone_lightgreige","steel_brushed"},
       "handle": {"groove_alu","groove_black","groove_brass","groove_bronze","groove_oak"}}

def test_new_finishes_are_photo_approximations_with_photo_ids():
    pal = palette()
    for group, ids in NEW.items():
        got = {f["id"]: f for f in pal[group] if f["id"] in ids}
        assert set(got) == ids
        for f in got.values():
            assert f["tone_basis"] == "photo_approx" and f["photo_ids"] and set(f["photo_ids"]) <= set(range(1, 13))
            assert re.fullmatch(r"#[0-9A-F]{6}", f["hex"])

def test_existing_finish_entries_are_untouched():  # jaegon 4e88967a의 항목과 같음
    old = json.loads(subprocess.run(["git","show","4e88967a:data/finishes/cabinet_finishes.json"],capture_output=True,check=True,cwd=ROOT).stdout)
    for g in ("panel","top","handle","glass"):
        cur = {f["id"]: f for f in palette()[g]}
        assert all(cur[f["id"]] == f for f in old[g])

def test_new_texture_kinds():
    kinds = {f["kind"] for g in ("panel","top") for f in palette()[g]}
    assert {"stone_veined","travertine","plaster"} <= kinds
    assert next(f for f in palette()["panel"] if f["id"]=="wenge_dark")["grain"] == "h"

def test_accent_is_optional_and_only_from_panel():
    assert "accent" not in normalize({"kind":"base"})["finish"]
    assert normalize({"kind":"base","finish":{"accent":"oak_medium"}})["finish"]["accent"] == "oak_medium"
    with pytest.raises(ValueError): normalize({"kind":"base","finish":{"accent":"stone_white"}})

def test_kick_uses_accent_and_falls_back_to_body():
    cab = normalize({"kind":"base","finish":{"body":"warmwhite_matte","accent":"oak_medium"}})
    assert finish_role(cab,"kick") == ("panel","oak_medium")
    assert finish_role(normalize({"kind":"base","finish":{"body":"warmwhite_matte"}}),"kick") == ("panel","warmwhite_matte")
    assert finish_role(cab,"front") == ("panel", cab["finish"]["front"])

def test_assembly_plinth_takes_accent():  # 설계안 연속 걸레받이 = 아래 장의 accent
    # state: 하부장 1개 + run.finishes.plinths 1개 (test_worker_cabinet_parts.py의 placement() 형식)
    assert plinth_box["color"] == hex_of("oak_medium")
```
- [ ] **2단계:** `uv run pytest tests/unit/test_kitchen_ref_finishes.py -n0` → 새 id 없음·`finish_role` 없음으로 실패
- [ ] **3단계:** JSON 항목 추가, `FINISH_PARTS["accent"]="panel"`, `finish_role` 분리, `assembly_finish_boxes`의 plinth cfg finish를 `{**f, "body": f.get("accent") or f.get("body")}`로. 새 kind 거칠기: stone_veined .30, travertine .55, plaster .90 (기본 무광값)
- [ ] **4단계:** 같은 명령 → 통과. `uv run pytest tests/unit/test_cabinet.py tests/unit/test_worker_cabinet_parts.py -n0` 기존 통과 확인
- [ ] **5단계:** 커밋 `feat: 주방 사진용 마감 18종·무늬 종류·걸레받이 포인트 마감`

### 작업 2: 웹 재질 (새 무늬·accent·연속 걸레받이)

**파일**
- 새로: `apps/web/js/cabinetfinish.js` (THREE 없음, node 테스트용 순수 함수)
- 수정: `apps/web/js/cabinet3d.js` (`finishMat`·`matFor`이 위 함수를 쓰고, 캔버스 무늬 `veinTex`·`travTex`·`plasterTex`, 가로 결 `woodTex({h:true})`)
- 수정: `apps/web/js/viewer.js` 1684행 근처 걸레받이 `finish: { body: it.finish.accent || it.finish.body }`
- 수정: `apps/web/sw.js` `VERSION` +1
- 테스트: `tests/web/cabinet-finish.test.mjs`, `tests/unit/test_cabinet_finish_roles.py`

**인터페이스**
- 만든다: `finishRole(cab, role) -> {group, id}` (worker `finish_role`과 같은 규칙), `matSpec(f) -> {type: "standard"|"physical", roughness, metalness, clearcoat, map: null|"wood"|"wood_h"|"stone"|"vein"|"travertine"|"plaster"|"rib", transparent}`

- [ ] **1단계: 실패하는 테스트**
```js
test("새 무늬 종류는 자기 텍스처를 쓴다", () => {
  assert.equal(matSpec({kind:"stone_veined"}).map, "vein");
  assert.equal(matSpec({kind:"travertine"}).map, "travertine");
  assert.equal(matSpec({kind:"plaster"}).map, "plaster");
  assert.equal(matSpec({kind:"wood", grain:"h"}).map, "wood_h");
  assert.equal(matSpec({kind:"wood"}).map, "wood");
  assert.equal(matSpec({kind:"matte"}).map, null);
});
test("걸레받이는 accent, 없으면 몸통", () => {
  assert.deepEqual(finishRole({finish:{body:"warmwhite_matte",accent:"oak_medium"}}, "kick"), {group:"panel", id:"oak_medium"});
  assert.deepEqual(finishRole({finish:{body:"warmwhite_matte"}}, "kick"), {group:"panel", id:"warmwhite_matte"});
  assert.deepEqual(finishRole({finish:{handle:"push"}}, "handle"), {group:"handle", id:"steel"});
});
```
```python
@pytest.mark.parametrize("role", ["front","body","top","handle","frame","glass","kick","gap","bowl"])
def test_web_and_worker_pick_the_same_finish(role):  # node로 cabinetfinish.js를 돌려 비교
    for cab in CABS:  # accent 있음/없음, push/groove_oak, glass bronze
        assert tuple(web(cab, role).values()) == finish_role(cab, role)
```
- [ ] **2단계:** `node --test tests/web/cabinet-finish.test.mjs`, `uv run pytest tests/unit/test_cabinet_finish_roles.py -n0` → 실패
- [ ] **3단계:** 구현. 캔버스 무늬는 `stoneTex` 방식(시드 고정 `rng`), 무늬 크기는 `scaleUv` 0.6 m 그대로. 사진 픽셀 없음
- [ ] **4단계:** 두 명령 통과 + `node --test tests/web/*.test.mjs` 전부 통과
- [ ] **5단계:** 커밋 `feat: 대리석 결·트래버틴·미장·가로 결 무늬를 웹 장 재질에 추가`

### 작업 3: 홈 손잡이 (공유 부재 JS + Python) + Fusion 확인

**파일**
- 수정: `apps/web/js/cabinet.js` (`grip`·`fronts`, 코너 꺾인 문 손잡이)
- 수정: `services/blender-worker/worker/cabinet_parts.py` (`_grip`·`_fronts`, 같은 규칙)
- 수정: `services/recommender/recommender/cabinet.py` (`envelope_mm`: 홈은 push처럼 앞으로 안 나옴)
- 수정: `tools/fusion/cab_jobs.py` (`--set finish.*` 받기)
- 테스트: `tests/unit/test_cabinet_groove.py` (새 파일), `tests/unit/test_worker_cabinet_parts.py` `CASES`에 5개 추가

**인터페이스**
- 규칙: `finish.handle`이 `groove_`로 시작하면 손잡이 막대 대신 홈 프로파일.
  - 상수 `GROOVE = 30`(홈 높이·폭), `GROOVE_RECESS = 15`(문 앞면에서 들어간 깊이). 둘 다 기획 추정, 주석으로 표시.
  - 가로 손잡이 자리 → 그 앞판의 가까운 가로 모서리(손잡이 y가 앞판 가운데보다 위면 위 모서리)를 `GROOVE`만큼 줄이고, 비운 자리에 `{name: "<앞판>_groove", role: "handle", box: [x0, e-30, zA, x1, e, zf-15]}`(위 모서리 e). 아래 모서리면 대칭.
  - 세로 손잡이 자리 → 가까운 세로 모서리를 같은 방식으로.
  - `dir = -1`(섬 뒤쪽 앞판)은 z를 뒤집는다.
  - 코너 꺾인 문(`door_leg: "b"`)은 홈이면 손잡이 부재를 만들지 않는다 (push와 같음).
- 테스트 케이스 이름(`CASES` 추가): `groove-drawer3`(base_drawer3 + groove_alu), `groove-door-900`(base_door w900 + groove_brass), `groove-tall`(tall_pantry + groove_bronze), `groove-sink`(sink_800 + groove_oak), `groove-wall`(wall_door + groove_black)

- [ ] **1단계: 실패하는 테스트**
```python
def test_groove_size_is_fixed_when_width_changes():
    for w in (600, 900):
        parts = cabinet_layout(normalize({**preset_cfg("base_drawer3"), "outer_mm": {"w": w, "h": 910, "d": 600}, "finish": {"handle": "groove_alu"}}))["parts"]
        g = [p for p in parts if p["name"].endswith("_groove")]
        assert len(g) == 3
        assert all(round(p["box"][4]-p["box"][1], 1) == 30 and round(p["box"][5]-p["box"][2], 1) == 3 for p in g)

@pytest.mark.parametrize("preset,handle", [("base_door","groove_brass"),("base_drawer3","groove_alu"),("tall_pantry","groove_bronze"),
                                            ("wall_door","groove_black"),("sink_800","groove_oak"),("bay_cooktop","groove_alu")])
def test_groove_parts_never_overlap_and_stay_inside(preset, handle):
    cab = normalize({**preset_cfg(preset), "finish": {"handle": handle}})
    parts = cabinet_layout(cab)["parts"]
    assert overlaps(parts) == []          # 두 상자 겹친 부피 > 0.001 mm³인 쌍 목록
    assert inside(parts, cab["outer_mm"])  # 손잡이 막대가 없으니 외경 안

def test_groove_cabinet_does_not_stick_out_like_a_bar():
    assert envelope_mm(normalize({"kind":"base","finish":{"handle":"groove_alu"}}))["d"] == envelope_mm(normalize({"kind":"base","finish":{"handle":"push"}}))["d"]

def test_bar_handles_unchanged():  # 예전 장
    assert not any(p["name"].endswith("_groove") for p in cabinet_layout(normalize({"kind":"base"}))["parts"])
```
- [ ] **2단계:** `uv run pytest tests/unit/test_cabinet_groove.py tests/unit/test_worker_cabinet_parts.py -n0` → 실패 (부재 없음)
- [ ] **3단계:** JS·Python 같이 구현. `_bx` 반올림 규칙 그대로
- [ ] **4단계:** 같은 명령 → 통과 (JS 오라클과 Python 수치 일치 포함). `node --test tests/web/cabinet.test.mjs tests/web/kitchen-v2-cabinets.test.mjs` 통과
- [ ] **5단계: Fusion 치수 기준.** 애드인 실행 확인 `~/Documents/HouseTwinFusionJobs/addin_status.json`의 `"running": true`. 그다음 아래를 돌린다:
```
uv run python tools/fusion/cab_jobs.py --preset base_drawer3 --set finish.handle='"groove_alu"' --id k1_drawer3_600
uv run python tools/fusion/cab_jobs.py --preset base_drawer3 --set finish.handle='"groove_alu"' --w 900 --id k1_drawer3_900
(base_door·tall_pantry·sink_800·bay_cooktop도 같은 방식, 기본 폭과 900)
```
  기대: 각 실행 끝줄 `issues: 0` (치수 차이 0.01 mm 이하, 겹침 1 mm³ 이하), 종료 코드 0. 결과 `out/<id>.f3d·.step·.png·.result.json`은 원본 ZIP용으로 둔다 (커밋하지 않음).
  애드인이 꺼져 있으면 이 단계만 "Fusion 미확인"으로 남기고 다음 작업으로 간다. 켜지면 돌아와 돌린다.
- [ ] **6단계:** 커밋 `feat: 홈 손잡이(가로·세로) 공유 부재와 Fusion 치수 확인 도구` (`tools/fusion/` 포함)
- [ ] **7단계:** 브랜치 push, 초안 PR `gh pr create --draft --base jaegon` (본문에 AI 서명 없음, 사진 미포함 명시)

### 작업 4: 팔레트 데이터·검증 (K1)

**파일**
- 새로: `data/finishes/kitchen_palettes.json` (`{"_note": ..., "palettes": [...]}`)
- 새로: `services/recommender/recommender/kitchen_palette.py`
- 테스트: `tests/unit/test_kitchen_palette.py`

**인터페이스**
- 만든다:
  - `GROUP_KINDS: dict[str, frozenset[str]]` = upper {wall, glass_wall, hood_cab}, lower {base, sink, cooktop_base, dishwasher, corner, drawer}, tall {tall, glass_tall, fridge, oven_tall, pantry}
  - `GROUPS = ("upper","lower","tall","island","counter","island_counter")`
  - `palettes() -> list[dict]` (검증 통과한 것만, 캐시), `get(palette_id: str) -> dict` (없으면 `ValueError("없는 마감 조합: …")`), `validate(p: dict) -> dict` (틀리면 `ValueError`)
- 검증 규칙
  - `palette_id` `^pal_k\d{2}_[a-z0-9_]+$`, `photo_ids` 1~12 정수
  - `groups` 키는 `GROUPS` 안. upper·lower·tall·island 값은 `front`·`body`·`handle`·`accent` 중 일부. counter·island_counter는 `top`만
  - 각 id는 해당 팔레트 그룹에 있다 (`front`·`body`·`accent` → panel, `top` → top, `handle` → handle)
  - `observed[].status` ∈ {photo, estimate, unknown}, `principles[].status == "interpretation"`
  - `observed`는 요청서의 9부위를 전부 적는다: `PARTS = ("lower","upper","tall","island","counter","backsplash","glass","handle","floor")`. 사진에 안 보이면 `status: "unknown"`
  - `observed[]` 항목: `{part, hex|null, value(명도 0~100)|null, kind, gloss: matte|satin|gloss|unknown, grain: {dir: v|h|diagonal|none, scale_mm}|null, roughness: 0~1|null, transparency: 0~1|null, status, note?}`
  - `glass` 그룹(선택): `{glass: <glass id>}` → glass_wall·glass_tall 장의 `cab.glass`. 백스플래시·바닥은 장 마감이 아니라 `observed`에만 적는다 (바닥·벽은 실제 제품 카탈로그 `finishes.json`이라 사진 HEX로 고르지 않는다)
- K1: `pal_k01_marble_oak`
  - upper·lower `{front, body: warmwhite_matte, handle: push}`
  - tall `{…warmwhite_matte, handle: groove_alu}`
  - island `{front, body: marble_white_panel, accent: oak_medium, handle: groove_oak}`
  - counter `{top: stone_white}`, island_counter `{top: steel_brushed}` (observed status unknown: 석재/스테인리스 판별 불가)

- [ ] **1단계: 실패하는 테스트**
```python
def test_all_palettes_validate_and_ids_are_unique(): ...
def test_unknown_finish_is_refused():
    with pytest.raises(ValueError, match="marble_nope"): validate({**K1, "groups": {"island": {"front": "marble_nope"}}})
def test_counter_group_takes_only_top():
    with pytest.raises(ValueError): validate({**K1, "groups": {"counter": {"front": "warmwhite_matte"}}})
def test_observed_status_and_principles_are_marked():
    with pytest.raises(ValueError): validate({**K1, "observed": [{"part": "x", "status": "guess"}]})
    with pytest.raises(ValueError): validate({**K1, "principles": [{"text": "x", "status": "fact"}]})
def test_observed_covers_all_nine_parts():
    for p in palettes(): assert {o["part"] for o in p["observed"]} == set(PARTS)
    with pytest.raises(ValueError): validate({**K1, "observed": [o for o in K1["observed"] if o["part"] != "floor"]})
def test_k1_matches_photo_observation():
    p = get("pal_k01_marble_oak")
    assert p["groups"]["island"]["front"] == "marble_white_panel" and p["groups"]["island"]["handle"] == "groove_oak"
    assert next(o for o in p["observed"] if o["part"] == "island_counter")["status"] == "unknown"
```
- [ ] **2단계:** `uv run pytest tests/unit/test_kitchen_palette.py -n0` → 모듈 없음으로 실패
- [ ] **3단계:** 구현 (`cabinet.palette()`로 id 확인)
- [ ] **4단계:** 통과
- [ ] **5단계:** 커밋 `feat: 주방 마감 조합(팔레트) 데이터와 검증, K1 대리석·오크 조합`

### 작업 5: 팔레트 적용 서비스·API

**파일**
- 수정: `services/core/core/service_asm_edit.py` (`assembly_palette`, `_asm_apply_palette`)
- 수정: `services/api/api/main.py` (`GET /api/kitchen-palettes`, `POST /api/projects/{pid}/assembly/palette`, 입력 모델 `AsmPaletteIn {palette_id: str}` extra forbid. 쓰기 확인은 `assembly/finish`와 같은 방식)
- 테스트: `tests/integration/test_kitchen_palette_apply.py`

**인터페이스**
- 쓴다: `kitchen_palette.get`, `GROUP_KINDS`, 기존 `_asm_set_finish(p, finish, placement_ids)`
- 만든다:
  - `_asm_apply_palette(p: dict, palette: dict) -> dict[str, int]` (그룹별 바꾼 장 수)
    - island = `asm.island.placement_ids`
    - upper/lower/tall = 설계안 줄(run) 장 중 kind가 그룹에 속하고 섬이 아닌 것
    - counter → lower 그룹 장에 `top`, island_counter → 섬 장에 `top`
    - 그룹에 장이 없으면 0으로 건너뛴다
    - `asm["palette_id"]` 기록
  - `assembly_palette(pid, palette_id) -> dict`: `_asm_commit(..., [f"마감 조합 '{label}'을 입혔어요"])` 결과 + `palette_counts`

- [ ] **1단계: 실패하는 테스트** (집: `test_spaces_builtin.SPACES["wide"]`, 섬이 나오는 기존 레퍼런스로 설계안 적용)
```python
def snapshot(project):
    return sorted((x["placement_id"], x["center_xz"], x["yaw_rad"], x["size_m"], x["cab"]["outer_mm"], x["cab"]["parts"],
                   x.get("verdict"), x.get("cab_check")) for x in project["scene_state"]["placements"] if x.get("cab"))

def test_palette_changes_only_finishes(env):
    before = c.get(f"/api/projects/{pid}").json()
    r = c.post(f"/api/projects/{pid}/assembly/palette", json={"palette_id": "pal_k01_marble_oak"}).json()
    after = c.get(f"/api/projects/{pid}").json()
    assert snapshot(after) == snapshot(before)
    island = set(after["scene_state"]["kitchen_assembly"]["island"]["placement_ids"])
    assert all(x["cab"]["finish"]["front"] == "marble_white_panel" for x in placements(after) if x["placement_id"] in island)
    assert after["scene_state"]["kitchen_assembly"]["palette_id"] == "pal_k01_marble_oak"

def test_palette_without_island_skips_island_group(env): ...   # SPACES["narrow"] 일자 설계안, r["palette_counts"]["island"] == 0, ok
def test_unknown_palette_and_no_assembly_are_refused(env): ...   # 400대, 메시지에 "없는 마감 조합" / "빌트인 설계안이 없어요"
def test_palette_list_api(env): ...                              # GET 목록에 K1, groups·observed·principles 포함
def test_undo_restores_previous_finishes(env): ...               # /assembly/undo 후 finish가 적용 전과 같음
```
- [ ] **2단계:** `uv run pytest tests/integration/test_kitchen_palette_apply.py -n0` → 404·속성 없음으로 실패
- [ ] **3단계:** 구현
- [ ] **4단계:** 통과. `uv run pytest -k "asm or assembly"` 기존 통과
- [ ] **5단계:** 커밋 `feat: 설계안에 마감 조합을 한 번에 입히는 API (배치·판정은 그대로)`

### 작업 6: 레퍼런스 스키마 확장·K1 레퍼런스·팔레트 연결·프리셋 리포트

**파일**
- 수정: `services/recommender/recommender/style_ref.py` (모델·`describe`)
- 수정: `services/core/core/service_reference.py` (`references()` 정렬·필드, preview/apply 응답에 `preset`)
- 수정: `services/core/core/service_layouts.py` 레퍼런스 마감 블록(305~345행) 뒤에 팔레트 적용
- 수정: `_reference_selected`의 계획 옵션: `end_panel == "waterfall"`이고 호출자가 `island_shape`를 안 줬으면 `island_shape="waterfall"`
- 새로: `data/references/ref_k01_marble_island.json`
- 수정: `tests/integration/test_reference_apply.py` 30행 (`== 9` → `== len(style_ref.builtin())`)
- 테스트: `tests/unit/test_style_ref_kitchen.py`, `tests/integration/test_kitchen_ref_apply.py`

**인터페이스**
- 새 선택 필드 (전부 기본값, 기존 9개 그대로 통과)
  - `ReferenceAnalysis.paletteId: str | None = None` (있으면 `kitchen_palette.get` 통과해야 함)
  - `ReferenceAnalysis.featured: int | None = None` (작을수록 앞)
  - `ReferenceAnalysis.presetRules: PresetRules | None = None`
  - `MaterialPreferences.island: str | None`, `island_kind` (기존 kind Literal과 같은 값 + unknown)
  - `DetailPreferences.end_panel: Literal["waterfall","panel","unknown"] = "unknown"`, `accent_band: bool | None = None`
  - `CabinetRules.handle`에 `"groove"` 추가
- `PresetRules`(extra forbid)
  - `wallSequences: list[{wall: str, photo_ids: list[int], visible: str, modules: list[str]}]`
  - `relations: list[{text: str, kind: Literal["observed","recommended","required"]}]`
  - `requiredModules: list[str]`, `optionalModules: list[str]`, `checks: list[str]`
  - 모듈 이름은 `cabinet_presets.json` id 또는 `appliance:<category>`
- `style_ref.preset_report(ref, placements: list[dict]) -> dict`
  - 반환: `{"observed": [...], "recommended": [...], "required": [...], "missing_required": [{"module", "reason"}], "optional_not_added": [...], "checks": [...]}`
  - 빠짐 판정: `cab.preset` 또는 제품 category로 셈. 이유 문구: `"이 집 설계안에 자리가 없어 넣지 않았어요 (자동으로 추가하지 않음)"`
- `describe()` 라벨: groove → "홈 손잡이", waterfall → "석재 측판". 반환에 `paletteId`, `featured`
- `references()`는 `(featured is None, featured or 0, id)` 순서

- [ ] **1단계: 실패하는 테스트**
```python
def test_old_references_still_validate_with_defaults():
    for r in style_ref.builtin():
        if not r.referenceId.startswith("ref_k"):
            assert r.paletteId is None and r.presetRules is None and r.detailPreferences.end_panel == "unknown"

@pytest.mark.parametrize("bad", [{"paletteId": "pal_k99_nope"}, {"detailPreferences": {"end_panel": "x"}},
                                 {"presetRules": {"relations": [{"text": "a", "kind": "guess"}]}},
                                 {"presetRules": {"requiredModules": ["made_up_preset"]}}])
def test_new_fields_refuse_bad_values(bad):
    with pytest.raises(ValueError): style_ref.validate({"referenceId": "x", "title": "t", **bad})

def test_k1_reference_is_featured_and_points_to_its_palette():
    r = next(x for x in style_ref.builtin() if x.referenceId == "ref_k01_marble_island")
    assert r.paletteId == "pal_k01_marble_oak" and r.featured == 1
    assert r.cabinetRules.handle == "groove" and r.detailPreferences.end_panel == "panel"   # K1 아일랜드 끝은 대리석 도어 판 (워터폴 아님)
    assert {"dimensions","appliance_models","utilities","ceiling_height"} <= set(r.unknownFields)

def test_preset_report_lists_missing_required_without_adding(): ...
```
```python
# 통합 (SPACES mid·wide·tiny)
def test_k1_on_two_widths_changes_only_storage_and_fillers(env): ...
    # mid·wide preview 둘 다 ok. 가전 장(preset bay_*) 폭 집합이 같고, 가변 수납장 폭 또는 틈막이판 폭이 다르다
def test_k1_apply_uses_palette_and_island_finish(env): ...
    # 섬이 나오면 섬 장 front == marble_white_panel, report.palette_id == "pal_k01_marble_oak"
def test_k1_wall_scope_changes_only_that_wall(env): ...
    # scope="wall", wall_id=첫 벽 → 다른 벽 placement 그대로
def test_k1_in_tiny_home_does_not_force_island(env): ...
    # tiny: 섬 placement 없음, 리포트 "뺀 것"에 섬과 이유, preset.missing_required에 이유 문구
def test_waterfall_reference_turns_on_existing_waterfall_shape(env): ...
    # end_panel="waterfall"인 분석(analysis 직접 전달)을 wide에 → 섬 끝 장 worktop_extension_parts 이름이 waterfall_로 시작
```
- [ ] **2단계:** `uv run pytest tests/unit/test_style_ref_kitchen.py tests/integration/test_kitchen_ref_apply.py -n0` → 실패
- [ ] **3단계:** 구현 + K1 JSON (설계 문서 5장 K1 행: 보이는 범위, 벽별 순서, observed/recommended/required 관계, 확인 필요)
- [ ] **4단계:** 통과. `uv run pytest tests/unit/test_style_ref.py tests/unit/test_photo_reference_contract.py tests/unit/test_kitchen_composition.py tests/integration/test_reference_apply.py tests/integration/test_kitchen_reference_scope.py -n0` 기존 통과
- [ ] **5단계:** 커밋 `feat: 주방 레퍼런스에 팔레트·프리셋 규칙·홈 손잡이·석재 측판 필드와 K1 레퍼런스`

### 작업 7: K1 모듈 GLB·텍스처·검수 도구

**파일** (`tools/furniture/kitchen_ref/`, 거실 도구와 독립. `living_ref`는 아직 jaegon에 없어 가져오지 않고 필요한 것만 새로 쓴다)
- `modules.py` (Blender 없음)
  - `MODULES: list[dict]`: `module_id`(`km_<preset>[_<변형>]`), `preset`, `cab`(덮어쓸 finish·parts), `mount` ∈ {floor, wall, counter}, `anchor` ∈ {floor_center, wall_bottom_back}, `photo_ids`, `status` ∈ {reuse, modify, new, housetwin_supplement}, `evidence`, `dims_basis` {w,h,d: preset|official|photo_proportion|planning_estimate}
  - `module_record(m) -> dict`: `normalize` + `cabinet_layout` → `{module_id, outer_mm, parts, part_material: {part_name: finish_id}, cavity_mm, editable: {w: [min,max], parts: [...]}, mount, anchor, ...}`
- `make_textures.py`: numpy 절차 텍스처 1024px (대리석 결·짙은 결·트래버틴·미장·오크 세로/가로·스모크 오크·웬지·차콜 오크). 0.6 m 반복. 사진 픽셀 없음
- `bl_modules.py` (Blender -b)
  - 모듈 JSON → 부재마다 메시 `<role>__<name>`, 재질 이름 = 마감 id
  - 좌표 HouseTwin (x, y, z) → Blender (x, −z, y), glTF로 나가면 m·Y-up·정면 +Z
  - 박스 UV 0.6 m. 원점 = 바닥 외곽 중심 (벽부착은 장 밑면 중심)
  - GLB `extras`에 `module_record`. 카메라·조명·배경 없음. `.blend`도 저장
- `bl_verify.py` (Blender -b): GLB를 다시 열어 검사, `qa-glb.json`
  - 외경 ±1 mm (손잡이 막대만 앞으로 `HANDLE_OUT`)
  - 바닥 0 (벽부착은 밑면 0)
  - 정면 +Z: front 역할 메시가 가장 앞
  - 메시 이름 역할 접두가 {front, body, top, handle, glass, kick, gap, bowl, faucet, frame, light}
  - 재질 이름이 팔레트 id
  - 무늬 종류는 텍스처 포함
  - 조명·카메라 없음
- `bl_render.py`: 중립 스튜디오(Khronos PBR Neutral, 노출 −0.7, 회색 HDRI)로 썸네일 512·정면·사선·사진 각도 렌더
- `README.md`: 순서와 약속
- 테스트: `tests/unit/test_kitchen_ref_modules.py` (Blender 없이)

- [ ] **1단계: 실패하는 테스트**
```python
def test_every_module_uses_an_existing_preset_and_valid_enums(): ...
def test_module_parts_stay_inside_outer_except_bar_handles(): ...
def test_part_material_points_to_palette_ids(): ...
def test_k1_modules_cover_photo_1_and_2():
    ids = {m["module_id"] for m in MODULES if {1, 2} & set(m["photo_ids"])}
    assert {"km_tall_pantry_groove", "km_base_drawer3_island_groove_oak", "km_sink_800_island", "km_bay_cooktop_island", "km_wall_door"} <= ids
def test_new_status_only_for_groove_modules(): ...   # status "new"는 handle이 groove_인 모듈만
```
- [ ] **2단계:** `uv run pytest tests/unit/test_kitchen_ref_modules.py -n0` → 실패
- [ ] **3단계:** `modules.py` 구현 → 통과. 그다음 Blender 스크립트
- [ ] **4단계: 실행 확인** (출력 폴더 `C:\Users\aicam\Documents\HouseTwinKitchenRef\out`, 저장소 밖)
```
uv run python tools/furniture/kitchen_ref/make_textures.py --out <out>/textures
uv run python tools/furniture/kitchen_ref/modules.py --out <out>/build
"C:/Program Files/Blender Foundation/Blender 5.3/blender.exe" -b --factory-startup --python tools/furniture/kitchen_ref/bl_modules.py -- --out <out>
"…/blender.exe" -b --factory-startup --python tools/furniture/kitchen_ref/bl_verify.py -- --out <out>
"…/blender.exe" -b --factory-startup --python tools/furniture/kitchen_ref/bl_render.py -- --out <out>
```
  기대: `qa-glb.json`의 `pass == total`, 썸네일 파일 수 = 모듈 수
- [ ] **5단계: 웹 로더 확인.** `<out>`을 `python -m http.server`로 열고, three 0.160 `GLTFLoader`로 K1 GLB를 띄우는 개발용 페이지(`<out>/viewer.html`, 커밋하지 않음)를 브라우저 창에서 본다. 대리석 결·오크 결·유리가 보이는지 스크린샷으로 남긴다 → 보고서에 "GLB 확인"
- [ ] **6단계:** 커밋 `feat: 주방 모듈 GLB 내보내기·재열기 검수·중립 렌더 도구 (K1)`

### 작업 8: K2~K10 레퍼런스·팔레트·모듈·사진 매핑표

**파일**
- 수정: `data/finishes/kitchen_palettes.json` (9개 추가)
  - `pal_k02_greige_wenge`, `pal_k03_charcoal_wood`, `pal_k04_plaster_greige`, `pal_k05_smoked_oak_travertine`, `pal_k06_white_smoked_oak`
  - `pal_k07_warmwhite_greige`, `pal_k08_white_alu`, `pal_k09_cream_brass`, `pal_k10_plaster_lightgreige`
- 새로: `data/references/ref_k02_…` ~ `ref_k10_…` (K7 `ref_k07_warmwhite_l`에 `featured: 2`, K3는 `featured` 없음, `analyzed_by.note`에 "생성 렌더로 보임, 참고용")
- 수정: `tools/furniture/kitchen_ref/modules.py` (K2~K10 모듈)
- 새로: `tools/furniture/kitchen_ref/photo_map.json`
  - 사진마다 `{file, sha256, kitchen, crops: [{crop_id, box_px: [x0,y0,x1,y1], name, shape, target: module_id | "finish:<group>.<part>" | "hold", status: reuse|modify|new|hold|housetwin_supplement, evidence}]}`
- 테스트: `tests/unit/test_kitchen_ref_catalog.py`

- [ ] **1단계: 실패하는 테스트**
```python
def test_ten_kitchen_references_each_with_a_valid_palette():
    refs = [r for r in style_ref.builtin() if r.referenceId.startswith("ref_k")]
    assert len(refs) == 10 and all(r.paletteId and kitchen_palette.get(r.paletteId) for r in refs)
    assert [r.referenceId for r in sorted(refs, key=lambda r: (r.featured is None, r.featured or 0))][:2] == ["ref_k01_marble_island", "ref_k07_warmwhite_l"]
def test_every_photo_is_mapped_once_and_every_crop_points_somewhere_real():
    pm = json.loads(PHOTO_MAP.read_text(encoding="utf-8"))
    assert sorted(int(k) for k in pm) == list(range(1, 13))
    for k, v in pm.items():
        assert re.fullmatch(r"[0-9a-f]{64}", v["sha256"])
        for c in v["crops"]:
            assert c["status"] in STATUSES and c["evidence"]
            assert c["target"] == "hold" or c["target"] in MODULE_IDS or finish_target_ok(c["target"])
def test_holds_match_design_doc(): ...   # K4 곡선 우드장, K5 창가 하부장, K6 검은 유리 키큰 칸 = status hold
def test_no_photo_files_are_tracked():
    out = subprocess.run(["git","ls-files"],capture_output=True,text=True,cwd=ROOT).stdout
    assert not re.search(r"(?im)kitchen.*\.(webp|jpe?g)$", out)
```
- [ ] **2단계:** `uv run pytest tests/unit/test_kitchen_ref_catalog.py -n0` → 실패
- [ ] **3단계:** 데이터 작성 (설계 문서 5장 K2~K10 행, 사진을 다시 보고 크롭 좌표·근거). HEX는 작업 1 방식
- [ ] **4단계:** 통과. 작업 7의 4단계 명령으로 전체 모듈 GLB·검수·렌더 다시 실행, `pass == total`
- [ ] **5단계:** 커밋 `feat: 주방 레퍼런스 K2~K10과 마감 조합 9종, 사진 매핑표`

### 작업 9: 갤러리 썸네일·대표 표시·마감 조합 고르기 (웹)

**파일**
- 새로: `apps/web/img/kitchen-references/ref_k01_….png` ~ `ref_k10_….png` (우리 렌더: 해당 팔레트를 입힌 모듈 줄 세우기, 960×720, `bl_render.py --lineup`)
- 수정: 레퍼런스 JSON `analyzed_by.image`·`sha256`·`source: "HouseTwin 렌더 (사진 미배포)"`·`photo_sha256: [...]`
- 수정: `apps/web/js/referencegallery.js` (`featured`면 "대표" 표시, 서버 순서 유지)
- 새로: `apps/web/js/palettepicker.js`
  - `paletteCardsHtml(palettes, currentId) -> string` (순수 함수)
  - `wirePalettePicker(root, {apply(paletteId)})`
- 수정: `apps/web/js/wallrun.js` 875행 `fin` 블록 위에 마감 조합 카드. 누르면 `asmPost("palette", {palette_id}, "마감 조합을 바꿨어요")`. 목록은 `GET /api/kitchen-palettes`를 한 번 읽어 `ctx`에 둔다
- 수정: `apps/web/sw.js` `VERSION` +1
- 테스트: `tests/web/palette-picker.test.mjs`, `tests/web/photo-reference.test.mjs`에 케이스 추가

- [ ] **1단계: 실패하는 테스트**
```js
test("카드마다 그룹 색과 관찰 상태를 보인다", () => {
  const h = paletteCardsHtml([K1], "pal_k01_marble_oak");
  assert.match(h, /aria-pressed="true"/);
  assert.match(h, /사진에서 확인/); assert.match(h, /확인 불가/); assert.match(h, /해석/);
  assert.match(h, /--sw:#/);
});
test("대표 레퍼런스는 대표 표시가 붙는다", () => { /* referencegallery 카드 html에 "대표" */ });
```
- [ ] **2단계:** `node --test tests/web/palette-picker.test.mjs tests/web/photo-reference.test.mjs` → 실패
- [ ] **3단계:** 구현. 썸네일 렌더 생성 후 sha256 기록
- [ ] **4단계:** 통과. `uv run pytest tests/unit/test_photo_reference_contract.py -n0`가 새 이미지에도 sha256 일치 확인 (테스트를 ref_k*까지 넓힌다)
- [ ] **5단계:** 커밋 `feat: 갤러리에 주방 레퍼런스 10개(대표 2개 앞)와 설계안 마감 조합 고르기`

### 작업 10: 실제 편집기 검수 (Playwright)

**파일**
- 새로: `tests/e2e/kitchen_refs_flow.js` (`demo_flow.js`와 같은 실행 방식, 주소 인자 기본 `http://localhost:8010`)

시나리오와 판정 (화면 조작 + API로 값 확인, 스크린샷 `<out>/e2e/`)
1. 폭 2곳: SPACES mid(3800)·wide(6000)와 같은 도면으로 두 집을 만들고 K1 미리보기 → 적용. 가전 장 폭이 같고 수납장·틈막이판만 다르다
2. 벽 한 면 / 주방 전체: 같은 집에서 벽 하나만 적용 → 다른 벽 장 위치 그대로
3. 간섭: 문 앞·창 아래 상부장 없음, 섬 통로 문구 표시 ("서랍을 연 통로")
4. 색만 바꾸기: 마감 조합 K1 → K7. 장 위치·외경·판정이 같고 화면 색이 바뀐다
5. 저장 복원: 장 하나 끌어 옮김 → 새로고침 → 같은 위치
6. 안 맞는 집: tiny에 K1 → 섬 없음, "뺀 것"에 이유
- 개별 이동·교체·삭제·부위별 색은 팔레트 적용 뒤에 한 번씩 눌러 동작 확인

- [ ] **1단계:** `uv run lgb-api` (개발 PC 포트 8010) 켠 뒤 `node tests/e2e/kitchen_refs_flow.js http://localhost:8010` → 처음엔 셀렉터 없음으로 실패하는 부분 고침
- [ ] **2단계:** 6개 시나리오 전부 `PASS` 줄 출력, 종료 코드 0
- [ ] **3단계:** 커밋 `test: 주방 레퍼런스 편집기 시나리오 e2e`

### 작업 11: 비교 시트·점수·패키지·보고

**파일**
- `tools/furniture/kitchen_ref/review.py`
  - 팔레트마다 사진 크롭 + 같은 각도 렌더 + 중립 컷 시트
  - 사진이 들어가 저장소 밖 `<out>/review`에만 둔다. ZIP에도 넣지 않는다
- `tools/furniture/kitchen_ref/scores.json`
  - 팔레트마다 `appearance`·`material` 각각 0~100, 목표 80, 최소 70. 평균 내지 않는다
  - `compared: [...]`, `not_judgeable: [...]`, 항목마다 한 줄 근거
- `tools/furniture/kitchen_ref/package.py`
  - 웹 ZIP: 모듈 GLB, 썸네일, 카탈로그 변경분(새 마감 항목·팔레트·레퍼런스·모듈 목록), 적용 README, `qa-glb.json`, e2e 결과
  - 원본 ZIP: 스크립트, `.blend`, 생성 텍스처, Fusion f3d·STEP·결과 JSON, `photo_map.json`
  - 둘 다 사진은 없다
  - 출력: `C:\Users\aicam\Documents\0_프로젝트\3차_프로젝트\HouseTwin-kitchen-ref-web-20261208.zip`, `…-source-20261208.zip`
- `docs/builtin-layout/kitchen-photo-refs-2026-12-08.md` (결과: 신규·재사용·보류 수, 팔레트·프리셋 수, 편집기 검수 범위, 남은 확인), `docs/builtin-layout/PROGRESS.md` 한 줄
- 테스트: `tests/unit/test_kitchen_ref_scores.py`

- [ ] **1단계: 실패하는 테스트**
```python
def test_scores_are_separate_and_never_averaged():
    s = json.loads(SCORES.read_text(encoding="utf-8"))
    assert {x["palette_id"] for x in s} == {p["palette_id"] for p in kitchen_palette.palettes()}
    for x in s:
        assert set(x) >= {"appearance", "material", "compared", "not_judgeable"} and "average" not in x and "total" not in x
        assert 0 <= x["appearance"]["score"] <= 100 and 0 <= x["material"]["score"] <= 100
def test_package_lists_contain_no_photos(): ...   # package.py의 파일 목록 함수 결과에 refs/·.webp·사진 이름 없음
```
- [ ] **2단계:** 실패 확인 → 렌더·비교 후 점수 작성 → 통과. 70 미만 항목은 고치고 다시 렌더한다 (렌더가 예쁘다는 이유로 올리지 않는다)
- [ ] **3단계:** `python tools/furniture/kitchen_ref/package.py …` → ZIP 두 개, 안 목록에 사진 없음 확인 (`python -m zipfile -l`)
- [ ] **4단계:** `uv run pytest --all`, `node --test tests/web/*.test.mjs` 전부 통과. `GRAPHIFY_BACKEND=none graphify update .`
- [ ] **5단계:** 커밋 `docs: 주방 레퍼런스 결과·점수·패키지 도구`, push, 초안 PR 본문 갱신 (머지하지 않음)
