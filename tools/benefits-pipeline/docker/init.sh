#!/bin/sh
# n8n-init: 자격증명·워크플로우 import 후 활성화. docker compose up 할 때마다 실행되며 같은 id 로 덮어쓴다.
set -e

CREDS=/tmp/lgb-credentials.json
node /lgb/docker/make-credentials.cjs > "$CREDS"
n8n import:credentials --input="$CREDS"
rm -f "$CREDS"

# 자리표시자 채우기 + 고정 id → /tmp/lgb-workflows, 활성화할 id 목록을 받는다
IDS=$(node /lgb/docker/prepare-workflows.cjs /lgb/n8n/workflows /tmp/lgb-workflows)
n8n import:workflow --separate --input=/tmp/lgb-workflows

for id in $IDS; do
  n8n publish:workflow --id="$id" >/dev/null
  echo "activated $id"
done
echo "n8n-init done"
