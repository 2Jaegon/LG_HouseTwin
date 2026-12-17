# 하우니 직접 선택 제품 사진 카드 검수 — 2026-12-16

PR #253의 후속 UI 변경. 개발 웹과 같은 코드의 API, 별도 합성 집에서 Ego Lite로 확인했다. 운영 데이터·원본 집은 수정하지 않았고 머지·운영 배포하지 않았다.

## 변경과 근거

- `catalogconversation.js`: 80px(390px 화면에서는 76px) 사진, 왼쪽 정렬 제품명, 등록된 핵심 사양·SKU·색상·치수·가격, 짧은 명시적 추가 버튼. 추천 카드도 같은 컴포넌트로 기존 순위를 유지한다.
- `service.py`와 `remodel.js`/`wallrun.js`: 기존 `photo_refs.json`의 정확 SKU 공식 제품 사진 URL을 family variant의 `photo_url`과 하우니 helper로 연결했다. 기존 렌더 `thumb` 및 다른 카탈로그 화면은 유지한다. 다른 모델/색상의 사진과 3D 렌더로 대체하지 않는다.
- `designdraft.js`: 기존 상세 패널·history 복귀를 재사용하고 카드와 같은 공식 사진 및 로딩 실패 placeholder를 사용한다.
- `planflow.js`, `studio.css`, `redesign.css`: 품목 칩은 펼쳐 고르고 검색창과 함께 목록 위에 고정한다. 목록은 패널의 스크롤을 사용하고 이후 설계 단계까지 접근 가능하다. 하우니 카드에만 기존 전체 폭 primary 스타일의 예외를 두었다. 중앙 3D 영역의 레이아웃은 바꾸지 않았다.
- 서비스워커 `lgb-shell-v383`.

## 실제 브라우저 확인

| 항목 | 결과 |
|---|---|
| 새로고침 → 하우니 → 직접 모델 선택 | 실제 개발 웹과 API로 확인. 채팅/모델 선택 동작 유지 |
| DUE6 검색 목록 → DUE6BGE 사진 상세 → 닫기 | 품목 dishwasher, 검색어 DUE6, 패널 scrollTop 1231 동일. 사진 버튼으로 포커스 복귀. 상세만 열었을 때 선택 수량 동일 |
| 목록에서 명시적 추가 | 기존 정수기 1대·건조기 2대 유지, DUE6BGE 1대만 추가. 전후 서버 프로젝트 GET 응답 SHA-256 동일(실제 배치·저장본 불변) |
| 넓은 화면 | 1440×1000. 중앙 3D canvas 폭 660px로 수정 전후 동일. 사진 80×80, 추가 버튼 80×36 |
| 좁은 화면 | 390×844. 사진 76×76, 가로 넘침 없음. 패널 내부의 추가 세로 스크롤 소유자 0. 목록 아래 `미리보기 만들기`에 접근 |
| 이미지 요청 실패 | DUE6BGE 공식 이미지 요청을 검수 탭에서 차단. 목록·상세 모두 placeholder. 차단 해제 후 정상 로딩. 실패/정상 모두 카드 343×207.5px, 버튼 상대 위치·크기 동일 |
| 품목 변경·모델번호 검색 | 식기세척기 → 인덕션, BEI3QK 검색으로 등록 순서의 두 SKU 표시. 제품명으로 상세를 열어도 선택 안 함 |
| 최종 새로고침 | 캐시 v383, 기존 3대 + DUE6BGE 1대 초안 유지. 정상 사진 목록 재진입. 모델명 왼쪽 정렬·80px 추가 버튼·180px 포커스 스크롤 여백 확인 |

## 제품·색상 확인

공식 이미지가 실제 로딩됐고 자연 크기 1000×1000, `object-fit:contain`을 확인했다. 아래 제품 사진과 카드의 색상 표기를 화면에서 대조했다.

- G646SVV031: 실버 / G646GQQ031: 에센스화이트. 650 L·4도어·914×1860×709mm.
- DUE6BGE: 네이처 베이지 / DUE6GLE: 솔리드그린. 빌트인·14인용·598×815×567mm. 목록의 DUE6EWL2E 에센스화이트도 확인.
- BEI3QKBLOE: 화이트/미스트 베이지 조작부 / BEI3QKHLOE: 화이트/미스트 에센스 화이트 조작부. 580×59×520mm. 전자는 등록 제품명의 3구를 표시한다. 후자는 카탈로그에 화구 수가 없어 추정하지 않는다.
- FQ18GV3EK2: 공식 사진 미등록 → 이미지 준비 중. 판매 불가 상태의 기존 추가 제한 유지.
- 공식 사진 URL은 전체 카탈로그 1258 SKU 중 412개 등록돼 있다. 미등록 SKU나 원격 이미지 장애는 placeholder로 남으며 외부 사진 전체의 지속적인 가용성을 보장하지 않는다.

## 테스트·리뷰

- TDD RED `49dbd2fb`: 웹 4개와 Python 1개에서 미구현 사진/spec/toolbar 연결 실패 확인.
- GREEN `541f224e`: 동일 테스트 5개 통과, 관련 웹 33개 통과. 추가 상세 복귀 테스트 포함 35개 통과.
- 전체 웹: 1719 통과, 4 skip (1723개).
- `catalogconversation.js` coverage: line 100%, branch 87.67%, function 88.24%.
- 전체 Python `uv run --no-sync pytest --all`: 6648 통과, 12 skip, 3 xfail (1189.10초). 테스트 시작 뒤 Python/JS 기능 코드는 동일하며, 이후 변경은 실제 화면에서 보정한 CSS/캐시 버전과 문서뿐이다.
- `git diff --check` 통과. Ruff는 환경에 설치되지 않아 실행하지 못했다.
- 코드 그래프 갱신(19444 nodes/46982 edges), 읽기 전용 별도 리뷰에서 추가 결함 없음.
- 사용 스킬: ECC `tdd-workflow`, `verification-loop`, `ego-browser`.

## 로컬 증거

검수 폴더 `work/hauni-photo-cards-20261216`은 앱 정적 폴더·Git에 넣지 않았다.

- `before.png`, `01-list.png` → `02-detail.png` → `03-added.png`
- 6개 색상 SKU와 FQ18GV3EK2 화면, `product-verification.json`
- `browser-baseline.json` / `browser-added.json`, `narrow-verification.json`, `narrow-browse.json`
- `narrow-image-error.png`, `narrow-detail-error.png`, `narrow-loaded.png`, `narrow-later-steps.png`
- `web-tests.log`, `python-all.log`, `coverage.log`, `graphify.log`

## 2026-12-17 머지 전 통합 검수

최신 `jaegon`의 편집기 탭·벽지·맞춤장 실측을 통합했다. 가전 추천을 열 때 기존 가전 탭을 표시한 후 대표 카드로 이동한다. 카탈로그 API에서 정확 모델 검색과 품목 정보, 배치 이격 데이터를 함께 유지했다. 캐시 `lgb-shell-v409`.

- `aa4fc5b1`의 Python 7,385건 전수 실행(16묶음)에서 **7,370 통과, 12 skip, 3 xfail**. 실패·누락 0.
- 이후 기준 `9841beed`를 합친 `be869295`의 벽지·맞춤장·하우니·편집기 관련 Python **222 통과**. 최종 전체 웹 **1,849 통과, 4 skip**. diff 및 graphify 갱신 완료.
- 로컬 근거는 `python-pr253-merge/summary.json`, `pr253-python-latest.log`, `pr253-web-latest.log`와 가전 탭 열기 실패 회귀 `pr253-tab-red.log`.

사용 스킬은 ECC `git-workflow`, `verification-loop`. [PR #253](https://github.com/2Jaegon/LG_HouseTwin/pull/253)의 일반 머지는 사용자가 승인했다.
