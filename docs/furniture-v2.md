# v2 가구 (사진 참고 가구)

2026-12-08에 가구 묶음 v2(129개)와 거실 참고 16종(48개, PR #56)을 편집기 가구·수납 탭에 붙였다. 사진 속 가구를 보고 만든 일반 모델이라 제품 정보가 없다. 치수도 사진으로 어림한 값이다 (카탈로그 `dimensionSource`). 그래서 화면에는 "디자인 가구"·"디자인 수납" 칸에 "사진 참고" 표시를 단다.

## 넣는 법

```bash
uv run python tools/furniture/import_v2.py \
  --v2  HouseTwin-furniture-v2-web-20261208.zip \
  --add HouseTwin-furniture-living-ref-web-20261208.zip \
  --out apps/web/models/furniture2
```

- zip을 풀지 않고 바로 읽는다. GLB는 그대로 복사하고, 미리보기 png는 360px webp(품질 82)로 줄인다 (59장 292KB).
- 카탈로그 둘을 하나로 합친다. id가 겹치거나 `schemaVersion`이 3이 아니면 아무것도 쓰지 않고 멈춘다.
- 결과: `catalog.json` 1개, `models/<id>/<id>.glb` 177개, `previews/*.webp` 59개. 모두 84MB.
- 다시 넣은 뒤에는 `apps/web/sw.js` `VERSION`을 올리고 `uv run pytest tests/unit/test_furniture2.py tests/unit/test_decor.py -n0`, `node --test tests/web/furniture2.test.mjs`를 돌린다.

## 필드 대응

예전 가구는 `apps/web/models/furniture/index.json`(모델 파일과 늘이는 구간)과 서버 `core/decor.py` `DECOR`(이름·묶음·크기)에 나뉘어 있다. v2는 `catalog.json` 하나에 다 있다.

| v2 필드 | 편집기에서 쓰는 곳 | 예전 가구에서 같은 것 |
|---|---|---|
| `id` | sku `decor:<id>`, 서버 `DECOR` 키 | `DECOR` 키 (`decor:sofa` 등) |
| `category` | 묶음(가구·수납)과 종류 칩 (소파·의자·식탁·테이블·TV장·수납장·아일랜드…) | `group` |
| `label` | 타일·배치 목록 이름 | `label`·`name` |
| `variant` | 같은 모양의 S/M/L을 타일 하나로 묶음 | 없음 |
| `size` (s/m/l) | S/M/L 버튼 | 없음 (크기 조절로 늘림) |
| `dimensionsMm` | 서버 적합 판정 크기와 웹 3D 크기 (w, h, d) | `size_mm` |
| `glb` | 3D 모델. 늘이지 않고 그대로 그림 | `index.json` `file` + `ref_m` + `rig`(늘이는 구간) |
| `thumbnail` | 타일 사진 (webp로 바꿈) | 없음 (아이콘) |
| `mounting` | `floor`만 넣음. `wall`은 아직 뺌 | `hang` |
| `motions` | 문·플랩·미닫이·서랍 움직임, 문 패널 | 맞춤장 `rig` (제품 전달본) |
| `seatLabel` | 타일 작은 글씨 ("2인용") | 없음 |
| `materialSlots`·`finishPresets` | 받아 두기만 함 | `presets` (부위별 색) |
| `householdLabel` | 받아 두기만 함 | 없음 |
| `clearanceGuideMm` | 안 씀 | 없음 |

## 구조

- sku는 `decor:<v2 id>`다 (예: `decor:storage_metal_modular_white_m`). 기존 꾸미기 가구 길을 그대로 탄다: 놓기·옮기기·돌리기·자세 검사·되돌리기·저장.
- 서버: `services/core/core/furniture2.py`가 같은 `catalog.json`을 읽어 바닥 가구만 `DECOR`에 넣는다 (`line: "v2"`, `listed: False`). 기본 가구 이름은 덮지 않는다. 목록은 웹이 만들기 때문에 `/api/decor`에는 안 나온다. 판정용 제품은 `decor_product`가 만들고, 문 여는 공간과 앞 여유는 0으로 둔다.
- 웹: `apps/web/js/furniture2.js`가 `catalog.json`을 한 번 받아 둔다. `remodel.js`가 가구·수납 탭 아래에 칸을 그리고, `viewer.js`는 `decor:<id>`에 예전 모델이 없으면 v2 GLB를 받는다. GLB는 m 단위, Y가 위, 앞이 +Z, 원점이 바닥 가운데라 따로 맞출 게 없다.
- 늘이기 핸들, 빈틈 맞춤, 크기 조절은 v2에서 숨긴다. 크기를 바꾸려면 S/M/L 중 다른 것을 놓는다.
- 문: `apps/web/js/rigs/furniture2.js`. 전달본 규칙대로 hinge는 `rotation[axis]`, slide는 `position[axis]`를 닫힘→열림 비율로 움직인다.
  아래 경첩 플랩(`pivot: "bottom_flap"`)은 부모 `Door_XX_axis`가 미리 돌아가 있어서, `Door_XX`의 rotation.y만 돌려도 앞으로 눕는다.
  slide Z는 서랍, slide X는 미닫이 문으로 문 패널에 뜬다.
- 문 패널은 "사진 참고 가구의 문 동작 미리보기" 문구를 쓴다. 맞춤장과 달리 문 앞 간섭은 검사하지 않는다.

## 모델 파일 보관: 저장소에 넣는다

2026-12-08 결정. `apps/web/models/furniture2/`를 저장소에 커밋한다.

- `apps/web/models`에 제품·가구 모델 221MB가 이미 git으로 들어 있다 (LFS 안 씀). 같은 방식으로 84MB를 더하면 새 규칙이 필요 없다.
- 웹은 Cloudflare Pages가 저장소의 `apps/web`을 그대로 올린다. 저장소 밖에 두면 올릴 곳(R2 같은)을 새로 만들고 키와 비용을 챙겨야 한다.
- 시연은 인터넷 없이도 돌아야 한다. `sw.js`가 GLB·webp를 처음 받을 때 캐시한다.
- 가장 큰 GLB가 1.7MB라 Pages 한 파일 상한(25MiB)과 거리가 멀다. 파일은 237개.
- API 서버도 같은 `catalog.json`으로 판정한다. 서버는 `jaegon` 전체를 받으므로 따로 할 일이 없다. `catalog.json`만 바뀐 머지에도 API가 다시 뜨도록 `.github/workflows/deploy-api.yml` `paths`에 넣었다.
- 따로 받는 길도 남겨 두었다. `config.js`에 `window.LGB_FURN2 = "https://…/furniture2/"`를 적으면 웹은 거기서 catalog·GLB·webp를 받는다. 이때도 서버 판정용 `catalog.json`은 저장소에 있어야 한다.
- 모델은 커밋 하나에 따로 넣었다. 저장소 크기가 문제가 되면 머지 전에 그 커밋만 빼고 위 길로 바꾼다.

## 아직 안 한 것

- 벽에 거는 6개 (`cupboard_upper_shelf_white_*`, `tv_console_floating_white_*`): `pose.py` 벽걸이 규칙이 따로 있어야 해서 뺐다. 서버에 없으니 놓으려 하면 404다.
- 색 바꾸기: `materialSlots`·`finishPresets`를 받아 두기만 했다.
- 놓은 뒤 S/M/L 바꾸기: 서버가 꾸미기 가구의 sku 바꾸기를 막는다. 지금은 지우고 다시 놓는다.
- `clearanceGuideMm.front`(앞 여유)를 판정에 안 쓴다.
- 실사 렌더(Blender)에는 v2 모델이 안 들어간다.
