# WALLFIT-S 편집 원본 (v01)

| 파일 | 내용 | 만든 프로그램 |
|---|---|---|
| `source/WALLFIT-S-perf-stand.f3d` · `.step` · `.blend` | 스탠드형(월핏, 바닥에 하단 스탠드). F3D 는 부품 컴포넌트별 편집 이력, STEP 은 같은 형상(이력 없음), BLEND 는 재질·인쇄 데칼·SKU variant (1개) | Fusion / Blender 5.3 |
| `source/WALLFIT-S-slat-stand.f3d` · `.step` · `.blend` | 스탠드형(월핏, 바닥에 하단 스탠드). F3D 는 부품 컴포넌트별 편집 이력, STEP 은 같은 형상(이력 없음), BLEND 는 재질·인쇄 데칼·SKU variant (1개) | Fusion / Blender 5.3 |
| `source/textures/*.png` | 인쇄 데칼(투명 PNG)·흡입 그릴 무늬 텍스처(회색조, 재질 색과 곱함). 글꼴·도형으로 다시 그림 | `tools/make_decal.py` |
| `metadata/geometry-spec.json` | 출력별 부품 목록(최종 GLB mm 좌표)과 공식값·근거. 사진 추정은 `estimates`, 공식 자료에 없는 값은 null + reason | — |
| `metadata/build-config.json` | 출력·SKU·재질 역할·데칼·사진 구도·설치 시험·외관 채점·패키지 설정 | — |
| `metadata/photo-cameras.json` | 공식 사진마다 맞춘 핀홀 카메라 (렌더 비교용) | `tools/fit_camera.py` |

사진 추정 값 (12개): 위 띠 높이 48(띠 아래 = 앞 커버·뒤 몸체), 띠 윗 모서리 둥글기 4, 몸체 밑 모서리 둥글기 8; 평면 트랙 모양(양끝 반원 r 90 = 깊이/2), 앞 커버가 앞면과 양끝 반원을 감싸 z -3 까지, 뒤 절반은 민무늬 몸체(커버보다 0.6 안쪽); 윗면 배출구: 테 11·깊이 10, 앞쪽 검은 그릴(살 간격 7.5), 뒤쪽 풍향 조절기(닫힘, z -19 뒤); 하단 스탠드: 은색 둥근 관 지름 17, 좌우 x ±222, 앞뒤 기둥 z ±72, 위 꺾임 둥글기 38(뒤집은 U, 앞뒤 방향); 상태표시부 가로 막대 176 x 9(가운데 y 587), LG 로고 x -203·y 598; AS186LSAA 타공: 네모 구멍 4.4, 간격 7.2037 x 7.1, 위 16·아래 11 는 구멍 없음; 위 띠 높이 48(띠 아래 = 앞 커버·뒤 몸체), 띠 윗 모서리 둥글기 4, 몸체 밑 모서리 둥글기 8; 평면 트랙 모양(양끝 반원 r 90 = 깊이/2), 앞 커버가 앞면과 양끝 반원을 감싸 z -3 까지, 뒤 절반은 민무늬 몸체(커버보다 0.6 안쪽); 윗면 배출구: 테 11·깊이 10, 앞쪽 검은 그릴(살 간격 7.5), 뒤쪽 풍향 조절기(닫힘, z -19 뒤); 하단 스탠드: 은색 둥근 관 지름 17, 좌우 x ±222, 앞뒤 기둥 z ±72, 위 꺾임 둥글기 38(뒤집은 U, 앞뒤 방향); 상태표시부 가로 막대 176 x 9(가운데 y 587), LG 로고 x -203·y 598; AS185LGAA 세로 슬랫: 앞 커버 둘레 51 개(간격 12.99), 어두운 틈 약 47 %(렌더 평균 밝기를 사진 155 에 맞춤).

## 좌표
- spec 좌표 = 최종 GLB mm: x 오른쪽, y 위(바닥 0), z 앞(+). 원점 = 출력 bbox 바닥 가운데.
- Fusion: cm 내부 단위, Z 위, 정면 -Y (Fusion X = x, Y = -z, Z = y). Blender: m (OBJ 0.001 배 한 번), Z 위, 정면 -Y. glTF 내보내기 Y 위, 정면 +Z.

## 다른 PC에서 다시 만들기
ZIP만 받았다면 레포 구조(`models/lg/air-purifier/WALLFIT-S/...`, `tools/modeling/air-purifier/...`)로 풀어 둔다.
1. Fusion 기본 설정 > General > API 에서 **Fusion MCP Server** 를 켠다 (포트 27182).
2. `python tools/modeling/air-purifier/run_family.py WALLFIT-S` (단계: decal, fusion, reopen, blender, inspect, fit, render, compare, qa, package).
3. 로그는 `_local/work/WALLFIT-S/<단계>.log`. Blender 경로가 다르면 환경 변수 `BLENDER`.
4. fit·render·compare 는 `_local/lge/air-purifier/gallery/` 의 공식 사진이 있어야 한다.
