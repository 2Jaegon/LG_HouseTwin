# AGENTS.md — 프로젝트 규칙 (CLAUDE.md와 같은 내용 유지)

LiDAR 스캔 기반 LG 빌트인 가전 공간 설계 서비스. **시연 전용 프로토타입**, 팀 PC에서 전부 로컬 실행.
기획: `기획.md` · 구현 계획: `plan.md` · 구성요소 스펙: `docs/specs/` · 빌트인 자동 설계: `docs/builtin-layout/` (계획·규칙·진행)
**처음이면 `PROJECT_GUIDE.md`(제품·실행·배포·비밀값·글쓰기 규칙)와 `docs/STATUS.md`(최근 한 일·남은 일)부터 읽는다. 도구·스킬 설치는 `docs/ai-setup.md`, 작업 순서·ECC 스킬은 `docs/workflow.md`.**
**모든 작업은 맞는 스킬(ECC 먼저)을 실제로 불러 쓰고 보고에 그 이름을 적는다. 스킬 없이 한 작업은 인정하지 않는다.**

## 실행 명령
```bash
uv sync --extra dev                       # 설치 (Python 3.11+)
uv run pytest                             # 테스트 (병렬, 느린 것 빼고. 아래 '빠르게 작업하기')
uv run pytest --all                       # 느린 테스트까지 전부 (커밋·PR 전에 한 번)
uv run lgb-api                            # 웹 + API  → http://localhost:8000
uv run python -m mcp_server               # MCP stdio (Claude Code·Codex가 자동 실행)
uv run python -m mcp_server --http        # MCP Streamable HTTP → http://127.0.0.1:8765/mcp (MCP_HTTP_TOKEN 필요)
uv run python -m worker.converter X.usdz  # USDZ → room.json 출력
```

## 빠르게 작업하기 (모든 작업 기본)
- 테스트는 병렬이 기본이다. `uv run pytest`가 pytest-xdist로 물리 코어 수만큼 나눠 돌린다 (GPU PC 기준 전체 3분 37초 → 1분).
- 고치는 중에는 관련 테스트만 돌린다. 파일 몇 개는 `-n0`이 더 빠르다 (워커 띄우는 시간이 없음).
  `uv run pytest tests/unit/test_fit.py -n0` · 이름으로 고르기 `-k cabinet` · 방금 실패한 것만 `--lf` · 실패한 것부터 `--ff`
- 느린 테스트(도면 이미지 읽기·실사·실제 스캔)는 `@pytest.mark.slow`가 붙어 있어 그냥 `uv run pytest`에선 빠진다 (2분 18초 → 1분). 테스트 파일을 골라 돌리면 그 파일의 느린 테스트도 돈다. 새로 만든 테스트가 몇 초씩 걸리면 slow를 붙인다.
- 느린 테스트까지 전부(`uv run pytest --all`)는 커밋·PR 전에 한 번만 돌린다. print·breakpoint로 디버깅할 때도 `-n0`.
- 코드 구조를 알아볼 때는 파일을 열거나 grep하기 전에 graphify 그래프부터 본다. 그래프가 가리킨 줄만 연다. 하위 에이전트에 탐색을 맡길 때도 이 규칙을 같이 적는다.
  `graphify query "질문"` · `graphify explain "이름"` · `graphify def 이름` · `graphify callers 이름` · `graphify tests 이름` · `graphify path "A" "B"` · 전체 구조는 `graphify-out/GRAPH_REPORT.md`
- 코드를 바꾼 뒤에는 `graphify update .`로 그래프를 새로 만든다 (코드만 읽고 LLM은 안 씀, 몇 초).
- 그래프가 없으면 `uv tool install graphifyy` 후 `graphify extract . --code-only`, `graphify cluster-only . --no-label`. 이때 `GRAPHIFY_BACKEND=none`(PowerShell은 `$env:GRAPHIFY_BACKEND="none"`)을 켜 둔다. 안 켜면 환경 변수에 있는 API 키로 LLM을 부를 수 있다. `graphify-out/`은 커밋하지 않는다.
- 긴 세션은 단계가 바뀔 때(조사 → 구현, 디버깅 끝) `/compact`로 맥락을 정리한다 (ECC strategic-compact). 남길 내용은 먼저 파일에 적는다.

## 구조
- `services/core` 모델(`models.py`)·저장소(SQLite)·서비스 계층. **api와 mcp-server는 반드시 `core.service.Service`를 통해서만 상태를 바꾼다** (채팅 ↔ 웹 동기화).
- `services/recommender` 적합 판정(`fit.py`)·CMF(`cmf.py`). 순수 Python, 테스트 우선.
- `services/blender-worker` USDZ→room.json(`converter.py`, usd-core), glb(`glb.py`), 미리보기 렌더(`plan_render.py`), Blender 스크립트(`bpy_scripts/`).
- `services/api` FastAPI + 웹 정적 서빙. `services/mcp-server` MCP 도구.
- `apps/web` 빌드 없는 정적 SPA (three.js 0.160.0을 apps/web/vendor에 포함, 오프라인 시연 가능).

## 코딩 규칙
- 변환기·recommender 변경은 **테스트 먼저**(RED → GREEN → REFACTOR). 판정 규칙은 `docs/specs/fit-rules.md`와 일치해야 한다.
- 판정·점수는 코드가 계산한다. LLM 프롬프트나 도구 설명에 계산을 맡기지 않는다.
- room.json 단위 m, 카탈로그 단위 mm. 평면 좌표 (x, y) = 3D (x, z), Y-up.
- 모든 주소·포트·토큰은 `.env` (`.env.example` 참고). 코드에 하드코딩 금지.
- MCP 도구는 표준 MCP만, 입력은 엄격한 스키마, 설명은 짧고 모델 중립. 새 도구는 Claude Code와 Codex **둘 다**에서 호출해 본 뒤 완료.

## 금지 사항
- 카탈로그(`data/catalog/products.json`)에 LGE.COM에서 확인하지 않은 값을 넣지 않는다. 모르면 `null`. 모든 항목에 `source_url`, `source_checked_at`. 출처는 `docs/catalog-sources.md`에 기록.
- `demo_fixture.json`은 가상 데이터다. 발표 화면에서 실제 제품처럼 보이게 하지 않는다(웹에 "가상" 배지가 뜬다).
- 서버가 팀원의 Claude/ChatGPT **구독 로그인(OAuth 토큰)으로 LLM을 호출하는 코드**를 만들지 않는다 (기획 §7).
- 시연 경로에 임의 Python/Blender 코드 실행 도구를 넣지 않는다.
- 공개 주소로 MCP를 열 때 `MCP_HTTP_TOKEN` 없이 열지 않는다 (서버가 시작을 거부함).

## 두 PC 작업 (개발 PC Claude Code + Codex PC)
자세한 순서는 `docs/two-pc.md`.
- 저장소는 팀 저장소 2Jaegon/LG_HouseTwin 하나. 앱 코드 기준·배포 브랜치는 `jaegon`이다 (웹으로 바로 자동 배포). 팀 `main`은 팀원 문서용이라 건드리지 않는다. 예전 jiye-1111/lg-ax-builtin은 쓰지 않는다.
- `jaegon`에 직접 push·force push 금지. 브랜치 → PR(`--base jaegon`) → `uv run pytest --all` 통과하면 직접 머지.
- 브랜치: 개발 PC(Claude Code, DESKTOP-1TISKR6, GitHub 2Jaegon) `claude/<기능>`, Codex PC(sjijiy00) `jiyeonson-app` 하나를 계속 쓴다. 다른 사람 브랜치(`jiyeonson` 모델 작업 등)에는 push하지 않는다.
- `jiyeonson-app` PR은 일반 머지(`gh pr merge --merge`)만. squash·브랜치 삭제 금지 (다음 PR부터 충돌남).
- 시작하면 바로 초안 PR(`gh pr create --draft --base jaegon`)을 올리고, 시작 전에 `gh pr list --base jaegon`으로 열린 PR과 겹치는 기능·파일을 피한다.
- 머지 전에 `git merge origin/jaegon`으로 최신을 합친다. 이미 push한 브랜치는 rebase하지 않는다.
- 웹 JS·CSS를 바꾸면 `apps/web/sw.js` `VERSION`을 올린다. 이 줄이 충돌하면 양쪽 중 큰 숫자 + 1.
