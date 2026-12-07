# 직렬 검수와 공식몰 구매 시연 분리 R3

2026-12-03 / `laundry/phase1-20261203` / 실제 구매·운영 배포·병합·푸시 없음.

## 분리한 상태

물리적 직렬 호환과 현재 공간 설치 결과는 기존 `compatibility.json`·`installation.py`가 계산한다. 판매 상태는 별도 `shared/commerce.json`에 정확 SKU·전체 판매 코드·공식 URL·확인 날짜·HTML 해시·버튼 근거와 함께 저장한다. 세트 판매, 각 단품 판매, 키트 단품 조달은 서로 독립이다. 모든 화면·하우니·구매 문맥은 Service가 제공하는 동일한 결과를 사용한다.

| 용도 | 구성 | 공식 세트 판매 | 키트 단품 | 구매 표시 |
| --- | --- | --- | --- | --- |
| 직렬 배치 검수 | FX25GAR + RD20ENER + WMKITG | KX25GA20ENR.AKOR2 판매 알림 | WMKITG.AKOR 단종 | 세트 버튼 없음. ‘직렬 호환 확인 · 키트 조달 확인 필요’ |
| 공식몰 세트 시연 | FG24EN + RG20GN + WMKITE1 | KG24E-20G.AKOR2 주문 가능·배송일 지정 | WMKITE1.AKOR 단종 | 정확한 세트 링크의 버튼 1개. 현장 미확인은 ‘설치 확인 필요’ |

공식 링크: [KX25GA20ENR](https://www.lge.co.kr/product/all-in-one-laundry/kx25ga20enr), [WMKITG](https://www.lge.co.kr/product/all-in-one-laundry/wmkitg), [KG24E-20G](https://www.lge.co.kr/product/all-in-one-laundry/kg24e-20g), [WMKITE1](https://www.lge.co.kr/product/all-in-one-laundry/wmkite1).

RG20GN.AKOR는 [공식 단품 페이지](https://www.lge.co.kr/product/dryers/rg20gn)가 정보만 제공한다. 3D·배치용 SKU는 보존하지만 단품 카탈로그 가족과 단품 구매 버튼에서는 제외한다. FG24EN.AKOR2는 별도 [정확한 단품 페이지](https://www.lge.co.kr/product/washing-machines/fg24en-akor2)에서 주문 가능을 확인했다. 세트 안에서는 FG24EN 단품 구매 버튼도 숨겨 세트 버튼만 남긴다. 세트 구성에 포함된 키트를 키트 단품 재고가 확보된 것으로 표현하지 않는다.

KG24E-20G는 구매 상품 1건이며 표시 판매가 3,640,000원이다. 세탁기·건조기·키트는 배치 구성으로 남고, 별도 구성품 가격을 더하지 않는다. 카드·쿠폰 최대혜택가나 최종 결제 견적을 표시 가격으로 대신하지 않는다. 배송 일정은 조회 시점의 스냅샷이며 확정 배송 약속이 아니다.

## 기존 작업과 자산 범위

- R2의 FX25GAR/FX25EAR/RD20ENER 3 SKU는 닫힘·열림 각각90점이다. GLB 9개의 바이트가 R2 커밋과 동일함을 검사했다.
- R3는 FG24EN/RG20GN 시연 구성품 2 SKU와 별도 파생 형상 2개를 추가했다. FG24-N 기존 편집 CAD와 기존 RD20 CAD를 재사용하고, 공식 치수·일반 다이얼·표시 패널·색·개별 문 자세를 구분했다. 동일 형상 승인 없이 두 새 SKU를 R2와 같은 형상 그룹에 묶지 않았다.
- 누적 단품 시각화 자산 5 SKU / 고유 형상 그룹4개. 그중 외관 90점 검수 완료는 기존3개이며, **추가 시연2개는 외관 점수를 승인하지 않았다.** 완전한 외관 납품 자산으로 확대 집계하지 않는다.
- 공식 호환표는 초기5개 조합과 별도 가이드 예제1개를 그대로 유지했다. 새로 호환을 추정한 조합은 없다. 워시타워 원바디 제품과 혼합하지 않는다.
- 새 편집 원본은 그룹별 F3D·STEP·mm OBJ·BLEND, 새 웹 GLB는 2 SKU × 닫힘/인터랙티브/열림 6개다. 좌표·내장 텍스처·독립 DoorHinge 규약은 R2와 같다. 신규 FX/RD 공용 CAD를 색상만 바꿔 복제하지 않았다.
- FG24EN의 재사용 측면 그립을 포함한 CAD 폭은700.239mm다. 공식 명목 폭700mm와의0.239mm 차이는 내부1mm 파이프라인 QA 범위로 기록한다. LG 허용공차가 아니며 실제 설치 통과 근거로 쓰지 않는다.

## 실제 편집기 검수

원래 앱을 변경하지 않고 격리 개발 편집기 사본과 합성 프로젝트에서 검사했다.

1. KX를 선택해 두 단품을 직렬로 배치하고, 조합 호환 확인·키트 단종·조달 확인 필요와 세트 버튼 없음이 함께 표시됨을 확인했다.
2. KG로 구성 교체 후 FG24EN/RG20GN/WMKITE1이 보존되고 정확한 세트 URL만 구매 버튼으로 표시됨을 확인했다. 구매 상품1건·구성품 중복 합산 없음과 설치 확인 필요를 확인했다.
3. RG20GN이 실제로 그린 GLB로 보이고, 단품 카탈로그·단품 구매 버튼에 없으며 독립 개방·저장 복원이 됨을 확인했다.
4. R2의 단독→병렬→직렬, 두 문 조작, 키트 변경, 경계값, 저장 복원 및 기존 시드 프로젝트 열기를 재검사했다. 비동기 모델 로딩이 끝난 실제 SKU를 확인한 뒤 색을 비교한다.
5. 신규 GLB 6개와 편집기가 제공한 파일 해시 일치, 편집 BLEND 내장 리소스, F3D/STEP 재열기를 확인했다. 원본 CAD와 다른 가전의 코드·자산 해시는 보존했다.

화면과 판정 근거: `web-qa/commerce-results.json`, `web-qa/commerce-*.png`, `commerce-asset-verification.json`, `native-verification-commerce.json`, `commerce-sales-verification.json`. 기존3개 외관 점수는 `visual-review.json`, R2 보고서는 `appearance-r2-report.md`다.

## 설치 보류

세트 구매 가능과 설치 적합은 독립이다. 정확한 키트 변환·설치 완료 높이·앞면 정렬, 실제 힌지·최대각·손잡이 돌출·전체 개폐 경로, 현장 반입·전원·급수·배수·호스/플러그·수평·단차·벽 고정·서비스 접근은 미확인 상태로 유지한다. 신규 문140°/145°도 해당 SKU 사진에 맞춘 시각화 자세이며 실제 최대각이 아니다. 본체 높이 합이나 단품 열린 깊이를 직렬 설치 완료값으로 사용하지 않는다.

## 변경분 적용

R2 웹 ZIP을 풀어 둔 **작업 패키지 폴더에** R3 웹 변경분 ZIP을 같은 상대경로로 덮어 쓴다. R3는 R2 이후 변경·추가 파일만 담으며 R2의 GLB9개를 중복 포함하지 않는다. 기존 카탈로그 전체 파일은 납품하지 않는다. 편집 원본 변경분 ZIP도 R2 원본 패키지에 합쳐 사용한다.

```powershell
python -X utf8 tools/laundry/apply_local.py --web-root "C:\개발\housetwin-redesign"
```

서버를 재시작한 뒤, 두 제품 중 하나를 선택하고 ‘공식 조합’에서 검수용/구매 시연용을 고른다. 구성 교체는 두 SKU·키트·모드를 함께 변경하며 현장 입력을 비워 다시 확인한다. 단독·병렬로 변경하면 직렬 키트와 세트 구매 항목을 해제한다. 기존 적용 해시와 충돌하면 중단하며, `--rollback`은 기록된 변경만 복원한다. 백업·적용 영수증을 보존한다.

## 다음 시연 전 판매 재확인

구매 버튼은 근거를 확인한 한국 날짜에만 활성화한다. 다른 날짜는 ‘확인 필요’로 보류한다. 다음 시연 전 아래 순서로 공식 페이지를 다시 조회하고, 판매 데이터만 갱신한 뒤 개발 사본에 다시 적용·재시작한다. 정보만 제공·판매 알림·단종·품절·미확인을 구매 가능으로 바꾸지 않는다.

```powershell
python -X utf8 tools/laundry/commerce_research.py
python -X utf8 tools/laundry/prepare_commerce.py --sales-only
python -X utf8 tools/laundry/apply_local.py --web-root "C:\개발\housetwin-redesign"
```

실제 조회 시 한국 날짜를 자동 기록한다. 판매 데이터 정규화는 원문 영수증의 확인 날짜를 유지하므로 오래된 HTML을 날짜만 바꿔 새 근거로 만들 수 없다. 새 원문 해시와 실제 편집기 구매 표시를 재검사한다. `--sales-only`는 기존 모델 계약·원본·GLB를 덮어쓰지 않는다.
