# BEI3AN-E 편집 원본 (v01)

형상 그룹당 원본 1벌입니다. 색상(HLE·BLE·PLE)마다 CAD를 복제하지 않았고, 색은 BLEND/GLB의 재질 variant로만 다릅니다.

| 파일 | 내용 | 만든 프로그램 |
|---|---|---|
| `source/BEI3AN-E.f3d` | 편집 이력(타임라인)·사용자 변수가 있는 Fusion 원본. 부품 컴포넌트: CeramicGlass, ControlGlass, ControlSeam, LowerBody, FrontClips, Screws, 검사용 Check_Cutout·Check_UnderClearance·Check_WallClearance·Check_HoodClearance | Autodesk Fusion 2706.1.17 |
| `source/BEI3AN-E.step` | 같은 형상의 STEP (편집 이력 없음, 부품 이름 유지) | Fusion 내보내기 |
| `source/BEI3AN-E.blend` | 재질·인쇄·색상 variant. 텍스처는 파일 안에 묶여 있음 (외부 경로 필요 없음) | Blender 5.3.0 |
| `source/textures/BEI3AN-E_print.png` | 유리 위 인쇄 (투명 PNG, 5 px/mm) | `tools/make_print_bei3an_e.py` |
| `metadata/geometry-spec.json` | 모든 치수와 근거(공식·계산·사진 추정·가정) | — |

## 좌표
- Fusion: mm, Z 위, 정면(조작부) -Y, 원점 = 조리대 접촉면 가운데 (z=0 이 조리대 윗면).
- Blender: m (OBJ 불러올 때 0.001 한 번만), Z 위, 정면 -Y. glTF 내보내기에서 Y 위, 정면 +Z 로 바뀐다.

## 다른 PC에서 다시 만들기
1. Fusion 을 켜고 기본 설정 > General > API 에서 **Fusion MCP Server** 를 켠다 (포트 27182).
2. Fusion 원본·OBJ: `python tools/fusion_mcp.py tools/fusion_build_bei3an_e.py --set SPEC=<절대경로>/metadata/geometry-spec.json --set OUT=<절대경로>/source --set OBJ=<임시 OBJ 폴더>`
3. 다시 열기 검사: `python tools/fusion_mcp.py tools/fusion_reopen_check.py --set SRC=<source> --set NAME=BEI3AN-E --set QA=<qa 폴더>`
4. 인쇄 텍스처: `python tools/make_print_bei3an_e.py source/textures/BEI3AN-E_print.png` (Windows 맑은 고딕 글꼴 사용)
5. BLEND·GLB: `blender --background --factory-startup --python tools/blender_build_bei3an_e.py -- <레포 루트> <임시 OBJ 폴더>`
   - 이 스크립트는 레포 구조(`models/lg/induction/BEI3AN-E/...`)를 기준으로 경로를 잡는다. ZIP만 받았다면 같은 구조로 풀어 둔다.
6. GLB 검사: `python tools/inspect_glb.py web/BEI3AN-E.glb --expect BEI3ANHLE.AKOR,BEI3ANBLE.AKOR,BEI3ANPLE.AKOR`

Fusion 에서 직접 고칠 때는 F3D를 열어 사용자 변수·타임라인을 수정하고, 위 2번 대신 Fusion 에서 STEP·OBJ를 다시 내보낸 뒤 5번부터 진행한다.
