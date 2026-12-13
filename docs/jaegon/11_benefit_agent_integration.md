# LG_benefits (n8n 할인 수집 에이전트) ↔ LG_HouseTwin 연동 설계서

| 항목 | 내용 |
| --- | --- |
| 프로젝트명 | LG HouseTwin |
| 작성자 / 버전 | jaegon / v0.1 |
| 근거 자료 | `docs/00_source/report.md` (p.13 원칙 ④·⑤), `LG_benefits/HANDOFF.md`, `LG_benefits/docs/data-contract.md` |
| 관련 ID | `PP-01`, `REQ-11`, `UC-07`, `FR-025`~`FR-029`, `NFR-009`, `API-BENEFIT-01`, `TBL-BENEFIT-CACHE`, `TBL-ESTIMATE`, `KPI-MVP-05` |

---

## 1. 역할 분리 원칙 (수집 vs 계산·안내)

- **`LG_benefits` (기존 n8n 파이프라인 — 수집 전용)**:
  - LG.com·베스트샵 등의 공개 할인 혜택(기획전·쿠폰·카드·간편결제·다품목·구독·이벤트)을 자동 발견·추출·엄격 검증(원문 인용·기간·대상·원문 일치)하여 **게시 통과 혜택만** API로 제공한다.
  - 추천·카드 순위·가격 계산은 수행하지 않는다 (`HANDOFF.md` 3절).
- **`LG_HouseTwin` (받는 서비스 — 규칙 기반 최대 할인 계산·안내)**:
  - 사용자가 3D 공간에서 선택한 LG 가전 모델(단품/다품목)에 대해 `LG_benefits` API 데이터를 조회하고, **LLM 추측 없이 규칙 기반 계산기**로 기본가·최대 할인 예상가·`'확인 필요'` 혜택을 산출한다 (`report.md` p.13 원칙 ④·⑤).

---

## 2. 연동 인터페이스 계약 (`LG_benefits` API)

### 2.1 엔드포인트 및 인증
```text
GET {LGB_API_BASE_URL}/webhook/lgb-benefits?include=products,models
Header: X-LGB-Key: {LGB_API_KEY}
```
- 로컬 기본 주소: `http://127.0.0.1:5678` (`localhost` 대신 `127.0.0.1` 권장, `HANDOFF.md` 2절)
- 보안 규칙(`NFR-009`, `AGENTS.md`): `LGB_API_BASE_URL`, `LGB_API_KEY`는 **백엔드 `.env`에만 저장**하고 프론트엔드 환경변수(`NEXT_PUBLIC_*`, `VITE_*` 등)에는 절대 넣지 않는다.
- 응답 캐시: 약 190KB(`schema_version: 2`) 응답을 `benefit_snapshots`(`TBL-BENEFIT-CACHE`)에 TTL(예: 10~30분, `[확인 필요]`) 단위로 캐시해 n8n 부하를 줄이고 장애 시 폴백으로 활용한다.

### 2.2 활용 필드 매핑
| `LG_benefits` 응답 필드 | `LG_HouseTwin` 활용 방식 |
| --- | --- |
| `health.status` (`ok` / `warn`) | `warn`이면 화면에 `"혜택 정보 확인 중"` 안내 표시 및 할인 금액 과장 금지 |
| `products[]` | 모델별 `selling_price`(기본가), `coupon_amount`, `card_rate`, `card_discount_amount`(0이면 카드 할인 없음), `last_benefit_price` 참조 |
| `bundle_pairs[]` | 2개 이상 모델 조합 시 `main_model` + `partner_model` 번들가(`main_price + partner_price`) 매칭. 양방향이 모두 존재하면 더 저렴한 쪽 선택 |
| `benefits[]` | `sources[].models`로 출처별 정확한 대상 모델 매칭. `category`, `channels`, `period`, `max_amount`, `max_rate_pct`, `cards[]`, `bundle_rules[]`, `conditions[]`, `stacking`, `image_read`, `checked_at` 표시 |

---

## 3. 규칙 기반 최대 할인 계산 원칙 (오합산·환각 방지)

1. **기본가와 예상가 분리 (`report.md` p.13)**:
   - 모든 결과에 `base_total_price`(기본가 합계)와 `estimated_min_price`(최대 할인 예상가)를 반드시 분리해 반환한다.
2. **3계층 혜택 분류 (즉시 할인 vs 조건부/구독 vs 단순 안내)**:
   - **즉시 확인 할인**: LGE.COM 상품 쿠폰(`products[].coupon_amount`), 쿠폰 적용 후 금액 기준 카드 결제일 할인/적립, 일시불 확정 단품·다품목(조건 충족 시) 할인, `bundle_pairs[]` 번들가.
   - **조건부·구독 혜택 (`needs_check_benefits`)**: 구독 전용(`category == "구독"`), 사용 보상·응모·리뷰·교체보상·웨딩·첫구매 등 별도 인증/행동이 필요한 혜택, 무이자 할부 안내 — 이들은 `estimated_min_price`에서 절대 차감하지 않고 별도 배지(`구독`, `조건부`, `안내`)로 분리 표시한다.
3. **번들 짝 우선 및 쿠폰 중복 가산 금지 (`data-contract.md`)**:
   - 2개 이상 선택 모델이 `bundle_pairs[]`에 매칭되면 양방향 중 합계가 낮은 `main_price + partner_price`를 결제 기준으로 사용하며, 번들에 포함되지 않은 나머지 품목은 개별 혜택을 별도 합산한다.
   - 번들가 적용 모델은 상품 개별 `coupon_amount`를 단순 가산하지 않는다(쿠폰은 번들가 기준 재계산되므로 `'확인 필요'`로 안내).
   - 1개만 배치했거나 번들 외 품목이 있으면 `bundle_suggestions`로 함께 담았을 때의 번들 할인 후보(최대 3건)를 안내한다.
4. **`stacking` 기반 안전한 중복 계산 (`data-contract.md`, `report.md` p.13)**:
   - `stacking` 원문이 명시적으로 중복 적용을 허용하는 경우에만 금액을 합산한다.
   - `stacking` 필드가 없거나 중복 불가/불명확한 혜택은 **절대 합산하지 않고**, 단일 최대 할인 혜택 1건만 `estimated_min_price`에 반영하며 나머지 후보 혜택은 `needs_check_benefits` (`'확인 필요'`) 목록으로 분리한다.
5. **출처·이미지 판독·결제 시점 고지 (`data-contract.md`)**:
   - 모든 혜택 항목에 `sources[].url`, `period`, `conditions[]`, `checked_at`을 함께 반환한다.
   - `image_read: true` 항목은 UI에 `"이미지 판독"` 배지를 표시한다.
   - 결과 하단에 *"결제 시점의 LGE.COM·카드사 안내가 우선합니다."* 문구를 상시 고정한다.

---

## 4. `API-BENEFIT-01` 요청·응답 명세 (제안)

### 요청 (`POST /api/projects/{pid}/benefits/estimate` · 또는 `GET /api/projects/{pid}/benefits/estimate`)
```json
{
  "models": ["DUE6BGE.AKOR"],
  "preferred_channel": "LGE.COM",
  "preferred_card_issuer": "신한"
}
```
*(요청에서 `models`를 생략하면 해당 프로젝트에 현재 배치된 LG 가전 목록을 자동 조회합니다.)*

### 응답 (`200 OK`)
```json
{
  "available": true,
  "health_status": "ok",
  "health_notice": null,
  "notice": "결제 시점의 LGE.COM·카드사 안내가 우선합니다.",
  "base_total_price": 1290000,
  "estimated_min_price": 1199700,
  "max_discount_amount": 90300,
  "unknown_price_skus": [],
  "bundle_applied": null,
  "bundle_suggestions": [],
  "per_model": [],
  "applied_benefits": [
    {
      "id": "card_pe00897002_122da9ba",
      "title": "카드 결제일 할인 7%",
      "category": "카드·결제",
      "discount_amount": 90300,
      "rate_pct": 7,
      "period": { "from": "2026-11-01", "until": "2026-11-30" },
      "stacking": "결제일 할인은 카드 서비스와 중복 지급 불가합니다.",
      "image_read": false,
      "source_url": "https://www.lge.co.kr/benefits/exhibitions/detail-PE00897002",
      "checked_at": "2026-11-30T08:21:51+09:00",
      "matched_models": ["DUE6BGE"]
    }
  ],
  "needs_check_benefits": [],
  "fallback_used": false,
  "error_note": null,
  "checked_at": "2026-11-30T11:55:00+09:00"
}
```
*(위 금액은 스키마 예시이며 실제 모델 가격은 `LG_benefits` API 응답값 또는 `products.json` 기본가만 사용)*

---

## 5. 장애 대응 및 구현 파일 구조

| 상황 | 대응 동작 |
| --- | --- |
| `LG_benefits` API 타임아웃(5초) / 403 / 500 | 최근 유효 캐시가 있으면 `fallback_used: true`와 함께 반환, 캐시도 없으면 `available: false` 및 카탈로그 기본가만 표시하고 `"할인 혜택 정보를 일시적으로 불러올 수 없습니다"` 안내 |
| `health.status === "warn"` | `health_notice: "혜택 정보 확인 중"` 배너 표시, 할인 금액 강조 UI 비활성화 |
| 매칭 모델 없음 | 임의 추정 금지, `"확인된 적용 혜택이 없어요."` 반환 |

### 구현된 모듈 구조 (`jaegon` 브랜치 · Python FastAPI + Vanilla JS)
- **백엔드 (Python 3.11+ / `uv` / FastAPI)**:
  - `services/recommender/recommender/benefits.py`: `normalize_sku`, `LgbClient` (TTL 캐시 + 5초 타임아웃 + 장애 폴백 + `X-LGB-Key`), `estimate_benefits` (단품·번들 양방향 비교, `stacking` 안전 계산, `card_discount_amount == 0` 제외, `'확인 필요'` 분류)
  - `services/core/core/service.py`: `Service.estimate_benefits(pid, models, preferred_channel, preferred_card_issuer)`
  - `services/api/api/main.py`: `POST / GET /api/projects/{pid}/benefits/estimate` (`API-BENEFIT-01`)
  - `.env.example`: `LGB_API_BASE_URL=http://127.0.0.1:5678`, `LGB_API_KEY=`, `LGB_TIMEOUT_S=5`, `LGB_CACHE_TTL_S=600`
- **프론트엔드 (`apps/web/`)**:
  - `apps/web/js/benefits.js`: `fetchProjectBenefits`, `benefitsBarHtml`, `compactBenefitHtml`, `orderBenefitsHtml`
  - `apps/web/js/remodel.js`, `apps/web/studio.css`: 제품 상세(`#pdModal`)·선택 제품 인스펙터(`#insp`)·하단 요약 바(`#orderTotal`)·`구매 및 설치 신청` 시트(`#orderSheet`) 4곳에서 예상 할인 혜택·카드사 필터·`번들 추천`·`이미지 판독` 배지·`조건부·확인 필요` 접기 패널 렌더링
- **테스트**:
  - `tests/unit/test_benefits.py` (`uv run pytest`)
  - `tests/integration/test_benefits_api.py` (`uv run pytest`)
  - `tests/web/benefits.test.mjs` (`node --test`)
