# LG HouseTwin 코드 구조 탐색 (jaegon 브랜치)

기준: `origin/jaegon` `8395cf94` (PR #30 머지, 2026-12-07). 로컬 jaegon과 같음.
탐색 방법: 문서(PROJECT_GUIDE, STATUS, deploy, team, jaegon/08) + 코드 직접 확인 + 운영 주소 확인(`/api/health`, Pages).
graphify는 이 PC에 uv가 없어 쓰지 못했다(아래 8장 참고).

---

## 1. 한 줄 요약

아이폰 LiDAR 스캔(USDZ)이나 아파트 도면 그림을 올리면 서버가 `room.json`(벽·문·창·가구, m 단위)과 3D 모델(glb)을 만들고,
웹 3D 화면에서 LG 가전을 놓으면 **코드가** 들어가는지 판정·배치·할인 가격을 계산한다. AI는 "해석"(도면 숫자 읽기, 말 해석)만 한다.

| 규모 | 파일 | 줄 수 |
|---|---|---|
| `services/core` (모델·저장소·서비스 계층·AI 호출) | 38 | 11,506 |
| `services/blender-worker` (스캔·도면 → room.json, glb, 렌더) | 41 | 10,355 |
| `services/recommender` (판정·배치·CMF·할인) | 36 | 9,836 |
| `services/api` (FastAPI, 라우트 약 150개) | 3 | 2,057 |
| `services/sim` (채광·와이파이·동선) | 8 | 846 |
| `services/mcp-server` (MCP 도구 20개) | 3 | 383 |
| `apps/web/js` (정적 SPA, three.js) | 89 | 18,089 |
| 테스트 (unit 107 · integration 69 · web 43 · e2e 53 파일) | 272 | 약 34,000 |

커밋 600개. 작성자는 jiye-1111 454, 2Jaegon 101(Jaegon 포함), Claude 44, taeboshim 1.

---

## 2. 전체 연결 구조

```mermaid
flowchart LR
  subgraph User["사용자 브라우저"]
    WEB["정적 SPA (apps/web)\nVanilla JS + three.js 0.160\n서비스 워커 캐시 lgb-shell-v184"]
  end

  subgraph CF["Cloudflare Pages: lg-housetwin"]
    PAGES["https://lg-housetwin.pages.dev\n빌드: deploy/pages-build.sh\n(config.js에 API 주소만 씀)"]
  end

  subgraph AWS["AWS Lightsail 'HouseTwin' (서울, 고정 IP 54.116.67.76, Ubuntu 24.04)"]
    CADDY["Caddy :443\nLet's Encrypt 자동 HTTPS\napi-housetwin.54-116-67-76.sslip.io"]
    UVI["systemd lgb-api\nuvicorn api.main:app 127.0.0.1:8000"]
    SVC["core.service.Service"]
    DB[("storage/app.sqlite3\n(SQLite WAL, JSON 문서)")]
    FS[("storage/projects/<pid>/\nscan/ scene/ 도면")]
  end

  subgraph EXT["외부 서비스"]
    GEM["Google Gemini\n(OpenAI 호환 주소)"]
    GID["Google 로그인\ntokeninfo"]
    SHEET["Google Sheets\n(n8n이 LG 할인 수집)"]
    OSM["OpenStreetMap Nominatim\n(주소 → 위도·경도)"]
  end

  subgraph GH["GitHub 2Jaegon/LG_HouseTwin"]
    REPO["jaegon 브랜치"]
    ACT["Actions: deploy-api.yml"]
  end

  WEB -->|"HTML·JS 받기"| PAGES
  WEB -->|"HTTPS + CORS\nBearer 토큰 / X-Share-Token"| CADDY
  CADDY --> UVI --> SVC
  SVC --> DB
  SVC --> FS
  SVC -->|"도면 읽기·하우니"| GEM
  SVC -->|"구글 로그인 확인"| GID
  SVC -->|"xlsx 내보내기 읽기 (10분 캐시)"| SHEET
  SVC -->|"채광 위치"| OSM
  REPO -->|"머지 → 자동 빌드"| PAGES
  REPO -->|"서버 코드 바뀐 머지"| ACT
  ACT -->|"SSH (강제 명령 키)\nupdate-server.sh"| UVI
```

### 2-1. AWS (Lightsail)에서 실제로 쓰는 것

AWS는 **Lightsail 인스턴스 한 대만** 쓴다. S3·RDS·Lambda·EC2·CloudFront 같은 다른 AWS 서비스는 코드·문서 어디에도 없다.

| 항목 | 값 | 어디서 정해지나 |
|---|---|---|
| 인스턴스 | Lightsail `HouseTwin`, 서울, 고정 IP 54.116.67.76 | 콘솔 (코드 밖) |
| 메모리 | 2GB급 (Blender 렌더 시 `BLENDER_WIDTH=960`, `SAMPLES=16`으로 줄이라고 적힘) | `docs/deploy.md` |
| 방화벽 | 22(관리자 IP만), 80, 443. 8000은 닫음 | `docs/deploy.md` |
| 도메인 | 사지 않음. `sslip.io`가 이름 속 IP를 그대로 돌려줌 → DNS 등록 없이 HTTPS | `deploy/Caddyfile` |
| HTTPS | Caddy가 Let's Encrypt 인증서 자동 발급, `127.0.0.1:8000`으로 넘김, 업로드 200MB까지 | `deploy/Caddyfile` |
| 앱 프로세스 | systemd `lgb-api` → `.venv/bin/uvicorn api.main:app --host 127.0.0.1 --port 8000 --proxy-headers`, 죽으면 5초 뒤 재시작 | `deploy/lgb-api.service` |
| 코드 위치 | `~/apps/lg-ax-builtin` (옛 저장소 이름 그대로, systemd에 묶여 있음) | `deploy/setup-server.sh` |
| 코드 받기 | 서버의 **읽기 전용 deploy key**로 비공개 저장소 clone | `docs/deploy.md` |
| 데이터 | 서버 디스크의 `storage/` (SQLite + 파일). 백업·외부 저장소 없음 | `core/config.py` |
| Blender | 서버엔 없음(`USE_BLENDER=0`). glb는 순수 Python(`worker/glb.py`)이 만듦. 운영 `/api/health` → `"blender": false` | 운영 확인 |
| MCP HTTP | 서버에서 열지 않음 | `docs/deploy.md` |

운영 확인(2026-12-07 탐색 시점): `GET /api/health` → `{"ok":true,"blender":false,"catalog_size":1244,"catalog_demo_only":0}`, Pages 200.

### 2-2. 배포 흐름

```
내 브랜치 → PR(--base jaegon) → uv run pytest --all → 머지
        ├─ Cloudflare Pages: jaegon 감시 → bash deploy/pages-build.sh → apps/web 그대로 올림 (웹은 늘 자동)
        └─ GitHub Actions deploy-api.yml: services/ data/ deploy/ pyproject.toml uv.lock 이 바뀐 머지만
              → ubuntu-latest에서 저장소 비밀값(DEPLOY_SSH_KEY 등)으로 서버에 SSH
              → 서버 authorized_keys에 command="bash .../update-server.sh" 로 묶인 키라 다른 명령은 못 돈다
              → update-server.sh: git fetch → ff-only merge → uv sync --frozen → systemctl restart → /api/health 확인
```

- 동시 실행 막기: `concurrency: deploy-api`, 돌던 배포는 끊지 않음.
- 최근 실행: 2026-12-07 02:02 UTC, 수동(workflow_dispatch), 성공 15초.
- 수동 배포: 접속 키가 있는 개발 PC(DESKTOP-1TISKR6)만 `ssh housetwin 'bash ~/apps/lg-ax-builtin/deploy/update-server.sh'`.
- 배포하면 API가 몇 초 재시작된다 → 시연 중 머지 금지.
- 웹과 API가 같이 바뀌는 PR은 둘 다 나가야 한다(웹만 먼저 나가면 옛 API를 부름).

### 2-3. 외부 서비스 연결 상세

| 연결 | 코드 | 방식 | 키·설정 | 실패하면 |
|---|---|---|---|---|
| **Gemini** (하우니 말 해석, 도면 숫자 읽기) | `core/ai_style.py`, `core/plan_read.py` | `openai` 라이브러리로 `https://generativelanguage.googleapis.com/v1beta/openai/`에 붙음 (새 의존성 없음) | `GEMINI_API_KEY`(`.env.ai`), `STYLE_AI_PROVIDER=gemini`, 기본 모델 `gemini-3.5-flash-lite` | 503·혼잡이면 3초 쉬고 한 번 더 / 가벼운 모델로 다시 / 그래도 안 되면 **규칙 기반** |
| Claude·OpenAI | 같은 파일 | `pick_provider()`가 키 있는 것 중 `STYLE_AI_PROVIDER` 우선, 없으면 Claude > OpenAI > Gemini | `ANTHROPIC_API_KEY`, `OPENAI_API_KEY` | OpenAI는 크레딧이 없어 운영에서 안 씀 |
| OpenAI 이미지 (실사로 보기) | `core/photoreal.py` | gpt-image-1.5 → 1 → mini 중 되는 것 | `PHOTOREAL_*` | 이미지 AI 못 쓰면 Blender, 서버엔 Blender도 없음 |
| **Google 로그인** | `core/google_auth.py`, `web/js/account.js` | 웹이 GIS 팝업으로 ID 토큰 받음 → 서버가 `oauth2.googleapis.com/tokeninfo`로 aud·iss·email_verified 확인 → 우리 토큰 발급 | `GOOGLE_CLIENT_ID` (공개값, `/api/auth/google/config`로 웹에 줌) | 비우면 구글 버튼 숨김 |
| **할인 (LG_benefits)** | `recommender/benefits.py` `LgbClient` | n8n이 LG 할인 정보를 모아 구글 시트에 올림 → 서버가 `docs.google.com/spreadsheets/d/<ID>/export?format=xlsx`를 실시간으로 받아 파싱 | `LGB_SOURCE=sheets`, `LGB_SHEETS_ID`, 캐시 `LGB_CACHE_TTL_S=600` | 이전 캐시로 답하고 "확인 필요" 표시. `LGB_SOURCE=api`면 n8n 웹훅 `/webhook/lgb-benefits` 직접 |
| 예전 할인 저장본 | `recommender/discounts.py`, `data/catalog/discounts.json` | 쿠폰·결제수단·번들 | `BENEFITS_SHEET_ID` + `scripts/import_benefits.py` | - |
| **지오코딩** (채광) | `sim/geocode.py` | OpenStreetMap Nominatim, 키 없음 | `GEOCODER_URL`, `GEOCODER_USER_AGENT` | 동네까지만 찾아 위치 잡음 |

---

## 3. 코드 구조 (계층)

```
apps/web (브라우저)
   │  fetch(API_BASE + /api/...)  · 2초마다 /version 확인
   ▼
services/api/api/main.py  ── gate.py (쓰기 문지기 미들웨어)
   │  라우트는 Service 메서드를 부르기만 한다
   ▼
services/core/core/service.py : class Service(16개 Mixin)
   ├─ store.py (SQLite)          ├─ accounts.py (계정·세션)
   ├─ ai_*.py, plan_read.py, photoreal*.py (AI 호출은 여기만)
   ├─ recommender.* (판정·배치·할인, 순수 Python)
   ├─ worker.* (USDZ·도면 → Room, glb, Blender 렌더)
   └─ sim.* (채광·와이파이·동선)
   ▲
services/mcp-server/mcp_server/server.py  (Claude Code·Codex가 같은 Service를 부름)
```

**핵심 규칙**: api와 MCP는 **반드시 `core.service.Service`를 통해서만** 상태를 바꾼다. 두 프로세스가 같은 `storage/`를 쓰고, 웹은 2초마다 `version`을 확인해 다시 읽는다. 그래서 채팅(MCP)에서 바꾼 것이 웹에 그대로 보인다.

### 3-1. `services/core` — 모델·저장소·서비스 계층

| 파일 | 역할 |
|---|---|
| `config.py` | `.env`, `.env.ai`를 직접 읽어 `os.environ`에 넣음(이미 있는 값은 안 덮음). `storage_dir`, 카탈로그 경로, `PUBLIC_BASE_URL` |
| `models.py` | Pydantic 엄격 모델(`extra=forbid`): `Wall`, `Opening`, `RoomObject`, `RoomLabel`, `Room`, `Zone`, `Product`, `MeasuredDims` 등 |
| `store.py` | SQLite 한 파일. 테이블 3개: `docs(kind, id, parent, body JSON)`, `counters`(p_001 같은 번호), `audit_logs`. WAL, busy_timeout 10초, 파일은 원자적 쓰기 |
| `service.py` (2,736줄) | `Service` = 16개 Mixin 합성. 카탈로그 로드(`products.json` 1,244개, `lineup.json`에 있는 436개만 화면에 노출), 프로젝트 생성·삭제·저장본, 판정·추천, `_rebuild`(glb 다시 만들기) |
| `service_*.py` | 기능별 Mixin: kitchen, runs(벽 한 면 배치), assembly·asm_edit(빌트인 조립·되돌리기), cabinet, cooktop, layouts, plans(주방 배치안), area(주방 영역), combos, addons, groups, home(가구원 설문), life, photoreal, reference |
| `accounts.py` | 고객·기사·관리자. 비밀번호 scrypt, 로그인 토큰은 SHA-256 해시만 저장, 만료 있음 |
| `ai_style.py` | 공급자 고르기, Gemini 래퍼(혼잡 시 가벼운 모델 재시도), 규칙 기반 폴백 |
| `plan_read.py` | 도면 그림에서 AI가 **치수 숫자·방 이름만** 읽음. 벽·눈금은 코드가 픽셀에서 찾음(`PLAN_PIXELS=1`) |
| `progress.py` | 3D 만드는 중 단계(convert → scene 등). 웹 게이지가 `/api/progress/{job}`로 물음 |

### 3-2. `services/blender-worker/worker` — 스캔·도면 → 3D

| 길 | 파일 | 하는 일 |
|---|---|---|
| 스캔 | `converter.py` | usd-core(`pxr`)로 RoomPlan USDZ를 읽어 벽·문·창·가구 OBB → `Room`. `square_up`으로 직각 맞춤 |
| 도면 | `plan_pixels.py`, `plan_ticks.py`, `plan_dims.py`, `plan_vector.py` | 그림에서 벽선·치수 눈금을 코드로 찾고 mm 평면 만들기 |
| | `plan_room.py` | 읽은 좌표 → `Room`. 벽 곧게 펴기, 모서리 맞추기(120mm), 천장 2.4m 가정, 붙박이장 문짝 수 |
| | `plan_spaces.py`, `plan_fixtures.py`, `plan_symbols.py`, `plan_doors.py` | 방·발코니·전실, 욕실 설비 기호, 문 열림 방향 |
| 스캔+도면 | `plan_place.py` | 일부만 찍은 스캔을 도면에 맞춤(ICP, 스캔이 잰 벽 면 기준). 규칙: **벽 구조·크기는 도면, 스캔은 디테일과 물건** |
| 출력 | `glb.py` | 웹 3D용 glb는 항상 순수 Python으로 만든다 |
| | `runner.py` | `process_scan`, `build_scene`, `render_view`. Blender가 있고 `USE_BLENDER=1`이면 `bpy_scripts/`를 화면 없이 subprocess로 돌림. API·MCP 동시 실행은 파일 락 |

### 3-3. `services/recommender` — 판정·배치·할인 (순수 Python, 테스트 우선)

- `fit.py`: 결정론적 판정 `fit / conditional / no_fit / unknown` (적합·조건부·불가·판정 불가). 스캔값 마진 30mm, 실측 5mm, 문 열림 앞 공간, 통로 600mm. 규칙 원본은 `docs/specs/fit-rules.md`.
- `install.py`, `cooktop_install.py`, `utility.py`: 설치 전 확인 목록, 인덕션 설치 규칙, 전기·급배수.
- `runs.py`, `layout.py`, `layout_score.py`, `autofill.py`, `assembly.py`, `bay.py`, `niche.py`: 벽 한 면·주방 전체 배치안과 점수.
- `cmf.py`, `finishes.py`, `fronts.py`: 색·마감 추천.
- `benefits.py`(실시간 할인), `discounts.py`(저장본 할인).
- `collide.py`, `pose.py`, `mount.py`, `slot.py`: 충돌·벽걸이·끼워 넣기.

### 3-4. `services/sim` — 살아 보기 시뮬레이션 (근사, 결과에 `assumptions` 포함)

- `daylight.py`, `solar.py`, `orientation.py`: 태양 방향으로 창 윗변·아랫변을 바닥에 투영.
- `wifi.py`: 다중 벽 감쇠 모델(콘크리트 12dB 등, `.env WIFI_*`).
- `flow.py`: 최소 통로 폭 0.9m 동선. `geocode.py`, `regions.py`: 주소 → 위치.

### 3-5. `services/api` — FastAPI

- `main.py` 한 파일에 라우트 약 150개. 마지막에 `apps/web`을 `/`에 정적 마운트 → 팀 PC에선 웹과 API가 한 서버.
- 미들웨어 순서(바깥 → 안): **CORS**(맨 바깥, 403·429·500에도 헤더가 붙게) → `gate` 문지기 → 보안 헤더·요청 ID·JSON 접근 로그 → 라우트.
- 예외 → 상태 코드: `NotFound` 404, `Invalid` 422, `AuthError` 401, `Forbidden` 403, `Conflict` 409, `TooMany` 429, `Unavailable` 503, 처리 못 한 오류 500(우리말 메시지).
- 느린 변환(스캔·도면)은 `run_in_threadpool`로 돌리고 `progress`에 단계 기록.

라우트 묶음(대표):

| 묶음 | 예 |
|---|---|
| 계정 | `/api/auth/signup·login·google·logout·me`, `/api/me/projects`, `/api/admin/technicians` |
| 집 만들기 | `POST /api/projects`(USDZ), `POST /api/projects/from-plan`(도면), `/api/progress/{job}`, `/api/projects/{pid}/floorplan`(스캔에 도면 붙이기) |
| 집 상태 | `/room`, `/version`, `/zones`, `/walls/{wid}/measured·hidden·material`, `/objects/...`, `/saves`(저장본·되돌리기) |
| 제품 배치 | `/placements`, `/auto-place`, `/suggest`, `/pose-check`, `/groups`, `/move-many` |
| 빌트인 주방 | `/kitchen`(brief·picks·say·cases), `/runs`, `/assembly/...`(autofill·candidates·plans·module·swap·refit·undo·redo), `/cabinets`, `/cooktops` |
| 판정·결과 | `/zones/{zid}/recommendations`, `/results`, `/install-check`, `/utility-check`, `/life-check`, `/install-request` |
| 꾸미기·AI | `/style`, `/style/ai`, `/assist`(하우니), `/combos`, `/finishes`, `/photoreal`, `/render` |
| 시뮬레이션 | `/sim/daylight`, `/sim/wifi`, `/sim/wifi/best`, `/sim/flow`, `/site`, `/router` |
| 할인·카탈로그 | `/benefits/estimate`, `/api/catalog`, `/api/catalog/find·families·benefits` |
| 파일 | `/files/before.glb`, `/files/floorplan`, `/files/{name}`, `/api/samples/{name}` |

### 3-6. 접근 제어 (`gate.py` + `accounts.py`)

- 집 번호가 `p_001, p_002…`로 이어져서, 집을 바꾸는 요청(`POST·PUT·PATCH·DELETE /api/projects/{pid}/…`)은
  그 집의 **고객 링크 토큰**(`X-Share-Token` 또는 `?t=`)이 맞거나, 주인·담당 기사·승인된 기사·관리자로 로그인해야 한다.
- 보기(GET), 새 집 만들기, claim·saves(서비스가 따로 확인), 집 지우기(토큰 따로 확인)는 문지기를 통과.
- 도면 올리기는 AI를 부르므로 IP당 시간당 `PLAN_AI_PER_HOUR=20`번.
- 로그인 대입 막기: 10분에 같은 이메일 5번, 같은 IP 20번.
- 웹과 API가 다른 사이트라 쿠키 대신 `Authorization: Bearer` 토큰.
- `SHARE_GATE=0`이면 문지기 꺼짐(테스트 기본값).
- 목록: 기사·관리자는 전부, 고객은 내 집만, 비로그인은 빈 목록.

### 3-7. `services/mcp-server` — 채팅에서 같은 집 바꾸기

- 서버 이름 `lg-builtin`. stdio가 기본(`.mcp.json`, `.codex/config.toml`이 `uv run python -m mcp_server` 실행).
- `--http`면 Streamable HTTP `/mcp`, `MCP_HTTP_TOKEN`(16자 이상) 없으면 시작 거부, `MCP_ALLOWED_HOSTS`로 호스트 제한.
- 도구 20개: `list_projects`, `get_room`, `list_zones`, `create_zone`, `set_style`, `search_catalog`, `check_fit`, `recommend`, `apply_material`, `place_product`, `remove_product`, `place_at`, `move_product`, `list_placements`, `hide_object`, `set_site`, `daylight`, `wifi_coverage`, `flow_routes`, `render`.
- `project_id`를 빼면 `MCP_DEFAULT_PROJECT` 또는 최근 프로젝트.

### 3-8. `apps/web` — 빌드 없는 정적 SPA

- `index.html` → `app.js`(27줄)가 해시 주소로 화면 고름:
  `#/`(스캔 올리기, 꾸미던 집 있으면 바로 이동) · `#/new` · `#/r`(방문 신청) · `#/t`(기사) · `#/c/:pid`(리모델링 본 화면) · `#/me`(내 집) · `#/admin`.
- `config.js`의 `window.LGB_API`가 API 주소. 비면 같은 서버, Pages 배포 때 `pages-build.sh`가 새로 씀.
- `js/core.js`: `api()` 래퍼가 `API_BASE`를 붙이고, 집 화면이면 저장해 둔 share 토큰을 `x-share-token`으로 자동 첨부.
- `js/remodel.js`(4,178줄): 본 화면. 2초마다 `/api/projects/{pid}/version`을 보고 바뀌면 다시 읽음(MCP 변경 반영).
- `js/viewer.js`·`room3d.js`·`walk.js`: three.js 3D, 1인칭 걷기, GTAO 후처리. `js/wifi/`는 Web Worker로 전파 계산.
- `js/rigs/`: 냉장고·식세기·세탁기 등 문 열림 애니메이션.
- `sw.js`: 화면 파일·three.js는 캐시 먼저, API는 항상 서버. 웹 JS·CSS를 바꾸면 `VERSION`(현재 `lgb-shell-v184`)을 올려야 새 파일이 감.
- `models/`(209MB: 제품·가구·사람·라우터 glb), `vendor/`(three 0.160, meshopt, Pretendard 글꼴) → 오프라인 시연 가능.

---

## 4. 동작 흐름 (요청 하나 따라가기)

### 4-1. 스캔으로 집 만들기

```
웹 #/ → USDZ 선택 → POST /api/projects (multipart, job=xxx)
  → gate: 새 집 만들기는 통과
  → main.upload_scan: 200MB 한도로 읽기 → run_in_threadpool(Service.create_project_from_usdz)
     ├─ db.next_id("p") → p_020
     ├─ storage/projects/p_020/scan/room.usdz 저장, zip 경로·크기 검사
     ├─ progress "convert" → worker.runner.process_scan → converter.convert_usdz → scan/room.json
     ├─ db.put("project", …) : share_token(랜덤 16바이트), owner_id/technician_id, version 0
     └─ progress "scene" → _rebuild → worker.glb → scene/*.glb
  → 201 응답(프로젝트 + share_token) → 웹이 토큰 저장 → #/c/p_020 으로 이동
  (그동안 웹 게이지는 GET /api/progress/xxx 로 단계를 물음)
```

### 4-2. 도면으로 집 만들기

```
POST /api/projects/from-plan (PNG·JPG·WEBP·PDF, 20MB)
  → gate: IP당 시간당 20번 제한
  → Service.create_project_from_plan
     ├─ progress "read" → plan_read.read_plan_cached
     │     ├─ 코드: 그림에서 벽선·치수 눈금 찾기 (plan_pixels/ticks)
     │     └─ AI(Gemini): 치수 숫자·방 이름만 읽기 → 안 맞으면 예전 방식(AI가 좌표까지)
     ├─ worker.plan_room.room_from_plan → room.json (천장 2.4 m)
     ├─ 도면 원본을 프로젝트에 붙여 둠
     └─ _rebuild → glb
```

### 4-3. 제품 놓고 판정

```
웹에서 제품 끌어 놓기 → POST /api/projects/{pid}/placements (X-Share-Token)
  → gate: 토큰 확인 → Service: pose 계산(벽 붙이기 0.3m, 충돌) → recommender.fit.check_fit
  → 판정(적합·조건부·불가 + 까닭) 저장 → version += 1
  → 웹(이 탭과 다른 탭 모두) 2초 polling에서 version 바뀐 것 보고 다시 그림
```

### 4-4. 할인 가격

```
GET/POST /api/projects/{pid}/benefits/estimate
  → recommender.benefits.LgbClient: 캐시 10분 → 없으면 구글 시트 xlsx 받기 → 모델별 할인 매칭
  → 기본가 · 최대 할인 예상가 · "확인 필요" 목록 (LLM이 추측하지 않음)
```

---

## 5. 데이터와 저장

| 무엇 | 어디 | 비고 |
|---|---|---|
| 프로젝트·구역·저장본·요청·사용자·세션 | `storage/app.sqlite3` `docs` 테이블 (kind별 JSON) | PC마다 따로, 운영 서버도 따로 |
| 스캔 원본·room.json | `storage/projects/<pid>/scan/` | 단위 m, 평면 (x, y) = 3D (x, z), Y-up |
| glb·렌더 | `storage/projects/<pid>/scene/` | |
| 카탈로그 | `data/catalog/products.json`(1,244개) + `lineup.json`(노출 436개) | LGE.COM 확인값만, 모르면 null, `source_url` 필수 |
| 가상 데이터 | `data/catalog/demo_fixture.json` | `CATALOG_INCLUDE_DEMO=1`일 때만, 웹에 "가상" 배지 |
| 설치 규칙·마감·도면 샘플 | `data/catalog/install_rules.json`, `data/finishes/`, `data/drawings/`, `data/samples/` | |

---

## 6. 테스트

| 종류 | 명령 | 비고 |
|---|---|---|
| pytest (빠름) | `uv run pytest` | xdist 병렬, `slow` 빠짐, 약 1분 |
| pytest 전부 | `uv run pytest --all` | PR·머지 전 |
| 웹 JS | `node --test tests/web/*.test.mjs` | |
| 브라우저 e2e | `node tests/e2e/demo_flow.js [주소]` | Playwright, 서버 켠 뒤 |

`tests/conftest.py`는 켠 서버와 설정이 다르다: 가상 카탈로그 켬, `CATALOG_LINEUP=all`, `SHARE_GATE=0`, `GEMINI_API_KEY` 지움.

---

## 7. 브랜치·PR 현황 (2026-12-07 탐색 시점)

- 기준·배포 브랜치 `jaegon`. GitHub 기본 브랜치도 `jaegon`으로 바뀜(이 PC의 `origin/HEAD`는 아직 `main`을 가리킴, `git remote set-head origin -a`로 맞출 수 있음).
- 열린 PR (base `jaegon`):

| PR | 브랜치 | 내용 | 상태 |
|---|---|---|---|
| #28 | `claude/hybrid-plan-scan-ui` | 도면 중심 구조·스캔 디테일 정밀 보정, UI 개선 | 초안 (STATUS.md엔 아직 없음) |
| #9 | `claude/lidar-scan-error` | 라이다 오차, 원본 깊이로 벽 치수 보정(시험) | 초안 |
| #8 | `claude/install-guide-conditions` | 설치 설명서 조건 → 판정·확인 목록 | 초안, jaegon보다 200커밋 넘게 뒤 |
| #6 | `jiyeonson-app` | 이어진 벽면 전체 선택, 가구 배치 길이 통합 | 웹·API 같이 배포 필요 |

---

## 8. 이 PC(taeboshim) 상태와 주의할 점

탐색하면서 확인한 것. 고칠지는 따로 정한다.

1. **uv가 설치돼 있지 않다.** 그래서 `uv run pytest`, `uv run lgb-api`, graphify 설치가 안 되고, `.mcp.json`의 `lg-builtin` MCP도 `uv`를 못 찾아 연결이 끊긴 상태(세션 시작 때 CONNECTION_CLOSED). 설치는 `docs/ai-setup.md` 순서.
2. **`scripts/setup-pc.sh taeboshim`을 아직 안 돌렸다.** `.git/hooks`에 jaegon 직접 push를 막는 훅이 없다. 지금 jaegon에 체크아웃돼 있어서, 이 상태로 커밋·push하면 규칙 위반이 될 수 있다. 내 작업은 `taeboshim` 브랜치(로컬·원격 다 있음)나 워크트리에서.
3. `.env`, `.env.ai`는 있다(값은 확인하지 않음, 키 이름만). `.env.ai`엔 OpenAI·Gemini 키가 있고, `STYLE_AI_PROVIDER`도 정해져 있다. `MCP_HTTP_TOKEN`은 비어 있어 HTTP MCP는 못 연다(stdio는 상관없음).
4. `storage/`가 없다 → 이 PC에서 만든 집은 아직 없다. 운영 서버의 집은 여기서 안 보인다.
5. 운영 쪽에서 기억할 것:
   - 서버는 **Lightsail 한 대 + 로컬 SQLite**. 백업·이중화가 없어서 디스크가 망가지면 집 데이터가 사라진다(시연용이라 의도된 선택).
   - API 갱신 때 몇 초 끊김, 시연 중 머지 금지.
   - 운영엔 Blender가 없어 "실사로 보기"는 이미지 AI(OpenAI, 지금 크레딧 없음)가 안 되면 대체 렌더도 없다.
   - Gemini 무료 등급이라 혼잡(503)이 잦다. 도면 읽기는 재시도·폴백이 있지만 느려질 수 있다.
   - 운영에 시험용 집 p_012 ~ p_019가 남아 있다(STATUS.md).

---

## 9. 어디를 보면 되나

| 하고 싶은 것 | 볼 곳 |
|---|---|
| API 하나 더하기 | `services/core/core/service_<기능>.py`에 메서드 → `services/api/api/main.py`에서 부르기만 |
| 판정 규칙 바꾸기 | `docs/specs/fit-rules.md` 먼저, 그다음 `recommender/fit.py` + 테스트 |
| 도면 읽기 고치기 | `core/plan_read.py`(AI), `worker/plan_*.py`(코드) |
| 스캔 변환 고치기 | `worker/converter.py`, 스캔+도면은 `worker/plan_place.py` |
| 화면 고치기 | `apps/web/js/*.js` + `sw.js` `VERSION` 올리기 |
| MCP 도구 더하기 | `mcp-server/mcp_server/server.py` (Claude Code·Codex 둘 다 호출 확인) |
| 배포 설정 | `deploy/`, `.github/workflows/deploy-api.yml`, `docs/deploy.md` |
| 기획·요구사항 | `기획.md`, `docs/jaegon/01~12` (08이 아키텍처, 단 jiye 시절 초안이라 Gemini·Sheets 전환 전 내용) |
