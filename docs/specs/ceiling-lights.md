# 조명 15종 계획 배치

`HouseTwin_Pendants_web.zip`의 펜던트 10종과 바닥·벽·테이블·매입·상부장 하부 조명 5종을 별도 조명 목록으로 사용한다. 제품 카탈로그나 선택한 가전 치수·수량을 바꾸지 않는다.

원본 ZIP SHA256: `b7666a5fc3f171742c8064da019b27c5c98fb45ab7ee66e290a5f80fe728bae8`.
GLB와 썸네일은 바이트를 그대로 옮겼다. 파일별 해시는 `data/lights/import_manifest.json`에 있다. ZIP의 Python·JavaScript·패치·README 명령을 실행하지 않았다. 읽고 검토한 펜던트 순수 계산 부분만 포팅했다.

## 판정과 데이터 출처

모든 조명은 사진 비례로 만든 시연 모델이다. 모델 치수·줄 조절 범위·간격·LED 길이·화면 발광은 실제 제품의 제조사 설치 규격이 아니다. 제조사 자료·전원·고정 하중·방열·타공·매입 공간은 별도로 확인한다.

| 필드 | 뜻 |
|---|---|
| `geometry_state` | `ok`, `need_ceiling`, `blocked`: 위치와 모델 형상을 계산할 수 있는지 |
| `installation_state` | 시연 모델의 미확인 설치 조건 `check` |
| `state` | 설치불가면 `blocked`, 그 밖에는 `check` |
| `can_place` | 계획 조명을 저장할 수 있는지. 현장 설치 승인이 아님 |
| `installation_verified` | 항상 `false`. 사용자 확인 선택으로 제조사 검증을 만들어 내지 않음 |
| `issues` | `no`, `check`, `warn`과 코드·사유 |

확인된 전원·구조 지지 불가 또는 제조사 설치 불가는 `site_checks`의 해당 `false`로 전달한다. 형상이 들어가도 저장하지 않는다. 정보가 없으면 `check`로 남긴다. 사용자가 `manufacturer_installation: true`를 보냈더라도 사진 모델의 공식 자료가 생긴 것으로 처리하지 않는다.

천장 조명의 위치 계산에 필요한 높이가 없으면 저장하지 않는다. 스캔 높이는 출처 `scan`, 확인 전 상태를 보존한 제안 형상으로만 쓴다. 실측 벽 높이는 해당 벽의 스캔보다 우선한다. 일부 벽만 실측이면 출처 `mixed`, `confirmed: false`를 유지한다. 직접 높이 해제(`base_mm: null`)는 임의 높이로 대체하지 않는다.

기존 주방의 `surface_for_state`를 재사용해 선택한 한 주방 다각형에만 그 천장 높이를 적용한다. 다른 방에 주방 높이를 전파하지 않는다. 천장 구역은 출처·확인 상태를 가진 수평면이며 경사 천장 계산은 지원하지 않는다.

## 유형별 형상 규칙

| 유형 | 장착 면과 검사 |
|---|---|
| 펜던트 | 천장판 전체·단차·개구부를 검사하고 등마다 천장 높이를 찾는다. 줄 길이 = 천장 높이 − 최하단 높이 − 고정 길이. 갓·가전 크기를 바꾸지 않는다. |
| 바닥 스탠드 | 원본 바닥 원점 `y=0`. 본체 전체의 방 이탈·가구·문 열림·벽·천장 충돌 검사 |
| 벽등 | 실제 벽의 실내측 면과 앞 방향을 맞춘다. 벽 길이·벽 높이·문·창 개구부를 검사 |
| 테이블 램프 | 선택한 실제 가구 윗면 높이에 놓고 모델 전체가 그 면 안에 들어오는지 검사 |
| 천장 매입등 | 천장 접촉면 원점. 매입 공간이 확인된 모델 몸체 깊이보다 작으면 불가. 공간·타공 규격 미확인은 `check` |
| 상부장 하부등 | 실제 가구의 아랫면을 선택한다. LED 프로파일·발광부의 길이와 마개 위치만 조절하고 외부 전체를 일괄 확대하지 않음 |

방 경계는 꼭짓점뿐 아니라 경계 교차점 사이도 검사해 오목한 영역을 가로지르는 모델을 막는다. 작은 천장 개구부가 천장판 내부에 완전히 들어온 경우도 검사한다.

기존 가전·수동 가구·잠긴 가구·스캔 물체·보·천장 수납 부재·상판 확장 부재를 장애물로 계산한다. 가전 문 열림은 기존 `front_space`와 식기세척기 공식 `door_front_requirement`을 재사용한다. 자료가 없는 문 열림 여유는 프로젝트 가정을 예약하고 확인 필요를 남긴다. 문 방향 미상은 양쪽 공간을 예약한다.

확인된 통로 다각형(`walkway_polygons_m`)에서 조명 최하단이 2,000 mm보다 낮으면 막는다. 이 수치는 프로젝트의 통행 검토 기준이며 법정·제조사 설치 기준이 아니다. 통로 정보가 없을 때 낮은 자유 배치는 머리 높이 확인 안내를 남긴다.

`follow: true`로 식탁을 연결한 펜던트는 식탁의 상대 위치·방향을 보존한다. 가구 이동 후 새 위치가 막히면 조명을 그곳으로 옮기지 않고 이전 위치에 불가 사유를 남긴다.

## Service와 API 연결

상태 변경은 `LightMixin`을 거친다. `Service`에 상속을 연결하고 `_save_project`에서 `_sync_lights(p)`를 호출한다. 기존 프로젝트·환경 파일·원본 모델을 수정하지 않는다.

| 경로 | Service 메서드 |
|---|---|
| `GET /api/ceiling-lights/models` | `light_models()` |
| `GET /api/projects/{pid}/ceiling` | `ceiling_info(pid)` |
| `PUT /api/projects/{pid}/ceiling` | `set_ceiling(pid, body)` |
| `POST /api/projects/{pid}/ceiling-lights` | `place_light(pid, body)` |
| `PATCH /api/projects/{pid}/ceiling-lights/{id}` | `update_light(pid, id, body)` |
| `DELETE /api/projects/{pid}/ceiling-lights/{id}` | `delete_light(pid, id)` |

천장 PUT: `base_mm`, `base_source`, `base_confirmed`, `zones`. 미전달과 명시적 null을 구분한다. 천장 GET은 실제 벽·가구 장착 면을 `mounts: {walls, supports}`로 반환한다. 사용자 표시 이름과 `sku/category` 식별자를 분리한다.

조명 입력: `model`(생성만), `center_xz`, `table_id`, `support_id`, `wall_id`, `row_rad`, `spacing_mm`, `gap_mm`, `bottom_mm`, `height_mm`, `length_mm`, `ceiling_void_mm`, `follow`, `on`, `site_checks`, `dry_run`. 미리보기가 기본(`dry_run: true`)이며 명시적 `false`일 때만 저장한다. preview/apply는 같은 정책으로 최신 프로젝트를 다시 검사한다. 응답은 `applied`, `check`, `light`, `scene_state`, 저장 시 `project`를 포함한다.

저장 데이터는 `scene_state.ceiling`, `scene_state.ceiling_lights`이다. 기존 가구·제품 placement를 조명으로 바꾸지 않는다.

## 웹 연결 계약

`createLightLayer(scene, {loadModel, wake})`는 `set(lights, catalog)`, `select(id)`, `pick(raycaster)`, `info(id?)`, `dispose()`를 제공한다. `loadModel(url)`은 기존 모델 로더의 `{scene, animations}`를 반환한다. 늦은 로딩 결과는 삭제·교체한 조명을 되살리지 않는다. `pick`은 숨긴 메시와 부모를 제외한다. 외부에서 `group`을 직접 raycast할 때도 같은 가시성 검사가 필요하다.

`mountLighting(host, ctx)`는 같은 host에 라이브러리·선택 편집 패널을 렌더한다. `ctx`는 `pid`, `api`, `toast`, `getScene`, `onScene`, `restore`, `arm`, `disarm`, `onSelect`, 선택적 `onModels`를 받는다. 모델 로딩 완료는 `ready`로도 기다릴 수 있다.

반환값은 `renderLibrary()`, `select(id)`, `refreshContext()`, `dispose()`. 외부 가구·천장 상태가 바뀌면 `refreshContext()`를 호출한다. 입력·미리보기·스크롤을 유지하면서 장착 면을 다시 읽고 역순 응답을 무시한다.

`arm(fn)`은 바닥 좌표와 `{type: placement|object|wall, id}`를 `fn(xz, hit)`에 전달한다. `onScene`은 미리보기 응답을 임시 장면으로, 적용 응답을 저장된 장면으로 반영한다. 취소·다른 모델 선택·폐기에서는 `restore()`로 미리보기 이전 장면을 복구한다. 저장 중 모델·필드·취소·외부 조명 선택은 거부하며, 폐기 후 응답은 무시한다.

## 천장 높이·빛·끌기·실사 (2026-12-09)

- 조명 계산의 기본 천장 높이는 3D 천장(`walk.js ceilingHeight`)과 같은 규칙으로 잡는다. 가장 높은 벽에서 0.3 m 안에 드는 벽만 천장 벽으로 보고, 그중 가장 낮은 높이를 쓴다. 난간·허리벽이 천장을 끌어내리지 않는다. 도면만 있는 집은 벽이 2.4 m라 천장도 2.4 m다.
- 3D 천장은 걸어 보기에서만 보이고, 위에서 볼 때는 숨는다. 숨은 천장은 누르기를 받지 않는다.
- 켠 조명은 발광부 자리에서 실제 빛(three.js 점광원, 매입등은 아래로 비추는 스폿)을 낸다. 세기는 화면 연출 값이고 제품 광량이 아니다. 빛 개수가 바뀌면 재질을 다시 컴파일해 화면이 멈추므로, 처음 켤 때 점광원 6개·스폿 4개를 만들어 두고 안 쓰는 빛은 세기 0으로 둔다. 그보다 많이 켜면 앞의 것만 빛난다. 조명이 없는 집은 빛을 만들지 않는다.
- 펜던트·매입등은 3D에서 눌러 끌면 천장 높이 평면을 따라 움직인다 (`surfmove.js onPlane`, 누른 자리 그대로 잡기). 놓으면 그 자리로 미리보기만 하고, 적용은 패널의 "계획 조명 적용"으로 한다. 안 되는 자리면 제자리로 돌아간다. 식탁에 맞춘 펜던트는 식탁을 따라가므로 끌지 않고 패널에서 옮긴다.
- 실사(Blender)는 `runner.light_jobs`가 넘긴 조명 모델을 웹과 같은 자세로 놓고, 발광부 자리에 점광원(매입등은 스폿)을 둔다. 천장은 집 안에서 찍을 때만 보이고 위에서 찍을 때는 그림자만 낸다.
- 웹 계약 추가: `createLightLayer`의 `glow()`(켠 빛 목록)와 `moveTo(id, xz)`(끄는 동안 옮겨 보이기), `mountLighting`의 `moveTo(id, xz)`(옮긴 자리 미리보기).

## 검증 기록 (2026-12-08)

- ECC `tdd-workflow`, `verification-loop` 적용. 실패 실행 후 RED 체크포인트를 남기고 같은 테스트를 GREEN으로 확인했다.
- Python 전용 테스트: 50 PASS. `light_policy` 97%, `pendant` 92%, `service_lights` 84%, 합계 90%.
- Node 조명 테스트: 19 PASS. `pendant.js` 줄 커버리지 96.23%, `pendant3d.js` 100%.
- 격리 Chrome에서 실제 원본 GLB 15종을 GLTFLoader로 읽었다. 펜던트 10종의 줄 500/900 mm와 최하단 높이 식이 0.15 mm 이내로 일치했고 갓 묶음 경계 크기는 두 길이에서 같았다. `linear1`도 실제 GLB의 Y-up 변환 후 높이로 확인했다.
- 바닥 모델 최하단 0 mm, 테이블 모델 최하단 800 mm, 하부 LED 상단 1,500 mm, 매입등 최하단 2,597 mm(천장 2,600 mm·돌출 3 mm)를 확인했다. Blender 메타데이터의 로컬 Z 수치를 웹 높이로 복사하지 않았다.
- 부모 통합의 API·실제 앱 화면·전체 회귀 검증은 별도로 수행한다. 현장 안전·광도·배광·전기·타공·구조 고정 검증을 했다는 뜻이 아니다.

관련 실행:

```powershell
..\LG_HouseTwin\.venv\Scripts\python.exe ..\run_kitchen_tests.py --repo . tests/unit/test_light_policy.py tests/integration/test_light_service.py -q -n0 --cov=recommender.light_policy --cov=recommender.pendant --cov=core.service_lights
node --test --experimental-test-coverage tests/web/lighting.test.mjs
```
