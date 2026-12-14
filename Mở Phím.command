#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
export PATH="/opt/homebrew/bin:/usr/local/bin:$HOME/.local/bin:$PATH"
if [ ! -x .venv/bin/python ]; then
  bash setup.sh
fi
if curl -fsS --max-time 2 http://127.0.0.1:8765/api/health >/dev/null 2>&1; then
  .venv/bin/python -c 'import webbrowser; webbrowser.open("https://hoanganhuynh.github.io/youtube-to-kurocat/")'
else
  .venv/bin/python run.py --pages
fi
