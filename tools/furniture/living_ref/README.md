# 거실 레퍼런스 가구 모델링 도구 (2026-12-08)

거실 사진 9장을 보고 가구 16종(각 S·M·L)을 Blender 스크립트로 만들어 v2 가구 웹 패키지 형식으로 내보낸다.
결과 GLB·blend·ZIP은 저장소에 넣지 않는다 (용량·사진 저작권). 스크립트만 둔다. 목록·점수·상태는
`docs/furniture-living-ref-2026-12-08.md`.

## 순서
```
python make_textures.py <out>/textures                       # 배포 가능한 절차 텍스처 (사진 픽셀 없음)
blender -b --factory-startup --python bl_build.py -- --out <out> [--only 키 ...]
python review.py jobs --out <out>
blender -b --factory-startup --python bl_render.py -- --jobs <out>/jobs.json
python review.py compose --out <out> --refs <사진 1.png~9.png 폴더>
blender -b --factory-startup --python bl_verify.py -- --out <out>      # qa-glb.json (재열기 검수)
python package.py --out <out> --v2 <v2 패키지 폴더> --scores scores.json --dest <ZIP 폴더>
```

## 파일
| 파일 | 하는 일 |
|---|---|
| `designs.py` | 가구 목록(F01~F16), 재사용·보류·빌트인 후보, 치수 근거·재질·좌석·비교 카메라 (Blender 없이 읽힘) |
| `designs_parts.py` | 가구별 형상 함수 (Blender). 크기를 바꿔도 다리 굵기·좌면 높이·상판 두께는 그대로 |
| `bl_common.py` | bmesh 형상·UV·재질·경첩 문·GLB 내보내기·extras 패치 |
| `bl_build.py` | S·M·L 빌드 → `models/<id>/<id>.glb`, `blend/<키>.blend`, `build/<키>.json` |
| `bl_render.py` | GLB를 다시 열어 중립 조명 렌더 (썸네일·정면·사선·사진 각도·문 열림) |
| `review.py` | 렌더 작업 목록, 사진 비교 시트·썸네일 합성 |
| `bl_verify.py` | GLB 재열기 검수: 크기·바닥·원점·정면·텍스처·재질·문 애니메이션·열림 방향 |
| `package.py` | 카탈로그 추가분·웹 ZIP·소스 ZIP (기존 catalog.json은 덮어쓰지 않음) |
| `merge_catalog.py` | 기존 catalog.json + 추가분 → 새 파일 (id 겹치면 멈춤) |
| `scores.json` | 외형·재질 점수와 한 줄 근거 |

## 약속
- GLB: m, Y-up, 정면 +Z, 원점 = 바닥 외곽 중심. 메타데이터 mm. 배경·벽·바닥·카메라·조명 없음.
- 문: `Door_XX` 노드 + `<노드>_open` 애니메이션, 웹 `setDoorOpen`(rotation.y) 그대로. 왼쪽 경첩 −π/2, 오른쪽 +π/2.
  아래 경첩 플랩 문은 부모 `Door_XX_axis`를 돌려 로컬 Y = 가구 X축 (`worldAxis "X"`, `pivot "bottom_flap"`).
- 좌우는 가구 정면에 서서 볼 때 기준. 치수는 실측이 없어 전부 사진 기반 추정이며 근거를 폭·깊이·높이마다 적는다.
- 텍스처는 `make_textures.py`가 노이즈로 만든다 (사진 픽셀 없음). 벨벳은 glTF `KHR_materials_sheen`으로 결광을 낸다.
- 리뷰 렌더 조명: Khronos PBR Neutral, 노출 −0.7, 스튜디오 HDRI(채도 0) + 고른 회색 0.3. 바꿀 때는
  환경 변수 `LR_VIEW`, `LR_EXPOSURE`, `LR_AMBIENT` (스튜디오 HDRI는 위쪽이 어두워 회색을 빼면 크롬이 검게 비친다).
