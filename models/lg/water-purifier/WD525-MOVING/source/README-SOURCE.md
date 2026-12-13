# WD525-MOVING 편집 원본 (v01)

| 파일 | 내용 | 만든 프로그램 |
|---|---|---|
| `source/WD525-MOVING-desk.f3d` · `.step` · `.blend` | 데스크형(카운터 위). F3D 는 부품 컴포넌트별 편집 이력, STEP 은 같은 형상(이력 없음), BLEND 는 재질·인쇄 데칼·SKU variant (1개) | Fusion / Blender 5.3 |
| `source/textures/*.png` | 조작부 인쇄 데칼 (투명 PNG, 글꼴·도형으로 다시 그림) | `tools/make_decal.py` |
| `metadata/geometry-spec.json` | 출력별 부품 목록(최종 GLB mm 좌표)과 공식값·근거. 사진 추정은 `estimates`, 공식 자료에 없는 값은 null + reason | — |
| `metadata/build-config.json` | 출력·SKU·재질 역할·데칼·사진 구도·설치 시험·외관 채점·패키지 설정 | — |
| `metadata/photo-cameras.json` | 공식 사진마다 맞춘 핀홀 카메라 (렌더 비교용) | `tools/fit_camera.py` |

사진 추정 값 (9개): 출수탭 기둥 폭 57·앞면 z 211·아래 끝 259, 노즐 지름 9 (끝 247, z 191); 조작부(검은 머리) 폭 70, 앞면 y 386~409, 윗면 경사 19° 로 z 62 에서 꼭대기 460, 뒤로 z 28 에서 윗판과 만남; 검은 윗판 y 379~419 (두께 40), 아래 크롬 띠 3.5; 몸체 평면 = 양끝 반원(반지름 83~85) 트랙 모양; 무빙 띠 y 296~338, 몸체 앞 반원을 1 mm 감싸고 z 37 까지; 받침(로테이션 트레이) 폭 160, 앞부분 높이 4~34·앞 모서리 반지름 22, 몸체 밑판 높이 4~24·뒤 끝 z -238; 몸체 뒤 아래 모서리 반지름 35; 발 4개 지름 16·높이 4 (z +65·-167, x ±50); 옆 세로 이음선 z +55·-161 (양옆, 데칼).

## 좌표
- spec 좌표 = 최종 GLB mm: x 오른쪽, y 위(바닥 0), z 앞(+). 원점 = 출력 bbox 바닥 가운데.
- Fusion: cm 내부 단위, Z 위, 정면 -Y (Fusion X = x, Y = -z, Z = y). Blender: m (OBJ 0.001 배 한 번), Z 위, 정면 -Y. glTF 내보내기 Y 위, 정면 +Z.

## 다른 PC에서 다시 만들기
ZIP만 받았다면 레포 구조(`models/lg/water-purifier/WD525-MOVING/...`, `tools/modeling/water-purifier/...`)로 풀어 둔다.
1. Fusion 기본 설정 > General > API 에서 **Fusion MCP Server** 를 켠다 (포트 27182).
2. `python tools/modeling/water-purifier/run_family.py WD525-MOVING` (단계: decal, fusion, reopen, blender, inspect, fit, render, compare, qa, package).
3. 로그는 `_local/work/WD525-MOVING/<단계>.log`. Blender 경로가 다르면 환경 변수 `BLENDER`.
4. fit·render·compare 는 `_local/lge/water-purifier/gallery/` 의 공식 사진이 있어야 한다.
