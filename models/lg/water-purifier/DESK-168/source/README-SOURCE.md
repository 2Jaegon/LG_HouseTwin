# DESK-168 편집 원본 (v01)

| 파일 | 내용 | 만든 프로그램 |
|---|---|---|
| `source/DESK-168-desk.f3d` · `.step` · `.blend` | 데스크형(카운터 위). F3D 는 부품 컴포넌트별 편집 이력, STEP 은 같은 형상(이력 없음), BLEND 는 재질·인쇄 데칼·SKU variant (5개) | Fusion / Blender 5.3 |
| `source/textures/*.png` | 조작부 인쇄 데칼 (투명 PNG, 글꼴·도형으로 다시 그림) | `tools/make_decal.py` |
| `metadata/geometry-spec.json` | 출력별 부품 목록(최종 GLB mm 좌표)과 공식값·근거. 사진 추정은 `estimates`, 공식 자료에 없는 값은 null + reason | — |
| `metadata/build-config.json` | 출력·SKU·재질 역할·데칼·사진 구도·설치 시험·외관 채점·패키지 설정 | — |
| `metadata/photo-cameras.json` | 공식 사진마다 맞춘 핀홀 카메라 (렌더 비교용) | `tools/fit_camera.py` |

사진 추정 값 (10개): 머리(출수부) 폭 97 mm, x 가운데; 머리 뒤 끝: 본체 앞면에서 129.6 mm 뒤 (z 27.9); 머리 아래 끝 높이 255 mm; 출수구 크롬 블록 폭 69·높이 15 (240.5~255.5)·앞뒤 157.5~220.5; 노즐 지름 16, 가운데 z 212, 끝 높이 226; 밑판 x ±75, 높이 6~16.5, 앞뒤 6 mm 안쪽; 뒤 발 지름 19 (x ±50, z -170), 앞 발판 z 63~150 (x ±60 은 추정); 옆판: 앞뒤 6 mm·위아래 6 mm 안쪽 테두리 선; 아래 앞판(Fascia) 위 끝 254.5 = 머리 아래 끝; 모서리 반지름 4 mm(세로)·2 mm(윗면).

## 좌표
- spec 좌표 = 최종 GLB mm: x 오른쪽, y 위(바닥 0), z 앞(+). 원점 = 출력 bbox 바닥 가운데.
- Fusion: cm 내부 단위, Z 위, 정면 -Y (Fusion X = x, Y = -z, Z = y). Blender: m (OBJ 0.001 배 한 번), Z 위, 정면 -Y. glTF 내보내기 Y 위, 정면 +Z.

## 다른 PC에서 다시 만들기
ZIP만 받았다면 레포 구조(`models/lg/water-purifier/DESK-168/...`, `tools/modeling/water-purifier/...`)로 풀어 둔다.
1. Fusion 기본 설정 > General > API 에서 **Fusion MCP Server** 를 켠다 (포트 27182).
2. `python tools/modeling/water-purifier/run_family.py DESK-168` (단계: decal, fusion, reopen, blender, inspect, fit, render, compare, qa, package).
3. 로그는 `_local/work/DESK-168/<단계>.log`. Blender 경로가 다르면 환경 변수 `BLENDER`.
4. fit·render·compare 는 `_local/lge/water-purifier/gallery/` 의 공식 사진이 있어야 한다.
