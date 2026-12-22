# 우리 집 정보 · 보유 가전 위치 · 설비 핀 · 연결 조건 판정

온보딩에서 공사 의향을 먼저 묻고, 편집기에서 지금 쓰는 가전과 콘센트·급수·배수 자리를 표시한 뒤, 배치안과 구매 창에서 제품마다
**공간 판정**과 **설비(전원·급배수) 판정**을 따로 보여 준다. 판정은 코드(`recommender/utility.py`)가 한다. 하우니·LLM은 계산하지 않는다.

코드: `services/recommender/recommender/utility.py` · `services/core/core/service_home.py` · `apps/web/js/homeinfo.js`
데이터: `data/catalog/utility_needs.json` · 테스트: `tests/unit/test_utility.py`, `tests/integration/test_home_utility.py`

## 저장 위치

집마다 `scene_state.home`:

```json
{ "pending": false,
  "profile": { "people": "2인", "remodel": "partial", "planned": [{"category": "dishwasher", "sku": "DUB61TBE"}],
               "spaces": { "kitchen": {"on": true, "sink": "keep", "utility": "consider"},
                           "living": {"on": true, "utility": "existing"}, "veranda": {...}, "other": {...} } },
  "owned": [ { "id": "own_001", "category": "refrigerator", "sku": null, "keep": true, "size_m": [0.91, 1.86, 0.72], "dims_known": false,
               "place": {"center_xz": [3.25, 0.48], "yaw_rad": 1.57, "wall_id": "w1", "precision": "exact", "approx_label": null, "source": "user",
                         "host_id": null, "zone_id": "z_001", "space": "kitchen"},
               "plan_place": null } ],
  "pins": [ { "pin_id": "pin_001", "kind": "power", "status": "existing", "source": "user", "xz": [0.75, 0.13], "wall_id": "w1",
              "height_m": 1.1, "route": null, "conn_checked": false, "for_id": null, "from_pin": null,
              "zone_id": "z_001", "space": "kitchen" } ] }
```

- 새 집은 `pending: true`로 만들고, 편집기를 처음 열 때 온보딩을 띄운다. 예전 집(`home` 없음)은 그대로 열리고 모든 값이 `unknown`(아직 모름).
- 싱크대 이동 의향(`sink`: keep·move·unknown)과 설비 공사 의향(`utility`: existing·consider·unknown)은 따로 저장한다.
  그래서 "싱크대 유지 + 콘센트 신설 고려"가 된다.
- 연결점 질문은 그 공간에 놓을 가전(보유·구매 예정)을 하나라도 골랐을 때만 묻는다. 고른 가전이 전원만 쓰면 "기존 콘센트를…",
  급수·배수가 필요한 가전이 있으면 "기존 전원·급배수 연결점을…"으로 묻는다. 어느 가전이 무엇을 쓰는지는 `GET /home`의
  `utility_needs`(utility_needs.json 그대로)와 `space_cats`(주방·베란다 가전 종류)로 화면이 고른다. 판정이 아니라 질문 문구만 바꾼다.
- 좌표·배관 길이·회로는 온보딩에서 묻지 않는다. 답하지 않으면 `unknown`.
- 주방 전체/벽 한 면은 편집기의 설계 범위일 뿐이라 profile을 바꾸지 않는다. 새 제품을 놓아도 온보딩을 다시 띄우지 않는다.
- 맞춤가구 배치안(벽면 흐름)을 열면 구매 예정 가전 중 모델을 고른 빌트인 냉장고·김치냉장고·식기세척기·인덕션이 가전 목록에 미리 담긴다.
  종류만 고른 건 그 종류 목록부터 연다. 범위(주방 전체/벽 한 면)를 바꿔도 목록은 남는다.
- 새 제품을 놓으면 편집기 오른쪽 '전원·급배수 연결'에 그 제품의 설비 판정 한 줄과 남은 확인 항목만 더해진다 (공기청정기만 있으면 '전원 연결').

## 놓을 때 바로 보이는 설비 경고

- 가전·싱크대(맞춤장 싱크대 `decor:cab_sink`, 싱크대 가구 `decor:sink`)를 놓거나 옮기면, 필요한 설비 핀이 제품 테두리 1 m(`NEAR_M`) 안에
  하나도 없을 때 `placement.utility_warn`에 경고 문장을 넣는다. 스캔한 욕조·변기·싱크대는 옮긴 것만 `scene_state.object_warn[id]`에.
  그대로 둔 스캔 설비는 이미 연결돼 있다고 보고 경고하지 않는다.
- 문장: "근처에 표시된 콘센트가 없어요. 영역·설비 창에서 찍어 두거나 현장에서 확인해 주세요" (급수·배수도 같은 꼴),
  신설·이설 후보만 있으면 "근처 ○○는 신설·이설 후보뿐이라 공사가 필요해요". 핀이 없다는 건 표시를 안 했다는 뜻이라 설비가 없다고
  단정하지 않는다. 추정 핀도 표시한 것으로 본다(남은 확인은 '전원·급배수 연결' 칸에서).
- 종류별로 필요한 것은 `utility_needs.json` 그대로: 싱크대·욕조·변기는 급수·배수(공식 연결 조건 자료가 없어 `complete: false`),
  식기세척기·세탁기류는 전원·급수·배수, 나머지 가전은 전원.
- 계산은 `recommender.utility.warn_lines`, 저장은 `Service._utility_sync`(배치 판정 `_rejudge_all` 끝과 핀을 바꿀 때마다).
  웹은 판정 카드에 '설비 확인' 줄을 보이고 새 경고가 생기면 한 번 알린다(`installflow.js`). MCP·하우니도 같은 배치 기록을 읽는다.

## 필요한 설비 핀이 없으면 설치 불가 (2026-12-22)

- 카탈로그 제품(가전)은 필요한 콘센트·급수·배수 중 하나라도 제품 테두리 1 m 안(또는 제품에 직접 이은 핀)에 표시된 핀이 없으면
  배치 판정을 `no_fit`(설치 불가)로 바꾼다. 이유는 `utility_missing`("근처에 ○○ 표시 없음", `kinds`에 빠진 설비).
  계산은 `recommender.utility.missing`, 저장은 `Service._utility_sync`.
- 신설·이설 후보 핀만 있으면 설치 불가로 하지 않는다(지금처럼 '공사 필요' 경고). 추정 핀은 표시한 것으로 본다.
- 꾸미기 싱크대·스캔 욕조·변기는 제품이 아니라 경고만 둔다.
- 공간 판정은 `placement.space_verdict`에 남긴다(설치 불가로 바꿨을 때만). 핀을 찍으면 이유를 떼고 이 값으로 되돌린다.
  자리·크기를 바꿔도 되는지 보는 코드(하우니 설계, 맞춤장 크기, 맞추기 옆 장 등)는 `Service.space_verdict(x)`를 본다.
- 끌어 옮기는 중 미리보기와 하우니가 자리를 찾을 때는 공간만 본다. 놓은 뒤 판정에서 설치 불가가 붙는다.
- `_rejudge_all`에서 실측·구매 단계(`_measure_sync`)보다 먼저 돌아서 설치 불가면 단계가 '배치 보류'가 된다.
- 테스트(`tests/conftest.py`)는 핀 없는 시험 집에서 공간 판정을 보려고 `UTILITY_PIN_BLOCK=0`으로 끈다. 켜고 보는 테스트는 `test_home_utility.py`의 `pin_block`.

## 보유 가전

- 목록(종류 필수, 모델 선택)과 도면 위 위치(`place`)를 따로 둔다. 위치를 모르면 `place: null` → 화면에 "위치 미확인", 자동으로 놓지 않는다.
- 모델을 모르면 그 종류 카탈로그 치수의 가운데 값으로 그린다(`dims_known: false`, "치수 미확인").
- 기존 위치(`place`)와 새 설계 위치(`plan_place`)는 따로 저장한다.
- `precision: approx` + `approx_label`("냉장고장 왼쪽 칸")은 대략 위치, `exact`는 표시한 위치. 출처는 user·measured·floorplan·scan.
- 2D 창에서 놓은 가구(장·수납장) 안을 누르면 그 가구 칸에 넣는다(`host_id`, 가구 방향을 따르고 가구 폭 안에서 가전 폭만큼 칸을 잡는다).
  가구 칸에 넣은 '유지' 가전은 그 칸을 빈 칸으로 보지 않는다 (같은 자리에 새 빌트인을 놓으면 겹침).
- 위치에는 영역·공간도 남긴다(`zone_id`, `space`): 그린 영역 안이면 그 영역과 용도, 아니면 직접 고른 공간, 둘 다 없으면 null(공간 미확인).
- 모델을 알면 3D에 그 LG 모델로 그리고(없으면 회색 상자) 이름표는 '보유 OO'. 판정 틈에는 그 모델의 공식 옆 여유(clearance_mm.side)를 쓴다.
- 스캔에서 찾은 냉장고·식기세척기 등은 후보로만 보여 주고, 사용자가 "이 가전이 우리 집 OO예요"를 눌러야 위치가 된다.
- `keep: true`(현재 위치 유지, 기본값) + 위치가 있으면 장애물이 된다: 다른 제품 판정(`_others`)에서 겹침(`overlaps_placement`),
  벽면 배치안(`_wall_things`)에서 그 구간을 비운다. 자동 배치는 옮기거나 지우지 않는다.
- `keep: false`(이동 가능)면 막지 않고, 겹치는 배치안·제품에 "기존 OO를 옮겨야 해요"를 붙인다.
- 위치를 모르는 주방 가전이 있으면 그 공간 배치안에 "기존 가전 위치 확인 필요"를 붙인다. 다른 공간은 막지 않는다.
- 보유 가전은 구매 합계·구매 목록에 넣지 않는다 (놓은 LG 제품이 아니라 `home.owned`에만 있다).

## 설비 핀

| 필드 | 값 |
| --- | --- |
| kind | power(콘센트) · water(급수) · drain(배수). 급수와 배수는 따로 |
| status | existing(기존 위치 확인) · estimated(기존 위치 추정) · candidate(신설·이설 후보) |
| source | user · user_confirmed · measured · floorplan · scan · estimate |
| conn_checked | 연결 조건(회로·접지 / 수전 / 배수구)을 직접 확인했는지. 위치 확인과 따로 |
| route.length_m | 직접 잰 실제 호스·배관 경로 길이 (선택) |
| from_pin | 이설 후보가 옮겨 갈 원래 핀. 원래 핀은 그대로 남고, 후보가 있으면 원래 핀을 지울 수 없다 |
| zone_id · space | 찍은 자리의 영역·공간 (위와 같은 규칙). 옮기면 다시 정한다 |

상태 규칙 (서버가 422로 막는다):
- candidate는 어떤 경우에도 existing·estimated로 못 바꾼다. 기존 설비도 candidate로 못 바꾼다 (새 후보 핀을 따로 찍는다).
- source=estimate(앱 추정)는 existing으로 만들 수도, 바꿀 수도 없다.
- 그 밖의 estimated → existing은 `confirm: true`(직접 확인)일 때만, 출처는 `user_confirmed`로 바뀐다.

## 연결 조건 판정 (`utility.judge`)

제품마다 필요한 설비(`utility_needs.json`): 공기청정기·TV 등 플러그형은 전원만, 식기세척기·세탁기는 전원·급수·배수,
얼음정수기 냉장고(이름에 '정수기')는 급수 추가, 인덕션·오븐은 전원(전용 회로 공식 값 없음).

항목: 설비마다 `{kind}_loc`(위치)와 `{kind}_cond`(연결 조건), 식기세척기는 `hose_water`·`hose_drain`(호스 경로)도.
상태는 met(충족) · unmet(미충족) · site(현장 확인 필요) · na(해당 없음, 집계에서 뺀다).

- 이 제품에 쓰는 핀: 직접 이은 핀(`for_id`) → 없으면 제품 테두리 1 m 안(앱 짐작, 공식 값 아님)에서 기존 확인 > 추정 > 후보 순.
- 위치: existing → met, estimated → site, candidate → unmet(공사 필요), 없음 → site(미확인).
- 연결 조건: 핀 하나 찍었다고 통과하지 않는다. candidate → unmet, `conn_checked` 없으면 site,
  확인했어도 공식 기준이 모자라면 site("공식 기준 추가 확인 필요"), 그래야 met.
- 호스: 실제 경로 길이를 안 넣었으면 site(직선거리로는 판정하지 않는다). 공식 호스 길이가 없으면 site. 있을 때만 비교.
  식기세척기 handoff 자료(`installation.py`)는 모델별 호스 길이가 None이라 지금은 항상 site.
- 요약: 필수 목록이 공식 자료로 다 정해진 제품만 "필수 N항목 중 M항목 확인 완료". 아니면 비율 없이 "공식 기준 추가 확인 필요"와 빠진 값.
  "성공 확률"·%는 쓰지 않는다.
- 안 종류(`plan_kind`): 후보 핀을 쓰면 work(별도 공사 검토안: 콘센트·회로 추가 / 콘센트 이설 / 급배수관 신설 / 급배수관 이설),
  입력한 실제 호스 경로가 공식 호스 길이보다 길면 work(호스 연결·연장, `hose_extend`). 공식 호스 길이가 없으면 연장이라고도 하지 않는다.
  공사 묶음(`WORK_GROUP`): 호스 / 급배수 / 싱크대 / 콘센트는 서로 다른 공사로 적는다.
  필요한 설비가 다 기존이면 existing(기존 설비 활용안), 아니면 unknown(설비 확인 필요). "공사 고려 중"이나 "같은 주방"만으로 공사가 된다고 보지 않는다.
- 한 줄: `공간 판정 · 설비 판정` (예: "공간 배치 가능 · 급배수 확인 필요", "공간 배치 가능 · 콘센트·급배수 공사 필요",
  "공간 배치 가능 · 호스 연결·연장 검토 필요").
- 그 공간 `utility: existing`(그대로 사용)을 고른 집은 work 안을 기본 추천에서 뺀다 (`default_hidden`, 배치안은 `work_plans`로 따로).
- 제품·핀을 옮기면 `/utility-check`가 매번 새로 계산한다 (저장된 결과를 쓰지 않는다).

## 배치안 (`assembly_plans`)

후보마다 `notes`에 "기존 설비 활용안: …" / "별도 공사 검토안: …" / "설비 확인 필요: …"와 "기존 가전 위치 확인 필요: …"를 붙인다.
가전마다 "식기세척기: 공간 배치 가능 · 급배수 확인 필요"처럼 공간 판정과 설비 판정을 한 줄씩 더 붙인다.
스캔한 싱크대에서 1 m 넘게 떨어진 싱크 자리는 "싱크대 위치 변경"(공사)으로 본다. 유지 가전과 겹치는 안은 빼고 `blocked_by_owned`로 센다.

## 구매 창

고정 문구("모두 설치할 수 있는 자리예요")를 없앴다. 제품마다 공간 판정·연결 조건·남은 항목을 펼쳐 보고, "설치 전 확인 목록 복사"로 텍스트를 가져간다.
공기청정기만 놓으면 콘센트 두 항목만 나온다. 방문 설치 상담 요청은 HouseTwin 기사 화면에만 남고 LG전자 상담 접수와는 연결되어 있지 않다 (화면에도 그렇게 적는다).

## 공식 자료가 없어 '확인 필요'로 남는 것

- 식기세척기: 모델별 급수·배수 호스 길이, 배수 높이 (handoff 자료 값 None, FAQ의 연장 호스 안내만 있음)
- 인덕션: 차단기 용량·전용 회로 (설치 자료 `power.circuit_breaker` null), 콘센트 위치
- 오븐: 전용 회로·차단기 용량 · 세탁기·워시타워·워시콤보: 모델별 호스 길이(워시타워는 전용 회로도) · 건조기: 배수 연결 필요 여부
- 정수기·얼음정수기 냉장고: 모델별 급수 연결·배수 필요 여부 · 에어컨: 실외기 배관·전용 회로 (범위 밖)
