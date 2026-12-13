# AERO-TOWER 편집 원본 (v01)

| 파일 | 내용 | 만든 프로그램 |
|---|---|---|
| `source/AERO-TOWER-floor.f3d` · `.step` · `.blend` | 바닥형(이동형). F3D 는 부품 컴포넌트별 편집 이력, STEP 은 같은 형상(이력 없음), BLEND 는 재질·인쇄 데칼·SKU variant (1개) | Fusion / Blender 5.3 |
| `source/textures/*.png` | 인쇄 데칼(투명 PNG)·흡입 그릴 무늬 텍스처(회색조, 재질 색과 곱함). 글꼴·도형으로 다시 그림 | `tools/make_decal.py` |
| `metadata/geometry-spec.json` | 출력별 부품 목록(최종 GLB mm 좌표)과 공식값·근거. 사진 추정은 `estimates`, 공식 자료에 없는 값은 null + reason | — |
| `metadata/build-config.json` | 출력·SKU·재질 역할·데칼·사진 구도·설치 시험·외관 채점·패키지 설정 | — |
| `metadata/photo-cameras.json` | 공식 사진마다 맞춘 핀홀 카메라 (렌더 비교용) | `tools/fit_camera.py` |

사진 추정 값 (6개): 세이프 플레이트 지름 354, 가장자리 두께 3 → 안쪽 14 로 올라가는 낮은 원뿔, 안쪽 밝은 고리 118~137; 본체가 플레이트 위로 올라간 높이 20 → GLB 높이 1140; 본체: 아래 진회색 고리 반지름 121·높이 14, 세로 살 아래 끝 19 에서 가장 넓고(265) 위로 곧게 좁아져 꼭대기 반지름 71, 세로 살 위 끝 335; 앞뒤로 뚫린 홈 폭 34, 아래 끝(U) 본체 높이 458; 진한 베이지 조작부(반폭 28, 높이 346~489), 파란 표시 링 지름 45(가운데 388), LG 로고 435; 세로 살 둘레 111 개(아래로 갈수록 간격이 넓어짐), 어두운 틈 약 45 %.

## 좌표
- spec 좌표 = 최종 GLB mm: x 오른쪽, y 위(바닥 0), z 앞(+). 원점 = 출력 bbox 바닥 가운데.
- Fusion: cm 내부 단위, Z 위, 정면 -Y (Fusion X = x, Y = -z, Z = y). Blender: m (OBJ 0.001 배 한 번), Z 위, 정면 -Y. glTF 내보내기 Y 위, 정면 +Z.

## 다른 PC에서 다시 만들기
ZIP만 받았다면 레포 구조(`models/lg/air-purifier/AERO-TOWER/...`, `tools/modeling/air-purifier/...`)로 풀어 둔다.
1. Fusion 기본 설정 > General > API 에서 **Fusion MCP Server** 를 켠다 (포트 27182).
2. `python tools/modeling/air-purifier/run_family.py AERO-TOWER` (단계: decal, fusion, reopen, blender, inspect, fit, render, compare, qa, package).
3. 로그는 `_local/work/AERO-TOWER/<단계>.log`. Blender 경로가 다르면 환경 변수 `BLENDER`.
4. fit·render·compare 는 `_local/lge/air-purifier/gallery/` 의 공식 사진이 있어야 한다.
