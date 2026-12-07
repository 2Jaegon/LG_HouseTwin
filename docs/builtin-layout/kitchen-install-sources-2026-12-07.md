# 주방 계획의 인덕션·후드 근거와 현장 확인

확인일: 2026-12-07. 모델 선택, 공식 설치 규칙, 현장 답, 3D 도형을 서로 다른 자료로 취급한다.
국내 LG 모델을 다른 브랜드 또는 해외 SKS 제품으로 바꾸지 않는다.

## 이번에 다시 확인한 LG 공식 자료

| 모델·자료 | 확인한 값 | 공식 주소 |
|---|---|---|
| BEI3HRBLE 제품 페이지 | 제품 W×H×D 575×59×515mm, 타공 560×65×480mm, 최소 설치 깊이65mm, 3400W, AC220V/16A 및 접지·제품별 콘센트 안내 | https://www.lge.co.kr/product/electric-ranges/bei3hrble |
| BEI3ANHLE 제품 페이지 | 제품580×59×520mm, 타공560×65×480mm | https://www.lge.co.kr/product/electric-ranges/bei3anhle |
| BEI3ANBLE 제품 페이지 | 제품580×59×520mm, 타공560×65×480mm | https://www.lge.co.kr/product/electric-ranges/bei3anble |
| BEI3ANPLE 제품 페이지 | 제품580×59×520mm, 타공560×65×480mm | https://www.lge.co.kr/product/electric-ranges/bei3anple |
| 2026년11월 국내 LG 카탈로그 | 현재 국내 ANHLE·ANBLE 등의 모델·치수 확인용. 모든 모델의 설치 설명서를 대신하지 않는다 | https://www.lge.co.kr/kr/ebook/2026/november/elec/elec/catImage/664/20261112_elec_catalogue.pdf#page=82 |
| LG 전기레인지 설치 가이드 | 일반 설치 문맥. exact SKU 설명서와 기준면을 확인한 다음 사용 | https://www.lge.co.kr/story/user-guide/electric-ranges-install-guide |

기존 exact SKU 규칙은 `install-sources-2026-12-07.md`와 `data/catalog/install/cooktop/<SKU>.json`에 있다.
HRBLE의 기존 설명서 자료는 후드 최소600mm, 벽 이격50mm, 본체 아래 식기세척기20mm를 별도 기준면으로 기록한다.
제품 페이지의 일반 식기세척기75mm 안내와 합치거나 더하지 않는다. 적용 범위·기준면 차이를 확인해야 한다.
아래 공식 온라인 설명서 URL은 이번 조사 도구로 다시 열리지 않았다. 기존 출처의 재검증 성공으로 기록하지 않는다.

- https://gscs-manual.lge.com/CVZ/MFL71922911/ko-kr/topics/topic_8.html
- https://gscs-manual.lge.com/CVZ/MFL71922911/ko-kr/topics/topic_9.html
- https://gscs-manual.lge.com/CVZ/MFL71922911/ko-kr/topics/topic_11.html

현재 `lineup.json`과 `products.json`에 함께 등록된 인덕션·전기레인지42 SKU 중 exact 설치 규칙 파일은 HRBLE·ANHLE·ANBLE·ANPLE 네 모델뿐이다.
실제 판매 가능 표시와 화면 필터는 별도로 적용된다.
규칙이 없는 모델은 타공·방열·설치 확인 필요로 유지한다. 비슷한 SKU의 규칙을 전파하지 않는다.
국내 LG 후드일체형 인덕션과 검증된 호환 천장 후드의 공식 설치 자료는 이번에 확보하지 못했다.
따라서 실제 후드 catalog 또는 설치 규칙을 임의로 생성하지 않았다. 이는 제품이 없다는 단정은 아니다.

## 설치 상태의 의미

- `blocked`: 공식 규칙 위반 또는 실측·현장 답으로 확인된 필수 조건 불가. 아일랜드 인덕션의 후드 지지·보 간섭·배기 경로·외부 배출구·전원·호환성 불가를 포함한다.
- `check`: 후드 모델/설명서 부재, 현장 답 누락, 스캔·모형 값만 있음, 모델별 허용 범위 부재. 후드가 아직 없다는 사실만으로 확정 설치불가로 바꾸지 않는다.
- `pass`: 전달된 계산 항목의 충족. 현장 설치 승인이 아니다. 사용자 현장 답이 있어도 공식 모델 규칙이 없으면 해당 규칙은 확인 필요다.
- `construction_review`: 신설·이설 후보 설비, 배관·전원 공사 또는 해결해야 할 설치불가 조건이 있다. 공사 의향은 `blocked/check`를 승격하지 않는다.

아일랜드 인덕션·복합형의 호환 후드 확보는 HouseTwin 프로젝트 요구 조건이다. LG가 모든 장소에 후드를 의무화한다는 의미가 아니다.
후드 도형 추가, 후보 위치 표시, `confirmed` 배치 플래그는 모델별 설치 증거가 아니다.
`hood_height_mm`는 **인덕션 유리 윗면~후드 밑면**이다. 양쪽 모델의 설치 높이 범위를 같은 기준면으로 변환해서 교집합을 검사한다.
장착면·구조 지지, 보·천장 단차, 배기 경로·외부 배출구, 각각의 전원, 호환 모델, 본체·덕트 커버 공간을 별도로 확인한다.
천장 높이는 실측·현장 확인을 우선하며 스캔이면 출처와 확인 필요 상태를 유지한다. 높이가 없으면 2.4m를 확정값으로 만들지 않는다.

싱크·식기세척기는 실제 후보 위치에서 기존 `utility` 핀 판정을 다시 사용한다. 후보 핀은 기존 설비가 아니며 직선거리는 실제 배관 경로가 아니다.
급배수·연결 조건이 없으면 확인 필요로 남긴다. 모델별 호스 길이 공식값이 없으면 사용자 연결 확인만으로 적합 처리하지 않는다.
선택 모델의 크기는 줄이지 않으며 후드 때문에 차단된 인덕션 아일랜드와 벽면 인덕션 대안은 각각 검사한다.

## 디자인 방향 참고 자료

아래 네 자료는 모두 접근했으며 제조사 설치값으로 옮기지 않았다.

- NKBA 2027 주방 트렌드: 맞춤 배치, 구역 구분, 가전 통합과 환기 방향. https://nkba.org/press/nkba-2027-kitchen-trends-report-signals-shifts-in-kitchen-design/
- Houzz 주방 연구: 다기능 아일랜드·싱크/식세기 배치 사례. 미국 조사이며 국내 LG 설치 기준이 아니다. https://www.houzz.com/magazine/these-are-the-kitchen-features-homeowners-are-choosing-right-now-stsetivw-vs~184236557
- IKEA 한국 배치 가이드: 일자·11자·ㄱ자·ㄷ자·아일랜드 배치 및 아일랜드 사이 통로120cm 권장. 프로젝트 동선 참고이며 LG 모델별 설치 간격이 아니다. https://www.ikea.com/kr/ko/customer-service/knowledge/articles/361fdfa8-5cdc-4f5e-82ab-d6e91fda22d9.html
- LX Z:IN: 가전과 가구의 앞선·높이·색상·마감 연속성 참고. 제조사 통풍·정비 틈을 막는 근거가 아니다. https://www.lxzin.com/styling/style-trend/detail/8866

## 실제 검증 기록

- RED `8d69dcb`: 새 단위·Service 통합 테스트34개 실패 확인 후 테스트만 커밋.
- 추가 RED `4018ee1`: 잘못된 공식 규칙 형식·포집 범위·천장 미상 추가 검증. 6실패/1통과 확인.
- 추가 RED `bcecb06`: 후드 외형이 작다는 사실만으로 설치불가를 단정하지 않고 공식 포집 조건 확인을 요구함. 1실패 확인.
- 최종 GREEN: 새42개와 기존 인덕션·후드·설비 회귀를 합쳐 **160 passed in64.01s**.
- 측정: `--cov=recommender.kitchen_install --cov-report=term-missing`, 순수 모듈115 statements 중2개 미실행, **98% line coverage**.
- 대상 파일: `test_kitchen_install.py`, `test_kitchen_install_adapter.py`, `test_cooktop_install.py`, `test_hood.py`, `test_utility.py`, `test_home_utility.py`.
- Windows sandbox의 asyncio loopback socketpair 초기화에서 API 테스트가 대기하는 현상을 스택으로 확인했다. 동일 runner를 sandbox 밖에서 실행해 위 회귀를 완료했다. 실제 AI 키는 빈 값으로 설정했고 외부 AI 호출은 하지 않았다.
- Python compileall·비밀 패턴 검사·git diff whitespace 검사를 통과했다. 이 저장소에는 별도 Python type/lint 명령이 구성되지 않아 해당 명령은 실행하지 않았다.
- API·배치·천장·웹 연결의 종단간 인수 검증은 상위 통합 작업에서 수행한다. 이 작업트리에서 배포·원격 push·PR은 하지 않았다.

통합 후 추가 검토에서 벽 싱크의 역할 누락, 가구와 후드의 천장 입력 우선순위 차이, 가전 호스트 중복 판정, 벽으로 재연결한 가전의 옛 아일랜드 표식을 재현했다.
RED `a74ee72`에서 새5개 모두 실패를 확인했다. 실제 호스트·싱크 kind와 공통 천장 입력을 우선하도록 수정 후 관련6파일 **165 passed in51.54s**, 순수 모듈 line coverage **98%**를 확인했다.

벽 인덕션도 배치의 `install.hood_need=required`이면 필수 후드 조건을 검사한다. 공식 의무가 확인된 경우에는 해당 exact-SKU 설치 규칙의 `hood_required:{value:true,status:"공식",source:...}`만 인정한다.
현재 LG 규칙 파일에는 이 의무값을 새로 넣지 않았다. 기존 후드 최소 간격만으로 의무 설치를 추론하지 않는다.
천장 후드의 지지·모델·높이 확인값은 독립적인 벽부형 대안에 재사용하지 않고 벽 후드 확인 필요로 남긴다. 벽 장착 맥락에서 확인된 필수 조건 불가는 설치불가다.
벽 후드 덕트가 벽으로 나갈 수 있으므로 천장까지 커버를 늘리지 못한다는 이유만으로 설치불가를 단정하지 않는다.
이 보정은 RED `c87f64a`에서 신규6개 실패를 먼저 확인한 뒤 구현했다. 최종 관련6파일 **171 passed in125.83s**, 순수 모듈122 statements 중2개 미실행으로 **98% line coverage**를 확인했다.

후드 모델 정보가 없어도 확인된 LG 최소 간격 위반은 독립적으로 차단한다. exact SKU의 `clearances.hood_above_min`은 유리 윗면~후드 밑면 기준이며 현재 네 모델은 공식600mm다.
실측·현장 확인된 간격이 이 최소값보다 작거나, 확인된 천장 높이 아래에 유리 윗면부터 이 최소 간격조차 확보할 수 없으면 `blocked`다. 아일랜드와 필수 벽 후드에 동일하게 적용한다.
최소값 이상이라는 사실만으로 후드의 최대 높이 범위·본체·덕트 공간을 충족 처리하지 않는다. 후드 모델 미상, 스캔만 있는 높이, 미확인 공식 규칙, exact 규칙 없는 SKU는 기존 확인 필요를 유지한다.
RED `4d98486`은 신규11개 중6실패/5통과를 확인하고 테스트만 커밋했다. 최소 보정 후 설치 단위·Service64개가 통과했고, 최종 관련6파일 **182 passed in128.76s**와 순수 모듈133 statements 중2개 미실행으로 **98% line coverage**를 확인했다.
