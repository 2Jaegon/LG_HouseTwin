# LG 가전 할인혜택 수집 — n8n 최적 구성안 (v1)

- 작성일: 2026-11-22
- 입력: `lg_n8n.md` (v2.0 명세서)
- 목표: 기간별로 바뀌는 혜택 + 카드 혜택을 **틀리지 않게** 수집하고, 사용자에게 "지금 이 제품을 이 경로·이 카드로 사면 최종 얼마"까지 계산해 주는 것
- 구현: [README](../README.md) (DB 스키마, n8n 워크플로우 7개, 기간별 카드 순위 API). 구현 과정에서 WF-5 Publish 는 DB 뷰 `lgb.published_benefits` 로 대체했고, WF-6 으로 카드 순위 API 를 추가했다.
- **2026-11-30 범위 축소**: 이 프로젝트는 수집·검증만 한다. 가격 계산·카드 순위·추천, 사람 검토(WF-4 승인 버튼) 는 뺐고 받는 서비스가 맡는다. 아래는 초기 설계 기록이다 — 현재 구성은 README.

---

## 0. 결론 요약 (먼저 읽기)

1. **한 개의 거대 워크플로우가 아니라 7개 워크플로우로 쪼갠다.** 발견(Discovery) → 추출(Extract) → 검증(Verify) → 검토(Review) → 게시(Publish)를 Postgres 큐로 잇는다. 한 단계가 깨져도 나머지는 돈다.
2. **혜택을 "프로그램"과 "회차(버전)"로 나눠 저장한다.** "LGE.COM 카드 7% 청구할인"은 프로그램(거의 안 바뀜), "11월 1~30일, 50만 원 이상, 최대 100만 원"은 회차. 덮어쓰지 않고 기간이 있는 버전을 쌓는다 → 기간별 혜택 변화 문제가 자연스럽게 해결된다.
3. **카드 혜택은 텍스트가 아니라 "규칙 데이터"로 저장하고, 최적 카드는 코드가 계산한다.** LLM은 조건을 뽑아내기만 하고, "이 카드를 새로 만들면 순이익이 얼마인가"(할인 − 연회비 − 실적 부담)는 계산 엔진이 한다. LLM에게 계산을 시키지 않는다.
4. **중복 적용(스택킹)도 규칙 데이터 + 코드.** `stack_group`, `exclusive_with`로 모델링하고 조합을 코드가 고른다.
5. **LLM 추출값은 원문 인용(evidence)이 페이지에 실제로 있는지 코드로 확인한 뒤에만 통과.** 환각 방지의 핵심 게이트.
6. **사람 검토는 '변경된 것'에만.** 신규·금액 변경·비공식 출처는 `NEEDS_REVIEW`로 Slack/Telegram 승인 버튼, 내용이 같으면 자동 갱신(`last_verified_at`만 업데이트).
7. **LGE.COM은 DOM보다 내부 XHR(JSON) 응답을 먼저 노린다.** Playwright로 페이지를 열 때 네트워크 응답을 가로채면 배너 이미지 OCR보다 훨씬 안정적이다. 이미지 전용 혜택만 Vision으로.

---

## 1. 전체 구조

```
[WF-1 Discovery]  허브 페이지 → 상세 URL 목록 → url_queue (신규/변경만)
        │
[WF-2 Extract]    url_queue 소비 → 렌더링 → content_hash 비교 → (변경 시) LLM 추출 → evidence 검증
        │
[WF-3 Normalize & Diff]  표준 스키마 + 블랙리스트 + 이전 버전과 diff → 자동반영 or NEEDS_REVIEW
        │
[WF-4 Review]     Slack/Telegram 승인 버튼 → Webhook → 승인/반려
        │
[WF-5 Publish]    승인된 버전을 서비스용 테이블/캐시로 materialize (API가 읽는 곳)

[WF-6 Health]     매일: landing_url 생존·리다이렉트·"종료" 문구 검사
[WF-7 Sweeper]    매시간: valid_until 지남 → EXPIRED, 7일 이내 → EXPIRING_SOON
[WF-E Error]      모든 WF의 Error Trigger → 알림 + 실패 URL 재시도 큐
```

### 왜 쪼개나
- 크롤링은 반드시 실패한다(타임아웃, 차단, 구조 변경). 한 WF에 다 넣으면 하나가 실패할 때 전체 실행이 멈추고 재시도 단위가 너무 크다.
- LLM 호출이 가장 비싸다. **content_hash가 같으면 LLM을 건너뛰는** 구조가 비용의 80% 이상을 줄인다.
- n8n 운영: 실행 수가 많아지면 `EXECUTIONS_MODE=queue` + Redis + worker 2개 이상. 셀프호스트 기준 Postgres를 n8n DB와 서비스 DB 겸용으로 쓰되 스키마는 분리.

---

## 2. 워크플로우별 상세

### WF-1 Discovery (발견)
| 항목 | 내용 |
|---|---|
| 트리거 | Schedule: 매일 09:00 / 행사 시즌(아래 §5 캘린더)에는 09:00·13:00·19:00 |
| 입력 | `sources` 테이블의 허브 URL (`/benefits`, `/benefits/card-discount`, `/care-solutions/rentalService-benefits`, `/livecommerce`, 베스트샵 benefit 페이지, 뉴스룸 목록) |
| 처리 | Playwright(Browserless) 렌더 → `a[href*="/exhibitions/detail-PE"]`, `/liveshow/detail-LE`, `/livecommerce/YYYYMMDD-*` 추출 → 정규화(쿼리스트링 제거, `?tab=`은 별도 보존) |
| 출력 | `url_queue`에 **처음 본 URL**만 insert, 이미 아는 URL은 `last_seen_at` 갱신. 허브에서 사라진 URL은 `disappeared_at` 기록 → WF-6이 우선 검사 |

팁: 뉴스룸(`/story/newsroom/`)도 Discovery 대상에 넣는다. 대형 행사(그랜드 페스티벌, 베스트샵 쿠폰팩, E-순환 페스티벌 등)는 **기획전 페이지보다 보도자료가 먼저** 뜨는 경우가 많다.

### WF-2 Extract (추출) — 서브워크플로우, 배치 10개씩
1. `url_queue`에서 `status='pending'` 10건 lock (`FOR UPDATE SKIP LOCKED`)
2. 렌더링 전략 (소스별 `fetch_strategy`)
   - `XHR_INTERCEPT`: Playwright로 열고 `*.lge.co.kr/*api*` JSON 응답 캡처 → 가장 우선
   - `DOM_TEXT`: 렌더 후 본문 innerText
   - `VISION`: 혜택이 이미지 배너에만 있을 때 전체 스크린샷 → Vision LLM
   - `HTTP_STATIC`: 정부/한전/뉴스 기사 등 정적 페이지
3. `content_hash = sha256(정규화된 텍스트)` → 직전과 같으면 **LLM 생략**, `last_verified_at`만 갱신하고 종료
4. 다르면 LLM 추출 (Structured Output Parser, 스키마는 §3). 프롬프트 규칙:
   - 모든 수치 필드는 `evidence_quote`(원문 그대로 30자 이내) 함께 반환
   - 페이지에 없는 값은 `null` (추정 금지)
   - "최대" 금액은 `max_benefit_amount`에, 조건 금액은 `min_spend`에 분리
5. **Evidence 게이트 (Code 노드):** 각 `evidence_quote`가 원문 텍스트에 substring으로 존재하는지 검사(공백·쉼표 정규화 후). 실패한 필드는 `null`로 만들고 레코드를 `NEEDS_REVIEW`.
6. 원문 스냅샷(텍스트 + 스크린샷)을 S3/Supabase Storage에 저장 → 분쟁 시 "그때 페이지에 이렇게 적혀 있었다" 증빙

### WF-3 Normalize & Diff
- 블랙리스트(§6 `blacklist_patterns`) 매칭 → `REJECTED`
- 도메인 신뢰도: `lge.co.kr`, `bestshop.lge.co.kr`, 카드사·정부 공식 도메인 = `OFFICIAL`; 언론 = `PRESS`; 블로그·커뮤니티 = `UNOFFICIAL` (**UNOFFICIAL 단독 근거로는 절대 게시하지 않음** — 공식 출처 확인용 단서로만 사용)
- 이전 버전과 필드 diff
  - 변화 없음 → 종료
  - `valid_until`만 연장 & OFFICIAL → 자동 반영 + 알림(정보성)
  - 금액·할인율·조건·대상 변경, 신규 프로그램, PRESS 출처 → `NEEDS_REVIEW`

### WF-4 Review
- Slack/Telegram 메시지: 혜택명, 변경 전/후 diff, 원문 스크린샷 링크, [승인] [반려] [수정 필요] 버튼
- 버튼 → n8n Webhook → `benefit_versions.review_status` 업데이트 → WF-5 호출
- 24시간 미처리 시 리마인드. 미승인 상태 동안 **기존 승인 버전은 계속 노출**(단, 기존 버전의 `valid_until`이 지나면 숨김)

### WF-5 Publish
- 승인 버전을 `published_benefits`(조회 전용 뷰/테이블)로 반영, 서비스 API 캐시 무효화
- 프론트의 Trust Layer 값(`last_verified_at`, `source_url`, `trap_warnings`, 면책 문구)을 이 단계에서 확정

### WF-6 Link Health (매일 06:00)
- 모든 ACTIVE의 `landing_url`: 상태코드, 최종 URL(메인 리다이렉트 감지), 본문 "종료된 이벤트/기획전이 종료되었습니다/소진/마감" 패턴
- 확인 결과: 실제로 LGE.COM은 종료 기획전도 200으로 열리고 **"기획전이 종료되었습니다"** 문구만 뜨는 경우가 있다 → 상태코드만 보면 안 되고 문구 검사가 필수
- 실패 → `BROKEN_LINK`/`EXPIRED`, 즉시 비노출 + 알림

### WF-7 Sweeper (매시간, SQL만)
```sql
update benefit_versions set status='EXPIRED'
 where status in ('ACTIVE','EXPIRING_SOON') and valid_until < (now() at time zone 'Asia/Seoul')::date;
update benefit_versions set status='EXPIRING_SOON'
 where status='ACTIVE' and valid_until <= (now() at time zone 'Asia/Seoul')::date + 7;
```

---

## 3. 데이터 모델 — "기간별 혜택"과 "카드 혜택"을 푸는 핵심

명세서 v2.0의 단일 레코드 스키마는 그대로 두되(프론트 표시용), 저장은 아래처럼 분리한다.

```sql
-- 혜택 '프로그램': 안 바뀌는 정체성
create table benefit_programs (
  id text primary key,              -- lge_card_7pct_billing
  category text not null,           -- BUNDLE/SINGLE/SUBSCRIPTION/PAYMENT/SPECIAL_GOV/USAGE_REWARD
  acquisition_type text not null,
  channel text[] not null,
  title text not null,
  source_id text references sources(id)
);

-- 혜택 '회차/버전': 기간마다 새 행. 절대 update로 덮어쓰지 않음
create table benefit_versions (
  id bigserial primary key,
  program_id text references benefit_programs(id),
  valid_from date, valid_until date,
  payload jsonb not null,           -- 명세서 §2 스키마 전체
  rules jsonb not null,             -- 계산용 정형 규칙 (아래)
  evidence jsonb not null,          -- {field: {quote, snapshot_url}}
  content_hash text not null,
  status text not null,             -- ACTIVE/EXPIRING_SOON/EXPIRED/NEEDS_REVIEW/BROKEN_LINK/REJECTED
  review_status text not null default 'PENDING',
  last_verified_at timestamptz not null,
  created_at timestamptz default now()
);
create index on benefit_versions (program_id, valid_from desc);

-- 카드 상품 마스터 (카드 '만들면' 시나리오용)
create table card_products (
  id text primary key,              -- shinhan_lgecom_plus
  issuer text, name text,
  annual_fee_domestic int, annual_fee_intl int,
  is_check_card boolean default false,
  apply_url text, source_url text, last_verified_at timestamptz
);

-- 카드 혜택 규칙 (benefit_versions.rules 와 같은 형식, 카드 전용으로 조회 편하게 분리)
create table card_offers (
  id bigserial primary key,
  card_product_id text references card_products(id),  -- null 이면 '해당 카드사 전체'
  issuer text,
  benefit_version_id bigint references benefit_versions(id),
  channel text,                     -- LGE.COM / BESTSHOP / SUBSCRIPTION
  kind text,                        -- BILLING_DISCOUNT / INSTANT / CASHBACK / PREPAID_DISCOUNT / POINT / INTEREST_FREE
  rate numeric, flat_amount int, cap int,
  min_spend int,                    -- 건당 최소 결제액
  prev_month_spend int,             -- 전월 실적 조건
  commitment_spend int, commitment_months int,  -- 선할인형 약정
  new_customer_only boolean,        -- 신규/직전 N개월 무실적
  dormant_months int,
  installment_months int[],         -- 무이자/장기할부 개월
  excludes text[],                  -- {'CHECK_CARD','CORPORATE','POINT_FULL_DEDUCT'}
  stack_group text,                 -- 같은 그룹은 택1
  per_card_limit text               -- 'ONE_SUBSCRIPTION_PER_CARD' 등
);
```

### rules(jsonb) 예시 — 스택킹 계산용
```json
{
  "kind": "BILLING_DISCOUNT",
  "rate": 0.07, "cap": 1000000, "min_spend": 500000,
  "issuers": ["SHINHAN","HYUNDAI","KB","LOTTE","HANA","WOORI"],
  "excludes": ["CHECK_CARD","CORPORATE"],
  "stack_group": "LGECOM_CARD_MAIN",
  "exclusive_with": ["lge_card_shinhan_plus"],
  "stackable_with": ["lge_card_interest_free_12m"]
}
```

---

## 4. "카드 만들면 가장 이득" 계산 엔진

LLM이 아닌 코드(서비스 백엔드 또는 n8n Code 노드)로 한다. 입력은 `(제품 가격, 구매 채널, 구매방식, 사용자 보유 카드 목록, 신규 발급 허용 여부, 사용자 월 카드 사용액)`.

```
for 각 채널 c in [LGE.COM, BESTSHOP, 외부몰...]:
  base = 채널 c의 판매가 - (쿠폰·기획전·다품목 등 비카드 혜택: stack 규칙 통과 조합 중 최대)
  for 각 카드 후보 k (보유 카드 + 발급 가능 카드):
     if k.excludes 에 사용자 조건 해당 → skip
     if base < k.min_spend → skip
     gross = min(base * k.rate + k.flat_amount, k.cap)
     cost  = (신규발급이면 연회비) + 실적부담(prev_month_spend/commitment_spend 를 사용자의 평소 사용액으로 못 채우는 부족분 × 페널티)
     net   = gross - cost
  결과 = 채널별·카드별 net 최댓값 정렬 → "보유 카드 기준 최저가" / "카드 새로 만들 경우 최저가" 두 줄로 표시
```

UI 원칙:
- **"보유 카드 기준"과 "신규 발급 시"를 분리해서 보여준다.** 신규 발급 쪽에는 연회비·약정 실적·실적 미달 시 선할인금 청구 위험을 같이 표시.
- 선할인형(신한 플러스 등)은 **할인이 아니라 약정**임을 명시: "12개월간 N만 원 사용 약정, 미달 시 차액 청구".
- 판매처마다 결제 정보 입력·카드 발급은 사용자가 직접 하도록 링크만 제공(서비스가 결제를 대행하지 않음).

---

## 5. 기간 변동 대응 — 시즌 캘린더로 크롤링 강도 조절

명세서의 고정 주기에 더해 `campaign_calendar` 테이블을 두고, 시즌 진입 시 Discovery 주기를 하루 3회로 올린다.

| 시기 | 반복 행사 | 메모 |
|---|---|---|
| 1~2월 | 설 빅세일, 신학기 그램·학생 스토어 | 2026 설 빅세일 2/2~2/18 운영 확인 |
| 2~4월 | 에어컨 얼리버드, 봄 혼수/이사 | 소상공인 고효율기기 사업 2/9 시작(2026) |
| 4~5월 | E-순환 페스티벌(베스트샵), 가정의 달 | 2026년 4월 운영 확인 |
| 6~8월 | 여름 냉방가전 | |
| 9~10월 | 추석, 가을 혼수, 한전 스마트가전 캐시백(시범) | |
| 10~11월 | 코리아세일페스타·그랜드 페스티벌, 블프, 수능 그램, 베스트샵 쿠폰팩 | 연중 최대 혜택 구간 |
| 12월 | 연말 결산, 정부 사업 예산 소진/마감 | 한전·소상공인 사업 12/31 마감, **예산 소진 키워드 매일 검사** |
| 매월 1일·15일 | 카드사 월별 무이자·청구할인 갱신 | |

---

## 6. 명세서에 없던 혜택 — 추가 확인 결과

웹 확인 결과(2026-11-22 기준)와 일반적으로 놓치기 쉬운 항목. **"확인됨"은 공식/언론 출처에서 확인, "후보"는 수집 대상으로 넣고 존재 여부부터 검증 필요.**

| # | 혜택 | 상태 | 분류 / 전환유형 | 왜 중요한가 |
|---|---|---|---|---|
| 1 | **LGE.COM 카드 7% 청구할인 대상에 하나카드 포함** | 확인됨 | PAYMENT / DIRECT_ONLINE | 명세서엔 신한·현대·KB·롯데·우리만 있음. 카드사 목록은 매월 바뀌므로 하드코딩 금지 |
| 2 | **체크카드·법인카드 제외** 조건 | 확인됨 | 함정 규칙 | 대부분 카드 혜택이 체크/법인 제외 → `excludes`에 반드시 반영 |
| 3 | **LG전자 우리카드: 구독 자동납부 또는 제품 24/36개월 장기할부 시 전월 실적별 최대 2만 원 청구할인** | 확인됨(베스트샵 안내) | PAYMENT / OFFLINE_VISIT | "일시불·구독"만 있던 명세서에 **장기할부 구매**라는 세 번째 경로 추가 필요 |
| 4 | **베스트샵 11월 오프라인 전용 쿠폰팩 (최대 104만 원 상당, 15개 품목)** | 확인됨(보도자료) | SINGLE / OFFLINE_VISIT | 온라인 앱 쿠폰팩과 별개의 오프라인 쿠폰팩. 월 단위로 재등장 가능성 |
| 5 | **E-순환우수제품 구매 리워드 (베스트샵, 제품당 정액 상품권/페이 포인트)** | 확인됨(2026 상반기·여름, 출처별 조건 상이) | SPECIAL_GOV / OFFLINE_VISIT | 정부(E-순환거버넌스) 연계 시즌 행사. 조건이 출처마다 달라 **공식 공지로만** 확정 |
| 6 | **한전 × LG 스마트가전 캐시백** (ThinQ 연결, 지정 시간대 사용 시 전기요금 차감) | 확인됨(2026 9~10월 시범) | **신규 카테고리 `USAGE_REWARD`** / POST_PURCHASE_CLAIM | 구매 할인은 아니지만 "LG ThinQ 가전 사면 전기요금 돌려받음"은 강한 구매 동기. 연장·재개 여부 추적 |
| 7 | **폐가전 무상수거** (신제품 배송 시 / 미구매 시 공제조합 방문수거) | 확인됨 | 부가혜택 | 할인은 아니지만 실구매 비용(처리비) 절감. 체크박스 놓치는 사용자가 많음 → how_to_claim에 포함 |
| 8 | **LG트윈스 우승 기념 등 이벤트성 할인 (윈윈 페스티벌)** | 확인됨(2023·2025 운영, 현재 종료) | SINGLE / DIRECT_ONLINE | 비정기 → `/winwin/exhibitions` 등 별도 허브도 Discovery 대상에 등록 |
| 9 | **TV 홈쇼핑 LG 방송 (CJ·GS·현대·롯데 홈쇼핑)** | 후보 | SINGLE / EXTERNAL_PARTNER | 무이자 장기할부 + 사은품이 커서 단독 구매 최저가인 경우가 있음. 편성표 크롤링 |
| 10 | **롯데하이마트·이마트 일렉트로마트·코스트코** | 후보 | SINGLE·BUNDLE / EXTERNAL_PARTNER | 명세서엔 전자랜드만. 하이마트는 다품목 카드 캐시백 행사가 큼 |
| 11 | **카드사 자체 앱 쿠폰/신규 발급 캐시백** (카드사 이벤트 페이지, 카드 비교 플랫폼) | 후보 | PAYMENT / EXTERNAL_PARTNER | "카드 새로 만들면" 시나리오의 핵심 입력. LGE.COM 페이지에 없는 카드사 자체 혜택이 별도로 존재 |
| 12 | **간편결제 추가 사업자** (토스페이·페이코·삼성페이·SSG페이 등) | 후보 | PAYMENT | 명세서엔 카카오·네이버만. 월별로 사업자가 바뀜 |
| 13 | **쇼핑 적립 경유** (네이버 쇼핑 적립, 카드사 쇼핑 경유 적립, 캐시백 포털) | 후보 | PAYMENT / EXTERNAL_PARTNER | 공식몰 구매에 0.5~2% 추가 적립이 붙는 경우. 공식몰 혜택과 중복 여부 검증 필요 |
| 14 | **멤버십 생일·기념일 쿠폰, 지인 추천 코드** | 후보 | SINGLE / DIRECT_ONLINE | 로그인 필요 영역 → 반자동 |
| 15 | **지자체 자체 고효율 가전/에어컨 지원** | 후보(전국 단위 자료 없음) | SPECIAL_GOV / POST_PURCHASE_CLAIM | 시·군·구별 상이. 사용자 지역 입력 시 안내형으로만 제공 |
| 16 | **장애인·다자녀 전용 LG 할인** | 미확인 | — | LG 자체 혜택은 확인 안 됨. 대신 한전 복지할인 환급(나군: 3자녀+, 출산, 대가족)으로 연결해 안내 |
| 17 | **소상공인 사업 소급 신청 (2026-01-01 이후 구매분)** | 확인됨 | SPECIAL_GOV 조건 보강 | 명세서에 소급 조건 누락. 이미 산 사람에게도 유효한 정보 |

추가로 명세서 내용 중 검증이 필요한 부분:
- **한전 환급 30만 원 한도는 "평생 누적"** (연간 아님) — `trap_warnings`에 추가 권장.
- 기획전 쿠폰 유효기간 **발급일로부터 90일** 패턴이 다수 → `coupon_validity_days` 필드 추가 권장.
- 신한 플러스 관련 과거 기획전에 "8% 캐시백" 문구가 있었던 회차가 있음 → 명세서의 "10%"는 회차별로 달라짐. 고정값 금지, 회차(버전)로 관리해야 하는 대표 사례.

### 블랙리스트 추가 제안 (`blacklist_patterns`)
- 기존: `으뜸효율 10%`, `전 국민 1등급 10% 환급`
- 추가: 연도 표기가 현재 연도와 다른 기획전 (`2025 ` + `종료`), 페이지 내 `기획전이 종료되었습니다`, 블로그 출처 단독 금액

---

## 7. 운영·법무 체크리스트

- **robots.txt·이용약관 확인**, 요청 간 지연(2~5초), 동시성 1~2, User-Agent는 서비스 일반명. 로그인 필요 영역(복지몰, 멤버십 쿠폰)은 자동 크롤링하지 않고 반자동(관리자 입력).
- **표시광고 리스크:** "최대 N원"은 조건과 함께 표기, 최종가 계산 결과에는 "예상가 / 결제 시점 확인 필요" 문구와 `last_verified_at`을 같이 표시.
- **제휴 링크 수익화** 시 제휴 표기 의무(경제적 이해관계 표시).
- **LLM 비용:** content_hash 스킵 + 저가 모델로 1차 추출, 금액 필드 evidence 실패 시에만 상위 모델 재시도.
- **관측:** `crawl_runs` 테이블(소스별 성공률, 추출 필드 null 비율). null 비율이 갑자기 오르면 사이트 구조 변경 신호 → 알림.

---

## 8. 구현 순서 (권장)

1. Postgres 스키마(§3) + `sources` 시드(명세서 §6 URL 전부)
2. WF-6 Health + WF-7 Sweeper (가장 쉽고, 오노출 방지 효과가 가장 큼)
3. WF-1 Discovery (LGE.COM 허브 + 뉴스룸)
4. WF-2 Extract (카드 페이지 → 구독 페이지 → 기획전 순)
5. WF-3/4/5 Diff·Review·Publish
6. 카드 최적화 계산 엔진(§4) — 서비스 백엔드 쪽 코드 + 단위 테스트
7. 외부 채널(하이마트·홈쇼핑·이커머스) 확장

---

## 출처 (2026-11-22 확인)
- LGE.COM 카드혜택: https://www.lge.co.kr/benefits/card-discount
- LGE.COM 신한카드: https://www.lge.co.kr/benefits/card-discount/lgeshinhancard
- 구독 제휴카드(우리카드 장기할부 포함): https://www.lge.co.kr/care-solutions/rentalService-benefits?rental-scrvice=cards
- 11월 베스트샵 쿠폰팩·다품목 700만 원: https://www.lge.co.kr/story/newsroom/236223
- 스마트가전 캐시백 안내: https://www.lge.co.kr/support/mobile-sw-update-SW20260827571002 , https://www.metroseoul.co.kr/article/20260827500508
- E-순환 페스티벌: https://www.etnews.com/20260410000099 , https://www.asiae.co.kr/en/article/2026040108573959979
- 폐가전 수거: https://www.lge.co.kr/support/solutions-20154994604245
- 윈윈 기획전: https://www.lge.co.kr/winwin/exhibitions
- 한전 고효율 환급(평생 한도): https://www.vegannews.co.kr/news/article.html?no=384116
- 소상공인 고효율기기(소급 신청): https://kbthink.com/business/tips/save-biz-energy.html
