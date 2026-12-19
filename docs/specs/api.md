# REST API 스펙

코드: `services/api/api/main.py` · 오류: 404 없음 / 422 입력 오류 (`{"detail": "..."}`)

| 메서드 | 경로 | 기능 (기획 F#) |
|--------|------|------|
| GET | `/api/health` | Blender 경로, 카탈로그 수(가상 데이터 수) |
| POST | `/api/requests` | 상담 요청 F1 (목업) `{name, contact, address, preferred_at}` |
| GET | `/api/requests` | 요청 목록 (승인된 기사·관리자만) |
| POST | `/api/auth/signup` | 회원가입 `{email, password, name, role: customer\|technician, phone?, center?, employee_no?}` → `{token, user}` |
| POST | `/api/auth/login` | 로그인 `{email, password}` → `{token, user}` |
| POST | `/api/auth/logout` | 로그아웃 (토큰 폐기) |
| GET | `/api/auth/me` | 내 계정 |
| GET | `/api/me/projects` | 내 집(고객) · 맡은 집(기사) |
| GET·PATCH | `/api/admin/technicians[/{uid}]` | 기사 목록 · 상태 바꾸기 `{status}` (관리자) |
| POST | `/api/projects/{pid}/claim` | 로그인 전에 꾸민 집 가져오기 `{share_token}` |
| GET·POST | `/api/projects/{pid}/saves` | 저장본 목록 · 저장 `{kind: manual\|auto, label?, save_id?}` (save_id가 있으면 그 저장본에 덮어쓰기) |
| POST | `/api/projects/{pid}/saves/{sid}/restore` | 저장본으로 되돌리기 |
| DELETE | `/api/projects/{pid}/saves/{sid}` | 저장본 지우기 |

계정·저장 규칙은 [accounts.md](accounts.md).
| POST | `/api/projects` | 스캔 업로드 F2·F4 (multipart `file`, `request_id?`, `scanned_by=technician|customer`) → 프로젝트 + `customer_url` |
| GET | `/api/projects`, `/api/projects/{pid}` | 프로젝트 |
| GET | `/api/projects/{pid}/version` | 상태 버전 (웹 폴링, 채팅 동기화) |
| GET | `/api/projects/{pid}/room` | room.json. 화면용으로 `closet_fronts`(붙박이장 앞면 구멍)와 `object_homes`(가구의 처음 자리 `{center_xz, yaw_rad}`)를 더한다 |
| PUT/DELETE | `/api/projects/{pid}/walls/{wid}/measured` | 실측 보정 F3 `{length_m?, height_m?, depth_m?}` — scanned 보존 |
| GET/POST | `/api/projects/{pid}/zones` | 영역 F5 `{purpose, polygon_m, wall_ids?, name?}` |
| PATCH/DELETE | `/api/projects/{pid}/zones/{zid}` | 영역 수정·삭제 |
| PUT | `/api/projects/{pid}/style` | 스타일 F6 `{prompt?, palette?, materials?, zone_id?}` |
| POST | `/api/projects/{pid}/style/ai` | 말로 꾸미기 `{prompt, zone_id?, apply_finishes?}` → 스타일 저장 + 벽지·바닥재 추천·적용 (`finishes.md`). 제품 조건을 말하면 `products`에 맞는 제품도 (아래 "대화로 제품 찾기") |
| GET | `/api/finishes` | 2026 트렌드 실제 벽지·바닥재 목록 |
| POST | `/api/projects/{pid}/finishes` | 벽지·바닥재 적용 `{finish_id, tone?}` |
| POST | `/api/projects/{pid}/materials` | 재질 F7 `{target, hex_color, finish?, wall_id?}` |
| POST/DELETE | `/api/projects/{pid}/placements` | 배치 미리보기 `{zone_id, sku, color?}` |
| POST | `/api/projects/{pid}/render` | 렌더 PNG |
| GET | `/api/projects/{pid}/zones/{zid}/recommendations` | 추천 F8·F9 |
| GET | `/api/projects/{pid}/results` | 결과 화면 F10 일괄 |
| GET | `/api/projects/{pid}/files/{scene.glb|render.png|room.json}` | 산출물 |
| GET | `/api/catalog?category=&zone=&q=` | 카탈로그 |
| GET | `/api/catalog/families` | 같은 모델의 색만 다른 제품을 묶은 목록. 색마다 `price_krw`(LGE.COM 판매가, 모르면 null) |
| GET | `/api/catalog/find` | 조건으로 제품 찾기 (아래) |
| GET | `/api/projects/{pid}/find?zone_id=` | 같은 찾기를 우리 집 기준으로 (아래) |

- 상태는 `core.service.Service`가 SQLite(`storage/app.sqlite3`)와 `storage/projects/<pid>/`에 저장.
- 고객 링크 `/#/c/<pid>?t=<token>` (시연용, 실제 인증 아님).

## 조건으로 제품 찾기
추천 카드와 상세 필터(용량·색상·가격대)용. 판정·순서·이유 문장은 서버가 계산한다 (규칙: `fit-rules.md` "조건으로 찾기").

`GET /api/catalog/find` · `GET /api/projects/{pid}/find` 쿼리 (모두 선택)

| 이름 | 값 |
|---|---|
| `category` | refrigerator, kimchi_refrigerator … |
| `use` | 공간 용도 kitchen, living … |
| `install` | `built_in`(빌트인 핏 포함) \| `freestanding` |
| `capacity_min`, `capacity_max` | 용량 L |
| `color` | 화이트 \| 베이지 \| 실버·그레이 \| 블랙 \| 그린 \| 기타 |
| `price_min`, `price_max` | 원 |
| `space_w`, `space_h`, `space_d` | 설치 공간 mm. 넣은 축만 본다 |
| `fits_only` | true면 안 들어가는 제품을 뺀다 |
| `sort` | `recommended`(기본) \| `size` \| `price` |
| `limit` | 1~500 |
| `zone_id` | 프로젝트용만. 안 주면 제품 용도에 맞는 영역을 고른다 |

- 프로젝트용은 공간 치수를 안 넣으면 그려 둔 영역에 들어가는지로 판정한다(`fit.source: "zone"`). 치수를 넣으면 그 값이 먼저다(`"typed"`). 영역도 치수도 없으면 `fit: null`.
- 응답
```json
{"items": [{"product": {…카탈로그 제품…}, "family_id": "G646GBB031", "family_name": "…", "variants": 4, "thumb": "img/products/G646GBB031.webp",
            "color_group": "베이지", "reasons": ["폭 950 mm 공간에 들어가요 (여유 28 mm)", "용량 650 L"],
            "fit": {"verdict": "fit", "label": "적합", "source": "typed", "dims": {"width": {"available_mm": 950, "required_mm": 922, "slack_mm": 28, …}}, "notes": []}}],
 "total": 31,
 "facets": {"capacity": [{"label": "400L 이하", "max": 400, "count": 12}, {"label": "400~600L", "min": 400, "max": 600, "count": 20}, {"label": "600L 이상", "min": 600, "count": 85}],
            "color": [{"label": "화이트", "count": 30}, …],
            "price": {"min": 250000, "max": 10500000, "known": 117, "buckets": [{"label": "100만 원 이하", "max": 1000000, "count": 20}, …]}},
 "zone_id": null, "margins_mm": {"scanned": 30, "measured": 5}}
```
- 같은 모델의 색만 다른 제품은 가장 앞선 것 하나만 나온다(`variants` = 그 모델의 색 수). `total`은 모델 수.
- `facets`는 종류·용도·설치 방식까지만 반영하고 고른 용량·색상·가격은 반영하지 않는다(다른 값을 고를 수 있게). `facets.price`가 null이면 가격대 필터를 숨긴다.
- 예: 추천 카드 3개 `…/find?category=refrigerator&limit=3`, 600L 이상 베이지 300만 원 이하에 폭 950 `…/find?category=refrigerator&capacity_min=600&color=베이지&price_max=3000000&space_w=950`.

## 자유 배치
| 메서드 | 경로 | 설명 |
|---|---|---|
| POST | `/api/projects/{pid}/placements` | `{sku, center_xz, yaw_rad, snap, color}` 그 자리에 놓기. `zone_id`만 주면 예전처럼 영역 자동 배치 |
| POST | `/api/projects/{pid}/pose-check` | 저장 없이 판정만 (`placement_id`를 주면 그 배치는 장애물에서 뺌) |
| PATCH | `/api/projects/{pid}/placements/{plid}` | 옮기기·돌리기·색. 가구는 `hex`(`#RRGGBB`, `""`이면 원래 색)로 색을 바꾼다. LG 제품은 `hex`를 받지 않는다 |
| DELETE | `/api/projects/{pid}/placements/{plid}` | 빼기 |
| PUT | `/api/projects/{pid}/objects/{oid}/hidden` | `{hidden}` 기존 가구 치우기 |
| PUT | `/api/projects/{pid}/objects/{oid}/color` | `{hex}` 스캔한 가구 색 바꾸기 (`null`이면 원래 색) |
| GET | `/api/projects/{pid}/closets` | 도면 붙박이장마다 `{door, open, opens, handle, handles, fits, doors, doors_min, doors_max, front, metal, custom, parts}`. `parts`는 3D 부재, `custom`은 손님이 고른 적이 있는지 |
| PUT | `/api/projects/{pid}/closets` | `{designs: {oid: {door?, open?, handle?, doors?, front?, metal?} \| null}}` 장마다 디자인을 통째로 바꾼다. `null`이면 처음 모습. 하나라도 잘못되면 아무것도 안 바꾼다. 답은 GET과 같다 |
| GET | `/api/samples/{name}` | 샘플 스캔 (`apt_living_kitchen.usdz`, `studio_living.usdz`, `synthetic_room.usdz`, `ugscan_2026-11-18.usdz`) |
| PUT | `/api/projects/{pid}/openings/{oid}/hidden` | 스캔·도면에서 읽은 문·창 없애기·되돌리기 (`{hidden}`). 잘못 읽은 문도 지운다 |
| PUT | `/api/projects/{pid}/openings/{oid}/hang` | `{hinge: start·end·both, swing: left·right}` 여닫이문 여는 쪽 정하기. 경첩은 벽 start 쪽 끝·end 쪽 끝·양쪽, 열리는 쪽은 벽 start→end 방향의 왼쪽·오른쪽. 창·미닫이문은 422. 도면을 맞춘 스캔 집은 도면 좌표로 적어 두었다가 도면을 다시 맞춰도 그대로 단다. 편집기에서 문을 누르면 나오는 '안팎 바꾸기'·'경첩 바꾸기' |
| GET | `/api/projects/{pid}/placements/{plid}/alternatives?limit=3` | 불가·조건부 제품의 대안 추천 (저장 안 함). `status`: `recommend`·`not_needed`(적합)·`need_info`(판정 불가). 규칙은 fit-rules.md "대안 추천" |
| POST | `/api/projects/{pid}/placements/{plid}/alternatives/apply` | `{sku}` 추천한 제품으로 바꿔 같은 자리에 놓기. 자리는 서버가 다시 계산하고, 추천 목록에 없는 제품은 422 |

## 도면 (선택)
| 메서드 | 경로 | 설명 |
|---|---|---|
| POST | `/api/projects/{pid}/floorplan` | multipart `file` (PNG·JPG·JFIF·WEBP·PDF, 웹은 그림 전체를 받아 올릴 때 jpg 등으로 맞춘다). 스캔한 집이면 도면을 읽어 스캔한 곳을 찾고(`floorplan.place`) 겹친 벽 길이를 맞춘다(`floorplan.applied`) → 201 프로젝트 |
| GET | `/api/projects/{pid}/floorplan/place` | '도면에 맞추기' 화면용: `scan`·`scan_openings`(맞추기 전 스캔 벽·문·창), `plan.walls`·`plan.openings`(도면 집 m, 문·창은 `{type, a, b}` 선분), `image`(도면 m → 그림 px: `px = o + x·px_per_m`), `place`, `scale_from`, `applied`, `match`(치수가 적힌 도면에서 찾은 결과: 상태 `found`·`unsure`·`ambiguous`·`none`과 후보, [plan-match.md](plan-match.md). 치수 없는 도면은 `null`). 스캔한 집에 도면이 없으면 404 |
| PUT | `/api/projects/{pid}/floorplan/place` | `{rot_deg, scale, tx, ty}` 사람이 놓은 자리, 또는 `{auto: true}` 코드가 다시 찾기 → 그 자리로 벽 길이·벽선·문·창을 다시 맞춘 프로젝트 (`floorplan.applied`에 바꾼 벽·문·창·새로 단 문·창 수) |
| POST | `/api/projects/{pid}/floorplan/search` | `{at: [x, y], radius_m?}` 도면에서 사람이 짚은 점(도면 집 m) 둘레만 스캔 자리를 다시 찾는다 (반경 기본 2 m, 0.5 ~ 5). 확정(`found`)이면 그 자리로 합치고, 아니면 3D는 그대로 두고 후보만 `floorplan.match`에 적는다 → 프로젝트. 치수 없는 도면은 422 |
| DELETE | `/api/projects/{pid}/floorplan` | 도면 삭제. 도면으로 맞춘 벽·문·창은 스캔 그대로 돌아간다 |
| GET | `/api/projects/{pid}/files/floorplan` | 도면 파일 |

실측 `PUT /api/projects/{pid}/walls/{wid}/measured`의 `by`는 `technician` 또는 `customer`. 고객도 직접 넣을 수 있다.

## 벽 확인 (2026-12-08)

도면이 있으면 3D를 보여 주기 전에 고객이 2D에서 잘못 읽힌 벽을 지우고 빠진 벽을 그린다 (`apps/web/js/wallcheck.js`). 숨기기(`walls/{wid}/hidden`)와 달리 `room.json`에서 실제로 지우고 더한다.

| 메서드 | 경로 | 설명 |
|---|---|---|
| GET | `/api/projects/{pid}/walls/check` | `needed`(벽이 도면에서 온 집: 도면만 올린 집, 도면 구조를 맞춘 스캔 집), `walls[]`(`id, start, end, thickness_m, height_m`), `openings[]`, `labels[]`, `turn_deg`(도면 방향으로 돌려 보일 각도), `image`(`{w, h, matrix}`: 도면 그림 px → 집 m, PDF면 null). 스캔만 올린 집은 `needed: false` |
| PUT | `/api/projects/{pid}/walls` | `{remove: [wall_id], add: [{start: [x, z], end: [x, z], openings?: [{type, offset_m, width_m}]}], openings?: [{wall_id, type, offset_m, width_m}], remove_openings?: [opening_id]}` 한 번에 저장하고 3D를 다시 만든다 → `{removed, added, openings_added, version}`. 바뀐 게 없으면 아무것도 안 한다 |

- 집을 만든 뒤에는 첫 맞추기 안내 카드의 '벽 수정'으로 이 화면을 연다 (도면으로 만든 벽이 있는 집만). 평소에는 편집기 '벽 고치기'로 본 화면 3D·평면도에서 바로 고친다.
- 문·창 넣기: `type`은 `door`·`window`, 폭 0.4 ~ 6 m. 문은 높이 2.1 m(천장보다 5 cm 낮게까지), 창은 바닥에서 0.9 m 위 1.2 m. 벽 끝을 넘으면 안으로 들이고, 닿는 벽·옆 문을 비켜 조금 옮긴다. 자리가 없거나 같은 저장에서 지우는 벽이면 422. `openings[].id`로 읽힌 문·창을 뺀다.

- 지운 벽의 문·창도 지우고, 그 벽을 가리키던 숨긴 벽·벽 색·벽 재질·영역·놓은 제품의 `wall_id`를 정리한다.
- 새 벽의 두께·높이는 옆 벽을 따른다: 이어 그린 벽은 그 벽 그대로, 아니면 닿는 벽 가운데 가장 얇은 두께와 가장 높은 높이.
- 새 벽은 20 cm 이상, 집 테두리에서 3 m 안. 남는 벽이 3장보다 적으면 422. 스캔이 잰 벽만 있는 집은 422.
- 고객 링크 문지기(`X-Share-Token`)를 지킨다.
- 스캔 + 도면 집은 고친 것을 도면 좌표로 `floorplan.wall_edits`에 적어 두고(넣은 문·창은 `doors`, 뺀 것은 `no_doors`), 도면을 다시 맞춰도(`floorplan/place`) 다시 적용한다. 도면을 빼거나 새로 올리면 없어진다.

## 살아 보기 (참고용 근사, `services/sim`)
| 메서드 | 경로 | 설명 |
|---|---|---|
| GET | `/api/regions` | 시·도 대표 위도·경도 |
| PUT | `/api/projects/{pid}/site` | `{north_deg, region}` |
| GET | `/api/projects/{pid}/sim/daylight?date=YYYY-MM-DD&time=HH:MM` | 해 위치, 그 시각 볕 드는 사각형, 하루 직사 시간 격자(0.25 m), 제품 자리 값, 가정 |
| PUT | `/api/projects/{pid}/router` | `{center_xz, band: "5" \| "2.4"}` |
| GET | `/api/projects/{pid}/sim/wifi?band=` | 신호 격자(dBm), 비율, 영역별, 가정 |
| GET | `/api/projects/{pid}/sim/wifi/best?band=` | 가장 약한 곳이 제일 센 공유기 자리 |
| PUT | `/api/projects/{pid}/router` | 공유기 자리·`band`(2.4/5/6)·`yaw_rad`·`channel_mhz`(20/40/80/160)·`enclosure`(open/cabinet/metal). 안 준 설정은 그대로 |
| PUT | `/api/projects/{pid}/walls/{wid}/material` | 와이파이 계산용 벽 재질 (`null`이면 추정으로) → `scene_state.wall_materials` |
| PUT/DELETE | `/api/projects/{pid}/marks/{sink\|entrance}` | 싱크·현관 위치 |
| GET | `/api/projects/{pid}/sim/flow` | 현관 → 제품 앞(정면 0.35 m) 경로, 길이, 가장 좁은 폭, 좁은 점, 작업 삼각형 |

## 대화로 제품 찾기
말로 꾸미기(`POST /api/projects/{pid}/style/ai`)에 제품 조건을 적으면 같은 응답의 `products`에 맞는 제품이 온다. 따로 부르는 추천 API는 없다.

예: "600L 이상 베이지 냉장고, 폭 950 안에 들어가는 걸로, 300만 원 이하"

- AI(또는 키가 없을 때 규칙)는 말을 조건으로 옮기기만 한다 (`core/ai_products.py`). 읽는 조건: 종류, 빌트인/일반형, 용량(L), 색 묶음, 가격(원), 놓을 자리 폭·높이·깊이(mm), 정렬.
- 고르고 줄 세우는 건 "조건으로 제품 찾기"와 같은 코드다 (`Service.find`). 놓을 자리 치수를 말했으면 거기 들어가는 것만, 말하지 않았으면 그려 둔 영역 기준으로 판정한다.
- 제품만 물었으면 벽지·바닥재와 저장된 스타일은 그대로 두고 `applied = {}`, `finishes = {wall: [], floor: []}`, `summary = products.message`.
- 분위기와 제품을 같이 말하면 둘 다 한다. 분위기만 말하면 `products = null`.

```
products: {
  engine,            // claude | openai | rules
  conditions,        // 말에서 읽은 조건만. 예: {category, capacity_min, color, space_w, price_max}
  sort,              // recommended | size | price
  items,             // 최대 5개. /find의 items와 같은 모양 (product, fit, reasons, color_group, family_id, thumb …)
  total,             // 조건에 맞는 전체 수 (같은 모델의 색은 하나로)
  zone_id,
  message            // 대화창에 그대로 보여 줄 한 줄. 코드가 만든다
}
```

규칙으로 읽을 때: "600L 이상/이하", "800L"(그쯤, ±10%), "300만 원 이하", "150만 원 넘는", "200만원대"(200~300만), 금액만 말하면 상한, "폭 950"·"가로 95cm"·"60cm 폭"·"높이 1.8m"(단위가 없으면 크기로 짐작).

## 하우니: 더하면 좋은 것 (2026-11-26)

- `GET /api/projects/{pid}/addons` → `{items: [{id, kind: "lg"|"decor", sku, name, text, price, spots, size_m}]}` 최대 3개. 직접 놓은 것이 없으면 빈 목록.
  무엇을 권할지는 `recommender/addons.py` 규칙(침대→협탁·러그, 소파→테이블·거실장, 세탁기→건조기, 주방→정수기·식기세척기 등), 자리는 기준 가구 곁(`recommender.layout.arrange_near`)이나 자동 배치와 같은 자리 찾기. AI를 부르지 않는다.
- `POST /api/projects/{pid}/addons/{id}/apply` → 지금 상태로 다시 계산한 자리에 놓고 장면을 돌려준다 (`added`: 새 배치 id들).
- `POST /api/projects/{pid}/assist`에 `budget`(원)을 주면 생활에 맞는 가전을 그 합계 안에서 고른다. 응답 `extras` = 함께 보면 좋은 가전.
- 조합 항목에 `base_m`(올려 둔 높이)이 들어간다. 화면은 조합마다 `viewer.previewShot()`으로 놓아 본 모습을 찍어 1·2·3번 카드에 붙인다.

## 우리 집 정보 · 보유 가전 · 설비 핀 (2026-12-03, `docs/specs/utility-pins.md`)

| 메서드 | 경로 | 하는 일 |
| --- | --- | --- |
| GET | `/api/projects/{pid}/home` | `{pending, profile, owned, pins, suggestions, utility_needs, space_cats}`. 예전 집은 빈 값(아직 모름) |
| PUT | `/api/projects/{pid}/home/profile` | 온보딩 답 저장 `{people, owned[{category, sku?}], planned[...], remodel, spaces{kitchen{on, sink, utility}, living, veranda, other}}`. 모르는 값은 422 |
| POST | `/api/projects/{pid}/home/skip` | 온보딩 건너뛰기 (모두 아직 모름) |
| PATCH | `/api/projects/{pid}/owned/{id}` | `{place{center_xz, yaw_rad, wall_id?, precision, approx_label?, source, host_id?, space?} \| null, plan_place?, keep?}` → `{item}` (place에 zone_id·space가 붙는다) |
| POST | `/api/projects/{pid}/pins` | `{kind, status, source, xz, wall_id?, height_m?, route{length_m}?, conn_checked?, for_id?, from_pin?, space?}` → `{pin}` (zone_id·space가 붙는다) |
| PATCH | `/api/projects/{pid}/pins/{id}` | 옮기기·높이·경로·연결 조건 확인. 상태는 estimated→existing(`confirm: true`)만 |
| DELETE | `/api/projects/{pid}/pins/{id}` | 이설 후보가 남아 있으면 422 |
| GET | `/api/projects/{pid}/utility-check` | 놓은 LG 제품마다 `{placement_id, verdict, headline, utility{items, summary, plan_kind, work_ko, missing}, default_hidden, owned_moves}` + `owned_unlocated` |

`POST /assembly/plans` 응답에 `work_plans`(기본 추천에서 뺀 공사 필요 안)와 `blocked_by_owned`가 더해졌다.

`POST /api/projects/{pid}/assembly/recommendations`의 선택적 `before_area: true`는 가전 선선택 화면용이다. `scope`는 `kitchen`이며 `zone_id`, `wall_id`, `wall_range_mm`를 같이 보내면 422다. 집 전용면적·가구원 정보로 모델을 비교하되 주방 영역·벽을 자동 지정하지 않는다. 주방 치수는 미확인, 추천 상태는 확인 필요로 유지한다. 생략하면 기존 영역 기반 모드다. 선택 모델·수량은 `PUT home/profile`의 `planned[{category,sku}, ...]` 반복 레코드로 저장한다.

가전 비교의 짧은 입력은 `PUT home/profile`에 `people_count`(엄격한 정수1~12 또는null), `comparison_space`(`kitchen/living/bedroom/utility/other` 또는null), `comparison_zone_id`(이 집의 같은 목적 영역id 또는null)를 저장한다. 생략한 프로필 값과 `planned`·`owned`는 보존한다. `planned:[]`는 명시적 선택 해제다. `area_m2:null`·`people_count:null`·비교 선택의null은 해당 값 초기화다. 정확 인원이 있으면 기존 `people` 구간과 일치해야 하며, 예전 구간 칩만 변경하면 이전 정확 인원은 해제한다.

주방 이외 공간의 비교는 `{scope:"space",space:"utility",zone_id:"..."}`를 보낸다. 목적이 다른 영역·다른 집의 영역·방 밖 영역·`before_area`나 벽 구간과의 혼용은 거절한다. `planning_context.selected_space`에 단일 영역의 목적·실면적·평수·다각형을 반환한다. 공식 치수/용량의 참고 순위는 코드로 계산하며 설치 확인 필요를 적합으로 올리지 않는다. 이 조회는 영역·모델·수량을 바꾸지 않는다.
