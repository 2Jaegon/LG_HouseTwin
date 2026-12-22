# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

프로젝트 규칙. 이 줄 아래는 AGENTS.md와 같은 내용을 유지한다.

LiDAR 스캔 기반 LG 빌트인 가전 공간 설계 서비스. **시연 전용 프로토타입**. 팀 PC에서 전부 로컬로 돌고, 웹(Cloudflare Pages)과 API(서울 서버)로도 배포돼 있다.
기획: `기획.md` · 구현 계획: `plan.md` · 구성요소 스펙: `docs/specs/` · 빌트인 자동 설계: `docs/builtin-layout/` (계획·규칙·진행)
**처음이면 `PROJECT_GUIDE.md`(제품·실행·배포·비밀값·글쓰기 규칙)와 `docs/STATUS.md`(최근 한 일·남은 일)부터 읽는다. 도구·스킬 설치는 `docs/ai-setup.md`, 작업 순서·ECC 스킬은 `docs/workflow.md`.**
**모든 작업은 맞는 스킬(ECC 먼저)을 실제로 불러 쓰고 보고에 그 이름을 적는다. 스킬 없이 한 작업은 인정하지 않는다.**
플러그인(`docs/ai-setup.md` 4-2)이 깔려 있으면 같이 쓴다. 라이브러리 API(FastAPI, three.js, Playwright, usd-core 등)는 context7로 최신 문서부터 본다. 코드는 ponytail대로 필요한 만큼만 바꾸되 테스트 먼저 규칙이 앞선다. caveman 말투는 작업 중 터미널 출력에만 쓰고, 사람에게 하는 보고·커밋·문서·PR은 평소 한국어 문장으로 쓴다.

## 실행 명령
```bash
uv sync --extra dev                       # 설치 (Python 3.11+)
cp .env.example .env                      # 처음 한 번 (PowerShell은 copy)
uv run pytest                             # 테스트 (병렬, 느린 것 빼고. 아래 '빠르게 작업하기')
uv run pytest --all                       # 느린 테스트까지 전부 (커밋·PR 전에 한 번)
uv run pytest tests/unit/test_fit.py -n0  # 파일 하나만 (테스트 하나는 뒤에 ::이름)
node --test tests/web/*.test.mjs          # 웹 JS 단위 테스트
node tests/e2e/demo_flow.js [주소]        # 브라우저 e2e (lgb-api 켠 뒤, Playwright 필요. 주소 기본 http://localhost:8000)
uv run lgb-api                            # 웹 + API  → http://localhost:8000 (포트는 .env의 API_PORT, 개발 PC는 8010)
uv run python -m mcp_server               # MCP stdio (Claude Code·Codex가 자동 실행, 같은 것: uv run lgb-mcp)
uv run python -m mcp_server --http        # MCP Streamable HTTP → http://127.0.0.1:8765/mcp (MCP_HTTP_TOKEN 필요)
uv run python -m worker.converter X.usdz  # USDZ → room.json 출력
```

## 빠르게 작업하기 (모든 작업 기본)
- 테스트는 병렬이 기본이다. `uv run pytest`가 pytest-xdist로 물리 코어 수만큼 나눠 돌린다 (GPU PC 기준 전체 3분 37초 → 1분).
- 고치는 중에는 관련 테스트만 돌린다. 파일 몇 개는 `-n0`이 더 빠르다 (워커 띄우는 시간이 없음).
  `uv run pytest tests/unit/test_fit.py -n0` · 이름으로 고르기 `-k cabinet` · 방금 실패한 것만 `--lf` · 실패한 것부터 `--ff`
- 느린 테스트(도면 이미지 읽기·실사·실제 스캔)는 `@pytest.mark.slow`가 붙어 있어 그냥 `uv run pytest`에선 빠진다 (2분 18초 → 1분). 테스트 파일을 골라 돌리면 그 파일의 느린 테스트도 돈다. 새로 만든 테스트가 몇 초씩 걸리면 slow를 붙인다.
- 느린 테스트까지 전부(`uv run pytest --all`)는 커밋·PR 전에 한 번만 돌린다. print·breakpoint로 디버깅할 때도 `-n0`.
- 테스트는 켠 서버와 설정이 다르다. `tests/conftest.py`가 가상 카탈로그(`CATALOG_INCLUDE_DEMO=1`), 카탈로그 전체(`CATALOG_LINEUP=all`), 쓰기 문지기 끔(`SHARE_GATE=0`), 설비 핀 없음 설치 불가 끔(`UTILITY_PIN_BLOCK=0`)으로 두고 `GEMINI_API_KEY`를 지운다. 테스트는 통과하는데 켠 서버에서만 다르면 이 차이부터 본다.
- Windows에서 `tests/integration/test_deploy.py`가 실패하면 `bash`가 WSL로 잡힌 것이다. `C:\Program Files\Git\bin`을 PATH 앞에 둔다. 서버가 켜져 있어 `uv sync`가 막히면 `uv run --no-sync pytest`.
- 코드 구조를 알아볼 때는 파일을 열거나 grep하기 전에 graphify 그래프부터 본다. 그래프가 가리킨 줄만 연다. 하위 에이전트에 탐색을 맡길 때도 이 규칙을 같이 적는다.
  `graphify query "질문"` · `graphify explain "이름"` · `graphify def 이름` · `graphify callers 이름` · `graphify tests 이름` · `graphify path "A" "B"` · 전체 구조는 `graphify-out/GRAPH_REPORT.md`
- 코드를 바꾼 뒤에는 `graphify update .`로 그래프를 새로 만든다 (코드만 읽고 LLM은 안 씀, 몇 초).
- 그래프가 없으면 `uv tool install graphifyy` 후 `graphify extract . --code-only`, `graphify cluster-only . --no-label`. 이때 `GRAPHIFY_BACKEND=none`(PowerShell은 `$env:GRAPHIFY_BACKEND="none"`)을 켜 둔다. 안 켜면 환경 변수에 있는 API 키로 LLM을 부를 수 있다. `graphify-out/`은 커밋하지 않는다.
- 긴 세션은 단계가 바뀔 때(조사 → 구현, 디버깅 끝) `/compact`로 맥락을 정리한다 (ECC strategic-compact). 남길 내용은 먼저 파일에 적는다.

## 구조
집 하나가 만들어지는 길: 올린 파일 → `room.json`(벽·문·창·가구) → `storage/projects/<pid>/` + `storage/app.sqlite3` → glb → 웹 3D.
- 스캔(USDZ)은 `worker/converter.py`가 읽는다. 도면 그림은 AI가 좌표·치수만 읽고(`core/plan_read.py`), 벽 찾기·mm 평면·`Room` 만들기는 코드가 한다(`worker/plan_*.py`). 일부만 찍은 스캔을 도면에 맞추는 건 `worker/plan_place.py`.
- 경로 읽는 법: `services/*` 폴더마다 패키지가 하나씩 있고 pytest `pythonpath`(pyproject.toml)가 그 폴더들을 올린다. 그래서 import는 패키지 이름이다: `services/core/core` → `core`, `services/blender-worker/worker` → `worker`, `services/mcp-server/mcp_server` → `mcp_server`, `services/api/api` → `api`, `recommender`, `sim`. 아래 `worker/converter.py`·`core/plan_read.py` 같은 짧은 경로도 이 패키지 기준이다.
- `services/core` 모델(`models.py`)·저장소(SQLite)·서비스 계층. **api와 mcp-server는 반드시 `core.service.Service`를 통해서만 상태를 바꾼다** (채팅 ↔ 웹 동기화).
  api와 MCP는 따로 뜬 프로세스가 같은 `storage/`를 쓰고, 웹은 2초마다 다시 읽어 맞춘다. `Service`는 기능별 mixin(`core/service_*.py`)을 합친 것이다. 새 기능은 맞는 mixin에 넣고, `api/main.py`와 `mcp_server/server.py`는 `Service`를 부르기만 한다.
- AI를 부르는 코드는 `services/core`에만 있다 (`ai_*.py`, `plan_read.py`, `photoreal*.py`, `combos.py`). 공급자는 `ai_style.pick_provider`가 `STYLE_AI_PROVIDER`로 고르고, 키는 `.env.ai`. 하우니·도면 읽기는 키가 없거나 실패하면 규칙 기반으로 돈다.
- `services/recommender` 적합 판정(`fit.py`)·CMF(`cmf.py`)·맞춤장과 배치·할인(`benefits.py`). 순수 Python, 테스트 우선.
- `services/blender-worker` USDZ→room.json(`converter.py`, usd-core), glb(`glb.py`), 미리보기 렌더(`plan_render.py`), Blender 스크립트(`bpy_scripts/`).
- `services/sim` 채광·동선·Wi-Fi 등 살아 보기 시뮬레이션 (순수 Python 근사, 결과에 `assumptions` 함께). 스펙 `docs/specs/sim.md`.
- `services/api` FastAPI(`main.py` 하나에 라우트 전부) + 웹 정적 서빙. 집을 바꾸는 요청은 `gate.py`가 고객 링크 토큰(`X-Share-Token`)이나 로그인을 확인한다. `services/mcp-server` MCP 도구.
- `apps/web` 빌드 없는 정적 SPA (three.js 0.160.0을 apps/web/vendor에 포함, 오프라인 시연 가능). `app.js`가 해시 주소로 화면을 고르고 `js/*.js`(ES 모듈)를 부른다. API 주소는 `config.js`의 `window.LGB_API`이고, Pages 배포 때 `deploy/pages-build.sh`가 새로 쓴다.
- `tests/unit`·`integration` pytest, `tests/web` node 테스트, `tests/e2e` Playwright 스크립트. `deploy/` 서버 배포 스크립트 (자세히는 `docs/deploy.md`).

## 코딩 규칙
- 변환기·recommender 변경은 **테스트 먼저**(RED → GREEN → REFACTOR). 판정 규칙은 `docs/specs/fit-rules.md`와 일치해야 한다.
- 판정·점수는 코드가 계산한다. LLM 프롬프트나 도구 설명에 계산을 맡기지 않는다.
- room.json 단위 m, 카탈로그 단위 mm. 평면 좌표 (x, y) = 3D (x, z), Y-up.
- 모든 주소·포트·토큰은 `.env` (`.env.example` 참고). 코드에 하드코딩 금지.
- MCP 도구는 표준 MCP만, 입력은 엄격한 스키마, 설명은 짧고 모델 중립. 새 도구는 Claude Code와 Codex **둘 다**에서 호출해 본 뒤 완료.

## 금지 사항
- 카탈로그(`data/catalog/products.json`)에 LGE.COM에서 확인하지 않은 값을 넣지 않는다. 모르면 `null`. 모든 항목에 `source_url`, `source_checked_at`. 출처는 `docs/catalog-sources.md`에 기록.
- `demo_fixture.json`과 `demo_showcase.json`은 가상 데이터다. 발표 화면에서 실제 제품처럼 보이게 하지 않는다(웹에 "가상" 배지가 뜬다). `demo_showcase.json`은 설정과 상관없이 배포 서버에도 늘 나오니 시연에 쓸 것만 두고, 시연이 끝나면 비운다.
- 서버가 팀원의 Claude/ChatGPT **구독 로그인(OAuth 토큰)으로 LLM을 호출하는 코드**를 만들지 않는다 (기획 §7).
- 시연 경로에 임의 Python/Blender 코드 실행 도구를 넣지 않는다.
- 공개 주소로 MCP를 열 때 `MCP_HTTP_TOKEN` 없이 열지 않는다 (서버가 시작을 거부함).

## 네 명 작업 (브랜치·PR·배포)
자세한 순서는 `docs/team.md`. PC마다 처음 한 번 `bash scripts/setup-pc.sh <내 브랜치>`를 돌린다 (jaegon 직접 push를 막는 훅을 켜고 설치까지 한다).
- 저장소는 팀 저장소 2Jaegon/LG_HouseTwin 하나. 앱 코드 기준·배포 브랜치는 `jaegon`이다 (웹으로 바로 자동 배포). 저장소 기본 브랜치도 `jaegon`이라 PR은 따로 적지 않아도 `jaegon`으로 간다. `main`은 팀원 문서용이라 앱 코드가 없고, 건드리지 않는다. 예전 jiye-1111/lg-ax-builtin은 쓰지 않는다.
- 사람마다 브랜치 하나를 계속 쓴다: `taeboshim`(taeboshim), `yumin`(a01020886714-source), `jiyeonson-app`(sjijiy00). `jaegon` 담당(2Jaegon, 개발 PC DESKTOP-1TISKR6의 Claude Code)은 `claude/<기능>`. `jiyeonson`은 3D 모델 자료 브랜치라 `jaegon`에 합치지 않는다. 다른 사람 브랜치에는 push하지 않는다.
- `jaegon`에 직접 push·force push 금지. 내 브랜치 → PR(`--base jaegon`) → `uv run pytest --all` 통과하면 직접 머지.
- 사람 브랜치의 PR은 일반 머지(`gh pr merge --merge`)만. squash·브랜치 삭제 금지 (다음 PR부터 충돌남).
- 머지하면 웹과 API 서버 둘 다 자동으로 반영된다. 웹은 Cloudflare Pages, API 서버는 GitHub Actions(`.github/workflows/deploy-api.yml`)가 올린다. API 쪽은 서버 코드(`services/`, `data/`, `deploy/`, `pyproject.toml`, `uv.lock`)가 바뀐 머지에서만 돌고, 돌 때마다 API가 몇 초 재시작되니 시연 중에는 머지하지 않는다. 확인은 `gh run list --workflow deploy-api.yml`, 다시 돌리기는 `gh workflow run deploy-api.yml` (`docs/team.md` 6장).
- 한 PC에서 AI 스레드를 여럿 돌릴 때는 메인 폴더가 아니라 워크트리에서 한다: `git worktree add .worktrees/<이름> -b claude/<기능> origin/jaegon`. 메인 폴더는 여러 스레드가 같이 써서 브랜치가 바뀌거나 뒤처져 있을 수 있다. `git stash`는 워크트리끼리 같이 쓰니 임시 커밋을 쓴다.
- 시작하면 바로 초안 PR(`gh pr create --draft --base jaegon`)을 올리고, 시작 전에 `gh pr list --base jaegon`으로 열린 PR과 겹치는 기능·파일을 피한다.
- 머지 전에 `git merge origin/jaegon`으로 최신을 합친다. 이미 push한 브랜치는 rebase하지 않는다.
- 웹 JS·CSS를 바꾸면 `apps/web/sw.js` `VERSION`을 올린다. 이 줄이 충돌하면 양쪽 중 큰 숫자 + 1.
