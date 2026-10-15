#!/usr/bin/env bash
# Start KAIRA. Usage: ./start.sh
set -euo pipefail
cd "$(dirname "$0")"

if ! grep -qs '^GEMINI_API_KEY=.' .env; then
  read -rsp "Gemini API key: " key; echo
  echo "GEMINI_API_KEY=$key" > .env
  chmod 600 .env
fi

command -v uv >/dev/null || { echo "Install uv first: https://docs.astral.sh/uv/" >&2; exit 1; }
exec uv run main.py
