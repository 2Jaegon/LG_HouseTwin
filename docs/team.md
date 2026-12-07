# 네 명이 같이 작업하기

네 명이 각자 PC에서 다른 부분을 개발한다. 실시간으로 맞춰지지 않고, GitHub에 push·pull로 주고받는다.
저장소는 **2Jaegon/LG_HouseTwin** 하나다. 모두의 작업은 `jaegon` 브랜치로 모인다.

## 1. 브랜치

| 브랜치 | GitHub 계정 | 쓰임 | 2026-12-07 상태 |
|---|---|---|---|
| `jaegon` | 2Jaegon | **기준·배포 브랜치.** 모두의 PR이 여기로 온다. 머지하면 웹이 바로 배포된다 | 최신 |
| `taeboshim` | taeboshim | 태보 작업 브랜치 | 문서만 있고 앱 코드가 없다. `jaegon`보다 592커밋 뒤 |
| `yumin` | a01020886714-source | 유민 작업 브랜치 | 예전 앱 코드 + 설치 가능성 평가 커밋 3개. `jaegon`보다 362커밋 뒤 |
| `jiyeonson-app` | sjijiy00 | 지연 앱 작업 브랜치 | PR #6이 열려 있다. `jaegon`보다 98커밋 뒤 |
| `jiyeonson` | sjijiy00 | 지연 3D 모델 자료 (파일 5,151개). 앱 코드가 없다 | `jaegon`에 합치지 않는다. 앱에 쓸 모델만 골라 `jiyeonson-app`으로 옮긴다 |
| `main` | — | 팀 문서용. 앱 코드가 없다 | 앱 작업에서는 건드리지 않는다 |

- `jaegon`에서 직접 작업하지 않는다. `jaegon` 담당(2Jaegon)도 `claude/<기능>`처럼 짧은 브랜치를 만들어 PR로 합친다.
- 내 브랜치는 하나를 계속 쓴다. 기능이 끝나 머지해도 지우지 않고, 다음 기능도 같은 브랜치에서 한다.
- 다른 사람 브랜치에는 push하지 않는다.

## 2. 꼭 지킬 것

- `jaegon`에 직접 push하지 않는다. force push도 하지 않는다. 항상 내 브랜치 → PR(`--base jaegon`) → 머지.
  준비 스크립트(3장)를 돌리면 git이 직접 push를 막아 준다.
- 머지는 일반 머지(`gh pr merge --merge`)만 쓴다. squash로 머지하거나 브랜치를 지우면 내 브랜치와 `jaegon`이 어긋나 다음 PR부터 계속 충돌이 난다.
- 머지 전에 내 브랜치에 최신 `jaegon`을 합치고 `uv run pytest --all`이 통과해야 한다.
- 이미 push한 브랜치는 rebase하지 않고 merge로 합친다.
- PR은 기능 하나씩, 작게. 오래 들고 있을수록 충돌이 커진다.
- 웹 JS·CSS를 바꾸면 `apps/web/sw.js`의 `VERSION` 숫자를 올린다. 안 올리면 화면에 옛 파일이 남는다.
- `.env`, `.env.ai`, API 키는 커밋하지 않는다. 메신저에도 올리지 않고 직접 옮겨 적는다.
- 머지하면 웹도 API 서버도 자동으로 배포된다(6장). 그래서 테스트를 통과한 것만 머지하고, 시연 중에는 머지하지 않는다.

## 3. PC마다 처음 한 번

Git, GitHub CLI, uv가 없으면 먼저 깐다 (Windows PowerShell):

```powershell
winget install --id Git.Git
winget install --id GitHub.cli
winget install --id astral-sh.uv
gh auth login                      # 내 GitHub 계정으로
```

저장소를 받는다. 기본 브랜치가 `jaegon`이라 그냥 받아도 앱 코드가 온다 (2026-12-07에 `main`에서 바꿨다. `-b jaegon`은 붙여도 같다).

```bash
git clone -b jaegon https://github.com/2Jaegon/LG_HouseTwin.git
cd LG_HouseTwin
bash scripts/setup-pc.sh <내 브랜치>      # taeboshim · yumin · jiyeonson-app · claude/<기능>
```

Windows는 Git Bash에서 돌린다. PowerShell의 `bash`는 WSL로 잡힐 수 있다.
이미 받아 둔 폴더가 있으면 `git fetch origin` 뒤 같은 스크립트만 돌리면 된다.

`setup-pc.sh`가 하는 일:
1. `jaegon` 직접 push를 막는 훅을 켠다 (`git config core.hooksPath .githooks`). pull은 rebase 말고 merge로 둔다.
2. 내 브랜치로 옮긴다. 저장소에 없는 이름이면 최신 `jaegon`에서 새로 만든다.
3. `.env`가 없으면 `.env.example`을 복사한다.
4. `uv sync --extra dev`로 설치한다.

그다음 손으로 할 것:
- git에 없는 파일을 옮긴다 (아래 표).
- 내 브랜치가 `jaegon`보다 뒤면(스크립트가 몇 커밋 뒤인지 알려 준다) `git merge origin/jaegon`으로 최신을 합친다.
  `taeboshim`·`yumin`은 처음에 크게 뒤라 충돌이 날 수 있다. 8장을 본다.
- `uv run pytest`로 확인하고 `uv run lgb-api`(또는 `start.bat`)로 켠다. 주소는 `.env`의 `API_PORT`(기본 8000).

### git에 없어서 직접 옮겨야 하는 것

| 무엇 | 꼭 필요한가 | 어떻게 |
|---|---|---|
| `.env.ai` (`GEMINI_API_KEY`, `OPENAI_API_KEY`) | 하우니·도면 읽기 AI를 쓰려면 필요. 없으면 규칙 기반으로만 돈다 | 가진 사람에게 직접 받아 프로젝트 폴더에 둔다 (USB·직접 입력. 메신저·메일·커밋 금지) |
| `.env` | 없어도 된다. 스크립트가 `.env.example`로 만들어 준다 | 남의 `.env`를 통째로 복사하지 않는다. `BLENDER_BIN`·`API_PORT`처럼 PC마다 다른 값이 들어 있다. 필요한 줄만 맞춘다 (AI를 Gemini로 쓰려면 `STYLE_AI_PROVIDER=gemini`) |
| 우리 집 시험 파일 (`집도면.jpg`, `RoomPlan.usdz`) | 지예 집으로 도면·스캔을 확인할 때만 | 개인 집 자료라 저장소에 없다. 필요한 사람에게 직접 전달한다. 평소에는 첫 화면의 샘플 집으로 충분하다 |
| `storage/` (PC에 저장된 집들) | 필요 없다 | PC마다 따로 생긴다. 같은 집이 필요하면 같은 파일을 다시 올린다 |
| 서버 접속 키 (`~/.ssh/lightsail_housetwin`) | 평소에는 필요 없다 (배포는 머지하면 자동). 서버에 직접 들어가 기록을 보거나 브랜치를 시험할 사람만 | 개인 키는 복사하지 않는다. 그 PC에서 새 키를 만들어 공개 키만 서버에 등록한다 ([deploy.md](deploy.md)) |
| Blender | 실사 렌더를 돌릴 때만. 없으면 Python 폴백으로 그린다 | PC에 따로 깔고 `.env`의 `BLENDER_BIN`에 경로를 적는다 |

다시 만들면 되는 것이라 옮기지 않는 것: `.venv/`(설치), `graphify-out/`(코드 지도), `.cache/`(모델 만들 때 받는 자료), `.claude/` 같은 도구별 PC 설정.
제품 3D 모델·카탈로그·샘플 스캔·three.js는 저장소에 들어 있어서 받으면 바로 있다.

AI 도구는 폴더를 열면 규칙을 알아서 읽는다. Claude Code는 `CLAUDE.md`, Codex·Cursor·Copilot·Gemini는 `AGENTS.md`(같은 내용)를 읽고, MCP 서버 `lg-builtin`도 자동 등록된다. 도구·스킬 설치는 [ai-setup.md](ai-setup.md).

## 4. 기능 하나 작업하는 순서

시작:

```bash
git switch <내 브랜치>
git fetch origin
git merge origin/jaegon               # 최신을 먼저 받는다
uv sync --extra dev                   # 의존성이 바뀌었을 수 있다
gh pr list --base jaegon              # 다른 사람이 하는 기능·파일과 겹치지 않는지 본다
git push
gh pr create --draft --base jaegon --title "feat: <할 기능 한글 요약>" --body "작업 중"
```

시작하자마자 초안(draft) PR을 올려 "지금 이거 하는 중"을 알린다. 다른 사람도 열린 PR을 보고 같은 파일을 피한다.

작업하면서 (몇 시간에 한 번은 최신을 합친다):

```bash
git add <바꾼 파일>
git commit -m "feat: <한글 요약>"
git push
git fetch origin && git merge origin/jaegon
```

끝낼 때:

```bash
git fetch origin
git merge origin/jaegon               # 충돌 나면 8장
uv run pytest --all
node --test tests/web/*.test.mjs      # 웹을 바꿨으면
git push
gh pr ready                           # 초안 → 준비 완료
gh pr merge --merge                   # 일반 머지. --squash, --delete-branch 쓰지 않는다
```

머지되면 다음 기능은 다시 "시작"부터, 같은 브랜치로 새 PR을 연다.

## 5. 다른 사람이 머지한 것을 내 PC에 적용하기

```bash
git fetch origin
git merge origin/jaegon
uv sync --extra dev                   # 서버가 켜져 있으면 끄고 돌린다
uv run lgb-api                        # 서버를 다시 켠다 (또는 start.bat)
```

브라우저는 새로 고친다. 웹 파일이 옛것으로 보이면 Ctrl+Shift+R.
무엇이 바뀌었는지는 [STATUS.md](STATUS.md)와 `gh pr list --base jaegon --state merged`로 본다.

## 6. 서버에 반영하기

**PR을 `jaegon`에 머지하면 끝이다.** PR을 올리기만 해서는 아무것도 바뀌지 않고, 머지되는 순간 둘 다 자동으로 나간다.

| | 주소 | 누가 올리나 | 언제 |
|---|---|---|---|
| 웹 | https://lg-housetwin.pages.dev | Cloudflare Pages | `jaegon`에 머지될 때마다 (1~2분) |
| API 서버 | https://api-housetwin.54-116-67-76.sslip.io | GitHub Actions `API 서버 배포` | 서버 코드가 바뀐 머지일 때만 (1~2분) |

- 서버 코드 = `services/`, `data/`, `deploy/`, `pyproject.toml`, `uv.lock`. 웹(`apps/web`)이나 문서만 바꾼 머지에서는 API 배포가 돌지 않는다.
- API 배포가 돌면 서버가 몇 초 재시작된다. **시연 중에는 머지하지 않는다.**
- 배포해도 전에 만든 집은 그대로다. 집 만드는 코드를 고쳤으면 도면·스캔을 다시 올려야 새 모양으로 나온다.

확인:

```bash
gh run list --workflow deploy-api.yml --limit 3      # API 배포가 돌았는지, 성공했는지
gh run view <번호> --log-failed                       # 실패했으면 까닭
gh workflow run deploy-api.yml                        # 다시 돌리기 (jaegon 최신을 서버에 올린다)
```

- 웹: https://lg-housetwin.pages.dev/sw.js 둘째 줄의 `VERSION`이 내가 올린 숫자인지.
- API: https://api-housetwin.54-116-67-76.sslip.io/api/health 가 `{"ok":true,...}`.
- API 배포가 실패하면 서버는 전 코드로 계속 돈다(받기·설치·재시작·상태 확인 가운데 하나라도 실패하면 빨갛게 뜬다). 고쳐서 다시 머지하거나 위 명령으로 다시 돌린다.

자동 배포가 서버에 들어갈 때 쓰는 키는 저장소 비밀값(`DEPLOY_SSH_KEY` 등)에 있고, 서버에서 갱신 스크립트만 돌릴 수 있게 묶여 있다. 사람은 이 키를 몰라도 된다.

**머지 전에 내 브랜치를 서버에서 시험하고 싶을 때** (서버 접속 키가 있는 PC에서만. 지금은 개발 PC 한 대, 키 등록은 [deploy.md](deploy.md)):

```bash
ssh housetwin 'BRANCH=<내 브랜치> bash ~/apps/lg-ax-builtin/deploy/update-server.sh'
```

운영 서버가 통째로 그 브랜치로 바뀐다. 다른 사람이 쓰는 중일 수 있으니 미리 알리고, 끝나면 `BRANCH` 없이 다시 돌려 `jaegon`으로 되돌린다. 웹은 `jaegon`만 배포되므로, 화면까지 보려면 내 PC에서 `uv run lgb-api`로 보는 편이 낫다.

### 먼저 머지한 사람의 작업이 사라지지 않나

사라지지 않는다. 머지는 덮어쓰기가 아니라 바뀐 부분만 더하는 일이다.

- 1번 기능이 A 파일을, 2번 기능이 B 파일을 고쳤으면 둘 다 머지한 뒤 `jaegon`에는 두 변경이 다 있다. 2번 브랜치에 1번 작업이 없었어도 git은 2번이 바꾼 부분만 가져온다.
- 둘이 같은 파일의 같은 줄을 고쳤을 때만 git이 "충돌"이라며 머지를 막는다. 아무거나 고르지 않는다. 사람이 두 내용을 보고 합쳐야 머지된다(8장).
- 그래서 머지 전에 내 브랜치에 최신 `jaegon`을 합치고 테스트를 돌린다. 이때 남의 작업이 내 PC로 들어오고, 내 작업과 같이 도는지 확인하고 올리게 된다.
- 작업이 실제로 사라지는 건 세 경우뿐이다: `jaegon`에 force push(금지, 훅이 막는다), 충돌을 풀면서 남의 코드를 지움, 옛 파일을 통째로 복사해 덮음.

## 7. 충돌 줄이기

- 맡은 부분을 폴더로 나눈다. 같은 파일을 두 사람이 동시에 크게 고치지 않는다.
- 시작 전에 `gh pr list --base jaegon`으로 다른 사람이 뭘 하는지 본다.
- 파일이 커서 여럿이 건드리게 되는 곳은 PR을 특히 작게 하고 빨리 머지한다: `services/core/core/service.py`, `services/api/api/main.py`, `apps/web/js/remodel.js`.
- `AGENTS.md`·`CLAUDE.md`·`docs/STATUS.md`에 줄을 더할 때는 다른 PR이 고치는 줄과 떨어진 곳에 넣는다. `AGENTS.md`와 `CLAUDE.md`는 내용을 똑같이 맞춘다.

## 8. 충돌 날 때

- `apps/web/sw.js`의 `VERSION` 줄: 거의 매번 겹친다. 양쪽 중 큰 숫자 + 1로 하고, 뒤 설명은 양쪽 내용을 짧게 합친다.
- 문서에 줄을 각자 추가해서 겹친 경우: 둘 다 남긴다.
- 코드가 겹친 경우: 양쪽 내용을 보고 합친다. 다른 사람 코드의 의도가 애매하면 지우지 말고 그 사람에게 묻는다.
- 합친 뒤 `uv run pytest --all`을 다시 돌리고 나서 push.
- `taeboshim`·`yumin`에 처음 `jaegon`을 합칠 때 충돌이 많으면: 내 커밋이 고친 파일만 내 것을 살리고 나머지는 `jaegon` 것을 받는다.
  감당이 안 되면 `jaegon`에서 새 브랜치를 만들고(`git switch -c <이름>-new origin/jaegon`) 내 커밋만 옮긴다(`git cherry-pick <커밋>`).

## 지난 일

- 2026-12-06: 저장소를 jiye-1111/lg-ax-builtin에서 2Jaegon/LG_HouseTwin으로 옮겼다. 예전 저장소는 쓰지 않는다. 같은 날 기준·배포 브랜치를 `jiye`에서 `jaegon`으로 옮겼다.
- 2026-12-07: 두 PC 기준이던 이 문서(예전 이름 `two-pc.md`)를 네 명 기준으로 다시 썼다.
