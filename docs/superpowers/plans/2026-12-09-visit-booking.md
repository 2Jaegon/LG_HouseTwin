# 방문 스캔 신청·배정 구현 계획

**목표:** 방문 스캔 신청에 필수/선택 항목, 상태(접수→배정→방문 예정→완료/취소), 관리자 배정, 기사 내 배정을 붙인다.
**설계:** `docs/superpowers/specs/2026-12-09-visit-booking-design.md`

## 지킬 것
- 상태 규칙은 `Service`(`service_visits.py`)에만. 웹은 보여 주기만 한다.
- 예전 신청(`preferred_at`, 토큰 없음, 기사 없음)도 깨지지 않게 `.get`으로 읽는다. 운영 데이터는 옮기지 않는다.
- 설치 상담(`kind: install`)은 건드리지 않는다.

## 놓치기 쉬운 것
1. 접수 번호만 알고 남의 신청을 보거나 취소하기 → 403/404, 고객 정보 없음
2. 두 기사가 같은 신청을 동시에 맡기 → 뒤의 사람 409
3. 취소된 신청이나 남의 배정 건으로 스캔 올리기 → 막힘
4. 승인 안 된 기사에게 배정 → 422
5. 지난 날짜·2주 넘는 날짜 신청 → 422

## 작업 1: 서버 (tests/integration/test_visits.py)
- `POST /api/requests` (`VisitIn`: name, contact, address, preferred_date, preferred_slot?, scope?, note?, agree) → 201, `access_token` 포함
- `GET /api/requests/{rid}?k=` · `POST /api/requests/{rid}/cancel?k=` (로그인한 신청자도 됨)
- `GET /api/requests`: 관리자 전부, 기사는 설치 상담 + 내 배정 + 안 맡은 방문 신청. 목록에는 `access_token` 없음, `technician {name, center}` 있음
- `PATCH /api/requests/{rid}` (기사·관리자) `{technician_id?, visit_at?, status?: "canceled"}`
- `create_project_from_usdz`: 취소·남의 배정 막기, 안 맡은 건 맡기
- 기존 테스트(`test_accounts.py`, `test_api_flow.py`)의 신청 본문에 날짜·동의 추가

## 작업 2: 웹 도우미 (tests/web/visit.test.mjs)
- `buildVisitDays(now)` 내일부터 7일, `VISIT_SLOTS`, `checkVisitRequest`(날짜·동의 필수), `toRequestPayload`, `formatPreferred(r)`, `VISIT_STATUS`(5개 + designed), `visitStep(status)`

## 작업 3: 화면
- 고객 `#/r`: 새 항목, 진행 단계 막대, 담당 기사·확정 시간, 두 번 눌러 취소
- 기사 `#/t`: 내 배정(전화·지도·시간 확정·스캔 등록), 안 맡은 신청(내가 맡기)
- 관리자 `#/admin`: 방문 신청 | 기사 관리 탭, 카드마다 기사 고르기·방문 시간·저장·취소
- `sw.js` VERSION, e2e 동의 체크, `docs/specs/accounts.md` 고치기

## 작업 4: 확인
- 관련 테스트 → 화면 PC·폰 스크린샷(따로 띄운 임시 저장소, 8010 아닌 포트) → `git merge origin/jaegon` → `uv run pytest --all` → 머지·배포
