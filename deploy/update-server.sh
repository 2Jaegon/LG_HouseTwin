#!/usr/bin/env bash
# 코드를 고친 뒤 서버에 반영: 팀 저장소 jiye 받기 → 패키지 맞추기 → 재시작 → 상태 확인
set -euo pipefail
APP_DIR="${APP_DIR:-$HOME/apps/lg-ax-builtin}"
BRANCH="${BRANCH:-jiye}"
export PATH="$HOME/.local/bin:$PATH"
cd "$APP_DIR"
git fetch origin "$BRANCH"
if [ "$(git rev-parse --abbrev-ref HEAD)" = "$BRANCH" ]; then
  git merge --ff-only "origin/$BRANCH"
else
  # 다른 브랜치(옛 저장소 main 등)에 있던 서버는 여기서 한 번 갈아탄다
  git checkout -B "$BRANCH" "origin/$BRANCH"
fi
uv sync --frozen
sudo systemctl restart lgb-api
sleep 3
sudo systemctl is-active lgb-api
curl -fsS http://127.0.0.1:8000/api/health && echo
git log --oneline -1
