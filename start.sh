#!/usr/bin/env bash
# Sets up whatever is missing, then runs the backend and the frontend together.
#
#   ./start.sh           set up if needed, then run (Ctrl-C stops both)
#   ./start.sh --setup   set up only
#
# Safe to run again: it skips what's already done. The first run creates an analyst account and
# loads the sample data; later runs leave the database as it is.
# Needs Python 3.11+ and Node 20.19+ (macOS or Linux; on Windows follow the manual steps in README.md).

set -euo pipefail
cd "$(dirname "$0")"
ROOT="$PWD"

USERNAME="${ANALYST_USERNAME:-analyst}"
PASSWORD="${ANALYST_PASSWORD:-password}"
BACKEND_PORT="${BACKEND_PORT:-8000}"
FRONTEND_PORT="${FRONTEND_PORT:-5173}"
export BACKEND_PORT  # the Vite proxy forwards /api to it

say() { printf '\033[1m==> %s\033[0m\n' "$*"; }
fail() { printf '\033[31mError: %s\033[0m\n' "$*" >&2; exit 1; }

# --- Tools ---------------------------------------------------------------------------------
PYTHON=""
for candidate in python3.12 python3.13 python3.11 python3; do
  if command -v "$candidate" >/dev/null 2>&1 &&
     "$candidate" -c 'import sys; sys.exit(sys.version_info < (3, 11))' 2>/dev/null; then
    PYTHON="$candidate"; break
  fi
done
[ -n "$PYTHON" ] || fail "Python 3.11 or newer is needed (3.12 recommended): https://www.python.org/downloads/"
command -v npm >/dev/null 2>&1 || fail "Node.js 20.19 or newer is needed: https://nodejs.org/"
node -e 'const [a,b]=process.versions.node.split(".").map(Number); process.exit((a===20&&b>=19)||(a===22&&b>=12)||a>=23?0:1)' ||
  fail "Node.js 20.19+ or 22.12+ is needed (found $(node --version))"

# Reinstall dependencies only when their lists change: a checksum of the list is kept after installing.
changed() { [ "$(cksum < "$1")" != "$(cat "$2" 2>/dev/null)" ]; }  # file stamp
remember() { cksum < "$1" > "$2"; }                                  # file stamp

# --- Backend -------------------------------------------------------------------------------
cd "$ROOT/backend"
if [ ! -x .venv/bin/python ]; then
  say "Creating the Python environment ($($PYTHON --version))"
  "$PYTHON" -m venv .venv
fi
if changed requirements.txt .venv/.requirements.sum; then
  say "Installing backend packages"
  .venv/bin/python -m pip install --quiet --upgrade pip
  .venv/bin/python -m pip install --quiet -r requirements.txt
  remember requirements.txt .venv/.requirements.sum
fi
if [ ! -f .env ]; then
  say "Creating backend/.env from .env.example"
  cp "$ROOT/.env.example" .env
fi

say "Updating the database"
# Captured in a variable (not `< <(...)`), so a failure here stops the script.
COUNTS="$(.venv/bin/python - <<'EOF'
import sys
from app.migrate import OutdatedDatabase, upgrade_database
try:
    upgrade_database()
except OutdatedDatabase as e:
    sys.exit(f"\033[31mError: {e}\033[0m\n(With the default settings it's backend/claims.db.)")
from app.database import SessionLocal
from app.models import Claim, User
db = SessionLocal()
print(db.query(User).count(), db.query(Claim).count())
db.close()
EOF
)"
read -r USERS CLAIMS <<< "$COUNTS"
if [ "$USERS" = "0" ]; then
  say "Creating the analyst account"
  .venv/bin/python create_admin.py "$USERNAME" "$PASSWORD" --name "Claims Analyst" >/dev/null
  CREATED_ACCOUNT=1
fi
if [ "$CLAIMS" = "0" ]; then
  say "Loading the sample data"
  .venv/bin/python import_files.py "$ROOT"/data/*.csv
fi

# --- Frontend ------------------------------------------------------------------------------
cd "$ROOT/frontend"
if [ ! -d node_modules ] || changed package-lock.json node_modules/.package-lock.sum; then
  say "Installing frontend packages"
  npm ci --no-audit --no-fund --loglevel=error
  remember package-lock.json node_modules/.package-lock.sum
fi

say "Setup complete"
[ "${1:-}" = "--setup" ] && exit 0

# --- Run -----------------------------------------------------------------------------------
for port in "$BACKEND_PORT" "$FRONTEND_PORT"; do
  if command -v lsof >/dev/null 2>&1 && lsof -iTCP:"$port" -sTCP:LISTEN >/dev/null 2>&1; then
    fail "Port $port is already in use. Stop what is running there, or choose others: BACKEND_PORT=8001 FRONTEND_PORT=5174 ./start.sh"
  fi
done

# Works with the bash 3.2 that macOS ships: no `wait -n`, and no empty-array expansion under `set -u`.
pids=""
stop() { trap - INT TERM EXIT; [ -n "$pids" ] && kill $pids 2>/dev/null; wait 2>/dev/null || true; }
trap stop INT TERM EXIT

(cd "$ROOT/backend" && exec .venv/bin/uvicorn app.main:app --reload --port "$BACKEND_PORT") & pids="$pids $!"
(cd "$ROOT/frontend" && exec npm run dev -- --port "$FRONTEND_PORT" --strictPort) & pids="$pids $!"

sleep 2
echo
say "Open http://localhost:$FRONTEND_PORT"
if [ -n "${CREATED_ACCOUNT:-}" ]; then
  echo "    Sign in as $USERNAME / $PASSWORD"
else
  echo "    Sign in with your analyst account (reset it: cd backend && .venv/bin/python create_admin.py $USERNAME <new password>)"
fi
echo "    AI summaries need a model server (see README). Ctrl-C stops everything."
echo

wait
