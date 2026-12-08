# DU 식기세척기 문 앞 확보량과 동선

기준 코드: 1dd3a46. 확인일: 2026-12-07.

## 제조사 근거

- LG 공식 설치가이드는 DU*를 빌트인 전용 일반 걸레받이용으로 명시하고, 같은 절의 도어 오픈 공간을 제품 앞면부터590mm로 표시한다.
  https://www.lge.co.kr/story/user-guide/dishwashers-install-guide
- DUE5BGL2E 공식 제품 페이지의 본체는598×815×567mm다. 기존 제품 치수는 변경하지 않는다.
  https://www.lge.co.kr/product/dishwashers/due5bgl2e
- 공식 모델 지원 페이지가 연결하는 MFL71959118 설명서는 DUE5 계열을 명시한다. 문 개방 각도와 래크 인출량의 공식 수치는 이번에 확보하지 못했다.
  https://www.lge.co.kr/support/product-DUE5BGL2E
  https://gscs-b2c.lge.com/open/downloadFile?fileId=PcDVhXACRZY2uBxQHWYECQ

590mm는 문 열림 확보량이다. 사람의 통행·작업 공간이나 래크 인출량을 포함한 숫자가 아니다.
rig에 기록된90도·래크490/430/400mm는 시각화 추정이며 이 설치 규칙에 사용하지 않는다.

`dw-builtin-du`의 명시적인 `applies_to` 목록을 유지하고 `door_front`에 별도 출처·확인일·기준면을 추가했다.
유사 SKU나 DU 접두사만으로 적용 범위를 넓히지 않는다. 기존 폭·높이·깊이와 그 확인일도 변경하지 않았다.

## 공개 순수 함수

```python
from recommender.door_clearance import door_front_requirement, door_front_context

prod = service.catalog.get(app["sku"])
rule = service.cab_rules.get(app["sku"])
required = door_front_requirement(prod, rule)
# {mm: 590 | None, confirmed: bool, source: {rule_id,url,title,checked_at,reference_plane,...} | None}

context = door_front_context(app, obstacles, exclude_ids={cab["placement_id"]})
# {front: [{id,label,dist_mm},...], front_checked: bool}
```

I/O는 호출자에게 있다. product는 Product 또는 `{sku,category}`이고 rule은 exact SKU 조회 결과다.
source가 공식 자료로 확인되지 않거나 확인일·URL·기준면이 없으면 mm=None, confirmed=False다.
기존 schema2 식세기 규칙도 그 SKU에 연결된 자체 guide 출처만 사용한다.

obstacles는 실제 placement 형식 또는 `{id,label,poly:[[x,z],...],y0,y1}`다. 단위는 m이며 결과 거리만mm다.
호출자는 숨기지 않은 실제 벽·스캔 물체·배치를 모두 포함한다. 제품 자신과 on/in_cab 호스트는 기본 제외한다.
전면은 `(cos(yaw),sin(yaw))`, 폭 축은 `(sin(yaw),-cos(yaw))`다. 장애물 다각형을 실제 제품 폭의 전면 strip으로 잘라 가장 가까운 거리를 구한다.
중심점이나 회전 상자의 AABB만 비교하지 않는다. geometry가 빠진 장애물이 있으면 front_checked=False로 남긴다.

`CabinetMixin._cab_front_context`는 현재 scene의 배치에 `core.kitchen_area.foot`을 적용하고,
자기 장·자기 가전만 제외한다. 다른 장에 끼워진 가전도 장애물로 남긴다.
Room 벽은 실제 문·창 개구부의 s/y 구간을 차감한 solid로 전달하고 숨긴 벽·스캔은 제외한다.
RoomObject의 yaw는 폭 축 방향이므로 기존 `pose.rect`를 사용한다. 이를 가전의 전면 yaw로 해석하면 90도 어긋난다.
이 계산에 Room이 없거나 벽 높이를 확인할 수 없으면 전면 검사를 확정하지 않는다.

legacy `cabinet_fit.judge`에는 기존 neighbours 값과 context를 합쳐 전달한다.
공식590mm보다 작은 알려진 전면 거리는 다른 미확인 항목이 있어도 blocked/no_fit다.
장면 문맥 또는 공식 출처가 없으면 check이며, 폭·높이·깊이만 맞는다는 이유로 전면까지 적합 처리하지 않는다.
확인된 빈 장애물 목록은 계산상 문 앞이 비어 있다는 의미다. 현장 설치 승인이나 사람 통행 충족을 뜻하지 않는다.

ROOT 동선 입력은 `{placement,projection_m,source,confirmed}`다. projection_m은 confirmed일 때에만mm/1000으로 만들고 열린 문 장애물·사람 폭·작업 지점의 실제 경로를 별도로 계산한다.

## TDD 기록

- RED `06ccbd1`: 새 단위20개 실패와 실제 API1개 실패(door_front 누락)를 확인했다.
- 추가 RED `e91fa3f`: 공식 출처 종류·잘못된 규칙 형식·불완전 장애물 높이에서4실패/1통과를 확인했다.
- 단위 GREEN: 신규25개+기존 cabinet_fit14개,39 passed. 새 door_clearance113 statements,100% line coverage.
- 관련 기존 cabinet/bay/envelope/kitchen_install까지 확장한 단위6파일은138 passed in4.32s였다.
- 추가 RED `5f7df92`: 실제 벽 개구부·스캔·다른 hosted 가전 수집 테스트 6개 실패를 확인했다.
- core hook을 연결한 단위 45개는 모두 통과했고, 새 helper 147 statements의 line coverage는 98%였다.
- 실제 API + 기존 cabinet/bay API 19개가 통과했다. 전면 100mm 장애물은 blocked이며 장 회전 후 재판정한다.
  같은 DUE5BGL2E 한 대와 본체 치수 598×815×567mm 및 host-child yaw 동기화를 확인했다.
- core 연결 뒤 cabinet/bay/envelope, cooktop/kitchen_install, 주방 설계 계약·설치 adapter·가구 Room API를 묶어
  214 passed in 130.14s를 확인했다. 이 실행에서도 새 helper의 line coverage는 98%였다.
- `py_compile`, `git diff --check`, Graphify code-only extract와 no-label cluster 갱신을 완료했다.
  환경 파일은 읽거나 수정하지 않았으며 그래프 산출물은 커밋하지 않는다. 전체 통합 회귀는 ROOT에서 이어서 수행한다.
- service_cabinet 소유권을 명시적으로 재배정받아 legacy `_cab_judge` 호출과 scene 수집을 함께 연결했다.
- 실제 키는 테스트 runner에서 빈 값으로 시작한다. 환경 파일·가전 치수·모델 수량·renderer·yaw 생산 코드는 변경하지 않았다.
