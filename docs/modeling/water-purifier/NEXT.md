# 정수기 다음 작업

- **상태 (2026-12-05):** 대상 문서(`targets.json`·이 파일·`progress.json`) 작성 완료. 3D 모델은 아직 없음.
- **막힌 것:** (1) `_local/lge/water-purifier/` 저장 승인 대기(아래 '저장 승인 요청'), (2) Fusion MCP 연결 안 됨(2026-12-05 ECONNREFUSED, 포트 27182) — Fusion 360 을 켜야 그룹 1 을 시작할 수 있다.
- **다음 그룹:** 1 `DESK-168` (파이프라인 `tools/modeling/water-purifier/` 를 처음 만드는 그룹).

## 이번 대상 20개 (사용자 확정 2026-12-05, 커밋 18dc3f94)
선정 규칙·대안·경계·구매/구독 구분은 `candidates.md`. 요약: 구매 목록 카드당 SKU 1개, 빌트인 5·스탠드 2 카드 전부 + 데스크 13개(최신순 상위 5, 판매량순 상위 5, 상하좌우·음성인식·냉정 판매량순 1위).

## 그룹 표 (한 줄에 한 그룹)
| 순서 | family_id | SKU(수) | 설치 | 사양표 W×H×D mm | 상태 | GLB 예상 |
|---|---|---|---|---|---|---|
| 1 | DESK-168 | WD520VHT·WD523VCT·WD520AWB·WD524VHMT·WD323ACB (5) | 데스크 | 168 x 398 x 400 | 대기 | 몸체가 같으면 1개 + 색 variant 5. 2023/2026형 조작부가 다르면 2개 |
| 2 | LIGHTON-S | WD121MCB·WD221MCB (2) | 데스크 | 132 x 358 x 230 | 대기 | 1개(variant 2) |
| 3 | LIGHTON-CH | WD520MH (1) | 데스크 | 132 x 363 x 425 | 대기 | 1개 |
| 4 | SLIM-WD522 | WD522MH (1) | 데스크 | 132 x 363 x 451 | 대기 | 1개 |
| 5 | WD525-MOVING | WD525ACB (1) | 데스크 | 170 x 419 x 550 | 대기 | 1개 |
| 6 | ICE-WD72X | WD723RH·WD724RE·WD721RE (3) | 데스크 | 240 x 465 x 497 | 대기 | 2~3개(전면 판·화면별) |
| 7 | STAND-SLIM-WS511 | WS511SH (1) | 스탠드(바닥) | 260 x 1,158 x 467 | 대기 | 1개 |
| 8 | STAND-WS513 | WS513SH (1) | 스탠드(바닥) | 360 x 1,257 x 462 | 대기 | 1개 |
| 9 | BUILTIN-WU523 | WU523AWB·WU523ACB (2) | 빌트인 | 본체 170 x 420 x 410, 파우셋 Ø48 x 264 x 188 | 대기 | 본체 1 + 파우셋 1 (제안) |
| 10 | BUILTIN-DUAL-WU9X3 | WU923AS·WU923ACB·WU823AS (3) | 빌트인 | 본체 170 x 420 x 410, 파우셋 Ø48 x 264 x 188 | 대기 | 본체 1 + 파우셋 1, variant 3 |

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

## 저장 승인 요청 (2026-12-05, 아직 받지 않음)
| 묶음 | 출처 | 개수 | 크기 | 쓰임 |
|---|---|---|---|---|
| A. 사용설명서 PDF (OWM) | gscs-b2c.lge.com | 14개(20 SKU 공유) | 약 29.6 MB | 규격·설치·부위 이름, 치수 도면 있으면 사용 |
| B. 갤러리 큰 사진 large-mNN | www.lge.co.kr (`/kr/images/water-purifiers/<model_id>/gallery/`) | 177장(SKU당 6~13장) | 약 2.8 MB | 앞·옆·뒤·사선 형상 추정, 렌더 비교 |
| C. 설치가이드 사이즈 그림 | www.lge.co.kr (`/kr/story/user-guide/img/lg-water-purifiers-install-guide/*detail*`) | 17장 | 약 2.4 MB | 설치 QA(여유 공간·타공 그림) |
| (권장 안 함) D. 바로보기용 설명서 PDF (OLM) | gscs-b2c.lge.com | 12개(6개는 HEAD 403) | 확인된 6개만 약 142 MB | OWM 과 같은 내용으로 보여 받지 않음 |

- 저장 위치: `_local/lge/water-purifier/{manuals/<SKU>/, gallery/<SKU>_large-mNN.jpg, install-guide/}`, 목록 `_local/lge/water-purifier/downloads.json`(출처·크기·sha256).
- 사진 원본 바이트는 WebP(확장자만 jpg). WD524VHMT 갤러리는 다른 모델 폴더(md10597838) 사진이다.

## 정수기 파이프라인에 필요한 부위 (그룹 1 에서 확정해 여기에 적는다)
예상: 본체(둥근 모서리 상자), 전면 판·조작부/화면, 출수구·출수탭(무빙 여부), 물받이·받침(앞으로 나온 트레이), 측면 통풍구, 스탠드형 몸체, 빌트인 파우셋·언더싱크 본체. 색상 SKU 는 variant.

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
