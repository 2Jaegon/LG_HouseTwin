# 주방 레퍼런스 모듈 도구 (`kitchen_ref`)

주방 사진 레퍼런스(K1~)에서 뽑은 장을 **모듈 하나씩** GLB로 만든다. 주방 전체를 한 덩어리 GLB로 만들지 않는다.
모듈의 모양·치수는 편집기와 같은 맞춤장 규칙(`recommender.cabinet`, `worker.cabinet_parts`)에서 나온다.
같은 모양에 색만 다르면 같은 모듈에 마감만 바꾼다. 폭을 바꿔도 판 두께·손잡이·걸레받이 높이는 그대로다.

## 순서

출력 폴더는 저장소 밖에 둔다 (예: `C:\Users\aicam\Documents\HouseTwinKitchenRef\out`).

```
uv run python tools/furniture/kitchen_ref/make_textures.py --out <out>/textures
uv run python tools/furniture/kitchen_ref/modules.py --out <out>/build
blender -b --factory-startup --python tools/furniture/kitchen_ref/bl_modules.py -- --out <out>
blender -b --factory-startup --python tools/furniture/kitchen_ref/bl_verify.py -- --out <out>
blender -b --factory-startup --python tools/furniture/kitchen_ref/bl_render.py -- --out <out>
```

| 파일 | 하는 일 | 결과 |
|---|---|---|
| `make_textures.py` | 무늬 마감(대리석 결·나무 결·트래버틴·미장·석재) 절차 텍스처. 1024 px = 0.6 m 반복, 끝이 이어짐 | `textures/<마감 id>.png`, `textures.json` |
| `modules.py` | 모듈 목록(`MODULES`) → 부재 상자·부재별 마감 id·편집 범위·기준점 | `build/modules.json` |
| `bl_modules.py` | 모듈마다 GLB와 .blend | `glb/<module_id>.glb`, `blend/` |
| `bl_verify.py` | GLB를 다시 열어 약속 검사 | `qa-glb.json` (`pass == total`이어야 함) |
| `bl_render.py` | 중립 스튜디오 렌더 (검수용) | `thumbs/<id>.png` 512, `renders/<id>_front·oblique·photo.png` |

테스트(Blender 없이): `uv run pytest tests/unit/test_kitchen_ref_modules.py -n0`

## 약속

- **단위·축**: GLB는 m·Y-up·정면 +Z (glTF 기본). 기록(`module_record`)은 mm.
- **기준점**: 바닥장·키큰장은 `floor_center`(바닥 외곽 중심). 벽장은 `wall_bottom_back`(밑면 뒤 선의 가운데, 벽에 붙는 선). 기록의 `anchor_rule`에 문장으로 적는다.
- **메시 이름** `<역할>__<부재 이름>`. 역할은 front·body·top·handle·glass·kick·gap·bowl·faucet·frame·light·shelf.
- **재질 이름 = 마감 id** (`data/finishes/cabinet_finishes.json`). 색을 바꿀 때 웹이 이 이름으로 찾는다. 부재 → 마감 id는 `part_material`, 마감 그룹은 `part_group`.
- 싱크볼·수전은 문짝 마감과 상관없이 스테인리스(`steel`). 웹 `cabinet3d.js`와 같다.
- GLB 최상위 빈 객체(이름 = module_id)의 `extras.module_record`에 기록 전체를 넣는다.
- **조명은 굽지 않는다.** GLB에는 조명·카메라·배경이 없다. 텍스처에는 재질 무늬의 밝기 차이만 있다.
- 텍스처는 numpy로 만든 절차 생성물이다. 사진 픽셀을 쓰지 않아 배포에 걸리는 권리가 없다.
- 레퍼런스 사진(워터마크, 권리 미확인)은 저장소·패키지에 넣지 않는다.

## 검수 (`bl_verify.py`)

- extras에 모듈 기록이 있고 module_id가 파일 이름과 같다. 조명·카메라가 없다.
- 메시 수 = 부재 수. 이름의 역할·부재가 기록과 같다.
- 외경 ±1 mm: 손잡이·수전을 뺀 몸체 = `outer_mm`, 전체 = `outer_mm` + `envelope_mm`(수전 높이·막대 손잡이 돌출).
- 밑면 0. `floor_center`는 좌우·앞뒤 중심이 원점이고, `wall_bottom_back`은 뒷면이 원점이다.
- 정면 +Z: 문짝(front)이 몸통(측판·걸레받이·선반)보다 앞이다. 상판은 문 앞으로 나와 있어 비교에서 뺀다.
- 재질 이름이 기록의 마감 id이고 마감 목록에 있다. 무늬 마감에는 텍스처가 들어 있다.

## 렌더 (`bl_render.py`)

- 색 관리는 Khronos PBR Neutral, 노출 −0.7이다. 스튜디오 HDRI는 채도를 빼 회색광으로 쓰고, 고른 회색을 더한다.
- 배경은 투명이다. 바닥은 렌더 전용 회색 판이고, 벽장에는 바닥을 깔지 않는다.
- 사진 각도: 모듈 기록에 `photo_view {az, el, lens}`가 있으면 그 값을 쓴다. 없으면 눈높이 사선(계획 추정)을 쓴다.
- 렌더는 검수용이다. 점수는 사진 크롭·같은 각도 렌더·중립 컷을 나란히 놓고 외형·재질을 따로 매긴다 (평균 내지 않음).
- `--lineup`: 주방(레퍼런스)마다 그 마감 조합을 입힌 모듈을 한 줄로 세운 렌더 → `lineups/<ref_id>.png`. `gallery.py`가 이것으로 웹 카드 그림(webp)과 레퍼런스 JSON의 sha를 바꾼다.
- `--review`: 주방마다 마감 조합을 입힌 모듈을 사진 각도·정면으로 렌더 → `review/renders/<ref_id>/<module_id>_{photo,front}.png`. `--only <ref_id> …`로 일부만.

## 비교 시트·점수 (`review.py`, `scores.json`)

```
blender -b --factory-startup --python tools/furniture/kitchen_ref/bl_render.py -- --out <out> --review
uv run python tools/furniture/kitchen_ref/review.py --out <out> --refs <사진 폴더> [--only <ref_id> …]
```

- 시트 한 장 = 주방 하나. 줄마다 사진 크롭 · 같은 각도 렌더(마감 조합 적용) · 중립 정면 컷. 모듈이 없는 크롭은 "마감만"·"코너 프리셋"·"보류"로 적는다.
- 시트에는 사진 크롭이 들어 있어 `<out>/review/`에만 두고 저장소·패키지에 넣지 않는다.
- `scores.json`: 마감 조합마다 외형(appearance)·재질(material) 점수와 이유, 비교한 크롭(`compared`), 판단하지 못한 것(`not_judgeable`). 평균·합계는 두지 않는다. 둘 다 각각 70 이상이어야 하고(테스트), 목표는 80이다. 80 미만은 이유에 적는다.
- 사진 픽셀은 조명·그림자·화이트밸런스가 든 값이라 원색으로 보지 않는다. 같은 사진 안 상대 밝기로만 판단한다.

## 패키지 (`package.py`)

```
uv run python tools/furniture/kitchen_ref/package.py --out <out> [--dest <폴더>] [--date 20261208]
```

- 웹 ZIP `HouseTwin-kitchen-ref-web-<날짜>.zip`: GLB, 썸네일·줄 세우기 PNG, 편집기 검수 화면, `qa-glb.json`·`qa-editor.json`, `catalog/`(마감 조합·마감 추가분·모듈·레퍼런스 JSON), README.
- 원본 ZIP `HouseTwin-kitchen-ref-source-<날짜>.zip`: 이 폴더 도구·사진 매핑표(`photo_map.json`, 픽셀 없음), Fusion 애드인, .blend, 텍스처.
- 사진(`refs/`, `.webp`), 비교 시트(`review/`), 개발용 뷰어는 넣지 않는다. 사진 매핑표의 sha256과 같은 파일이 섞이면 멈춘다.

## 웹 로더 확인

`<out>`을 `python -m http.server`로 연다. three 0.160 `GLTFLoader`로 GLB를 띄우는 개발용 페이지(`<out>/viewer.html`)는 저장소에 넣지 않는다.
이것은 "GLB 확인"이다. 편집기에 놓고 옮기기·저장·다시 열기까지 본 것은 "HouseTwin 편집기 검수"로 따로 적는다.
