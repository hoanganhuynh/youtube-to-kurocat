#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
export PATH="/opt/homebrew/bin:/usr/local/bin:$HOME/.local/bin:$PATH"
if [ ! -x .venv/bin/python ]; then bash setup.sh; fi
if ! command -v ngrok >/dev/null; then
  echo "Cần ngrok đã đăng nhập để bật chia sẻ: https://ngrok.com/download"
  read -r -p "Nhấn Enter để đóng. "
  exit 1
fi
exec .venv/bin/python "$PWD/share.py"
