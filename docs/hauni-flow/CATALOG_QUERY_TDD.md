# PR #253 공통 조회·스타일 연결 TDD 근거

2026-12-16. 범위는 `CATALOG_CONVERSATION_PLAN.md`의 전체 카탈로그 조회(F05/A04/A07)와 실제 등록 스타일 연결(F09/A12)이다. API·웹 통합과 Ego 결과는 별도 통합 검수에 기록한다.

## 공통 카탈로그

- RED `fa99476a`: `test_catalog_query_contract.py` 11개 실패. 실제 정확 SKU 1,258개 중 26개가 접두어가 긴 다른 제품을 먼저 반환했고, 공백 정규화·전체 품목 이름·전역 모델 조회 계약이 없었다.
- GREEN `dbeec28d`: 같은 11개와 기존 판매코드 검색 1개, 총 12개 통과. 품목 24개와 SKU 1,258개에서 누락 0개.
- 추가 회귀: `test_catalog_query_contract.py`, `test_product_sales_search.py`, `test_ai_products.py`, `test_lineup_only.py`, `test_hauni_product_constraints.py`를 `pytest -n0 -q --tb=short -p no:cacheprovider`로 실행해 59개 통과.
- 카탈로그 SHA-256: `8b321eec8fc0a375557e9dcf4433df8e7f17d5a050e0f15dd04592a1c99b9645`.
- 모델 전체 수에는 비공개 목록·단종을 포함한다. 등록 제품의 조회와 판매·배치 가능성은 별개다. 기존 공개 목록 필터는 보존했다.

공통 계약은 `core/catalog_query.py`에 있다. 실제 카탈로그 품목과 기존 `ai_products.CATEGORY_WORDS`를 재사용한다. 향후 등록 데이터의 `options.category_label`, `category_aliases`, `aliases`, `search_aliases`, 기존 `sales_code`·`model_code`를 읽는다. 별도 하우니 품목 목록이나 새 제품 수치는 만들지 않았다. `global_model_query=True`는 정확 SKU·등록 코드·별칭에만 현재 방·품목 필터를 벗어나는 조회를 허용한다. 나머지 검색은 명시 필터와 기존 카드 순서를 유지한다.

## 등록 스타일

- RED `244a1c0a`: `test_design_profile_styles.py`에서 7개 실패·1개 통과. 북유럽 표현은 결과가 없고, 색을 함께 말하면 스타일 근거 없는 색상 프로필이 나왔다.
- GREEN `0f83a662`: 신규 테스트와 기존 `test_design_profile.py`, `test_design_profile_readiness.py` 총 34개 통과.
- 검증된 레퍼런스의 `paletteId`와 프로필의 `palette_id`, 기존 `style_tags.json`만 조인한다. 사진 이름·번호·색으로 관계를 추정하지 않는다. 북유럽 요청은 실제 연결된 `dp_k06`, `dp_k07` 두 개만 반환한다.
- 공개 응답의 `matched_styles`에는 스타일 ID·표시명만 있으며 사진·레퍼런스 식별자와 출처는 포함하지 않는다. 실제 연결 없는 groups-only 프로필은 해당 스타일로 승격하지 않는다.
- 색·재료 조건, 준비되지 않은 프로필 제외와 기존 색상 요청 순위는 유지한다.

## 확인 한계

두 모듈의 실행 문장은 표준 `sys.settrace`와 AST로 별도 측정했다. 카탈로그 82/84(97.6%), 프로필 99/103(96.1%). 이 측정 실행은 45개 통과·전수 SKU 검사 1개 제외이며 전수 검사는 위 GREEN에서 별도로 통과했다. `coverage.py` 분기 커버리지나 브라우저 커버리지 측정값은 아니다. 처음 전수 검사까지 추적한 느린 보조 프로세스는 중단하고, 같은 전수 검사가 없는 관련 검사로 측정했다.

실행 스킬: ECC `tdd-workflow`, `verification-loop`. 전체 Python/web·API와 실제 Ego 화면은 부모 통합 작업에서 검증한다. 이 문서는 해당 작업의 완료를 대신하지 않는다.
