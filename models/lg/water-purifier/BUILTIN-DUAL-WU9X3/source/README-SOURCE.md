# BUILTIN-DUAL-WU9X3 편집 원본 (v01)

| 파일 | 내용 | 만든 프로그램 |
|---|---|---|
| `source/BUILTIN-DUAL-WU9X3-body.f3d` · `.step` · `.blend` | 빌트인 본체(싱크대 아래). F3D 는 부품 컴포넌트별 편집 이력, STEP 은 같은 형상(이력 없음), BLEND 는 재질·인쇄 데칼·SKU variant (3개) | Fusion / Blender 5.3 |
| `source/BUILTIN-DUAL-WU9X3-faucet.f3d` · `.step` · `.blend` | 빌트인 파우셋(상판). F3D 는 부품 컴포넌트별 편집 이력, STEP 은 같은 형상(이력 없음), BLEND 는 재질·인쇄 데칼·SKU variant (3개) | Fusion / Blender 5.3 |
| `source/textures/*.png` | 조작부 인쇄 데칼 (투명 PNG, 글꼴·도형으로 다시 그림) | `tools/make_decal.py` |
| `metadata/geometry-spec.json` | 출력별 부품 목록(최종 GLB mm 좌표)과 공식값·근거. 사진 추정은 `estimates`, 공식 자료에 없는 값은 null + reason | — |
| `metadata/build-config.json` | 출력·SKU·재질 역할·데칼·사진 구도·설치 시험·외관 채점·패키지 설정 | — |
| `metadata/photo-cameras.json` | 공식 사진마다 맞춘 핀홀 카메라 (렌더 비교용) | `tools/fit_camera.py` |

사진 추정 값 (7개): 본체 모양은 BUILTIN-WU523 과 같음: 세로 모서리 r60, 검은 뚜껑 28 (윗모서리 r5), 받침 25·안쪽 8; 본체 색: 은색 몸통 + 검은 뚜껑 + 밝은 회색 받침, 세 SKU 같음; 앞면 LG 로고 x -34, y 361; 위 머리 두께 34 (y 230~264), 위에서 본 모양 폭 48 트랙, 출수구 지름 14 (y 215~230, z 77); 아래 스윙 팔 y 166~193, 길이 기둥 뒤~앞 끝 z 67 (위 머리 앞 끝보다 27 뒤), 출수구 지름 14 (y 151~166, z 53); 자세: 스윙 팔을 위 머리와 같은 방향(+z)으로 접음; 윗면 조작부 인쇄 위치(SKU별: WU923 온수 표시, WU823 Wi-Fi·UVnano 안심살균), 스윙 팔 끝 버튼 링.

## 좌표
- spec 좌표 = 최종 GLB mm: x 오른쪽, y 위(바닥 0), z 앞(+). 원점 = 출력 bbox 바닥 가운데.
- Fusion: cm 내부 단위, Z 위, 정면 -Y (Fusion X = x, Y = -z, Z = y). Blender: m (OBJ 0.001 배 한 번), Z 위, 정면 -Y. glTF 내보내기 Y 위, 정면 +Z.

## 다른 PC에서 다시 만들기
ZIP만 받았다면 레포 구조(`models/lg/water-purifier/BUILTIN-DUAL-WU9X3/...`, `tools/modeling/water-purifier/...`)로 풀어 둔다.
1. Fusion 기본 설정 > General > API 에서 **Fusion MCP Server** 를 켠다 (포트 27182).
2. `python tools/modeling/water-purifier/run_family.py BUILTIN-DUAL-WU9X3` (단계: decal, fusion, reopen, blender, inspect, fit, render, compare, qa, package).
3. 로그는 `_local/work/BUILTIN-DUAL-WU9X3/<단계>.log`. Blender 경로가 다르면 환경 변수 `BLENDER`.
4. fit·render·compare 는 `_local/lge/water-purifier/gallery/` 의 공식 사진이 있어야 한다.
