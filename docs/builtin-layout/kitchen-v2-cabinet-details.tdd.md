# 천장 실제 수납·프레임 유리 키큰장·후드 표현

사진은 가구 구성 방향이다. 사진의 부재 크기·조명·후드가 제조사 설치 조건, 실측 또는 설치 완료의 근거가 되지 않는다. 선택한 가전 본체·모델·수량·작업대와 기존 설치 판정을 유지한다.

## 공통 부재와 제안 상태

- `ceiling_finish.parts` 소비 경로를 재사용한다. 60 mm 이하 틈만 scribe 전면판이며, 더 큰 틈은 몸통 측판·위아래판·뒷판·문과 높이 여유가 있는 선반을 가진 수납 모듈이다. 큰 틈은 높이 600 mm 이하 모듈로 나눈다. `modules`, `mode` 메타데이터를 함께 반환한다. 이 치수들은 프로젝트 제작 가정이다.
- `reserved_voids_mm`는 기존 `installation_voids_mm`를 그대로 보존한다. 새 수납의 모든 판·선반·문에서 부피를 정확히 뺀다. 가전 위의 작은 전면 흡배기 슬롯과 연결 후면 채널, 후드 중앙 덕트는 별도의 `design_voids_mm` 제안이다. 공식 조건으로 승격하지 않으며 `finish_ventilation` 확인 필요와 `installation_verified=False`를 유지한다. 기존 넓은 슬랫 전면은 생성하지 않는다.
- 후면 공기 채널 최대 80 mm, 전면 슬롯 최대 40 mm, 후드 덕트 제안 최대 220 mm는 미확인 프로젝트 형상이다. 실제 모델의 개방면적·덕트 규격·흡배기·정비 조건을 대신하지 않는다. 현장/제조사 조건이 불가능하면 통합 설치 엔진이 계속 차단해야 한다.
- unknown 천장은 임의 확정하지 않는다. 스캔/실측/입력 출처와 확인 여부를 유지하고, 창·문·낮은 천장·기능형 아일랜드는 기존 보호 경로를 쓴다. 높이 변경 시 옛 부재를 덧붙이지 않고 현재 높이로 새로 계산한다. 수납을 둘 폭/깊이가 부족하면 큰 전면판으로 가리지 않고 확인 필요를 남긴다.
- 새 `display_tall`은 일반 유리 상부장과 다른 키큰 진열장이다. 기존 `glass_tall` 종류에 실제 긴 유리문·14 mm 검정 프레임·선반·좌우 내부 조명 스트립을 생성한다. clear/bronze 등 기존 유리 선택을 유지한다. `parts.display`, `parts.frame_w`, `parts.internal_light`를 공통 웹/worker 부재가 읽는다.
- optional composition `display_tall='off|prefer'`는 냉장고/오븐 키큰장 옆 여유의 추가 한 칸만 사용한다. 가전·필수 prep·설비·창을 먼저 지킨다. 추가 공간/천장/anchor가 없으면 이유와 함께 생략한다. 빈 가전 니치 요청이 같은 한 칸을 사용하면 유리장은 생략한다. 기존 프로필과 미지정 계약은 유지한다.
- optional `hood_style='hidden|chimney'`는 기존 필수 후드 자리의 형태만 바꾼다. hidden은 문 뒤 필터·중공 덕트, chimney는 노출 금속 캐노피·필터·중공 커버다. 상부 덕트 커버는 수납판으로 막지 않는다. 후드 본체 제안 부재도 공식 설치 void와 겹치지 않게 잘라 비운다. 실제 후드 SKU를 만들어 넣거나 LG 인덕션을 다른 브랜드로 교체하지 않는다.
- 자동 유리장 조명은 `display_lighting_unverified`, 후드는 `hood_model_unverified` 확인 필요를 남긴다. 전원·발열·배선·고정·하중/후드 호환·설치 높이·배기 검증이 필요하다. 수동 진열장 경로도 설치 엔진이 `parts.internal_light`를 보고 같은 확인 상태를 유지해야 한다.

## 통합 경계

웹 `cabinet.js`, worker `cabinet_parts.py`의 local-mm 실제 부재가 수치적으로 같다. 기존 GLB/Blender 공통 상자 소비 경로를 쓴다. `cabinet3d.js`는 `display`의 frame을 `#1F1F1F`, light를 `#FFD6A0`의 emissive 스트립으로 표시한다. ROOT의 재질 hook `7da7737`(이 worktree에는 `eb83bef`)이 GLB/Blender에 같은 재질을 제공한다. 그 두 파일은 본 작업에서 직접 수정하지 않았다.

API optional 필드/레퍼런스 매핑의 strict schema, 최종 설치 엔진·현장 판정, `runs._fills`의 옛 '큰 마감판' 안내 문구, service worker 버전 갱신은 ROOT 통합 범위다. 도형은 confirmed-bad 설치 조건을 뒤집지 않는다.

## TDD·검증

기반 `ee38691`. RED `b7dc722`: 새 Python **17 실패**, 웹 **2 실패**를 실제 확인하고 checkpoint했다. 이후 필수 덕트가 후드 필터/캐노피에 막히는 **2 실패**를 추가 확인하여 `aeed042`로 checkpoint했다.

```powershell
..\LG_HouseTwin\.venv\Scripts\python.exe ..\run_kitchen_tests.py --repo . tests/unit/test_kitchen_v2_cabinet_details.py tests/unit/test_ceiling_finish.py tests/unit/test_kitchen_ceiling_surface.py tests/unit/test_worker_cabinet_parts.py tests/unit/test_kitchen_composition.py tests/unit/test_reference_furniture.py -q -n0 --tb=short --cov=recommender.ceiling_finish --cov=recommender.kitchen_composition --cov=worker.cabinet_parts --cov-report=term-missing
```

**181 통과 / 5.82초**. coverage ceiling **97%**, composition **95%**, worker 부재 **99%**. 기존 cabinet/autofill/assembly 단위 **49 통과 / 1.10초**. 마지막 후드 void 처리 범위를 새 후드 시안으로 한정한 뒤 전용 **20 통과 / 1.57초**를 다시 확인했다. 기존 슬랫 50% 개방률 assert는 제조사 기준이 아니므로 실제 void 비침범·unknown·확인 필요 계약으로 교체했다.

```powershell
node --test tests/web/kitchen-v2-cabinets.test.mjs tests/web/reference-niche.test.mjs tests/web/ceiling-finish.test.mjs tests/web/cabinet.test.mjs
```

웹 **22 통과**. JS 구문, Python AST, diff 검사를 수행했다.

`tests/manual/verify_kitchen_v2_cabinet_blender.py`를 Python 준비→Blender 5.3 background로 한 번 실행했다. 실제 **118개 부재**의 object 위치/치수와 LED emissive, 긴 프레임 유리문, 실제 상부 수납, 숨김/노출 후드를 확인했다. `work/kitchen-v2-cabinets/details.glb`와 `details.png`를 생성하고 PNG를 직접 보았다. 렌더에 전시한 빈 가구는 실제 가전 설치 완료를 의미하지 않는다.

적용 스킬은 ECC `tdd-workflow`, `verification-loop`. Graphify 우선 탐색과 no-LLM 갱신을 사용한다. 원본 clone·p002·환경 파일·제품 모델 artifact는 변경하지 않았다. 전체 회귀와 API/브라우저 통합은 ROOT에서 별도로 수행한다.
