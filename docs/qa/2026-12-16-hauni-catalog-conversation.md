# 하우니 전체 카탈로그 대화 검수 — 2026-12-16

PR #253의 전체 가전 조회·비교·조건 정정과 기존 설계 상태 보존을 검수했다. 하우니 백엔드 구현은 `d823ca3f`, 전체 Python 통과와 동일한 코드 기준은 `bcc326ae`다. Ego 마지막 확인은 `685471dc`/캐시 `lgb-shell-v378`이며 필수 6흐름·추가 검수의 기능 코드는 이후 동일하다. 최종 `7204cc5d`에서 jaegon `7fd37fdd`의 문·창 비율·도면 보정을 보존해 합쳤다. 그 추가 통합은 관련 Python 117개와 웹 전체로 다시 확인했고 전체 Python을 중복 실행하지 않았다. 최종 개발 서버를 재시작했으며 서비스워커는 `lgb-shell-v380`이다.

## 환경과 판정 범위

- 개발 웹과 같은 수정본의 로컬 API, 별도 합성 검수 집에서 확인했다. 운영 웹·운영 DB·기존 원본 집은 변경하지 않았다. 머지·배포하지 않았다.
- 채팅은 실제 로컬 `/api/projects/{pid}/assist`의 규칙 경로를 사용했다. Gemini를 실제 호출한 검수가 아니다. 화면 증거는 Ego Lite로 조작한 실제 편집기·3D이며 생성 이미지나 모의 화면이 아니다.
- 카탈로그 조회·추천 조건·초안 선택과 실제 집 배치를 구분한다. 가격·치수·용량은 등록된 값으로만 비교하고, 설치 정보가 부족하면 확인 필요로 남긴다.
- 적용 스킬: ECC `codebase-onboarding`, `blueprint`, `tdd-workflow`, `git-workflow`, `verification-loop`, `ego-browser`. 기존 그래프 보고서로 진입 경로를 확인하고 코드 변경 뒤 그래프를 갱신했다. 마지막 통합 뒤 실행한 로그는 외부 검수 폴더의 `graph-final.log`에 보관했다.
- 카탈로그 파일 SHA-256: `8b321eec8fc0a375557e9dcf4433df8e7f17d5a050e0f15dd04592a1c99b9645`. 전체 비데모 LG 가전 1,258 SKU/24품목과 판매 목록에 공개된 468 SKU/21품목을 구분했다. 전체 조회는 단종·비판매 모델도 상태를 표시하고, 기존 구매 추천 경로는 판매 모델 필터를 유지한다.
- 레퍼런스 사진·출처·공유 토큰·운영 연결 정보는 이 문서에 넣지 않았다. 아래 증거 파일은 외부 검수 폴더의 파일명만 기록했으며 저장소에 복사하지 않았다.

## 실행 결과

| 검증 | 확인한 결과 | 판정 |
|---|---|---|
| 실제 카탈로그 공통 조회·추천 전수 | LG 가전 1,258 SKU / 24품목. 정확 SKU의 첫 결과 누락 0. 접두어와 겹치는 정확 SKU, 별칭·판매 코드, 색상 파생 모델 포함 | 기존 완료된 전수 결과 |
| 웹 최종 전체 | `node --test --test-concurrency=4 tests/web/*.test.mjs`: 총 1,719개, 통과 1,715, 건너뜀 4, 실패 0. `web-full-final.log` 확인 | 통과 |
| Python 첫 전체 실행 | 총 6,610개: 통과 6,587, 실패 8, 건너뜀 12, 예상 실패 3. 실행 중 코드 변경으로 생긴 API import 혼합 5건, 정확 SKU 수정 전 1건, 영역 선택 전 판매 목록 회귀 1건, 이동한 CATEGORY 검사 1건을 분리해 수정·검사 갱신 | 첫 실행 실패 기록 보존 |
| Python 두 번째 전체 | 통과 6,628, 실패 1, 건너뜀 12, 예상 실패 3. 정확 SKU 1,258개는 누락 0. 품목 테스트가 요청 후보와 접힌 ‘다른 가전 보기’ 후보를 모두 같은 품목으로 요구한 계약 오류였다. 요청 그룹 1개·첫 카드·SKU 품목·중복 없음으로 검사를 바로잡았고 관련 18개 통과 후 전체 재실행. `python-full-before-category-contract.log` | 테스트 오류 수정 기록 보존 |
| Python 최종 전체 재실행 | `uv run --no-sync pytest --all -n2 --tb=short`: 6645 passed, 12 skipped, 3 xfailed in 1633.91s (0:27:13). 백엔드를 고정한 최종 실행. `python-full-final.log` | 통과 |
| 마지막 기준 브랜치 추가 통합 | `7204cc5d`: 도면 배치·보정·밑그림·벽 확인 API와 하우니 API 관련 117개 통과(31초). 전체 검사 이후 추가된 팀 변경을 대상으로 재검사. `python-latest-base.log` | 통과 |
| 실제 HTTP API 전수 | `test_every_actual_catalog_sku_through_design_api`(16개 독립 묶음)와 `test_every_actual_category_through_design_api`: 실제 FastAPI 경로로 1,258 SKU + 24품목 조회. HTTP 200·정확 SKU 첫 결과·조회 patch 없음·요청 그룹/품목/첫 카드 일치·중복 없음, 누락 0 | 통과 |
| 변경 모듈 실행 범위 | 공통 조회 82/84문장(97.6%), 프로필 매칭 99/103문장(96.1%). 별도 AST 계측 결과이며 coverage.py 분기 커버리지 수치가 아니다 | 제한 명시 |
| Ego 실제 주요 흐름 | 정수기 조회→상세→명시 추가, 서로 다른 공간의 품목 요청, 잘못된 탭의 정확 모델 검색, 후속 조건 변경, 가정 예산 보존, 새로고침 복원, 프로필 적용·한 번 되돌리기·다시 적용·새로고침 확인 | 아래 개별 증거 참조 |

23개 완료 기준의 자동 검증을 통과했다. **Ego 통과**는 실제 실행한 시나리오에 한정되며, 경계값 전체·인위적인 지연 주입·모든 자산 결손 조합은 자동 검증과 구분해 표시했다. 최종 Python 실행 중 백엔드는 변경하지 않았다.

## 기존 문제 11건

| ID | 기대 결과 | 실제 확인 내용 | 테스트 파일 | 상태 |
|---|---|---|---|---|
| F01 가정 질문 | 80만 원 초안에서 300만 원 비교만 계산하고 채택 전 원본 보존 | Ego에서 비교 전후 저장 초안 JSON이 바이트 단위로 동일했다. 비교 조건 채택은 별도 동작이며 기존 선택 수량을 건드리지 않는다. `10-hypothetical.png`, `draft-before-hypothetical.json`, `draft-after-hypothetical.json` | `tests/unit/test_hauni_catalog_conditions.py`, `tests/integration/test_hauni_catalog_conversation.py`, `tests/web/hauni-catalog-conversation.test.mjs` | Ego 통과 / 웹 통과 / 자동 통과 |
| F02 합산 예산 | 품목별 수량까지 곱해 조합 예산을 검사하고 합계·잔액 또는 부족액 표시 | 조합 계산과 불가능한 조합의 최소 합계·부족액 회귀를 추가했다. 최소 합계를 확정 조합 합계로 표시하지 않는다. 무가격 후보는 0원으로 합산하지 않는다. 이 행의 예산 경계 전부를 Ego에서 반복한 것은 아니다. | `tests/unit/test_hauni_catalog_conditions.py`, `tests/unit/test_appliance_rank.py`, `tests/unit/test_hauni_catalog_heldout.py`, `tests/web/hauni-catalog-conversation.test.mjs` | 웹 통과 / 자동 통과 / Ego 경계 미실행 |
| F03 품목별 예산 | 각각·합산·한 대당 금액을 분리하여 저장·필터·표시 | `caps`, `unit_caps`, `budget_scope`, `quantities`를 같은 조건 계약으로 전달하고 요약에 구분 표시한다. 채팅/수동 입력의 후보·가격 일치 검사를 포함했다. | `tests/unit/test_hauni_catalog_conditions.py`, `tests/integration/test_hauni_catalog_conversation.py`, `tests/web/hauni-catalog-conversation.test.mjs` | 웹 통과 / 자동 통과 |
| F04 설치 폭 | 단위 변환 후 본체·설치 공간·타공 제약을 구별하고 초과 모델 제외 | 폭·높이·깊이와 mm/cm/m 변형, 본체 초과 제외, 미공개 설치 여유의 확인 필요를 검사한다. 본체 치수가 있다는 사실만으로 설치 적합 문구를 표시하지 않는다. | `tests/unit/test_hauni_catalog_conditions.py`, `tests/unit/test_hauni_catalog_heldout.py`, `tests/web/hauni-catalog-conversation.test.mjs` | 웹 통과 / 자동 통과 |
| F05 경로별 모델 누락 | 정확 SKU는 현재 품목 탭·공간과 무관하게 같은 제품을 먼저 조회 | Ego에서 잘못된 탭의 X321GB3S, WU923ACB와 별도 SKU DUE6BG를 확인했다. 긴 접두어 파생 제품보다 정확 모델이 먼저다. `06-exact-X321GB3S.png`, `06-exact-unused-DUE6BG.png`, `06-exact-WU923ACB.txt` | `tests/unit/test_catalog_query_contract.py`, `tests/unit/test_hauni_catalog_exhaustive.py`, `tests/integration/test_hauni_catalog_conversation.py`, `tests/web/hauni-catalog-conversation.test.mjs` | Ego 통과 / 공통 전수 누락 0 / API 전수 통과 |
| F06 가족·구매·유지 | 가구원 수, 구매 품목 순서, 유지 품목이 서로 섞이지 않음 | 가족 정보+가전 요청이 불필요한 배치 미리보기를 실행하지 않게 했다. Ego 가족·예산 화면과 정수기 조회를 확인했고 가족 수·유지·교체 표현 변형은 규칙 회귀로 검사한다. `07-family-budget.png` | `tests/unit/test_hauni_catalog_conditions.py`, `tests/unit/test_hauni_catalog_heldout.py`, `tests/integration/test_hauni_catalog_conversation.py` | Ego 대표 흐름 확인 / 자동 통과 |
| F07 복합 정정 | 품목 제외·교체와 예산 변경을 한 번에 반영 | Ego의 ‘도’ 추가와 ‘만’ 교체 경로를 확인했다. 복합 예산 정정은 원자적 needs 갱신과 웹 요약 회귀에 포함한다. `08-followup-add.txt`, `09-followup-replace.txt` | `tests/unit/test_hauni_catalog_conditions.py`, `tests/unit/test_hauni_catalog_heldout.py`, `tests/web/hauni-catalog-conversation.test.mjs` | Ego 대표 흐름 통과 / 웹 통과 / 자동 통과 |
| F08 서로 다른 요청 | 조합 계산·미등록 조회·다른 공간 제품 요청에 서로 맞는 결과 표시 | Ego에서 TV 32LB650BENA 31만 원과 건조기 RH10WTW 109만 원의 실제 카드·규격·140만 원 합계를 확인했다. 미등록 모델과 등록 모델의 조건 불일치를 구분하며 제품 조회로 주방 배치 미리보기를 실행하지 않는다. `25-comparison-final.png` | `tests/integration/test_hauni_catalog_conversation.py`, `tests/unit/test_hauni_catalog_conditions.py`, `tests/unit/test_appliance_rank.py` | Ego 교차 품목 통과 / 자동 통과 |
| F09 스타일+가전 | 스타일 태그와 가전 조건을 함께 반영하고 근거 없는 프로필을 채우지 않음 | 등록된 참조→팔레트→프로필 연결에서 북유럽 `dp_k06`, `dp_k07`만 제안했다. Ego에서 식기세척기 조건과 상판 유지가 함께 남았고 실제 프로필을 선택했다. `12-style-request.txt`, `13-profile-selected-final.png` | `tests/unit/test_design_profile_styles.py`, `tests/unit/test_hauni_catalog_conditions.py`, `tests/integration/test_design_profile_apply.py` | Ego 통과 / 자동 통과 |
| F10 새로고침 상태 | 같은 집의 공간·조건·모델 요약을 복원하고 이어서 수정 | Ego 새로고침 후 기존 초안을 요약하여 이어지는 것을 확인했다. 옛 벽 초안의 벽·구간 보존도 웹 회귀에 포함한다. 다른 집 간 격리는 A09에서 별도로 판정한다. `11-refresh-resume.png` | `tests/web/hauni-catalog-conversation.test.mjs`, `tests/web/designdraft.test.mjs`, `tests/web/hauni-needs.test.mjs` | Ego 통과 / 웹 통과 |
| F11 상품 식별·금액 | 사진·SKU·색상·가격, 상세와 명시 추가, 수량·합계를 구별 | Ego WU823AS 사진·상세 조회에서 선택이 바뀌지 않고 명시 추가 후 1대가 되었다. 선택 요약은 SKU/색상을 표시하며 가격 미확인은 ‘확인된 금액 소계 / 전체 합계 확인 필요’로 분리한다. `02-water-fixed.png`, `03-detail.png`, `04-explicit-add.png` | `tests/web/hauni-catalog-conversation.test.mjs`, `tests/web/appliancepicker.test.mjs`, `tests/integration/test_hauni_catalog_conversation.py` | Ego 대표 흐름 통과 / 웹 통과 / 자동 통과 |

## 추가 가능성 12건

| ID | 기대 결과 | 실제 확인 내용 | 테스트 파일 | 상태 |
|---|---|---|---|---|
| A01 숫자 대상 | 가족 수·화구 수·구매 수량·식탁 사양을 구분 | ‘셋/3구/한 대’, 가족 표현·숫자·어순 변형과 ‘2인용 식탁’ 비가족 숫자를 검사한다. 모델만 지칭한 명시 수량도 별도로 전달한다. | `tests/unit/test_hauni_catalog_conditions.py`, `tests/unit/test_hauni_catalog_heldout.py`, `tests/integration/test_hauni_catalog_conversation.py` | 자동 통과 |
| A02 구매·유지·교체 | 구매 관심이나 단순 조회가 실제 보유 물건·선택 수량을 바꾸지 않음 | 조회/비교와 select를 분리하고 유지·교체 품목을 needs로 처리한다. Ego 상세 열기와 명시 추가 사이의 선택 불변을 확인했다. 실제 집 배치는 선택만으로 바뀌지 않는다. | `tests/unit/test_hauni_catalog_heldout.py`, `tests/unit/test_hauni_catalog_conditions.py`, `tests/web/hauni-catalog-conversation.test.mjs` | Ego 대표 흐름 통과 / 웹 통과 / 자동 통과 |
| A03 해제·지시어 | 예산만 해제하고 나머지 조건 유지; 실제 보이는 후보를 지칭 | Ego에서 예산 해제 후 새 needs와 옛 예산 필드가 모두 null이었다. TV+건조기 대표 카드 다음 ‘두 번째 것’으로 RH10WTW를 명시 선택했다. 내부 배열의 숨은 두 번째 TV를 고르지 않는다. 과거 베이지 후보가 여러 개면 질문하는 경우는 자동 검증했다. `26-explicit-quantity.json`, `27-final-refresh.json` | `tests/unit/test_hauni_catalog_conditions.py`, `tests/web/hauni-catalog-conversation.test.mjs` | Ego 대표 지시어 통과 / 웹 통과 / 자동 통과 |
| A04 유사 이름·부분번호 | 정확 SKU·공유 코드·부분 모델·색상 파생을 구별 | 전체 SKU/24품목, 등록 별칭·판매 코드, 겹친 접두어를 검사했다. 부분번호 요청에 이번 발화의 예산·치수·정렬을 유지하고 공유 코드만으로 여러 색상을 일괄 선택하지 않는다. | `tests/unit/test_catalog_query_contract.py`, `tests/unit/test_appliance_rank.py`, `tests/unit/test_hauni_catalog_conditions.py`, `tests/web/hauni-catalog-conversation.test.mjs` | 정확 SKU Ego 통과 / 웹 통과 / 자동 통과 |
| A05 가격 종류·수량 | 할인 조건을 명시하고 미가격 합계를 확정하지 않음 | 조건부 가격은 종류·조건을 표시한다. 동일 모델 목표 수량·중복 응답·수량 상한과 알 수 없는 가격의 소계 표시를 검사한다. 0도 무료 가격으로 확정하지 않는다. | `tests/unit/test_hauni_catalog_conditions.py`, `tests/unit/test_hauni_catalog_heldout.py`, `tests/web/hauni-catalog-conversation.test.mjs` | 웹 통과 / 자동 통과 |
| A06 설치 가능성 | 본체 통과·자료 확인 필요·배치 불가를 구분 | 조회 단계는 모델별 전원·급배수·타공·방열·문 열림 확인 항목을 제공한다. 실제 배치와 후속 손잡이 변경은 기존 판정을 재사용한다. 제조사 미확인 조건을 적합으로 승격하지 않는다. 현장 실측/시공 가능성은 이 검수로 확정하지 않았다. | `tests/unit/test_hauni_catalog_conditions.py`, `tests/unit/test_appliance_rank.py`, `tests/integration/test_design_profile_apply.py` | 자동 통과 / 현장 판정 대상 아님 |
| A07 사진·3D 누락 | 자산 누락과 조회·구매·자동배치 가능 행동을 분리 | 누락 제품도 조회되고 이미지 준비 중·가격/치수 확인 필요·수동 배치 안내가 각각 표시되는 회귀를 넣었다. Ego에서 등록 정수기 사진과 상세를 확인했다. 모든 누락 조합의 브라우저 강제 재현은 하지 않았다. | `tests/unit/test_catalog_query_contract.py`, `tests/unit/test_hauni_catalog_conditions.py`, `tests/web/hauni-catalog-conversation.test.mjs` | 웹 통과 / 자동 통과 / 누락 조합 Ego 미실행 |
| A08 후보 0개 | 미등록·예산·설치 폭·자료 부족을 구별하고 조정 안내 | 등록 SKU가 조건으로 걸러진 경우를 미등록으로 답하지 않게 했다. 합산 예산 부족은 최소 합계·부족액, 불명 설치는 확인 필요로 분리한다. | `tests/integration/test_hauni_catalog_conversation.py`, `tests/unit/test_hauni_catalog_conditions.py`, `tests/web/hauni-catalog-conversation.test.mjs` | 웹 통과 / 자동 통과 |
| A09 방·집 전환 | 공통 가족 정보, 영역별 조건, 다른 집 초안이 섞이지 않음 | Ego에서 첫 집 주방→거실은 새 빈 조건·선택·스타일로 전환됐고, 두 번째 집은 영역 선택부터 시작했다. 첫 집 주방으로 돌아오자 정수기 선택·북유럽풍·상판 유지 조건이 복원됐다. `21-living-switch.txt`, `22-other-house.png`, `23-kitchen-return.png` | `tests/unit/test_hauni_catalog_conditions.py`, `tests/integration/test_hauni_catalog_conversation.py`, `tests/web/designdraft.test.mjs`, `tests/web/hauni-catalog-conversation.test.mjs` | Ego 집·영역 전환 통과 / 웹 통과 / 자동 통과 |
| A10 중복·늦은 응답 | 선택 수량 중복과 최신 수동 조건 덮어쓰기 방지 | Ego에서 ‘RH10WTW 두 대’를 두 번 보내도 두 대였고 실제 scene_state는 요청 전후 동일했다. 수량 상한과 sentRev·영역 토큰 뒤 늦은 결과 보호는 자동 검증했다. `26-explicit-quantity.json`, `27-final-refresh.json` | `tests/web/hauni-catalog-conversation.test.mjs`, `tests/web/designdraft.test.mjs`, `tests/integration/test_hauni_catalog_conversation.py` | Ego 목표 수량 반복 통과 / 웹 통과 / 자동 통과 / 지연 주입 Ego 미실행 |
| A11 뒤로·좁은 화면 | 상세를 닫아도 목록 위치·탭·포커스 유지; 좁은 화면에서 사진·가격·추가 접근 | Ego 390×844에서 요청 후 ‘내 설계’가 열리며 대표 카드로 이동했고 80px 사진·가격·추가 버튼이 화면 안에 보였다. 상세 닫기 후 상품명 포커스가 복원되고 선택은 그대로였다. 숨은 패널 상태에서 미리 스크롤하던 문제는 표시 후 다음 프레임에 이동하도록 수정했다. `20-narrow-return.png`, `24-narrow-auto-card-final.png` | `tests/web/hauni-catalog-conversation.test.mjs`, `tests/web/appliancepicker.test.mjs`, `tests/web/designdraft.test.mjs` | Ego 좁은 화면·상세 왕복 통과 / 웹 통과 |
| A12 태그·실제 시안 | 북유럽 프로필을 적용하되 지정 상판·가전 보존; 1회 되돌리기와 재로딩 일치 | Ego에서 16개 장의 마감 변경과 가전·상판 보존을 확인했다. `profile-undo-cycle.json`의 changed/undoPlacementsEqual/topsPreserved가 모두 true. 그 파일의 applied.placements와 새로고침 scene.placements가 동일하다. | `tests/unit/test_design_profile_styles.py`, `tests/integration/test_design_profile_apply.py`, `tests/web/design-profile-ui.test.mjs` | Ego 적용→되돌리기→재적용→새로고침 통과 / 자동 통과 |

## 실제 화면·상태 증거 목록

외부 검수 폴더 이름은 `work/hauni-catalog-implementation-20261216`이다. 화면 캡처는 별도 로컬 HTML 보고서에서 연결하며 이 Git 문서에 복제하지 않는다.

- 조회·상세·추가: `01-water-lookup.png`, `02-water-fixed.png`, `03-detail.png`, `04-explicit-add.png`, `draft-before-detail-close.json`, `draft-after-explicit-add.json`, `scene-before-selection.json`.
- 교차 공간·정확 모델: `25-comparison-final.png`, `25-comparison-final.txt`, `06-exact-X321GB3S.png`, `06-exact-WU923ACB.txt`, `06-exact-unused-DUE6BG.png`.
- 조건 변경·비교·복원: `07-family-budget.png`, `08-followup-add.txt`, `09-followup-replace.txt`, `10-hypothetical.png`, `draft-before-hypothetical.json`, `draft-after-hypothetical.json`, `11-refresh-resume.png`.
- 프로필: `12-style-request.txt`, `13-profile-selected-final.png`, `14-profile-applied.png`, `15-profile-undone.png`, `16-profile-refreshed.png`, `profile-undo-cycle.json`, `profile-scene-refreshed.json`.
- 좁은 화면 최종 증거: `19-narrow-detail.png`, `20-narrow-return.png`, `24-narrow-auto-card-final.png`.
- 영역·집 전환·명시 수량: `21-living-switch.txt`, `22-other-house.png`, `23-kitchen-return.png`, `26-explicit-quantity.json`, `27-final-refresh.json`.
- 실행 로그: `web-full-final.log`, `python-full.log`, `python-full-final.log`, `full-failures-recheck.log`, `graph-update.log`, `graph-final.log`.

초기 프로필 선택의 `profile-scene-applied.json`과 최종 반복 검수의 applied 상태는 다른 시점이다. 최종 재로딩 일치는 `profile-undo-cycle.json`의 `applied.placements`를 `profile-scene-refreshed.json`의 `placements`와 비교한 결과를 사용한다.

## 원인과 변경 범위

- 네 품목으로 한정하던 대화·추천·화면 연결을 공통 카탈로그 메타데이터로 확장했다. 정확 SKU와 등록 코드 조회는 활성 품목·공간 필터로 숨기지 않되, 일반 명시 필터 검색 계약은 보존한다. `services/core/core/catalog_query.py`, `service.py`, `appliance_needs.py`, `appliance_rank.py`.
- lookup/compare/hypothetical과 조건 변경·명시 선택을 나눴다. 전체 예산·품목 예산·수량·치수의 같은 계약을 API와 수동 조건 입력이 공유한다. `hauni_draft.py`, `service_combos.py`, `service_plans.py`, `services/api/api/main.py`.
- 대표 카드 먼저 표시, 실제 SKU/색상/사진/가격 표시, 선택과 상세 분리, 임시 비교 상태와 저장 초안 분리, 열린 카드 순서의 지시어 연결을 반영했다. `apps/web/js/catalogconversation.js`, `designdraft.js`, `wallrun.js`, `remodel.js`, `kitchenrecommendations.js`와 관련 스타일·서비스워커.
- 기존 style 태그와 검증된 팔레트 연결만 프로필 순위에 사용한다. 상판 유지와 손잡이 호환·통로/문 열림 재검사는 기존 장 적용 경로에 연결했다. `services/recommender/recommender/design_profile.py`, `services/core/core/service_asm_edit.py`, `service_layouts.py`.
- 독립 리뷰에서 찾은 숨겨진 두 번째 SKU 선택, 부분 검색의 현재 발화 조건·정렬 유실, 미가격의 확정 합계 표시는 각각 회귀 테스트를 먼저 추가한 뒤 수정했다. 수정 전 실패 기록을 최종 통과 기록으로 덮어쓰지 않는다.

## 검수 한계와 운영 상태

- 개별 행의 Ego 미실행 변형은 자동 검증으로 확인했다. 실제 Gemini 대화 품질은 이번 규칙 경로 검수와 구별하며 실제 호출하지 않았다.
- 제품의 미공개 설치 치수·전원·급배수·타공·현장 실측은 확인 필요 상태다. 제품 조회·설계에 담기만으로 설치 가능을 확정하지 않는다.
- 로컬 개발 웹/API만 검수했다. PR #253을 갱신하며 원격 머지·운영 배포는 하지 않는다.
- 스크린샷이 포함된 `검수보고서.html`과 개발 미리보기는 로컬 전달물이다. 공유 토큰·내부 레퍼런스 사진·출처를 Git/API에 추가하지 않았다.
