# 두 PC로 나눠 작업하기 (Claude Code PC + Codex PC)

개발 속도를 올리려고 PC 두 대에서 같이 작업한다. 실시간으로 맞춰지는 건 아니고, GitHub에 push/pull로 주고받는다.
2026-12-06부터 두 PC 모두 팀 저장소 **2Jaegon/LG_HouseTwin** 하나만 쓴다. 예전 jiye-1111/lg-ax-builtin은 보관만 하고 더 쓰지 않는다.
같은 날 앱 코드 기준·배포 브랜치를 `jiye`에서 `jaegon`으로 옮겼다 (`jiye`를 `jaegon`에 합침). `jiye`에는 더 이상 작업하지 않는다.

| | 개발 PC | Codex PC |
|---|---|---|
| 도구 | Claude Code (DESKTOP-1TISKR6, `C:\Users\ljgon\OneDrive\문서\LG_HouseTwin`) | Codex |
| GitHub 계정 | 2Jaegon (push·PR·머지·커밋 작성자 모두. jiye-1111 로그인은 쓰지 않는다) | sjijiy00 (손지연) |
| 하는 일 | 새 기능 개발 | 새 기능 개발 + 최신 코드 테스트·버그 수정 |
| 브랜치 | `claude/<기능>` (Claude 스레드는 `claude/project-thread-…`) | `jiyeonson-app` 하나만 계속 쓴다 |
| PR 보낼 곳 | 팀 저장소 `jaegon` | 팀 저장소 `jaegon` |
| 머지 | 테스트 통과하면 직접 머지 | 테스트 통과하면 직접 머지 |

팀 저장소의 앱 코드 기준 브랜치는 `jaegon`이다. 팀 `main`은 팀원 문서용이라 앱 코드가 없고, 역사도 따로다.
`jaegon`에 머지하면 웹(lg-housetwin.pages.dev)이 Cloudflare Pages로 바로 자동 배포된다. 그래서 `jaegon`은 항상 돌아가는 상태여야 한다.

## 꼭 지킬 것

- 팀 저장소 `main`은 건드리지 않는다. 앱 PR은 항상 `--base jaegon`.
- `jiyeonson`(지연 모델 작업), `taeboshim`, `yumin` 등 다른 사람 브랜치에는 push하지 않는다.
- `jaegon`에 직접 push하지 않는다. force push도 하지 않는다. 항상 브랜치 → PR → 머지.
- 머지 전에 내 브랜치에 최신 `jaegon`을 합치고 `uv run pytest`가 통과해야 한다.
- `jiyeonson-app`은 지우지 않는다. 머지는 꼭 일반 머지(merge commit)로 한다. squash로 머지하면 `jiyeonson-app`과 `jaegon`이 어긋나서 다음 PR부터 충돌이 계속 난다.
- PR은 기능 하나씩. 하나 머지하고 다음 기능을 시작한다. 오래 들고 있지 않는다.
- 웹 JS·CSS를 바꾸면 `apps/web/sw.js`의 `VERSION` 숫자를 올린다 (안 올리면 화면에 옛 파일이 남는다).
- `.env`, `.env.ai`, API 키는 커밋하지 않는다. 각 PC에 따로 둔다.
- Lightsail 서버 배포는 따로 한다. 머지했다고 API 서버가 바뀌지는 않는다 ([deploy.md](deploy.md)).

## Codex PC 처음 준비 (한 번만)

sjijiy00은 팀 저장소 멤버라 따로 초대할 필요가 없다. Codex는 이미 깔려 있으니 나머지만 하면 된다. PowerShell에서:

```powershell
winget install --id Git.Git
winget install --id GitHub.cli
winget install --id astral-sh.uv
gh auth login                      # sjijiy00 계정으로 로그인 (push·PR·머지에 씀)
git clone https://github.com/2Jaegon/LG_HouseTwin C:\LG_HouseTwin
cd C:\LG_HouseTwin
git switch jiyeonson-app           # 팀 main에는 앱 코드가 없다. 꼭 이 브랜치로
uv sync --extra dev
copy .env.example .env
uv run pytest
```

예전에 `app` 원격(jiye-1111/lg-ax-builtin)을 붙여 둔 PC라면 `git remote remove app`으로 떼어 낸다. 이제 최신 코드는 `origin/jaegon`에서 받는다.

- `.env`의 키 값(OpenAI 키 등)은 개발 PC의 `.env`에서 직접 옮겨 적는다. git이나 메신저로 보내지 않는다.
- 포트는 개발 PC처럼 `API_PORT=8010`으로 맞추면 헷갈리지 않는다.
- Codex에서 `C:\LG_HouseTwin` 폴더를 `jiyeonson-app` 브랜치인 채로 열면 `AGENTS.md`를 읽고, MCP 서버 `lg-builtin`은 `.codex/config.toml`로 자동 등록된다.
- 집 데이터(`storage/`)는 PC마다 따로다. 개발 PC에서 저장한 집은 Codex PC 로컬 서버에 없다. 같은 집으로 테스트하려면 샘플 집이나 같은 도면·스캔 파일을 다시 올린다.

## Codex PC 작업 순서 (기능 하나마다)

시작:

```bash
git switch jiyeonson-app
git fetch origin
git merge origin/jaegon               # 먼저 jaegon 최신을 받는다
uv sync --extra dev                 # 의존성 바뀌었을 수 있어서
uv run pytest
gh pr list --base jaegon              # 다른 PC가 하는 기능·파일과 겹치지 않는지 본다
git push
gh pr create --draft --base jaegon --head jiyeonson-app --title "feat: <할 기능 한글 요약>" --body "작업 중"
```

시작하자마자 초안(draft) PR을 올려서 "지금 이거 하는 중"을 표시한다. 개발 PC도 열린 PR을 보고 같은 기능·같은 파일을 피한다.

작업하면서:

```bash
git add <바꾼 파일>
git commit -m "feat: <한글 요약>"
git push
```

끝낼 때:

```bash
git fetch origin
git merge origin/jaegon               # 충돌 나면 아래 '충돌 날 때'
uv run pytest
git push
gh pr ready                         # 초안 → 준비 완료
gh pr merge --merge                 # 일반 머지. --squash, --delete-branch 쓰지 않는다
```

머지되면 다음 기능은 다시 "시작"부터. 같은 `jiyeonson-app` 브랜치로 새 PR을 연다.

## 개발 PC 작업 순서

`origin/jaegon`에서 `claude/<기능>` 브랜치를 만들고, 시작하면 초안 PR(`--base jaegon`), 끝나면 최신 `jaegon` 합치고 pytest 통과 후 머지. `jiyeonson-app` 브랜치에는 push하지 않는다.

이 PC의 원격은 `origin` = 팀 저장소, `old` = 예전 jiye-1111/lg-ax-builtin(읽기용)이다.

## Codex PC에서 최신 코드 테스트하기

1. 위 "시작"처럼 `jiyeonson-app`에 최신 `jaegon`을 합친다.
2. `uv run pytest`
3. `start.bat`으로 서버를 켜고 브라우저에서 새로 머지된 기능을 직접 눌러 본다.
4. 버그를 찾으면 초안 PR(`fix: <내용>`)을 열고 고친다. 순서는 위와 같다.
5. 개발 PC 쪽 열린 PR이 같은 파일을 고치는 중이면 그 PR이 머지된 뒤에 고친다.

## 충돌 줄이기

- 시작 전에 `gh pr list --base jaegon`으로 다른 PC가 뭘 하는지 본다. 같은 파일을 동시에 크게 고치지 않는다.
- 작업 중에도 몇 시간에 한 번은 `git fetch origin` → `git merge origin/jaegon`으로 최신을 받아 둔다. 늦게 합칠수록 충돌이 커진다.
- 이미 push한 브랜치는 rebase하지 않고 merge로 합친다.
- 다른 PC 브랜치에는 push하지 않는다.

## 충돌 날 때

- `apps/web/sw.js`의 `VERSION` 줄: 거의 매번 겹친다. 양쪽 중 큰 숫자 + 1로 하고, 뒤 설명은 양쪽 내용을 짧게 합친다.
- 문서에 줄을 각자 추가해서 겹친 경우: 둘 다 남긴다.
- 코드가 겹친 경우: 양쪽 내용을 보고 어떻게 합칠지 지예가 정한 뒤 반영한다. 다른 PC가 쓴 코드의 의도가 애매하면 지우지 않는다.
- 합친 뒤 `uv run pytest`를 다시 돌리고 나서 push.
