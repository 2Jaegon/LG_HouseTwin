# BEF3ANHL-E 편집 원본 (v01)

형상 그룹당 원본 1벌입니다. 형상(치수·부품)은 BEI3AN-E 와 같고, 유리 인쇄만 다릅니다: 화구 표시가 와이드존(왼쪽 WIDE 구역 경계선 3줄 + 전면·후면 + 표시, 오른쪽 직경 18 cm 버너)이고 조작부에 WIDE 아이콘이 있습니다. 두 SKU(HLE·HLOE)는 조작부 색도 같아 CAD를 복제하지 않았고, BLEND/GLB에 SKU 이름의 재질 variant 2개(같은 색)만 둡니다.

| 파일 | 내용 | 만든 프로그램 |
|---|---|---|
| `source/BEF3ANHL-E.f3d` | 편집 이력(타임라인)·사용자 변수가 있는 Fusion 원본. 부품 컴포넌트: CeramicGlass, ControlGlass, ControlSeam, LowerBody, FrontClips, Screws, 검사용 Check_Cutout·Check_UnderClearance·Check_WallClearance·Check_HoodClearance | Autodesk Fusion 2706.1.17 |
| `source/BEF3ANHL-E.step` | 같은 형상의 STEP (편집 이력 없음, 부품 이름 유지) | Fusion 내보내기 |
| `source/BEF3ANHL-E.blend` | 재질·인쇄·SKU variant. 텍스처는 파일 안에 묶여 있음 (외부 경로 필요 없음) | Blender 5.3.0 |
| `source/textures/BEF3ANHL-E_print.png` | 유리 위 인쇄 (투명 PNG, 5 px/mm) | `tools/make_print.py` + `tools/prints/BEF3ANHL-E.py` |
| `metadata/geometry-spec.json` | 모든 치수와 근거(공식·계산·사진 추정·가정). 와이드존 표시선은 `burner_marks`, WIDE 아이콘은 `control_print` | — |

## 좌표
- Fusion: mm, Z 위, 정면(조작부) -Y, 원점 = 조리대 접촉면 가운데 (z=0 이 조리대 윗면).
- Blender: m (OBJ 불러올 때 0.001 한 번만), Z 위, 정면 -Y. glTF 내보내기에서 Y 위, 정면 +Z 로 바뀐다.

## Blender 에서 보기
- `source/BEF3ANHL-E.blend` 를 열면 Material Preview 보기로 색·인쇄가 바로 보인다. Solid 보기로 바꿔도 부품 색은 보인다(인쇄는 안 보임).
- SKU 바꾸기: Edit > Preferences > Add-ons > glTF 2.0 에서 **Material Variants** 를 켜고, 3D 화면 `N` 패널 **glTF Variants** 에서 SKU 를 고른 뒤 **Display Variant** (두 SKU 색이 같아 화면은 그대로).

## 다른 PC에서 다시 만들기
스크립트는 모든 모델이 같이 쓴다. 모델별 값은 `metadata/geometry-spec.json`(치수)과 `metadata/build-config.json`(SKU·색·재질·문구), 인쇄 배치 `tools/prints/BEF3ANHL-E.py` 에만 있다.
ZIP만 받았다면 레포 구조(`models/lg/induction/BEF3ANHL-E/...`, `tools/modeling/induction/...`)로 풀어 둔다.

1. Fusion 을 켜고 기본 설정 > General > API 에서 **Fusion MCP Server** 를 켠다 (포트 27182).
2. 전체 다시 만들기: `python tools/modeling/induction/run_family.py BEF3ANHL-E print,fusion,reopen,blender,inspect`
   - 기존 파일을 덮지 않고 비교만 하려면 `--out <임시 폴더>` 를 붙인다.
   - 단계별 로그는 `_local/work/BEF3ANHL-E/<단계>.log`. Blender 경로가 다르면 환경 변수 `BLENDER` 로 지정한다.
3. 인쇄 텍스처는 Windows 맑은 고딕 글꼴을 쓴다.

Fusion 에서 직접 고칠 때는 F3D를 열어 사용자 변수·타임라인을 수정하고, Fusion 에서 STEP 과 부품별 OBJ(mm)를 `_local/work/BEF3ANHL-E/obj/` 로 다시 내보낸 뒤 `run_family.py BEF3ANHL-E blender,inspect` 를 실행한다.
