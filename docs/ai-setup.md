# AI 도구 설치·확인 가이드

어떤 AI 도구로 이 프로젝트를 이어받든, 작업 전에 이 순서로 설치하고 마지막 "확인"까지 통과시킨다.
작업하는 방법은 [workflow.md](workflow.md), 프로젝트 전체는 [PROJECT_GUIDE.md](../PROJECT_GUIDE.md).

명령은 Windows PowerShell 기준이다. 확인한 날짜는 2026-12-06이고, 근거를 "출처"에 적었다. "확인 못 함"은 실제로 확인하지 못한 것이라 그 도구에서 처음 쓸 때 직접 확인한다.

## 1. 도구별로 되는 것 (한눈에)

| 항목 | Claude Code | Codex | Cursor | Gemini CLI | Antigravity |
|---|---|---|---|---|---|
| 규칙 파일 | `CLAUDE.md` | `AGENTS.md` | `AGENTS.md` + `.cursor/rules/housetwin.mdc` | `GEMINI.md`(AGENTS.md를 불러옴) | `AGENTS.md`(공식 개요 문서에 지원이라고 나옴). 안 읽으면 첫 메시지로 읽으라고 한다 |
| ECC | 플러그인 (전부) | 기본 플러그인 | 어댑터 (일부) | 어댑터 (일부) | 어댑터 (실험) |
| SKILL.md 스킬 (superpowers 등) | 됨 | 됨 | 됨 | 됨 | 됨 |
| 슬래시 명령 (`/ecc:plan` 등) | 됨 | 스킬은 `$이름`으로 부름 | 확인 못 함 | 확인 못 함 | 확인 못 함 |
| 훅 (GateGuard, graphify 안내, claude-mem 기록) | 됨 | 확인 못 함 | ECC가 `.cursor/hooks`를 깔아 줌 | 확인 못 함 | `antigravity-home --enable-hooks`(실험) |
| graphify | CLI + 스킬 | CLI + 스킬 (`$graphify`) | CLI + 규칙 | CLI + 스킬 | CLI + 스킬 |
| claude-mem | 됨 | README상 지원 | README상 지원 | 확인 못 함 | `--ide antigravity` |
| 맥락 정리 | `/compact` | `/compact` | 확인 못 함 | `/compress` | `/compact` (CLI 1.2.15+) |
| MCP `lg-builtin` | `.mcp.json` 자동 | `.codex/config.toml` 자동 | 수동 등록 | 수동 등록 | 수동 등록 |
| uv·pytest·pytest-xdist | 됨 | 됨 | 됨 | 됨 | 됨 (프로젝트 의존성이라 도구와 상관없음) |

Gemini CLI 문서에는 2026-06-18부터 무료·Google One 사용자는 Antigravity CLI로 바뀌었다고 적혀 있다. 무료로 쓰면 Antigravity 열을 본다.
병렬·서브에이전트를 도구별로 쓰는 법은 [workflow.md](workflow.md) 9장.

Claude Code에서만 온전히 되는 것은 **훅과 슬래시 명령**이다. 다른 도구에서는 이렇게 대신한다.
- 스킬은 SKILL.md 형식이라 어느 도구든 설치하면 쓴다. 자동으로 안 잡히면 "superpowers의 test-driven-development 스킬대로 해"처럼 이름으로 부른다.
- GateGuard 훅이 없는 도구에서는 [workflow.md](workflow.md) "GateGuard"의 질문(무엇을 바꾸나, 되돌리는 법, 지예의 원래 요청)을 스스로 답하고 진행한다.
- graphify 훅이 없으면 탐색 전에 `graphify query`를 직접 부른다.
- claude-mem이 없으면 `docs/STATUS.md`와 `docs/builtin-layout/PROGRESS.md`가 기억 역할을 한다. 원래 이 파일들이 기준이다.

출처
- ECC: https://github.com/affaan-m/ECC README, 설치된 ECC 2.2.3의 `scripts/install-apply.js`(대상 목록), `skills/gateguard/SKILL.md`
- 스킬 폴더: `npx skills`(vercel-labs/skills) 패키지의 에이전트 목록. Codex `~/.agents/skills`, Cursor `~/.cursor/skills`, Gemini CLI `~/.gemini/skills`, Antigravity `~/.gemini/config/skills`, 프로젝트 단위는 모두 `.agents/skills`
- graphify: `graphify install --help`의 플랫폼 목록, https://github.com/safishamsi/graphify README
- claude-mem: https://github.com/thedotmack/claude-mem README
- 맥락 정리: Codex·Gemini CLI 문서 요약, Antigravity 공식 문서 https://antigravity.google/docs/commands/compact/

## 2. 공통 준비 (모든 도구, PC마다 한 번)

```powershell
winget install --id Git.Git
winget install --id GitHub.cli
winget install --id astral-sh.uv
winget install --id OpenJS.NodeJS.LTS        # npx (스킬·claude-mem·ECC 설치에 씀). Node 20.19+ 또는 22.12+
gh auth login                                 # 개발 PC는 2Jaegon, Codex PC는 sjijiy00
git clone https://github.com/2Jaegon/LG_HouseTwin
cd LG_HouseTwin
git switch jaegon                             # Codex PC는 jiyeonson-app
uv sync --extra dev                           # pytest-xdist·psutil까지 같이 깔린다
copy .env.example .env                        # 키 값은 다른 PC의 .env·.env.ai에서 직접 옮겨 적는다
```

확인: `uv run pytest -q`가 통과하고 마지막 줄에 `passed`. 워커가 여러 개 뜨면 병렬이 켜진 것이다(`-n auto`가 pyproject에 기본으로 들어 있음). 느린 테스트까지는 `uv run pytest --all`.

## 3. ECC (가장 먼저)

ECC는 계획·TDD·검증·맥락 정리·GateGuard 등 이 프로젝트 작업 방식의 바탕이다. 도구마다 한 가지 방법으로만 설치한다(겹쳐 깔지 않는다).

| 도구 | 설치 |
|---|---|
| Claude Code | 대화창에서 `/plugin marketplace add https://github.com/affaan-m/ECC` → `/plugin install ecc@ecc` → Claude Code 다시 시작 |
| Codex | `codex plugin marketplace add affaan-m/ECC` → `codex plugin add ecc@ecc` |
| Cursor | 아래 "ECC 저장소 받기" 뒤 프로젝트 폴더에서 `install.ps1 --target cursor --profile minimal` |
| Gemini CLI | 같은 방식으로 `install.ps1 --target gemini --profile minimal` (`.gemini/`에 설치) |
| Antigravity | 같은 방식으로 `install.ps1 --target antigravity --profile minimal` (`.agents/`에 설치). 전역 플러그인·훅은 `--target antigravity-home --profile core --enable-hooks`(실험) |
| Copilot | 같은 방식으로 `install.ps1 --target copilot --profile full` (훅 없음) |

ECC 저장소 받기 (Cursor·Gemini·Antigravity·Copilot, 그리고 Claude Code 규칙 복사에 씀):

```powershell
git clone https://github.com/affaan-m/ECC.git $HOME\src\ECC
```

프로젝트 폴더에 까는 대상(`.cursor`, `.gemini`, `.agents`)은 LG_HouseTwin 폴더에서 `& $HOME\src\ECC\install.ps1 --target <대상> --profile minimal`로 부른다. 생긴 폴더는 커밋하지 말고 각 PC에 둔다(`.git/info/exclude`에 넣는다).

Claude Code 규칙 복사 (플러그인은 규칙을 못 깔아서 따로. 매 세션 읽히니 공통과 Python만):

```powershell
New-Item -ItemType Directory -Force $HOME\.claude\rules\ecc
Copy-Item -Recurse $HOME\src\ECC\rules\common, $HOME\src\ECC\rules\python $HOME\.claude\rules\ecc\
```

확인
- Claude Code: `/plugin list ecc@ecc`에 보이고, 스킬 목록에 `ecc:tdd-workflow`, `ecc:verification-loop`, `ecc:strategic-compact`, `ecc:blueprint`, `ecc:plan-orchestrate`, `ecc:gateguard`가 있다. `~\.claude\rules\ecc\common`이 있다.
- Codex: `codex plugin list --json`에 `ecc@ecc`.
- 나머지: 설치한 폴더(`.cursor`, `.gemini`, `.agents`)에 `skills`가 생겼는지.

## 4. 스킬 묶음 (find-skills, superpowers, karpathy, matt pocock)

전부 SKILL.md 형식이라 `npx skills`로 도구를 골라 설치한다. `-g`는 PC 전체, `-a`는 대상 도구(`claude-code`, `codex`, `cursor`, `gemini-cli`, `antigravity`, `github-copilot`). 쓰는 도구마다 `-a`를 바꿔 한 번씩.

```powershell
npx skills add https://github.com/vercel-labs/skills --skill find-skills -g -a claude-code
npx skills add obra/superpowers -g -a claude-code
npx skills add multica-ai/andrej-karpathy-skills -g -a claude-code
npx skills add mattpocock/skills -g -a claude-code
```

확인: `npx skills list -g`에 `find-skills`, `test-driven-development`, `verification-before-completion`, `karpathy-guidelines`, `grilling`, `tdd` 등이 보인다.

그다음 겹치는 6개는 뺀다. 여러 갈래를 나눠 돌리고 넘기는 일은 아래 Orca가 맡는다.

```powershell
npx skills remove dispatching-parallel-agents subagent-driven-development using-git-worktrees handoff claude-handoff chief-of-staff -g -y
```

다시 쓰고 싶으면 하나씩 넣는다: superpowers 쪽 세 개는 `npx skills add obra/superpowers --skill <이름> -g -a claude-code -a codex -y`, 나머지 세 개는 `npx skills add mattpocock/skills --skill <이름> -g -a claude-code -a codex -y`.

## 4-1. Orca (여러 에이전트 나눠 돌리기)

2026-12-08부터 여러 갈래 작업은 Orca(stablyai/orca, MIT, 무료)로 나눠 돌린다. 갈래마다 워크트리를 하나씩 만들고 그 안에서 Claude Code가 따로 일한 뒤 결과를 돌려준다.

```powershell
winget install --id StablyAI.Orca -e
npx skills add stablyai/orca --skill orca-cli --skill orchestration -g -a claude-code -a codex -y
```

설치 뒤 Orca를 한 번 열어 Claude Code 로그인이 돼 있는지 보고, 이 저장소를 등록한다.

```powershell
& "$env:LOCALAPPDATA\Programs\orca\resources\bin\orca.exe" repo add --path "<저장소 폴더>" --json
```

확인: `orca status --json`에 `app.running: true`, `orca agent installed --json`에 `claude`. `orca` 명령을 못 찾으면 위처럼 전체 경로로 부른다. 쓰는 법은 [workflow.md](workflow.md) 9장.

## 4-2. context7·ponytail·caveman (Claude Code 플러그인)

- context7: 라이브러리 최신 문서를 찾아 주는 MCP. 코드에 라이브러리 API를 새로 쓸 때 부른다.
- ponytail: 꼭 필요한 만큼만 고치게 하는 코딩 습관. 세션 시작 때 켜진다.
- caveman: 답을 짧게 줄이는 말투. 세션 시작 때 켜진다. 터미널 출력에만 쓰고 보고·커밋·문서는 평소 문장으로 쓴다(CLAUDE.md).

```powershell
claude plugin install context7@claude-plugins-official
claude plugin marketplace add DietrichGebert/ponytail
claude plugin install ponytail@ponytail
claude plugin marketplace add JuliusBrussee/caveman
claude plugin install caveman@caveman
```

확인: `claude plugin list`에 세 개가 enabled, `claude mcp list`에 `plugin:context7:context7 ... Connected`. 새 세션 시작 때 `CAVEMAN MODE ACTIVE`, `PONYTAIL MODE ACTIVE`가 뜬다. caveman 설치 때 나오는 "packages ... were not installed" 안내는 설치 도구용 패키지 얘기라 무시해도 된다(훅은 node 기본 모듈만 쓴다). 끄려면 세션에서 "stop caveman", "stop ponytail".

## 5. graphify (코드 지도)

```powershell
uv tool install graphifyy                  # 패키지 이름은 y가 두 개. 명령은 graphify
uv tool update-shell                       # graphify를 못 찾으면 한 번, 터미널 다시 열기
graphify install                           # Claude Code. 다른 도구는 --platform codex | cursor | gemini | antigravity (Windows Antigravity는 antigravity-windows)
$env:GRAPHIFY_BACKEND = "none"             # LLM을 안 부르게. 영구로는 사용자 환경 변수에 넣는다
graphify extract . --code-only
graphify cluster-only . --no-label
```

확인: `graphify-out/GRAPH_REPORT.md`가 생기고 `graphify query "도면 읽기"`가 파일·줄을 돌려준다. `graphify-out/`은 커밋하지 않는다.

Windows에서 Claude 데스크톱 앱(스토어 설치판) 세션으로 `pip install --user uv`나 `uv tool install`을 하면 앱 전용 폴더(`%LOCALAPPDATA%\Packages\Claude_…\LocalCache\Roaming`)에 깔린다. 그러면 VS Code나 일반 터미널에서는 `uv`가 없다고 나오고 graphify는 `uv trampoline failed to canonicalize script path`로 죽는다. `.mcp.json`의 `lg-builtin`도 `uv`를 못 찾아 연결이 끊긴다. 일반 터미널에서 한 번 더 깔면 된다: `python -m pip install --user uv` → `uv tool install graphifyy --force`.

## 6. claude-mem (세션 기억)

```powershell
npx claude-mem install                     # 쓰는 도구를 고른다. 특정 도구만이면 --ide antigravity 처럼
```

- 설치 중 로그인·제공자 선택이 나온다. 온라인을 쓰지 않으려면 `$env:CLAUDE_MEM_ONLINE_OPTIN = "false"`를 먼저 켠다. 사용 통계는 `npx claude-mem telemetry disable`.
- Codex·Cursor는 README에 지원이라고 적혀 있다. `--ide` 정확한 이름은 `npx claude-mem --help`로 본다(확인 못 함).
- 다 깔고 도구를 다시 시작한다.

확인: `npx claude-mem doctor`가 Bun·uv·훅·워커를 모두 통과. 기록 보기 주소는 시작할 때 찍히는 워커 주소의 `/viewer`(포트는 `~/.claude-mem/settings.json`).

## 7. 이 PC들의 현재 상태 (2026-12-06)

- 개발 PC(DESKTOP-1TISKR6, Claude Code): ECC 2.2.3 플러그인과 규칙(common·python), 스킬 4묶음(전역, Codex·Cursor·Gemini CLI·Copilot에도 연결), graphify, claude-mem 17.2.4 설치됨. Codex·Gemini CLI·Antigravity는 안 깔림. graphify git 훅은 안 깔고 코드를 바꾼 뒤 `graphify update .`로 갱신한다. 12-09에 context7·ponytail 5.3.3·caveman 5.1.0 플러그인이 켜져 있고 context7 연결까지 확인했다.
- Codex PC(sjijiy00): 확인 못 함. 위 2~6을 Codex 기준으로 따라 한다.

## 8. 마지막 확인 (도구 상관없이)

1. `git status -sb`가 내 브랜치를 가리킨다.
2. `uv run pytest -q` 통과.
3. AI에게 "PROJECT_GUIDE.md 요약하고, 지금 쓸 수 있는 스킬 중 tdd·검증·계획 스킬 이름을 말해 봐"라고 물어 제대로 답하면 준비 끝.
