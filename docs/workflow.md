# 작업 방식 (어떤 AI든 이대로)

이 프로젝트를 이어받은 AI가 빠르고 안전하게 일하는 순서다. 설치는 [ai-setup.md](ai-setup.md), 프로젝트 전체는 [PROJECT_GUIDE.md](../PROJECT_GUIDE.md).
짧은 규칙 원본은 AGENTS.md "빠르게 작업하기"이고, 이 문서는 그 이유와 자세한 쓰는 법이다. 둘이 다르면 AGENTS.md를 따르고 이 문서를 고친다.

## 1. 기본은 ECC

**스킬 없이 한 작업은 인정하지 않는다.** 시작할 때 스킬을 실제로 불러 쓰고(이름만 떠올리는 건 안 친다), 보고에 실제로 부른 스킬 이름을 적는다. 다른 스레드나 하위 에이전트에 일을 맡길 때도 이 규칙을 지시에 같이 적는다.

작업마다 먼저 ECC에서 맞는 스킬을 고르고, 모자라면 superpowers·matt pocock·karpathy 스킬을 함께 쓴다. 새 작업 종류면 find-skills로 더 찾는다.
Claude Code는 `ecc:이름`, Codex는 `$이름`, 그 밖의 도구는 "<이름> 스킬대로 해"로 부른다.

| 작업 | ECC | 함께 쓰는 것 |
|---|---|---|
| 요청 확인 | — | `grilling`(되묻기). 선택지는 추천안으로 바로 정하고 알린다 |
| 조사·검색 | `search-first`, `deep-research`, `codebase-onboarding` | graphify(아래 4) |
| 기획·계획 | `blueprint`(여러 단계 계획), `plan-orchestrate`(여러 에이전트로 나눌 계획), `/ecc:plan` | `writing-plans`, `brainstorming` |
| 구현 | `tdd-workflow` | `test-driven-development`, `tdd`, `karpathy-guidelines`(작게, 필요한 만큼만) |
| 디버깅 | — | `systematic-debugging`, `diagnosing-bugs` |
| 검증 | `verification-loop` | `verification-before-completion` |
| 디자인 | `frontend-design-direction`, `design-system` | `frontend-design` |
| 커밋·PR | `git-workflow`(규칙), `/ecc:prp-commit` | `pr`(PR 본문) |
| 리뷰 | `/ecc:code-review`, `python-review` | `requesting-code-review` |
| 긴 세션 | `strategic-compact` | 아래 6 |
| 위험한 명령 막기 | `gateguard` | 아래 7 |
| 일 나누기·동시 진행 | `plan-orchestrate` (나눌 계획) | Orca `orchestration`(갈래마다 워커), `orca-cli`(워크트리·터미널·넘기기) (아래 9) |

결과를 보고할 때는 쓴 스킬 이름을 같이 적는다.

## 2. 빠르게, 그러나 정확하게

지예의 기준은 "빠르게 하되 꼼꼼하고 실수 없이"다. 속도는 **서로 안 겹치는 일을 동시에** 돌려서 얻고, 정확도는 **검증을 빼지 않는 것**으로 지킨다. 나누는 법은 9장.

- 조사·검색·리뷰처럼 읽기만 하는 일은 서브에이전트 여러 개로 동시에.
- 서로 다른 파일을 고치는 일은 워크트리를 나눠 동시에.
- 같은 파일을 고치거나 앞 결과가 있어야 하는 일은 순서대로.
- 테스트는 관련 테스트만 병렬로 빠르게, 끝낼 때 `--all` 한 번, 마지막에 ECC `verification-loop`.

## 3. 한 작업의 순서

1. **자리 잡기**: 내 작업 폴더를 만든다. 메인 폴더는 다른 스레드도 같이 쓰므로 작업 중에 브랜치가 바뀔 수 있다(2026-12-06에 실제로 다른 브랜치에 커밋이 들어간 일이 있었다).
   ```powershell
   git fetch origin
   git worktree add .worktrees/<이름> -b claude/<기능> origin/jaegon
   ```
   Codex PC는 `jiyeonson-app` 브랜치를 그대로 쓴다.
2. **겹침 확인**: `gh pr list --base jaegon`으로 열린 PR이 고치는 파일을 피한다. 바로 초안 PR(`gh pr create --draft --base jaegon`)을 올려 "지금 이거 하는 중"을 표시한다.
3. **되묻기·계획**: 요청이 애매하면 되물어 할 일을 확정하고, 단계가 여럿이면 계획을 적는다.
4. **테스트 먼저**: 변환기·recommender는 실패하는 테스트부터. 판정 규칙은 `docs/specs/fit-rules.md`와 맞춘다.
5. **관련 테스트만 돌리며 구현** (아래 5). 서로 안 겹치는 조각이 여럿이면 서브에이전트·워크트리로 나눈다(아래 9).
6. **끝내기**: `git merge origin/jaegon` → `uv run pytest --all`(느린 테스트까지 전부) 한 번 → 커밋 전 `git status -sb`로 브랜치 확인 → push → PR 준비 완료 → 통과하면 `gh pr merge --merge`.
7. **기록**: 큰 작업이면 `docs/STATUS.md`(최근 한 일·남은 일)를, 빌트인 설계면 `docs/builtin-layout/PROGRESS.md`를 고친다. 서버 코드가 바뀌었으면 API도 배포한다([deploy.md](deploy.md)).

## 4. graphify로 코드 찾기

코드를 이해할 때 파일을 통째로 열거나 grep부터 하지 않는다. 그래프가 관련 파일·줄을 먼저 짚어 주고, 그 줄만 연다. 토큰과 시간이 크게 준다.

| 하고 싶은 것 | 명령 |
|---|---|
| 질문으로 관련 코드 찾기 | `graphify query "도면에서 벽 길이 읽는 곳"` |
| 이름 하나 설명 | `graphify explain "Service"` |
| 정의 위치 / 부르는 곳 / 관련 테스트 | `graphify def 이름` · `graphify callers 이름` · `graphify tests 이름` |
| 두 개가 어떻게 이어지나 | `graphify path "plan_read" "fit"` |
| 전체 구조 | `graphify-out/GRAPH_REPORT.md` |

- 코드를 바꾼 뒤에는 `graphify update .`(몇 초, LLM 안 씀). `git pull`·머지 뒤에도.
- 워크트리마다 그래프가 따로 필요하면 그 폴더에서 `graphify extract . --code-only` 후 `graphify cluster-only . --no-label`.
- `GRAPHIFY_BACKEND=none`을 꼭 켠다. 안 켜면 환경 변수의 AI 키로 LLM을 불러 돈이 든다.
- 하위 에이전트에게 탐색을 맡길 때도 "graphify부터"를 지시에 넣는다.

## 5. 테스트 빠르게

- `uv run pytest`는 병렬이 기본이다(pytest-xdist, `-n auto`). 느린 테스트(`@pytest.mark.slow`: 도면 이미지 읽기·실사·실제 스캔)는 빠져서 약 1분이다.
- 느린 테스트까지 전부는 `uv run pytest --all`. 커밋·PR 전에 한 번만 돈다. 테스트 파일을 직접 골라 돌리면 그 파일의 slow 테스트도 돈다.
- 새로 만든 테스트가 몇 초씩 걸리면 `@pytest.mark.slow`를 붙인다.
- 고치는 중에는 관련 테스트만, 파일 몇 개면 `-n0`(워커 띄우는 시간이 더 걸림): `uv run pytest tests/unit/test_fit.py -n0`, `-k cabinet`, `--lf`(방금 실패한 것만), `--ff`(실패한 것부터).
- 관련 테스트 찾기: `graphify tests 함수이름`.
- 웹 JS는 `node --test tests/web/*.test.mjs`.
- Windows에서 `bash`가 WSL 껍데기로 잡히면 배포 스크립트 테스트가 실패한다. Git Bash(`C:\Program Files\Git\bin`)를 PATH 앞에 둔다.
- 서버가 켜져 있으면 `uv sync`가 `lgb-api.exe`를 못 지운다. 서버를 끄거나 `uv run --no-sync pytest`.

## 6. 맥락 관리 (strategic-compact, claude-mem)

- 단계가 바뀔 때(조사 → 구현, 디버깅 끝, PR 머지 뒤) 맥락을 정리한다. Claude Code·Codex·Antigravity CLI는 `/compact`, Gemini CLI는 `/compress`. 정리 전에 남길 내용(결정, 남은 일, 재현 방법)을 먼저 파일에 적는다.
- claude-mem은 Claude Code 세션을 자동으로 기록해 다음 세션이 찾아 쓰게 한다. 보조일 뿐이고, 다른 AI·다른 PC가 보는 기준은 저장소 파일(`docs/STATUS.md`, `PROGRESS.md`, PR 본문)이다.
- 다음 AI는 채팅 기록을 못 본다. 결정은 그때그때 파일이나 PR에 남긴다.

## 7. GateGuard

ECC 훅이다. 처음 고치는 파일, 위험한 명령(삭제, 강제 체크아웃 등) 앞에서 멈추고 사실 확인을 요구한다. Claude Code에서 "[Fact-Forcing Gate]"로 보인다.

- 답하는 법: 무엇을 바꾸거나 지우는지, 되돌리는 법 한 줄, 지예의 원래 요청(그대로 인용), 비슷한 문서·규칙이 이미 있는지 검색한 결과. 답한 뒤 같은 작업을 다시 보낸다.
- 처음 쓰는 파일은 같은 메시지에 검색(Glob·Grep)을 먼저 해 두면 통과가 빠르다.
- 끄기는 권하지 않는다. 꼭 필요할 때만 세션 단위로 `ECC_GATEGUARD=off`, 특정 경로 제외는 `GATEGUARD_EXEMPT_GLOBS`(예: `.venv/**,node_modules/**`).
- 훅이 없는 도구(Codex·Gemini CLI 등)는 같은 질문을 스스로 답하고 진행한다.

## 8. 여러 스레드·PC 동시 작업

- 스레드(또는 PC)마다 워크트리 하나, 브랜치 하나. 다른 스레드의 워크트리 폴더(`.worktrees/<남의 이름>`)는 읽기만 한다.
- 같은 파일을 두 곳에서 크게 고치지 않는다. 시작할 때 초안 PR로 자리를 표시하고, 겹치면 먼저 머지되는 쪽을 기다렸다가 합친다.
- AGENTS.md·CLAUDE.md는 여러 스레드가 자주 고친다. 줄을 새로 넣을 때는 다른 PR이 고치는 줄과 떨어진 곳에 넣는다. 두 파일은 내용을 똑같이 맞춘다.
- `apps/web/sw.js`의 `VERSION`은 거의 매번 충돌한다. 양쪽 중 큰 숫자 + 1.
- git stash는 모든 워크트리가 같이 쓴다. 맨 `git stash`·`git stash pop` 대신 임시 커밋을 쓴다.
- 이미 push한 브랜치는 rebase하지 않고 merge로 합친다. `jaegon`에는 직접 push하지 않는다.
- 하위 에이전트·병렬 세션은 서로 다른 파일을 맡길 때만 쓴다. 결과는 직접 확인한 뒤 완료라고 말한다.

## 9. 병렬·서브에이전트·다중 에이전트로 빠르게

### 언제 나누나
| 일 | 나누는 법 |
|---|---|
| 조사·검색·문서 읽기, 질문이 여럿 | 질문마다 서브에이전트 하나, 한 번에 같이 띄운다 (읽기만 해서 안전) |
| 코드 탐색이 넓을 때 | 탐색 전용 서브에이전트에 "graphify부터" 넣어 맡기고 결론만 받는다 |
| 서로 다른 파일을 고치는 조각 여럿 | Orca 워커로 조각마다 새 워크트리를 두고 동시에 (아래 'Orca로 나누기'). 끝나면 하나씩 머지 |
| 리뷰 | 내 결론을 주지 말고 코드만 줘서 독립 리뷰 (ECC `code-reviewer`, `python-reviewer`, `security-reviewer`) |
| 같은 파일, 앞 결과가 필요한 일, 원인 모르는 디버깅 | 나누지 않고 순서대로 |
| 몇 분이면 끝나는 일 | 직접 한다 (서브에이전트는 토큰이 더 든다) |

### Orca로 나누기 (2026-12-08부터 기본)
코드를 고치는 갈래가 둘 이상이면 Orca 워커로 나눈다. 설치는 [ai-setup.md](ai-setup.md) 4-1.
1. 갈래마다 지시문 파일을 하나씩 쓴다 (아래 '맡기는 지시문' 다섯 가지 + 브랜치 이름, 포트, 겹치는 파일).
2. 나눠 맡기는 쪽은 Orca 터미널 안에서 돌아야 결과 알림을 받는다. Orca 밖이면 `orca terminal create --worktree path:<저장소> --title coordinator --keep-open --json`으로 터미널을 하나 만들고 모든 `orchestration` 명령에 `--from <그 터미널 handle>`을 붙인다.
3. `orca orchestration run-create --environment local --objective "<목표>"` 후 갈래마다
   `orca orchestration worker-start --environment local --spec-file <파일> --worktree new-top-level --repo id:<저장소 id> --name <이름> --base-branch origin/jaegon --agent claude --json`
   (동시에 여럿은 `orca skills get orchestration --reference references/parallel-start.md`의 PowerShell 방법).
4. 끝난 갈래의 보고는 `orca orchestration check --wait --run <run id> --types "worker_done,escalation,question"`로 받는다. 워커는 PR까지만 열고, 머지는 나눠 맡긴 쪽이 하나씩 한다.
5. 새 워크트리에는 `.env`·`.env.ai`·`storage/`·graphify 그래프가 없다. 지시문에 복사·`uv sync`·graphify 만들기와 갈래마다 다른 `API_PORT`를 적는다.

### 맡기는 지시문
1. 범위 하나: 파일·질문을 정확히 (예: "tests/unit/test_fit.py 실패 3개").
2. 필요한 맥락 전부: 서브에이전트는 내 대화를 못 본다. 경로, 오류 메시지, 이미 확인한 것.
3. 하지 말 것: "다른 파일은 고치지 마", "커밋하지 마".
4. 돌려받을 것: "원인과 바꾼 파일 목록", "출처 URL과 함께, 확인 못 한 건 확인 못 함으로".
5. 규칙 같이 넣기: 스킬을 불러 쓰고 이름을 보고할 것, graphify부터, 키 값 쓰지 말 것.

### 정확도 지키기
- 서브에이전트 보고는 "보고"일 뿐이다. 바뀐 파일(diff)과 테스트로 직접 확인한다.
- 동시에 한 조각을 합친 뒤에는 `uv run pytest --all` 한 번, 마지막에 ECC `verification-loop`.
- 쓰기 작업을 하는 서브에이전트는 자기 워크트리에서만 일하게 한다. 같은 폴더에서 둘이 쓰면 서로 덮는다.

### 도구별 방법 (2026-12-07 확인, 확인 못 함은 그대로 표시)
| 도구 | 서브에이전트·병렬 | 작업별 워크트리 | 출처 |
|---|---|---|---|
| Claude Code | `Agent` 도구. 한 메시지에 여러 개 = 동시 실행, `run_in_background`로 뒤에서. 종류: `Explore`(넓은 검색), `general-purpose`, `Plan`, ECC 리뷰어 등. 여러 단계 자동 진행은 `Workflow`(지예가 "워크플로로 해"라고 할 때만, 비용 큼) | `isolation: "worktree"`, 또는 `git worktree add .worktrees/<이름>` | 이 PC Claude Code |
| Codex | 서브에이전트 기본 켜짐. "에이전트 두 개 띄워서 나눠 해"처럼 말로 부름, `/subagents`로 확인. 끄기 `[agents] enabled = false`. 맞춤 에이전트는 `.codex/agents/*.toml`. 병렬 작업은 `codex exec`를 터미널마다, 클라우드는 `codex cloud exec` | `codex --worktree`, `codex exec --worktree "..."`(로컬만). 앱은 새 대화에서 "Worktree" | https://learn.chatgpt.com/docs/agent-configuration/subagents , https://learn.chatgpt.com/docs/environments/git-worktrees |
| Cursor | 서브에이전트(2.4부터, 기본으로 켜짐, 동시 실행). Agents Window에서 여러 에이전트, 클라우드 에이전트 | `/worktree`(한 번 따로), `/best-of-n`(여러 모델 비교). 정리할 때 git 상태를 안 보고 지우니 먼저 커밋·push | https://cursor.com/changelog/2-4 , 워크트리 문서(현재 docs.grok.com으로 넘어가서 일부 확인 못 함) |
| Gemini CLI | 서브에이전트 기본 켜짐, `@이름`으로 부르거나 자동. 맞춤은 `.gemini/agents/*.md`. 여러 개 동시 가능(블로그) | 실험 기능: `settings.json`에 `"experimental": {"worktrees": true}` 후 `gemini --worktree 이름`. 끝나면 직접 지운다 | https://geminicli.com/docs/core/subagents/ , https://geminicli.com/docs/cli/git-worktrees/ |
| Antigravity | 기본 서브에이전트 `research`·`browser`·`self`, 여러 개 동시. CLI `/agents`로 보기, `/swarm`·`/teamwork`로 여러 에이전트. 맞춤은 `.agents/agents/*.md` | 서브에이전트마다 `workspace: branch`면 별도 워크트리 | https://antigravity.google/docs/subagents , https://antigravity.google/docs/overview |

어느 도구든 서브에이전트는 부모의 권한·샌드박스를 그대로 물려받는다. "읽기만 해"는 지시일 뿐 막아 주지 않으니, 쓰면 안 되는 일은 워크트리를 나누거나 지시에 분명히 적는다.
