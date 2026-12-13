# LG HouseTwin 프로젝트 안내서

Claude Code, Codex, Cursor, Gemini CLI, Copilot 등 어떤 AI 도구로 이 폴더를 열어도 처음에 이 파일부터 읽는다.
코딩 규칙·금지 사항·실행 명령은 [AGENTS.md](AGENTS.md)(= CLAUDE.md)에 있고, 여기서는 반복하지 않는다.
지금 진행 중인 일과 남은 일은 [docs/STATUS.md](docs/STATUS.md)에 있다.

> **스킬 없이 한 작업은 인정하지 않는다.**
> 모든 작업은 시작할 때 맞는 스킬(ECC 먼저, 그다음 superpowers·matt pocock·karpathy)을 실제로 불러 쓰고, 결과 보고에 실제로 부른 스킬 이름을 적는다. 맞는 스킬을 모르면 find-skills로 찾는다. 작업 종류별 스킬은 [docs/workflow.md](docs/workflow.md) 1장.

## 0. 이어받으면 먼저

1. **설치**: [docs/ai-setup.md](docs/ai-setup.md) 순서대로 ECC → 스킬 묶음(find-skills, superpowers, karpathy, matt pocock) → Orca(여러 갈래 나눠 돌리기) → graphify → claude-mem을 깔고 "확인"까지 통과시킨다. 도구별(Claude Code, Codex, Cursor, Gemini CLI, Antigravity)로 되는 것과 대신하는 방법이 표로 있다.
2. **작업 방식**: [docs/workflow.md](docs/workflow.md). 기본은 ECC 스킬(계획 blueprint, 구현 tdd-workflow, 검증 verification-loop, 맥락 정리 strategic-compact, 위험 명령 gateguard)이고, 워크트리로 자리 잡기 → 서로 안 겹치는 일은 서브에이전트·워크트리로 동시에 → 관련 테스트만 병렬로 → graphify로 코드 찾기 → 끝낼 때 `uv run pytest --all` → PR 머지 → STATUS.md 고치기 순서다.
3. **지금 상황**: [docs/STATUS.md](docs/STATUS.md).

## 1. 무엇을 만드나

LG HouseTwin은 우리 집을 3D로 옮겨 LG 가전(특히 빌트인)을 미리 놓아 보는 서비스다. LG전자 AX School 3차 프로젝트의 시연용 프로토타입이다.

1. 아이폰 LiDAR 스캔(USDZ, RoomPlan)이나 아파트 도면 그림을 올린다.
2. 서버가 `room.json`(벽·문·창·가구, 단위 m)과 3D 모델을 만든다. 도면은 AI가 치수를 읽고 코드가 벽을 찾는다.
3. 웹 3D 화면에서 LG 제품을 놓으면 코드가 들어가는지 판정하고(적합·조건부·불가와 까닭), 맞춤 주방장 배치안·마감재(CMF)·할인 가격을 보여 준다.
4. 채팅 도우미 "하우니"와 MCP 도구로 말로도 같은 집을 바꾼다. 채팅과 웹은 같은 서비스 계층을 거쳐 서로 맞춰진다.

기획은 [기획.md](기획.md), 팀 기획 문서는 [docs/jaegon/](docs/jaegon/)(PRD·요구사항·화면·아키텍처·ERD), 구현 계획은 [plan.md](plan.md)다.

## 2. 폴더 한눈에

| 폴더 | 내용 |
|---|---|
| `services/core` | 모델·SQLite 저장소·`Service`(상태 바꾸기는 전부 여기로), 도면 읽기(`plan_read.py`), AI 해석(`ai_style.py`) |
| `services/recommender` | 설치 판정(`fit.py`), CMF, 맞춤장 배치, 할인(`benefits.py` 실시간, `discounts.py` 시트 저장본) |
| `services/blender-worker` | USDZ → room.json(`converter.py`), glb, 미리보기 렌더, Blender 스크립트 |
| `services/sim` | 채광·일조·와이파이·동선 계산 |
| `services/api` | FastAPI + 웹 정적 서빙 (`uv run lgb-api`) |
| `services/mcp-server` | MCP 도구 (`lg-builtin`, `.mcp.json`·`.codex/config.toml`로 자동 등록) |
| `apps/web` | 빌드 없는 정적 SPA. three.js는 `vendor/`에 포함. `sw.js`의 `VERSION`이 캐시 버전 |
| `data/catalog` | LG 제품 카탈로그(LGE.COM 확인값만), 설치 규칙, 라인업 |
| `tests/unit`·`integration`·`web`·`e2e` | pytest, `node --test tests/web/*.test.mjs`, 브라우저 e2e 스크립트 |
| `deploy/` | 서버 설치·갱신 스크립트, Caddy, systemd, Pages 빌드 |
| `docs/specs` | 판정 규칙(`fit-rules.md`) 등 구성요소 스펙 |
| `docs/builtin-layout` | 빌트인 자동 설계의 계획·규칙·진행 기록(`PROGRESS.md`에 단계별 남은 것) |
| `docs/handoff` | 기능별 인수인계 문서 (할인은 `2026-12-03-benefits-handoff.md`) |

## 3. 로컬에서 돌리기

```powershell
uv sync --extra dev
copy .env.example .env      # 처음 한 번. 값은 팀원에게 직접 받는다
start.bat                   # 서버를 켜고 브라우저를 연다
```

- `start.bat`은 `.env`의 `API_PORT`로 연다. 개발 PC는 `API_PORT=8010`을 쓴다(http://localhost:8010). 기본값은 8000.
- AI 키는 `.env.ai`에 따로 둔다(`GEMINI_API_KEY` 등). 키가 없으면 하우니·도면 읽기는 규칙 기반으로만 돈다.
- Blender가 있으면 `.env`에 `BLENDER_BIN`(개발 PC: `C:\Program Files\Blender Foundation\Blender 5.3\blender.exe`)과 `USE_BLENDER=1`. 없으면 Python 폴백으로 렌더한다.
- 그래픽카드가 있는 PC는 `.env`에 `BLENDER_DEVICE=GPU`도 둔다. 렌더가 GPU(NVIDIA는 OptiX)로 돌아 개발 PC(RTX 5060)에서 렌더 테스트가 31초 → 16초. 비우면 CPU라서 GPU 없는 서버는 그대로다. Blender 창에서 직접 렌더할 때도 GPU로 돌게 하려면 한 번만 `blender -b -P services/blender-worker/worker/bpy_scripts/render_device.py -- --save`.
- 집 데이터(`storage/`)는 PC마다 따로다. 다른 PC의 집은 보이지 않는다.
- 쓰기 API(하우니 `/assist` 등)는 `x-share-token` 헤더가 필요하다. 값은 업로드 응답의 `share_token`.
- uv가 PATH에 없으면 개발 PC는 `$env:APPDATA\Python\Python314\Scripts\uv.exe`.

## 4. 테스트

- 평소: `uv run pytest` (느린 `slow` 테스트는 빠짐, 약 1분). 커밋·PR 전에 한 번: `uv run pytest --all` (전부). 속도 규칙(병렬 `-n auto`, 고치는 중에는 관련 테스트만, 코드 구조는 graphify 그래프부터)은 AGENTS.md "빠르게 작업하기"를 따른다.
- 웹 JS: `node --test tests/web/*.test.mjs`.
- Windows에서 `bash`가 WSL 껍데기로 잡히면 `tests/integration/test_deploy.py`가 실패한다. `C:\Program Files\Git\bin`을 PATH 앞에 두고 돌린다.
- 변환기·recommender는 테스트 먼저 쓴다(RED → GREEN). 판정 규칙은 `docs/specs/fit-rules.md`와 맞아야 한다.

## 5. 배포

자세한 건 [docs/deploy.md](docs/deploy.md).

| | 어디 | 주소 | 반영 |
|---|---|---|---|
| 웹 | Cloudflare Pages `lg-housetwin` | https://lg-housetwin.pages.dev | `jaegon`에 머지하면 자동 |
| API | AWS Lightsail `HouseTwin`(서울) | https://api-housetwin.54-116-67-76.sslip.io | 서버 코드가 바뀐 머지면 자동 (GitHub Actions) |

- API 갱신: `jaegon`에 서버 코드(`services/`, `data/` 등)가 머지되면 GitHub Actions `API 서버 배포`가 알아서 한다. 확인 `gh run list --workflow deploy-api.yml`, 다시 돌리기 `gh workflow run deploy-api.yml`. 손으로 하려면 접속 키가 있는 PC에서 `ssh housetwin 'bash ~/apps/lg-ax-builtin/deploy/update-server.sh'` (서버 폴더 이름은 옛 이름 그대로). 다른 브랜치를 올려 보려면 `BRANCH=<브랜치>`.
- 확인: `https://api-housetwin.54-116-67-76.sslip.io/api/health`가 `{"ok":true,...}`.
- 서버 코드도 바뀌는 PR은 웹과 API를 같이 반영한다. 웹만 먼저 나가면 화면이 옛 API를 부른다.
- Pages 설정(환경변수 등)을 바꾼 뒤에는 `jaegon` 배포에서 "배포 다시 시도"를 눌러야 적용된다.

## 6. 브랜치와 PR

전체 규칙은 AGENTS.md "네 명 작업"과 [docs/team.md](docs/team.md)(PC 처음 준비, 직접 옮길 파일, 작업 순서, 서버 반영). 핵심만:

- 저장소는 팀 저장소 `2Jaegon/LG_HouseTwin` 하나, 기준·배포 브랜치는 `jaegon`. `jiye` 브랜치와 옛 `jiye-1111/lg-ax-builtin`은 더 쓰지 않는다. 팀 `main`은 팀원 문서용이다.
- 사람마다 브랜치 하나: `taeboshim`, `yumin`, `jiyeonson-app`(sjijiy00). `jaegon` 담당(2Jaegon)은 `claude/<기능>`. PC마다 처음 한 번 `bash scripts/setup-pc.sh <내 브랜치>`.
- 시작 전에 `gh pr list --base jaegon`으로 겹치는 파일을 피하고, 초안 PR(`--base jaegon`)부터 올린다.
- 머지 전에 `git merge origin/jaegon`, `uv run pytest --all` 통과 후 직접 머지. `jaegon`에 직접 push·force push는 하지 않는다.
- 웹 JS·CSS를 바꾸면 `apps/web/sw.js`의 `VERSION`을 올린다.

## 7. 비밀값

- 키·비밀번호·토큰은 `.env`, `.env.ai`(둘 다 git 제외)와 서버 `.env`에만 둔다. 이름은 `.env.example`에 있다.
- 키 값은 문서·커밋·PR·채팅·로그 어디에도 쓰지 않는다. PC 사이에는 직접 옮겨 적는다.

## 8. AI와 데이터

- 하우니·도면 읽기 AI는 Gemini 무료 키(`GEMINI_API_KEY`, `STYLE_AI_PROVIDER=gemini`)를 쓴다. 기본 모델은 `gemini-3.5-flash-lite`(하우니 1~2초, 도면 7초쯤). 무료 등급에서 큰 모델은 503·시간 초과가 잦다. OpenAI 키는 크레딧이 없어 쓰지 않는다.
- AI는 해석만 하고, 판정·점수·가격은 코드가 계산한다.
- 할인은 재곤 님 방식이 기준이다: n8n이 LG 할인 정보를 모아 구글 시트에 올리고, 서버가 시트를 실시간으로 읽는다(`recommender/benefits.py`, `LGB_SOURCE=sheets`, `LGB_SHEETS_ID`). 예전 시트 저장본 할인(쿠폰·결제수단·번들)은 `recommender/discounts.py`에 남아 있다.
- 카탈로그에는 LGE.COM에서 확인한 값만 넣고, 모르면 `null`.

## 9. 글쓰기와 작업 방식

- 커밋 메시지·문서·PR 등 저장소에 남는 글은 지예가 직접 쓴 것처럼 쓴다. 짧은 한국어 평서문, 커밋은 `feat:`·`fix:`·`docs:`·`chore:`·`test:` + 한글 요약. AI 이름이나 자동 서명(Co-Authored-By, Generated with … 등)은 넣지 않는다.
- 선택지가 생기면 추천안으로 바로 진행하고 무엇을 골랐는지 알린다. 돈이 드는 일, 되돌릴 수 없는 삭제, 로그인·키처럼 지예 손이 필요한 일만 먼저 묻는다. 요청이 애매하면 시작 전에 되물어 무엇을 할지 확정한다.
- 결과를 보고할 때는 쓴 스킬·도구 이름을 같이 적는다.
- 어떤 AI 도구든 ECC를 기본으로 find-skills, superpowers, karpathy-guidelines, mattpocock skills를 함께 쓴다. 작업 종류별 스킬과 도구별 부르는 법은 [docs/workflow.md](docs/workflow.md) 1장.
- 단계가 끝나면 남길 내용을 `docs/builtin-layout/PROGRESS.md`나 `docs/STATUS.md` 같은 파일에 먼저 적는다. 다음 AI는 채팅 기록을 못 본다.
