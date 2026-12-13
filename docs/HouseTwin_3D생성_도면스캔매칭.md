# 3D 가상 집 만들기: USDZ 내부, 스캔·도면 → 3D, 도면·스캔 맞추기

기준: `taeboshim` = `jaegon 8395cf94` + 문서 커밋 (2026-12-07).
확인 방법: 스펙 문서(`docs/specs/usdz-converter.md`, `usdz-analysis-2026-11-18.md`, `fit-rules.md`, `docs/plan-dims/README.md`, `docs/scan3d/README.md`)
\+ 코드 추적 + 실제 샘플 `data/samples/ugscan_2026-11-18.usdz`를 풀어서 직접 열어 보고 지금 변환기로 다시 돌려 봄.

---

## 0. 한눈에

```
[스캔만]   USDZ ──converter.py──▶ room.json ──glb.py──▶ scene.glb ──웹 room3d.js──▶ 3D 화면
[도면만]   그림 ──plan_read.py(코드가 벽, AI가 숫자)──▶ PlanRead ──plan_room.py──▶ room.json ──▶ (위와 같음)
[스캔+도면] 스캔으로 집을 먼저 만든 뒤 → 도면을 읽어 → 스캔이 도면 어디인지 찾고(plan_place.py)
           → 벽·문·창·바닥은 도면, 가구·디테일은 스캔으로 다시 짠 room.json(planfit.py, plandiff.py) → 다시 glb
```

- 모든 길의 공통 중간 형식은 **room.json**(`core/models.py`의 `Room`, 단위 m)이다. 3D는 늘 room.json에서 다시 만든다.
- 핵심 규칙(지예, 2026-12-07): **벽의 구조와 크기는 도면, 스캔은 그 위에 디테일과 물건.**
- AI는 도면에서 **치수 숫자와 방 이름만** 읽는다. 벽 찾기·좌표 계산·맞추기는 전부 코드(numpy)다.

---

## 1. 사용자가 올리는 세 가지 길 (웹 → API)

웹 첫 화면(`apps/web/js/pages.js` `selfScan`)에서 스캔 파일, 도면, 또는 둘 다 고른다. 올리는 부분은 `makeflow.js`가 맡는다.

| 고른 것 | 웹이 부르는 API | 서버 함수 | 결과 |
|---|---|---|---|
| 스캔만 | `POST /api/projects` (USDZ, 200MB까지) | `Service.create_project_from_usdz` | 스캔 그대로의 집 |
| 도면만 | `POST /api/projects/from-plan` (PNG·JPG·WEBP·PDF, 20MB까지, IP당 시간당 20번) | `Service.create_project_from_plan` | 도면으로 만든 집 (가구 없음) |
| 둘 다 | ① `POST /api/projects`로 스캔 집을 만들고 ② 이어서 `POST /api/projects/{pid}/floorplan` (이것도 도면이라 같은 시간당 한도, 고객 링크 토큰 필요) | ① 위와 같음 ② `set_floorplan` + `apply_floorplan` | 도면 기준 구조 + 스캔 가구 |

- 둘 다 고르면 웹은 **스캔으로 먼저 집을 만들고**(`makeHome`의 `extra` 단계) 도면을 붙인다. 도면 쪽에서 실패해도 스캔 집은 그대로 열린다(`pages.js:128-131`).
- 만드는 동안 웹은 0.45초마다 `GET /api/progress/{job}`로 단계(`convert` → `scene`, 도면은 `read` → `scene`)를 물어 게이지를 채운다.
- 집을 만든 뒤에도 도면을 붙이거나 바꾸거나 뺄 수 있다(`floorplanBox`, `POST·DELETE /floorplan`).

---

## 2. USDZ 파일 안에 든 것 (실제 샘플을 풀어서 확인)

### 2-1. 파일 모양

USDZ는 **압축하지 않은 zip**이다. 실제 UGScan(RoomPlan) 내보내기 `ugscan_2026-11-18.usdz`(155 KB) 안:

```
RoomPlan.usda                       ← 뼈대 (글자로 된 USD). 아래 파일들을 참조로 끌어온다
assets/Mesh/Walls/Wall0/Wall0.usda  ← 벽 하나
assets/Mesh/Walls/Wall0/Window0.usda, Window1.usda  ← 그 벽에 난 창
assets/Mesh/Walls/Wall7/Door0.usda  ← 그 벽에 난 문
assets/Mesh/Floors/Floor0.usda      ← 바닥
assets/Mesh/Chair/Chair0~17.usda    ← 의자 18개
assets/Mesh/Table/Table0~9.usda     ← 책상 10개
assets/Mesh/Storage/Storage0.usda   ← 수납장 1개
```

뼈대 첫머리: `defaultPrim = "RoomPlan"`, `metersPerUnit = 1`(단위 m), `upAxis = "Y"`(위쪽이 Y).

`data/samples/`의 나머지 셋(`apt_living_kitchen`, `studio_living`, `synthetic_room`)은 **테스트용으로 만든 합성 파일**이다. 바이너리 `room.usdc` 하나짜리이고 구조도 실제와 다르다(`worker/fixtures.py`). 실제 스캔 샘플은 이 강의실 하나뿐이다. 지예 집 스캔은 개인 집이라 저장소에 없다.

### 2-2. 프림 트리 (이름이 곧 분류)

```
/RoomPlan
  Section_grp/unidentified0            ← 방 구역 라벨 (livingRoom0, bedroom1, kitchen0 …). 위치만 있음
     unidentified0_centerTop
  Mesh_grp/
    Arch_grp/
      Wall_0_grp/ {Wall0, Window0, Window1}   ← 벽과 그 벽의 문·창이 한 그룹
      …
      Wall_7_grp/ {Wall7, Door0}
    Floor_grp/Floor0
    Object_grp/
      Storage_grp/Storage0
      Chair_grp/Chair0 … Chair17
      Table_grp/Table0 … Table9
```

### 2-3. 요소 하나에 든 정보

모든 요소 파일은 같은 틀이다.

| 항목 | 예 | 뜻 |
|---|---|---|
| `customData.Category` | `"Wall"`, `"Chair"`, `"Door(Isopen: False)"` | RoomPlan 분류. 문은 열림 여부까지 글자로 붙음 |
| `customData.UUID` | `1669571B-…` | RoomPlan이 매긴 고유 번호 |
| `Mesh points / faceVertexIndices / normals` | 삼각형 메시 | 모양 |
| `matrix4d xformOp:transform` | 4×4 행렬 | 이 요소의 월드 자리·방향 |
| `Material …_color` | `UsdPreviewSurface`, `diffuseColor = (1,1,1)` | 전부 흰색. 실제 색·재질 정보 없음 |

**요소별 로컬 좌표 약속** (변환기와 정답 비교 도구가 이 약속에 기댄다):

| 요소 | 로컬 x | 로컬 y | 로컬 z | 실제 값 예 |
|---|---|---|---|---|
| 벽 | 벽 방향(길이) | 높이 (가운데 0, ±높이/2) | **0 = 스캔이 잰 방 쪽 면**, 음수 쪽으로 두께 | Wall7: 길이 10.71 m, 높이 2.78 m, 두께 **0.16 m (모든 벽 같음, 실측 아님)** |
| 문·창 | 폭 | 높이 | 얇은 두께 | Door0: 0.907 × 2.23 m, 두께 0.08 |
| 가구 | 폭 | 높이 | 깊이, **+z가 앞** | Chair0: 0.53 × 0.63 × 0.58 m |
| 바닥 | 다각형 평면 | | 아래로 0.16 m 뽑은 판 | Floor0: 8꼭짓점 |

**벽 메시는 통판이 아니라 구멍 뚫린 판이다.** Wall7을 보면 x = -5.20 ~ -4.30, 높이 0.84 m 아래가 비어 있고(문 자리, 아래에 Door0이 있음),
x = -4.27 ~ -3.02도 비어 있는데 그 자리를 차지한 문·창 요소가 없다 → **문 없는 트인 곳**이다. 변환기는 이걸 메시에서 읽어 낸다(`_wall_holes`).

### 2-4. 들어 있지 않은 것 (중요)

- **점구름·깊이 지도·사진 텍스처 없음.** RoomPlan은 LiDAR로 잰 결과를 "상자와 판"으로 정리해서 내보낸다. 원본 깊이는 버려진다.
- **가구 모양 없음.** 의자도 책상도 냉장고도 **꼭짓점 8개짜리 상자**다. 있는 건 종류 이름 + 크기 + 자리 + 앞쪽뿐. 그래서 웹·Blender가 종류별 모델(`apps/web/models/furniture/<종류>.glb`)을 그 상자 크기로 늘려 끼운다.
- **벽 두께는 고정값**(16 cm). 판정에 두께를 쓰지 않는다.
- **색·재질·천장 없음.** 천장 높이는 벽 높이로 짐작한다(벽마다 2.78 / 2.89처럼 다를 수 있음).
- **방위(북쪽)·주소·GPS 없음.** 채광은 사용자가 따로 넣는다(`PUT /site`).
- **좌표 원점과 방향은 폰을 켠 자리·방향 그대로.** 바닥이 y = -1.1 m 근처, 집 전체가 비스듬히 돌아가 있다(강의실 1.8°, 지예 집 11.7°).

지원하는 건 **RoomPlan 형식 USDZ**(UGScan의 RoomPlan 모드 등)뿐이다. 텍스처 메시 USDZ(사진 스캔 앱의 덩어리 메시)는 벽을 못 읽고, 고치지 않기로 했다(STATUS.md).

---

## 3. 스캔 → room.json (`worker/converter.py` `convert_stage`)

`Service.create_project_from_usdz` → zip 검사(경로 조작·500개·500MB 한도) → `worker.runner.process_scan` → `convert_usdz`.

1. **단위·축**: `metersPerUnit`으로 m 환산, `upAxis`가 Z면 Y-up으로 돌린다.
2. **프림 고르기** (`classify`): 프림 이름으로만 분류한다. 이름에 숫자가 있고 규칙에 맞는 첫 프림을 요소 하나로 보고 그 아래는 건너뛴다.
   - `^wall` 벽, `^door` 문, `^window` 창, `^opening` 트인 곳, `^floor|ceiling` 건너뜀, 나머지 `이름+숫자` → 물건(분류 = 이름 snake_case: `Storage0` → `storage`).
   - `_grp`로 끝나면 그릇(요소 아님). `Section_grp`는 통째로 건너뛰고 방 이름만 따로 읽는다.
3. **벽**: 메시 꼭짓점을 월드로 옮겨 평면 방향 상자를 만든다. 방향은 **행렬의 로컬 x**(짧은 벽도 눕지 않게), 잰 면 쪽은 로컬 +z → `Wall.face_side`.
   `start/end`는 **두께 가운데 줄**이다. 바닥 높이 = 가장 낮은 벽 아래 끝(0으로 맞춤).
4. **문·창**: 같은 `Wall_N_grp` 안의 벽에 붙인다(없으면 가장 가까운 벽). `offset_m`(벽 start에서 시작까지), 폭·높이·창턱.
   - 1.3 m 넘는 문 → 양개문(`hinge: both`), 2.4 m 넘는 "문" → 바닥까지 오는 유리문(창).
5. **트인 곳**: 벽 메시를 x·y 격자로 나눠 벽 면이 덮지 않은 칸을 네모 구멍으로 모은다. 문·창 요소가 차지하지 않은 구멍 → `opening`. 강의실 샘플에서 2개 나옴(높은 창 자리 0.74 m, 문 옆 1.25 m).
6. **가구**: RoomPlan 가구는 자기 행렬이 있으니 **행렬에서 자리·크기·앞쪽(yaw)을 그대로** 읽는다. 행렬 없는 파일만 앞쪽을 짐작한다(`orient.py`).
7. **바닥**: `Floor0, Floor1 …` 윗면 테두리 → `floor`, `floors`.
8. **방 이름**: `Section_grp`의 `livingRoom/bedroom/bathroom/kitchen/diningRoom` → 거실·침실·욕실·주방·식당(`labels`). `unidentified`는 이름 없음.
9. **집 바로 세우기** (`square_up`): 벽 방향(길이 가중, 90° 주기)에 맞춰 집 전체를 돌리고 각도를 `turned_deg`에 남긴다.
10. **문·창 자리 바로잡기** (`tidy.tidy_openings`): 벽이 가로지르는 자리, 서로 겹친 문·창을 옮기거나 뺀다(도면도 같은 함수를 쓴다).

강의실 샘플을 지금 변환기로 돌린 결과: 벽 8, 문 1, 창 4, 트인 곳 2, 물건 29(의자 18·책상 10·수납장 1), 바닥 8꼭짓점, 돌린 각도 1.846°.
정확도는 USDZ 행렬에서 바로 계산한 정답과 비교해 벽·문·창 0.1 mm 안이다(`tests/unit/test_scan_truth.py`, `docs/scan3d/`).
(저장소의 `data/samples/ugscan_2026-11-18.room.json`은 예전 변환 결과라 트인 곳·`face_side`·`turned_deg`가 없다.)

---

## 4. room.json 모양 (지금 변환기 출력)

```json
{
  "units": "m", "source": "ugscan_roomplan_usdz", "turned_deg": 1.846,
  "walls":   [{"wall_id": "w1", "start": [1.2134, -6.7573], "end": [1.2134, 0.3405], "thickness_m": 0.16,
               "scanned": {"length_m": 7.0978, "height_m": 2.78}, "measured": null, "seen_m": null, "face_side": 1}],
  "openings":[{"opening_id": "win1", "type": "window", "wall_id": "w1", "offset_m": 3.918, "width_m": 2.8649,
               "height_m": 2.1343, "sill_m": 0.4741}],
  "objects": [{"object_id": "o1", "category": "storage", "bbox_m": {"w": 3.3248, "h": 1.9933, "d": 0.4331},
               "position": [-0.714, 0.9966, 3.7333], "yaw_rad": -3.1416}],
  "labels": [], "floor": [[x, y], …], "floors": [[[x, y], …]]
}
```

- 평면 `(x, y)` = 3D `(x, z)`, 높이는 Y. `position`만 `(x, 높이 가운데, z)` 3개.
- `scanned`는 절대 덮어쓰지 않는다. 기사·고객 실측은 `measured`(`by`, `at`)에 따로 적는다.
- `seen_m`: 도면으로 만든 벽 중 스캔이 실제로 본 구간. 스캔만 한 집은 `null`.

---

## 5. room.json → 3D

| 단계 | 누가 | 무엇 |
|---|---|---|
| `scene.glb` | `worker/glb.py` (Blender 유무와 상관없이 늘) | 바닥·벽·문·창·트인 곳·물건·놓은 제품을 **단위 상자를 scale로 늘린 노드**로. 노드 이름 = 요소 id(`w1`, `o3`), extras에 `kind`, `category`, 문 경첩·열림, 바닥 테두리 |
| 웹 3D | `apps/web/js/room3d.js` | glb를 받아 다듬는다: 벽에 문·창·트인 곳 구멍 뚫기, 마루·걸레받이·창틀·문틀, 스캔 가구 상자를 `models/furniture/<종류>.glb`로 바꿔 상자 크기에 맞춰 부품별로 늘림, 문짝 열림 |
| 렌더 이미지 | Blender(`bpy_scripts/build_scene.py`), 렌더 버튼을 누를 때만 | Cycles 렌더. 서버엔 Blender가 없어 `plan_render.py`의 등각 컷어웨이 PNG로 대신 |

- 가구를 옮기거나 색을 바꾸면 glb만 다시 만든다(`Service._rebuild`). 웹은 2초마다 `version`을 보고 다시 읽는다.
- 처음 스캔한 그대로의 모습은 `scene/before.glb`(전후 비교용).

---

## 6. 도면 → room.json

### 6-1. 그림 읽기 (`core/plan_read.py` `read_plan`)

```
read_plan_cached ─ 같은 파일(내용 해시 + 모델 설정)이면 AI에 다시 묻지 않음 (최근 32장)
 └ read_plan
    ├ ① 픽셀 길 (_from_pixels, PLAN_PIXELS=1, 그림만. PDF는 이 길을 안 탐)
    │   1. straighten: 기운 도면을 ±5° 바로 세움
    │   2. worker/plan_pixels.find_walls: 어둡고 채도 낮은 잉크 띠 → 벽 중심선·두께·끊긴 자리(문·창). 계단 디딤판·글자 획은 뺌
    │   3. worker/plan_ticks.find_chains: 집 둘레 치수선과 눈금 자리, 줄마다 숫자만 보이게 잘라 냄
    │   4. AI: 잘라 낸 줄들을 한 번에 보내 줄마다 숫자만 받음 (RowRead). 눈금과 안 맞으면 도면 전체로 다시 (DimRead)
    │   5. worker/plan_vector: 숫자를 눈금에 맞춰 축마다 (px, mm) 기준점 → 벽 중심선을 mm로. 합 ≠ 전체면 전체를 따르고 알림
    │   6. AI: 벽으로 닫힌 칸마다 잘라 보내 방 이름만 받음 (_read_spaces)
    │   → PlanRead(exact=True, scale_from="dimensions")
    └ ② 예전 길 (픽셀 길이 안 되면): AI가 도면 전체에서 벽·문·창 mm 좌표를 직접 읽음
        숫자를 못 읽어도 벽은 그림 픽셀 것을 쓰고, AI 좌표에서는 집 전체 크기만 빌림
        치수가 없는 도면은 방문 폭 90 cm로 축척을 어림 (scale_from="door_width")
```

- AI 공급자는 `ai_style.pick_provider`(운영은 Gemini `gemini-3.5-flash-lite`). 혼잡(503)이면 3초 쉬고 한 번 더, 시간 초과(120초)는 다시 묻지 않는다.
- 키가 없으면 도면 읽기 자체가 꺼진다("도면을 읽는 기능이 아직 켜져 있지 않아요").
- 정확도(지예 집도면): 치수 32곳 중 31곳이 10 mm 안, 가로 19.86 m. 남은 1곳은 도면 숫자끼리 90 mm 안 맞음(`docs/plan-dims/README.md`).

### 6-2. 집 만들기 (`worker/plan_room.py` `room_from_plan`)

1. `exact`가 아니면 벽을 곧게 펴고(8° 안 기운 벽), 모서리를 120 mm 안에서 한 점으로 붙이고, 치수에 맞춤.
2. 너무 짧거나 겹친 벽 버림. 벽 3장 미만이거나 집 크기가 이상하면 거절.
3. mm → m, 왼쪽 위를 원점으로. 바깥벽 두께 0.2 m, 안벽 0.1 m, **천장 2.4 m 고정**(도면에 높이가 없음).
4. 문·창: 종류별 기본 높이(문, 미닫이, 발코니 통창, 붙박이장 문은 `opening`). 경첩·열림 방향은 그림의 문 호에서(`plan_doors.door_swing`).
5. 방 이름(`apply_spaces`), 붙박이장 칸, `tidy_openings`, 벽 만나는 점에서 나누기(`split_at_joints`).
6. **공용부 빼기**: 계단·엘리베이터·현관 밖 로비(`drop_shared`).
7. 발코니 바깥벽은 난간 높이 1.2 m(`balcony_edges`), 주방 상판 옆 바 벽은 0.9 m.
8. 갈 길 없는 방 앞의 "창"은 문으로(`open_sealed_rooms`).
9. 욕실 설비(변기·세면대·욕조)는 도면 기호 자리에, 없으면 기본 설비(`bath_fixtures`).

**도면 집에는 가구가 없다.** 물건은 붙박이장과 욕실 설비뿐이다. 그 밖의 가구는 스캔에서 와야 한다.

---

## 7. 도면 ↔ 스캔 맞추기

### 7-1. 흐름

```
POST /api/projects/{pid}/floorplan
 └ set_floorplan          : 그림을 plan/floorplan.<ext>로 저장, project.floorplan에 이름·종류 기록
 └ apply_floorplan        : (도면으로 만든 집이면 아무것도 안 함)
    1. read_plan_cached → room_from_plan        ← 6장과 같은 길로 도면 집(room)을 만듦. 읽은 결과는 plan/read.json
    2. 처음이면 스캔 그대로를 plan/scan_room.json에 보관  ← 다시 맞출 때마다 여기서 새로 시작 (쌓이지 않음)
    3. scan_faces            : 스캔 벽선(두께 가운데)을 face_side 쪽으로 두께 반(8 cm) 옮겨 "스캔이 잰 면"으로
    4. plan_place.place      : 스캔이 도면 어디인지 찾기 → (rot_deg, scale, tx, ty, found, fit)
    5. _apply_place
       ├ found면 planfit.plan_structure  : 도면 집 전체를 스캔 좌표로 옮겨 벽·문·창·방 이름·도면 물건을 새로 짬
       │        plandiff.reconcile       : 스캔에서 뚫린 곳만 도면 벽에 트인 곳으로, seen_m 기록
       │        _remap_walls             : 스캔 벽을 가리키던 놓은 제품·영역·숨긴 벽을 같은 자리 도면 벽으로
       └ 못 찾으면 3D는 스캔 그대로 (사람이 '도면에 맞추기' 화면에서 놓음)
    6. 판정 다시(_rejudge_all) → glb 다시(_rebuild)
```

### 7-2. 스캔이 도면 어디인지 찾기 (`worker/plan_place.py`)

```
도면 좌표 = scale · R(rot_deg) · 스캔 좌표 + (tx, ty)
```

- **무엇을 겹치나**: 스캔 벽은 "잰 면"(선), 도면 벽은 중심선 + 두께라 **양쪽 면을 선으로 펴서** 스캔 선이 도면 면 위에 올라가게 한다. 도면 면까지 거리 지도를 3 cm 칸으로 미리 깔아 둔다.
- **후보**: 회전은 벽 주방향으로 정한 4개(90°씩). 옮기기는 스캔 모서리 하나를 도면 면 끝·면끼리 만나는 점 하나에 대 보는 모든 조합.
- **배율**: 치수가 적힌 도면은 1에서 시작해 0.97 ~ 1.03 안에서만(1%마다 5 mm 벌점). 방문 폭으로 어림한 도면은 0.6 ~ 1.6을 다 본다.
- **다듬기**: 좋은 자리 40곳을 점-선 최소제곱(ICP, 12번)으로 다듬고, 상위 4곳은 ±5 ~ 30 cm 비켜서 다시 다듬는다. 나란한(10° 안) 면에만 붙인다.
- **찾았다고 보는 기준**: 스캔 벽 길이의 **80% 넘게** 도면 면에서 5 cm 안에 올라가면 `found`.
  - 80%가 안 되면(벽 하나가 리모델링 등으로 다를 때) 다듬기 전 자리들 중 그대로 가장 많이 올라가는 곳을 고르고 **65%** 넘으면 찾은 것. 이때 늘여 붙인 자리(배율 1%마다 3% 감점), 스캔 방 안을 가로지르는 도면 면, 바깥벽 가산점(2%)을 같이 본다.
- **동점 가르기**:
  - 문·창: 스캔 문·창이 같은 종류 도면 문·창에서 35 cm 안이면 가산점(다 겹치면 3 cm 더 맞는 것으로). 네모난 방을 180° 돌린 자리를 가른다.
  - 방 이름: RoomPlan 구역 이름(주방·거실…)이 도면의 같은 이름 칸에 **다** 떨어지면 크게 가산(벽 길이 절반만큼), 이때는 40%만 올라가도 찾은 것. 하나도 안 맞으면 못 찾은 것.
- **안전장치**: 치수 도면인데 배율이 0.9 ~ 1.1 밖이면 거절(`PLAN_SCALE_OK`) → "도면에 맞추기에서 크기를 다시 맞춰 주세요".

### 7-3. 합친 집 만드는 규칙 (`planfit.plan_structure` + `plandiff.reconcile`)

| 대상 | 무엇을 쓰나 |
|---|---|
| 벽 위치·길이·두께 | **도면 벽 전부** (id `f` + 도면 id, 예: `fw12`). 치수 도면은 도면 길이 그대로 돌리고 옮기기만, 어림 도면은 모양은 도면·크기는 스캔에 맞춤 |
| 벽 높이 | 스캔 벽 높이 가운데값. 도면이 난간(1.2 m)·허리벽(0.9 m)으로 본 벽은 그 높이 |
| 문·창 | 도면 것. 같은 벽·같은 종류의 스캔 문·창이 겹치거나 30 cm 안이면 그 **id·높이·창턱을 이어받음**. 경첩·열림은 도면 것. 도면에 없는 스캔 문·창은 30 cm 안 나란한 도면 벽으로 옮겨 닮 |
| 트인 곳 | 도면 벽이 스캔 바닥 안을 50 cm 넘게 가로막으면(나란한 스캔 벽에서 30 cm 넘게 떨어진 구간) 그 구간만 트인 곳으로. 거기 있던 도면 문은 트인 곳으로 바뀜 |
| 스캔에만 있는 벽 | 달지 않음 |
| 바닥 | 도면 벽들이 두르는 선(집 전체) |
| 방 이름 | 도면 이름을 스캔 좌표로 옮김. 도면에 없으면 스캔 구역 이름 |
| 가구 | **스캔 가구 자리·크기 그대로** |
| 욕실 설비·붙박이장 | 스캔이 **안 본 곳**(스캔 바닥 밖)만 도면 것을 놓음. 본 곳은 스캔 것 |
| `seen_m` | 도면 벽마다 스캔이 실제로 본 구간. 못 본 벽은 `(0, 0)` |

판정에 쓰이는 방식: 제품을 놓은 자리가 `seen_m` 밖(스캔이 안 본 도면 벽 구간)이면 **`plan_only`(조건부, "이 벽은 도면 값이라 실제 길이를 확인해야 해요")**. 화면에는 "확인 필요"와 설치 체크 "벽 재기"로 뜬다.

### 7-4. 사람이 손보는 길

| API | 하는 일 |
|---|---|
| `GET /api/projects/{pid}/floorplan/place` | 지금 자리(rot·scale·tx·ty·found·fit)와 겹쳐 볼 도면 그림 좌표 |
| `PUT /api/projects/{pid}/floorplan/place` | 사람이 끌고 돌린 자리(`auto=false`, 그대로 믿음) 또는 `auto=true`(코드가 다시 찾기) |
| `DELETE /api/projects/{pid}/floorplan` | 도면 빼기 → `plan/scan_room.json`으로 스캔 그대로 되돌림 |
| `PUT /api/projects/{pid}/floorplan/choice` | 예전 "도면대로·스캔대로" 선택. 지금 규칙에서는 차이 목록이 늘 비어 있어 안 쓰임 |

---

## 8. 집 하나의 파일 (`storage/projects/<pid>/`)

```
scan/room.usdz        올린 스캔 원본 (도면만 만든 집은 없음)
scan/room.json        지금 집 (도면에 맞춘 뒤면 합친 결과)
plan/floorplan.<ext>  붙인 도면 그림
plan/read.json        도면 읽은 결과 (PlanRead, 다시 맞출 때 AI 안 부름)
plan/scan_room.json   도면 맞추기 전 스캔 그대로 (되돌리기·다시 맞추기 출발점)
scene/scene.glb       웹 3D
scene/before.glb      스캔 그대로의 모습
scene/render.png      렌더 이미지 (Blender 또는 폴백)
```

프로젝트 문서(SQLite `docs` 테이블의 `project`)에는 `scan.source`(`ugscan_roomplan_usdz` | `floorplan_image`), `scan.scale_from`, `floorplan.place`, `floorplan.wall_map`, `floorplan.applied`, `floorplan.objects`, `floorplan.note`가 남는다.

---

## 9. taeboshim에서 이 부분을 손볼 때 알아 둘 것

1. **열린 PR #28과 겹친다.** 2Jaegon의 초안 PR #28("도면 중심 구조·스캔 디테일 정밀 보정")이 `plandiff.py`(+56 −153), `planfit.py`, `plan_spaces.py`, `service.py`, `test_plan_structure.py` 등을 고치는 중이다. 같은 파일을 건드리면 충돌이 난다. 시작 전에 그 PR이 머지됐는지 보거나 2Jaegon과 나눠 맡을 것.
2. **실제 스캔 샘플이 강의실 하나뿐**이다. 방 여러 개, 주방·욕실 가구가 있는 집 스캔으로는 저장소 안에서 못 잰다. 새 스캔이 생기면 `docs/scan3d/README.md`의 세 줄로 정확도를 그대로 잴 수 있다.
3. **원본 LiDAR 깊이는 없다.** 정확도를 더 올리려면 RoomPlan 내보내기 말고 원본 깊이가 필요하다(열린 초안 PR #9 "원본 깊이로 벽 치수 보정"이 이 방향).
4. **PDF 도면은 픽셀 길을 안 탄다.** AI가 좌표까지 읽는 예전 길로만 간다. 정확도가 그림보다 떨어질 수 있다.
5. **도면 길이를 `measured`에 적는 코드는 지금 사실상 꺼져 있다.** `_apply_place`의 `lengths`가 찾았을 때도 못 찾았을 때도 빈 값이라 `floorplan.applied.walls`는 늘 빈 목록이다. 도면 기준 구조로 바뀌면서 벽 자체가 도면 길이가 됐기 때문으로 보인다. `fit-rules.md`의 "길이 바로잡기" 문단은 이 전 방식 설명이다.
6. **도면 읽기는 AI 키가 있어야 한다.** 키가 없으면 도면 업로드가 거절된다. 테스트(`conftest.py`)는 `GEMINI_API_KEY`를 지우고 가짜 reader를 넣어 돈다.
7. 숫자 기준값 대부분은 `plan_place.py` 위쪽 상수와 `fit-rules.md`에 같이 적혀 있다. 하나를 바꾸면 스펙 문서도 같이 고쳐야 한다(CLAUDE.md 규칙: 판정 규칙은 `fit-rules.md`와 일치).

---

## 10. 코드 위치

| 하는 일 | 파일 |
|---|---|
| 업로드 API | `services/api/api/main.py` (`upload_scan`, `upload_plan_as_home`, `upload_floorplan`, `/floorplan/place`) |
| 집 만들기·도면 붙이기·맞추기 | `services/core/core/service.py` (`create_project_from_usdz` 254, `create_project_from_plan` 305, `set_floorplan` 675, `apply_floorplan` 694, `_apply_place` 793, `set_floorplan_place` 917, `_rebuild` 2633) |
| USDZ → room.json | `services/blender-worker/worker/converter.py`, 앞쪽 짐작 `orient.py`, 문·창 바로잡기 `tidy.py` |
| USDZ 들여다보기 | `uv run python -m worker.inspect_usdz <파일>` |
| 도면 그림 읽기 | `services/core/core/plan_read.py`, 픽셀 `worker/plan_pixels.py`·`plan_ticks.py`·`plan_vector.py`·`plan_dims.py`, 문 `plan_doors.py`, 기호 `plan_symbols.py` |
| 도면 → room.json | `worker/plan_room.py`, 방·공용부·발코니 `plan_spaces.py`, 욕실 `plan_fixtures.py`, 방 칸 `rooms.py`·`outline.py`, 벽 나누기 `joints.py` |
| 스캔 자리 찾기 | `worker/plan_place.py` (`scan_faces`, `place`) |
| 합친 구조 | `services/recommender/recommender/planfit.py` (`plan_structure`), `plandiff.py` (`reconcile`) |
| 3D 파일 | `worker/glb.py`, 실행 `worker/runner.py`, 렌더 `bpy_scripts/build_scene.py`, 폴백 `plan_render.py` |
| 웹 쪽 | 올리기 `apps/web/js/pages.js`·`makeflow.js`·`makegauge.js`, 3D 다듬기 `room3d.js`, 평면도 `plan.js`, 도면 맞추기 `planflow.js`·`planfit.js` |
| 테스트 | `tests/unit/test_converter_real.py`, `test_scan_truth.py`, `test_scan_open_plan.py`, `test_plan_*`, `test_planfit.py`, `test_plandiff.py`, `tests/integration/test_plan_structure.py`, `test_scan_plan_faces.py` |
