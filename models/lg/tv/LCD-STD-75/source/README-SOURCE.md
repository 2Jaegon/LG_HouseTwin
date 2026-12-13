# LCD-STD-75 편집 원본 (v01)

형상 그룹 하나가 GLB 여러 개를 냅니다(크기 × 스탠드형/벽걸이형). 몸체는 모든 SKU 가 같고 로고 데칼 재질만 SKU variant 입니다.

| 파일 | 내용 | 만든 프로그램 |
|---|---|---|
| `source/LCD-STD-75-stand.f3d` · `.step` · `.blend` | 75형 스탠드형. F3D 는 부품 컴포넌트별 편집 이력, STEP 은 같은 형상(이력 없음), BLEND 는 재질·로고 데칼·SKU variant (2개) | Fusion / Blender 5.3 |
| `source/LCD-STD-75-wall.f3d` · `.step` · `.blend` | 75형 벽걸이형. F3D 는 부품 컴포넌트별 편집 이력, STEP 은 같은 형상(이력 없음), BLEND 는 재질·로고 데칼·SKU variant (3개) | Fusion / Blender 5.3 |
| `source/textures/*.png` | 로고 데칼 (투명 PNG, 20 px/mm) | `tools/make_logo.py` |
| `metadata/geometry-spec.json` | 크기별(`sizes.<인치>`) 모든 치수와 근거. 공식값은 그대로, 사진 추정은 `estimated: true`, 공식 자료에 없는 값은 null + reason | — |
| `metadata/build-config.json` | 출력·SKU·재질·로고·사진 구도·설치 시험·패키지 설정 | — |

사진 추정 값: `sizes.75.front`, `sizes.75.joystick`, `sizes.75.housing`, `sizes.75.ribs`, `sizes.75.rear_plate`, `sizes.75.bottom_band`, `sizes.75.vesa_holes`, `sizes.75.port_recess`, `sizes.75.leg_covers`, `sizes.75.stand`, `sizes.75.logo`.

## 좌표
- Fusion: mm, Z 위, 정면(화면) -Y. X = 가로, Y = (화면 앞면에서 뒤로 깊이) − c, Z = 본체 아래 기준 높이 + lift.
- 스탠드형: c = 다리 앞뒤 끝 가운데, lift = 다리 높이(본체가 뜬 높이). 벽걸이형: c = 턱 앞~뒤 가운데 판 가운데, lift = 0.
- Blender: m (OBJ 불러올 때 0.001 한 번만), Z 위, 정면 -Y. glTF 내보내기에서 Y 위, 정면 +Z.

## 다른 PC에서 다시 만들기
ZIP만 받았다면 레포 구조(`models/lg/tv/LCD-STD-75/...`, `tools/modeling/tv/...`)로 풀어 둔다.
1. Fusion 기본 설정 > General > API 에서 **Fusion MCP Server** 를 켠다 (포트 27182).
2. `python tools/modeling/tv/run_family.py LCD-STD-75` (단계: logo, fusion, reopen, blender, inspect, render, compare, qa, package). 일부만: `run_family.py LCD-STD-75 blender,inspect --only <출력 id>`.
3. 로그는 `_local/work/LCD-STD-75/<단계>.log`. Blender 경로가 다르면 환경 변수 `BLENDER`.
4. 렌더 비교(render, compare)는 `_local/lge/tv/gallery/` 의 공식 사진이 있어야 한다.
