# 제품 데이터 출처 기록

## 2026-12-16 전 모델 설치 조건 확대

지연 모델 범위 밖도 현재 카탈로그 1,258 SKU와 3D 연결 513 SKU를 기준으로 조사했다. 공식 조건 추가 파일은 `data/catalog/appliance_site_conditions.json`(112개 정확 SKU), `data/catalog/tv_installation.json`(35개 정확 SKU)이다. 각 항목의 원문 URL·조회일·페이지/스펙 위치와 조건 종류를 보존한다. 기존 지연 조건과 겹치는 모델이 있으므로 두 파일 수를 전체 검증 모델 수로 더하지 않는다.

- 전자레인지 27종·광파오븐 18종: 해당 LG 제품 페이지 설치환경의 지지면 850 mm, 측면/뒤 100 mm, 위 200 mm. 실제 배치 높이로 판정하며 현장 답변으로 낮은 선반을 통과시키지 않는다.
- SC5 14종: 왼쪽 30/오른쪽 40/뒤 50/위 25 mm. S5·SC3·S3로 확대하지 않는다. 슈케어 SS4R 2종: 측면/뒤 50/위 200 mm와 공식 개방 115° 확인 항목. 화면 리그 최대각과 별개다.
- 와인셀러 W0082 5종·W1212GB·W1213GG: 해당 설명서의 측면/뒤/위 100 mm.
- 공기청정기·제습기의 성능 권장거리와 가습기 HW500DAS/HW300BBB/HW300DBL의 변형·변색 방지 주의조건을 구분한다. HW 3종의 벽 1,000 mm는 실제 벽 solid 최단 거리로 검사한다. AS405BWRP/RR은 전도방지 벽 고정과 전문기사 설치가 필요하다. LS3의 좌우 권장을 뒤 거리로 복사하지 않는다.
- TV 35종: 각 모델 설치 방식·전체/받침 치수·무게·VESA를 기록한다. 검증된 받침 외곽만 지지면 검사에 사용하고 전체 본체 충돌은 유지한다. 가변 스탠드 115QNED90BS의 높이 선택은 미확인으로 둔다.
- X321/Y321/Z321 8종: 공식 깊이 670 mm와 실제 GLB 707 mm 차이를 기존 `model_review`에 연결했다. 제품이나 모델을 축소하지 않고 큰 외곽으로 경계·충돌을 검사한다.

상세 실행 근거와 한계는 [전 모델 검수](qa/2026-12-16-all-model-installation.md), [기하 검사](qa/2026-12-16-all-model-envelope.md), [포터블·TV](qa/2026-12-16-portable-tv-installation.md)에 구분해 기록한다. 자료가 없는 공식 최대각·호스·현장 전원/급배수 조건은 확인 필요다.

## 2026-12-16 지연 모델 설치 조건 보완

모델 자료 `jiyeonson@0adbbfa2`의 SKU 디렉터리192개와 앱 `jaegon@69e60551`을 대조했다. 연결155개(공개153·기존 저장 호환2), 카탈로그만7개, 자료에만30개다. 이 작업은 모델 치수·가격·색상·판매 여부·GLB를 바꾸거나 자료 브랜치를 앱에 합치지 않는다. 정확한 범위는 `data/catalog/jiyeon_site_conditions.json.scope`에 기록한다.

- **T873MEE111**: [LG 냉장고 설치가이드](https://www.lge.co.kr/story/setup-guide/refrigerator-installation-guide)의 T875 계열(T873 포함)50/50/20mm, 최소높이1807·깊이968mm를 반영했다. 일반 설명서와 적용 프로필·기준면이 달라 현장 확인 상태를 별도 보존한다.
- **S836MEE022**: 같은 가이드의50/50/20mm·높이1810·깊이963mm는 기존 값 그대로다. 도면의 좌143°·우144°는 리그의 `official_reference_deg`로 기록하고 실제 하드웨어 최대각(`official_max_deg`)은 null이다. 일반 설명서 적용 프로필 확인 필요.
- **K135LW123**: [LG 설명서17쪽](https://gscs-b2c.lge.com/open/downloadFile?fileId=qGPNLRg4X5sYBHEGDN4ZNQ#page=17)의 본체높이900·열림높이1448mm를 구분했다.
- **B053S14**: [LG 설명서15쪽](https://gscs-b2c.lge.com/open/downloadFile?fileId=MZtKFUFDpyYUOg55iw#page=15) 유형1의 본체443×501×450mm·전체 열린 외곽850×850mm를 구분했다. 이번 웹 조회에서는 다운로드가 제한되어 전달받은 해당 공식 페이지 이미지와 기존 모델 문서를 대조했다. 사진 리그160°를 공식 최대각으로 쓰지 않는다.
- **DEE6BGE·DEE6EWE**: [LG 식기세척기 설치가이드](https://www.lge.co.kr/story/user-guide/dishwashers-install-guide)의 DE 저상 그룹, 제품 전면590mm, 걸레받이100~120mm·다리20mm·내고835mm 조건과 DE 설명서(`fileId=47eEeOZ5yQ3pVzw1uosMxg`,58쪽)의 표준 개구부를 구분해 기록했다. DU 규칙은 보존한다.
- **정수기 소유16모델**: 기존 SKU별 `needs_drain`·`install_mm`을 재사용한다. [LG 정수기 설치가이드](https://www.lge.co.kr/story/user-guide/lg-water-purifiers-install-guide)의 편측100mm와 출수구 타공28mm·장식링52mm·하부102×70mm를 구분한다. 기존28mm 타공 조건을 가진 WU6모델만 정확 비교로 보완했다.
- **오븐14·세탁56모델**: 모델 자료의 `integration/ovens-installation`, `integration/ovens-conditions`, `integration/laundry` 계약과 SKU별 공식 설명서 출처·쪽수·미확인 필드를 `jiyeon_site_conditions.json`에 보존했다. 기존 카탈로그 방열·`laundry_r6.json`의 실제 키트/조합을 재사용한다. 원본 사진·ZIP·모델 검수 이미지는 git·웹·API에 추가하지 않는다.

이전 자산 이관의 해시는 변경하지 않는다. `tests/fixtures/jiyeon-installation-updates-20261216.json`에 이번 네 SKU의 전후 필드만 기록하고, 정확한 현재값을 검사한 다음 해당 필드만 복원해 과거 보존 검사를 수행한다. 상세 근거와 현장 확인은 [검수 기록](qa/2026-12-16-jiyeon-installation-fit.md)에 있다.

| sku | 제품명 | 출처 URL | 확인일 | 확인한 값 | 비고 |
|-----|--------|----------|--------|-----------|------|
| G646GBB031 | LG 디오스 AI 오브제컬렉션 냉장고 Fit & Max (650L) | https://www.lge.co.kr/refrigerators/g646gbb031 | 2026-11-19 | 제품 크기, 색상, 재질, 설치 공간, 이격(좌우) | 좌우 4mm: 제품 페이지 FAQ 'Fit & Max 냉장고는 … 좌,우 4mm의 공간만 있어도 설치'; 필요 공간 높이 최소 1,869 · 깊이 최소 700(권장 720) · 상단 9mm: 설치가이드 '하냉동 600L (26년형・G646)' https://www.lge.co.kr/story/setup-guide/refrigerator-installation-guide; 깊이 709는 후면 운반핸들 포함(핸들 제외 698) |
| G646MEE021 | LG 디오스 AI 오브제컬렉션 냉장고 Fit & Max (650L, 메탈) | https://www.lge.co.kr/refrigerators/g646mee021 | 2026-11-19 | 제품 크기, 색상, 재질, 설치 공간, 이격(좌우) | 좌우 4mm: 제품 페이지 FAQ 'Fit & Max 냉장고는 … 좌,우 4mm의 공간만 있어도 설치'; 필요 공간 높이 최소 1,869 · 깊이 최소 700(권장 720) · 상단 9mm: 설치가이드 '하냉동 600L (26년형・G646)' https://www.lge.co.kr/story/setup-guide/refrigerator-installation-guide; 깊이 709는 후면 운반핸들 포함(핸들 제외 698) |
| G646SVV031 | LG 디오스 AI 오브제컬렉션 냉장고 Fit & Max (650L, 실버) | https://www.lge.co.kr/refrigerators/g646svv031 | 2026-11-19 | 제품 크기, 색상, 재질, 설치 공간, 이격(좌우) | 좌우 4mm: 제품 페이지 FAQ 'Fit & Max 냉장고는 … 좌,우 4mm의 공간만 있어도 설치'; 필요 공간 높이 최소 1,869 · 깊이 최소 700(권장 720) · 상단 9mm: 설치가이드 '하냉동 600L (26년형・G646)' https://www.lge.co.kr/story/setup-guide/refrigerator-installation-guide; 깊이 709는 후면 운반핸들 포함(핸들 제외 698) |
| M616GBB0M1 | LG 디오스 AI 오브제컬렉션 냉장고 Fit & Max (609L) | https://www.lge.co.kr/refrigerators/m616gbb0m1 | 2026-11-19 | 제품 크기, 색상, 재질, 이격(좌우) | 좌우 4mm: 제품 페이지 FAQ 'Fit & Max 냉장고는 … 좌,우 4mm의 공간만 있어도 설치'; 설치가이드에서 이 모델군의 필요 공간을 따로 확인하지 못함 → 상단·후면 null |
| D646GBB041 | LG 디오스 AI 오브제컬렉션 냉장고 Fit & Max 컨버터블 드로어 (628L) | https://www.lge.co.kr/refrigerators/d646gbb041 | 2026-11-19 | 제품 크기, 색상, 재질, 이격(좌우) | 좌우 4mm: 제품 페이지 FAQ 'Fit & Max 냉장고는 … 좌,우 4mm의 공간만 있어도 설치'; 설치가이드에서 이 모델군의 필요 공간을 따로 확인하지 못함 → 상단·후면 null |
| Z386GBB281 | LG 디오스 AI 오브제컬렉션 김치톡톡 Fit & Max (386L) | https://www.lge.co.kr/kimchi-refrigerators/z386gbb281 | 2026-11-19 | 제품 크기, 색상, 재질, 설치 공간, 이격(좌우) | 좌우 4mm: 제품 페이지 FAQ 'Fit & Max 냉장고는 … 좌,우 4mm의 공간만 있어도 설치'; 필요 공간 높이 최소 1,869 · 깊이 최소 700(권장 720) · 상단 9mm: 설치가이드 '김치냉장고 300L (26년형・Z386)' https://www.lge.co.kr/story/setup-guide/refrigerator-installation-guide |
| Z386MEE221 | LG 디오스 AI 오브제컬렉션 김치톡톡 Fit & Max (386L, 메탈) | https://www.lge.co.kr/kimchi-refrigerators/z386mee221 | 2026-11-19 | 제품 크기, 색상, 재질, 설치 공간, 이격(좌우) | 좌우 4mm: 제품 페이지 FAQ 'Fit & Max 냉장고는 … 좌,우 4mm의 공간만 있어도 설치'; 필요 공간 높이 최소 1,869 · 깊이 최소 700(권장 720) · 상단 9mm: 설치가이드 '김치냉장고 300L (26년형・Z386)' https://www.lge.co.kr/story/setup-guide/refrigerator-installation-guide |
| Z386SLL281 | LG 디오스 AI 오브제컬렉션 김치톡톡 Fit & Max (386L, 럭스 실버) | https://www.lge.co.kr/kimchi-refrigerators/z386sll281 | 2026-11-19 | 제품 크기, 색상, 재질, 설치 공간, 이격(좌우) | 좌우 4mm: 제품 페이지 FAQ 'Fit & Max 냉장고는 … 좌,우 4mm의 공간만 있어도 설치'; 필요 공간 높이 최소 1,869 · 깊이 최소 700(권장 720) · 상단 9mm: 설치가이드 '김치냉장고 300L (26년형・Z386)' https://www.lge.co.kr/story/setup-guide/refrigerator-installation-guide |
| Z484GBB172 | LG 디오스 오브제컬렉션 김치톡톡 Fit & Max (480L) | https://www.lge.co.kr/kimchi-refrigerators/z484gbb172 | 2026-11-19 | 제품 크기, 색상, 재질, 설치 공간, 이격(좌우) | 좌우 4mm: 제품 페이지 FAQ 'Fit & Max 냉장고는 … 좌,우 4mm의 공간만 있어도 설치'; 필요 공간 높이 최소 1,875 · 깊이 최소 700 · 상단 15mm: 설치가이드 '김치냉장고 400L (25년형・Z484)' https://www.lge.co.kr/story/setup-guide/refrigerator-installation-guide |
| DUE6BGE | LG 디오스 오브제컬렉션 식기세척기 (빌트인/14인용) | https://www.lge.co.kr/dishwashers/due6bge | 2026-11-19 | 제품 크기, 색상, 재질 | 설치타입: 빌트인전용. 설치 공간·이격은 제품 페이지에 없음 → null |
| DUE6EWL2E | LG 디오스 오브제컬렉션 식기세척기 (빌트인/14인용, 화이트) | https://www.lge.co.kr/dishwashers/due6ewl2e | 2026-11-19 | 제품 크기, 색상, 재질 | 설치타입: 빌트인전용. 설치 공간·이격은 제품 페이지에 없음 → null |
| BEI3QKBLOE | LG 디오스 오브제컬렉션 인덕션 3구 | https://www.lge.co.kr/electric-ranges/bei3qkbloe | 2026-11-19 | 제품 크기, 색상, 재질, 타공 | 싱크대 타공치수 560 x 65 x 480 |
| BEF3AMB4E | LG 디오스 인덕션 3구 (와이드존) | https://www.lge.co.kr/electric-ranges/bef3amb4e | 2026-11-19 | 제품 크기, 색상, 재질, 타공 | 싱크대 타공치수 560 x 65 x 480 |
| BEF3ASMLE | LG 디오스 인덕션 3구 (와이드존, 무광블랙) | https://www.lge.co.kr/electric-ranges/bef3asmle | 2026-11-19 | 제품 크기, 색상, 재질, 타공 | 싱크대 타공치수 560 x 65 x 480 |
| WU523AWB | LG 퓨리케어 오브제컬렉션 정수기 (빌트인, 냉온정) | https://www.lge.co.kr/water-purifiers/wu523awb | 2026-11-19 | 제품 크기, 색상, 재질 | 언더싱크형. 파우셋 48 x 264 x 188 |
| WU523ACB | LG 퓨리케어 오브제컬렉션 정수기 (빌트인, 냉온정, 베이지) | https://www.lge.co.kr/water-purifiers/wu523acb | 2026-11-19 | 제품 크기, 색상, 재질 | 언더싱크형. 파우셋 48 x 264 x 188 |

## 2026-11-20 추가: LG 생활가전 전체 라인업

LGE.COM 제품 메뉴(주방·생활·리빙·TV)의 생활가전 카테고리마다 베스트랭킹·추천순 위쪽 모델을 골라 제품 페이지 스펙 표의 크기·색상만 옮겼다. 설치 공간·이격은 페이지에 따로 적힌 것이 없어 모두 null.
카테고리: 컨버터블 패키지(냉장·냉동·김치 전용고), 와인셀러, 광파오븐·전자레인지, 워시타워·워시콤보, 세탁기, 건조기, 스타일러, 슈케어, TV, 스탠바이미, 에어컨(스탠드), 공기청정기, 가습기, 제습기, 청소기(올인원타워).
TV·스탠바이미는 스탠드 포함 크기, 에어컨은 스탠드 실내기 크기를 썼다 (벽걸이·실외기는 메모에).
hex_approx는 이 묶음부터 제품 사진 중앙값 대신 LGE.COM 색상 이름에 맞춘 근사색이다 (사진 대부분이 연출 사진이라 중앙값이 제품색이 아니었음).

| SKU | 제품명 | 출처 | 확인일 | 가져온 값 | 메모 |
|---|---|---|---|---|---|
| Y323MEF | LG 컨버터블 패키지 오브제컬렉션 (냉동전용고) | https://www.lge.co.kr/product/convertible-refrigerators/y323mef | 2026-11-20 | 제품 크기, 색상, 재질 | 크기 (WxHxD) 595 x 1,860 x 707: 제품 페이지 스펙 표; 설치타입: 빌트인 타입, 1도어, 좌/우 가변도어, 페어설치키트 적용가능 |
| Z323MEF | LG 컨버터블 패키지 오브제컬렉션 (김치전용고) | https://www.lge.co.kr/product/convertible-refrigerators/z323mef | 2026-11-20 | 제품 크기, 색상, 재질 | 크기 (WxHxD) 595 x 1,860 x 707: 제품 페이지 스펙 표; 설치타입: 빌트인 타입, 1도어, 좌/우 가변도어, 페어설치키트 적용가능 |
| X323MEF | LG 컨버터블 패키지 오브제컬렉션 (냉장전용고) | https://www.lge.co.kr/product/convertible-refrigerators/x323mef | 2026-11-20 | 제품 크기, 색상, 재질 | 크기 (WxHxD) 595 x 1,860 x 707: 제품 페이지 스펙 표; 설치타입: 빌트인 타입, 1도어, 좌/우 가변도어, 페어설치키트 적용가능 |
| Y324GB7 | LG 컨버터블 패키지 오브제컬렉션 Fit & Max (냉동전용고) | https://www.lge.co.kr/product/convertible-refrigerators/y324gb7 | 2026-11-20 | 제품 크기, 색상, 재질 | 크기 (WxHxD) 598 x 1,860 x 670: 제품 페이지 스펙 표; 설치타입: Fit & Max, 1도어, 좌/우 가변도어 |
| X324GB7 | LG 컨버터블 패키지 오브제컬렉션 Fit & Max (냉장전용고) | https://www.lge.co.kr/product/convertible-refrigerators/x324gb7 | 2026-11-20 | 제품 크기, 색상, 재질 | 크기 (WxHxD) 598 x 1,860 x 670: 제품 페이지 스펙 표; 설치타입: Fit & Max, 1도어, 좌/우 가변도어 |
| W1213GG | LG 디오스 오브제컬렉션 와인셀러 (121병) | https://www.lge.co.kr/product/winecellar/w1213gg | 2026-11-20 | 제품 크기, 색상, 재질 | 크기 (WxHxD) 595 x 1,488 x 585: 제품 페이지 스펙 표; 121병, 2존(상/하) |
| W1212GB | LG 디오스 오브제컬렉션 와인셀러 (121병, 베이지) | https://www.lge.co.kr/product/winecellar/w1212gb | 2026-11-20 | 제품 크기, 색상, 재질 | 크기 (WxHxD) 595 x 1,488 x 585: 제품 페이지 스펙 표; 121병, 2존(상/하), 다중 글라스 도어 |
| W0492GG | LG 디오스 오브제컬렉션 와인셀러 (49병) | https://www.lge.co.kr/product/winecellar/w0492gg | 2026-11-20 | 제품 크기, 색상, 재질 | 크기 (WxHxD) 595 x 838 x 580: 제품 페이지 스펙 표; 49병, 다중 글라스 도어 |
| W0082GLE | LG 디오스 오브제컬렉션 와인셀러 (8병) | https://www.lge.co.kr/product/winecellar/w0082gle | 2026-11-20 | 제품 크기, 색상, 재질 | 크기 (WxHxD) 282 x 497 x 534: 제품 페이지 스펙 표; 8병, 싱글존 |
| MLJ32ERS | LG 디오스 오브제컬렉션 광파오븐 (32L) | https://www.lge.co.kr/product/microwaves-and-ovens/mlj32ers | 2026-11-20 | 제품 크기, 색상, 재질 | 크기 (WxHxD) 527 x 394 x 480: 제품 페이지 스펙 표; 상하도어. 설치환경: 윗면 20cm 이상, 측면/뒷면 벽과 10cm 이상, 바닥에서 85cm 이상 |
| MLJ39ER | LG 디오스 오브제컬렉션 광파오븐 (39L) | https://www.lge.co.kr/product/microwaves-and-ovens/mlj39er | 2026-11-20 | 제품 크기, 색상, 재질 | 크기 (WxHxD) 540 x 325 x 523: 제품 페이지 스펙 표; 슬림형, 상하도어. 설치환경: 윗면 20cm 이상, 측면/뒷면 벽과 10cm 이상, 바닥에서 85cm 이상 |
| MW23FDI | LG 디오스 오브제컬렉션 전자레인지 (23L) | https://www.lge.co.kr/product/microwaves-and-ovens/mw23fdi | 2026-11-20 | 제품 크기, 색상, 재질 | 크기 (WxHxD) 476 x 272 x 369: 제품 페이지 스펙 표; 슬림형, 좌우도어. 설치환경: 윗면 20cm 이상, 측면/뒷면 벽과 10cm 이상 |
| WL21WDU | LG 트롬 오브제컬렉션 워시타워 | https://www.lge.co.kr/product/all-in-one-laundry/wl21wdu | 2026-11-20 | 제품 크기, 색상, 재질 | 크기 (WxHxD) 700 x 1,890 x 830: 제품 페이지 스펙 표; 도어 열림 시 깊이 1,410 |
| WL21EGZU | LG 트롬 오브제컬렉션 워시타워 (네이처 베이지/그린) | https://www.lge.co.kr/product/all-in-one-laundry/wl21egzu | 2026-11-20 | 제품 크기, 색상, 재질 | 크기 (WxHxD) 700 x 1,890 x 830: 제품 페이지 스펙 표; 도어 열림 시 깊이 1,410. 색상 (세탁/건조) 네이처 베이지 / 네이처 그린 |
| FH25KA | LG 트롬 오브제컬렉션 워시콤보 | https://www.lge.co.kr/product/all-in-one-laundry/fh25ka | 2026-11-20 | 제품 크기, 색상, 재질 | 크기 (WxHxD) 700 x 990 x 830: 제품 페이지 스펙 표; 도어 열림 시 770 x 990 x 1,410 |
| FX24KNTR | LG 트롬 오브제컬렉션 세탁기 (24kg) | https://www.lge.co.kr/product/washing-machines/fx24kntr | 2026-11-20 | 제품 크기, 색상, 재질 | 크기 (WxHxD) 700 x 990 x 830: 제품 페이지 스펙 표; 도어 열림 시 깊이 1,410 |
| FX24ENER | LG 트롬 오브제컬렉션 세탁기 (24kg, 네이처 베이지) | https://www.lge.co.kr/product/washing-machines/fx24ener | 2026-11-20 | 제품 크기, 색상, 재질 | 크기 (WxHxD) 700 x 990 x 830: 제품 페이지 스펙 표; 도어 열림 시 깊이 1,410 |
| RD20KNTR | LG 트롬 오브제컬렉션 건조기 (20kg) | https://www.lge.co.kr/product/dryers/rd20kntr | 2026-11-20 | 제품 크기, 색상, 재질 | 크기 (WxHxD) 700 x 990 x 824: 제품 페이지 스펙 표; 도어 열림 시 깊이 1,380 |
| RD21ESER | LG 트롬 오브제컬렉션 건조기 (21kg, 네이처 베이지) | https://www.lge.co.kr/product/dryers/rd21eser | 2026-11-20 | 제품 크기, 색상, 재질 | 크기 (WxHxD) 700 x 990 x 824: 제품 페이지 스펙 표; 도어 열림 시 깊이 1,380 |
| SC5GMR80S | LG 스타일러 AI 오브제컬렉션 (2026, 블랙틴트미러) | https://www.lge.co.kr/product/lg-styler/sc5gmr80s | 2026-11-20 | 제품 크기, 색상, 재질 | 크기 (WxHxD) 600 x 1,965 x 620: 제품 페이지 스펙 표; 우측 열림, 도어 열림 시 깊이 1,190 |
| SC5MBR80S | LG 스타일러 AI 오브제컬렉션 (2026, 샌드 베이지) | https://www.lge.co.kr/product/lg-styler/sc5mbr80s | 2026-11-20 | 제품 크기, 색상, 재질 | 크기 (WxHxD) 600 x 1,965 x 620: 제품 페이지 스펙 표; 우측 열림, 도어 열림 시 깊이 1,190 |
| SC5MSR82A | LG 스타일러 오브제컬렉션 (에센스 화이트) | https://www.lge.co.kr/product/lg-styler/sc5msr82a | 2026-11-20 | 제품 크기, 색상, 재질 | 크기 (WxHxD) 600 x 1,965 x 620: 제품 페이지 스펙 표; 우측 열림, 도어 열림 시 깊이 1,190 |
| SS4RHS60E | LG 스타일러 오브제컬렉션 슈케어 (에센스 그라파이트) | https://www.lge.co.kr/product/shoe-care/ss4rhs60e | 2026-11-20 | 제품 크기, 색상, 재질 | 크기 (WxHxD) 380 x 1,008 x 390: 제품 페이지 스펙 표; 최대 4켤레, 우측 열림, 도어 열림 시 깊이 750 |
| SS4RWS60E | LG 스타일러 오브제컬렉션 슈케어 (에센스 화이트) | https://www.lge.co.kr/product/shoe-care/ss4rws60e | 2026-11-20 | 제품 크기, 색상, 재질 | 크기 (WxHxD) 380 x 1,008 x 390: 제품 페이지 스펙 표; 최대 4켤레, 우측 열림, 도어 열림 시 깊이 750 |
| OLED65C5ENA | LG 올레드 evo AI 65형 (벽걸이형) | https://www.lge.co.kr/product/tvs/oled65c5ena-wall | 2026-11-20 | 제품 크기, 색상 | 크기 (WxHxD) 1,441 x 826 x 45: 제품 페이지 스펙 표; 스탠드 제외 1,441 x 826 x 45.1 (깊이 45로 반올림). 화면 163cm |
| 65QNED65BBA | LG QNED AI 65형 (스탠드형) | https://www.lge.co.kr/product/tvs/65qned65bba-stand | 2026-11-20 | 제품 크기, 색상 | 크기 (WxHxD) 1,447 x 901 x 269: 제품 페이지 스펙 표; 스탠드 포함 크기. 스탠드 제외 1,447 x 838 x 70.8, 스탠드 1,185 x 269 |
| OLED77B6BNA | LG 올레드 AI 77형 (스탠드형) | https://www.lge.co.kr/product/tvs/oled77b6bna-stand | 2026-11-20 | 제품 크기, 색상 | 크기 (WxHxD) 1,719 x 1,057 x 268: 제품 페이지 스펙 표; 스탠드 포함 크기. 스탠드 제외 1,719 x 989 x 50.9, 스탠드 1,390 x 268 |
| 27LX6TPGA | LG 스탠바이미 2 | https://www.lge.co.kr/product/stan-by-me/27lx6tpga | 2026-11-20 | 제품 크기, 색상 | 크기 (WxHxD) 623 x 1,265 x 398: 제품 페이지 스펙 표; 스탠드 포함 크기. 스탠드 제외 623 x 364 x 28.5, 스탠드 398 x 398 |
| 32LX6BPGA | LG 스탠바이미 2 Max | https://www.lge.co.kr/product/stan-by-me/32lx6bpga | 2026-11-20 | 제품 크기, 색상 | 크기 (WxHxD) 724 x 1,308 x 420: 제품 페이지 스펙 표; 스탠드 포함 크기. 스탠드 제외 724 x 421 x 28.5, 스탠드 420 x 420 |
| FQ18GV3EK2 | LG 휘센 AI 오브제컬렉션 뷰I 에어컨 2in1 (스탠드) | https://www.lge.co.kr/product/air-conditioners/fq18gv3ek2 | 2026-11-20 | 제품 크기, 색상 | 크기 (WxHxD) 350 x 1,840 x 295: 제품 페이지 스펙 표; 스탠드 실내기 크기. 벽걸이 754 x 308 x 189, 실외기 870 x 650 x 330은 따로 |
| FQ17GU1ED2 | LG 휘센 AI 오브제컬렉션 뷰II 에어컨 2in1 (스탠드) | https://www.lge.co.kr/product/air-conditioners/fq17gu1ed2 | 2026-11-20 | 제품 크기, 색상 | 크기 (WxHxD) 350 x 1,840 x 295: 제품 페이지 스펙 표; 스탠드 실내기 크기. 벽걸이 754 x 308 x 189, 실외기 870 x 650 x 330은 따로 |
| AS305DWWL | LG 퓨리케어 AI 360˚ 공기청정기 플러스 | https://www.lge.co.kr/product/air-purifier/as305dwwl | 2026-11-20 | 제품 크기, 색상 | 크기 (WxHxD) 376 x 1,073 x 376: 제품 페이지 스펙 표 |
| AS356NSMA | LG 퓨리케어 AI 오브제컬렉션 360˚ 공기청정기 M7 | https://www.lge.co.kr/product/air-purifier/as356nsma | 2026-11-20 | 제품 크기, 색상 | 크기 (WxHxD) 377 x 1,100 x 377: 제품 페이지 스펙 표 |
| AS186HWWL | LG 퓨리케어 360˚ 공기청정기 Hit | https://www.lge.co.kr/product/air-purifier/as186hwwl | 2026-11-20 | 제품 크기, 색상 | 크기 (WxHxD) 315 x 511 x 315: 제품 페이지 스펙 표 |
| HY706RWUAB | LG 퓨리케어 오브제컬렉션 하이드로타워 | https://www.lge.co.kr/product/humidifiers/hy706rwuab | 2026-11-20 | 제품 크기, 색상 | 크기 (WxHxD) 310 x 986 x 310: 제품 페이지 스펙 표; 크기 310(240) x 986 x 310(240): 아래 310, 위 240 |
| DQ235MWGA | LG 휘센 오브제컬렉션 제습기 | https://www.lge.co.kr/product/dehumidifiers/dq235mwga | 2026-11-20 | 제품 크기, 색상 | 크기 (WxHxD) 410 x 640 x 210: 제품 페이지 스펙 표 |
| AX920BWE | LG 코드제로 오브제컬렉션 A9S (올인원타워) | https://www.lge.co.kr/product/vacuum-cleaners/ax920bwe | 2026-11-20 | 제품 크기, 색상 | 크기 (WxHxD) 300 x 1,100 x 245: 제품 페이지 스펙 표; 올인원타워 포함 크기 |

## 2026-11-20 추가: LGE.COM 생활가전 전체 (1,097종, 카탈로그 합계 1,150종)

LGE.COM 생활가전 카테고리 26곳의 제품 목록(1,480개)을 모두 열어 제품 페이지 스펙 표의 크기·색상·구분을 옮겼다. SKU별 표: [catalog-sources-lgecom-all.md](catalog-sources-lgecom-all.md)
- 뺀 것: 세트·패키지 상품(이름에 `+`, 컨버터블 2·3대 묶음), 본체만 파는 패널 선택형(`AAA`), 설치 키트·액세서리·소모품(페어 설치 키트, 자동 급배수 키트, 창호형 마감키트, 스마트 캠, 갤러리 스탠드, 키높이 수납함, 틔운 영양제, 수제맥주 캡슐), 업소용(업소용 청소기, 상업용 제습기), 크기 표가 없는 제품, 케어솔루션(구독) 페이지에 같은 모델이 또 있는 것
- 보류: 포터블 인덕션 HEI1V9E (스펙 표 300 x 410 x 40이 다른 인덕션과 축 순서가 달라 보여서), 퓨리케어 스탠드 공기청정기 AS405BWRP (590 x 320 x 1,840도 같은 이유)
- TV는 벽걸이형이면 스탠드 제외 크기, 스탠드형이면 스탠드 포함 크기. 에어컨 2in1은 스탠드 실내기 크기 (벽걸이 실내기·실외기는 따로)
- 색상: 스펙 표 `색상` 값 그대로. 스타일러·광파오븐·전자레인지는 `도어 색상` 값 (아래 "색상 채우기"). 표기가 없는 TV·스탠바이미·안마의자·식물재배기는 `color: null`
- hex_approx: 색상 이름에 맞춘 근사색 (공식 아님). 재질(material)은 이 묶음에서 옮기지 않아 null
- 설치 공간·이격·타공 치수는 제품 페이지에 따로 없어 null (기존 16개 빌트인 모델 값을 같은 모델이라고 가정해 복사하지 않음)
- 새 종류: 안마의자(massage_chair), 식물재배기(plant_grower, LG 틔운 미니)

## 공통 출처
- Fit & Max 좌우 4mm: 각 Fit & Max 제품 페이지 FAQ ("좌,우 4mm의 공간만 있어도 설치할 수 있습니다")
- 냉장고·김치냉장고 설치가이드: https://www.lge.co.kr/story/setup-guide/refrigerator-installation-guide — "가구장 설치 공간의 높이(제품+상단 여유 공간)는 최소 …mm", "깊이(제품+후면 여유 공간)는 최소 700mm … 720mm 설계를 권장", "도어 상단과 가구장 사이의 공간은 …mm 이상", "측면과 가구장의 사이의 공간은 4mm 이상"
  - 가이드 페이지 구조가 모델군별 탭이라 자동 추출 시 섹션 경계가 섞일 수 있음 → 발표 전 G646·Z386·Z484 값은 페이지에서 눈으로 한 번 더 확인할 것
- hex_approx: 제품 대표 이미지(`/kr/images/<category>/<md…>/gallery/medium01.jpg`) 가운데 30%×40% 영역의 흰 배경 제외 중앙값. 근사값.

## 아직 없는 값
- 식기세척기 설치 공간·이격 (식기세척기 설치가이드 확인 필요)
- M616, D646 모델군 설치 공간 (설치가이드에서 해당 섹션 못 찾음)
- 오븐: LGE.COM에 빌트인 오븐이 없어 카운터형 광파오븐·전자레인지만 넣음
- 세탁기·건조기·스타일러 등 설치 공간 권장값 (제품 페이지에 없음)
- 후드: LGE.COM 국내 메뉴에 단독 후드 제품이 없음

## 벽지·바닥재 (data/finishes/finishes.json)
2026-11-20 확인. 항목별 출처 URL은 JSON의 `source_url`, 조사 정리는 `docs/finish-trends-2026.md`.
- 제품명·특징·규격은 기사·제조사 발표에 적힌 그대로. 톤 색은 공식 값이 없어 화면용 근사색(`tone_basis: approx`), Cloud Dancer만 공식 값.

## 2026-11-20 추가: 옵션 값과 문 열림 깊이

- `options`: LGE.COM 제품 페이지 스펙 표에서 그대로 옮긴 값. 표에 없으면 키를 넣지 않는다 (1,150종 중 1,147종에 하나 이상 있음).
  - `kind` 종류: 냉장고는 스펙 표 '타입'(양문형, 상냉장/하냉동, 일반형), 나머지는 LGE.COM 분류 이름(드럼세탁기, 통돌이, 올레드, QNED, 벽걸이형 …). 식기세척기는 12인용·14인용이 용량과 같아 `capacity`에만 둔다.
  - `doors` '도어 개수', `door_material` '도어스타일/재질', `door_type` '도어형태'(전자레인지·오븐)
  - `capacity_l` '전체 용량 (L)'(전자레인지·오븐은 '용량 (가용용량)(L)'의 앞 숫자), `wash_kg` '세탁 용량 (kg)', `dry_kg` '건조 용량 (kg)', `capacity` '용량'(식기세척기 인용, 스타일러 벌 수), `screen_cm` '화면 사이즈 (베젤 미포함)'
- `door_swing_mm`: 스펙 표 '도어 열림 시 크기 (WxHxD)'의 깊이에서 제품 깊이를 뺀 값. 세탁기·건조기·워시타워·워시콤보·스타일러·슈케어 183종에 넣었고 근거를 `spec_notes`에 적었다. 표에 없는 제품은 null.

## 2026-11-20 추가: 판매 상태

- `sale_status`: LGE.COM 제품 페이지에 들어 있는 판매 상태(modelStatus) 값. `ACTIVE` 판매중 748종, `SOLD_OUT` 일시품절 83종, `NOT_FOR_SALE` 비매품 278종(지난 연식 에어컨·TV가 대부분), 나머지 41종은 null(40종은 출시 예정 `READY_FOR_SALE`이라 아직 살 수 없고, 1종은 페이지에서 값을 못 읽음). 확인한 날은 `sale_checked_at`.
- 판매 상태는 자주 바뀐다. 다시 확인하면 `tools/catalog/lgecom_sale.json`을 바꾸고 `python3 tools/catalog/add_sale_status.py . tools/catalog/lgecom_sale.json <날짜>`.
- 웹 목록과 영역 추천에는 지금 파는 제품(판매중·일시품절)만 나온다. 비매품과 판매 여부를 확인 못 한 제품은 카탈로그에는 남기되 고를 수 없다. 판매 상태를 화면에 따로 적지는 않는다.

## 2026-11-20 추가: 가격

- `price_krw`: LGE.COM 제품 페이지에 보이는 판매가(원). 페이지 데이터의 `obsSellingPrice` 값이고, 검색엔진용 정보(JSON-LD `price`)와 같은 값이다. 쿠폰·카드·구독 할인은 넣지 않았다. 확인한 날은 `price_checked_at`.
- 파는 제품 831종은 모두 값이 있다(전체 1,150종 중 1,061종). 페이지에 값이 없거나 0원으로 나오는 제품(출시 예정·비매품 일부)은 null. 지어낸 값은 없다.
- 가격은 자주 바뀐다(행사 기간에 특히). 화면에 보여 줄 때는 확인한 날을 같이 적거나 "LGE.COM 기준"이라고 적는다. 다시 받으면 `tools/catalog/lgecom_prices.json`을 바꾸고 `python3 tools/catalog/add_prices.py . tools/catalog/lgecom_prices.json <날짜>`. 이 파일에는 정가(`list_price`, `obsOriginalPrice`)도 같이 적어 두었는데 카탈로그에는 판매가만 넣는다.

## 2026-11-20 추가: 색상 채우기
색상이 비어 있던 259종을 제품 페이지에서 다시 확인했다.

- 스타일러 37종, 광파오븐·전자레인지 33종: 스펙 표 `도어 색상` 값을 그대로 넣었다 (`tools/catalog/lgecom_colors.json`, `tools/catalog/add_colors.py`). hex_approx는 색상 이름에 맞춘 근사색.
- TV 173종, 스탠바이미 8종, 안마의자 6종, 식물재배기 2종: 제품 페이지 스펙 표에 색상 항목이 없다. 지어내지 않고 `color: null`로 둔다. 이 제품들은 색상 필터에 걸리지 않는다 (근사색으로 색 묶음을 짐작하지 않음).

## 2026-11-20 추가: 정수기 설치 규격
출처: 정수기 설치가이드 https://www.lge.co.kr/story/user-guide/lg-water-purifiers-install-guide (2026-11-20 확인). 제품 페이지 FAQ "정수기 설치 조건이 궁금해요"가 이 가이드로 연결된다. 가이드가 유형별로 적혀 있어 같은 유형 모델에 같은 값을 넣었다 (`tools/catalog/add_water_purifier_install.py`).

- 데스크 정수기 23종: "제품 상부에 최소 15cm 이상 여유 공간 … 벽면 측으로 10mm, 옆면 측으로 100mm 이상 … 미확보 시, 설치 불가". 싱크대 타공 "원수 혹은 배수만 약 9~10mm, 원수 및 배수호스 모두 약 15mm". "얼음/라이트온/음성인식/상하좌우+ 정수기는 배수호스 연결 위해 타공 필수".
- 스탠드 정수기 2종 (WS513SH, WS511SH): "벽면과의 간격은 10~15cm", "가구장 內 … 상부 공간 최소 35cm 이상", "제품 하단이 바닥면에 직접 … 슬라이딩 선반 위 설치 불가".
- 빌트인 정수기 5종 (WU523, WU923, WU823): "지름 28mm 타공 … 데코링 52mm 고정", "싱크볼 하판 … 가로 102mm, 세로 70mm 여유공간", "출수구와 본체 간의 거리는 최대 730mm", "벽 쪽으로 10mm, 옆 쪽으로 100mm 여유 공간", "원수로부터 5m 이내", "싱크대 55mm 타공"(하부장에 콘센트가 없을 때).
- WU923AS·WU923ACB·WU823AS는 일반형으로 들어가 있었는데, 가이드가 빌트인 정수기(WU9*3/8*3/5*3)로 분류해서 `built_in`으로 고쳤다.
- 가이드에 없는 값(스탠드의 옆·위, 빌트인의 위)은 null.

## 2026-11-21 추가: 가구 크기 프리셋
장롱·키큰장·하부장·서랍장의 크기 조절에 뜨는 칩은 실제 판매 제품의 공개 치수다 (`services/core/core/decor.py` `PRESETS`). 가구는 주문·가격과 상관없는 모양이라 치수만 쓴다. 2026-11-21 제품 페이지에서 확인.

- IKEA PAX 옷장프레임 50x58x201 cm https://www.ikea.com/kr/ko/p/pax-wardrobe-frame-white-70588624/ , 75x35x201 cm https://www.ikea.com/kr/ko/p/pax-wardrobe-frame-white-00588632/ , 100x58x236 cm https://www.ikea.com/gb/en/p/pax-wardrobe-frame-white-80458207/ (2026-12-09 다시 확인. 예전 한국 주소 20355127·00355133은 품번이 바뀌어 목록으로 넘어가서 새 주소로 바꿨다. 실측 폭 49.8·74.8, 깊이 58.0·35.5, 높이 201.2 cm. 236 cm 프레임은 한국 IKEA에서 팔지 않아 영국 페이지(높이 236.4 cm)로 확인했다)
- IKEA METOD 키큰장 60x60x200 cm https://www.ikea.com/kr/ko/p/metod-high-cabinet-white-40270938/
- IKEA METOD 하부장 40x60x80 cm https://www.ikea.com/kr/ko/p/metod-base-cabinet-white-20270883/ , 60x60x80 cm https://www.ikea.com/kr/ko/p/metod-base-cabinet-white-90270889/ , 80x60x80 cm https://www.ikea.com/kr/ko/p/metod-base-cabinet-white-10270893/ (40·80은 제품 이름의 치수)
- IKEA MALM 4칸서랍장 80x48x100 cm https://www.ikea.com/kr/ko/p/malm-chest-of-4-drawers-white-20354646/ , 6칸서랍장 160x48x78 cm https://www.ikea.com/kr/ko/p/malm-chest-of-6-drawers-white-70354644/
- (2026-11-25 추가) 아일랜드 식탁: 한샘 모디 주방수납 아일랜드식탁 120cm, 상판 120x75 cm, 높이 89 cm, 몸통 118.3x59.5 cm https://store.hanssem.com/goods/883389 (상세 페이지 '사이즈' 그림). IKEA TORNVIKEN 키친아일랜드 126x77x90 cm https://www.ikea.com/kr/ko/p/tornviken-kitchen-island-off-white-oak-30402246/ , IKEA VADHOLMA 키친아일랜드 126x79x90 cm https://www.ikea.com/kr/ko/p/vadholma-kitchen-island-black-oak-80359189/ . 기본 크기와 모델 비율은 한샘 모디 값이다.
- (2026-11-25 추가) 후드: IKEA RYTMISK 벽고정레인지후드 폭 60, 깊이 47.1, 높이 62.0 ~ 99.5 cm, 덕트 덮개 16.7x16.9 cm https://www.ikea.com/kr/ko/p/rytmisk-wall-mounted-extractor-hood-stainless-steel-10508951/ . 아일랜드 위 천장 후드(90x60 cm)와 90 cm 폭 벽 후드는 특정 제품 치수가 아니라 흔한 규격으로 잡은 모양이다. LGE.COM에는 2026-11-25 기준 후드 제품이 없다.
- 한샘·리바트 붙박이장은 폭을 집에 맞춰 주문하는 제품이라 고정 치수 칩으로 넣지 않았다. 폭·높이·깊이를 mm로 직접 적으면 된다.
- 핏 앤 맥스 옆 4 mm는 카탈로그 값 그대로다. LG FIT&MAX Wiki(https://www.lge.co.kr/story/buying-guide/refrigerators-fit-max-wiki)도 좌우 최소 4 mm라고 적고 있다. 같은 글은 위 최소 15 mm라고 하는데 카탈로그에는 9 mm인 모델이 있어 확인이 필요하다 (값은 건드리지 않음).

## 전달받은 3D 모델 묶음 (LG-HANDOFF-01, 2026-11-23)

- 묶음은 LG 공식 3D가 아니다. 겉 치수는 공식 값이고 세부 모양과 색은 사진을 보고 맞춘 것이라고 묶음 안내서에 적혀 있다.
- 옮기는 방법: `node tools/catalog/import_lg_handoff.mjs <압축 푼 폴더>`. 제품군 파일 하나에 든 색을 모델명별 파일로 풀고, 조각을 재질별로 합치고, 삼각형이 4만 5천 개를 넘으면 줄인다. 인덕션은 상판에 닿는 면이 원점이라 55 mm가 상판 아래로 들어간다.
- 묶음에 든 설치 계약(integration/contracts)과 판정 엔진은 아직 연결하지 않았다. 판정은 지금처럼 `docs/specs/fit-rules.md` 규칙으로 한다.

### 2026-11-25: 화면에는 이 묶음 제품만 내놓는다

- 목록·추천·하우니에 나오는 제품은 묶음에 든 56개 모델(28개 제품군)뿐이다. 고르는 기준은 `data/catalog/lineup.json`이고, 서버 `.env`의 `CATALOG_LINEUP=all`로 끌 수 있다.
- 카탈로그에 없던 25개를 넣었다 (`python3 tools/catalog/add_handoff_products.py <압축 푼 폴더>`).
  - 치수·색 이름: 묶음의 모델별 기록(metadata)에 적힌 LGE.COM 스펙 표 값. 스펙 표에 색 이름이 없는 인덕션은 묶음의 색 이름을 그대로 썼다.
  - 이름·판매 상태·가격: 2026-11-25에 LGE.COM 제품 페이지 56개를 다시 열어 확인했다 (`tools/catalog/lgecom_handoff.json`). 원래 있던 31개도 이 값으로 고쳤다 (가격이 바뀐 것 9개, 일시품절로 바뀐 것 1개).
  - 종류·설치 방식·옵션은 색만 다른 같은 제품군 모델이 카탈로그에 있으면 그 값과 같게 넣고, 25개 모두 제품 페이지 스펙 표(용량·도어·재질·크기)와 대조했다. 스펙 표와 다르던 B332W34 재질과, 같은 제품군이 없던 B124W14는 스펙 표 값으로 넣었다. BEI3GQK, M-X0140ABSB는 종류와 설치 방식만 있고 나머지는 null이다.
  - 색 동그라미 색(`hex_approx`)은 묶음의 재질 값(사진을 보고 맞춘 값)이다.
- 56개 가운데 지금 고를 수 있는 것은 46개(판매중 42, 일시품절 4)다. 나머지 10개는 LGE.COM에서 팔지 않아 목록에 안 나온다: 단종 3(MLJ39CW, MWJ25P, DUE6GL), 비매품 5(BEI3ABWLE, BEI3ABBLE, M-X0140ABSB, MW22EA, DUE6BGH), 출시 전 2(BEI3GQK, DUE6BGHE). 판매 상태에 `DISCONTINUED`(단종)가 새로 생겼다.
- 목록의 한 줄은 묶음의 제품군 하나다 (`lineup.json`의 `family_id`). 치수가 같아도 모양이 다른 전자레인지·식기세척기가 섞이지 않는다. 색이 같고 구성만 다른 모델(상단 글라이드 레일 있음/없음)은 상세 창의 모델 고르기에 그 말이 같이 나온다.
- 직접 만든 모델 294개와 사진 1,119장은 `archive/own-models-2026-11-24/`로 옮겨 두었다. 카탈로그에서는 아무것도 지우지 않았다. 되돌리는 방법은 그 폴더 README.
- 전에 저장한 집에 놓여 있던 다른 제품은 그대로 열리지만 모델이 없어 치수 상자로 보인다.
- 천장 매입형 공기청정기(M-X0140ABSB)는 천장에 닿는 면이 원점이다. 지금 화면에는 천장에 다는 기능이 없고 비매품이라 목록에도 나오지 않는다.

## 전달받은 3D 모델 묶음 2차 (LG-WEB-DEVELOPER-01, 485 SKU, 2026-11-25)

지난 묶음(LG-HANDOFF-01, 56개)을 포함해서 다시 받은 묶음이다. 위 "전달받은 3D 모델 묶음" 절의 숫자(56개, 46개)는 그때 기록이고, 지금 화면은 이 절대로다.

- 묶음은 LG 공식 3D가 아니다. 안내서(START-HERE, DEVELOPER, CHECKS)에 "공칭 치수와 닫힌 모습의 배치용 독립 제작 모델", "실제 색상은 사진 추정", "LG 공식 3D 에셋으로 표기하지 마세요"라고 적혀 있다. 묶음은 1.5 GB라 저장소에 넣지 않았다.
- 판매 상태: 2026-11-25에 485개 모델의 LGE.COM 제품 페이지를 모두 다시 열었다 (`node tools/catalog/fetch_lgecom_pages.mjs`, 결과는 `tools/catalog/lgecom_handoff.json`). 판매중 375, 일시품절 47, 비매품 40, 단종 20, 출시 전 3.
- 화면에는 지금 파는 것(판매중·일시품절)만 내놓는다: 412개 모델, 207개 제품군 (`data/catalog/lineup.json`). 팔지 않는 모델은 3D 모델도 옮기지 않았다. 지난 묶음에서 내놓지 않던 10개(단종·비매품·출시 전)도 그대로 빠져 있다.
- 묶음에 같은 모델이 두 번 든 세탁기 16개(T19MX7.AKOR와 T19MX7.AKOR-R1처럼 판매 페이지가 둘)는 카탈로그 줄과 주소가 같은 쪽만 썼다.
- 묶음 모델과 카탈로그 제품은 모델명으로, 없으면 제품 페이지 주소로 맞췄다. TV 13개는 묶음 이름(OLED77B6SS)과 카탈로그 이름(OLED77B6SNA)이 달라 주소로 맞췄다.
- 카탈로그에 없던 65개를 넣었다 (`python3 tools/catalog/add_handoff_products.py <압축 푼 폴더>`).
  - 이름·가격·판매 상태·색·도어 수·재질·용량: 2026-11-25 제품 페이지와 스펙 표 값.
  - 치수: 묶음에 적힌 공식 치수. 제품 페이지 크기 칸에 같은 수가 적혀 있는지 스크립트가 확인하고, 다르면 멈춘다.
  - 종류·설치 방식: 같은 제품군에서 모델명이 가장 비슷한 카탈로그 모델과 같게 넣었다 (`spec_notes`에 어느 모델인지 적힘). 같은 계열이 없던 HEI1V9E(포터블 인덕션, 프리스탠딩)와 AS405BWRP·AS405BWRR(스탠드 공기청정기)는 제품 페이지 이름과 분류만 보고 넣었고 AS405의 종류(kind)는 비워 두었다.
  - 설치 여유·타공 치수는 같은 계열 모델 값을 그대로 가져왔고, 없으면 null이다.
  - 색 동그라미 색(`hex_approx`)은 묶음의 재질 값(사진을 보고 맞춘 값)이다.
  - 에너지 등급은 여기서 넣지 않았다. 스펙 표의 등급 글자는 `lgecom_handoff.json`의 specs에 들어 있다.
- 원래 있던 제품 가운데 판매 상태가 바뀐 것 8개: Z386MEE221(확인 안 됨→판매중), DQ185MWGA(→단종), FX25WSQR·75QNED65BNA·MLJ28ERN(→일시품절), D463MRR33·AS076MWHC·F24WDLPR(→판매중). 가격도 이날 값으로 고쳤다.
- 모델 옮기기: `node tools/catalog/import_lg_handoff.mjs <압축 푼 폴더> --deps <패키지 폴더>`.
  - 색만 다른 모델은 파일 하나를 같이 쓴다 (206개 파일, 75 MB). 파일 안에 색이 이름(묶음 SKU)으로 들어 있고(KHR_materials_variants), 화면이 `index.json`의 `variant`를 보고 입힌다.
  - 삼각형이 4만 5천 개를 넘으면 줄이고, 그림은 1024px webp, 꼭짓점은 meshopt로 눌러 담는다. 화면은 `apps/web/vendor/meshopt`의 디코더(MIT)로 푼다. 위치 값은 건드리지 않아 치수가 그대로다.
  - 제품 사진은 묶음의 검수 사진(`<SKU>-quarter.png`)을 360px로 줄인 것이다.
  - 스펙 표와 크기가 다른 모델 10개는 줄이지 않고 `handoff.json`의 `size_note`에 적었다: 월핏 공기청정기 AS185LGAA·AS186LSAA(받침까지 624, 스펙 표 높이 540), 컨버터블 X321·Y321·Z321 8개(손잡이까지 707, 스펙 표 깊이 670). 판정은 카탈로그(스펙 표) 치수로 한다.
  - 빌트인 정수기 6개(WU523, WU823, WU923)는 하부장 본체와 상판 출수구가 따로 든 모델이다. 출수구는 조리대 높이 850 mm(국내 표준 주방 높이로 가정) 위, 본체 가운데에서 100 mm 뒤에 같이 놓인다 (`companions.json`). 안내서는 출수구를 따로 옮길 수 있어야 한다고 하는데 지금 화면은 본체와 같이 움직인다.
- 벽걸이·월핏·빌트인 붙이기는 카탈로그 값으로 정해져서 새 모델에도 그대로 걸린다 (`recommender/mount.py`). 묶음의 TV 16개 가운데 벽걸이형은 OLED65C5ENA 하나고 나머지는 스탠드형이다. 에어컨과 후드는 묶음에 없다.
- 묶음에 든 설치 계약과 판정 엔진(integration/)은 연결하지 않았다. 판정은 `docs/specs/fit-rules.md` 규칙 그대로다.
- Blender로 굽는 장면(`build_scene.py`)은 `<모델명>.glb`를 찾기 때문에 이 모델들을 못 읽고 치수 상자로 그린다. 웹 화면과는 상관없다.

## 2026-11-25 추가: 에너지 소비효율등급

- `energy_grade`: LGE.COM 제품 페이지 스펙 표의 "에너지 소비효율등급" 값(1~5). 지금 내놓는 묶음 56개 모델의 제품 페이지를 2026-11-25에 열어 확인했고, 적힌 글자 그대로를 `tools/catalog/lgecom_energy.json`에 두었다. 확인한 날은 `energy_checked_at`.
- 등급이 숫자로 적힌 모델은 29개다 (냉장고 12, 식기세척기 6, 인덕션 10, 시스템 공기청정기 1). 와인셀러 5개는 "해당없음", 예전 식기세척기 3개(DUE6BG·DUE6GL·DUE6BGH)는 "등급 외 제품"이라 null이다. 전자레인지·광파오븐과 BEI3GQK는 표에 등급 항목이 없고 "최저소비효율기준 만족"만 있어서 null이다.
- 나머지 제품은 아직 확인하지 않아 null이다. 화면에는 등급이 있는 제품에만 보인다.
- 다시 받으면 `python3 tools/catalog/add_energy.py . tools/catalog/lgecom_energy.json <날짜>`.

## 2026-11-25 추가: 재질

- 상세 창의 "재질" 줄과 3D·실사의 문짝 빛남은 LGE.COM 스펙 표의 "도어스타일/재질" 값을 쓴다 (`options.door_material`, 없으면 `cmf_options[0].material`). 2026-11-25에 제품 페이지 1,175개를 다시 훑어 보니 이 항목은 냉장고·김치냉장고·냉동고·와인셀러에만 있었다. 같은 날 들어온 묶음 65개까지 더해 지금 재질이 적힌 건 270개다. 다른 종류는 재질이 적혀 있지 않아 줄을 띄우지 않고 모델도 그대로 둔다.
- 빛남 규칙은 `apps/web/js/surface.js`와 `services/core/core/surface.py` 두 곳에 같은 값으로 있다. 스테인리스·스톤, 메탈(퓨어·실버·그라파이트처럼 금속 결이 보이는 색 / 흰색·베이지처럼 칠한 강판), 글라스·미러, 미스트 글라스로 나눈다. 메탈을 색 이름으로 둘로 나눈 건 우리가 정한 표현 규칙이고 LGE.COM에 적힌 값은 아니다.

## 2026-11-26 추가: 실사용 제품 사진

- `data/catalog/photo_refs.json`은 지금 내놓는 412개 모델의 LGE.COM 제품 페이지 대표 사진(og:image) 주소다. 2026-11-26에 페이지를 하나씩 열어 읽었다. 대부분 `gallery/medium01.jpg`(정면 누끼)이고, 스타일러·일부 와인셀러처럼 대표 사진이 다른 컷인 것도 그대로 뒀다.
- 실사로 보기를 누르면 화면에 크게 보이는 제품부터 최대 6장을 이미지 AI에 참고 그림으로 같이 보낸다. 사진 파일은 저장소에 넣지 않고 서버가 처음 쓸 때 받아 `photo_refs/<SKU>.jpg`로 둔다.
- AI가 제품 안쪽 줄(문 나눔·패널 자리)을 3D와 같은 자리에 그렸으면 AI가 그린 제품을 쓰고 색만 카탈로그 색으로 되돌린다. 모양을 바꿨으면 3D 제품을 그대로 얹는다 (`core/photoreal.py` `blend_products`).

## 2026-11-27 추가: 맞춤장 설치 기준 (data/catalog/install_rules.json)
맞춤장 판정은 모델별로 연결한 공식 가이드 값만 쓴다. 같은 카테고리 다른 모델로 넓히지 않는다.

| 기준 | 모델 | 출처 | 확인 |
|---|---|---|---|
| 핏 앤 맥스 냉장고 G646 | G646GBB031 · G646MEE021 · G646SVV031 | [냉장고 설치 가이드](https://www.lge.co.kr/story/setup-guide/refrigerator-installation-guide) — 카탈로그 install_mm에 넣어 둔 값(옆 4 mm, 위 9 mm, 깊이 700 이상 · 720 권장) | 2026-11-19 |
| 핏 앤 맥스 김치냉장고 Z386 | Z386GBB281 · Z386MEE221 · Z386SLL281 | 위와 같음 | 2026-11-19 |
| 빌트인 식기세척기 DU (일반 걸레받이용) | DU로 시작하는 빌트인 전용 20개 | [식기세척기 설치 가이드](https://www.lge.co.kr/story/user-guide/dishwashers-install-guide) — 폭 598 미만 불가 · 598~600 주의 · 600~605 가능 · 605 초과 불가, 높이 815~820 가능 · 820~880 다리 조절(상판 없이), 깊이 600 이상 · 567~600 주의(호스 눌림) · 532~567 앞 돌출(사전 동의), 좌우 나사 고정면 필요, 걸레받이 120 초과는 DU · 120 이하는 DE, 다리 최대 60 mm | 2026-11-27 |

문을 여는 데 필요한 공간·열 배출·키트 조건은 가이드에 모델별 숫자가 없어 넣지 않았다(판정에서 "공식 자료 없음").

## 2026-11-27 추가: 벽면 맞춤가구 시작값 (data/catalog/cabinet_presets.json)
LG 제품 카탈로그가 아니라 장 시작 치수다. 제품 정보처럼 보이지 않게 프리셋마다 `source`를 단다.

| source | 쓰는 프리셋 | 근거 |
|---|---|---|
| `ikea_metod` | 여닫이 하부장, 2·3단 서랍장, 싱크 하부장 600·800, 여닫이 상부장, 선반형 팬트리 | [IKEA METOD 주방 브로슈어](https://www.ikea.com/kr/ko/files/pdf/13/c8/13c80b37/2026-kitchen-brochure.pdf)의 몸체 치수(하부 60×60×80, 상부 60×37×60, 키큰 60×60×200/220). 지예 요청서에 적힌 값이고 이 작업에서는 페이지를 다시 열지 못했다 (`checked_at` 비움) |
| `ikea_besta` | TV 하부장 1200·1800 | [IKEA BESTÅ TV장](https://www.ikea.com/kr/ko/p/besta-tv-bench-white-90294526/) 120/180×40×38. 위와 같이 요청서 값 |
| `ikea_pax` | 붙박이장(행거·2단 행거·선반), 드레스룸(문 없는 행거·선반), 신발장 | [IKEA PAX 시스템 목록](https://www.ikea.com/kr/ko/cat/pax-system-19086/)과 위 PAX 옷장프레임 제품 페이지 치수(폭 50·75·100, 깊이 58, 신발장 깊이 35, 높이 201·236 cm). 2026-12-09 방 세트 추가, 같은 날 제품 페이지와 다시 대조함 (236 cm는 영국 판매품, 한국 판매는 201 cm만). 가이드 PDF는 이 작업에서 다시 열지 못해 `checked_at` 비움 |
| `ikea_metod` (세탁실 수납장) | 세탁실 키큰 수납장 40·60 폭 | 위 METOD 키큰장 60×60×200/220 |
| `housetwin` | 나머지 (아일랜드·TV월·코너장·사이드보드·창가 벤치·거실 상부장·양념·분리수거·유리장·홈카페장·가전 매입부) | HouseTwin 시안용 시작값. 제작·시공 규격이 아니다. 가전 매입부는 모델별 LG 공식 기준(install_rules.json)이 있을 때만 그 치수를 제안한다 |

마감색 베이지 무광(#E3D5BF)·그레이 무광(#B9BBBD)은 미리보기 색이다 (data/finishes/cabinet_finishes.json, LG 가전 색과 섞지 않음).

## 2026-11-30 추가: 가전 기준 맞춤장 규칙 (install_rules.json schema 2)
놓은 가전을 감싸는 장의 기준 (docs/specs/appliance-bay.md). 이 두 모델에만 연결했고 같은 계열 다른 모델로 넓히지 않았다.

| 모델 | 출처 | 확인 | 메모 |
|---|---|---|---|
| G646GBB341 | [제품 페이지](https://www.lge.co.kr/product/refrigerators/g646gbb341) 스펙 표 914 × 1,860 × 709 · [냉장고 설치 가이드](https://www.lge.co.kr/story/setup-guide/refrigerator-installation-guide) '상냉장/하냉동 600L (26년형・G646)' 단독 도면·본문 · 핸드오프 3D 모델(손잡이 홈) | 2026-11-30 | 도면은 도어부 911 + 4 + 4 = 919, 본문은 "본체 측면과 가구장 사이 4 mm". 둘이 다르면 둘 다 두고 919~925를 "기준면 확인 필요"로 판정. 제품 페이지 4 mm는 도어 기준이라 안쪽을 외형 + 8로 잡지 않음. 깊이 700은 후면 운반핸들을 뗀 조건 |
| DUE6BGL1E | [제품 페이지](https://www.lge.co.kr/product/dishwashers/due6bgl1e) 598 × 815 × 567, 걸레받이 150 · [식기세척기 설치 가이드](https://www.lge.co.kr/story/user-guide/dishwashers-install-guide) 폭·높이·깊이 표, 다리 60, 문 내림 590, 좌우 고정, 걸레받이 깊이 그림 | 2026-11-30 | 표 끝값(600·820·567·600)이 두 칸에 겹쳐 "경계값"으로 둠. 걸레받이 깊이 그림은 눈으로 읽은 값. 예전 DU 공통 규칙(dw-builtin-du)에서 이 모델을 빼고 이 규칙에 연결 |

## 2026-11-30 추가: G646GBB341 문 열리는 모델

- 웹 핸드오프 `G646GBB341-web-handoff.zip`(2026-11-30)의 `web/G646GBB341-interactive.glb`로 바꿨다. 예전 `G646-KnockOn-b36` 파일은 이 모델만 쓰던 것이라 뺐다.
- 줄이기: 애니메이션 클립을 빼고(문은 컨트롤러로 움직인다) 같은 메시를 합친 뒤 meshopt로 눌러 담았다. 8.4 MB → 2.8 MB. 위치 값을 양자화하지 않아 노드 이름·부모·경첩 축이 그대로고, 닫힌 외형은 914 × 1,860 × 709 그대로다.
- 문 컨트롤러는 핸드오프의 `integration/g646-controller.mjs`를 그대로 `apps/web/js/rigs/g646.js`에 두었다. 경첩·서랍 정보는 `metadata/parts-motion.json`에서 부품 목록(parts)만 빼고 `models/products/rigs/G646GBB341.json`에 두었다.
- 문 각도: 위 냉장실 문 0~110°는 제품 공식 규격, 아래 냉동실 문 110°는 임시 상한이다(공식 최대각 확인 안 됨). 서랍 인출 길이는 추정값이다.
- 핸드오프 경첩은 문 뒤 바깥 모서리 한 축이라, 그대로 열면 맞춤장 옆판을 최대 약 60 mm 파고들고 110°에서 몸통 옆으로 약 215 mm 나간다(공식 도면은 135 mm). 화면에서는 실제 제로 클리어런스 경첩처럼 문 앞 바깥 모서리를 축으로 돌렸다(`viewer.js` pinDoors, 2026-12-03 새 전달본으로 바꾸며 뺐다). 이렇게 하면 옆판 겹침이 없고 110°에서 옆으로 약 153 mm 나간다. 공식 궤적이 아니라 화면용이고, 설치 판정은 공식 도면 값(측면 135 mm)으로 한다.

## 2026-12-01 추가: 인덕션 BEI3AN-E 설치 규칙과 모델 (HouseTwin-LG-Induction-web-v01)
- 대상: BEI3ANHLE · BEI3ANBLE · BEI3ANPLE. 전달본의 `metadata/installation/<SKU>.json`과 `references/sources.json`을 `data/catalog/install/cooktop/`에 그대로 두었다. 값을 고치거나 채우지 않았다.
- 출처 (전달본 기록, 2026-11-30 확인): 제품 상세 사양표(LGE.COM 제품 페이지), 제품 사용설명서 MFL71922909(#topic_9 설치하기, #topic_34 규격, #topic_8·#topic_11 후드 간격), 전기레인지 설치 가이드. 설치 가이드는 모델 표기가 BEI3W***라 규칙으로 쓰지 않고 대조용으로만 남아 있다.
- 공식 자료에 없는 값은 `null`과 이유로 남아 있다: 타공 허용 범위, 모서리 반경, 차단기 용량, 콘센트 위치, 하부장 통풍구, 고정 부품. 판정은 이 항목을 '확인 필요'로 둔다.
- 모델: `apps/web/models/products/BEI3AN-E.glb` 하나를 세 SKU가 같이 쓴다 (색은 `KHR_materials_variants`, 이름 = 전체 SKU). 전에 쓰던 `BEI3AN-10bcf3.glb`를 바꿨고 `index.json`은 세 항목의 `file`만 고쳤다. 다른 모델처럼 meshopt로 눌러 담았다 (108 KB → 80 KB, 위치 값·재질·색 묶음 그대로).
- 후드(IKEA RYTMISK 60)의 설치 설명서 값은 아직 확인하지 않았다. 후드 쪽 높이·배기 조건은 '확인 필요'로 나온다.

## 2026-12-03 교체: 냉장고 27개 (LG-fridges-all-handoff-20261202)와 인덕션 10개 모델 (HouseTwin-LG-Induction v01)
- 전달받은 두 묶음의 모델로 기존 모델을 바꿨다. 우리가 만든 모델로 대신하지 않았다. 다시 하는 법: `node tools/catalog/import_fridge_induction_handoff.mjs <냉장고 폴더> <인덕션 폴더> --deps <node_modules 폴더>` → `python tools/catalog/add_fridge_induction_handoff.py`
- 냉장고: 모델마다 `web/<모델>-interactive.glb`(문 열리는 모델)를 클립만 빼고 meshopt로 눌러 담았다(27개 합계 약 160 MB → 55 MB). 위치 값을 양자화하지 않아 노드 이름·부모·경첩 축·닫힌 치수가 그대로다. 닫힌 외형은 27개 모두 카탈로그 치수와 같다.
- 문 컨트롤러는 모델마다 전달본 `integration/*-controller.mjs`를 고치지 않고 `apps/web/js/rigs/`에 두었다(내용이 같은 것은 한 파일, 16개 모델이 `selected.js`를 같이 쓴다). 화면이 부르는 모양은 `rigs/handoff.js`에서만 맞춘다. 경첩·서랍 정보는 `metadata/parts-motion.json` 그대로 `models/products/rigs/<모델>.json`. 문 하나짜리(A202·B053·B103)는 화면이 읽는 `hinges.door_main`만 덧붙였다.
- 문 각도: 전달본 값 그대로다. 공식 값(냉장실 110°·135° 등)과 임시 상한(공식 최대각이 없는 문, 서랍 이동량)이 섞여 있고 근거는 각 모델 `parts-motion.json`·README에 있다. 화면 재현용이라 설치 판정에 쓰지 않는다.
- 전에 G646GBB341에 쓰던 화면용 경첩 보정(pinDoors, 문 앞 모서리 축)은 뺐다. 새 전달본 컨트롤러가 문을 안쪽으로 비켜 여는 궤적(`g646-kinematics.mjs`, `visualization_motion`)을 직접 움직인다.
- 노크온은 컨트롤러에 있는 모델(G646GBB341, M876GBB582)만 버튼이 보인다.
- 전달본 상태: P606GBB092·A202S·A202W·B053S14·B053W14·B103S14는 전달 쪽 실제 브라우저 검수가 끝나지 않은 채로 왔다(`MODEL-STATUS.json`). T876MEE1H1은 검수 사진이 없어 썸네일을 닫힌 모델에서 찍어 넣었다. 나머지 썸네일은 전달본 `qa/closed-threequarter.png`.
- 판매 상태·가격: 27개 제품 페이지를 2026-12-03에 다시 열었다(`tools/catalog/lgecom_fridges_20261203.json`). 모두 판매 중이다. 목록에 없던 16개는 그날 판매 상태·가격으로 고쳐 목록에 올렸고, 이미 목록에 있던 11개의 가격은 할인 시트 맞춤 기준이라 그대로 두었다.
- 카탈로그에 없던 3개(P606GBB092, A202W, T876MQQ1H1)는 제품 페이지 값(이름·가격·치수·용량·색·도어·에너지 등급)만 넣었다. 종류·설치 방식은 같은 계열(D646GBB041, A202S, T876MEE1H1)을 따랐고 설치 공간·이격은 이 모델 자료에서 확인하지 못해 `null`이다.
- 인덕션: 안내서(HANDOFF-v01.md) 표대로 모델 10개를 17개 SKU + BEI3AN-E 3개가 같이 쓴다. 색은 `KHR_materials_variants`(이름 = 전체 SKU 코드). meshopt로만 눌러 담았다. 설치 규칙 JSON은 이번에 바꾸지 않았다(BEI3AN-E 3개만 들어 있다).
- 지운 옛 파일: 안내서 4번 표에서 "지워도 됨"이고 다른 SKU가 쓰지 않는 것만. `BEF3AN-b23-c113df.glb`(BEF3ANBLE·ANPLE·ANSLE), `BEI3A-framed-b19-5720fd.glb`(BEI3ASB4E), `G646-team-r1`·`D646-b35`·`G646-b36`·`B103-batch13`(묶음에 없는 다른 색)은 남겼다.
- 전달본 재질 이름이 화면이 덧칠하는 이름(`glass`)과 겹치는 M876GBB582·P606GBB092는 재질 이름만 `handoff_glass`로 바꿨다. 값은 그대로다.

## 2026-12-03 교체: 식기세척기 21개 (LG-dishwashers-21-web-20261203)
- 전달받은 묶음의 문·래크가 움직이는 모델(`web/<모델>-interactive.glb`)로 21개 모두 바꿨다. 다시 하는 법: `node tools/catalog/import_dishwasher_handoff.mjs <압축 푼 폴더> --deps <node_modules 폴더>` → `python tools/catalog/add_dishwasher_handoff.py`
- 클립만 빼고 meshopt로 눌러 담았다(21개 합계 약 51 MB → 22 MB). 노드(`DoorHinge`, `Rack_lower`, `Rack_upper`, `Rack_cutlery`)와 위치 값은 그대로이고, 닫힌 외형은 21개 모두 598×815×567mm로 카탈로그 치수와 같다.
- 문 내리기·래크 빼기는 전달본 `dishwasher-controls.js`의 규칙(문은 아래 경첩에서 앞으로, 래크는 문이 85° 이상일 때만 나옴)을 `apps/web/js/rigs/dishwasher.js`로 옮겼다. 전달본 파일은 다른 저장소 구조(`core.js`)를 불러서 그대로 쓰지 못한다. 문 90°·래크 이동량은 `integration/dishwashers/index-delta.json`의 `dishwasher_motion` 값을 `models/products/rigs/<모델>.json`에 담았다. 전달본이 "시각화 추정"이라 밝힌 값이라 설치 판정에 쓰지 않는다.
- 전달본의 설치 판정(`installation.py`)·현장 입력·통합 설치 결과 화면(patches)은 넣지 않았다(지예 결정). 설치 판정은 우리 `fit-rules` 그대로다.
- 카탈로그는 바꾸지 않았다. 21개 모두 이미 카탈로그와 목록에 있고 판매 중이다. 목록(lineup.json)의 묶음 정보만 바꿨고, 제품군은 전달본 형상 그룹(DW-01~14)대로 묶어 색만 다른 모델(DUE6BGE·DUE6GLE 등)이 한 제품군이다.
- 전달본 재질 이름 `finish`는 화면이 고른 색으로 덧칠하는 이름이라 `handoff_finish`로 바꿨다. 전달본 색 그대로 보인다.
- 지운 옛 파일: 이 21개만 쓰던 13개. 목록의 다른 식기세척기(DUE6BG·DFE5BGE·DFE6BGE·DFE6BGHE·DUE2BGE)가 쓰는 옛 모델은 남겼다.

## 2026-12-03 교체: 김치냉장고 20개 (LG-fridges-and-kimchi-47-handoff-20261203)
- 같은 묶음의 냉장고 27개는 지난 전달본 그대로 두고 김치냉장고 20개만 바꿨다. 다시 하는 법: `node tools/catalog/import_kimchi_handoff.mjs <압축 푼 폴더> --deps <node_modules 폴더>` → `python tools/catalog/add_kimchi_handoff.py`
- 모델마다 `web/<모델>-interactive.glb`를 노드·클립 그대로 meshopt로 눌러 담았다(20개 합계 약 85 MB → 33 MB). 김치냉장고 컨트롤러는 GLB 클립(`<노드>_open`)을 감아 움직여서 냉장고·식기세척기와 달리 클립을 남겼다. 닫힌 외형은 20개 모두 카탈로그 치수와 같다.
- 컨트롤러는 전달본 `tools/modeling/kimchi/viewer/kimchi-controller.mjs`를 three 경로만 바꿔 `apps/web/js/rigs/kimchi-controller.js`에 두고, 화면 쪽 모양은 `rigs/kimchi.js`에서 맞췄다. 화면(viewer.js)은 문 열리는 모델의 GLB 클립을 컨트롤러에 넘긴다. 움직이는 부분은 `metadata/parts-motion.json`의 `nodes` 그대로 `models/products/rigs/<모델>.json`.
- 문·뚜껑 최대각은 공식 값이 있는 것만 공식(`official_max_deg`, 예: Z386GBB221 108°)이고, 뚜껑 90°·서랍 이동량은 전달본이 밝힌 시각화 임시값이다. 설치 판정에 쓰지 않는다. 전달본의 설치 조건 검사(`assessInstallation`, `installation-policy.json`)는 넣지 않았다.
- 판매 상태·가격: 목록에 없던 6개(K135LW123, K220S111, K225MB131, Z135MEE123, Z225MEE151, Z490MPSF11)는 2026-12-03 제품 페이지에서 판매 중이라 그날 값으로 고쳐 목록에 올렸다(`tools/catalog/lgecom_kimchi_20261203.json`). 이미 목록에 있던 14개 가격은 그대로다. 목록 434개.
- 썸네일은 전달본 `qa/closed-threequarter.png`. 지운 옛 파일은 이 20개만 쓰던 `Z386-b35-52ce76.glb` 하나다. 다른 색(Z386MEE221·Z495GBB212 등)이 쓰는 옛 모델은 남겼다.

## 2026-12-03 교체: 광파오븐 14개 (LG-ovens-20-web-20261203-r2)
- 묶음 20개 가운데 LGE.COM에서 판매 중인 14개만 옮겼다. 빌트인 6개(MZO38EBT·MZL94HBT 비매품, MZ941CLCAT·MZ385EBTA·MZ385EBT1 B2B, MZ3217BGS SKS 전용)는 팔지 않아 카탈로그에 넣지 않았다(전달본 `contract.json`의 판매 상태와 같다). 다시 하는 법: `node tools/catalog/import_oven_handoff.mjs <압축 푼 폴더> --deps <node_modules 폴더>` → `python tools/catalog/add_oven_handoff.py`
- 모델마다 `web/<모델>.glb`를 클립만 빼고 meshopt로 눌러 담았다(14개 합계 약 72 MB → 27 MB). 닫힌 외형은 카탈로그 치수와 같다.
- 문 내리기·트레이 빼기는 전달본 `oven-controls.js`의 `applyOvenPose` 규칙(문은 아래 경첩에서 앞으로 90°, 85° 이상이면 트레이가 0.2 m 앞으로)을 `apps/web/js/rigs/oven.js`로 옮겼다. 전달본 파일은 다른 저장소 구조(`core.js`)를 불러서 그대로 쓰지 못한다. 사진 기반 미리보기 값이라 설치 판정에 쓰지 않는다. 전달본의 설치 판정·현장 입력 화면은 넣지 않았다.
- 카탈로그에 없던 MLJ32PWSO는 2026-12-03 제품 페이지 값(이름·가격·치수·용량·도어 색·도어 형태)만 넣었다(`tools/catalog/lgecom_ovens_20261203.json`). 종류·설치 방식은 MLJ32EWSO를 따랐고 설치 공간·이격은 `null`이다. 목록 435개.
- 재질 이름 `finish`·`glass`는 화면이 덧칠하는 이름이라 `handoff_finish`·`handoff_glass`로 바꿨다. 썸네일은 전달본 `qa/oblique.png`. 이 14개만 쓰던 옛 GLB 5개를 지웠다.

## 2026-12-03 교체: 세탁기·건조기 4개 (HouseTwin-LG-laundry R2 외관 + R3 변경분)
- R2 웹 ZIP(`HouseTwin-LG-laundry-web-appearance-r2-20261203`)을 풀고 같은 폴더에 R3 변경분(`HouseTwin-LG-laundry-commerce-web-delta-r3-20261203`)을 덮어 푼 묶음으로 바꿨다. 다시 하는 법: `node tools/catalog/import_laundry_handoff.mjs <압축 푼 폴더> --deps <node_modules 폴더>` → `python tools/catalog/add_laundry_handoff.py`
- 대상: FX25GAR.AKOR2 · FX25EAR.AKOR2 (형상 LW-FX25, 색만 다름) · RD20ENER.AKOR (LD-RD20ENER-824) · FG24EN.AKOR2 (LW-FG24EN). 문 열리는 모델(`web/<모델>-interactive.glb`)을 클립(DoorOpen)만 빼고 meshopt로 눌러 담았다(4개 합계 약 9.2 MB → 4.2 MB). 노드(`DoorHinge`)와 위치 값은 그대로이고, 닫힌 외형은 카탈로그 치수(700×990×830, RD20ENER 700×990×824)와 같다.
- 문: 전달본 `laundry-controls.js`의 규칙(왼쪽 경첩 `DoorHinge`가 Y축으로 -각도만큼 돈다)을 `apps/web/js/rigs/laundry.js`로 옮겼다. 각도는 `integration/laundry/index-delta.json`의 `laundry_motion.angle_deg`(FX25 115°, RD20ENER 120°, FG24EN 140°)를 `models/products/rigs/<모델>.json`에 담았다. 전달본이 "공식 열린 사진에 맞춘 시각화 추정, 최대각 아님"이라 밝힌 값이라 설치 판정에 쓰지 않는다. 문 열림 깊이(1,410/1,380)는 원래 카탈로그 값(`door_swing_mm`) 그대로다.
- FG24EN은 카탈로그에만 있고 3D 모델이 없어 목록에 없었다. 이번에 목록에 올렸다. 2026-12-03에 LGE.COM 제품 페이지(`fg24en-akor2`)를 직접 다시 열어 판매중(ACTIVE, AKOR2)·표시 판매가 1,900,000원·크기 700x990x830·도어 열림 시 700x990x1,410을 확인했다. 전달본이 같은 날 받아 둔 페이지와도 같고 카탈로그 값과도 같아 확인 날짜만 2026-12-03으로 바꿨다. 전달본은 FG24EN 외관 점수를 아직 승인하지 않았다(R3 안내: 구매 시연용 파생 형상).
- FX25GAR·FX25EAR·RD20ENER의 카탈로그 값은 그대로 두었다(가격은 할인 시트 맞춤 기준). 같은 날 페이지 표시 판매가는 FX25GAR·FX25EAR 2,100,000원(같음), RD20ENER 1,590,000원(카탈로그 1,550,000원)이다.
- RG20GN.AKOR는 LGE.COM이 "제품정보만 제공"이라 단품으로 살 수 없어 넣지 않았다(전달본도 단품 목록에서 뺐다).
- 전달본의 세트 구매(KG24E-20G·KX25GA20ENR)·직렬 키트(WMKITG·WMKITE)·설치 판정(`installation.py`)·현장 입력 화면(patches, `commerce.json`)은 넣지 않았다(지예 결정). 설치 판정은 우리 `fit-rules` 그대로다.
- 전달본 재질 이름 `finish`는 화면이 고른 색으로 덧칠하는 이름이라 `handoff_finish`로 바꿨다. 전달본 색 그대로 보인다. 썸네일은 검수 사진 `qa/closed-threequarter.png`(FG24EN은 `qa/closed-front.png`)로 바꿨다.
- 옛 모델 `FX25-b27-43ecbf.glb`(FX25ENR·FX25GNR·FX25WSQR)와 `RD20-b26-fc524b.glb`(RD20GNGR·RD20WNR)는 다른 색이 계속 써서 남겼다.

## 할인 (`data/catalog/discounts.json`)

재곤이 n8n으로 LGE.COM(기획전·제품 페이지)에서 모아 검증한 할인 시트를 받아 둔 것. 시트를 손으로 옮기지 않고 스크립트로 받는다.

```bash
uv run python scripts/import_benefits.py   # .env의 BENEFITS_SHEET_ID 시트를 받아 discounts.json을 다시 쓴다
```

- 받는 탭: `요약_현황`(기준 시각·수집 상태), `혜택_마스터`(카드 결제일 할인 7%의 대상 카드·월 한도, 안내할 조건부 혜택), `상품_카탈로그`(모델별 판매가·쿠폰·카드 할인액·LG 표시 최대혜택가), `모델_결제혜택`(제품 페이지의 결제 수단별 할인율·한도·최소 결제), `번들_짝제품`(단짝 가전 번들가). 수집 상태가 `ok`가 아니면 저장하지 않는다. 탭을 연달아 받으면 구글이 막아서(429) 탭마다 3초 쉰다.
- 우리 카탈로그에 있고 판매 중(`ACTIVE`)인 모델만 담는다.
- **쿠폰**은 확정 할인으로 제품 가격·오른쪽 합계·추천 조합 카드·하우니 케이스 금액에 넣는다 (`discounts`, 종료일 `상시` = 원문에 기간 없음).
- **단짝 번들가**는 짝이 되는 두 제품을 같이 놓았고, 번들가 합이 쿠폰가 합보다 쌀 때만 합계에 넣는다(쿠폰 대신 적용). 시트 판매가(번들가+번들 할인)가 지금 판매가와 다르면 쓰지 않는다. 같은 짝을 두 제품 페이지가 다르게 보여 주면 할인이 작은 쪽을 담는다 (`bundles`). 두 쌍 이상이면 아끼는 금액이 큰 짝부터 고른다.
- **결제 수단별 할인**(카드 결제일 할인 7%·카카오페이·토스페이, LGE.COM 신한카드 제휴 10%)은 결제 수단·최소 결제(50만원)·한도가 있어 확정가에 넣지 않고 '○○로 결제 시 최대 ○○원 더'로 따로 보인다. 기본은 할인이 가장 큰 수단을 자동으로 고르고, 구매 및 설치 신청 창에서 수단을 바꾸거나 제휴카드 특가를 켤 수 있다(제휴카드는 기본 꺼짐). 금액은 결제 금액(쿠폰·번들 적용 뒤) × 할인율에서 100원 미만을 버린다. 이 식은 시트 `카드할인액` 418개와 모두 같다 (`payments`). 결제혜택 표가 없는 모델은 `혜택_마스터`의 결제일 할인 7% 대상 카드사로 계산한다 (`card`). 무이자 할부와 금액 없는 특별 캐시백은 계산하지 않는다.
- **조건부 혜택**(다품목 캐시백·멤버십 포인트, 카드사 캐시백, 웨딩·이사 쿠폰 등)은 사람·결제 방식마다 조건이 달라 금액을 정할 수 없다. 합계에 넣지 않고 신청 창에 목록과 출처 링크로만 보인다. 다품목 혜택은 서로 다른 제품군을 2개 이상 놓았을 때 위에, 나머지는 접힌 '확인 필요 혜택'에 둔다. 놓은 제품 종류와 상관없는 혜택, 구독 전용 혜택, 끝난 행사는 뺀다 (`offers`).
- 시트 판매가(`base_price_krw`)가 `products.json` 판매가와 다르면 그 모델 할인은 넣지 않고 '할인 확인 필요'로 보인다(시트가 구독 페이지 값을 잡은 경우 등). 판매가는 시트 값으로 바꾸지 않았다.
- 화면에는 기준 시각과 '최종 혜택은 결제 시점의 LGE.COM·카드사 안내가 우선' 문구를 같이 보인다.
- 시트 → 파일: `services/recommender/recommender/discounts.py` (저장본). 실시간 계산은 `benefits.py`(n8n·구글 시트 LgbClient). 여러 제품 합계·번들·결제 수단 계산과 표시: `apps/web/js/benefit.js`.

## 2026-12-07 추가: 업로드 TV 20종의 공식 PDP 대조

공식 `fetch_lgecom_pages.mjs` 조회 결과의 제품명·LD 판매 코드·본체 모델·판매 상태·가격·에너지와 스펙 표를 대조했다. 첨부 metadata는 매핑 입력이며 설치 승인이나 제품 규격의 근거로 쓰지 않는다.

- 같은 공식 URL에서 `/product/`, 대소문자, query만 정규화해 유일한 기존 제품 9종에 연결했다. stand/wall URL은 서로 다른 설치 형태로 유지한다. 신규 판매 SKU 11종만 추가했다.
- 전 20종에 `options.sales_code`(공식 LD SKU의 dot 앞 원문), `options.model_code`(공식 PDP 본체 모델), `install_form`(stand/wall)을 기록했다. `install_type`은 기존 스키마의 freestanding이다.
- 기존 9종의 스탠드 포함 치수는 현재 공식 값과 모두 일치했다. SKU·치수·기존 판매가와 가격 확인일은 할인 기준 보존을 위해 유지했다. 표의 가격도 이 원칙을 따른다.
- 신규 11종은 현재 공식 판매가·ACTIVE·에너지 등급만 기록했다. 에너지 비대상인 115형과 86형은 등급 null이다. 없는 색상·설치 공간·이격·타공·전원/구조지지·브래킷 포함 깊이는 추정하지 않는다.
- 115QNED90BS의 공식 스탠드 높이는 1524 / 1554mm 두 단계다. 시각 모델에 대응하는 공식 낮은 단계 1524mm를 선택했다. GLB bbox를 제조사 사양으로 대체하지 않았으며 높은 단계나 현장 설치 조건을 승인한 것이 아니다.
- 벽걸이형 치수는 스탠드 제외 본체다. 브래킷 포함 돌출 깊이·벽 구조 지지·고정·전원·방열·정비는 별도 공식 설치 자료와 현장 확인이 필요하다. 첨부 설치 판정/QA 문구를 적합으로 승격하지 않았다.

| 카탈로그 SKU | 공식 판매 코드 | 본체 모델 | 형태·공식 본체 W×H×D mm | 카탈로그 가격(원) | 공식 PDP |
|---|---|---|---|---:|---|
| 115QNED90BS | 115QNED90BS | 115QNED90BK | stand 2565×1524×465 | 29,000,000 | https://www.lge.co.kr/tvs/115qned90bk-stand |
| 115QNED90BW | 115QNED90BW | 115QNED90BK | wall 2565×1469×58.9 | 29,000,000 | https://www.lge.co.kr/tvs/115qned90bk-wall |
| 32LB650BENA | 32LB650BES | 32LB650BENA | stand 719×456×180 | 310,000 (기존 유지) | https://www.lge.co.kr/tvs/32lb650bena-stand |
| 86MRGB83BEA | 86MRGB83BES | 86MRGB83BEA | stand 1929×1174×359 | 4,590,000 (기존 유지) | https://www.lge.co.kr/tvs/86mrgb83bea-stand |
| 86MRGB83BEW | 86MRGB83BEW | 86MRGB83BEA | wall 1929×1108×51.9 | 4,590,000 | https://www.lge.co.kr/tvs/86mrgb83bea-wall |
| 55NU850BENA | 55NU850BES | 55NU850BENA | stand 1228×776×230 | 850,000 (기존 유지) | https://www.lge.co.kr/tvs/55nu850bena-stand |
| 65NU850BENA | 65NU850BES | 65NU850BENA | stand 1447×901×269 | 1,060,000 (기존 유지) | https://www.lge.co.kr/tvs/65nu850bena-stand |
| 65QNED8MBEA | 65QNED8MBES | 65QNED8MBEA | stand 1447×901×269 | 1,740,000 (기존 유지) | https://www.lge.co.kr/tvs/65qned8mbea-stand |
| 65QNED65BBA | 65QNED65BBS | 65QNED65BBA | stand 1447×901×269 | 1,280,000 (기존 유지) | https://www.lge.co.kr/tvs/65qned65bba-stand |
| 65NU850BEW | 65NU850BEW | 65NU850BENA | wall 1447×838×70.8 | 1,120,000 | https://www.lge.co.kr/tvs/65nu850bena-wall |
| 65QNED8MBEW | 65QNED8MBEW | 65QNED8MBEA | wall 1447×838×70.8 | 1,690,000 | https://www.lge.co.kr/tvs/65qned8mbea-wall |
| 85QNED8MBEA | 85QNED8MBES | 85QNED8MBEA | stand 1890×1148×362 | 2,990,000 (기존 유지) | https://www.lge.co.kr/tvs/85qned8mbea-stand |
| 85NU850BEW | 85NU850BEW | 85NU850BENA | wall 1890×1088×72.4 | 1,890,000 | https://www.lge.co.kr/tvs/85nu850bena-wall |
| 85QNED8MBEW | 85QNED8MBEW | 85QNED8MBEA | wall 1890×1088×72.4 | 2,990,000 | https://www.lge.co.kr/tvs/85qned8mbea-wall |
| 75NU850BENA | 75NU850BES | 75NU850BENA | stand 1669×1026×361 | 1,280,000 (기존 유지) | https://www.lge.co.kr/tvs/75nu850bena-stand |
| 75QNED8MBEA | 75QNED8MBES | 75QNED8MBEA | stand 1669×1026×361 | 2,190,000 (기존 유지) | https://www.lge.co.kr/tvs/75qned8mbea-stand |
| 75NU850BEW | 75NU850BEW | 75NU850BENA | wall 1669×963×72.1 | 1,340,000 | https://www.lge.co.kr/tvs/75nu850bena-wall |
| 75QNED8MBEW | 75QNED8MBEW | 75QNED8MBEA | wall 1669×963×72.1 | 2,090,000 | https://www.lge.co.kr/tvs/75qned8mbea-wall |
| 75QNED65BBW | 75QNED65BBW | 75QNED65BBA | wall 1669×963×72.1 | 1,680,000 | https://www.lge.co.kr/tvs/75qned65bba-wall |
| OLED77C6QW | OLED77C6QW | OLED77C6QNA | wall 1711×982×47.1 | 6,190,000 | https://www.lge.co.kr/tvs/oled77c6qna-wall |

재현은 검증한 공식 캐시와 canonical import-plan JSON을 명시적으로 주입한다. 외부 Python/JS·첨부 스크립트는 실행하지 않는다. `--output`이 없으면 보고만 출력한다.

```powershell
python tools/catalog/add_uploaded_tvs.py --catalog data/catalog/products.json --official ../uploaded-tv-official.json --plan ../uploaded-appliance-import-plan.json --checked-at 2026-12-07 --output data/catalog/products.json
```

TDD: `4ebc705`에서 실제 등록 21실패·importer 미구현 10오류를 확인했다. 판매/본체 코드 일대일 대응, 중복 URL 거부, 기존 가격·다른 제품 보존, 반복 실행, 불일치 치수의 보고, 미확인 조건 유지와 CLI 명시 저장을 검증한다.

GREEN: TV 단위 테스트 33 passed. 새 importer 121 statements, 98% line coverage. 실제 공식 캐시를 별도로 직접 대조해 20종의 판매/본체 코드와 신규 제품명·가격·판매 상태를 확인했고, 기존 9종 가격·치수와 무관한 제품 불변 및 카탈로그 재생성 완전 일치를 확인했다.

## 설치가이드 이격 (2026-12-08)
LGE.COM 설치가이드에서 모델(또는 '동일 적용 모델'·'추가 적용 모델'·모델명 앞글자)이 직접 적힌 경우만 옆(한쪽)·위·뒤 여유와 필요 공간을 넣었다. 넣는 스크립트 `tools/catalog/add_setup_guide_clearance.py` (83개). 단위 mm.

| 출처 | 모델 | 옆 | 위 | 뒤 | 필요 공간 (폭·높이·깊이) | 근거 |
|---|---|---|---|---|---|---|
| [냉장고 설치가이드](https://www.lge.co.kr/story/setup-guide/refrigerator-installation-guide) | G646 4종, D646 3종, Q405 2종 | 4 | 9 | null | –·1,869·700 | 26년형 G646·D646·Q405 섹션 본문. 뒤 여유는 따로 없고 '깊이 700 이상(제품+후면 여유)', 720 권장 |
| 〃 | M616GBB0M1 | 4 | 15 | 25 | 919·1,875·700 | 25년형 M626 섹션 '동일 적용 모델 : M616 (25년형)'. 장 안쪽·후면 25는 도면 대체텍스트 |
| 〃 | M876GBB231·582 | 50 | 20 | 50 | –·1,880·968 | 25년형 M876 (프리스탠딩) 본문: 측면·후면 벽면 50 이상 |
| 〃 | S836MDS002·MEE022 | 50 | 20 | 50 | –·1,810·963 | 25년형 S836 (프리스탠딩) 본문 |
| 〃 | Z386 9종 | 4 | 9 | null | 705·1,869·700 | 26년형 Z386 섹션 본문(장 안쪽 폭 705는 대체텍스트) |
| 〃 | Z484GBB172·173 | 4 | 15 | 25 | 843·1,875·700 | 25년형 Z484 섹션 (후면 25·폭 843은 대체텍스트) |
| 〃 | Z330MEEF11 | 50 | 20 | 50 | –·1,807·787 | 21년형 Z330 섹션 (측면·후면 50은 대체텍스트) |
| 〃 | Z225MEE151 | null | null | 50 | –·949·741 | 25년형 Z225 (뚜껑형) 본문 |
| 〃 | Z135MEE123 | null | null | 50 | –·900·662 | 25년형 Z135 (뚜껑형) 본문 |
| [세탁기 설치가이드](https://www.lge.co.kr/story/setup-guide/washer-installation-guide) · [세탁기·건조기 설치 안내](https://www.lge.co.kr/story/user-guide/washing-machines-and-dryers-install-guide) | FX25 2종, FG24EN, F24 3종, FX23 2종, F17NTPR | 20 | 5 | 100 | – | 'FX25' 섹션(추가 적용 FX24/FX23/FG24/F24)과 'F17' 섹션. 수도꼭지 쪽 100 추가. 권장 사항 |
| 〃 | 건조기 RD20·RD21·RD25 16종, RH10 3종 | 50 | 200 | 100 | – | 'RD25' 섹션(추가 적용 RD22/RD21/RD20/RD19/RH19/RH18/RG20/RG19/RG18)과 'RH10' 섹션 |
| 〃 | 워시타워 WA2525 5종, W2520WZNM, W2321EEAM | 50 | 110 | 50 | – | 'WA2525' 섹션(추가 적용 WL22/WL21/W2520/W2321/W21/W20). 수도꼭지 쪽 100 추가, 가로 850 이상 권장 |
| [식기세척기 설치가이드](https://www.lge.co.kr/story/user-guide/dishwashers-install-guide) | 빌트인 DU* 18종, DE* 2종 | null | null | null | 598·815·567 | '해당 모델 : DU*로 시작하는 모델'·'DE*로 시작하는 모델'. 폭 598~605, 높이 815~880, 깊이 567 이상(600 이상 권장), 문 열림 590 |

2026-12-09 추가 (제품 페이지): P606GBB092 좌우 4·상단 9 (STEM Fit & Max 페이지 "냉장고 상단은 최소 9mm", "좌우 간격 4mm 이상", 뒤는 없음 → null), 광파오븐 MLJ39HW·MLJ39KR·MLJ39PR·MLJ32PWSO·MLJ32EWSO·MLJ32HWS·MLJ32HRS·MLJ32MRS·MLJ39EWO·MLJ39WW·MLJ39EW·ML39BW 측면 100·상단 200·뒤 100 (스펙 '설치환경' 행 "윗면 20cm 이상, 측면/뒷면 벽과 10cm 이상"). 같은 날 페이지 HTML을 그대로 받아 원문 문구를 대조했다 (오븐: 스펙 '설치환경' 값 "제품의 윗면은 20cm 이상 띄움, 측면/뒷면은 벽과 10cm 이상 띄움, 바닥에서 85cm 이상되는 위치에 설치", P606: "냉장고 상단은 최소 9mm가 필요합니다", "좌,우 4mm의 공간만 있어도 설치할 수 있습니다"). MZO38EBT도 같은 문구지만 카탈로그에 없다.
2026-12-09에 나머지도 제품 페이지를 봤지만 mm 수치가 없었다 (구매 유의사항 "설치 공간/출입문/제품사이즈를 주문 전에 확인" 문구만): A202·B053·B103·H876·T876·S834MEE111(출시 2024-04)·T873MEE111(출시 2022-07)·K135·K220·K225, 세탁기 F21·F19·FG19·FG21, 워시타워 W2320·W2420·W2421·WA2323·WL2521·WL2522. Z490MPSF11·Z495GBB261·Z495GBB271은 /refrigerators/ 주소가 404. 워시타워 설치가이드의 WA2525 섹션 추가 적용 모델(WL22/WL21/W2520/W2321/W21/W20)에 W2320·W2420·W2421·WL2521·WL2522는 없어 넣지 않았다.
2026-12-09 DUB61TBE: 제품 페이지 원문 '설치타입: 빌트인전용', FAQ "빌트인 전용 일반 걸레받이용(150mm): DU*로 시작하는 모델" → 식기세척기 설치가이드 DU* 기준(598×815×567)을 넣었다.
2026-12-09 추가 조사 (넣지 못함): 매뉴얼 페이지(support/product-manuals?mktModelCd=…)는 자바스크립트로만 열려 모델 매뉴얼을 못 받았다. 웹 검색으로 나온 gscs-b2c 사용설명서(상냉장 하냉동·일반·양문형·김치냉장고)는 모델명이 적혀 있지 않아 쓰지 않았다. 검색 요약이 K225MB131 페이지에 '벽과 10cm·도어 위 20mm'가 있다고 했지만 페이지 원문에는 없었다.
넣지 않은 모델 (가이드에 없음): 냉장고 A202·B053·B103(소형)·H876(가이드는 H875)·T876·P606(가이드는 P616)·S834MEE111·T873MEE111(가이드엔 S834(21년형)·T873(22년형)만, 연식 확인 못 함), 김치냉장고 K135·K220·K225·Z490·Z495, 세탁기 F21·F19·FG19·FG21, 워시타워 W2320·W2420·W2421·WA2323·WL2521·WL2522. 광파오븐은 MLJ39ER·MLJ32ERS 말고는 제품 페이지를 확인하지 못했고, 인덕션은 타공 치수만 있어(통풍 여유 없음) 이번에 넣지 않았다. 정수기는 2026-11-20에 이미 넣었다(옆은 한쪽만 100이라 side_total).

## 감사 결함 모델 29개를 목록에서 뺌 (2026-12-20)
가전 감사에서 결함이 나온 29개를 `data/catalog/lineup.json`의 `models`에서 `withdrawn`으로 옮겼다. 목록·검색·추천과 하우니 고르기 창·채팅에 나오지 않는다 (468개 → 439개, 제품군 284개 → 268개).
카탈로그(`products.json`), 3D 모델, 제품 사진은 그대로 둔다. 전에 놓아 저장한 집은 그대로 열린다. 결함을 고치고 다시 확인하면 그 줄을 `models`로 되돌린다.

| 결함 | 모델 |
|---|---|
| 3D에서 일부가 안 보임 (3) | AS356NGMA, HY706RSUAB, MW23WD |
| LG 최소 장 크기에 넣어도 공간 부족으로 나옴 (3) | M616GBB0M1, Z484GBB172, Z484GBB173 |
| 뒤 이격 자료가 없는데 "확인 필요" 안내가 안 나옴 (7) | G646GBB021, G646GBB031, G646GBB341, G646MEE021, D646GBB041, D646MEE021, D646SLL041 |
| 수도꼭지 쪽 추가 이격 100이 빠짐 (16) | F17NTPR, F24VDSPR, F24WDLPR, F24WDWPR, FG24EN, FX23GNGR, FX23WNAR, FX25EAR, FX25GAR, W2321EEAM, W2520WZNM, WA2525EGP6R, WA2525TAP6R, WA2525TTP6R, WA2525UUP6R, WA2525YMP6R |
