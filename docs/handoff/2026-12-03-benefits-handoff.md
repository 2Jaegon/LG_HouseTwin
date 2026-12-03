# 할인 혜택 기능 구현 현황 및 고도화 로드맵 (인수인계 문서)

> 작성일: 2026-12-03  
> 대상: **다른 Chat / 작업자가 이어서 할인 혜택 수집·계산·UI의 완성도를 높이기 위한 인수인계 문서**  
> 주의: 이 문서는 시연 전용 프로토타입(`LG_HouseTwin` + `LG_benefits`)의 현재 상태와 검증된 수치만 기록하며, `.env` 시크릿 값은 포함하지 않습니다.

---

## 1. 작업 환경 및 실행 명령 요약

### 1.1 프로젝트 경로
| 프로젝트 | 절대 경로 | 상태 / 역할 |
|---|---|---|
| **LG_HouseTwin** | `c:\Users\aicam\Desktop\수업_AX_W\3차_프로젝트\3차_개발특강\LG_HouseTwin` | Git 브랜치 `jaegon` / FastAPI + 정적 SPA(`http://localhost:8000`) |
| **LG_benefits** | `C:\Users\aicam\Desktop\수업_AX_W\3차_프로젝트\LG_benefits` | Git 없음 / Docker (`lgb-postgres`, `lgb-browserless`, `lgb-autoheal`, `n8n` `http://127.0.0.1:5678`) |

### 1.2 핵심 연동 엔드포인트 & 리소스
- **LG_HouseTwin 웹/API**: `http://localhost:8000/` (혜택 계산 API: `POST` / `GET /api/projects/{pid}/benefits/estimate`)
- **LG_HouseTwin 기본 데이터 소스 — Google Sheets (`LG_benefit`, 방식 B)**:
  - 시트 URL: `https://docs.google.com/spreadsheets/d/1SN7HlkQ7YSH03bCvZpUer67uXYngA7otWIDrjABBJgo/edit` (8개 탭 자동 동기화)
  - `LGB_SOURCE=sheets` + `LGB_SHEETS_ID=1SN7HlkQ7YSH03bCvZpUer67uXYngA7otWIDrjABBJgo` (`export?format=xlsx` 단일 요청으로 8개 탭 무손실 읽기, 약 `1.8초`)
- **(선택) LG_benefits 로컬 서버 (`LGB_SOURCE=api` 전환 시)**:
  - 상태 페이지: `http://localhost:5678/webhook/lgb-review-list`
  - Export API: `GET http://127.0.0.1:5678/webhook/lgb-benefits?include=products,models` (헤더 `X-LGB-Key`)
  - 시트 수동 동기화 트리거: `GET http://127.0.0.1:5678/webhook/lgb-run?job=sheets[&force=1]`

### 1.3 자주 쓰는 실행·테스트 명령어 (Windows PowerShell)
> PowerShell에서는 명령 연결 시 `&&` 대신 `;`를 사용하고, `pytest`는 Windows 임시 디렉토리 권한 충돌을 피하기 위해 `--basetemp` 지정을 권장합니다.

```powershell
# LG_HouseTwin 서버 실행
uv run lgb-api

# LG_HouseTwin 할인 혜택 단위·통합 테스트 (37개)
uv run pytest tests/unit/test_benefits.py tests/integration/test_benefits_api.py --basetemp="C:\Users\aicam\.gemini\antigravity\brain\498760ad-9957-44e7-9415-915d468f0713\scratch\pytest_tmp"

# LG_HouseTwin 웹 UI 순수 모듈 테스트 (9개)
node --test tests/web/benefits.test.mjs
```

```powershell
# LG_benefits (C:\Users\aicam\Desktop\수업_AX_W\3차_프로젝트\LG_benefits 에서 실행)
npx vitest run tests/lib.test.ts tests/export.test.ts tests/export-sheets.test.ts tests/workflows.test.ts
npm run build
npm run deploy
node n8n/tools/export-sheets.mjs
```

### 1.4 다른 PC에서 `LG_HouseTwin`만 개발하기 (Google Sheets 방식 B 완료)
- **이제 `LG_HouseTwin`은 기본적으로 Google Sheets(`LG_benefit`)를 직접 읽습니다(방식 B).**
- 따라서 수집용 PC(Docker + n8n + Browserless)가 계속 켜져 있고 구글 시트 자동 동기화만 돌고 있으면, 다른 PC에서는 `LG_benefits`나 네트워크 터널링 없이 `LG_HouseTwin`만 클론해 바로 개발·테스트할 수 있습니다.
- 다른 PC의 `LG_HouseTwin/.env`에 아래 2줄만 넣으면 즉시 동작합니다 (시트 공유 권한: **"링크가 있는 모든 사용자: 뷰어"** 필요):
  ```dotenv
  LGB_SOURCE=sheets
  LGB_SHEETS_ID=1SN7HlkQ7YSH03bCvZpUer67uXYngA7otWIDrjABBJgo
  ```
- **참고 (왜 `gviz CSV` 대신 `export?format=xlsx`를 썼는가)**:
  - `gviz/tq?tqx=out:csv`는 혼합 타입 열(`요약_현황`의 `값` 열)을 숫자형으로 강제 변환하면서 `기준시각(KST)`과 `수집상태` 문자열을 빈 값으로 날립니다.
  - 반면 `/export?format=xlsx`는 단일 HTTP 요청(`~1.2s`)으로 8개 탭 전체를 데이터 손실 없이 내려받고, Python 표준 라이브러리(`zipfile` + `xml.etree.ElementTree`)만으로 외부 패키지 없이 파싱됩니다.
- 기존 n8n 웹훅 방식이 필요할 때는 `.env`에서 `LGB_SOURCE=api`로 바꾸면 언제든 복귀할 수 있습니다.

---

## 2. 전체 아키텍처

```mermaid
flowchart LR
  LGE["LGE.COM 기획전 · 상품 상세(PDP)"] -->|"Browserless + n8n (수집 PC)"| EXT["benefit-lib.cjs 규칙 추출 · LLM 검증"]
  EXT --> PG[("Postgres lgb 스키마")]
  PG -->|"Apps Script Webhook (자동 / 1시간 주기)"| GS["Google Sheets LG_benefit (8개 탭)"]
  GS -->|"export?format=xlsx (방식 B 기본, 1.8s)"| CLI["LgbClient (cache TTL 600s, timeout 15s)"]
  PG -.->|"선택: LGB_SOURCE=api"| CLI
  CLI --> CALC["recommender/benefits.py estimate_benefits"]
  CAT["data/catalog/products.json (1,240 SKUs)"] --> SVC["core/service.py Service.estimate_benefits"]
  SVC --> CALC
  CALC --> API["FastAPI main.py /benefits/estimate"]
  API --> UI["apps/web/js/benefits.js + remodel.js"]
```

---

## 3. 현재까지 구현된 내용 (As-Is)

### 3.1 `LG_benefits` 수집 · 검증 · 시트 동기화
- **Google Sheets 8탭 자동 정규화 동기화**:
  - `db/032_sheets_sync.sql`, `n8n/tools/sheets-apps-script.gs`, `n8n/tools/export-sheets.mjs`, `n8n/entries.js`, `n8n/build.mjs`, `n8n/deploy.mjs`, `docs/sheets-integration.md`
  - 8개 탭 구성: `AI_안내`, `요약_현황`, `혜택_마스터`, `카드_결제조건`, `혜택_대상모델`, `상품_카탈로그`, `번들_짝제품`, `모델_결제혜택`
  - 데이터 변경(`Apply result`, `Apply self-verification`) 후 자동 트리거 + 매시 정각(`0 * * * *`) + 웹훅 수동 실행 지원.
- **수집 정확도 및 기간·대상 가전 보강 (`n8n/lib/benefit-lib.cjs`, `n8n/tools/backfill-periods.mjs`)**:
  - `sanitizeBenefitTitle`: `(숨은 탭)`/`[숨은 탭]` 접두어 제거 (`SYSTEM_PROMPT` 규칙 `4-11` 반영).
  - `extractPagePeriod` & `PERIOD` 정규식 확장 + `parseCardBenefits`/`eventBlockItems` 페이지 공통 기간 폴백 (기간 보유 혜택 `100 → 180건`).
  - `confirmTargets`: `정수기 구독` 등 혼합 페이지에서 `ALL(전 제품)` 누수 차단 및 `WATER_PURIFIER` 범위 제한.
  - `benefitKey` 할인율 정규화, `compactExport` 최적 기간(`from`+`until`) 우선 선택, `parseModelsFromText` 가격 라벨 필터, `buildNormalizedTables`의 불필요한 `"전 제품"` 제거.
- **모델별 결제혜택 테이블 추가 및 API 복구 (`db/037_model_payment_benefits.sql`)**:
  - `n8n/build.mjs`의 `PRODUCTS_JSON` 쿼리가 참조하던 `lgb.model_payment_benefits` 테이블을 생성하고 `docker/local-n8n.compose.yml` 및 `docker-compose.yml`에 마운트해 `/webhook/lgb-benefits?include=products,models` `200 OK` 및 `products[].payment_benefits` 응답 복구.
- **2026-12-03 기준 라이브 DB 현황**:
  - `lgb.published_benefits`: **285건** (간결 Export 약 **151건**)
  - `lgb.products_latest`: **766건** (`flags.combo = true` **352건** / HouseTwin 카탈로그 겹침 **201건**, `bundle_discount_amount > 0` **85건**, `card_discount_amount > 0` **409건** 모두 대표 `card_name='신한'`)
  - `lgb.model_payment_benefits`: **78개** 모델 (HouseTwin 카탈로그 겹침 **51개**, `page_products` 내 PDP URL 보유 HouseTwin 모델 **430개**)
  - `lgb.bundle_pairs`: DB 누적 **205쌍**, 최근 2일 필터 Export **23쌍** (양쪽 모두 HouseTwin 카탈로그 포함 **8쌍**)
  - `lgb.url_queue`: 총 **267개** (`lge_pdp` **111건** `done`)

### 3.2 `LG_HouseTwin` 백엔드 · 계산기 (`benefits.py`, `service.py`, `main.py`)
변경 파일: `services/recommender/recommender/benefits.py`, `services/core/core/service.py`, `services/api/api/main.py`, `.env.example`, `.env`

1. **결정적 최대 할인 조합 계산기**:
   - 상품 공식 쿠폰 + 단일 최대 카드/간편결제 + 모델별 겹치지 않는 비-중복/중복 가능 프로모션을 bitmask/DFS(`_select_group_benefits`)로 최적화 (LLM 추측 없음).
   - 확정 구간표(`bundle_rules`)가 있는 다품목 혜택만 `_eval_bundle_benefit`으로 직접 차감하고, `최대 625만 캐시백` 같은 상한형 다품목이 2개 장바구니를 `0원`으로 깎지 않도록 `_conditional_reason`에서 안전하게 `needs_check_benefits`(`is_max_cap=True`)로 분리.
   - `QUIZ` / `퀴즈` 제목 키워드를 `CONDITIONAL_TITLE_KEYWORDS`에 추가해 `QUIZ 최대 50만P` 이벤트가 즉시 할인으로 합산되는 현상 차단.
2. **카드 할인 공정화 · 제휴카드 분리 · 멀티카드(`payment_benefits`) 연동**:
   - `normalize_issuer` 확장: `"LGE.COM 신한카드"`→`신한`, `"하나Pay카드"`→`하나`, `"현대카드M"`→`현대`, `"Trip to 로카 롯데카드"`→`롯데`, `"비씨카드"`→`BC`.
   - `_extract_all_issuers` / `_issuers_from_card`: `"카카오페이 X 비씨카드"` 등 복합 카드명에서 `["BC", "카카오페이"]`를 모두 추출해 양쪽 필터 모두 매칭.
   - `preferred_card_issuer="NONE"`(`카드 할인 미적용`) 모드 지원: 모든 카드 후보(`official_cards`, `payment_benefits`, `b.get("cards")`)를 제외하고 상품 쿠폰·번들 기준으로만 계산.
   - `include_affiliate_cards` 파라미터 추가 (API 기본값 `True`로 하위 호환 유지, 웹 UI 기본값 `false`):
     - `_is_affiliate_card_offer`: `kind="제휴카드"`, `new_customer_only=true`, `prev_month_spend > 0`, 또는 `플러스 서비스`/`Trip to 로카`/`현대카드M`/`제휴카드`/`특별 캐시백` 등을 판별.
     - `include_affiliate_cards=False`일 때는 제휴카드 특가를 일반 카드 경쟁에서 제외하고 `needs_check_benefits`에 `"제휴카드 전용 특가 (제휴카드 포함 선택 시 반영)"`(`is_affiliate_card=True`)로 안내.
   - `products[].payment_benefits.rows` 우선 평가:
     - PDP 결제혜택 표가 수집된 모델은 대표 카드(`신한 7%`) 1개에만 의존하지 않고 `결제일 할인 7%`(신한·현대·KB국민·롯데·우리 동률 병합), `제휴카드 10%`, `간편결제 8%/1%`까지 모델 간 금액을 합산해 `min_spend`/`cap`을 판정 (`card_discount_amount == 0` 모델은 제외 유지).
     - `특별 캐시백`(예: `현대카드M 최대 30만원 + 30만 M포인트`) 등 비정량 행은 중복 제거해 확인 필요로 안내.
3. **다품목 할인 노출 · 매칭 강화**:
   - `_is_multi_item_benefit`: 비구독(`구독` 제외) 다품목·패키지·단짝 가전 혜택 판별.
   - 기획전 모델 목록(`sources[].models`)이 채워져 있어도 `_is_multi_item_benefit`이 `True`이면 대상 제품군(`sources[].products`) 및 전 제품 폴백을 허용해 카탈로그 외곽 모델(`G646GBB031+Z386GBB281+DUE6BGE` 등)에서도 다품목 혜택이 누락되지 않도록 개선.
   - `per_model[]`에 `is_multi_item_eligible`(`flags.combo`) 및 `bundle_discount_amount` 추가.
   - `bundle_alternative`: `단짝 번들가` 쌍이 존재하지만 `개별 쿠폰+카드`가 더 커서 미적용된 경우 `diff_vs_best`와 함께 비교 옵션으로 반환.
   - 신규 응답 필드 `selected_card_summary`, `multi_item_summary`(`distinct_model_count`, `distinct_product_groups`, `combo_eligible_models`, `applied_multi_benefits`, `available_multi_benefits`, `note` — 동일 제품군 제외 및 간편결제 다품목 캐시백 제외 경고 포함).
   - **Google Sheets 직접 읽기 어댑터 (방식 B + Red-Team 보안·파싱 하드닝)**:
     - `parse_xlsx_sheets` / `_read_xml_bounded` / `build_snapshot_from_sheets`: 표준 라이브러리만으로 `LG_benefit` `.xlsx`를 단일 요청(`~1.8초`)으로 파싱해 7개 데이터 탭(`요약_현황`·`혜택_마스터`·`카드_결제조건`·`혜택_대상모델`·`상품_카탈로그`·`번들_짝제품`·`모델_결제혜택`)을 `schema_version 2` 스냅샷으로 조립.
     - 보안·방어: `STORED`/`DEFLATED` 압축만 허용, XML(`30MB`)·전체 압축해제(`50MB`)·멤버(`100`)·시트(`32`)·행(`50,000`)·열(`256`) 상한, DTD/`<!ENTITY>` 및 외부 관계(`TargetMode="External"`)·중복 타겟 차단, `safe_http_url`·`_is_allowed_sheets_url`(`_ALLOWED_SHEETS_HOST_RE`: `docs.google.com`, `doc-*.docs.googleusercontent.com`, `lh*.googleusercontent.com`)·`_GoogleSheetsRedirectHandler(max_redirections=4, max_repeats=2)`로 SSRF/비공개 로그인 리다이렉트 차단.
     - 파싱·데이터 무결성: `NaN`/`Inf`·음수·과대 수치 차단, Excel 직렬 날짜(`floor` + 범위 검증)·미파싱 KST 날짜 fallback 만료 오판 방지, `_ISSUER_TEXT_PATTERNS` 분리로 일반 문장 오탐 차단, 다구간 `card_name` 교차오염 격리, `(source, sheets_id, base)` 캐시 키 및 비정상/빈 시트 응답 시 직전 정상 스냅샷 SWR 폴백 유지.
   - `LgbClient`: `LGB_SOURCE=sheets` / `LGB_SHEETS_ID` 기본 지원 + `LGB_SOURCE=api` 호환 유지 (`base_url` 직접 전달 테스트 무영향).
4. **타임아웃 조정**: `.env` 및 `.env.example`의 `LGB_TIMEOUT_S`를 `5` → `15`로 상향하고 `LGB_SOURCE=sheets`, `LGB_SHEETS_ID` 항목 추가.
5. **중복 불가 · 조건부 혜택 판정 원칙 및 한계 (보수적 계산 전략)**:
   - **자동 반영·분리**: `중복_규칙` 문구의 `"불가·제외·없음·안됨·제한·미적용"` 확인 및 `"중복 가능/허용"` 미명시 시 기본 비-중복(`_allows_stacking`); `_select_group_benefits`에서 카드 1건 제한 + 모델별 비-중복 조합 최적화 + 탈락 후보 `"중복 적용 여부 확인 필요"` 하단 분리; 공식 상품 쿠폰 차감 후 잔여가(`post_coupon_by_idx`)에 카드 할인율 순차 적용; 단짝 번들가 vs 개별 쿠폰+카드 비교 후 유리한 한쪽만 반영(번들 시 쿠폰·카드 재확인 안내); 구독·응모·추첨·리뷰·교체보상·웨딩·신혼·첫구매·임직원·복지·퀴즈·무이자·구간표 없는 `'최대 ~원'` 다품목은 예상가 미반영(`_conditional_reason`); 제휴카드 특가는 기본 OFF(토글 ON 시만 반영); 기간 만료·`min_spend`/`cap`·`min_items`/`required_products`·동일 제품군 제외·간편결제 다품목 캐시백 제외 경고 처리.
   - **자동 판별 한계**: 사용자 개인 자격(법인·체크·기프트카드, 전월 실적·신규 발급·플러스 서비스 가입·보유 쿠폰 여부), `card_detail.excludes` 및 기획전 원문의 비정형 자연어 유의사항(선착순 예산 소진, 특정 경유 채널 제한, 행사 간 예외적 중복 불가), 구간표 없는 다품목·번들+카드 중복 지급 여부 → 하단 `"결제 시점의 LGE.COM·카드사 안내가 우선합니다."` 및 `출처 ↗` 링크로 보완.

### 3.3 `LG_HouseTwin` 웹 UI (`apps/web/js/benefits.js`, `remodel.js`, `studio.css`)
- **카드 필터 & 제휴카드 토글**:
  - `BENEFIT_ISSUERS` / `BENEFIT_ISSUER_OPTIONS` 14종: `"전체 (최대 할인 카드 자동)"`, `"카드 할인 미적용"`, `신한`, `삼성`, `현대`, `KB국민`, `롯데`, `하나`, `우리`, `NH농협`, `BC`, `카카오페이`, `네이버페이`, `토스페이`.
  - `#benefitAffiliate`(`제휴카드 특가 포함`, 기본 체크 해제 / `"카드 할인 미적용"` 선택 시 `disabled`).
  - `.benefit-card-status` 1줄 요약 (자동/선택 카드명·발급사·할인액, 카드 미적용, 또는 `단짝 번들가 우선 적용`) 및 `.benefit-badge.aff`(`제휴카드`) 배지.
- **상시 노출 다품목 패널 (`.benefit-multi`)**:
  - 2개 이상 배치 시 접힌 `<details class="benefit-check">` 밖에 **`다품목 추가 혜택 안내`**를 바로 표시.
  - `N개 제품군` / `동일 제품군` 칩, `다품목할인 대상 M개` 칩, 주의 안내(`note`), `비교 옵션 · 단짝 번들가` 카드(`bundle_alternative`), 대표 다품목 혜택 최대 4건 렌더링(하단 `.benefit-check`와 ID 중복 제거).
  - `제품별 예상가 내역`에 `· 다품목대상` 표시, `remodel.js` 혜택 캐시 키에 `includeAffiliate` 반영 및 `fW`/`fH`/`sortBy` null guard 추가.
- **Red-Team UI/UX · 안정성 하드닝 (2026-12-03 완료)**:
  - `benefits.js`: `inFlightBenefits` 중복 POST 방지 및 20개 초과 모델 422 방지(`remodel.js`), 조회 실패 시 컨트롤·`#benefitRetry` 유지, `NONE` 선택 시 `#benefitAffiliate` 체크 해제+비활성(`studio.css` disabled 스타일 추가), `benefitsBarHtml` `warn` 배지 우선·카탈로그 가격 역전 시 `"LGE.COM 혜택가 확인 필요"` 안내, `Number.isFinite`/`0원` 가드, 외부 링크 `rel="noopener noreferrer"` 적용.
  - `remodel.js`: 포인터 핸들러 TDZ(`runEd`/`ghost`/`follow`/`armedRouter`/`wallMatPick`/`armedStart`) 선선언 및 `#resetFilter`/`#applyFilter` null 가드(`ConsoleErrors` 0건), `disabled=true` 직전 포커스 캡처·`<details open>` 유지·전역 `onKey` `Escape` 닫힘, `openDetail`/`renderInspector` 카드 조건 공유 및 주문 시트 변경 시 배치 인스펙터 동기화.

### 3.4 검증 완료 내역
- **LG_HouseTwin Python 테스트 (`37/37 PASS`)**: `tests/unit/test_benefits.py` (32개 — Red-Team XLSX DoS/DTD/zip-bomb·SSRF·파싱/정합성 회귀 3건 포함) + `tests/integration/test_benefits_api.py` (5개)
- **LG_HouseTwin Web UI 테스트 (`9/9 PASS`)**: `tests/web/benefits.test.mjs` (Red-Team 실패 컨트롤·재시도 보존, `NONE` 해제+비활성, `warn`/카탈로그역전/`0원`·`NaN` 방어 회귀 1건 포함) + `node --check` 구문 검사 통과
- **LG_benefits Vitest (`169/169 PASS`)**: `lib.test.ts`, `export.test.ts`, `export-sheets.test.ts`, `workflows.test.ts`
- **라이브 Google Sheets(`1.77s`) & 웹훅 결과 전수 일치 검증**:
  - Red-Team 패치 후 카탈로그 전수 대조: `1,240 SKU × 4모드(자동/제휴ON/현대/카카오페이) = 4,960건 -> 0 diffs` (`Sheets benefits=154, products=764, bundles=177` vs `API benefits=154, products=766, bundles=177`).
  - 라이브 시트 스냅샷: `benefits=154`, `products=764`, `bundle_pairs=177`, `payment_benefits 보유 모델=81` (`generated_at=2026-12-03T10:00:00+09:00`).
  - `G646GBB031 + Z386GBB281 + DUE6BGE`: 다품목 혜택 `0건 → 4건` 정상 노출.
  - `D646MEE021` 단품(`3,170,000원`): `NONE` `2,853,000원` / `신한·현대·KB국민·롯데·우리` 모두 동일 `2,653,290원 (-7%)` / `카카오페이` `2,624,760원 (-8%)` / `토스페이` `2,833,000원 (-1%)` / 제휴카드 ON `2,567,700원 (-10%)`.
  - `Z326GB3 + BEF3AMB4E`: `BC`·`카카오페이` 양쪽 모두 `3,220,000원` (`-8%`), `신한·현대` `3,255,000원` (`-7%`), 제휴카드 ON `3,150,000원` (`-10%`).
- **브라우저 UI (`http://localhost:8000/`)**:
  - 초기 검증(`D646MEE021 + Z386MEE221`): 드롭다운 14개 옵션, `제휴카드 특가 포함` OFF(`4,363,560원`) vs ON(`4,268,700원`) 전환, `제휴카드` 배지, 접힌 상태에서의 `.benefit-multi` 패널·`단짝 번들가` 비교 옵션 동작 확인 (`final_step_180.png`).
  - Red-Team 패치 후 재검증(`G646GBB031 + Z386GBB281`): 콘솔 에러 **0건**(`armedRouter` TDZ·`resetFilter` 해소), `NONE` 선택 시 `#benefitAffiliate` `disabled+unchecked`, `현대`·`신한` + 제휴 ON/OFF 비동기 갱신 후 포커스 유지, `<details class="benefit-per-model">` 펼침 유지, `Escape` 닫힘, `#orderTotal`(`6,805,000원 (-295,000원)`) 및 `Z386GBB281` 상세(`.compact-benefit` `2,655,000원 (-295,000원)`) 동기화 확인 (`final_step_335.png`).

---

## 4. 현재 한계 및 알려진 이슈 (Known Gaps)

| 구분 | 현상 및 원인 | 영향 |
|---|---|---|
| **1. 다품목 정액 계산 한계** | LGE.COM 다품목 기획전(`multiple-products`, `PE01056015`)에 2·3·4품목 구간표 없이 `최대 625만`·`최대 800만P` 상한만 있어 `bundle_rules`가 비어 있음 | 일반 다품목은 `다품목 추가 혜택 안내`로 노출만 하고 상단 예상가 직접 차감은 `단짝 번들가`·확정 `bundle_rules`에 한정 |
| **2. PDP 결제혜택·번들 커버리지** | `enqueue_bundle_pdps()`가 `bundle_discount_amount > 0`인 상품만 `lge_pdp` 큐에 등록 (`81`개 / HouseTwin `51`개만 `model_payment_benefits` 보유, `bundle_pairs` 카탈로그 양쪽 매칭 소수) | `payment_benefits` 미수집 모델은 여전히 대표 카드(`신한 7%`) 또는 기획전 모델 목록에만 의존 |
| **3. `LG_benefits` 시트 생산자 스키마 미포함 열** | `LG_benefits`의 `buildNormalizedTables`가 `상품_카탈로그`에 `다품목대상(flags.combo)`, `카드_결제조건`에 `카드상품명`/`신규전용`, `혜택_마스터`에 `이미지판독`/`번들규칙_JSON`을 아직 내보내지 않으며, `sheetsContentHash`에서 `모델_결제혜택` 변화가 빠져 있고 `혜택_대상모델`에 명시/추론 모델이 혼재됨 | `LG_HouseTwin` 파서는 선택 열(`카드상품명`/`신규전용`/`다품목대상`/`이미지판독`/`번들규칙_JSON`)을 이미 수용하도록 방어 구현 완료. `LG_benefits` 시트 스키마 보강 시 완전 동기화 |
| **4. 확인 필요 목록 유사 문구 중복** | `첫 구독 10만P` 계열 등 기획전마다 제목이 미세하게 다른 혜택이 `needs_check_benefits`에 4~6건 중복 노출, `PE01054009` 일부 `상시` 잔존 | 하단 접힘 목록 가독성 저하 |
| **5. 미니 혜택 카드 카드사 동기화** | **[해결됨 2026-12-03]** `openDetail`·`renderInspector`가 `benefitIssuer`·`effAff`를 공유하고, `#insp` 열림 중 카드 전환 시 `renderInspector()`로 즉시 동기화 | 배치 인스펙터와 주문 시트 카드 조건 일치 (열려 있던 `#pdModal`은 닫고 다시 열 때 최신 조건 반영) |
| **6. `LG_benefits` 미정리 테스트 1건** | `LG_benefits/tests/payment-benefits.test.ts` (기존 외부 수정분)에서 `pdp-22u401a-purchase.json` 기대 행 수(`26+4=30` vs 실제 `32`) 2개 단언 실패 | 전체 Vitest 일괄 실행 시 1개 파일 실패로 보고됨 (`lib/export/export-sheets/workflows` 4파일은 모두 통과) |
| **7. `remodel.js` 기존 콘솔 에러 2건** | **[해결됨 2026-12-03]** `runEd`/`ghost`/`follow`/`armedRouter`/`wallMatPick`/`armedStart` 상단 선선언, `await` 후 `studio.isConnected` 가드, `#resetFilter`·`#applyFilter` null 가드 적용 | 브라우저 QA에서 새로고침·3D 포인터 이동·필터 초기화 시 콘솔 에러 **0건** |
| **8. 시트 2일 freshness 차이 (`번들_짝제품`)** | `n8n` Export API는 `bundle_pairs`에 2일 필터가 있으나 Google Sheets `번들_짝제품` 탭은 동기화 시점 기준 전체 활성 쌍(`177`행)이 포함됨 (콜드 로드는 `~1.8초`로 단축) | 다른 PC에서는 캐시 만료 시 1.8초 로드 (이후 10분 캐시) |
| **9. 비정형 제외 문구(`excludes`) · 개인 자격 미파싱** | `card_detail.excludes`와 기획전 본문 자연어 유의사항(법인·체크·기프트카드 제외, 선착순 소진, 경유 채널 제한 등) 및 사용자 전월 실적·신규 여부를 자동 차감 조건으로 파싱하지 않음 | 보수적 계산(제휴카드 기본 OFF·조건부 분리)과 하단 결제 시점 고지·`출처 ↗` 링크로 안내 |

---

## 5. 완성도를 높이기 위한 고도화 로드맵 (우선순위별)

### P0. PDP 수집 커버리지 대폭 확장 (`model_payment_benefits` + `bundle_pairs`) — 체감 효과 1순위
현재 `page_products` 안에 이미 LGE.COM 상품 상세 URL(`flags->>'url'`)이 확인된 HouseTwin 카탈로그 모델만 **`430개`**(현재 수집 51개 대비 약 **8.4배**)입니다.
1. **원인**: `db/037_model_payment_benefits.sql`의 `enqueue_bundle_pdps()`가 `WHERE coalesce(bundle_discount_amount, 0) > 0` 조건으로만 `lge_pdp` 큐를 생성하기 때문에 `bundle_discount_amount`가 0/null인 냉장고·세탁기·식기세척기·조리가전 다수가 PDP 크롤링 대상에서 빠집니다.
2. **개선 방안**:
   - `page_products` 중 HouseTwin 카탈로그(`data/catalog/products.json`)와 겹치는 SKU(또는 주요 가전 카테고리)의 `/product/...`·`/refrigerators/...` 등 상대/절대 PDP URL을 우선 `url_queue (source_id='lge_pdp')`에 시드하는 마이그레이션/유틸 추가 (`next_fetch_at`을 20시간+ 분산해 부하 스파이크 방지).
   - `data/catalog/products.json` 자체의 `source_url` 중 유효한 LGE.COM PDP URL까지 `page_products`/`lge_pdp`와 연결할지 검토.
   - `n8n/build.mjs` `PRODUCTS_JSON`의 8일 freshness 조건(`m.seen_at > now() - interval '8 days'`)과 `lge_pdp` `DAILY` 스케줄이 대량 큐(430+개)를 매일 소화할 수 있는지 배치/동시성/타임아웃 확인.
3. **기대 효과**:
   - HouseTwin 배치 가전의 대부분에서 `신한·현대·KB국민·롯데·우리 7%` + `카카오페이 8%` + `토스페이 1%` + `단짝 번들가`가 균일하게 계산됨.

### P1. 다품목 혜택 정확도 · 상호 배제 안내 고도화
1. **다품목 구간표 실측 조사**:
   - LGE.COM `multiple-products` 및 `PE01056015` 페이지 본문·유의사항·이미지(`img`)에 "2품목 X만 / 3품목 Y만" 같은 확정 구간표가 존재하는지 브라우저/Browserless로 재확인 (없는 수치는 절대 지어내지 않음). 확정 표가 존재하면 `benefit-lib.cjs` + `SYSTEM_PROMPT`로 `bundle_rules` 추출 보강.
2. **`flags.combo` & 다품목 조합 조건 정교화**:
   - 현재 `per_model[].is_multi_item_eligible`과 `distinct_product_groups`는 이미 계산 중.
   - 여기에 **"간편결제 선택 시 다품목 캐시백 제외"** 경고뿐 아니라, 다품목 대상(`is_multi_item_eligible`) 모델이 `1개` 이하일 때 "대상 모델 1개 추가 시 다품목 가능" 안내 또는 간편결제 8% vs 신용카드 7% + 다품목 캐시백 가능성을 나란히 비교할 수 있도록 개선.
   - `products[].bundle_discount_amount > 0` 모델(현재 85건)이 실제 어떤 조건(단품 내장 번들 할인인지 2품목 시 추가 할인인지)인지 LGE.COM 실제 페이지와 대조 검증 후 반영.

### P2. 데이터 위생 · UI/UX 다듬기
1. **`조건부 · 확인 필요 혜택` 중복 압축 & 분류 필터**:
   - `LG_benefits`의 `KIND_WORDS` / `sameKindKey` 또는 `benefits.py` dedup 키에서 `첫 구독` + 금액(`10만P`) + 동일 채널/기간 항목의 유사 제목을 더 깔끔히 묶기.
   - UI 하단 `<details class="benefit-check">` 상단에 간단한 필터 칩(`전체 / 제휴카드 / 구독 / 이벤트·리뷰 / 무이자`) 추가.
2. **복수 발급사 정식 추출 (`LG_benefits`)**:
   - 현재 `LG_benefits/n8n/lib/benefit-lib.cjs`의 `CARD_LINE`은 `"카카오페이 X 비씨카드"`에 대해 `issuer: "BC"` 1개만 저장하고 HouseTwin의 `_extract_all_issuers`가 `["BC", "카카오페이"]`로 보완 중. `LG_benefits`에서도 다중 `card_offers` 또는 `co_issuers`를 지원할지 검토 (`tests/cards.test.ts` 깨짐 방지 주의).
3. **`LG_benefits/tests/payment-benefits.test.ts` 정리**:
   - `pdp-22u401a-purchase.json` fixture 기준 `30` vs `32` 행 불일치 원인(`freeInterest` / `easyPay` 파싱 기준) 확인 후 코드 또는 테스트 기대치 정합성 맞추기.
4. **[완료 + 추가 UX]** 미니 혜택 카드(`remodel.js`)가 `benefitIssuer`/`effAff`를 공유하고, `Escape` 닫기·비동기 포커스 보존·`<details open>` 유지·실패 시 `#benefitRetry` 보존까지 반영 완료. 추가로 열려 있는 `#pdModal`의 실시간 동기화가 필요하면 `syncViews`에서 `#pdModal` 갱신을 연동.
5. **`LG_benefits` 시트 생산자 스키마 보강 (`n8n/lib/export-sheets.cjs`)**: `sheetsContentHash`에 `모델_결제혜택` 변화 포함, `상품_카탈로그`에 `다품목대상(flags.combo)`, `카드_결제조건`에 `카드상품명`/`신규전용`, `혜택_마스터`에 `이미지판독`/`번들규칙_JSON` 추가, `혜택_대상모델`의 원천 명시 vs 추론 모델(`inferred`) 구분 내보내기(HouseTwin 파서는 이미 해당 선택 열을 안전하게 수용).
6. **주요 제외 조건(`card_detail.excludes` · 유의사항) 정형 태그 추출**: 법인·체크카드 제외, 선착순 예산 소진, 특정 경유 채널 제한 등 자주 나오는 제외 문구를 태그·배지로 요약해 조건 인지를 강화.

### P3. 성능 · MCP 도구 · Git 커밋 정리
1. **스냅샷 워밍업 & `LG_HouseTwin` 시트 파서 보안·안정화(적용 완료)**:
   - `lgb-api` 기동 직후 백그라운드로 `benefit_client.get_snapshot()` 1회 워밍업으로 첫 요청 ~1.8초 대기 제거(후속 과제).
   - Red-Team 점검에서 도출된 XLSX Zip-bomb/DTD/DoS 방어, `NaN`/`Inf`·음수 차단, `safe_http_url`·`_is_allowed_sheets_url` 리다이렉트 SSRF 방어, `_ISSUER_TEXT_PATTERNS` 오매칭 분리, 다구간 `card_name` 교차오염 차단, SWR 스냅샷 폴백은 `benefits.py`에 반영 및 회귀 테스트 완료.
2. **MCP 서버 연계 (`services/mcp-server`)**:
   - 프로젝트 혜택 조회/추정 MCP 도구가 필요하거나 스키마가 있다면 `preferred_card_issuer`, `include_affiliate_cards`, `selected_card_summary`, `multi_item_summary` 노출 + Claude Code·Codex 양쪽 호출 테스트.
3. **변경사항 커밋 유지**:
   - `LG_HouseTwin` `jaegon` 브랜치 커밋 `d7b126f` 기준 Google Sheets 방식 B 연동, Red-Team 백엔드/UI 하드닝, 브라우저 QA(콘솔 에러 0건)까지 반영·업로드 완료(`.env`는 `.gitignore`로 제외). 이후 작업도 기능별 테스트 통과 확인 후 커밋 권장.

---

## 6. 다음 Chat 작업 시 반드시 지킬 규칙 & 함정

1. **카탈로그·혜택 수치 하드코딩/추측 금지**: LGE.COM 원문과 DB에서 확인되지 않은 할인 금액·구간·기간을 임의로 채우지 않는다. 계산은 반드시 Python/JS 코드에서만 수행.
2. **TDD 준수**: `services/recommender`나 `converter` 변경은 반드시 **실패하는 테스트 먼저 작성(RED) → 구현(GREEN) → 정리(REFACTOR)**.
3. **기존 비-다품목 모델 스코핑 회귀 주의**: `benefits.py`에서 `if src.get("models") and not is_multi: continue` 조건을 함부로 풀면 `explicit_other_ref` 테스트가 깨진다 (`is_multi`에만 카테고리 폴백 허용).
4. **n8n 워크플로우 직접 편집 금지**: `LG_benefits/n8n/workflows/*.json`은 직접 고치지 말고 `n8n/lib/benefit-lib.cjs` / `n8n/entries.js` / `n8n/build.mjs` 수정 후 `npm run build` 및 `npm run deploy` 실행.
5. **보존해야 할 LG_benefits DB 정책**: `db/035_products_latest_priced.sql` 및 `db/036_pdp_daily.sql` (번들 짝 2일 freshness 정책)는 되돌리지 않는다.
6. **보안**: `.env` 파일의 `LGB_API_KEY`, DB 비밀번호, OpenAI 키, Apps Script 토큰을 문서·로그·API 에러 문구에 절대 출력하지 않는다.

---

## 7. 새 Chat 시작용 이어받기 프롬프트 (복사-붙여넣기용)

```text
@docs/handoff/2026-12-03-benefits-handoff.md 문서를 먼저 읽고 전체 맥락을 파악해줘.
현재 LG_HouseTwin(jaegon 브랜치 d7b126f 이후)은 Google Sheets(LG_benefit, 방식 B)에서 할인 혜택을 직접 읽고, Red-Team 보안·파싱·UI/포커스 하드닝 및 중복 불가/조건부 혜택 분리 고지까지 반영된 상태야.
우선 기존 테스트(pytest unit/integration 37개, node benefits.test.mjs 9개)가 정상인지 확인한 뒤,
문서 §5 로드맵의 P0(HouseTwin 카탈로그 430개 SKU의 LG_benefits PDP 결제혜택·단짝번들 커버리지 확장), P1(다품목·제외 조건 정교화), P2(`LG_benefits` 시트 생산자 스키마 보강) 중 우선순위를 맞춰 설계·구현해줘.
```
