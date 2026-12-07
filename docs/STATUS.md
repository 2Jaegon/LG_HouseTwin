# 진행 상황 (최근 한 일 · 진행 중 · 남은 일)

마지막 정리: 2026-12-07. 열린 PR은 `gh pr list --base jaegon`이 가장 정확하다. 이 문서와 다르면 그쪽을 믿고 이 문서를 고친다.
프로젝트 전체 안내는 [PROJECT_GUIDE.md](../PROJECT_GUIDE.md).

## 최근 끝낸 일

### 2026-12-07
- 도면 중심 구조 + 스캔 디테일 통합 보정 및 전체 UI 개선 (PR #28, 웹 `lgb-shell-v189`):
  - 도면+스캔 병합: 벽 구조·치수·전체 바닥은 도면 기준으로 고정하고(부분 스캔 바닥 비움, 난간·상판 낮은 벽 높이 유지, 스캔 안 한 방 욕실 설비·붙박이장 반영), 스캔은 천장·창턱·바닥부터 크게 뚫린 통로(`opening`)와 가구·설비를 도면 벽 안쪽 면·각도에 맞춰 보정(`planfit.calibrate_scan_objects`)해 얹음.
  - 스캔 변환·방향: 아치·곡선형 벽 메시 구멍을 열 겹침으로 묶어 트인 곳으로 인식(`converter._wall_holes`), 벽 없는 텍스처 메시 USDZ 안내(`SCAN_NO_WALLS`) 및 도면 동시 업로드 시 도면 구조 폴백, Windows 한글 경로 USDZ 열기, 스캔 변기 깊이 축·벽 등지기 방향 보정(`orient.fix_wall_facing_fixtures`).
  - 도면 읽기: 문 없는 방 앞 2짝 구분선 문을 양개문으로 열기(`plan_spaces.open_sealed_rooms` two_leaf 지원), 계단실과 막힌 벽 너머 현관 신발장·수납칸 유지(`plan_spaces.drop_shared`).
  - 오류 안내·렌더·UI: 도면 업로드 5xx 재시도, `snapshot` 재질 복원 `finally` 보장, 첫 화면 하이브리드 슬롯 안내·3D 스튜디오 레이아웃·인스펙터 정합 카드 고도화(PR #31 홈 디자인 direction 유지).
- 주방 설계: 주방 영역 편집기(사각형 끌기·숫자·터치)와 영역 안에서만 배치, 고른 가전별 상태(3D 표시·치수 상자·배치 못 함), 예전 설계안을 새 규칙으로 다시 맞추기, 인덕션 BEI3HRBLE 설치 규칙, 집 불러오기 실패 안내, 설치 앱 캐시 누락 모듈 (PR #18, 자세한 건 [builtin-layout/PROGRESS.md](builtin-layout/PROGRESS.md)).
- Blender 렌더를 GPU로 (PR #17, `.env BLENDER_DEVICE=GPU`).
- 도면 3D(1단계), 지예가 찾은 다섯 가지 (PR #21): 엘리베이터 옆 벽이 난간 높이로 낮아지던 것(코어를 빼기 전 외곽으로 발코니 판정), 양문을 3D·걷기에서 반 폭 두 짝으로, 장롱을 도면 칸막이 선으로 문짝 수를 읽어 두 짝씩 나누고 큰 열림 호 없앰, 평면도 벽 길이 글자가 겹치면 긴 벽 먼저 두고 겹치는 건 뺌, 변기·붙박이장 앞뒤가 반대이던 것(`plan_fixtures.yaw_with_back`). Gemini가 혼잡하면 3초 쉬고 한 번 더(`PLAN_AI_BUSY_WAIT_S`), 가벼운 모델로 넘어가도 창은 그림에서 찾음. 인수인계 [handoff/2026-12-07-plan-stage1.md](handoff/2026-12-07-plan-stage1.md).
- API 서버 배포: PR #21 머지 `20d99cf4`까지 (2026-12-07, `/api/health` ok). 웹은 `lgb-shell-v181`.
- 스캔 3D(2단계): 스캔을 도면에 맞출 때 벽 가운데 줄 대신 스캔이 잰 면으로 견줌(`plan_place.scan_faces`, `Wall.face_side`). 스캔 벽이 도면보다 7~31 cm 안쪽처럼 보이던 건 이 두께 반(8 cm) 어긋남이었음. 배율 1.03 → 1.00, 스캔 면과 3D 벽 차이 평균 8.7 cm → 0. 평면도 글자 깨짐(SVG 글자 크기를 m로 줘서 크롬이 잘못 잼, `plan.js svgText`), 2.8 m 트인 통로를 큰 문으로 그리던 것, 1.3 m 넘는 문은 2D에서 양문 두 짝, 2.4 m 넘는 스캔 문은 바닥까지 유리문 (PR #19).
- 3D로 만드는 중 게이지 (PR #26, 웹 `lgb-shell-v182`): 게이지가 그린 횟수만큼만 가서 화면이 느리면 7초짜리가 46초 걸리고 탭이 뒤에 있으면 집이 열리지 않던 것을, 실제 시간만큼 가게 하고 타이머로도 밀게 고침(`makegauge.js`). 운영에서 화면 그리기를 멈춘 채로 9.3초에 열리는 것 확인. 서버는 그대로라 API 배포 없음.
- 스캔으로 3D 만들기 운영 점검(2026-12-07 03시): 스캔만(강의실 샘플, 지예 집 RoomPlan)과 스캔 + 도면 모두 서버는 정상(201). 스캔 + 도면은 아직 예전 방식이라 "이 벽이 도면보다 9cm 바깥쪽" 묻는 줄이 뜬다. 새 규칙(벽은 도면)은 열린 PR #24. 점검하며 만든 시험용 집 p_012 ~ p_019가 운영에 남아 있다.
- AGENTS.md·CLAUDE.md에 빠진 명령과 구조 설명 보탬 (PR #25). VS Code 세션에서 `uv`·graphify가 안 되던 까닭과 푸는 법은 [ai-setup.md](ai-setup.md) 5장.
- 연결 실패·서버 오류 알림 (PR #23, 웹 `lgb-shell-v183`): "Failed to fetch" 대신 "서버에 연결하지 못했어요"로, 서버 500에도 CORS 헤더(서버 쪽은 API 배포 뒤 반영). 어떤 요청이 실패했는지는 못 찾았다: 운영의 스캔 + 도면 집에 벽지·바닥 16가지를 다 적용해도 전부 200. 서버를 다시 켜던 시간대의 연결 끊김으로 본다.
- 도면·스캔 3D 구조 (PR #24, 웹 `lgb-shell-v184`), 지예가 짚은 것들. 규칙: 벽의 구조와 크기는 도면, 스캔은 디테일과 물건 ([specs/fit-rules.md](specs/fit-rules.md) '도면과 스캔이 다를 때').
  - 스캔 + 도면: 도면 벽을 스캔 쪽으로 밀고 스캔 벽을 새로 달던 것을 그만둠(벽 90장 → 도면과 같은 85장). 스캔에서 뚫린 곳(거실·주방 사이)은 막지 않음. 스캔이 안 본 욕실의 변기·세면대·욕조와 붙박이장을 도면 자리 그대로 놓음(전에는 버림). "도면대로·스캔대로" 묻는 줄은 뜨지 않음.
  - 도면만: 발코니 짧은 옆벽까지 난간 높이로 낮추던 것을 긴 앞쪽만. 복도에서 침실 둘로 가는 전실 입구(문 두 짝)를 창으로 읽어 벽으로 막던 것을 문으로(`plan_spaces.open_sealed_rooms`).
  - 채광: 켜면 집 전체가 그늘이라 바닥이 평소의 60 %까지 어두워져 까맣게 보이던 것을 92 %로(거실 마루 125,108,90 → 191,176,155). 창으로 든 볕 자리는 그대로 보임.
- 네 명 작업 방식: 브랜치 `taeboshim`·`yumin`·`jiyeonson-app`·`claude/<기능>` → PR → `jaegon`. PC마다 `bash scripts/setup-pc.sh <내 브랜치>` 한 번(jaegon 직접 push를 막는 훅, 설치). 직접 옮길 파일, 서버 반영 방법까지 [team.md](team.md) (예전 `two-pc.md`).
- 머지하면 API 서버도 자동 배포 (GitHub Actions `deploy-api.yml`, 서버 코드가 바뀐 머지만). 저장소 기본 브랜치를 `main`에서 `jaegon`으로 바꿈. 그래서 PR을 `jaegon`에 머지하기만 하면 웹·API가 다 나간다 ([team.md](team.md) 6장).
- 첫 화면 정리 (PR #31, 웹 `lgb-shell-v185`): 소개 글을 한 문장에 한 줄, 제목을 "우리 집에 LG 빌트인을 먼저 놓아 보세요"로, "LiDAR 셀프 스캔…" 배지(3D 만드는 중 화면의 같은 꼬리표도)·반투명 유리 상자·버튼 번짐 그림자 제거, 휴대폰에서 올리기 상자가 사진을 덮지 않게. 로그인 창과 가입 설문은 이어서 ([handoff/2026-12-07-home-login-survey.md](handoff/2026-12-07-home-login-survey.md)).
- 로그인 창 (웹 `lgb-shell-v186`): 로그인에서 고객·기사 고르기를 없앰(서버가 계정으로 앎). 왼쪽 사진 + 오른쪽 입력, 가입은 고객이 기본이고 기사 가입은 아래 링크, 배경 흐림 제거, 보내는 동안 "확인 중…". 화면 내용은 `apps/web/js/authview.js`.
- 가입 설문 (웹 `lgb-shell-v187`, API 배포 포함): 새 고객에게 목적과 관심 가전을 묻고, 첫 화면 순서·편집기 제품 순서·집 설문의 "살 가전"에 쓴다 ([specs/accounts.md](specs/accounts.md) '가입 설문'). 전에 가입한 계정에는 묻지 않고 계정 메뉴 "내 관심 설정"에서 연다.
- 가입·로그인 창 점검 (웹 `lgb-shell-v188`, `ui-ux-pro-max`): 칸을 잘못 채우면 서버의 원본 JSON과 입력한 비밀번호가 화면에 보이던 것 고침(`core.js` `api()`는 목록 오류를 "입력한 값을 다시 확인해 주세요"로 바꿈). 오류는 해당 칸 아래 우리말로, 비밀번호 "보기", 로그인 창 첫 초점은 이메일(터치 기기 제외), 설문 칩을 눌러도 키보드 초점 유지. 로컬에서 화면을 점검할 때는 브라우저 HTTP 캐시를 끈다(로컬 서버가 `Cache-Control`을 안 보내 옛 JS가 섞일 수 있음). 남은 것: 편집기에서 집 불러오기에 실패한 뒤 창 크기를 바꾸면 콘솔 오류(`remodel.js` `placeSlots`), 구글 가입 흐름은 실제 화면 미확인.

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

### 도면·스캔 3D 남은 것 (2026-12-07)
- API 서버는 이제 머지하면 자동으로 배포된다. 배포 뒤에도 전에 만든 집은 옛 모양 그대로라 도면을 다시 올려야 한다.
- 지예 확인 필요: 발코니 긴 앞쪽 벽 6장은 12-04 규칙대로 난간 높이 1.2 m다(도면에 바깥 창이 안 그려진 발코니). "벽이 반만 섬"으로 보이면 천장까지 세우고 통창을 다는 쪽으로 바꿀 수 있다.
- 두 짝 문 수납장 둘(복도 쪽, 침실 쪽)은 문 없는 막힌 칸으로 나온다. 붙박이장으로 읽히지 않음.
- 치수 32곳 중 31곳이 10 mm 안. 남은 한 곳(90 mm)은 도면 자체 숫자가 서로 안 맞음 ([plan-dims/README.md](plan-dims/README.md)).
- 주방 상판 옆 바 벽(w16)은 12-04 규칙대로 0.9 m 허리벽 유지. 엘리베이터 위 바깥에 닿는 벽 1.08 m는 난간 1.2 m로 둠.
- 3D 양문 가운데 문틀이 살짝 두 겹.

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
- 테스트 중 가끔 흔들리는 것: `test_ai_style`(환경 변수에 AI 키가 있으면 엔진이 바뀜), `tests/web/wifi.test.mjs` 시간 기준(PC 부하). 새 PC처럼 DB가 없는 상태에서 첫 화면을 열면 동시에 온 첫 요청들이 `database is locked`로 500을 낼 수 있다(새로 고치면 됨. `api.main.get_service`가 동시에 두 번 만들 수 있음, 2026-12-07). `tests/unit/test_plan_read.py::test_failures_become_a_plain_message`도 병렬 전체 실행에서 한 번 실패했다(단독으로는 통과, 2026-12-07).
