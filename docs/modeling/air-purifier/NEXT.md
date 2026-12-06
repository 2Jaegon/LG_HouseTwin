# 공기청정기 다음 작업

- **상태 (2026-12-07):** targets.json 작성 완료. 자료 저장 승인 대기. 공용 파이프라인 `tools/modeling/air-purifier/`(아직 없음, 그룹 1 에서 정수기 것을 복사해 만듦).
- **막힌 것:** 자료 저장 승인(아래 '저장 승인 요청').
- **다음 그룹:** 1 PLUS-2T

## 이번 대상 20개 (사용자 확정 2026-12-07, 커밋 da0188b4)
선정 규칙·대안·경계·구매/구독 구분은 `candidates.md`. 요약: 구매 목록 판매 중 SKU 중 형상 그룹 13개마다 판매량순 1위 + 남는 7개는 판매량순 상위(무빙휠·선반 Kit 번들 제외). 색상·월핏 벽걸이형 옵션 SKU 는 범위 밖.

## 그룹 표 (한 줄에 한 그룹)
| 순서 | family_id | 후보 G | SKU(수) | 설치 | 사양표 W×H×D mm | 상태 | GLB 예상 |
|---|---|---|---|---|---|---|---|
| 1 | PLUS-2T | G1 | AS305DWWL·AS305DWWA·AS235DWSA (3) | 바닥 | 376 x 1,073 x 376 | 대기 | 1개 + variant 3 |
| 2 | PLUS-1T | G2 | AS195DWWA (1) | 바닥 | 343 x 587 x 343 | 대기 | 1개 |
| 3 | OBJET-M-2T | G3 | AS356NSMA·AS356NSLL (2) | 바닥 | 377 x 1,100 x 377 | 대기 | 1~2개 (M7/M5 사진 대조) |
| 4 | OBJET-M5-1T | G4 | AS206NSHA (1) | 바닥 | 347 x 612 x 347 | 대기 | 1개 |
| 5 | HIT-360 | G5 | AS156HWWC·AS186HWWL·AS186HWWA·AS156HWWL (4) | 바닥 | 315 x 511 x 315 | 대기 | 1개 + variant 4 (사진 대조) |
| 6 | AERO-HIT | G11 | AS105GWJC (1) | 바닥 | 240 x 500 x 240 | 대기 | 1개 |
| 7 | AERO-BOOSTER | G12 | AS155GWDL (1) | 바닥 | 240 x 997 x 240 | 대기 | 1개 |
| 8 | AERO-MINI | G13 | AS076MWHC (1) | 바닥 | 250 x 360 x 250 | 대기 | 1개 |
| 9 | AERO-TOWER | G8 | FS065PSKA (1) | 바닥 | 265 x 1,120 x 265 | 대기 | 1개 (온풍 겸용) |
| 10 | WALLFIT-S | G6 | AS186LSAA·AS185LGAA (2) | 스탠드(벽걸이 옵션) | 560 x 540 x 180 | 대기 | 1개 (스탠드 다리 근거로 판단, 새 설치 방식 → 브라우저 검수) |
| 11 | WALLFIT-L | G7 | AS356LSAA (1) | 스탠드(벽걸이 옵션) | 1,011 x 540 x 180 | 대기 | 1개 |
| 12 | AERO-FURNITURE | G9 | AS065PWHA (1) | 바닥 | 410 x 561 x 410 | 대기 | 1개 (테이블 겸용) |
| 13 | AERO-CATTOWER | G10 | AS065CWHA (1) | 바닥 | 710 x 800 x 422 | 대기 | 1개 (캣타워 겸용) |

순서 규칙: 가장 표준적인 원통 2단(G1, 구매 판매량 1위)으로 파이프라인을 만들고, 같은 계열 1단 → 오브제 M 2단·1단 → Hit → 에어로 원통 계열(소형·슬림·미니·타워) → 월핏(새 설치 방식) → 겸용 가구. 후보 조사의 G 번호와 순서가 다르다(`candidate_group`).

자기 그룹만 읽는다(괄호 안 숫자는 순서-1):

```
python -X utf8 -c "import json;t=json.load(open('docs/modeling/air-purifier/targets.json',encoding='utf-8'));print(json.dumps(t['groups'][0],ensure_ascii=False,indent=1))"
```

## 웹 카탈로그 현황 (origin/jiye c37982ea, index.json 은 de54ff7b 와 같음, 읽기만)
- 공기청정기 키 29개, 모두 `layout: "handoff"`. 추천안 20개 중 16개 키가 있음(그룹 7 AS356LSAA, 9 FS065PSKA, 12 AS065PWHA, 13 AS065CWHA 는 새 키).
- 같은 파일을 대상 밖 키도 쓰는 경우: `AS356NSMA-reuse-r1-ef1795.glb`(+AS356NGMA), `AS185-195-b30-3c55af.glb`(+AS185DWWD), `AS235-285-b31-399545.glb`(+AS285DWWA·C·D), `AS356-LL-b32-*`(AS356NSHH 는 다른 파일). 교체 시 대상 밖 키는 지우지 않는다(keep_existing). 상세는 targets.json `web_existing.keys.<SKU>.file_used_by`.
- 월핏 기존 GLB 높이 624 vs 사양표 540.

## 저장 승인 요청 (2026-12-07, 승인 전 저장하지 않음)
저장 위치 `_local/lge/air-purifier/` (Git 제외), 목록·sha256 `_local/lge/air-purifier/downloads.json`.

| 묶음 | 종류 | 출처 | 개수 | 대략 크기 | 용도 |
|---|---|---|---|---|---|
| A | 제품 사용 설명서 OWM PDF | gscs-b2c.lge.com (설명서 조회 API 가 준 링크) | 14개 (20 SKU, 같은 파일 공유 포함) | 약 46 MB | 제품 규격·각 부 명칭·설치 여백·월핏 스탠드/벽 거치 치수 |
| B | 갤러리 큰 사진(제품 사진 large-m / f0N) | www.lge.co.kr/kr/images/air-purifier/… | 138장 | 약 11.8 MB | 앞·옆·뒤 외형 대조, 사진 구도 렌더 비교 |
| C | 갤러리 인테리어(생활 장면) 사진 | 같은 곳 | 20장 | 약 2.1 MB | 실내 배치 크기감(월핏 벽/스탠드) 참고, 선택 |

받지 않는 것: 바로보기용 OLM ZIP(웹 설명서 html 로 대신 읽음).

## 정해진 방식
- 브랜치 `taeboshim`. 그룹마다 로컬 커밋, push·병합·배포 금지. 다른 브랜치는 읽기만, 냉장고·다른 팀원 파일은 고치지 않는다.
- 완료 기준: 치수 QA, 설치 QA, 외관 90점 이상. 공식값은 정확히, 사진 추정은 `estimated: true`, 공식 자료에 없는 값은 `null` + 이유.
- LG PDF·사진은 `_local/` 에만. 레포에는 링크와 값만. 파일 다운로드는 사용자 승인 후.
- 모델 위치: `models/lg/air-purifier/<family_id>/{source,web,metadata,references,qa,integration}`. 문서: `docs/modeling/air-purifier/`. 전달 ZIP: `_local/dist/HouseTwin-LG-AirPurifier-<FAM>-{web,source}-v01.zip`.
- Fusion 이 한 대라 모델링은 동시에 한 세션만. 새 그룹마다 이 파일·progress.json·targets.json 의 자기 그룹만 읽는다.
