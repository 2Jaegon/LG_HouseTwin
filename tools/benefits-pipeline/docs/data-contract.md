# 수집 데이터 계약 (다른 프로젝트용, schema_version 2)

이 프로젝트는 **수집만** 한다. 할인 안내 서비스(다른 AI 서비스 포함)는 아래 API 만 읽는다. 작성 2026-11-24, 간결형으로 개정 2026-11-30.

## 가져오는 방법

```
GET http://127.0.0.1:5678/webhook/lgb-benefits                      간결형 (기본, schema_version 2)
GET http://127.0.0.1:5678/webhook/lgb-benefits?include=models       + 출처마다 대상 모델 코드 목록
GET http://127.0.0.1:5678/webhook/lgb-benefits?include=products     + 모델별 LGE.COM 상품 정보 (models 와 함께: include=products,models)
GET http://127.0.0.1:5678/webhook/lgb-benefits?format=full          예전 전체 형태 (schema_version 1, 내부 검증 기록 포함 — 부록)
헤더: X-LGB-Key: .env 의 LGB_API_KEY
```

- 키가 없거나 틀리면 403, DB 조회 실패면 500 `{ "error": "수집 DB 조회 실패" }`.
- 크기 (11/30): 간결형 약 190KB(혜택 115건 약 80KB + 번들 짝 약 60KB) · 전체 형태 약 1.2MB.
- 같은 기준의 DB 뷰: `lgb.published_benefits` (Postgres 에 직접 붙을 때, 전체 형태와 같은 내용).

## 들어 있는 것 = 지금 고객에게 보여도 되는 것만

`benefits` 에는 아래를 **모두** 만족하는 혜택만 들어 있다. 검증 대기는 내보내지 않는다.

| 기준 | 내용 |
|---|---|
| 엄격 검증 통과 | 공식 출처 · 숫자 근거(원문 인용) · 혜택 값 · 제목 근거 · 규칙 검사 · 기간 · 대상 제품 · 받는 조건 원문 · 세부 조건 · **원문 일치**(근거 인용이 마지막으로 읽은 페이지에 그대로 있음) |
| 원문 확인 시각(`checked_at`) | 종료일 없음(상시): 24시간 안 · 종료일 있음: 48시간 안. 수집이 멈추면 자동으로 빠진다 |
| 기간 | 종료일이 오늘(한국 시각) 이후거나 없음 |

조건을 모르면 비워 두고, 조건을 지우지 않는다. **중복 적용 여부가 원문에 없으면 합산하지 말 것** (`stacking` 이 없으면 모름).

## 응답 구조 (간결형)

비어 있는 칸(null·빈 목록·false)은 아예 넣지 않는다. 칸이 없으면 "원문에 없음/모름" 이다.

```json
{
  "schema_version": 2,
  "generated_at": "2026-11-30T02:37:19Z",
  "health": { "status": "ok", "checked_at": "…", "last_success_at": "…" },
  "benefits": [
    {
      "id": "card_pe00897002_122da9ba",
      "title": "카드 결제일 할인 7%",
      "category": "카드·결제",
      "channels": ["LGE.COM"],
      "period": { "from": "2026-11-01", "until": "2026-11-30" },
      "max_rate_pct": 7,
      "summary": "카드 결제일 할인 7%",
      "cards": [{ "issuers": ["신한", "현대", "KB국민", "롯데", "우리"], "kind": "결제일 할인", "rate_pct": 7, "cap": 1000000, "channel": "LGE.COM", "excludes": ["CHECK_CARD", "CORPORATE", "GIFT_CARD"] }],
      "conditions": ["대상 카드: 신한/현대/KB국민/롯데/우리카드", "…"],
      "stacking": "결제일 할인은 카드 서비스와 중복 지급 불가합니다.",
      "sources": [
        { "url": "https://www.lge.co.kr/benefits/exhibitions/detail-PE00897002", "products": ["세탁기", "건조기"], "model_count": 55 },
        { "url": "https://www.lge.co.kr/benefits/exhibitions/detail-PE00902001", "products": ["TV"], "model_count": 31 }
      ],
      "checked_at": "2026-11-30T08:21:51+09:00"
    }
  ],
  "bundle_pairs": [ … ],
  "card_products": [ … ]
}
```

### health — 먼저 볼 것

| 필드 | 뜻 |
|---|---|
| `status` | `ok` / `warn`. warn 이면 수집이 밀리거나 멈춘 페이지가 있다 |
| `last_success_at` | 마지막으로 페이지를 정상 처리한 시각 |
| `discover_problem` | 있으면 새 혜택 페이지 발견에 문제 (`no_links` · `hub_failed` · `stale`) |
| `llm_billing` | 있으면 OpenAI 크레딧 소진 — 새 페이지 추출이 멈춤(기존 혜택 원문 확인은 계속) |

### benefits[] — 혜택 1건 (같은 혜택은 한 건)

| 필드 | 뜻 |
|---|---|
| `id` | 혜택 ID |
| `title`, `summary` | 이름, 한 줄 요약 |
| `category` | 다품목·패키지 / 단품 / 구독 / 카드·결제 / 정부·공공 / 사용 보상 / 제휴·회원·이벤트 |
| `channels` | 구매처 (LGE.COM · 베스트샵 · 구독 · 백화점 …) |
| `period` | `from`·`until` (`YYYY-MM-DD`). `until` 이 없으면 상시 |
| `max_amount`, `max_rate_pct` | 최대 혜택 금액(원), 최대 할인율(%) |
| `cards[]` | 카드·간편결제 혜택. 조건이 같은 카드사는 `issuers` 로 묶음. `kind`(결제일 할인·캐시백·포인트 적립·무이자 할부 …), `rate_pct`(%), `flat_amount`(원), `cap`(최대 원), `min_spend`, `prev_month_spend`, `channel`, `excludes`, `new_customer_only`, `installment_months` |
| `bundle_rules[]` | 다품목 단계 규칙 (`min_items`, `discount_rate`, `flat_amount` …) |
| `conditions[]` | 받는 조건 (원문에서 확인한 문장) |
| `excluded[]`, `how_to_claim[]`, `cautions[]` | 제외 대상, 받는 방법, 주의할 점 |
| `stacking` | 중복 적용 원문. 없으면 모름 → 합산 금지 |
| `image_read` | `true` 면 값 일부를 페이지 이미지에서 읽었다. 두 번 따로 읽어(추출 + 글자 판독) 같은 표기일 때만 통과시키지만 글자 원문보다 판독 오류 가능성이 있다 — "이미지 판독" 표시 권장 |
| `sources[]` | 이 혜택이 실린 페이지마다 `url`, 페이지(기획전) 이름 `page`(모르면 null), 확정된 대상 가전 `products`(원문으로 대상을 확인 못 한 출처는 비우고 `target_unconfirmed: true` — 전 제품으로 보지 말 것), 대상 모델 수 `model_count` (`?include=models` 면 `models` 코드 목록). 같은 페이지·종류·금액·종료일인 혜택은 제목 표기가 달라도 한 건으로 합쳐지고 `conditions` 는 합집합. **기획전 혜택은 그 페이지 행사 모델에만 적용**되므로 대상은 출처별로 본다 |
| `checked_at` | 원문에서 마지막으로 다시 확인한 시각 |

### bundle_pairs[] — LGE.COM 상품 상세의 번들 짝 제품

2일 안에 상세 페이지에서 다시 확인됐고, 두 제품의 번들가가 모두 있는 것만.

| 필드 | 뜻 |
|---|---|
| `main_model`, `main_name` / `partner_model`, `partner_name` | 상세 페이지 본품 / 함께 담는 제품 |
| `main_price` + `partner_price` | 그 상세 페이지에서 함께 담을 때의 번들가. **이 합계를 그대로 결제 기준으로 쓴다** |
| `main_discount`, `partner_discount` | 번들 할인액 |
| `url` | 원문 상세 페이지 |

- 같은 두 제품도 어느 상세 페이지에서 담느냐에 따라 번들가가 다르다(11/24 확인: 26.25만원 차이). 두 방향이 다 있으면 싼 쪽을 안내한다.
- 번들과 쿠폰은 같이 되지만 쿠폰이 번들가 기준으로 다시 계산된다. 상품 정보의 쿠폰 금액을 더하지 말 것 (11/24 실제 장바구니로 확인).

### card_products[] / products[]

- `card_products`: 카드 상품의 연회비·체크카드 여부·발급 링크.
- `products`(`?include=products`): 모델별 최신 LGE.COM 상품 정보. `selling_price` 판매가, `coupon_amount` 쿠폰, `card_rate`·`card_discount_amount` LG 표시 카드 할인(0 이면 그 모델은 카드 할인 없음), `last_benefit_price` LG 표시 최대혜택가, `seen_at`.

## 받는 쪽이 지킬 것

1. `health.status` 가 `warn` 이면 화면에 "혜택 정보 확인 중" 정도로 표시하고 숫자를 크게 내세우지 않는다.
2. 응답에 없는 혜택은 없는 것으로 본다(검증 대기는 내보내지 않음).
3. 금액 합산은 `stacking` 원문이 허용할 때만. 모르면 큰 것 하나만.
4. 대상 여부는 `sources[]` 의 출처별 대상으로 판단한다.
5. 결제 시점의 LGE.COM·카드사 안내가 우선한다는 문구를 함께 보여 준다.

## 부록: 예전 전체 형태 (`?format=full`, schema_version 1)

검증 화면이나 디버깅용. 같은 혜택이 기획전마다 따로 들어 있고(예: 카드 결제일 할인 7% ×17), 내부 기록이 섞여 있어 AI 가 읽기에는 크다(11/30 약 30만 토큰).

| 필드 | 뜻 |
|---|---|
| `program_id`, `version_id` | 혜택 ID, 회차 ID |
| `category`, `acquisition_type` | 영문 코드 (`PAYMENT` 등 / `DIRECT_ONLINE` 등) |
| `title`, `valid_from`, `valid_until`, `source_url`, `seen_at`, `trust` | 이름, 기간, 원문 페이지, 원문 확인 시각, 출처 신뢰도 |
| `rules.card_offers[]` | 카드사별 규칙 (`rate` 0.07 = 7%) |
| `rules.bundle_rules[]`, `rules.stack` | 다품목 규칙, 중복 적용 원문 |
| `payload` | 추출 원본 전체 (`eligibility`, `verification`(검증 항목·확정 대상 모델 최대 300), `image_read` …) |
| `evidence[]` | 숫자마다 원문 인용: `field`, `value`, `quote`, `ok`, `why`(`image_confirmed` 는 이미지에서 읽은 값) |
