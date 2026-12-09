# 이중 커튼 (double_wave) 적용 안내

창문 전용 이중 커튼 1세트다.

- 속은 시어(창 쪽), 겉은 웨이브(실내 쪽)이고 둘 다 가운데서 양쪽으로 열린다.
- 겉 색 6가지는 GLB 하나에서 겉 재질 색만 바꾼다. 창마다 따로 저장되고, 속 색은 바뀌지 않는다.
- 숫자는 모두 사양 파일 `data/curtains/double_wave.json` 하나에서 읽는다.

설계 `docs/curtain-double-2026-12-09.design.md` · 계획 `docs/curtain-double-2026-12-09.plan.md` · 편집기 검수 `docs/curtain-double-2026-12-09.md`

## 파일 위치

| 무엇 | 경로 |
|---|---|
| GLB | `apps/web/models/curtains/double_wave.glb` |
| 썸네일 | `apps/web/models/curtains/double_wave.png` |
| 사양(커튼 카탈로그 항목) | `data/curtains/double_wave.json` |
| 계산(레일 높이·길이, 칸 수, 간섭) | `services/recommender/recommender/curtain.py` |
| 서비스(저장·다시 계산·다시 연결) | `services/core/core/service_curtains.py` |
| 3D 레이어(노드 여닫기, 커튼별 겉 색) | `apps/web/js/curtain3d.js` |
| 편집기 패널(꾸미기 탭 '커튼') | `apps/web/js/curtain.js` |
| 만들기 도구 | `tools/furniture/curtain_ref/` |

## API

상태를 바꾸는 요청은 `core.service.Service`를 거친다. 고객 링크 토큰(`X-Share-Token`)이나 로그인이 필요하다.

| 요청 | 하는 일 |
|---|---|
| `GET /api/curtains/models` | 커튼 모델과 색 목록 |
| `GET /api/projects/{pid}/curtains/windows` | 커튼을 달 수 있는 창 목록. 스캔 창과 직접 넣은 창, 커튼이 있는지도 알려 준다. |
| `POST /api/projects/{pid}/curtains` | 창에 단다. `{model, target: {kind: opening\|placement, id}, mount?, outer_color?, replace?, dry_run?}`. 같은 창에 이미 있으면 `replace: true`일 때만 바꿔 단다(두 세트를 겹치지 않는다). |
| `PATCH /api/projects/{pid}/curtains/{curtain_id}` | 속·겉 열림(0~1), 겉 색, 설치 방식(`ceiling`·`wall_top`), 대상 창(다시 연결)을 바꾼다. |
| `DELETE /api/projects/{pid}/curtains/{curtain_id}` | 지운다. |

- 저장 위치는 `scene_state.curtains`다.
- 창을 옮기거나 크기를 바꾸거나 지우면 서비스가 다시 계산한다. 창이 없어지면 `relink` 상태가 된다.
- `geometry_state`는 웹에 놓을 수 있는지를 말한다: ok / limited / conflict / blocked / need_ceiling / relink.
- `installation_state`는 실제 시공 가능 여부다. 현장 확인 전에는 늘 `unverified`다.

## 웹 연결

- `viewer.js`: `setCurtains`, `setCurtainOpen`, `selectCurtain`, `curtainInfo`, `setWindowPick`, `curtainNode`(검수용 읽기)
- `remodel.js`
  - 꾸미기 탭에 커튼 패널을 둔다.
  - 2초마다 다시 읽을 때 커튼과 패널도 새로 그린다.
  - 검수용 훅: `__lgbCurtains`, `__lgbCurtainInfo`, `__lgbCurtainNode`
- 여닫기는 GLB 칸 노드를 레일 방향으로 옮기고 모양 키 `stack`을 올리는 방식이다. 원단을 납작하게 줄이거나 칸을 숨기지 않는다.
- 레일 길이가 바뀌면 칸 수가 바뀐다(최대 속 40·겉 32칸). 배율(scale)은 쓰지 않는다.
- 웹 JS·CSS를 바꾸면 `apps/web/sw.js`의 `VERSION`을 올린다.

## 아직 없는 것

- MCP 도구는 없다. 채팅으로는 커튼을 달 수 없다.
- 가전 카탈로그(`data/catalog/products.json`)는 건드리지 않았다. 커튼 카탈로그는 `data/curtains/`에 이중 커튼 1세트만 있다.
- Fusion 레일 간격 재확인은 HouseTwinCab 애드인이 꺼져 있어 못 했다. Python 상자 겹침 검사만 통과했다.
- `tests/e2e/curtain_flow.js`는 Playwright가 없는 PC라 돌리지 못했다.
- 천장 높이를 모르는 집(need_ceiling)은 편집기에서 보지 못했다. 서비스 테스트로만 확인했다.
- 운영 배포는 하지 않았다.

## 다시 만들기

`<OUT>`은 저장소 밖 출력 폴더다. 참고 사진과 비교 시트는 저장소와 ZIP에 넣지 않는다.

1. 텍스처(노이즈로 만듦, 사진 픽셀 안 씀)
   `uv run python tools/furniture/curtain_ref/make_textures.py <OUT>/textures`
2. blend와 GLB 만들기. `apps/web/models/curtains/`에 복사하며, 복사를 끄려면 `--no-copy`를 붙인다.
   `blender -b --factory-startup --python tools/furniture/curtain_ref/bl_build.py -- --out <OUT>`
3. GLB 검수(glTF JSON만 읽음). `<OUT>/qa-glb.json`이 `ok: true`여야 한다.
   `uv run python tools/furniture/curtain_ref/bl_verify.py --out <OUT>`
4. 비교 렌더와 썸네일(`<OUT>/renders/thumb.png`)
   `uv run python tools/furniture/curtain_ref/review.py jobs --out <OUT>`
   `blender -b --factory-startup --python tools/furniture/curtain_ref/bl_render.py -- --out <OUT>`
   사진과 나란히 보는 시트(저장소 밖에서만): `uv run python tools/furniture/curtain_ref/review.py compose --out <OUT> --refs <사진 폴더>`
5. Fusion 레일 간격 재확인(애드인 켜고)
   `uv run python tools/furniture/curtain_ref/fusion_job.py --out <OUT>/fusion`
6. 전달 ZIP 두 개
   `uv run python tools/furniture/curtain_ref/package.py --out <OUT> --dest <ZIP 폴더> --date YYYYMMDD`

사양 숫자(물결 간격, 레일 깊이 등)는 `designs.py`가 계산한다. `tests/unit/test_curtain_designs.py`가 사양 파일과 맞는지 본다.
