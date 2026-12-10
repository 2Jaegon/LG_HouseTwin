# 가구장 내부 수용과 여유공간 자동 배치 — 2026-12-10

`cabinet-placement.mjs`의 `planCabinetPlacement(rig, contract, input)`을 설치 장면의 계획 진입점으로 사용한다. 기존 공식 수치 계약과 `planInstallation`의 정적 계산을 보존하고, 원본 GLB를 축소하지 않는다.

- 새 장: 선택한 모델·설치 프로필의 공식 이격/설치 치수로 정적 안을 계산한 뒤, 기본값 `auto_open_space:true`로 추정 개폐 외피의 추가 공간을 반영한다. 자동 반영은 시각화 공간안이다. 실제 방에서 제안한 장 폭·높이·깊이를 확보할 수 있는지와 실물 경첩·환기 경로는 확인 필요다.
- 기존 장: 입력 내측 치수를 유지한다. 제품 전체 외형과 선택 공식 이격을 적용한 보수적 설계값보다 작은 축이 있으면 `cabinet_fit.placement_blocked:true`, `placement:null`로 자동 배치를 중단한다. 실패 후보 위치는 `candidate_placement`에만 보존하고 화면에 제품을 억지로 끼워 넣지 않는다.
- 전면 돌출: 기본값은 허용하지 않는다. `allow_front_protrusion:true`는 별도 돌출안 시각화 선택이며, 가구장 내부 완전 수용/현장 적합 통과가 아니다. 통로·인접 가구·흡배기·급수·전기·유지보수 경로를 다시 확인한다. 공사 허용만으로 통과시키지 않는다.
- 데이터 누락: 공식 이격/외형/설치 적용 근거/방향이 부족하면 기존 보류 상태를 유지한다. 비교 축마다 `required_mm`, `available_mm`, `missing_axes`를 반환한다. 추가4종의 미확인 방열값을 다른 모델에서 복사하지 않는다.

가구장 그룹을 연결한 guarded rig는 움직이는 도중 접촉을 제한한다. `cabinet_fit.static_space_state:'met'`은 닫힘 외형과 확인된 정적 설계값의 비교이며, 문 전체 경로·통풍 성능·실제 설치 승인이 아니다. `physical_installation`과 `real_motion`은 계속 `needs_verification`이다. 공식 상부 최대각과 미확인 냉동문/매직스페이스/인출량의 임시 표시도 그대로다.

G646GBB031은 [LG 공식 설치가이드](https://www.lge.co.kr/story/setup-guide/refrigerator-installation-guide)의 G646 단독 도해와 [공식 제품 페이지](https://www.lge.co.kr/product/refrigerators/g646gbb031)를 다시 열어 확인했다. 보존한 전면·상면 도해는 `installation-20261204/references/drawings/G646_01.png`, `G646_02.png`이다. 도해의 도어부911mm/장919mm와 보존된 전체 외형914mm의 기준면 차이를 지우지 않는다. 예를 들어 모델 전체 외형과 좌우 이격을 함께 보존한922mm 정적 설계값은 LG 공식 최소 장 폭을919→922mm로 개정했다는 뜻이 아니다. 실물 적용은 기존 조건·기준면 확인을 유지한다.

51종 실제 GLB/r160 로더 검사3,760개 통과: 기본 좁은 예시 장 보호, 새 장 자동 공간안의 설정된 최대 자세, 기존 장 불변, 부족한 축 차단, 전면 돌출 기본 차단, 돌출안 선택 시에도 현장 확인 필요 유지. 실제 GUI 증거와 전체 일괄 완료 여부는 `browser-review.json`을 우선한다. 이전 부분 검수 기록과 새 일괄 검수 결과를 섞어 완료로 보고하지 않는다.
