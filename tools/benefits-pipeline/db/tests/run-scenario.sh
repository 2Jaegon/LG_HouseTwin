#!/usr/bin/env bash
# DB 시나리오 테스트: 빈 임시 DB(lgb_scn)에 db/0*.sql 을 번호 순서대로 적용하고 db/tests/scenario.sql 의 assert 를 돌린다.
# 실행 중인 lgb-postgres 컨테이너를 쓰고, 끝나면 임시 DB 를 지운다 (운영 DB lgb 는 건드리지 않음).
#   bash db/tests/run-scenario.sh      → "PASSED lines: N" (마이그레이션마다 한 줄, 11/30 기준 22줄), ERROR 가 있으면 함께 출력
set -u
cd "$(dirname "$0")/../.."
out="$(mktemp)"; err="$(mktemp)"
docker exec -i lgb-postgres psql -U lgb -d lgb -q -c "drop database if exists lgb_scn" -c "create database lgb_scn" >/dev/null 2>&1
for f in db/0*.sql; do
  docker exec -i lgb-postgres psql -U lgb -d lgb_scn -q -v ON_ERROR_STOP=1 < "$f" >/dev/null 2>"$err" || { echo "FAIL $f"; cat "$err"; }
done
docker exec -i lgb-postgres psql -U lgb -d lgb_scn -q < db/tests/scenario.sql > "$out" 2>&1
echo "PASSED lines: $(grep -c PASSED "$out")"
grep -E "ERROR" "$out" | head -3
docker exec -i lgb-postgres psql -U lgb -d lgb -q -c "drop database lgb_scn"
rm -f "$out" "$err"
