# AERO-HIT 편집 원본 (v01)

| 파일 | 내용 | 만든 프로그램 |
|---|---|---|
| `source/AERO-HIT-floor.f3d` · `.step` · `.blend` | 바닥형(이동형). F3D 는 부품 컴포넌트별 편집 이력, STEP 은 같은 형상(이력 없음), BLEND 는 재질·인쇄 데칼·SKU variant (1개) | Fusion / Blender 5.3 |
| `source/textures/*.png` | 인쇄 데칼(투명 PNG)·흡입 그릴 무늬 텍스처(회색조, 재질 색과 곱함). 글꼴·도형으로 다시 그림 | `tools/make_decal.py` |
| `metadata/geometry-spec.json` | 출력별 부품 목록(최종 GLB mm 좌표)과 공식값·근거. 사진 추정은 `estimates`, 공식 자료에 없는 값은 null + reason | — |
| `metadata/build-config.json` | 출력·SKU·재질 역할·데칼·사진 구도·설치 시험·외관 채점·패키지 설정 | — |
| `metadata/photo-cameras.json` | 공식 사진마다 맞춘 핀홀 카메라 (렌더 비교용) | `tools/fit_camera.py` |

사진 추정 값 (5개): 흰 받침판 반지름 120·높이 0~12, 흰 목 반지름 110·y 11~46; 흰 몸체 곧은 원통 y 51~492(아래 끝 짧게 둥글게), 위 테 안쪽 반지름 114; 윗면 검은 그릴(테보다 낮음 y 486), 흰 표시 원판 반지름 88.8 가 가장 높음(공식 높이 500); 흡입 구멍: 몸체 위 약 20 % 민무늬, 아래로 촘촘(구멍 지름 약 2, 간격 약 5 mm), 맨 아래 띠는 옅은 돋을무늬; LG 로고 가운데 높이 y 450, 폭 약 26 mm 회색.

## 좌표
- spec 좌표 = 최종 GLB mm: x 오른쪽, y 위(바닥 0), z 앞(+). 원점 = 출력 bbox 바닥 가운데.
- Fusion: cm 내부 단위, Z 위, 정면 -Y (Fusion X = x, Y = -z, Z = y). Blender: m (OBJ 0.001 배 한 번), Z 위, 정면 -Y. glTF 내보내기 Y 위, 정면 +Z.

## 다른 PC에서 다시 만들기
ZIP만 받았다면 레포 구조(`models/lg/air-purifier/AERO-HIT/...`, `tools/modeling/air-purifier/...`)로 풀어 둔다.
1. Fusion 기본 설정 > General > API 에서 **Fusion MCP Server** 를 켠다 (포트 27182).
2. `python tools/modeling/air-purifier/run_family.py AERO-HIT` (단계: decal, fusion, reopen, blender, inspect, fit, render, compare, qa, package).
3. 로그는 `_local/work/AERO-HIT/<단계>.log`. Blender 경로가 다르면 환경 변수 `BLENDER`.
4. fit·render·compare 는 `_local/lge/air-purifier/gallery/` 의 공식 사진이 있어야 한다.
