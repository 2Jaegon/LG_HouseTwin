# AERO-CATTOWER 편집 원본 (v01)

| 파일 | 내용 | 만든 프로그램 |
|---|---|---|
| `source/AERO-CATTOWER-floor.f3d` · `.step` · `.blend` | 바닥형(이동형). F3D 는 부품 컴포넌트별 편집 이력, STEP 은 같은 형상(이력 없음), BLEND 는 재질·인쇄 데칼·SKU variant (1개) | Fusion / Blender 5.3 |
| `source/textures/*.png` | 인쇄 데칼(투명 PNG)·흡입 그릴 무늬 텍스처(회색조, 재질 색과 곱함). 글꼴·도형으로 다시 그림 | `tools/make_decal.py` |
| `metadata/geometry-spec.json` | 출력별 부품 목록(최종 GLB mm 좌표)과 공식값·근거. 사진 추정은 `estimates`, 공식 자료에 없는 값은 null + reason | — |
| `metadata/build-config.json` | 출력·SKU·재질 역할·데칼·사진 구도·설치 시험·외관 채점·패키지 설정 | — |
| `metadata/photo-cameras.json` | 공식 사진마다 맞춘 핀홀 카메라 (렌더 비교용) | `tools/fit_camera.py` |

사진 추정 값 (6개): 캣 돔: 바깥 구 반지름 211(지름 422 는 공식) 중심 y 700·z -144, 테두리 면 기울기 25.9°(앞 입구 끝 y 616, 뒤 위 끝 y 800), 껍질 두께 10, 아랫면 둥근 목 y 538; 캣 돔 안: 바닥 y 562, 방석 윗면 y 574, 펠트 두께 6, 바깥 이음선(테두리 면에서 72 아래); 몸체 축 z -152: 반지름 127.2(y 30) → 102.5(y 503) 곧은 원뿔대, 세로 살 / 흰 윗부분 경계 y 392, 방사형 그릴 원뿔 → 반지름 57(y 539); 디딤판 베이스: 트랙 모양 z -319~340(길이 659), 폭 326, 두께 25, 몸체 자리 둥근 판 지름 264; 스툴(디딤판 원반): 축 z 217.2, 방석 지름 275.6·윗면 y 342·두께 24, 기둥 지름 54, 아래 퍼짐; 세로 살 둘레 110 개(어두운 틈 63 %), 그릴 방사형 살 48 개, LG 로고 y 448, 상태표시 점 줄 y 588·아이콘 줄 y 581.

## 좌표
- spec 좌표 = 최종 GLB mm: x 오른쪽, y 위(바닥 0), z 앞(+). 원점 = 출력 bbox 바닥 가운데.
- Fusion: cm 내부 단위, Z 위, 정면 -Y (Fusion X = x, Y = -z, Z = y). Blender: m (OBJ 0.001 배 한 번), Z 위, 정면 -Y. glTF 내보내기 Y 위, 정면 +Z.

## 다른 PC에서 다시 만들기
ZIP만 받았다면 레포 구조(`models/lg/air-purifier/AERO-CATTOWER/...`, `tools/modeling/air-purifier/...`)로 풀어 둔다.
1. Fusion 기본 설정 > General > API 에서 **Fusion MCP Server** 를 켠다 (포트 27182).
2. `python tools/modeling/air-purifier/run_family.py AERO-CATTOWER` (단계: decal, fusion, reopen, blender, inspect, fit, render, compare, qa, package).
3. 로그는 `_local/work/AERO-CATTOWER/<단계>.log`. Blender 경로가 다르면 환경 변수 `BLENDER`.
4. fit·render·compare 는 `_local/lge/air-purifier/gallery/` 의 공식 사진이 있어야 한다.
