# BEI3ASML-OE 편집 원본 (v01)

형상 그룹당 원본 1벌입니다. BEI3ASMLOE(매트라인 무광블랙) 한 SKU 모델입니다. 검은 유리 575×515 mm 한 장(조작부 이음선·색 띠 없음, 프레임리스)·하부 본체·고정 부품·환기구·나사·높이·타공은 BEI3QH-E 와 같고(BEI3QH-E 형상에서 유리 모서리만 R9.0(사진 추정)으로 바꿈), 인쇄는 BEI3QH-E 배치에 끓음 알림 블록을 더했습니다. targets.json 그룹 BEI3A-LOE(BEI3AMBLOE·BEI3ASMLOE)는 공용 GLB 하나로 먼저 만들었으나, 매트라인(ASMLOE) 사진의 유리 모서리가 더 둥글고(약 1.4배) 인쇄가 절반쯤 흐려 공용 GLB 로는 ASMLOE 외관이 88 이었다. variant 는 유리 재질만 바꿀 수 있어 모델 두 개로 나눴다(형제 모델 `BEI3AMBL-OE`, `metadata/geometry-spec.json` `derived_from.group_split`). BLEND/GLB에는 SKU 이름의 유리 재질 variant 1개를 둡니다.

| 파일 | 내용 | 만든 프로그램 |
|---|---|---|
| `source/BEI3ASML-OE.f3d` | 편집 이력(타임라인)·사용자 변수가 있는 Fusion 원본. 부품 컴포넌트: CeramicGlass(유리 한 장, 모서리 R9.0), LowerBody, FrontClips, Screws, 검사용 Check_Cutout·Check_UnderClearance·Check_WallClearance·Check_HoodClearance | Autodesk Fusion 2706.1.17 |
| `source/BEI3ASML-OE.step` | 같은 형상의 STEP (편집 이력 없음, 부품 이름 유지) | Fusion 내보내기 |
| `source/BEI3ASML-OE.blend` | 재질·인쇄·SKU variant. 텍스처는 파일 안에 묶여 있음 (외부 경로 필요 없음) | Blender 5.3.0 |
| `source/textures/BEI3ASML-OE_print.png` | 유리 위 인쇄 (투명 PNG, 5 px/mm). 회색 60 글자·선, 빨간 7세그먼트·표시등, 끓음 알림 블록 | `tools/make_print.py` + `tools/prints/BEI3ASML-OE.py` |
| `metadata/geometry-spec.json` | 모든 치수와 근거(공식·계산·사진 추정·가정). 한 장 유리는 `glass_layout`, 모서리는 `glass_corner_radius`, 화구 표시선은 `burner_marks`, 조작부 인쇄는 `control_print`, 넣지 않은 유리 제작사 마크는 `maker_mark` | — |

## 좌표
- Fusion: mm, Z 위, 정면(조작부) -Y, 원점 = 조리대 접촉면 가운데 (z=0 이 조리대 윗면).
- Blender: m (OBJ 불러올 때 0.001 한 번만), Z 위, 정면 -Y. glTF 내보내기에서 Y 위, 정면 +Z 로 바뀐다.

## Blender 에서 보기
- `source/BEI3ASML-OE.blend` 를 열면 Material Preview 보기로 색·인쇄가 바로 보인다. Solid 보기로 바꿔도 부품 색은 보인다(인쇄는 안 보임).
- variant 는 SKU 1개(BEI3ASMLOE.AKOR)라 바꿀 것이 없다. 확인하려면 Edit > Preferences > Add-ons > glTF 2.0 에서 **Material Variants** 를 켜고 3D 화면 `N` 패널 **glTF Variants** 를 본다.

## 다른 PC에서 다시 만들기
스크립트는 모든 모델이 같이 쓴다. 모델별 값은 `metadata/geometry-spec.json`(치수)과 `metadata/build-config.json`(SKU·색·재질·문구), 인쇄 배치 `tools/prints/BEI3ASML-OE.py` 에만 있다. 설치 규칙은 `tools/bei3a_loe_install.py` 가 두 모델(BEI3AMBL-OE·BEI3ASML-OE)에 같이 쓴다.
ZIP만 받았다면 레포 구조(`models/lg/induction/BEI3ASML-OE/...`, `tools/modeling/induction/...`)로 풀어 둔다.

1. Fusion 을 켜고 기본 설정 > General > API 에서 **Fusion MCP Server** 를 켠다 (포트 27182).
2. 전체 다시 만들기: `python tools/modeling/induction/run_family.py BEI3ASML-OE print,fusion,reopen,blender,inspect`
   - 기존 파일을 덮지 않고 비교만 하려면 `--out <임시 폴더>` 를 붙인다.
   - 단계별 로그는 `_local/work/BEI3ASML-OE/<단계>.log`. Blender 경로가 다르면 환경 변수 `BLENDER` 로 지정한다.
3. 인쇄 텍스처는 Windows 맑은 고딕 글꼴을 쓴다.

Fusion 에서 직접 고칠 때는 F3D를 열어 사용자 변수·타임라인을 수정하고, Fusion 에서 STEP 과 부품별 OBJ(mm)를 `_local/work/BEI3ASML-OE/obj/` 로 다시 내보낸 뒤 `run_family.py BEI3ASML-OE blender,inspect` 를 실행한다.
