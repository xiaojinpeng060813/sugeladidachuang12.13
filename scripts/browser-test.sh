#!/usr/bin/env bash
set -eu
cd "$(dirname "$0")/.."
tmp=$(mktemp -d)
export PRIVATE_DIR="$tmp/files" EMBED_ENABLED=no
export DATABASE_URL="sqlite:///$tmp/test.sqlite" AI_MODE=mock APP_ENV=development AI_KEY=''
export TEST_PASSWORD="Demo$(.venv/bin/python -c 'import secrets;print(secrets.token_hex(16))')9"
bash scripts/api.sh db upgrade
printf '%s\n%s\n' "$TEST_PASSWORD" "$TEST_PASSWORD" | bash scripts/api.sh init-admin demo_admin
bash scripts/api.sh run --port 5117 >"$tmp/api.log" 2>&1 &
api=$!
API_PROXY=http://127.0.0.1:5117 frontend/node_modules/.bin/vite frontend --config frontend/vite.config.ts --port 3117 >"$tmp/ui.log" 2>&1 &
ui=$!
trap 'kill "$api" "$ui" 2>/dev/null || true' EXIT
wait_for_service() {
  for attempt in {1..60}; do
    kill -0 "$api" "$ui" || return 1
    if curl --max-time 2 -fs "$1" >/dev/null; then return 0; fi
    sleep 0.5
  done
  echo "Service unavailable: $1 (logs: $tmp)" >&2
  return 1
}
wait_for_service http://127.0.0.1:5117/api/health
wait_for_service http://127.0.0.1:3117/api/health
TEST_URL=http://127.0.0.1:3117 npm --prefix frontend test -- "$@"
