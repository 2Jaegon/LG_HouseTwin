# ICE-WD72X 편집 원본 (v01)

| 파일 | 내용 | 만든 프로그램 |
|---|---|---|
| `source/ICE-WD72X-nocover.f3d` · `.step` · `.blend` | 데스크형(카운터 위). F3D 는 부품 컴포넌트별 편집 이력, STEP 은 같은 형상(이력 없음), BLEND 는 재질·인쇄 데칼·SKU variant (1개) | Fusion / Blender 5.3 |
| `source/ICE-WD72X-cover.f3d` · `.step` · `.blend` | 데스크형(카운터 위). F3D 는 부품 컴포넌트별 편집 이력, STEP 은 같은 형상(이력 없음), BLEND 는 재질·인쇄 데칼·SKU variant (2개) | Fusion / Blender 5.3 |
| `source/textures/*.png` | 조작부 인쇄 데칼 (투명 PNG, 글꼴·도형으로 다시 그림) | `tools/make_decal.py` |
| `metadata/geometry-spec.json` | 출력별 부품 목록(최종 GLB mm 좌표)과 공식값·근거. 사진 추정은 `estimates`, 공식 자료에 없는 값은 null + reason | — |
| `metadata/build-config.json` | 출력·SKU·재질 역할·데칼·사진 구도·설치 시험·외관 채점·패키지 설정 | — |
| `metadata/photo-cameras.json` | 공식 사진마다 맞춘 핀홀 카메라 (렌더 비교용) | `tools/fit_camera.py` |

사진 추정 값 (15개): 위 몸체(머리) 아랫면 y 252, 아래 몸체 앞면 z 155 (머리 돌출 93.5); 출수 링 지름 76·두께 15 (가운데 z 194.5), 출수구 지름 14 (z 214); 받침 y 2~30, 폭 238, 깊이 93.5 (머리 아래); 오목부 뒤판 폭 232 (양옆 흰 테두리 4); 발 4개 지름 16·높이 5 (z +125·-199, x ±90); 옆 통풍구 z +66~-139, y 32~102 (양옆, 데칼); 정면 LCD: WD723RH·WD721RE 95×51 (y 360~410), WD724RE 159×65 (y 350~416, 대각 172 = 사양표 17.3 cm 와 같음), LG y 438, 버튼 줄 y 332 (WD724RE 326) x ±17·±52, 아래 버튼 y 288; 위 몸체(머리) 아랫면 y 252, 아래 몸체 앞면 z 155 (머리 돌출 93.5); 출수 링 지름 76·두께 15 (가운데 z 194.5), 출수구 지름 14 (z 214); 받침 y 2~30, 폭 238, 깊이 93.5 (머리 아래); 오목부 뒤판 폭 232 (양옆 흰 테두리 4); 발 4개 지름 16·높이 5 (z +125·-199, x ±90); 옆 통풍구 z +66~-139, y 32~102 (양옆, 데칼); 정면 LCD: WD723RH·WD721RE 95×51 (y 360~410), WD724RE 159×65 (y 350~416, 대각 172 = 사양표 17.3 cm 와 같음), LG y 438, 버튼 줄 y 332 (WD724RE 326) x ±17·±52, 아래 버튼 y 288; 얼음 출수 가이드 판 50×74·두께 4 (뒤판에 붙음).

## 좌표
- spec 좌표 = 최종 GLB mm: x 오른쪽, y 위(바닥 0), z 앞(+). 원점 = 출력 bbox 바닥 가운데.
- Fusion: cm 내부 단위, Z 위, 정면 -Y (Fusion X = x, Y = -z, Z = y). Blender: m (OBJ 0.001 배 한 번), Z 위, 정면 -Y. glTF 내보내기 Y 위, 정면 +Z.

## 다른 PC에서 다시 만들기
ZIP만 받았다면 레포 구조(`models/lg/water-purifier/ICE-WD72X/...`, `tools/modeling/water-purifier/...`)로 풀어 둔다.
1. Fusion 기본 설정 > General > API 에서 **Fusion MCP Server** 를 켠다 (포트 27182).
2. `python tools/modeling/water-purifier/run_family.py ICE-WD72X` (단계: decal, fusion, reopen, blender, inspect, fit, render, compare, qa, package).
3. 로그는 `_local/work/ICE-WD72X/<단계>.log`. Blender 경로가 다르면 환경 변수 `BLENDER`.
4. fit·render·compare 는 `_local/lge/water-purifier/gallery/` 의 공식 사진이 있어야 한다.
