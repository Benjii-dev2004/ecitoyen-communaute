#!/usr/bin/env bash
set -euo pipefail
project_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
export PATH="$HOME/.local/bin:$PATH"
node_dir="$HOME/.local/share/ecitoyen-tools/node-v24.22.3-linux-x64/bin"
if [[ -x "$node_dir/node" ]]; then export PATH="$node_dir:$PATH"; fi
# Éviter les imports Python très lents sur /mnt/c sous WSL.
if [[ "$(uname -r)" == *microsoft* ]]; then
  export UV_PROJECT_ENVIRONMENT="${XDG_CACHE_HOME:-$HOME/.cache}/ecitoyen/venv"
fi
cd "$project_dir"
case "${1:-help}" in
  setup)
    if [[ ! -f .env ]]; then python3 scripts/setup_local.py; fi
    uv sync --project backend --locked
    cd frontend
    npm ci
    ;;
  infra) exec docker compose --env-file .env -f infra/compose.local.yaml up -d --build --wait ;;
  stop-infra) exec docker compose --env-file .env -f infra/compose.local.yaml stop ;;
  init)
    cd backend
    uv run --locked python manage.py migrate --noinput
    uv run --locked python manage.py init_storage
    ;;
  seed) cd backend; exec uv run --locked python manage.py seed_demo ;;
  admin)
    cd backend
    uv run --locked python manage.py createsuperuser
    exec uv run --locked python manage.py setup_totp
    ;;
  totp) cd backend; exec uv run --locked python manage.py setup_totp --reset ;;
  import-quartiers) cd backend; exec uv run --locked python manage.py import_quartiers "${@:2}" ;;
  verify-ledger) cd backend; exec uv run --locked python manage.py verify_ledger ;;
  backend) cd backend; exec uv run --locked python manage.py runserver 127.0.0.1:8000 --noreload ;;
  worker) cd backend; exec uv run --locked celery -A config worker --loglevel=INFO --concurrency=2 ;;
  beat) cd backend; exec uv run --locked celery -A config beat --loglevel=INFO ;;
  # Sans cette variable, Angular peut s'arrêter sur une question d'autocomplétion et ne jamais servir l'application.
  frontend) cd frontend; NG_FORCE_AUTOCOMPLETE=false exec npm start ;;
  contract)
    cd backend
    uv run --locked python manage.py export_openapi --output ../docs/openapi.json
    cd ../frontend
    npm run api:generate
    ;;
  test-backend)
    cd backend
    uv run --locked ruff check .
    uv run --locked ruff format --check .
    uv run --locked mypy apps config
    uv run --locked python manage.py makemigrations --check --dry-run
    uv run --locked pytest
    ;;
  test-frontend) cd frontend; npm test; npm run build ;;
  e2e) cd frontend; exec npm run test:e2e ;;
  *) printf '%s
' 'Actions : setup infra init seed admin totp import-quartiers verify-ledger backend worker beat frontend contract test-backend test-frontend e2e stop-infra'; exit 2 ;;
esac
