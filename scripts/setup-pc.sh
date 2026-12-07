#!/usr/bin/env bash
# PC마다 한 번 돌린다: 내 브랜치로 옮기고, jaegon 직접 push를 막는 훅을 켜고, 설치한다 (docs/team.md).
#   bash scripts/setup-pc.sh <내 브랜치>      예: taeboshim · yumin · jiyeonson-app · claude/<기능>
# 윈도우는 Git Bash에서 돌린다 (PowerShell의 bash는 WSL로 잡힐 수 있다).
set -euo pipefail

BASE=jaegon
MINE="${1:-}"
usage() {
  echo "쓰는 법: bash scripts/setup-pc.sh <내 브랜치>   (taeboshim · yumin · jiyeonson-app · claude/<기능>)" >&2
  exit 1
}
[ -n "$MINE" ] || usage
if [ "$MINE" = "$BASE" ] || [ "$MINE" = "main" ]; then
  echo "$MINE 에서는 바로 작업하지 않아요. 내 브랜치 이름을 주세요." >&2
  usage
fi

cd "$(dirname "$0")/.."

# 1. 규칙을 git에 걸어 둔다: jaegon 직접 push 막기, pull은 rebase 말고 merge
git config core.hooksPath .githooks
git config pull.rebase false

# 2. 내 브랜치로 옮긴다. 없으면 최신 jaegon에서 새로 만든다
git fetch origin
if git show-ref --verify --quiet "refs/heads/$MINE"; then
  git switch "$MINE"
elif git show-ref --verify --quiet "refs/remotes/origin/$MINE"; then
  git switch -c "$MINE" --track "origin/$MINE"
else
  git switch -c "$MINE" "origin/$BASE"
fi

# 3. 비밀값 파일 자리. 키 값은 팀원에게 직접 받아 적는다
[ -f .env ] || cp .env.example .env

# 4. 설치
if command -v uv >/dev/null 2>&1; then
  uv sync --extra dev
else
  echo "uv가 없어요. https://docs.astral.sh/uv/ 에서 설치한 뒤 'uv sync --extra dev'를 돌려 주세요." >&2
fi

BEHIND=$(git rev-list --count "HEAD..origin/$BASE")
echo
echo "준비 끝: 브랜치 $MINE, jaegon 직접 push 막는 훅 켬."
if [ "$BEHIND" -gt 0 ]; then
  echo "내 브랜치가 $BASE 보다 $BEHIND 커밋 뒤예요. 작업 전에 최신을 합쳐 주세요: git merge origin/$BASE"
fi
echo "다음: .env·.env.ai 값 채우기 → uv run pytest → uv run lgb-api  (자세히는 docs/team.md)"
