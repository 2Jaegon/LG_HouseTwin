# LIGHTON-S 편집 원본 (v01)

| 파일 | 내용 | 만든 프로그램 |
|---|---|---|
| `source/LIGHTON-S-desk.f3d` · `.step` · `.blend` | 데스크형(카운터 위). F3D 는 부품 컴포넌트별 편집 이력, STEP 은 같은 형상(이력 없음), BLEND 는 재질·인쇄 데칼·SKU variant (2개) | Fusion / Blender 5.3 |
| `source/textures/*.png` | 조작부 인쇄 데칼 (투명 PNG, 글꼴·도형으로 다시 그림) | `tools/make_decal.py` |
| `metadata/geometry-spec.json` | 출력별 부품 목록(최종 GLB mm 좌표)과 공식값·근거. 사진 추정은 `estimates`, 공식 자료에 없는 값은 null + reason | — |
| `metadata/build-config.json` | 출력·SKU·재질 역할·데칼·사진 구도·설치 시험·외관 채점·패키지 설정 | — |
| `metadata/photo-cameras.json` | 공식 사진마다 맞춘 핀홀 카메라 (렌더 비교용) | `tools/fit_camera.py` |

사진 추정 값 (8개): 출수 큐브 앞으로 돌출 62 mm (bbox 깊이 292 의 일부); 출수 큐브 폭 64, x 가운데; 출수 큐브 높이 72 (258~330); 노즐 지름 12·길이 7, 큐브 앞에서 20 mm 뒤가 가운데; 밑판 높이 3.5, 앞 12·뒤 11.5 안쪽, x ±63; 앞판(베이지) 두께 1, 옆·위는 흰색 몸체; 모서리 반지름 세로 3·윗면 1.5; 윗면 인쇄 위치(표시창 120 ml·버튼)와 앞면 LG 로고 위치.

## 좌표
- spec 좌표 = 최종 GLB mm: x 오른쪽, y 위(바닥 0), z 앞(+). 원점 = 출력 bbox 바닥 가운데.
- Fusion: cm 내부 단위, Z 위, 정면 -Y (Fusion X = x, Y = -z, Z = y). Blender: m (OBJ 0.001 배 한 번), Z 위, 정면 -Y. glTF 내보내기 Y 위, 정면 +Z.

## 다른 PC에서 다시 만들기
ZIP만 받았다면 레포 구조(`models/lg/water-purifier/LIGHTON-S/...`, `tools/modeling/water-purifier/...`)로 풀어 둔다.
1. Fusion 기본 설정 > General > API 에서 **Fusion MCP Server** 를 켠다 (포트 27182).
2. `python tools/modeling/water-purifier/run_family.py LIGHTON-S` (단계: decal, fusion, reopen, blender, inspect, fit, render, compare, qa, package).
3. 로그는 `_local/work/LIGHTON-S/<단계>.log`. Blender 경로가 다르면 환경 변수 `BLENDER`.
4. fit·render·compare 는 `_local/lge/water-purifier/gallery/` 의 공식 사진이 있어야 한다.
