# AERO-BOOSTER 편집 원본 (v01)

| 파일 | 내용 | 만든 프로그램 |
|---|---|---|
| `source/AERO-BOOSTER-floor.f3d` · `.step` · `.blend` | 바닥형(이동형). F3D 는 부품 컴포넌트별 편집 이력, STEP 은 같은 형상(이력 없음), BLEND 는 재질·인쇄 데칼·SKU variant (1개) | Fusion / Blender 5.3 |
| `source/textures/*.png` | 인쇄 데칼(투명 PNG)·흡입 그릴 무늬 텍스처(회색조, 재질 색과 곱함). 글꼴·도형으로 다시 그림 | `tools/make_decal.py` |
| `metadata/geometry-spec.json` | 출력별 부품 목록(최종 GLB mm 좌표)과 공식값·근거. 사진 추정은 `estimates`, 공식 자료에 없는 값은 null + reason | — |
| `metadata/build-config.json` | 출력·SKU·재질 역할·데칼·사진 구도·설치 시험·외관 채점·패키지 설정 | — |
| `metadata/photo-cameras.json` | 공식 사진마다 맞춘 핀홀 카메라 (렌더 비교용) | `tools/fit_camera.py` |

사진 추정 값 (7개): 흰 받침판 반지름 133(지름 266)·높이 0~16; 목 반지름 90·y 15~60; 세로 살 몸체 y 57~710, 흰 목테 y 710~801(안쪽 반지름 113, 안에 검은 그릴 링 y 797); 클린 부스터 머리 = 축에 수직 반지름 120·축 방향 반지름 100 회전 타원체를 중심에서 7.0 위에서 자른 그릇(테 반지름 119.7), 중심 y 906, 자른 면(얼굴) 법선이 수직에서 앞으로 46°, 아래 진회색 기둥 반지름 60; 얼굴 안쪽 깊이 5, 흰 얼굴 원판 반지름 98(테 가운데보다 2 위), 파란 빛 띠 바깥 113; 몸체 세로 살 간격 약 7.2 mm, 어두운 틈 약 3.8 mm(렌더 평균 밝기를 사진에 맞춤); LG 로고 가운데 y 763, 폭 약 26 mm 회색.

## 좌표
- spec 좌표 = 최종 GLB mm: x 오른쪽, y 위(바닥 0), z 앞(+). 원점 = 출력 bbox 바닥 가운데.
- Fusion: cm 내부 단위, Z 위, 정면 -Y (Fusion X = x, Y = -z, Z = y). Blender: m (OBJ 0.001 배 한 번), Z 위, 정면 -Y. glTF 내보내기 Y 위, 정면 +Z.

## 다른 PC에서 다시 만들기
ZIP만 받았다면 레포 구조(`models/lg/air-purifier/AERO-BOOSTER/...`, `tools/modeling/air-purifier/...`)로 풀어 둔다.
1. Fusion 기본 설정 > General > API 에서 **Fusion MCP Server** 를 켠다 (포트 27182).
2. `python tools/modeling/air-purifier/run_family.py AERO-BOOSTER` (단계: decal, fusion, reopen, blender, inspect, fit, render, compare, qa, package).
3. 로그는 `_local/work/AERO-BOOSTER/<단계>.log`. Blender 경로가 다르면 환경 변수 `BLENDER`.
4. fit·render·compare 는 `_local/lge/air-purifier/gallery/` 의 공식 사진이 있어야 한다.
