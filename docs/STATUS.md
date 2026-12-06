# 진행 상황 (최근 한 일 · 진행 중 · 남은 일)

마지막 정리: 2026-12-07. 열린 PR은 `gh pr list --base jaegon`이 가장 정확하다. 이 문서와 다르면 그쪽을 믿고 이 문서를 고친다.
프로젝트 전체 안내는 [PROJECT_GUIDE.md](../PROJECT_GUIDE.md).

## 최근 끝낸 일

### 2026-12-07
- 주방 설계: 주방 영역 편집기(사각형 끌기·숫자·터치)와 영역 안에서만 배치, 고른 가전별 상태(3D 표시·치수 상자·배치 못 함), 예전 설계안을 새 규칙으로 다시 맞추기, 인덕션 BEI3HRBLE 설치 규칙, 집 불러오기 실패 안내, 설치 앱 캐시 누락 모듈 (PR #18, 자세한 건 [builtin-layout/PROGRESS.md](builtin-layout/PROGRESS.md)).
- Blender 렌더를 GPU로 (PR #17, `.env BLENDER_DEVICE=GPU`).

### 2026-12-06
- 팀 저장소 이전: jiye-1111/lg-ax-builtin → 2Jaegon/LG_HouseTwin (PR #10). 개발 PC는 GitHub 2Jaegon 계정 하나로 push·PR·머지.
- 기준·배포 브랜치를 `jaegon`으로: `jiye` 전체와 Gemini 전환(#7)을 `jaegon`에 합치고 깨진 테스트를 정리 (PR #11). 열린 #6·#8·#9는 base를 `jaegon`으로 바꿈.
- API 서버를 서울 Lightsail `HouseTwin`(고정 IP 54.116.67.76)에 새로 설치. 데이터는 새로 시작. 팀 저장소 읽기 전용 deploy key, 개발 PC에서 `ssh housetwin`으로 바로 배포.
- 웹을 Cloudflare Pages `lg-housetwin`(https://lg-housetwin.pages.dev)으로 다시 연결, 프로덕션 브랜치 `jaegon`.
- AI를 Gemini 무료 키로 전환: 하우니·도면 읽기 기본 모델 `gemini-3.5-flash-lite`. OpenAI는 크레딧이 없어 쓰지 않음.
- 할인은 재곤 님 실시간 방식(n8n → 구글 시트, `recommender/benefits.py`)을 기준으로, 예전 시트 저장본 할인은 `recommender/discounts.py`로 살림.
- 구글 로그인(팝업 방식)과 관리자 계정을 서버에 설정.
- 작업 속도: 테스트 병렬 실행이 기본(`-n auto`, 217초 → 59초), 코드 구조는 graphify 그래프부터 보기 (PR #12, AGENTS.md "빠르게 작업하기").
- 느린 테스트(`@pytest.mark.slow`)는 평소 `uv run pytest`에서 빠지고 PR 전 `uv run pytest --all`로 전부 (2분 18초 → 1분, PR #14). 배포 스크립트 테스트가 Windows에서 Git Bash를 찾게 고침.
- 어떤 AI 도구로 열어도 읽을 안내서 `PROJECT_GUIDE.md`와 이 문서 (PR #13). GEMINI.md·Cursor 규칙·Copilot 안내도 같은 곳을 가리킴.
- 도구별 설치·확인 [ai-setup.md](ai-setup.md)(ECC·스킬·graphify·claude-mem, Claude Code·Codex·Cursor·Gemini CLI·Antigravity 호환 표)와 작업 방식 [workflow.md](workflow.md). 개발 PC에 ECC 규칙(common·python) 설치.

### 2026-12-04
- 빌트인 주방 설계: 주방 전체에서 쓸 벽 고르기, 벽 앞 가구 유지/치우기, 화면에 그린 치수 = 설치·겹침 검사 치수, 싱크볼 상판 구멍·인덕션 높이·식기세척기 다리·천장 마감 (자세한 건 [builtin-layout/PROGRESS.md](builtin-layout/PROGRESS.md)).
- 도면 3D: 도면 기호로 욕실 설비·붙박이장·2중 창·주방 상판, 계단·엘리베이터 빼기, 발코니 난간, 방 이름·문 열림 방향.
- 스캔 3D: 벽 메시 구멍을 트인 곳으로, 비스듬한 스캔 돌리기, 바닥·통로, 일부만 찍은 스캔을 도면에 맞추기.
- 3D로 만들기 전에 설문, 실제 진행 게이지.

### 2026-12-03
- 할인 혜택 계산 API와 구글 시트 연동 (인수인계: [handoff/2026-12-03-benefits-handoff.md](handoff/2026-12-03-benefits-handoff.md)).
- 주방 전체·벽 한 면 설계 흐름(범위 → 벽 → 가전 → 배치안 미리보기 → 적용).

## 진행 중 (열린 PR, base `jaegon`)

| PR | 브랜치 | 내용 | 머지 전에 할 것 |
|---|---|---|---|
| #6 | `jiyeonson-app` (Codex PC) | 이어진 벽면 전체 선택, 가구 배치 길이 통합. 웹 v176 | API 서버도 같이 바뀌어서 웹·API를 함께 배포 |
| #8 | `claude/install-guide-conditions` (초안) | 받은 묶음 설치 설명서 조건을 판정·설치 전 확인 목록에 연결 | `jaegon`보다 200커밋 넘게 뒤라 최신을 먼저 합쳐야 함 |
| #9 | `claude/lidar-scan-error` (초안) | 라이다 오차 조사, 길이에 따라 커지는 스캔 마진, 원본 깊이 보정(시험) | 최신 합치기, 실제 원본 깊이 캡처로 확인 |


## 남은 일

### 지예가 직접 할 일 (로그인·권한 필요)
- 옛 저장소 jiye-1111/lg-ax-builtin 보관 처리, 거기 남은 열린 PR 닫기 (jiye-1111 권한).
- 옛 저장소용 매시간 복사 루틴 끄기.
- OpenAI를 다시 쓰려면 크레딧 충전 (지금은 Gemini로 충분).

### 기능
- 빌트인 주방 설계 ([builtin-layout/PROGRESS.md](builtin-layout/PROGRESS.md)의 "남은 것"이 원본):
  - 놓아 둔 가구·가전은 치우기 대상이 아님, 벽 하나 안에서 주방 구간만 고르기 없음.
  - 인덕션 자신의 판정 높이, 장에 든 인덕션의 후드·아래 가전 틈 계산.
  - 상부·하부 다른 색, 손잡이·유리 도어 재질, 조명, 백스플래시·바닥.
  - 아일랜드 쿡탑·싱크, 쿡탑 아래 오븐, 창 앞 싱크, 코너장, 천장 보·단차, 상판 타공 3D.
  - 자동 채움이 키큰장을 창 앞에 둘 수 있음(판정으로만 알림).
- 스캔: 텍스처 메시 USDZ(RoomPlan 벽 스캔이 아닌 것)는 벽을 못 읽는다. 고치지 않고 RoomPlan으로 다시 내보내 쓰기로 함.
- 사진 분석 API 실제 호출, 하우니 대화에서 설계 명령 부르기.

### 정리
- `apps/web/sw.js` 버전 충돌은 PR마다 큰 숫자 + 1로 맞춘다.
- 테스트 중 가끔 흔들리는 것: `test_ai_style`(환경 변수에 AI 키가 있으면 엔진이 바뀜), `tests/web/wifi.test.mjs` 시간 기준(PC 부하).
