# BEF3ASML-E 편집 원본 (v01)

형상 그룹 하나에 원본 1벌입니다. 대상은 BEF3ASMLE·BEF3ASMLOE(매트라인 무광블랙, 와이드존) 두 SKU 입니다.

- **BEI3ASML-OE 와 같은 것:** 검은 유리 575×515 mm 한 장(조작부 이음선·색 띠 없음, 프레임리스), 하부 본체, 고정 부품, 환기구, 나사, 높이, 타공, 매트라인 재질, 인쇄 회색 60.
- **다른 것:**
  - 유리 모서리: R9.5 (이 SKU 사진으로 잰 추정값)
  - 화구 표시: 와이드존 경계선 3줄, 전·후면 + 표시, 우측 18 cm 표시선
  - 조작부: 첫 선택 상자 왼쪽에 WIDE 아이콘
- **variant:** 두 SKU 의 공식 사진·재질·인쇄가 같아 공용 GLB 하나로 만들었습니다. BLEND/GLB 에는 SKU 이름의 유리 재질 variant 2개(값 같음)를 둡니다.

| 파일 | 내용 | 만든 프로그램 |
|---|---|---|
| `source/BEF3ASML-E.f3d` | 편집 이력(타임라인)·사용자 변수가 있는 Fusion 원본. 부품 컴포넌트: CeramicGlass(유리 한 장, 모서리 R9.5), LowerBody, FrontClips, Screws, 검사용 Check_Cutout·Check_UnderClearance·Check_WallClearance·Check_HoodClearance | Autodesk Fusion 2706.1.17 |
| `source/BEF3ASML-E.step` | 같은 형상의 STEP (편집 이력 없음, 부품 이름 유지) | Fusion 내보내기 |
| `source/BEF3ASML-E.blend` | 재질·인쇄·SKU variant. 텍스처는 파일 안에 묶여 있음 (외부 경로 필요 없음) | Blender 5.3.0 |
| `source/textures/BEF3ASML-E_print.png` | 유리 위 인쇄 (투명 PNG, 5 px/mm). 회색 60 글자·선, 빨간 7세그먼트·표시등, 와이드존 표시, WIDE 아이콘, 끓음 알림 블록 | `tools/make_print.py` + `tools/prints/BEF3ASML-E.py` |
| `metadata/geometry-spec.json` | 모든 치수와 근거(공식·계산·사진 추정·가정). 항목별 위치는 아래 목록 참고 | — |

`metadata/geometry-spec.json` 에서 항목을 찾는 곳:
- 한 장 유리: `glass_layout`
- 모서리 반경: `glass_corner_radius`
- 와이드존 표시: `burner_marks`
- 조작부 인쇄·WIDE 아이콘: `control_print`
- 넣지 않은 유리 제작사 마크: `maker_mark`

## 좌표
- Fusion: mm, Z 위, 정면(조작부) -Y, 원점 = 조리대 접촉면 가운데 (z=0 이 조리대 윗면).
- Blender: m (OBJ 를 불러올 때 0.001 배를 한 번만 적용), Z 위, 정면 -Y. glTF 로 내보내면 Y 위, 정면 +Z 로 바뀐다.

## Blender 에서 보기
- `source/BEF3ASML-E.blend` 를 열면 Material Preview 보기로 색·인쇄가 바로 보인다. Solid 보기로 바꿔도 부품 색은 보인다(인쇄는 안 보임).
- variant 2개(BEF3ASMLE.AKOR·BEF3ASMLOE.AKOR)는 재질 값이 같아 바꿔도 모양이 같다. 확인 방법:
  1. Edit > Preferences > Add-ons > glTF 2.0 에서 **Material Variants** 를 켠다.
  2. 3D 화면 `N` 패널의 **glTF Variants** 를 본다.

## 다른 PC에서 다시 만들기
스크립트는 모든 모델이 같이 쓴다. 이 모델만의 값은 다음 파일에만 있다.
- 치수: `metadata/geometry-spec.json`
- SKU·색·재질·문구: `metadata/build-config.json`
- 인쇄 배치: `tools/prints/BEF3ASML-E.py`
- 설치 규칙: `tools/bef3asml_e_install.py` 가 만든다.

ZIP만 받았다면 레포 구조(`models/lg/induction/BEF3ASML-E/...`, `tools/modeling/induction/...`)로 풀어 둔다.

1. Fusion 을 켜고 기본 설정 > General > API 에서 **Fusion MCP Server** 를 켠다 (포트 27182).
2. 전체를 다시 만든다: `python tools/modeling/induction/run_family.py BEF3ASML-E print,fusion,reopen,blender,inspect`
   - 기존 파일을 덮지 않고 비교만 하려면 `--out <임시 폴더>` 를 붙인다.
   - 단계별 로그는 `_local/work/BEF3ASML-E/<단계>.log` 에 남는다. Blender 경로가 다르면 환경 변수 `BLENDER` 로 지정한다.
3. 인쇄 텍스처에는 Windows 맑은 고딕 글꼴이 필요하다.

Fusion 에서 직접 고칠 때의 순서:
1. F3D 를 열어 사용자 변수·타임라인을 고친다.
2. Fusion 에서 STEP 과 부품별 OBJ(mm)를 `_local/work/BEF3ASML-E/obj/` 로 다시 내보낸다.
3. `run_family.py BEF3ASML-E blender,inspect` 를 실행한다.
