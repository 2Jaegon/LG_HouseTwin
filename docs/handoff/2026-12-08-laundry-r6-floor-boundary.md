# 세탁 R6 모델·적층과 전체 도면 경계

2026-12-08. 사용자 제공 `LG-Laundry-R6-56-Web.zip` 자료와 후속 도면 경계 요청을 구현했다. ECC `tdd-workflow`, `verification-loop`를 실제 읽고 적용했고 Graphify를 `GRAPHIFY_BACKEND=none`으로 조회했다. 제공 ZIP 안의 코드는 실행하지 않았다. 원본 프로젝트·환경·사용자 저장소는 변경하지 않았다.

## 세탁 모델 이관

- 실제 56 SKU: 세탁기 16, 건조기 20, 일체형 워시타워 20. 워시타워는 가전 1대로 취급한다.
- 기존 제품 53개의 공식 본체 치수와 기존 제품 필드·가격을 보존했다. `WL2521WDUR`, `WL2521EGZUR`, `RG20GN` 3개만 새로 등록했다. 깨진 U+FFFD 이름은 사용하지 않았다.
- 인터랙티브 GLB 56개만 이관했다. 원본 합계 132,179,864 bytes → 웹용 52,578,804 bytes. meshopt 인코딩 후 재디코드해 크기를 0.1 mm 이내로 비교했으며 축·실제 모델·제품 치수는 축소하지 않았다. 같은 SKU의 닫힘/열림 중복 모델, 업로드 실행 코드와 원본 HTML은 웹에 이관하지 않았다.
- 원본 SHA256, 웹 GLB SHA256, 공식 치수, 모델 외곽, 출처와 확인일은 `data/catalog/laundry_r6.json`, products index/handoff에 기록했다. 리그 56개는 단일 문 36개와 워시타워 독립 문 20세트를 구분한다. 기존 썸네일 17개를 보존하고 없는 39개는 해당 실제 GLB로 생성했다. 생성 썸네일은 공식 제품 사진·설치 근거가 아니다.
- `RG20GN`의 공식 판매 상태 ACTIVE를 바꾸지 않고 `options.purchase_eligible="false"`, 구매 라인업 제외로 구분했다. 이미 보유하거나 배치한 제품은 조회·표현·정확 호환 적층에 계속 쓸 수 있다.

재현 도구는 `tools/catalog/prepare_laundry_r6.py`, `add_laundry_r6.py`, `import_laundry_r6.mjs`다. 원본 ZIP 읽기·정규화와 선택한 GLB 추출만 수행하며 업로드 스크립트를 실행하지 않는다.

## 적층의 공식 근거와 미확인 값

다음 국내 LG 공식 자료를 2026-12-08에 확인했다. 카탈로그/자료의 출처와 실제 현장 설치 확인을 구분한다.

| 하부 / 상부 | 명시된 키트 | 근거 |
|---|---|---|
| FX25GAR / RD20ENER | WMKITG | https://www.lge.co.kr/product/all-in-one-laundry/kx25ga20enr |
| FX25EAR / RD20ENER | WMKITE | https://www.lge.co.kr/product/all-in-one-laundry/kx25ea20enr |
| FX24KNTR / RD20KNT | WMKITK | https://www.lge.co.kr/product/all-in-one-laundry/kx24kn-20kr |
| FG24EN / RG20GN | WMKITE1 | https://www.lge.co.kr/product/all-in-one-laundry/kg24e-20g |
| FX23GNGR / RD20ENER | WMKITE | https://www.lge.co.kr/product/all-in-one-laundry/kx23gnrener |
| FX25ESC / RD22ESE | 미확인 | https://www.lge.co.kr/story/setup-guide/washer-installation-guide |
| FG21ENR / RG18EN | 자료에 WMKITE1, live 재확인 안 됨 | 제공 URL https://www.lge.co.kr/product/all-in-one-laundry/kfg21enr8en 접근 실패. `live_verified=false` 유지 |

공식 설치 가이드는 세탁기가 아래·건조기가 위인 순서, 전용 키트·전문 설치와 적용 제외를 구분한다. 공통 50 mm 이격은 적층 전체의 옆·뒤·위 및 알려진 열린 문 깊이 앞에 적용한다. 제품 사이에 50 mm를 임의로 추가하지 않는다. 공개 자료로 확인하지 못한 키트 실제 설치 높이·앞면 정렬·오프셋은 null이다.

미리보기의 제품 사이 15 mm는 시각 배치 추정이다. 공식 키트 설치 치수로 인정하지 않으며 응답은 `physical_dimensions_verified=false`, 설치 상태는 `check`를 유지한다. 표시용 문 최대 각도도 `official_max_deg=null`, `physical_collision_eligible=false`다. 제품 문 전체 열린 깊이를 개인 문 힌지 각도/회전 범위로 바꾸지 않는다.

`core.laundry_stack.review_pair`는 exact pair/명시 키트를 검사한다. 너비나 제품군이 같다는 이유로 호환을 추정하지 않는다. 잘못된 순서·일체형 재적층은 blocked, 미확인 pair/키트는 check 및 적용 거부다. 현장 공사 의향으로 판정을 뒤집지 않는다.

`LaundryMixin.laundry_options`와 `laundry_stack`은 미리보기·적용에 같은 검사를 쓴다. 기존 상부 placement ID와 수량을 유지하고, 새 제품은 명시적인 `upper_sku` 선택에만 만든다. 하부 이동·회전 때 상부가 연결되고 저장 후 높이를 재구성한다. 하부만 삭제하면 위 건조기를 먼저 빼라는 오류를 내며 자동 삭제하지 않는다. 상부 삭제는 하부를 남긴다.

## 전체 집 도면 경계

`recommender.collide.floors_from(room)` / 웹 `floorsFrom(room)`은 `room.floors` → `room.floor` → 실제 닫힌 벽 외곽 순으로 전체 집의 바닥을 읽는다. 선택한 주방 영역을 합치거나 바닥을 벽의 감싸는 사각형으로 대체하지 않는다. 바닥/닫힌 외곽이 모두 없으면 바닥 형상을 확정할 수 없으므로 기존 벽·물체 검사를 보존한다.

`fits_floor` / `fitsFloor`는 회전한 표시 외곽 전체를 바닥 합집합에 검사한다. 꼭짓점뿐 아니라 모든 경계 교차점으로 변을 나누고, 내부에 빈 구멍이 남는지도 검사한다. 서로 맞닿은 방 바닥의 이음새는 허용한다. 이동은 본체가 쓸고 간 볼록 외곽 전체를 확인해 좁은 바깥 틈도 건너뛰지 않는다. 밖을 향하면 첫 유효 경계에서 멈추며, 가구를 줄이거나 다른 방으로 보내지 않는다.

서비스는 신규 자유 배치·영역 배치, 미리보기, 일반 가구·가전·러그·상판 위 가전 이동, 그룹의 모든 구성원과 따라가는 자식, 스캔 가구 이동에 연결된다. `check=off/end`도 바닥 경계를 우회하지 않는다. 회전·크기 변경으로 밖에 나가면 원래 저장 상태를 유지하고 거부한다. 실제 건축 부재인 `decor:wall/door/window`는 벽 가운데 줄에 설치하므로 가구 바닥 제한과 구분한다.

기존에 밖에 저장된 가구는 조회와 색 변경 때문에 강제로 삭제·이동하지 않는다. 새 바깥 좌표는 저장하지 않으며, 바닥 안으로 온전히 돌아오는 직선 이동은 허용한다. 처음 복귀한 뒤 다시 집 밖을 가로질러 다른 방으로 건너뛰는 것도 막는다. 벽·문 통과와 기존 충돌 규칙은 유지한다.

웹 호출 계약: `sweep(movers, delta, obstacles, {floors})`, `moveThrough(..., {search, floors})`, `fitsFloor(movers, delta, floors)`. 반환값의 `hit='__floor__'`는 도면 경계이며 `by`는 제한된 구성원이다. 서버는 `blocked.kind='boundary'`, `outside_floor` 사유를 사용한다. 움직이는 가구의 크기와 ID를 바꾸지 않는다.

## TDD와 실행 검증

| 항목 | 실제 RED → GREEN 근거 |
|---|---|
| exact pair·키트·추정값 분리 | `3642530a` RED → `c2bbf242` GREEN; 이후 서비스/공식 50 mm/구매 제외 경계 추가, pure 20 + service 14 = 34 PASS, pure 95% / mixin 91% |
| 제품 문 리그 | `32ce6abe` RED → `7983bc3d` GREEN; node 9 PASS, laundry.js line 100% |
| 56개 실자산 계약 | `824dc694` 99 FAILED / 70 PASS → `454331c5` 169 PASS |
| 기존 리그 메타데이터 호환 | 최초 legacy 6 FAILED / 2 PASS → `c570b6c0` legacy 8 + 신규 169 = 177 PASS |
| 가구 전체 외곽·그룹·스캔·저장 경계 | `df37c600` 20 FAILED → `0f4644b7` / `007cf943` 동일 20 PASS |
| 기존 외부 가구 복귀 경로 | `fe58e0ef` 1 FAILED / 1 PASS → `d04816bb` 신규 전체 22 PASS |

실행 명령은 공통 격리 wrapper `../LG_HouseTwin/.venv/Scripts/python.exe ../run_kitchen_tests.py --repo . ... -q -n0`와 `node --test tests/web/laundry-rig.test.mjs tests/web/laundry-r6-rig.test.mjs`를 사용했다. provider 키는 wrapper가 비우고 사용자 저장소 대신 임시 저장소를 썼다. 원본 서버/브라우저에서의 수용 검증과 전체 회귀는 통합 담당자가 수행한다.

최종 경계 관련 회귀는 아래처럼 실행해 **113 PASS / 85.70초**, `recommender.collide` **98%**, `core.service_groups` **94%**, 합계 **96%**를 확인했다. 실제 스캔의 오목한 테두리를 침범하던 lamp, 완전히 바깥인 chair의 clear/restore fixture 좌표 2곳만 바닥 안으로 옮겼으며 기존 복원 ID·색·그룹·숨김·고정 검증을 유지했다.

```powershell
../LG_HouseTwin/.venv/Scripts/python.exe ../run_kitchen_tests.py --repo . tests/unit/test_floor_boundary.py tests/unit/test_collide.py tests/unit/test_pose.py tests/integration/test_floor_boundary_service.py tests/integration/test_laundry_stack_service.py tests/integration/test_collide_group.py tests/integration/test_move_through.py tests/integration/test_multi_clear.py -q -n0 --cov=recommender.collide --cov=core.service_groups --cov-report=term-missing
node --test --experimental-test-coverage tests/web/collide.test.mjs tests/web/floor-boundary.test.mjs
```

웹은 기존 충돌 14개와 신규 경계 6개를 합쳐 **20 PASS**, `collide.js` line **96.78%**, branch **92.07%**다. Python/JS 동일 입력의 결과도 pytest에서 비교했다. Python compile, JS syntax, `git diff --check`는 PASS이며 변경 경계 파일에서 키·외부 실행을 추가하지 않았다. 전체 `--all`은 중복 실행하지 않고 통합 담당자에게 맡긴다.

남은 현장 확인은 바닥 테두리·실제 설치 공간, 키트 exact 적용 및 전문 설치, 실제 적층 치수·단차·수평·고정, 급배수·전원·환기, 실제 문 열림/정비 공간이다. 모델·렌더만으로 이를 적합 확정하지 않는다.

## 통합 회귀의 좌표·장착 계약 복구

통합 전체 회귀에서 영역 배치·혜택·MCP, 스캔 장 끼우기, 유리문 장착 실패가 나와 기존 경계를 유지하며 원인을 분리했다. 신규 `tests/integration/test_floor_boundary_regressions.py`는 **4 FAILED / 1 PASS**를 실제 실행한 뒤 RED checkpoint `6e3d7822`를 남겼고, 최소 수정 `daedc799`에서 **동일 5 PASS / 6.27초**를 확인했다.

- synthetic 주방의 영역 배치는 실제 벽 정면 `pi/2`를 표시용 `1.5708`로 반올림해 냉장고 뒤 모서리가 `z=-0.000001092776 m`로 나왔다. 약 1.09 µm 이탈로 엄격한 바닥 검사가 거부한 경우다. `_model_fit`은 실제 벽의 `WallFrame`으로 정확한 정면과 본체 깊이 절반 기준을 복원한다. 변경은 기존 4자리 표시 반올림에 해당하는 각도·0.1 mm 이내 위치 오차에만 적용한다. 실제 제품 크기나 바닥 허용 오차를 늘리지 않는다. 집을 0 / 0.37 / 1.12 rad 돌린 경우에도 전체 본체가 실제 바닥 안이며 원래 치수를 유지함을 검증했다.
- 스캔 물체의 yaw는 폭(+X) 축이고 배치 yaw는 정면 축이다. 기존 `_scan_hosts`가 이 둘을 같은 값으로 사용해 폭 1.2 m·깊이 0.6 m인 장을 실제와 90도 다른 모양으로 끼워 넣었다. 공통 `collide._object`/실제 3D와 동일하게 `scanYaw+pi/2`로 변환하고, 그 두 방향 중 벽에 가까운 쪽을 등으로 고른다. 호스트 모서리와 실제 스캔 모서리가 일치하며 대체 장·식기세척기 폭 합계와 바닥 포함이 유지되는지 검사했다.
- 베란다 유리문은 기존 `MOUNT_SKUS`에 포함되어 벽 가운데 줄에 거는 건축 부재다. 별도 예외 목록에서 빠져 있던 `decor:glassdoor`를 개별 추정으로 늘리지 않고 기존 `MOUNT_SKUS` 정의를 재사용했다. 원래 창이 있던 벽만 쓰는 설치 규칙도 보존했다. 일반 가구·가전의 경계 예외는 추가하지 않았다.

이 단계의 생산 변경은 `core/service.py`와 `core/service_groups.py`뿐이다. 원래 실패한 기존 시연·MCP·slot·windows·benefits 테스트는 수정하지 않았다. 회전 본체·오목한 경계·여러 바닥 사이의 빈 곳·미확인 모델 설치 상태를 완화하지 않았다.

다음 연관 회귀를 실제 실행해 **80 PASS / 135.31초**를 확인했다. 기존 실패 시연·MCP 두 타겟, slot/windows/benefits 전체, 새 경계 5개와 기존 전체 본체 경계·모델 외곽 API 검사를 포함한다.

```powershell
../LG_HouseTwin/.venv/Scripts/python.exe ../run_kitchen_tests.py --repo . tests/integration/test_api_flow.py::test_full_demo_flow tests/integration/test_mcp_tools.py::test_chat_flow_updates_shared_state tests/integration/test_slot_in.py tests/integration/test_windows.py tests/integration/test_benefits_api.py tests/integration/test_floor_boundary_regressions.py tests/integration/test_floor_boundary_service.py tests/unit/test_floor_boundary.py tests/unit/test_uploaded_model_review.py tests/integration/test_uploaded_model_review_api.py -q -n0
```

Python compile、JS syntax、diff check는 PASS다. `GRAPHIFY_BACKEND=none graphify update .`는 exit 0, 10,608 nodes / 27,984 edges / 407 communities로 갱신했다. 원본 환경·사용자 프로젝트·서버·브라우저를 변경하지 않았으며 전체 회귀는 통합 담당자에게 맡긴다.
