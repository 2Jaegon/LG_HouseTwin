# TV 다음 작업

- **상태 (2026-12-03):** 대상 20개 SKU 선정과 형상 그룹 6개 정리 완료. 3D 모델·파이프라인은 아직 없다. 설명서·사진은 `_local/lge/tv/` 에 저장해 두었다.
- **다음 그룹:** 1번 `LCD-STD-75` (표준 LCD 몸체 75형, SKU 5개). 받아 둔 파일은 아래 '저장해 둔 파일' 참고.

> **인계 메모 (그룹 1 진행 중, 2026-12-03):** `tools/modeling/tv/` 파이프라인과 `models/lg/tv/LCD-STD-75/` GLB 2개·QA(치수 편차 0.05 mm, 설치 시험 통과, 외관 91) 커밋 완료. 남은 것: 웹 검수(`qa/web-check.json`), `package` 단계(package_family.py 작성·ZIP), integration 문서, targets/progress/NEXT 완료 처리. 다시 만들기: `python tools/modeling/tv/run_family.py LCD-STD-75 <단계>`.

## 선정 규칙 (2026-12-03 조회)
lge.co.kr TV 목록의 설치타입 필터(벽걸이형 150개·스탠드형 151개) × 정렬(최신순·판매량순 = 구매 많은순) 4개 목록에서 각각 상위 5개 SKU. 겹침 0건이라 20개. 경계(제외한 것)와 상위 10 목록은 `targets.json` `selection_rule`.

## 이번 대상 20개
| 목록 | SKU (순위 순) |
|---|---|
| 스탠드형 최신순 | 85QNED8MBES, 65QNED8MBES, 75QNED8MBES, 115QNED90BS, 86MRGB83BES |
| 벽걸이형 최신순 | 85QNED8MBEW, 75QNED8MBEW, 65QNED8MBEW, 115QNED90BW, 86MRGB83BEW |
| 스탠드형 판매량순 | 32LB650BES, 75NU850BES, 65NU850BES, 65QNED65BBS, 55NU850BES |
| 벽걸이형 판매량순 | 75NU850BEW, 85NU850BEW, 75QNED65BBW, OLED77C6QW, 65NU850BEW |

## 그룹 표 (한 줄에 한 그룹)
| 순서 | family_id | SKU(수) | GLB 예상 | 상태 | 한 줄 요약 |
|---|---|---|---|---|---|
| 1 | LCD-STD-75 | 75NU850BES·BEW, 75QNED8MBES·BEW, 75QNED65BBW (5) | 2 (75 S/W) | 대기 | 표준 LCD 몸체 1669×963×72.1, 파이프라인 처음 만듦 |
| 2 | LCD-STD-55-65-85 | 55NU850BES, 65NU850BES·BEW, 65QNED8MBES·BEW, 65QNED65BBS, 85NU850BEW, 85QNED8MBES·BEW (9) | 5 | 대기 | 1번 몸체의 다른 크기(파라미터만 교체) |
| 3 | 32LB650 | 32LB650BES (1) | 1 | 대기 | 719×430×71 소형, VESA 100×100 |
| 4 | 86MRGB83 | 86MRGB83BES·BEW (2) | 2 | 대기 | 매끈한 2단 뒷면, 51.9 mm, VESA 600×400 |
| 5 | OLED77C6-WALL | OLED77C6QW (1) | 1 | 대기 | 얇은 올레드 + 아래 상자, 벽걸이만 |
| 6 | 115QNED90 | 115QNED90BS·BW (2) | 2 | 대기 | 초대형 회색 테두리, 판형 다리, 높이·VESA 값 2개씩 |

자기 그룹의 근거·SKU별 규격·설명서 주소만 읽는다(괄호 안 숫자는 순서-1):

```
python -X utf8 -c "import json;t=json.load(open('docs/modeling/tv/targets.json',encoding='utf-8'));print(json.dumps(t['groups'][0],ensure_ascii=False,indent=1))"
```

## 한 그룹에 여러 크기를 넣는가
- 같은 몸체(NU850·QNED65·QNED8M)는 라인이 달라도 같은 크기면 사양표 값이 같고 사진 외형도 같아 GLB를 공유한다.
- 크기가 다르면 치수·VESA·다리 간격이 달라 크기마다 GLB가 필요하다. 확대/축소하지 않고 크기별 spec 값으로 만든다. 코드가 같으므로 한 가족 코드에 크기 파라미터를 두고, 첫 세션 부담 때문에 75형(1번)과 55·65·85형(2번)을 나눴다.

## TV 파이프라인에 필요한 부위 (그룹 1 세션이 `tools/modeling/tv/` 를 만든다)
1. 화면 패널(꺼진 검정 유리, 단일 재질)
2. 앞 베젤·옆 테두리(얇은 프레임, 아래 턱), 하단 중앙 로고·센서부(사진 확인)
3. 뒷면 덮개: 위 얇은 부분 + 아래 두꺼운 부분, 가로 골, 가운데 판
4. VESA 구멍 4개(사양표 간격, 높이 위치는 사진 추정)
5. 단자 영역 홈(뒷면 아래 한쪽), 전원선 인입부
6. 스탠드: 양끝 다리 2개(SB-85DO 계열), 사양표 스탠드 W×D·포함 높이를 만족
7. 벽걸이 거치대(WB24GCA·OLW480A 등): 공식 치수를 구한 경우에만 별도 노드, 없으면 넣지 않는다

## 인덕션 파이프라인과 다른 점
- 한 몸체에서 **스탠드형·벽걸이형 2개 출력**. bbox 기준: 스탠드형 = '스탠드 포함크기', 벽걸이형 = '스탠드 제외크기'.
- 설치 QA: 빌트인 타공 대신 **가구 위 다리 접지(바닥 평면·다리 폭·깊이)** 와 **벽면 VESA 부착(뒷면 평면·구멍 간격)**.
- 색 variant·유리 인쇄 배치가 거의 없다. 대신 **옆·뒤 단면 형상**이 외관 점수를 좌우하므로 비교 구도에 옆·뒤를 꼭 넣는다.
- 가족 하나가 크기 여러 개를 갖는다(`run_family.py` 의 가족=GLB 1개 가정과 다름). 크기 파라미터를 처음부터 넣는다.
- 원점·축·`layout: "handoff"` 규약은 인덕션 `build-config.json` 과 jiye index 를 확인해 맞춘다.

## 웹 카탈로그 현황 (origin/jiye a438eeb, 읽기만)
- 20개 중 기존 키는 2개뿐: `65QNED65BBA` → `65QNED65BBA-reuse-r1-ba5c1c.glb` (1447×901×269), `75QNED65BBA` → `QNED75-65B-b29-8fcc61.glb` (1669×1026×361, variant `75QNED65BBS.AKRG`, `75QNED65BNA` 와 파일 공유라 지우지 않는다).
- 나머지 18개 SKU(11개 model_name)는 키가 없다.
- **정할 것:** 키가 model_name(…NA)인데 스탠드형·벽걸이형 model_name 이 같다. 등록 방식을 웹개발자와 정해야 한다. 75QNED65BB 는 대상이 벽걸이형(BBW)인데 기존 항목은 스탠드형이다.

## 저장해 둔 파일 (2026-12-03 사용자 승인, 다시 받지 않는다)
| 묶음 | 위치 | 개수·크기 |
|---|---|---|
| 사용설명서 PDF | `_local/lge/tv/manuals/<model_name>/` | 13개, 26.2 MB (내용은 7종) |
| 갤러리 큰 사진 m01·02·04·05·06·07 | `_local/lge/tv/gallery/<model_name>_large-mNN.jpg` | 78장, 4.5 MB (원본 바이트는 WebP) |

- 파일별 출처·sha256 은 `_local/lge/tv/downloads.json`, SKU별 경로는 `targets.json` `local_files`.
- 스탠드형이 대상인 model_name 은 스탠드형 페이지 사진, 85NU850·75QNED65BB·OLED77C6 은 벽걸이형 페이지 사진이다.
- **설명서에는 치수 도면이 사실상 없다**(짧은 공통 설명서, 115QNED90 4쪽의 VESA 표 정도). 다리 위치·VESA 구멍 위치·단면은 사진 m02·05·06 추정이 기본이다.
- **설치 퀵 가이드는 받지 않았다**(사용자 선택). 그룹 세션에서 조립 도면이 꼭 필요하면 그때 사용자에게 다시 묻는다. 주소는 `targets.json` `manual.install_quick_guide_pdf` (86MRGB83·QNED8M 은 목록에 없음).

## 공식 자료에 없거나 확인이 남은 값
- 벽걸이 장착 상태의 벽면 돌출 깊이: 사양표에 없음(`wall_projection_depth_mm: null`).
- 115QNED90: 스탠드 포함 높이 1524/1554 두 값(조건 설명 못 찾음, null). VESA 는 1000×700·1000×500 두 규격(M8 4개, 설명서 4쪽).
- 32LB650BES·115QNED90BS: 상세 페이지에서 스탠드 부품명을 찾지 못함.
- VESA 구멍의 높이 위치, 다리 위치·두께, 뒷면 단차 치수: 사양표와 저장한 설명서에 없음 → 사진 추정으로 표시.
- 외형 같음 판정은 갤러리 저해상도 눈 비교다. 그룹 1에서 큰 사진으로 다시 대조한다.

## 토큰 절약 방식 (인덕션과 같음, TV용)
1. **그룹 하나 = 새 세션 하나.** 이 파일, `progress.json`, `targets.json` 의 자기 그룹만 읽고 시작한다.
2. **Fusion 이 한 대라 그룹 세션은 동시에 하나만.**
3. **스크립트는 그룹 1에서 한 번 만들고 재사용.** 이후 그룹은 geometry-spec·build-config(와 설치 규칙)만 새로 쓴다. 인덕션 `tools/modeling/induction/` 의 단계 구조(run_family: 단계별 실행, 결과는 파일, 한 줄 요약, 로그는 `_local/work/<FAM>/`)를 복사해 시작한다. 인덕션 파일은 고치지 않는다.
4. **설명서는 필요한 쪽만.** 벽걸이·스탠드·규격 쪽만 읽는다.
5. **이미지는 contact sheet 한 장만 본다.** 문제가 있는 구도만 따로 연다.
6. **웹 검수는 설치 방식이 새로울 때만 브라우저로** (스탠드형 첫 번, 벽걸이형 첫 번). 나머지는 GLB 크기·구조 검사.
7. 단순 반복 수집은 저렴한 모델 서브에이전트에 맡길 수 있다(결과는 JSON).

## 정해진 방식
- 브랜치 `taeboshim`. 로컬 커밋은 단계마다, push는 매번 확인 후. 다른 브랜치는 읽기만, 냉장고·다른 팀원 파일은 고치지 않는다.
- 완료 기준: 치수 QA, 설치 QA, 외관 90점 이상.
- LG PDF·사진은 `_local/` 에만. 레포에는 링크와 값만. 파일 다운로드는 사용자 승인 후.
- 모델 위치: `models/lg/tv/<family_id>/{source,web,metadata,references,qa,integration}`. 문서: `docs/modeling/tv/`.
