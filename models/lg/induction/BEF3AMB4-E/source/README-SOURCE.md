# BEF3AMB4-E 편집 원본 (v01)

형상 그룹당 원본 1벌입니다. BEF3AMB4E(미라듀어 블랙(보랏빛 반사)) 한 SKU 모델입니다. 미라듀어 검은 유리 한 장(조작부 이음선·색 띠 없음)을 **금속 프레임**이 둘러쌉니다: 제품 외형 575×515 mm 가 프레임 바깥이고 유리는 그 안쪽 552×492 mm, 프레임은 폭 11.5 mm·유리 윗면(4 mm)에서 바깥 끝 2 mm 로 내려가는 비탈·바깥 모서리 R8.5 입니다(공식 사진 추정, 설명서·사양표에 프레임 치수 없음). 유리·프레임·하부 본체·고정 부품·환기구·나사·높이·타공은 BEI3AMB4-E 와 같고, 인쇄는 BEF3ASML-E 와이드존 구성(WIDE 22×18 cm 두 칸·우측 18 cm 표시, WIDE 아이콘, 끓음 알림 블록)에 유리 제작사 마크(SCHOTT CERAN® Miradur)를 더해 이 SKU 사진 위치에 맞췄습니다. BLEND/GLB에는 SKU 이름의 유리 재질 variant 1개를 둡니다.

| 파일 | 내용 | 만든 프로그램 |
|---|---|---|
| `source/BEF3AMB4-E.f3d` | 편집 이력(타임라인)·사용자 변수가 있는 Fusion 원본. 부품 컴포넌트: CeramicGlass(유리 한 장 552×492), GlassFrame(금속 프레임: 고리 → 바깥 모서리 R8.5 → 앞뒤·좌우 비탈 자르기), LowerBody, FrontClips, Screws, 검사용 Check_Cutout·Check_UnderClearance·Check_WallClearance·Check_HoodClearance. 사용자 변수에 frame_w·frame_edge_h·frame_corner_r 가 있다 | Autodesk Fusion 2706.1.17 |
| `source/BEF3AMB4-E.step` | 같은 형상의 STEP (편집 이력 없음, 부품 이름 유지) | Fusion 내보내기 |
| `source/BEF3AMB4-E.blend` | 재질·인쇄·SKU variant. 텍스처는 파일 안에 묶여 있음 (외부 경로 필요 없음) | Blender 5.3.0 |
| `source/textures/BEF3AMB4-E_print.png` | 유리 위 인쇄 (투명 PNG, 5 px/mm). 회색 글자·선(선 75·글자 100·로고 132·마크 72), 빨간 7세그먼트·표시등, 와이드존 표시·WIDE 아이콘, 끓음 알림 블록, 제작사 마크 | `tools/make_print.py` + `tools/prints/BEF3AMB4-E.py` (BEF3ASML-E 배치를 불러 사진 맞춤 변환, 회색·마크는 BEI3AMB4-E.py) |
| `metadata/geometry-spec.json` | 모든 치수와 근거(공식·계산·사진 추정·가정). 프레임은 `glass_frame`(폭·높이·모서리 근거와 측정 방법), 한 장 유리는 `glass_layout`, 화구 표시선은 `burner_marks`, 조작부 인쇄와 사진 맞춤 변환은 `control_print`, 제작사 마크는 `maker_mark` | — |

## 좌표
- Fusion: mm, Z 위, 정면(조작부) -Y, 원점 = 조리대 접촉면 가운데 (z=0 이 조리대 윗면).
- Blender: m (OBJ 불러올 때 0.001 한 번만), Z 위, 정면 -Y. glTF 내보내기에서 Y 위, 정면 +Z 로 바뀐다.

## Blender 에서 보기
- `source/BEF3AMB4-E.blend` 를 열면 Material Preview 보기로 색·인쇄가 바로 보인다. Solid 보기로 바꿔도 부품 색은 보인다(인쇄는 안 보임).
- variant 는 SKU 1개(BEF3AMB4E.AKOR)라 바꿀 것이 없다. 확인하려면 Edit > Preferences > Add-ons > glTF 2.0 에서 **Material Variants** 를 켜고 3D 화면 `N` 패널 **glTF Variants** 를 본다.

## 다른 PC에서 다시 만들기
스크립트는 모든 모델이 같이 쓴다. 모델별 값은 `metadata/geometry-spec.json`(치수)과 `metadata/build-config.json`(SKU·색·재질·문구), 인쇄 배치 `tools/prints/BEF3AMB4-E.py`(BEF3ASML-E.py·BEI3AMB4-E.py 를 불러 씀)에만 있다. 설치 규칙은 `tools/bef3amb4_e_install.py` 가 만든다. 프레임은 공용 `fusion_build.py` 가 geometry-spec 에 `glass_frame` 이 있을 때만 만든다.
ZIP만 받았다면 레포 구조(`models/lg/induction/BEF3AMB4-E/...`, `tools/modeling/induction/...`)로 풀어 둔다.

1. Fusion 을 켜고 기본 설정 > General > API 에서 **Fusion MCP Server** 를 켠다 (포트 27182).
2. 전체 다시 만들기: `python tools/modeling/induction/run_family.py BEF3AMB4-E print,fusion,reopen,blender,inspect`
   - 기존 파일을 덮지 않고 비교만 하려면 `--out <임시 폴더>` 를 붙인다.
   - 단계별 로그는 `_local/work/BEF3AMB4-E/<단계>.log`. Blender 경로가 다르면 환경 변수 `BLENDER` 로 지정한다.
3. 인쇄 텍스처는 Windows 글꼴 맑은 고딕·Segoe UI Light·Freestyle Script 를 쓴다.

Fusion 에서 직접 고칠 때는 F3D를 열어 사용자 변수·타임라인을 수정하고, Fusion 에서 STEP 과 부품별 OBJ(mm)를 `_local/work/BEF3AMB4-E/obj/` 로 다시 내보낸 뒤 `run_family.py BEF3AMB4-E blender,inspect` 를 실행한다.
