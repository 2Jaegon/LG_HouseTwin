# 정수기 다음 작업

- **상태 (2026-12-06):** v01 완료 10/10 그룹 (DESK-168, LIGHTON-S, LIGHTON-CH, SLIM-WD522, WD525-MOVING, ICE-WD72X, STAND-SLIM-WS511, STAND-WS513, BUILTIN-WU523, BUILTIN-DUAL-WU9X3). 공용 파이프라인 `tools/modeling/water-purifier/`.
- **막힌 것:** 없음. 20개 SKU 모두 v01 (push·웹 반영은 하지 않음, 웹개발자 결정 대기).
- **다음 그룹:** 없음 (10개 완료).

## 이번 대상 20개 (사용자 확정 2026-12-05, 커밋 18dc3f94)
선정 규칙·대안·경계·구매/구독 구분은 `candidates.md`. 요약: 구매 목록 카드당 SKU 1개, 빌트인 5·스탠드 2 카드 전부 + 데스크 13개(최신순 상위 5, 판매량순 상위 5, 상하좌우·음성인식·냉정 판매량순 1위).

## 그룹 표 (한 줄에 한 그룹)
| 순서 | family_id | SKU(수) | 설치 | 사양표 W×H×D mm | 상태 | GLB 예상 |
|---|---|---|---|---|---|---|
| 1 | DESK-168 | WD520VHT·WD523VCT·WD520AWB·WD524VHMT·WD323ACB (5) | 데스크 | 168 x 398 x 400 | **v01 완료** | 1개 `DESK-168-desk.glb` 168×418×485(출수부 포함), variant 5 (색 역할 4 + 조작부 인쇄 5종) |
| 2 | LIGHTON-S | WD121MCB·WD221MCB (2) | 데스크 | 132 x 358 x 230 | **v01 완료** | 1개 `LIGHTON-S-desk.glb` 132×358×292(큐브 돌출 62 사진 추정), variant 2 (윗면 인쇄) |
| 3 | LIGHTON-CH | WD520MH (1) | 데스크 | 132 x 363 x 425 | **v01 완료** | 1개 `LIGHTON-CH-desk.glb` 132×363×425(사양표 깊이를 큐브 포함으로 읽음), variant 1 |
| 4 | SLIM-WD522 | WD522MH (1) | 데스크 | 132 x 363 x 451 | **v01 완료** | 1개 `SLIM-WD522-desk.glb` 132×363×451(L자 몸체·검은 조작판·물받이), variant 1 |
| 5 | WD525-MOVING | WD525ACB (1) | 데스크 | 170 x 419 x 550 | **v01 완료** | GLB 1개 WD525-MOVING-desk 170×460×550 (전체 높이 460 = 설치가이드 그림, 몸체 419 = 사양표), SKU 1개 WD525ACB, 치수 편차 0, 외관 90, 웹 검사 GLB 대체(DESK-168 기준) |
| 6 | ICE-WD72X | WD723RH·WD724RE·WD721RE (3) | 데스크 | 240 x 465 x 497 | **v01 완료** | GLB 2개: ICE-WD72X-nocover(WD723RH) · ICE-WD72X-cover(WD724RE·WD721RE) 둘 다 240×465×497, SKU 3개, 치수 편차 0, 외관 90/90/90, 웹 검사 GLB 대체(DESK-168 기준) |
| 7 | STAND-SLIM-WS511 | WS511SH (1) | 스탠드(바닥) | 260 x 1,158 x 467 | **v01 완료** | GLB 1개 STAND-SLIM-WS511-stand 260×1158×467, SKU 1개 WS511SH, 치수 편차 0, 외관 90, 스탠드형 첫 그룹 브라우저 로더 검사 통과 |
| 8 | STAND-WS513 | WS513SH (1) | 스탠드(바닥) | 360 x 1,257 x 462 | **v01 완료** | GLB 1개 STAND-WS513-stand 360×1257×462, SKU 1개 WS513SH, 치수 편차 0, 외관 90, 웹 검사 GLB 대체(STAND-SLIM-WS511 기준) |
| 9 | BUILTIN-WU523 | WU523AWB·WU523ACB (2) | 빌트인 | 본체 170 x 420 x 410, 파우셋 Ø48 x 264 x 188 | **v01 완료** | GLB 2개: BUILTIN-WU523-body 170×420×410(builtin_body) + BUILTIN-WU523-faucet 48×264×188(builtin_faucet, companions offset [0, 0.85, -0.03]), SKU 2개, 치수 편차 0, 외관 90/90, 빌트인 첫 그룹 브라우저 로더 검사 통과(본체 + companions) |
| 10 | BUILTIN-DUAL-WU9X3 | WU923AS·WU923ACB·WU823AS (3) | 빌트인 | 본체 170 x 420 x 410, 파우셋 Ø48 x 264 x 188 | **v01 완료** | GLB 2개: BUILTIN-DUAL-WU9X3-body 170×420×410(builtin_body) + BUILTIN-DUAL-WU9X3-faucet 48×264×188(builtin_faucet, 두 팔 접은 자세, 스윙 팔 따로 된 메시, companions offset [0, 0.85, -0.03]), SKU 3개, 치수 편차 0, 외관 90/90/90, 웹 검사 GLB 대체(BUILTIN-WU523 기준), WU923AWB 는 기존 파일 유지 |

순서 규칙: 가장 표준적인 데스크 형상(판매량 1·2위인 G1)으로 파이프라인을 만들고, 데스크 소형→대형, 스탠드(새 설치 방식), 빌트인(새 설치 방식 + 웹 기존 키 교체) 순. 후보 조사의 G 번호와 순서가 다르다(`candidate_group` 필드).

자기 그룹만 읽는다(괄호 안 숫자는 순서-1):

```
python -X utf8 -c "import json;t=json.load(open('docs/modeling/water-purifier/targets.json',encoding='utf-8'));print(json.dumps(t['groups'][0],ensure_ascii=False,indent=1))"
```

설치 기준값은 `targets.json` `install_guide`(LG 공식 '정수기 설치가이드' 페이지 본문, 2026-12-05).

## 공식 설치 기준 (설치 QA 에 쓰는 값)
출처: https://www.lge.co.kr/story/user-guide/lg-water-purifiers-install-guide (본문 글. 사이즈 그림은 이미지라 저장 승인 뒤 확인)
- **데스크:** 제품 위 최소 150 mm(총 62 cm 높이), 벽 쪽 10 mm, 옆 100 mm 이상. 미확보 시 설치 불가. 배수호스 연결을 위해 싱크대 타공(9~10 / 15 mm)이 필요한 모델 있음.
- **스탠드:** 벽과 100~150 mm, 가구장 안이면 위 350 mm 이상, 제품 아래가 바닥에 직접 닿아야 함(슬라이딩 선반 불가).
- **빌트인:** 싱크볼(또는 상판) 타공 Ø28, 데코링 Ø52, 싱크볼 아래 파우셋 고정 여유 102 × 70, 출수구–본체 거리 최대 730 mm(출수구–밸브브라켓 130, 브라켓–본체 600), 본체 벽 10·옆 100 mm 여유, 출수구 180° 회전 공간, 콘센트 타공 55 mm.

## 웹 카탈로그 현황 (origin/jiye de54ff7b, 읽기만)
- 정수기 키는 빌트인 6개뿐: WU523AWB·WU523ACB → `WU523-reuse-r1-3c87ee.glb`, WU823AS·WU923ACB·WU923AS·WU923AWB → `WU-dual-body-b66-facec5.glb`. 모두 `layout: "handoff"`, bbox 170×420×410(본체 공식 크기와 같음 → 본체만 든 GLB 로 보임).
- 그룹 9·10 은 교체 정보(기존 file)를 `integration/housetwin-index-entry.json` 에 적는다. WU923AWB 는 대상 밖이지만 같은 파일을 쓰므로 지우지 않는다.
- 데스크·스탠드 15개 SKU 는 키가 없다(새 키).

## 내려받은 자료 (사용자 승인 2026-12-05: A 설명서 OWM 14 + B 갤러리 177 + C 설치가이드 그림 17 = 208개)
- 위치: `_local/lge/water-purifier/{manuals/<SKU>/, gallery/<SKU>_large-mNN.jpg, install-guide/}`, 목록·sha256 `downloads.json`. 사진 바이트는 WebP(확장자만 jpg). WD524VHMT 갤러리는 md10597838 폴더 사진.
- 사양표 깊이·높이는 **출수부 제외** 본체 값이다(그룹 1: 398·400). 출수부 포함 값은 설치가이드 사이즈 그림(`install-guide/desk-detail-image-*` 등)에서 읽어 bbox 로 쓴다.

## 새 그룹 만드는 법 (그룹 1 에서 확정)
1. `models/lg/water-purifier/<FAM>/metadata/geometry-spec.json` — `outputs.<출력 id>` = {install, bbox_mm, bbox_basis, official{body_mm, with_outlet_mm, weight_kg{SKU:kg}, …}, user_parameters, estimates[{item, basis, estimated}], parts[]}.
   좌표 = 최종 GLB mm (x 오른쪽, y 위·바닥 0, z 앞+), 원점 = bbox 바닥 가운데. 부품 type: box(x,y,z 범위·r_v 세로 모서리 둥글기·fillet_top), plan(pts [x,z] + y), side(pts [z,y] + x), front(pts [x,y] + z), cyl(axis, c, r, range). op new/cut/join + target.
2. `metadata/build-config.json` — outputs[{id, install, skus}], skus[{sku, full, color, photo_model, photo_views{front,side,top,oblique: mNN}}], materials{base, roles.<역할>.<SKU>{rgb,rough,metal,coat}, parts.<컴포넌트>: 이름|"@역할"}, decal_kinds(+ decals[{name, kind|kind_by_sku, center, size, facing(+z|+x|-x|+y), 기울어진 윗면은 tilt_deg(+y 만, 앞이 낮게)}]), photos{init{view:[az,el]}, mask_threshold}, render{world,key,fill,back} (DESK-168 값 0.86/22/15/12 에서 시작), qa{dims[], floor_parts}, installation.test_base, appearance{rubric, common, by_sku, per_sku_note}, package{version, created}, texts{shared_geometry, grouping_evidence, origin, coord_note_md, color_note, install_note, decide_md, test_md, not_verified_md}. 빌트인은 companion_offset_m.
3. `python -X utf8 tools/modeling/water-purifier/run_family.py <FAM>` (decal, fusion, reopen, blender, inspect, fit, render, compare, qa, package). contact sheet 한 장 `_local/work/<FAM>/contact-sheet.jpg` 만 보고 고친다. 사선 사진 XOR 이 크면 다른 사선 사진(mNN)으로 맞춰 보고 잘 맞는 것을 쓴다(WD525 는 m07 대신 m04). 사진 구도 맞추기는 r_v 상자를 둥근 모서리 점으로 본다(트랙 모양 몸체).
   빌트인(그룹 9 에서 추가): 출력에 `photo_views` {view: [사진 모델, m]} 를 두면 그 출력은 모든 SKU 가 그 사진을 쓴다(본체 = 설치가이드 그림을 잘라 치수선 지운 `_local/lge/water-purifier/gallery/BUILTIN-FIG_large-body1.jpg`, SKU 갤러리는 파우셋 사진만). view 이름은 SKU 의 출력들 사이에서 겹치지 않게. `photos.el_range.<view>` [최소, 최대] 로 고도를 묶는다(파우셋 정면은 실루엣만으로 고도가 안 정해져 높은 고도로 빠짐 → [0, 6]). 원기둥은 맞추기에서 원 위 점으로 본다(사선에서 √2 배로 넓어 보이던 문제). 같은 출력·같은 구도의 다른 사진 카메라에서 다시 시작하는 2차 맞추기가 자동으로 돈다(색만 다른 같은 구도 사진에서 한쪽만 지역 최소에 빠지는 것 방지).
   빌트인 build-config: `companion_offset_m`(본체 바닥 가운데 기준 [x, 위, 앞] m), `index_entry.keep_existing`, `index_entry.existing_companions` {SKU: 기존 파우셋 파일}. 파우셋 GLB 원점은 bbox 바닥 가운데라 기둥 축이 z -70 mm → 기존 웹 자리(기둥이 본체 가운데에서 100 mm 뒤)와 같게 offset [0, 0.85, -0.03]. 그룹 9 생성 스크립트 형식은 `models/lg/water-purifier/BUILTIN-WU523/metadata/` 참고.
   `photos.az_range.<view>` 도 있음(그룹 10 옆 사진 m07 이 방위 105° 로 빠짐 → [85, 95]). 2차 맞추기는 같은 구도 다른 사진 카메라 후보 중 **채운 실루엣 XOR 이 가장 작은 것**을 고른다(선 비용은 튀는 값에 끌려 XOR 과 어긋날 수 있음).
   듀얼 스윙 파우셋(그룹 10): 사양표 지름 48 = 두 팔을 같은 방향으로 접은 자세(사진 m06·m07)만 맞음. 펼친 자세 사진(m01~m05·m08)은 맞추기에 쓰지 않음. 스윙 팔은 따로 된 메시(회전축 = 기둥 축).
4. `qa/web-check.json` 은 손으로 쓴다(브라우저 검사 그룹: `.claude/launch.json` 의 `wp-webcheck` 정적 서버 + `_local/webcheck/wp/check.html`, 나머지: 이유 + GLB 검사 요약).
5. 재질 이름은 surface.js 패턴(`glass`, `finish`, `__case_finish`, `__door_finish`, `__trim_finish`, `__panel_`) 피하기. `__panel`(끝) 은 괜찮음.

## 토큰 절약 방식 (인덕션·TV 와 같음)
1. 이 파일, `progress.json`, `targets.json` 의 자기 그룹만 읽고 시작한다. 앞 그룹 세부는 다시 열지 않는다.
2. Fusion 이 한 대라 모델링은 동시에 한 세션만.
3. 스크립트는 그룹 1에서 한 번 만들고 재사용. 이후 그룹은 geometry-spec·build-config 만 새로 쓴다. 공용 스크립트를 고치면 앞 그룹 하나를 다시 돌려 결과가 같음을 확인한다.
4. 설명서는 필요한 쪽만, 이미지는 contact sheet 한 장만 본다.
5. 웹 검수는 새 설치 방식 첫 그룹만 브라우저로(데스크 1, 스탠드 7, 빌트인 9). 나머지는 GLB 검사.

## 정해진 방식
- 브랜치 `taeboshim`. 그룹마다 로컬 커밋, push·병합·배포 금지. 다른 브랜치는 읽기만, 냉장고·다른 팀원 파일은 고치지 않는다.
- 완료 기준: 치수 QA, 설치 QA, 외관 90점 이상. 공식값은 정확히, 사진 추정은 `estimated: true`, 공식 자료에 없는 값은 `null` + 이유.
- LG PDF·사진은 `_local/` 에만. 레포에는 링크와 값만. 파일 다운로드는 사용자 승인 후.
- 모델 위치: `models/lg/water-purifier/<family_id>/{source,web,metadata,references,qa,integration}`. 문서: `docs/modeling/water-purifier/`. 전달 ZIP: `_local/dist/HouseTwin-LG-WaterPurifier-<FAM>-{web,source}-v01.zip`.
