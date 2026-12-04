# 냉장고·김치냉장고 설치 항목별 판정 v2

기존 요청과 추가 승인 범위를 함께 반영한 47종 로컬 전달본이다. 담당 범위는 `tools/modeling/installation`, `docs/modeling/installation-20261204`, 선택된 냉장고·김치냉장고의 설치 메타데이터/전달 연결이다. 다른 가전 폴더·운영 사이트는 수정하지 않는다. 기존 GLB·편집 원본·개폐 제어기는 보존했다.

## 공식 근거와 분류

기존 미확인 A202S/A202W/B053S14/B053W14/B103S14는 공식 상세 스펙의 설치타입 필드가 여전히 미기재다. 별도로 각 정확 모델의 LG 공식 검색에서 **프리스탠딩 필터를 실제 선택해도 해당 정확 모델 1개가 남는 것**을 확인했다. 색상 옵션을 포함한 필터 count와 실제 결과 수는 구분한다. 구조화 결과의 `sku`, 모델 접미사, 단일 설치타입 facet, 실제 필터 적용 검수는 모델별 `references/installation-20261204/type-review.json`에 남겼다. `installType=A`라는 서비스용 불명 코드를 물리 유형으로 해석하지 않았다. 일반형 제품명·소형 외관·공용 Fit & Max FAQ만으로 분류하지 않았다.

현재 **일반형25 / 밀착배치·키친핏 계열22 / 유형 미확인0 / 가구도어 결합형 완전 빌트인 확인0**이다. 완전 빌트인 분기는 합성 검사만 했으며 목록에 새 실물 모델을 추가하지 않았다. 정확 모델이 없는 가구도어 부착/흡배기 면적 기준을 다른 제품에 복사하지 않는다.

47종의 `metadata/site-requirements.json`과 `metadata/installation-layout.json` 내 `site_requirements`가 현재 규칙이다. 각 값의 `sources`/`source`는 정확 LG 제품 URL·스펙 항목 또는 설명서 파일·SHA·페이지를 가리킨다. 공식 설치가이드의 현재 섹션/정확 모델 검색 범위는 `guide-review.json`, 검토 설명서 페이지 목록은 `official-candidates.json`에 있다. 목록에 정확 모델 도면이 없다는 사실은 환기 조건이 없다는 뜻이 아니다.

M876GBB582 설명서32쪽과 P606GBB092 설명서33쪽에서 외부 상수도 연결과 수압138~827kPa를 확인했다. 같은 페이지의 827kPa 이상 주의 문구도 보존하여 **정확히827은 확인 필요**, 범위 밖은 보완 작업 대상으로 처리한다. M87633쪽은 수평/문 높이 조절 방법이며 조절다리 인출 허용량을 뜻하지 않는다. 페이지 렌더는 `pages/`에 저장하고 실제로 확인했다.

디스펜서X와 트레이/X 제빙 구성이 명시된17종은 해당 외부 급수 경로 판정 대상이 아니다. 외부급수2종은 실제 경로를 검사한다. 나머지28종은 검토한 정확 스펙만으로 외부 급수 필요 여부를 확정하지 못해 우선 적용 여부를 확인한다. **일반 안전 문구의 급수 호스 언급이나 ‘적용 모델에 한함’ 문장을 모든 모델의 급수 필요 근거로 쓰지 않는다.** 해당28종에 호스 경로 검사를 임의로 요구하거나 급수 가능으로 확정하지 않는다.

## 판정 API와 항목 반환

`assessInstallation(contract, layoutInput, site)`와 `placementKey(planInstallation(contract, layoutInput))`를 사용한다. 단위는 입력 필드 접미사에 따라 mm, cm², kPa, V, Hz다. 모델의 CAD/GLB 좌표 변환은 기존 `rig-adapter.mjs`가 담당하며 판정 모듈은 형상을 만들거나 수정하지 않는다.

| state | 표시 | 의미 |
|---|---|---|
| `space_satisfied` | 공간 충족 | 해당 분류/설계 수치/기록 조건만 충족. 실제 설치 승인 아님 |
| `additional_work_required` | 추가 작업 필요 | 현재 조건에서 미달·미완료이며 작업 설계와 완료 후 재검사가 필요 |
| `not_feasible_current_conditions` | 현재 조건 불가 | 확인된 미달을 해결할 필수 작업이 현재 사용자 허용 범위 밖인 경우 등. 현재 입력 조건 범위의 결론 |
| `needs_verification` | 확인 필요 | 근거/치수/적용 모델/전체 경로/현장 조건이 부족하거나 변경 후 오래된 기록 |

모든 항목은 `id`, `state`, `label`, `comparison`, `reason`, `measurement_points`, `prerequisites`, `input_evidence`, `official_sources`, `scope`를 반환한다. 작업이 필요한 항목에는 `construction_scope`, `construction_allowed`, `construction_evidence`, `permission_is_not_completion`도 있다. 총 항목 수/비율을 설치 정확도나 외관 재현 점수로 바꾸지 않는다.

실측은 각 섹션의 `evidence:{kind,source}`로 받는다. kind는 `scan`, `measurement`, `site_confirmation`, `design`이다. 근거 위치가 비어 있거나 잘못된 단위/비유효 숫자면 수치만으로 통과하지 않는다. 예: `source:'실측표3쪽 지점W2'`. 설계 숫자는 실제 측정으로 승격하지 않는다. 다른 SKU의 `site.sku`는 적용하지 않는다.

`site.construction.allowed`의 키는 `cabinet_modify`, `ventilation_modify`, `water_route`, `floor_leveling`, `remove_molding`, `modify_toe_kick`, `electrical_work`, `delivery_work`다. true는 작업 허용만 뜻하며, 작업 완료·관통 가능·배관/전선 부재·설치 승인이 아니다. 미입력과 명시적false도 구분한다. UI에서 ‘선택한 범위만 허용’을 고른 경우에만 체크하지 않은 범위를false로 기록한다.

## 분야별 입력과 재평가

- **환기**: 후면 이격은 기존 모델별/설치 상황별 프로필을 따른다. `site.ventilation`에는 현재 위치의 `pose_key`, 연속 통로 `route_status`, 가림을 제외한 `inlet_area_cm2`/`outlet_area_cm2`와 출처를 넣는다. 막힌 뒤판·걸레받이·상부가 있으면 후면 공간만으로 통풍 충족을 단정하지 않는다. 제조사 면적 수치가 미확인이면 큰 개구 수치나 사용자 허용으로 대체하지 않는다.
- **급수**: required가true인 모델만 `site.water`의 연결점 존재·수압과 `route`를 평가한다. route에는 현재 `pose_key`, `connection_id`/`inlet_id`, `endpoints_verified`, `full_route_surveyed`, 순서 있는 `segments`, `service_loop_mm`, `usable_hose_length_mm`, evidence가 필요하다. 각 구간은 실측 `length_mm`와 `requires_penetration`, `crosses_walkway`, `island_gap`을 명시한다. 가까운 직선거리로 구간 합계를 대체하지 않는다. 관통/횡단/단절의 완료는 `penetration_completed`, `protected_crossing_verified`, `continuous_bridge_verified`와 비어 있지 않은 `completion_source`로 구분한다. 이 기록이 있어도 제조사 호스 총 길이·굽힘 한계가 없으면 해당 항목은 확인 필요다.
- **바닥/다리/높이**: `site.floor`에 지지점 최대 높이차 `step_mm`, `level_verified`, 실제 `leg_extension_mm`, 실제 `resulting_raise_mm`와 출처를 넣는다. 문 높이 조절 나사 수치를 다리 범위로 복사하지 않는다. 미공개 다리 범위는null이다. 상승 후 `제품H+상승량+공식 상부 여유`와 장 내측H를 다시 비교한다. 현재 렌더의 `base_height_mm`와 실측 상승량이 다르면 위치 수정과 급수/전원/개폐 재검사가 필요하다.
- **몰딩/걸레받이·이웃 간섭**: `site.obstacles`의 `surveyed_categories`와 `objects`에서 `wall_molding`, `furniture_toe_kick`, `adjacent_appliance`, `adjacent_furniture`를 분리한다. 조사했다는 근거 없이 빈 배열을 ‘장애물 없음’으로 해석하지 않는다. 임시 상자 겹침만으로 실제 불가를 확정하지 않는다. 실제 접촉이 확인된 경우에만 `confirmed_contact`와 `contact_source`를 연결해 해당 작업 범위를 반환한다.
- **전체 동작**: 기존 개폐 제어기와 기존27종/김치20종의 전체 재현 경로 검사기를 보존했다. 그 결과는 `site.motion.preview_report`로 전달할 수 있으나 실제 간섭 판정과 분리한다. 물리 경로 검증은 `whole_continuous_range`, `covered_actions`, `covered_obstacle_categories`, 현재 `pose_key`와 정확 SKU의 공식 실물 경로 근거를 모두 필요로 한다. 문·서랍·매직문·상부 뚜껑 및 김치통 인출을 빠뜨리지 않는다. 0/45/90/135 네 장면만으로 그 사이 경로나 필요한 동시 개방 조합을 증명하지 않는다. 현재47종은 실물 전체 경로 미확인으로 남아 임시 애니메이션의 충돌/통과가 실제 불가/적합으로 바뀌지 않는다.
- **반입**: `site.delivery`에는 현재 목표 위치의 `pose_key`, 전 경로 조사·회전 확인, 모든 병목의 `clear_wh_mm`, 취급 여유를 포함해 측정한 `handling_envelope_wh_mm`, 그 외형의 `envelope_source`가 필요하다. 명목 제품 폭만으로 포장·검증되지 않은 분해 상태·회전 구간을 통과시키지 않는다.
- **유지보수**: `site.maintenance`의 현재 `pose_key`, `available_extraction_mm`, 전기/급수 분리 접근 `disconnect_access_verified`를 받는다. 공식 서비스 인출량이 없으면 제품 깊이로 대신하지 않는다.
- **전기**: `site.electrical`에 해당 콘센트의 전압/주파수·접지·단독 연결·접근 상태, 실제 전원선 전체 경로·길이·연장선 여부를 받는다. 확인된 모델 정격220V/60Hz는 해당 공급값과만 비교한다. 플러그가 가깝다는 이유로 배선/접지/회로 적합을 통과시키지 않으며 월간kWh를 회로 허용A로 환산하지 않는다. 회로 용량과 보호장치는 별도 확인 필요다.

`placementKey`는 위치·방향·높이·가구장 입력·공식 계약 버전을 포함한다. 호출자는 이동·회전·상승·장 변경 때마다 증가하는 `layoutInput.placement_revision`도 전달한다. **다른 곳으로 옮겼다가 같은 좌표로 돌아와도 이전 기록이 자동 부활하지 않게** 뷰어가 이 값을 관리한다. 현장 경로 섹션에 그 키를 저장하고, 변경 후 키를 자동으로 갱신해 기존 기록을 재사용하지 않는다. 실제 재조사 후 새 키로 저장한다. `input_key`는 근거와 공사 범위도 포함하므로 캐시를 그대로 재사용하지 않는다. UI의 ‘현재 모델·배치 기준으로 입력 반영’은 입력 출처 연결 동작이며 현장 승인 버튼이 아니다.

## 검수 범위

`regressions.json`은 미확인/경계/작업 허용/필터 분류/위치 변경/다리/단절/누락 동작/반입·전기 사례다. 합성 사양은 검사 전용이며 실제 규칙으로 배포하지 않는다. 상위 `regressions.json`은 실제 원본 GLB·기존 제어기·형상/해시 보존 검사다. 실제 r160 브라우저의47종 렌더·개별 문/서랍·회전·배치 검수는 상위 `r160-live-review.json`, 새 UI 수동 검수는 이 폴더의 기록을 따른다.

현재 `physical_installation='needs_verification'`, `field_approved=false`, `appearance_accuracy_reviewed=false`다. 코드 검사 통과와 실제 현장 승인, 기존 외관 평가를 구분한다. Fusion/Blender로 모델을 다시 제작하거나 운영 사이트에 배포한 작업은 아니다.
