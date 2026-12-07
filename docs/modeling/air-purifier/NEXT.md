# 공기청정기 다음 작업

- **상태 (2026-12-07):** 그룹 1~13 v01 완료(20 SKU 전부). 공용 파이프라인 `tools/modeling/air-purifier/` 있음.
- **막힌 것:** 없음.
- **다음 그룹:** 없음(13 개 그룹 v01 끝). 남은 일: 웹 키 교체·배치 판단(각 그룹 decide_md), 병합·배포는 사용자 결정

## 이번 대상 20개 (사용자 확정 2026-12-07, 커밋 da0188b4)
선정 규칙·대안·경계·구매/구독 구분은 `candidates.md`. 요약: 구매 목록 판매 중 SKU 중 형상 그룹 13개마다 판매량순 1위 + 남는 7개는 판매량순 상위(무빙휠·선반 Kit 번들 제외). 색상·월핏 벽걸이형 옵션 SKU 는 범위 밖.

## 그룹 표 (한 줄에 한 그룹)
| 순서 | family_id | 후보 G | SKU(수) | 설치 | 사양표 W×H×D mm | 상태 | GLB 예상 |
|---|---|---|---|---|---|---|---|
| 1 | PLUS-2T | G1 | AS305DWWL·AS305DWWA·AS235DWSA (3) | 바닥 | 376 x 1,073 x 376 | **v01 완료** | 1개 + variant 3 (외관 90) |
| 2 | PLUS-1T | G2 | AS195DWWA (1) | 바닥 | 343 x 587 x 343 | **v01 완료** | 1개 (외관 90) |
| 3 | OBJET-M-2T | G3 | AS356NSMA·AS356NSLL (2) | 바닥 | 377 x 1,100 x 377 | **v01 완료** | 1개 + variant 2 (사진 외형 같음, 외관 91) |
| 4 | OBJET-M5-1T | G4 | AS206NSHA (1) | 바닥 | 347 x 612 x 347 | **v01 완료** | 1개 (외관 91) |
| 5 | HIT-360 | G5 | AS156HWWC·AS186HWWL·AS186HWWA·AS156HWWL (4) | 바닥 | 315 x 511 x 315 | **v01 완료** | 1개 + variant 4 (사진 외형 같음, 외관 90) |
| 6 | AERO-HIT | G11 | AS105GWJC (1) | 바닥 | 240 x 500 x 240 | **v01 완료** | 1개 (외관 91) |
| 7 | AERO-BOOSTER | G12 | AS155GWDL (1) | 바닥 | 240 x 997 x 240 | **v01 완료** | 1개 (GLB 266×997×266: 받침판, 외관 90) |
| 8 | AERO-MINI | G13 | AS076MWHC (1) | 바닥 | 250 x 360 x 250 | **v01 완료** | 1개 (외관 90) |
| 9 | AERO-TOWER | G8 | FS065PSKA (1) | 바닥 | 265 x 1,120 x 265 | **v01 완료** | 1개 (세이프 플레이트 포함 354×1140×354, 외관 90) |
| 10 | WALLFIT-S | G6 | AS186LSAA·AS185LGAA (2) | 스탠드(벽걸이 옵션) | 560 x 540 x 180 (다리 포함 624) | v01 완료 | **2개** (타공 AS186LSAA / 슬랫 AS185LGAA, 사진 대조), 새 설치 방식 → 브라우저 검수 |
| 11 | WALLFIT-L | G7 | AS356LSAA (1) | 스탠드(벽걸이 옵션) | 1,011 x 540 x 180 (다리 포함 624) | v01 완료 | 1개 (설명서 폭 1010, 사양표·갤러리 1,011 → 1011) |
| 12 | AERO-FURNITURE | G9 | AS065PWHA (1) | 바닥 | 410 x 561 x 410 | v01 완료 | 1개 (테이블 겸용) |
| 13 | AERO-CATTOWER | G10 | AS065CWHA (1) | 바닥 | 710 x 800 x 422 | v01 완료 | 1개 (캣타워 겸용) |

순서 규칙: 가장 표준적인 원통 2단(G1, 구매 판매량 1위)으로 파이프라인을 만들고, 같은 계열 1단 → 오브제 M 2단·1단 → Hit → 에어로 원통 계열(소형·슬림·미니·타워) → 월핏(새 설치 방식) → 겸용 가구. 후보 조사의 G 번호와 순서가 다르다(`candidate_group`).

자기 그룹만 읽는다(괄호 안 숫자는 순서-1):

```
python -X utf8 -c "import json;t=json.load(open('docs/modeling/air-purifier/targets.json',encoding='utf-8'));print(json.dumps(t['groups'][0],ensure_ascii=False,indent=1))"
```

## 웹 카탈로그 현황 (origin/jiye c37982ea, index.json 은 de54ff7b 와 같음, 읽기만)
- 공기청정기 키 29개, 모두 `layout: "handoff"`. 추천안 20개 중 16개 키가 있음(그룹 7 AS356LSAA, 9 FS065PSKA, 12 AS065PWHA, 13 AS065CWHA 는 새 키).
- 같은 파일을 대상 밖 키도 쓰는 경우: `AS356NSMA-reuse-r1-ef1795.glb`(+AS356NGMA), `AS185-195-b30-3c55af.glb`(+AS185DWWD), `AS235-285-b31-399545.glb`(+AS285DWWA·C·D), `AS356-LL-b32-*`(AS356NSHH 는 다른 파일). 교체 시 대상 밖 키는 지우지 않는다(keep_existing). 상세는 targets.json `web_existing.keys.<SKU>.file_used_by`.
- 월핏 기존 GLB 높이 624 = 몸체 540(설명서 규격 그림, 다리 없음) + 하단 스탠드 84(공식 갤러리 치수 그림 m02). 설명서 p8 '스탠드 제품은 반드시 하단 스탠드를 조립' → GLB 는 다리 포함 624.
- 교체할 때 기존 파일을 다른 키가 같이 쓰는지는 각 그룹 `WEB-DEVELOPER-KO.md` 1번·`housetwin-index-entry.json` 의 `existing_file_shared_with_other_keys`.

## 공식 설치 기준 (설치 QA 에 쓰는 값, targets.json `install_guide`)
- **바닥형(원통·에어로 계열, 그룹 1~9·12·13):** 설명서 '벽면에서 1 m 이상 간격'. 미만은 '확인 필요'(설명서가 금지가 아니라 청정 능력 저하를 말함). 위 공간 < 높이 = 부적합, < 클린부스터 작동 높이 = 확인 필요.
- **스탠드형(월핏, 그룹 10·11):** 설명서 '좌, 우로 1 m 이상'(p18), '바닥이 단단하고 수평, 턱 없는 곳, 반드시 하단 스탠드 조립'(p8). 바닥 위가 아니면 부적합, 좌우 < 1000 = 확인 필요. 시험 조건 '스탠드형 벽에서 0.1 m'(p19)은 참고값.

## 내려받은 자료 (사용자 승인 2026-12-07: A 설명서 OWM 14 + B 제품 사진 138 + C 생활 장면 20 = 172개)
- 위치: `_local/lge/air-purifier/{manuals/<SKU>/<SKU>_OWM_<날짜>.pdf, gallery/<SKU>_large-mNN.jpg 또는 <SKU>_<원래 이름>.jpg}`, 목록·sha256 `downloads.json`. 사진 바이트는 WebP(확장자만 jpg), 대부분 1500 px 정사각형.
- 같은 파일을 여러 SKU 가 쓰면 처음 SKU 이름으로 한 번만 저장(예: AS305DWWA m01 = `AS305DWWL_large-m01.jpg`). 각 SKU 사진의 실제 경로는 targets.json `gallery.items[].local`.
- 설명서 제품 규격(높이·작동 높이) 쪽수: targets 각 그룹 basis 와 아래 그룹별 메모. 원형 모델은 모두 '벽면에서 1 m 이상'.

## 새 그룹 만드는 법 (그룹 1 에서 확정)
1. 생성 스크립트 `tools/modeling/air-purifier/families/<fam_snake>.py` 를 쓴다(그룹 1 `plus_2t.py` 형식). `gen_common` 의 `rev(이름, [(r, y, 둥글기)...])`, `tg(FAM)`, `sku_rows`, `weights`, `RUBRIC`, `RENDER`, `TEST_BASE`, `PACKAGE`, `write(FAM, spec, cfg)` 를 쓴다. 실행하면 `models/lg/air-purifier/<FAM>/metadata/{geometry-spec,build-config}.json` 이 생긴다.
2. 좌표 = 최종 GLB mm (x 오른쪽, y 위·바닥 0, z 앞+), 원점 = bbox 바닥 가운데. 부품 type: **rev**(세로축 회전체: pts [r, y] 닫힌 단면 + 선택 c [x, z] 축 위치) + 정수기 것(box·plan·side·front·cyl). 원통 몸체는 rev 로, 각 단은 위가 좁은 원뿔대일 수 있음(그룹 1: 사진 줄별 폭으로 확인).
3. 원통 출력은 `"mesh_surface_deviation_mm": 0.02` 를 넣는다(Fusion OBJ 내보내기 'High' 는 원 근사로 깊이가 약 0.08 mm 줄어 치수 QA(±0.06)에 걸림. 0.02 = 원 둘레 약 216 칸, GLB 약 1 MB). 값은 OBJ 단위(mm)로 들어감(실측).
4. 재질: 흰 몸체 역할 `body`, 흡입 구멍 몸체 `body_grille`(`tex: "grille"` = 회색조 구멍 텍스처 × 몸체 색, 사진 흰 부분 밝기 228 ↔ rgb 224 근처). UV 는 `materials.uv.<부품>` {map cyl, tile_mm [가로, 단 높이], r(평균 반지름), y0}. 공통 재질 이름 `ap_black`·`ap_base`·`ap_grille_top`·`ap_display`, 인쇄 데칼 `ap_print_<kind>`.
5. 데칼: `facing: "cyl"`(r = 그 높이의 몸체 반지름 + 0.15) 로 원통 면에 감긴 로고, 윗면 표시부는 `+y`. 데칼 kind 원소: holes(pitch·size·stagger), stripes, ellipse, digits, text, lg.
6. 사진 맞추기: `photos.el_range`·`az_range` 로 정면 고도를 묶는다(그룹 1 정면 [6, 12]). 정면 XOR 은 흰 몸체 흡입 구멍 점이 사진 마스크에 구멍으로 남아 5~7 % 가 나옴(윤곽 오차는 중앙값 2 px 대) — 비교 그림에서 파란 점만이면 윤곽은 맞은 것.
7. `python -X utf8 tools/modeling/air-purifier/run_family.py <FAM>` (decal, fusion, reopen, blender, inspect, fit, render, compare, qa, package). 단계만 골라 돌릴 수 있음(쉼표). contact sheet `_local/work/<FAM>/contact-sheet.jpg` 한 장만 본다. package 전에 `qa/web-check.json` 이 있어야 한다.
8. `qa/web-check.json`: 브라우저 검사 그룹(바닥형 1 PLUS-2T 완료, 스탠드형 10 WALLFIT-S)은 `.claude/launch.json` 의 `ap-webcheck`(127.0.0.1:8772, `_local/webcheck/ap/`)에 GLB·임시 index.json 을 넣고 check.html 의 `window.RESULT` 를 옮겨 적는다. 나머지는 `python -X utf8 tools/modeling/air-purifier/web_check_glb.py <FAM> PLUS-2T`(스탠드형은 기준 WALLFIT-S) 로 GLB 검사 요약.
   (스탠드형 브라우저 검사 그룹 10 WALLFIT-S 완료)
9. 기존 웹 키 교체 정보는 targets.json `web_existing.keys` 에서 package 가 자동으로 넣는다. 대상 밖 키가 같은 파일을 쓰면 build-config `index_entry.keep_existing` 에 적는다.

## 토큰 절약 방식 (정수기와 같음)
1. 이 파일, `progress.json`, `targets.json` 의 자기 그룹만 읽고 시작한다. 앞 그룹 세부는 다시 열지 않는다.
2. Fusion 이 한 대라 모델링은 동시에 한 세션만.
3. 이후 그룹은 생성 스크립트만 새로 쓴다. 공용 스크립트를 고치면 앞 그룹 하나를 다시 돌려 결과가 같음을 확인한다.
4. 설명서는 필요한 쪽만, 이미지는 contact sheet 한 장만 본다.

## 그룹별 메모 (끝난 그룹 한 줄)
- 1 PLUS-2T: 정면 m02(부스터 닫힘)·위 m06 으로 맞춤(다른 사진은 부스터가 올라온 자세). 각 단 위가 좁은 원뿔대(아래 단 188→178, 위 단 174→164, 부스터 161). GLB 1.07 MB.
- 2 PLUS-1T: 진회색 금속 받침 원판(가장 넓은 곳 = 사양표 폭) + 오목한 목 + 위가 좁은 흰 몸체(171→160.5) + 부스터. 정면 m02 의 왼쪽 위 밝은 반사가 마스크에서 빠져 XOR 12 %(윤곽은 맞음). 구멍 무늬는 그룹 1 보다 진하게(사진 구멍 부분 밝기 197).
- 3 OBJET-M-2T: 세로 살 = `slats` 텍스처(간격 7.2, 틈 0.27·폭 3.0) × 살 색 [144,137,128], UV 가로 반복 = 둘레에 살 정수 개(`slat_tile`). 검은 유리 표시부는 clearcoat 를 빼야 정면에서 하얗게 안 보임. LL 정면 m03·위 m07(LL m02 는 치수선 그림). 마스크 문턱 240.
- 4 OBJET-M5-1T: 그룹 3 아래 단 + 검은 링(28 mm) + 부스터 짜임, 생성 스크립트는 objet_m_2t.py 를 고쳐 씀. 설명서는 AS356NSMA 것과 같은 파일(1단 612/803, p53).
- 5 HIT-360: 부스터 없는 곧은 원통. 흰 받침판(윗면이 목 둘레로 보임)·진회색 목·윗면 낮은 검은 그릴·가장 높은 흰 표시 원판. 정면 m01 은 맞추기가 수평·먼 카메라로 빠져 윗면이 안 보였음 → el_range [9, 22]. 흰 몸체가 사진에서 246 넘게 밝아 마스크 문턱 253. 가장 넓은 곧은 면 위 로고 데칼은 r+0.04(깊이 허용 0.06). 표시 원판 윗면은 H−0.1(윗면 데칼 H−0.05 가 원판에 묻히지 않게).
- 6 AERO-HIT: 그룹 5 와 같은 짜임(흰 받침판·흰 목·몸체 아래 말림 51 mm), hit_360.py 를 고쳐 씀. 정면 m01·위 m06. 윗면 그릴 방사형 살은 단색으로 둠(외관 91).
- 7 AERO-BOOSTER: 사양표 240 = 몸체 지름(설명서 p40 치수선), 받침판 266 은 사진 추정 → GLB bbox 266×997×266, 치수 QA 는 Body 부품으로 240, 설치 놓을 자리는 `bbox_wd_estimated` 로 '추정'. 클린 부스터 머리 = 기울어진 축 회전체(`rev` + `axis_yz`·`o`, fit_camera·part_bbox 도 지원): 회전 타원체(120/100)를 테 윗점이 997 이 되게 자른 그릇, 얼굴 법선 46°, 얕은 홈(5)·파란 바닥 원판·위로 2 치우친 흰 원판. 각도는 m01 가운데 세로줄의 파란 줄·원판 높이로 맞춤. 다른 갤러리 사진은 머리가 옆으로 돈 자세라 정면 한 장만 비교.
- 8 AERO-MINI: 윗면 지름 215 는 갤러리 치수 그림(m02) 공식. 아래 둥근 부분은 m02 옆 실루엣(반지름 약 35). 윗면 흰 살 그릴 = `plan` 부품(원을 앞 현으로 자름) + 새 UV `+y`. `plan` 상자 근사는 위 사진에서 원 밖으로 나가 `no_fit`. 위 사진은 원 실루엣이라 거리·방위가 안 정해짐 → `photos.dist_range`(새 옵션)·`az_range` 로 묶음. 정면은 실루엣만으로 고도 0° 로 빠져 `el_range` [4, 14]. 테이블·스트랩은 조립 액세서리라 뺌.
- 9 AERO-TOWER: 세이프 플레이트는 '반드시 장착'(설명서 p6·p18) → GLB 에 넣음. 플레이트 지름 354·본체가 올라간 20 mm 는 사진 추정(공식 자료·제품 페이지에 치수 없음) → `bbox_wd_estimated`·`bbox_h_estimated`, 본체 265×1120 은 부품 기준 치수 QA. 앞뒤로 뚫린 홈은 맞추기 상자에 없어 `photos.cols_bottom_only`(새 옵션). 홈이 똑바로 뚫려 보여 정면 방위 0 으로 묶고, 홈 U 바닥까지 하얗게 보여 고도 음수 허용(맞춘 값 −1.2°·2.36 m). 조작부·숫자는 위 몸체 한 바퀴 텍스처(u0 = −둘레/2 로 앞이 가운데).
- 10 WALLFIT-S: GLB 2개(형상 같음, 앞 커버 텍스처만 다름: 네모 타공 / 세로 슬랫 — targets photo_check 의 '가로 슬랫'은 '세로 슬랫'으로 고침). 높이 624 = 몸체 540(사양표) + 하단 스탠드 84(갤러리 치수 그림 m02). 평면 트랙 모양 `box` + `r_v` = 깊이/2, 앞 커버는 z −3 뒤를 잘라 양끝 반원까지 감쌈. 다리 = 새 부품 type `pipe`(z-y 꺾은선 경로 + bend + d, Fusion pipeFeatures, fit_camera·part_bbox 지원), 뒤집은 U 의 윗 가로대는 몸체 밑 안쪽(y 92) → 스탠드 높이 QA 는 몸체 밑면 min y 로 잼. 커버 무늬 UV = 새 map `obround`(L, r: 둘레 길이, 양끝에서 무늬가 사진처럼 좁아짐), 텍스처는 둘레 한 장. 밑 모서리 `fillet_bottom`(새 kind). 타공 커버 사이가 배경만큼 밝아 `photos.fill_holes`(새 옵션, 실루엣 안 구멍 메움) → XOR 1.5 / 1.2 %. 인쇄 데칼이 bbox 밖으로 나가지 않게 위 띠는 0.1 안쪽. 브라우저 로더 검사 통과.

- 11 WALLFIT-L: wallfit_s.py 를 고쳐 씀(같은 디자인, 폭 1011 = 사양표·갤러리 치수 그림, 설명서 p48 은 1010 → 사양표 값, 차이 기록). 스탠드 84 는 갤러리 AS356LSAA_spec.jpg. 다리 x ±449·지름 18(f01), 타공 둘레 155 칸(7.19 x 7.2). 로고는 앞 직선 위라 `+z` 데칼. 정면 f01 XOR 0.6 %. 새 키(웹에 없음).

- 12 AERO-FURNITURE: 사양표 410 = 상판 지름, 설명서 p36 265 = 바닥 받침 지름(그림 치수선), 561 = 받침 밑~상판 윗면(모두 공식). 회전체 5개(받침·세로 살 원뿔대·흰 위 몸체·방사형 배출구 원뿔·상판). 상판 윗면은 H−0.1(가장자리 테가 H, 윗면 인쇄 데칼이 bbox 를 넘지 않게). 무선 충전부 원·상태 점은 m05 위 사진. 정면 m01 XOR 2.6 %. 새 키. 상판 권장 하중 2 kg(p9).

- 13 AERO-CATTOWER: 앞(+Z) = LG 로고·캣 돔 상태표시부·스툴 쪽(설명서 p18) → GLB x 422(캣 돔 지름 = 사양표 D) × y 800 × z 710(사양표 W). 710 은 전체 깊이(캣 돔 뒤 ~ 스툴 앞)로 봄: m04 정측면에서 높이 800 과 같은 배율로 전체 714·베이스 659(설명서 p40 그림 ① 은 베이스 양 끝에 그려짐 → 기록). 캣 돔 = 구(반지름 211)를 기울어진 테두리 면(25.9°)으로 자른 것 → 기울어진 축 rev(축 = 테두리 면 법선, 구는 어느 축으로 돌려도 같아 맞추기 윤곽도 맞음) + 세로 rev cut(아랫면 둥근 목, 안 빈 곳) + 기울어진 rev cut(이음선). 정면 m01 맞추기는 카메라가 1.56 m 로 빠져 `dist_range` [3500, 6500] 로 묶음(스툴이 캣 돔보다 8.6 % 크게 보이는 것에서 약 4.2 m). 옆 XOR 10.7 % 중 약 7.5 %p 는 캣 돔 위 흰 면이 사진 마스크에서 빠진 것.

## 정해진 방식
- 브랜치 `taeboshim`. 그룹마다 로컬 커밋, push·병합·배포 금지. 다른 브랜치는 읽기만, 냉장고·다른 팀원 파일은 고치지 않는다.
- 완료 기준: 치수 QA, 설치 QA, 외관 90점 이상. 공식값은 정확히, 사진 추정은 `estimated: true`, 공식 자료에 없는 값은 `null` + 이유.
- LG PDF·사진은 `_local/` 에만. 레포에는 링크와 값만. 파일 다운로드는 사용자 승인 후.
- 모델 위치: `models/lg/air-purifier/<family_id>/{source,web,metadata,references,qa,integration}`. 문서: `docs/modeling/air-purifier/`. 전달 ZIP: `_local/dist/HouseTwin-LG-AirPurifier-<FAM>-{web,source}-v01.zip`.
- Fusion 이 한 대라 모델링은 동시에 한 세션만. 새 그룹마다 이 파일·progress.json·targets.json 의 자기 그룹만 읽는다.
