# PLUS-2T 편집 원본 (v01)

| 파일 | 내용 | 만든 프로그램 |
|---|---|---|
| `source/PLUS-2T-floor.f3d` · `.step` · `.blend` | 바닥형(이동형). F3D 는 부품 컴포넌트별 편집 이력, STEP 은 같은 형상(이력 없음), BLEND 는 재질·인쇄 데칼·SKU variant (3개) | Fusion / Blender 5.3 |
| `source/textures/*.png` | 인쇄 데칼(투명 PNG)·흡입 그릴 무늬 텍스처(회색조, 재질 색과 곱함). 글꼴·도형으로 다시 그림 | `tools/make_decal.py` |
| `metadata/geometry-spec.json` | 출력별 부품 목록(최종 GLB mm 좌표)과 공식값·근거. 사진 추정은 `estimates`, 공식 자료에 없는 값은 null + reason | — |
| `metadata/build-config.json` | 출력·SKU·재질 역할·데칼·사진 구도·설치 시험·외관 채점·패키지 설정 | — |
| `metadata/photo-cameras.json` | 공식 사진마다 맞춘 핀홀 카메라 (렌더 비교용) | `tools/fit_camera.py` |

사진 추정 값 (6개): 받침(검정) 반지름 182·높이 0~15; 각 단 위가 좁은 원뿔대: 아래 단 반지름 188→178, 위 단 174→164, 부스터 161; 아래 단 흰 몸체 y 15~480, 위 단 y 560~1000; 두 단 사이 검은 링 반지름 177·y 480~560; 몸체-부스터 이음 y 1000~1010, 부스터 윗면 토출 그릴 반지름 156·표시부 원판 반지름 86; 흡입 구멍 무늬: 각 단 아래 약 70 %, 위로 갈수록 성기게(4단 띠).

## 좌표
- spec 좌표 = 최종 GLB mm: x 오른쪽, y 위(바닥 0), z 앞(+). 원점 = 출력 bbox 바닥 가운데.
- Fusion: cm 내부 단위, Z 위, 정면 -Y (Fusion X = x, Y = -z, Z = y). Blender: m (OBJ 0.001 배 한 번), Z 위, 정면 -Y. glTF 내보내기 Y 위, 정면 +Z.

## 다른 PC에서 다시 만들기
ZIP만 받았다면 레포 구조(`models/lg/air-purifier/PLUS-2T/...`, `tools/modeling/air-purifier/...`)로 풀어 둔다.
1. Fusion 기본 설정 > General > API 에서 **Fusion MCP Server** 를 켠다 (포트 27182).
2. `python tools/modeling/air-purifier/run_family.py PLUS-2T` (단계: decal, fusion, reopen, blender, inspect, fit, render, compare, qa, package).
3. 로그는 `_local/work/PLUS-2T/<단계>.log`. Blender 경로가 다르면 환경 변수 `BLENDER`.
4. fit·render·compare 는 `_local/lge/air-purifier/gallery/` 의 공식 사진이 있어야 한다.
