# BUILTIN-WU523 편집 원본 (v01)

| 파일 | 내용 | 만든 프로그램 |
|---|---|---|
| `source/BUILTIN-WU523-body.f3d` · `.step` · `.blend` | 빌트인 본체(싱크대 아래). F3D 는 부품 컴포넌트별 편집 이력, STEP 은 같은 형상(이력 없음), BLEND 는 재질·인쇄 데칼·SKU variant (2개) | Fusion / Blender 5.3 |
| `source/BUILTIN-WU523-faucet.f3d` · `.step` · `.blend` | 빌트인 파우셋(상판). F3D 는 부품 컴포넌트별 편집 이력, STEP 은 같은 형상(이력 없음), BLEND 는 재질·인쇄 데칼·SKU variant (2개) | Fusion / Blender 5.3 |
| `source/textures/*.png` | 조작부 인쇄 데칼 (투명 PNG, 글꼴·도형으로 다시 그림) | `tools/make_decal.py` |
| `metadata/geometry-spec.json` | 출력별 부품 목록(최종 GLB mm 좌표)과 공식값·근거. 사진 추정은 `estimates`, 공식 자료에 없는 값은 null + reason | — |
| `metadata/build-config.json` | 출력·SKU·재질 역할·데칼·사진 구도·설치 시험·외관 채점·패키지 설정 | — |
| `metadata/photo-cameras.json` | 공식 사진마다 맞춘 핀홀 카메라 (렌더 비교용) | `tools/fit_camera.py` |

사진 추정 값 (8개): 세로 모서리 반지름 60, 위 검은 뚜껑 두께 28 (y 392~420, 윗모서리 r5), 아래 받침 높이 25·안쪽 8; 본체 색: 은색 몸통 + 검은 뚜껑 + 밝은 회색 받침, 두 SKU 같음; 앞면 LG 로고 x -34, y 361; 머리 두께 34 (y 230~264), 위에서 본 모양 = 폭 48 끝이 반원인 트랙(길이 188); 기둥 축 z -70 (머리 뒤 끝 -94 에서 24), 기둥 아래~머리 아래 230; 출수구 지름 13·길이 11 (y 219~230), 가운데 z 78 (앞 끝에서 16); 윗면 조작부 인쇄(LG·온수·용량·정수·연속·냉수·출수구살균·출수 버튼 링) 위치; 기둥 ThinQ 글자 y 85, 출수 쪽(+z).

## 좌표
- spec 좌표 = 최종 GLB mm: x 오른쪽, y 위(바닥 0), z 앞(+). 원점 = 출력 bbox 바닥 가운데.
- Fusion: cm 내부 단위, Z 위, 정면 -Y (Fusion X = x, Y = -z, Z = y). Blender: m (OBJ 0.001 배 한 번), Z 위, 정면 -Y. glTF 내보내기 Y 위, 정면 +Z.

## 다른 PC에서 다시 만들기
ZIP만 받았다면 레포 구조(`models/lg/water-purifier/BUILTIN-WU523/...`, `tools/modeling/water-purifier/...`)로 풀어 둔다.
1. Fusion 기본 설정 > General > API 에서 **Fusion MCP Server** 를 켠다 (포트 27182).
2. `python tools/modeling/water-purifier/run_family.py BUILTIN-WU523` (단계: decal, fusion, reopen, blender, inspect, fit, render, compare, qa, package).
3. 로그는 `_local/work/BUILTIN-WU523/<단계>.log`. Blender 경로가 다르면 환경 변수 `BLENDER`.
4. fit·render·compare 는 `_local/lge/water-purifier/gallery/` 의 공식 사진이 있어야 한다.
