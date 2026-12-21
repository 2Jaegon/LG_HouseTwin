# LG 가전 할인혜택 수집 파이프라인 (n8n + PostgreSQL + OpenAI)

LG 가전 할인 혜택(기획전·쿠폰·카드·간편결제·다품목·이벤트)을 **수집·검증해서 다른 서비스에 넘기는 일만** 한다.
추천·카드 순위·사람 검토 같은 서비스 기능은 여기 없다(11/30 정리). 받는 쪽은 `GET /webhook/lgb-benefits` 만 읽는다.

다른 AI·사람이 이어받을 때는 [HANDOFF.md](HANDOFF.md) 부터. 설계 배경은 [docs/architecture.md](docs/architecture.md), 11/23~11/26 작업 기록은 [docs/history.md](docs/history.md).

## 흐름

```
[발견] 허브 5곳 렌더(더보기 펼침) → 상세 URL 을 url_queue 에 등록   09·13·19시, 실패한 허브는 15분마다 최대 3번 재시도
   ↓
[추출] 큐에서 5건 렌더 (본문 + XHR + 숨은 탭·유의사항 펼침)      3분마다
   ├ 규칙으로 읽기 (LLM 없음): 상품 목록, 카드·간편결제 줄, 이벤트 안내 블록
   ├ 바뀐 게 없으면 확인 시각만 갱신 (내용 해시 → 사실 지문 → 근거 인용 그대로)
   └ 바뀌었으면 OpenAI 추출 (하루 예산 안에서)
   ↓
[검증] 공식 출처 · 숫자 근거 · 혜택 값 · 제목 근거 · 규칙 검사 · 기간 · 대상 제품 · 받는 조건 원문 · 세부 조건 · 원문 일치
   ├ 모두 통과 → 게시 (published_benefits)
   └ 하나라도 실패 → 검증 대기 (다시 읽을 때마다 자동 재검증)
   ↓
[제공] GET /webhook/lgb-benefits  (X-LGB-Key)

[점검] 매일 06시 게시 페이지 링크 확인 · [만료] 추출 때마다 기간 지난 혜택 내림 · [상태] 이상하면 Slack
```

## 워크플로우 3개

| 워크플로우 | 하는 일 |
|---|---|
| **LGB 수집 (발견·추출·점검·만료)** | 트리거 → `작업: …` → **설정** → **작업 분기** 에서 발견·추출·점검 세 줄로 나뉜다. 추출 줄 맨 앞에서 만료 정리(`sweep_expiry`)와 수집 상태 알림(`health_alert`) |
| **LGB API (검토·카드 순위)** | 이름은 배포 호환 때문에 그대로. `GET /webhook/lgb-benefits` 수집 데이터 · `GET /webhook/lgb-review-list` 현황 페이지(읽기 전용) |
| **LGB 오류 알림** | 위 두 워크플로우가 실패하면 Slack |

- 수동 실행: `GET http://localhost:5678/webhook/lgb-run?job=discover|extract|health` (`&force=1` 이면 시각과 관계없이 모든 허브 발견). 결과는 n8n Executions 에서 본다.
- 바꿀 값은 수집 워크플로우의 **설정** 노드에 있다. n8n 화면에서 바꾼 값은 `npm run deploy` 를 다시 해도 유지된다(기본값으로 되돌리려면 `node n8n/deploy.mjs --reset-settings`).

| 설정 값 | 기본 | 설명 |
|---|---|---|
| `llm_model` | `gpt-5.4-nano` | 가장 싼 모델. 정확도가 부족하면 `gpt-5.4-mini` |
| `llm_vision_model` | `gpt-5.4-mini` | 이미지 페이지(추출·판독 두 번 모두)만 쓰는 모델. nano 는 한글 이미지 판독이 자주 틀림. 비우면 `llm_model` |
| `llm_reasoning` | (빈 값) | 추론 끔 |
| `llm_daily_token_budget` | 1000000 | 하루(KST) 토큰 상한. 넘으면 다음 날 00:10 이후로 미룸. 0 이면 무제한 |
| `llm_max_input_chars` | 40000 | 페이지 본문 상한 |
| `auto_approve` | `verified` | 엄격 검증을 모두 통과한 혜택만 게시 |
| `review_base_url` | `http://localhost:5678` | Slack 알림에 넣는 현황 페이지 주소 |
| `slack_webhook_url` | (빈 값) | 비우면 Slack 을 보내지 않음. `.env` 의 `SLACK_WEB_HOOK` 이 있으면 배포 때 채움 |

## 결과 보기

| 보고 싶은 것 | 어디서 |
|---|---|
| 받는 서비스가 읽는 데이터 | `GET /webhook/lgb-benefits` (헤더 `X-LGB-Key` = `.env` 의 `LGB_API_KEY`). 기본은 AI 가 읽기 좋은 간결형(같은 혜택 한 건·출처별 대상·내부 기록 없음, 약 190KB), `?include=models,products` 로 모델 목록·상품 정보, `?format=full` 은 예전 전체 형태. 필드는 [docs/data-contract.md](docs/data-contract.md) |
| 수집 상태 + 수집한 혜택 표 | **http://localhost:5678/webhook/lgb-review-list** — 검증 통과/검증 대기 탭, 행을 누르면 검증 결과·근거 원문·대상 모델·조건. 같은 혜택은 한 줄로 합쳐 보인다 |
| 수집이 제대로 도는지 | 현황 페이지 위쪽 **수집 상태** 줄, `select lgb.collection_health();` |
| 실행 기록 | n8n → LGB 수집 → **Executions** |
| 원본 데이터 | Postgres `127.0.0.1:55433`, DB·사용자 `lgb` (비밀번호는 `.env` 의 `POSTGRES_PASSWORD`) |

## 게시와 갱신 규칙

- **게시 조건**: 위 검증을 모두 통과 + 기간 안 + 원문에서 최근에 다시 확인됨(종료일 없음 24시간, 있음 48시간). 확인 못 한 값은 비우고 '검증 대기'로 둔다(추측 금지). 조건은 근거가 없어도 지우지 않고 표시만 한다.
- **다시 읽기**: 게시 혜택이 있는 페이지 6시간, 매일 바뀌는 출처 20시간, 혜택 없는 페이지 14일. 월·반월 출처(카드·결제·구독)는 주기와 별개로 매월 1일 02시 이후 한 번 더 읽는다(월초 변경, `026`). 다시 읽을 때마다 지금 규칙으로 재검증한다.
- **발견 링크**: 일반 링크 + `data-href` 배너 + 베스트샵 이벤트 카드(`data-event-no`). 허브 목록의 '더보기' 는 발견 때만 끝까지 누른다(`render.js` 의 `collectLinks`).
- **내리기**: 종료일이 지나면 만료. 원문에서 근거가 사라지거나 페이지가 종료 문구·홈 리다이렉트·404 면 내린다. LLM 의 '종료' 답만으로는 내리지 않는다.
- **장애**: 렌더·네트워크 장애는 실패로 세지 않고 30분 뒤 재시도. 그 밖의 실패는 30분 → 1시간 … 최대 5번.

## OpenAI 토큰 절약

페이지마다 아래 순서로 판단하고, 앞에서 끝나면 OpenAI 를 부르지 않는다(`lgb.crawl_runs.detail->>'skip_reason'`).

| 순서 | 판단 | 결과 |
|---|---|---|
| 1 | 내용 해시 그대로 | 확인 시각만 갱신 (`same_content`) |
| 2 | 금액·율·날짜·카드사(사실 지문) 그대로 | 확인 시각만 갱신 (`same_facts`) |
| 3 | 이전 근거 인용이 새 페이지에 모두 있음 | 확인 시각만 갱신 (`evidence_still_present`) |
| 3-1 | 게시 혜택이 있는 다른 주소와 렌더 내용이 같음(12/03) | LLM 없이 이 주소의 혜택은 검증 대기 (`same_as_other_url`) |
| 4 | 금액·율이 없는 페이지(이미지 페이지 제외), 혜택 아닌 기사·라이브 | 혜택 없음, 14일 뒤 다시 (`no_benefit_numbers`, `not_benefit_article`) |
| 5 | 규칙으로 읽은 부분을 빼면 금액·율이 안 남음 | LLM 생략 (`rule_covered`) |
| 6 | 하루 예산 초과 | 다음 날로 미룸 (`daily_budget`) |
| 7 | 그 밖 | OpenAI 호출 |

- 렌더마다 바뀌는 잡음 XHR(메뉴·로그인·세션 ID·추천 목록 등)은 해시와 LLM 입력에서 뺀다(`XHR_NOISE`). 같은 페이지가 매번 추출되면 새 잡음이 생긴 신호다.
- 추출 지시(`SYSTEM_PROMPT`·스키마)를 바꾸면 버전(`EXTRACT_VERSION`)이 바뀌어 예산 절반 안에서 다시 추출된다.

## 설치

**로컬 n8n(5678)이 이미 있을 때**

1. `copy .env.example .env` 후 `N8N_API_KEY` 를 채운다(n8n → Settings → n8n API). OpenAI 는 n8n 의 `OpenAI account` 자격증명을 쓴다(다른 이름이면 `LGB_OPENAI_CRED_NAME`, 새 키면 `OPENAI_API_KEY`).
2. Postgres + Browserless: `npm run infra:up` (n8n 에서 `lgb-postgres:5432`, `lgb-browserless:3000` / PC 에서 Postgres `127.0.0.1:55433`)
3. `npm run deploy` — 자격증명을 만들고, 워크플로우 3개를 이름으로 찾아 덮어쓴 뒤 활성화한다.
4. 처음 확인: `/webhook/lgb-run?job=discover&force=1` → `/webhook/lgb-run?job=extract`

**n8n 까지 한 번에(Docker, 5679)**: `.env` 에 `N8N_ENCRYPTION_KEY`, `OPENAI_API_KEY` 를 채우고 `docker compose up -d`. 편집기 http://localhost:5679.

## 고치는 방법

- 워크플로우 JSON 은 생성물이다. 로직은 `n8n/lib/benefit-lib.cjs`, Code 노드 본문은 `n8n/entries.js`, 노드 구성은 `n8n/build.mjs`, 현황 화면은 `n8n/pages/status.html` 에서 고친 뒤 `npm test` → `npm run deploy`.
- Code 노드 코드에는 ECMAScript 기본 객체만 쓴다(n8n 샌드박스에 `URL`·`fetch` 등이 없음). `tests/sandbox.test.ts` 가 vm 컨텍스트로 확인한다.
- DB 변경은 새 번호의 `db/0NN_*.sql`(멱등)로 만들고, 실행 중인 DB 에 적용하고, 두 compose 파일의 initdb 마운트에 추가한다.
- DB 시나리오 테스트: `bash db/tests/run-scenario.sh` — 빈 임시 DB 에 `db/0*.sql` 을 순서대로 적용한 뒤 `db/tests/scenario.sql` → `PASSED lines: 22` (11/30 확인).
- 저장 데이터 일괄 처리(OpenAI 없음): `node n8n/tools/reverify.mjs`(전체 재검증), `node n8n/tools/renormalize.mjs`(정규화 규칙 재적용). 둘 다 미리 보기 후 `--apply`.
- 렌더 서비스가 멈추면 `docker restart lgb-browserless` (unhealthy 면 `lgb-autoheal` 이 자동 재시작).

## 파일

```
db/0NN_*.sql             스키마·함수·뷰 (번호 순서대로 적용, 001~027)
db/tests/scenario.sql    DB 시나리오 테스트
n8n/lib/benefit-lib.cjs  Code 노드 공용 로직 (추출·규칙 읽기·검증·변경 판단)
n8n/entries.js           Code 노드 본문 (//@@ 이름 단위)
n8n/browserless/render.js  렌더 스크립트 (XHR 가로채기, 숨은 탭·유의사항 펼치기)
n8n/pages/status.html    현황 페이지 틀
n8n/build.mjs            위 파일들을 합쳐 n8n/workflows/*.json 생성
n8n/deploy.mjs           n8n API 로 자격증명·워크플로우 등록·활성화
n8n/tools/               reverify.mjs · renormalize.mjs
docs/data-contract.md    받는 서비스용 데이터 계약
docs/collection-policy.md  수집 정책 (robots·빈도·저장 범위·중단 요청)
docs/sample-check-2026-11-26.md  게시 표본 20건 원문 대조
docs/history.md          11/23~11/26 작업 기록
docker/                  로컬 n8n 옆에 붙이는 Postgres·Browserless·autoheal
tests/                   vitest (npm test), tests/fixtures 는 실제 페이지 원문
```

## 운영 메모

- 로그인이 필요한 영역(복지몰 가격, 멤버십 쿠폰)은 수집하지 않는다. robots.txt 를 따르고, 렌더 요청은 3초에 1건.
- **이미지 페이지(11/30)**: 글에 금액·% 표기가 3개 미만이고 큰 본문 이미지가 있으면(베스트샵 이벤트 등) 이미지 영역을 최대 4장 고해상도로 찍어 **두 번 읽는다** — ① 이미지로 혜택 추출(근거 `source=image`) ② 이미지 글자를 그대로 옮긴 판독문. 이미지에서 읽은 값은 ② 판독문에 같은 인용·값이 있어야 통과하고 `payload.image_read = true` 로 나간다. 판독문은 `url_queue.image_text` 에 남겨 이미지가 그대로인 동안 다시 읽을 때 원문처럼 쓴다(`027`). 이미지 주소가 바뀌면 다시 읽는다. 글이 있는 기획전 안의 혜택 이미지는 읽지 않는다(비용).
- 발견은 13·19시에 실패하는 일이 잦다(11/26~28, 렌더 서버 경합으로 추정 — 원인 미확인). 재시도로 보완 중.
