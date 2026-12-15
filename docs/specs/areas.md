# 영역 (주방·거실·침실·베란다…)

집 안을 용도별로 나눈 다각형. 배치하기(`POST /auto-place`)가 물건을 어울리는 곳에 놓을 때 쓴다.

코드: `services/recommender/recommender/areas.py`(규칙) · `core/service.py`(`_areas`, `_auto_spot_in`, `zones_from_rooms`) · `apps/web/js/homeinfo.js`(영역 도구) · `apps/web/js/areas.js`
테스트: `tests/unit/test_areas.py` · `tests/integration/test_area_place.py` · `tests/web/areas.test.mjs` · e2e `tests/e2e/area_zones.js`

## 용도

kitchen 주방 · dining 식당 · living 거실 · bedroom 침실 · room 방 · dressroom 드레스룸 · bathroom 욕실 · utility 다용도실 · laundry 세탁실 · entrance 현관 · veranda 베란다 · other 기타.
세분한 용도는 자리 찾기·벽면 세트에서 큰 용도로도 본다 (`PARENT`): 방·드레스룸 → 침실, 식당 → 주방, 세탁실 → 다용도실. 욕실은 따로 보는 큰 용도가 없다.
도면 방 이름은 `purposes_of_name`이 용도로 바꾼다 (발코니·테라스 → 베란다, 부엌·식당 → 주방, 침실·안방 → 침실, 그 밖의 '방' → 방, 욕실·화장실 → 욕실, 드레스룸·파우더 → 드레스룸, 창고·팬트리 → 기타).

## 배치하기가 자리를 찾는 차례

1. 그 물건이 맞는 용도의 영역 안 (가전은 카탈로그 `zone_fit`, 꾸미기 가구는 `DECOR_USE`). 세탁기류(`utility`)는 베란다도 맞는 곳.
2. 없거나 자리가 없으면 다른 용도 영역을 피해서.
3. 그래도 없으면 베란다·현관만 피해서, 마지막으로 집 어디든.
   벽·문·창·칸막이는 영역을 보지 않는다. 조명·수납장처럼 어디든 어울리는 것은 베란다·현관만 피한다.

영역을 하나도 안 그린 집은 벽으로 닫힌 방(`GET /rooms`) 이름을 영역처럼 쓴다. 방이 하나뿐이면 영역 없이 찾는다.

응답의 `area`: `{kind: in|avoid|side|any, name, missed}`. `missed`는 맞는 영역이 있었는데 자리가 없을 때 그 영역 이름.
화면 알림: in → "주방에 놓았어요", missed → "주방 영역에 자리가 없어 다른 곳에 놓았어요", 그 밖은 예전 문구.

## 그리기

- 편집기 '영역·설비' 창과, 처음 집을 만들 때 벽 확인 바로 다음 창(설문 전, 스캔만 올려도 뜸)에서 같은 도구를 쓴다.
  처음 만들 때는 '건너뛰기'·'다 했어요'가 있고, 영역이 없으면 도면 방 이름으로 미리 채운다 (`POST /zones/from-rooms`, 영역이 이미 있으면 아무것도 안 함).
- 창 위쪽 탭(영역·배수·급수·콘센트·기존 가전)으로 무엇을 표시할지 고른다. 영역 탭은 오른쪽에 용도 칩이 늘 보이고, 칩을 누르면 그 용도로 그리기가 켜진다. 꼭짓점을 차례로 누르고 첫 점을 다시 누르면 닫힌다. 영역을 고르면 같은 칩으로 용도를 바꾸고, 이름을 고치고 지운다.
- 편집기에서는 본 화면 3D와 평면도 어느 쪽을 눌러도 같다 (`remodel.js` `homeDock`, 평면도 그림은 `homeinfo.js` `homeEditSvg`). 켠 동안 벽·문·창·가구는 고르거나 끌 수 없다. 벽 면을 누르면 그 면에, 카메라 쪽 비치는 벽을 누르면 그 너머 바닥에 찍힌다.
- 주방 영역은 방 밖이거나 너무 작으면 서버가 거절한다 (`core/kitchen_area.py`).
