# LIGHTON-CH 편집 원본 (v01)

| 파일 | 내용 | 만든 프로그램 |
|---|---|---|
| `source/LIGHTON-CH-desk.f3d` · `.step` · `.blend` | 데스크형(카운터 위). F3D 는 부품 컴포넌트별 편집 이력, STEP 은 같은 형상(이력 없음), BLEND 는 재질·인쇄 데칼·SKU variant (1개) | Fusion / Blender 5.3 |
| `source/textures/*.png` | 조작부 인쇄 데칼 (투명 PNG, 글꼴·도형으로 다시 그림) | `tools/make_decal.py` |
| `metadata/geometry-spec.json` | 출력별 부품 목록(최종 GLB mm 좌표)과 공식값·근거. 사진 추정은 `estimates`, 공식 자료에 없는 값은 null + reason | — |
| `metadata/build-config.json` | 출력·SKU·재질 역할·데칼·사진 구도·설치 시험·외관 채점·패키지 설정 | — |
| `metadata/photo-cameras.json` | 공식 사진마다 맞춘 핀홀 카메라 (렌더 비교용) | `tools/fit_camera.py` |

사진 추정 값 (7개): 사양표 깊이 425 를 출수 큐브 포함 전체로 읽음; 출수 큐브 돌출 62 → 본체 깊이 363; 출수 큐브 폭 66·높이 72 (263~335), x 가운데; 노즐 지름 12·길이 7, 큐브 앞에서 20 mm 뒤가 가운데; 발 4개 지름 18·높이 5 (x ±48, z +120·-180), 밑 띠 5~10 (3 mm 안쪽); 모서리 반지름 세로 3·윗면 3; 윗면 LCD(검은 창 53×38)·버튼 인쇄 위치와 앞면 LG 위치.

## 좌표
- spec 좌표 = 최종 GLB mm: x 오른쪽, y 위(바닥 0), z 앞(+). 원점 = 출력 bbox 바닥 가운데.
- Fusion: cm 내부 단위, Z 위, 정면 -Y (Fusion X = x, Y = -z, Z = y). Blender: m (OBJ 0.001 배 한 번), Z 위, 정면 -Y. glTF 내보내기 Y 위, 정면 +Z.

## 다른 PC에서 다시 만들기
ZIP만 받았다면 레포 구조(`models/lg/water-purifier/LIGHTON-CH/...`, `tools/modeling/water-purifier/...`)로 풀어 둔다.
1. Fusion 기본 설정 > General > API 에서 **Fusion MCP Server** 를 켠다 (포트 27182).
2. `python tools/modeling/water-purifier/run_family.py LIGHTON-CH` (단계: decal, fusion, reopen, blender, inspect, fit, render, compare, qa, package).
3. 로그는 `_local/work/LIGHTON-CH/<단계>.log`. Blender 경로가 다르면 환경 변수 `BLENDER`.
4. fit·render·compare 는 `_local/lge/water-purifier/gallery/` 의 공식 사진이 있어야 한다.
