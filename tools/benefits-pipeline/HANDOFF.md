# LG_benefits 인계 문서 (다른 AI 가 이어서 작업할 때 먼저 읽을 것)

작성 2026-11-30 (KST). 이 문서 → `CLAUDE.md`(작업 규칙) → `README.md`(구성·운영) → `docs/data-contract.md`(내보내는 데이터) 순서로 읽는다.

---

## 1. 한 줄 요약

LG전자 가전 할인 혜택(기획전·쿠폰·카드·간편결제·다품목·구독·이벤트)을 **수집·검증해서 다른 서비스(AI 서비스)에 API 로 넘기는 n8n 파이프라인**. 수집 전용이다.

---

## 2. 프로젝트 위치·환경 설정

### 위치
- 폴더: `C:\Users\aicam\Desktop\수업_AX_W\3차_프로젝트\LG_benefits` (Windows 10, 셸은 PowerShell·Git Bash 둘 다 씀)
- **git 저장소가 아니다.** 되돌릴 수단은 백업 `..\LG_benefits_backup_20261130.tar`(11/30 정리 전 전체) 뿐. 이어받으면 먼저 `git init` 후 첫 커밋을 권장(사용자 확인 후).

### 돌아가는 것 (Docker, 모두 이 PC)

| 컨테이너 | 역할 | 주소 |
|---|---|---|
| `n8n` (2.31.7) | 워크플로우 실행 | 편집기 `http://127.0.0.1:5678` (**localhost 말고 127.0.0.1 로 열어야 로그인 유지**) |
| `lgb-postgres` (postgres:16) | DB, 스키마 `lgb` | PC 에서 `127.0.0.1:55433`, n8n 에서 `lgb-postgres:5432`, 사용자·DB `lgb` |
| `lgb-browserless` (chromium v2.24.3) | 페이지 렌더 (동시 2, 대기 50) | n8n 에서 `lgb-browserless:3000` (PC 포트 없음) |
| `lgb-autoheal` | browserless 가 unhealthy 면 자동 재시작 | — |

- n8n 은 이미 떠 있던 것(네트워크 `n8n_default`), 나머지는 `docker/local-n8n.compose.yml` 로 붙였다 (`npm run infra:up`).
- n8n 까지 한 번에 띄우는 대안 스택: `docker-compose.yml` (n8n 5679) — 다른 PC 용.
- Docker 네트워크가 가끔 불안정하다. 렌더가 `ECONNREFUSED 172.18.0.3:3000` 으로 실패하면 browserless 가 잠깐 죽은 것(autoheal 이 살림). 오래가면 `docker restart lgb-browserless`.

### 비밀값 (`.env`, 프로젝트 루트) — **값을 출력·커밋하지 말 것**
`N8N_API_KEY`(n8n API), `OPENAI_API_KEY`, `POSTGRES_PASSWORD`, `BROWSERLESS_TOKEN`, `LGB_PG_PORT`, `LGB_API_KEY`(수집 데이터 API 헤더 `X-LGB-Key`), `SLACK_WEB_HOOK`. 양식은 `.env.example`. 스크립트는 `.env` 에서 읽기만 한다.

### n8n 워크플로우 (ID 고정)
| 이름 | ID |
|---|---|
| LGB 수집 (발견·추출·점검·만료) | `126FPtRxhyacyLYJ` |
| LGB API (검토·카드 순위) — 이름은 옛 이름 그대로(아래 주의) | `N07QkRUIhJLJbAo3` |
| LGB 오류 알림 | `VDa9yDbzo3dndRaj` (비활성이 정상 — 다른 두 워크플로우의 Error workflow 로 불림) |

### 처음 확인 (5분)
```powershell
docker ps --format "{{.Names}} {{.Status}}"          # 4개 Up
npm install; npm test                                 # 11/30 기준 218 passed
bash db/tests/run-scenario.sh                         # PASSED lines: 22
```
- 현황 페이지(사람이 보는 화면): `http://127.0.0.1:5678/webhook/lgb-review-list`
- 수집 데이터 API: `GET http://127.0.0.1:5678/webhook/lgb-benefits` (헤더 `X-LGB-Key`)
- 수동 실행: `GET /webhook/lgb-run?job=discover|extract|health` (`&force=1` 이면 허브 전부 발견)
- DB 상태 한 줄: `docker exec lgb-postgres psql -U lgb -d lgb -c "select lgb.collection_health();"`

---

## 3. 목적과 범위

**목적**: 공개된 LG 가전 할인 혜택을 **빠짐없이·정확하게·싸게** 모아, 검증된 것만 다른 서비스에 넘긴다.

**하지 않는 것 (2026-11-30 사용자 결정)**: 추천·카드 순위·가격 계산 API, 사람 검토(승인/반려·QA 라벨), 정확도·시연 도구 — 모두 지웠다. 받는 서비스가 할 일이다. "게시 수" 같은 지표에도 관심 없음. **새 작업은 수집 누락·정확도·비용에만 집중.**

**받는 쪽에 주는 것**: `GET /webhook/lgb-benefits`
- 기본 = 간결형(schema_version 2): 같은 혜택 한 건, 출처별 대상(기획전마다 행사 모델이 다름), 한글 라벨, 내부 기록·null 없음. 약 190KB.
- `?include=models,products`, `?format=full`(예전 전체 형태 1.2MB). 상세는 `docs/data-contract.md`.

---

## 4. 구조

```
[발견] 허브 5곳 렌더(더보기 펼침) → 상세 URL → url_queue     09·13·19시, 실패한 허브는 15분마다 최대 3번 재시도
[추출] 큐에서 5건 렌더 (본문 + XHR + 숨은 탭·유의사항)          3분마다
   ├ 규칙으로 읽기 (LLM 없음): 상품 목록, 카드·간편결제 줄, 이벤트 안내 블록, 번들 짝
   ├ 바뀐 게 없으면 확인 시각만 갱신 (내용 해시 → 사실 지문 → 근거 인용 그대로)
   ├ 바뀌었으면 OpenAI 추출 (gpt-5.4-nano, 하루 100만 토큰)
   └ 이미지 페이지(글에 금액 없음): 이미지 영역 캡처 → 두 번 읽기(추출 + 글자 판독, gpt-5.4-mini)
[검증] 공식 출처·숫자 근거·혜택 값·제목 근거·규칙 검사·기간·대상 제품·받는 조건 원문·세부 조건·원문 일치
   ├ 모두 통과 → 게시 (lgb.published_benefits)  └ 하나라도 실패 → 검증 대기 (다시 읽을 때마다 자동 재검증)
[제공] GET /webhook/lgb-benefits
[점검] 매일 06시 링크 확인 · [만료] 추출 때마다 · [재수집] 게시 페이지 6시간, 월·반월 출처는 매월 1일 02시 이후 한 번 더
[알림] 오류·수집 상태 변화 → Slack
```

### 파일 지도 (고칠 곳)
| 파일 | 내용 |
|---|---|
| `n8n/lib/benefit-lib.cjs` | Code 노드 공용 로직 전부 (추출 요청·응답, 규칙 읽기, 검증, 변경 판단, 간결형 내보내기 `compactExport`) |
| `n8n/entries.js` | Code 노드 본문 (`//@@ 이름` 단위: prepare-page, finalize-extraction, shape-export …) |
| `n8n/build.mjs` | 노드 구성·트리거·설정 노드 기본값(`SETTINGS`) → `n8n/workflows/*.json` 생성 |
| `n8n/browserless/render.js` | 렌더 스크립트 (`collectLinks`, `isLoadMore` 는 테스트용으로 export, 브라우저 안에서 문자열로 실행) |
| `n8n/pages/status.html` | 현황 페이지 틀 (읽기 전용) |
| `n8n/deploy.mjs` | n8n API 로 자격증명·워크플로우 등록 (**이름으로** 기존 것을 찾아 덮어씀) |
| `n8n/tools/` | `reverify.mjs`(저장 혜택 전체 재검증), `renormalize.mjs`(정규화 규칙 재적용) — 둘 다 미리 보기 후 `--apply` |
| `db/001~027_*.sql` | 스키마·함수·뷰. 번호 순서대로 적용 |
| `db/tests/scenario.sql`, `db/tests/run-scenario.sh` | DB 시나리오 테스트 |
| `tests/*.test.ts` | vitest. `sandbox.test.ts`·`vision.test.ts`·`export.test.ts` 는 Code 노드를 n8n 과 같은 vm 컨텍스트에서 돌림 |
| `docs/` | `data-contract.md`(받는 쪽 계약), `collection-policy.md`(robots·빈도·중단 요청), `architecture.md`(초기 설계), `history.md`(11/23~26 작업 기록), `sample-check-2026-11-26.md`(표본 20건 대조) |

### 최근 마이그레이션
| 번호 | 내용 |
|---|---|
| 022 | 발견 결과 기록(`log_discovery`) + 수집 상태에 발견 문제 |
| 023 | 게시 페이지 6시간 재확인 (`sweep_expiry`) |
| 024 | 다시 읽을 때 원문으로 채운 값 반영 |
| 025 | 발견 실패 허브만 15분마다 최대 3번 재시도 (`retry_hubs`) |
| 026 | 이벤트 상세(EV) 링크 발견 + 월·반월 출처 월초 재수집 (`sweep_expiry` 최신본) |
| 027 | 이미지 판독문 저장 (`url_queue.image_text/image_hash`, `with_image_text`, `claim_queue` 최신본) |

---

## 5. 작업 규칙 (요약 — 원문은 `CLAUDE.md`)

1. **워크플로우 JSON 은 직접 고치지 않는다.** lib·entries·build·status.html 을 고치고 `npm test` → `npm run deploy`.
2. **배포는 n8n 화면의 "설정" 노드 값을 유지**한다. 기본값으로 되돌릴 때만 `node n8n/deploy.mjs --reset-settings`.
3. **DB 변경은 새 번호 `db/0NN_*.sql`** (멱등: `create or replace`·`if not exists`). 실행 중인 DB 에 적용하고 `docker-compose.yml`·`docker/local-n8n.compose.yml` 두 곳 initdb 마운트에 추가, `scenario.sql` 에 블록 추가.
4. **TDD**: 버그는 재현 테스트 먼저, 기능은 실패 테스트 먼저. 완료 주장 전에 `npm test` + 실제 실행 결과 확인.
5. **추측으로 채우지 않는다.** 대상 제품·조건·금액은 원문·상품 데이터로 확인된 것만. 모르면 비우고 검증 대기. 조건은 지우지 않는다(지우면 혜택이 커 보임). 중복 가능 여부를 모르면 합산하지 않는다.
6. **LLM 결과는 그대로 믿지 않는다.** 숫자는 원문 인용 검사, 대상·조건은 `normalizeEligibility`, 분류는 `lintBenefit`·`fixCategory`.
7. **OpenAI 토큰 절약이 최우선.** LLM 없이 판단할 수 있으면 규칙으로. 추출 지시(`SYSTEM_PROMPT`·스키마)를 바꾸면 `EXTRACT_VERSION` 이 바뀌어 **모든 페이지가 다시 추출**된다(예산 절반 안에서) — 페이지별 안내는 `buildLlmRequest` 의 사용자 글에 붙이면 버전이 안 바뀐다.
8. **사용자 응대**: 한국어 대화체(~요), 짧게, 중간 진행 안내까지 한국어. 시스템을 바꾸는 작업(설치·삭제·설정 변경)은 미리 보여 주고 확인받는다. 모호하면 질문을 한 번에 묶고 추천 답을 붙인다.

### 실제로 사고 난 함정
- **n8n Code 노드 샌드박스에는 `URL`·`URLSearchParams`·`structuredClone`·`fetch` 가 없다.** 일반 Node 테스트는 통과하고 n8n 에서 조용히 실패한다(11/24~26 발견 0건 사고). Code 노드 코드는 ECMAScript 기본 객체만, vm 테스트로 확인.
- **셸 heredoc·`node -e`·`sed` 안에 정규식·`\n` 을 넣지 않는다.** 백슬래시가 사라진다(이번 세션에도 026 정규식에서 재발). 코드 조각은 Write/Edit 도구나 스크립트 파일로.
- **Git Bash 에서 `docker exec n8n node /tmp/…`** 는 경로가 Windows 경로로 바뀐다 → `MSYS_NO_PATHCONV=1`.
- **deploy 는 워크플로우를 이름으로 찾는다.** 이름을 바꾸면 새 워크플로우가 생겨 웹훅이 겹친다(그래서 API 워크플로우 이름이 옛 이름).
- **Code 노드가 입력보다 많은 항목을 내보내면 `pairedItem` 을 직접 붙여야** 다음 노드의 `itemMatching` 이 동작한다(Prepare page 의 이미지 두 번 읽기).
- 렌더 서버 동시 2개. 발견·추출·재시도가 몰리면 browserless 가 죽는다(13·19시 발견 실패가 잦은 이유로 추정).

---

## 6. 현재 상태 (2026-11-30 12시 기준)

| 항목 | 값 |
|---|---|
| 테스트 | `npm test` 218 passed, DB 시나리오 22줄 |
| 대기열 | 239 페이지 (출처 44곳) |
| 게시 (API 로 나감) | 161 버전 → 간결형 115건 |
| 검증 대기 | 442건 — 사유: 규칙 검사 114 · 대상 제품 110 · 세부 조건 65 · 숫자 근거 65 · 혜택 값 42 · 기간 26 · 받는 조건 원문 11 |
| 오늘 LLM 토큰 | 99.9만 / 100만 (예산 소진 → 새 추출은 00:10 이후) |
| 수집 상태 | ok |

### 11/26~11/30 에 한 일 (자세한 건 README·docs/history.md)
- 발견 0건 사고(샌드박스 `URL` 없음) 수정, LLM 의 '종료' 판단으로 만료시키던 문제 수정, 렌더마다 바뀌는 XHR 로 LLM 과다 호출 수정.
- 검증에 '혜택 값'·'제목 근거' 추가, 이벤트 블록 연도·대상 읽기 개선, 규칙 항목 ID 보호.
- 수집 외 기능 삭제(추천·카드 순위·사람 검토·QA·정확도 도구, lib 함수 14개), 현황 페이지 읽기 전용.
- 현황 페이지 빈 화면(발견 기록 키 null) 수정.
- 발견 실패 허브 재시도(025), 베스트샵 이벤트 카드·data-href 링크·'더보기' 처리, LG.com 이벤트(EV) 링크 규칙, 월초 재수집(026) — 발견 링크 70 → 94개, 새 페이지 26개.
- 이미지 페이지 두 번 읽기(027) + 이미지 전용 모델 `llm_vision_model = gpt-5.4-mini`.
- 수집 데이터 API 간결형(schema_version 2) 기본화.

---

## 7. 남은 작업 (우선순위 순)

### 바로 확인할 것 (결과를 아직 못 봄)
1. **이미지 페이지 재추출 결과 (11/30 → 12/1 00:10 이후)**: 베스트샵 이벤트 4곳(`EV11113000` 쿠폰팩, `EV11089001`, `EV11076007`, `EV11115001`)을 mini + "혜택은 첨부 이미지에 있다" 안내로 다시 읽는다. 11/30 에는 nano 가 `NOT_A_BENEFIT_PAGE` 로 답했다. 확인:
   ```sql
   select regexp_replace(p.source_url,'.*/','') ev, v.payload->>'title', v.payload->>'max_benefit_amount', v.status, v.payload->>'image_read', left(v.review_reason,80)
     from lgb.benefit_versions v join lgb.benefit_programs p on p.id = v.program_id
    where p.source_url ~ 'EV11(113000|089001|076007|115001|066005)$' order by v.created_at desc;
   ```
   OpenAI 원문 응답은 n8n 실행 기록(Executions → "OpenAI 추출" 노드)에서 본다.
2. **월초 재수집 첫 작동 (12/1 02:00 이후)**: 카드 할인(`lge_card`)·구독 카드 등 월·반월 출처의 `last_fetched_at` 이 12/1 02시 이후로 바뀌었는지.
3. **11/30 10:27 렌더 장애로 실패한 새 페이지 15개**의 자동 재시도 결과(대부분 베스트샵 이벤트, 이미지 페이지라 위 1번과 같은 경로).

### 개선 과제
| 순위 | 과제 | 메모 |
|---|---|---|
| 1 | **13·19시 발견 실패 원인** | 11/26~28 다섯 번 중 네 번 실패, 9시는 늘 성공. 렌더 서버(동시 2) 경합 추정 — 확인 안 함. 재시도(025)로 보완 중. 후보: 발견 시각을 추출과 겹치지 않게, 발견 중 추출 건수 줄이기, browserless 동시 수 조정(설정 변경이라 사용자 확인) |
| 2 | **이미지 혜택이 게시까지 가는지** | 이미지에서 읽은 값은 판독문으로 확인돼도 '대상 제품'(페이지 상품 목록 없음)에서 막혀 대기로 남는다(EV11066005). 이미지 판독문의 '대상 모델' 칸을 대상 확정 근거로 쓸지 결정 필요(추측 금지 원칙과 함께) |
| 3 | **검증 대기 442건 원인별 점검** | 규칙 검사·대상 제품이 많다. 추출이 틀린 것만 고치고 페이지에 정보가 없는 것은 그대로(11/24·11/26 점검 방식, `docs/sample-check-2026-11-26.md`) |
| 4 | LLM 예산 | 하루 100만 토큰이 자주 찬다(이미지 페이지 1곳 ≈ 1.6~2.1만). 사용자에게 상향 여부 확인 |
| 5 | 글이 있는 기획전 안의 혜택 이미지 | 비용 때문에 안 읽음(이미지 페이지만). 누락이 크면 검토 |
| 6 | 정리 | DB 에 쓰지 않는 검토·QA 함수·테이블(`apply_review*`, `qa_*`)이 남아 있음(데이터 보존 위해 둠). 지우려면 사용자 확인 |

---

## 8. 알려진 주의점

- 이미지 판독은 숫자·날짜는 정확하지만 한글은 틀릴 때가 있다(nano: '워시콤보'→'위시품보'). 이미지에서 읽은 혜택은 API 에 `image_read: true`.
- 같은 혜택이 기획전마다 따로 저장된다(카드 7% ×17). DB·현황 페이지는 따로, API 간결형만 한 건으로 합친다 — 대상은 출처별.
- 조건 문장에 상투 문구("당사 사정에 따라 변경")가 섞여 있다. 규칙상 지우지 않는다.
- 현황 페이지의 '검증 통과' 숫자는 같은 혜택을 합친 줄 수(예: 123)라 DB 게시 버전 수(161)와 다르다.
- 로그인이 필요한 영역(복지몰·멤버십 쿠폰)은 수집하지 않는다. robots.txt 를 따르고 렌더는 3초에 1건.

---

## 9. 자주 쓰는 명령

```powershell
npm test                                   # vitest (빌드 한 번 + 테스트)
npm run deploy                             # 빌드 → n8n 등록·활성화 (설정 노드 값 유지)
bash db/tests/run-scenario.sh              # DB 시나리오 (임시 DB, 운영 DB 무관)
node n8n/tools/reverify.mjs                # 저장 혜택 재검증 미리 보기 (--apply 로 적용)
node n8n/tools/renormalize.mjs             # 정규화 규칙 재적용 미리 보기 (--apply 로 적용)
```

```bash
# DB 마이그레이션 적용 (Git Bash)
docker exec -i lgb-postgres psql -U lgb -d lgb -v ON_ERROR_STOP=1 -q < db/0NN_이름.sql
# 특정 페이지 강제 재추출
docker exec lgb-postgres psql -U lgb -d lgb -c "update lgb.url_queue set content_hash=null, facts_hash=null, last_extracted_at=null, next_fetch_at=now() where url='…';"
# 렌더 시험 (n8n 컨테이너 안에서 browserless 호출)
MSYS_NO_PATHCONV=1 docker cp n8n/browserless/render.js n8n:/tmp/render.js
```
