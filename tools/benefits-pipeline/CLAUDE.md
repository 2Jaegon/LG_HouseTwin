# LG_benefits 작업 규칙

LG 가전 할인 혜택을 수집·검증해서 다른 서비스에 넘기는 데이터 파이프라인(수집 전용). 받는 쪽은 `GET /webhook/lgb-benefits` 만 읽는다.
추천·카드 순위·사람 검토·정확도 측정 같은 서비스 기능은 만들지 않는다(11/30 정리). 할 일은 수집이 빠짐없이·정확하게·싸게 되는 것.
구성·사용법은 README.md, 설계 배경은 docs/architecture.md.

## 일하는 방식 (karpathy-guidelines + superpowers)

1. **먼저 생각** — 가정은 밝히고, 해석이 여럿이면 고르기 전에 말한다. 더 단순한 방법이 있으면 제안한다.
2. **단순하게** — 요청받은 것만. 한 번 쓰는 추상화·설정값을 만들지 않는다.
3. **필요한 곳만 수정** — 바꾼 줄은 모두 요청과 이어져야 한다. 옆 코드 "개선" 금지, 내가 만든 찌꺼기만 정리.
4. **검증 가능한 목표** — 작업을 "테스트가 통과하면 끝"으로 바꿔서 진행한다.
   - 버그: 재현 테스트 먼저 → 실패 확인 → 고침 (superpowers: systematic-debugging, test-driven-development)
   - 기능: 실패하는 테스트 먼저 → 최소 구현 (superpowers: test-driven-development)
   - 여러 단계 작업: 짧은 계획(단계 → 확인 방법)을 먼저 (superpowers: writing-plans)
5. **완료 주장 전 검증** — "됐다"고 말하기 전에 그 메시지 안에서 `npm test` 와 실제 실행 결과를 확인한다 (superpowers: verification-before-completion).

## 이 프로젝트의 규칙

- **워크플로우 JSON 은 직접 고치지 않는다.** 로직은 `n8n/lib/benefit-lib.cjs`, Code 노드 본문은 `n8n/entries.js`, 노드 구성은 `n8n/build.mjs`, 현황 화면은 `n8n/pages/status.html`. 고친 뒤 `npm test` → `npm run deploy`.
- **배포는 n8n 화면의 "설정" 노드 값을 유지한다.** 기본값으로 되돌릴 때만 `node n8n/deploy.mjs --reset-settings`.
- **DB 변경은 새 번호의 `db/00N_*.sql`** (멱등하게, `create or replace`·`if not exists`). 만든 뒤 실행 중인 DB 에 적용하고 두 compose 파일의 initdb 마운트에도 추가.
- **OpenAI 토큰 절약이 최우선.** LLM 없이 판단할 수 있으면 규칙으로 한다(사실 지문, 상품 목록 응답, 화면 상품 카드, '대상 제품' 안내 칸). 모델은 설정 노드의 `llm_model`(기본 gpt-5.4-nano), 하루 예산 `llm_daily_token_budget`.
- **LLM 결과는 그대로 믿지 않는다.** 숫자는 원문 근거 검사, 대상 제품·조건은 `normalizeEligibility`, 분류는 `lintBenefit` 를 거친다. 규칙 검사·검증 규칙과 추출 지시(`SYSTEM_PROMPT`·스키마)는 배포만 하면 저장 데이터에 자동 반영된다(다시 읽을 때 `verifyAndSettle` 로 재검사, 지시 버전 `EXTRACT_VERSION` 이 바뀌면 예산 절반 안에서 재추출). 대상 제품·조건·분류를 고치는 정규화 규칙(`normalizeEligibility`·`fixCategory`)을 바꿨을 때만 `node n8n/tools/renormalize.mjs` 로 미리 보고 `--apply`.
- **절대 추측으로 채우지 않는다.** 대상 제품·조건·금액은 페이지 원문·상품 데이터로 확인된 것만 쓴다. 확인 못 하면 비워 두고 '검증 대기'로 둔다. 고객에게는 엄격 검증(`verifyBenefit`)을 모두 통과한 혜택만 노출한다.
- **추측보다 보수적으로.** 조건을 지우면 혜택이 커 보이므로 지우지 않고 표시만 한다. 중복 가능 여부를 모르면 합산하지 않는다.
- **Code 노드 코드(lib·entries)에는 ECMAScript 기본 객체만 쓴다.** n8n 샌드박스에는 `URL`·`URLSearchParams`·`structuredClone`·`fetch` 등이 없다(있는 것: Buffer·setTimeout·TextEncoder·btoa 등). 일반 Node 테스트는 통과해도 n8n 에서 조용히 실패한다 — `tests/sandbox.test.ts` 처럼 vm 컨텍스트로 확인.
- **heredoc 안에 정규식·`\n` 을 넣지 않는다.** (bash heredoc + 템플릿 문자열에서 백슬래시가 사라진 사고가 여러 번 있었다) 코드 조각은 파일로 쓰고 Edit/Write 도구를 쓴다.
- **로컬 서비스**: n8n `http://127.0.0.1:5678`(편집기는 127.0.0.1 로 열어야 로그인 유지), 현황 페이지 `/webhook/lgb-review-list`, Postgres `127.0.0.1:55433`, 컨테이너 `lgb-postgres`·`lgb-browserless`(멈추면 `docker restart lgb-browserless`).
- 사용자에게는 한국어 대화체로 짧게. 시스템을 바꾸는 작업(설치·삭제·설정 변경)은 미리 보여 주고 확인받는다.
