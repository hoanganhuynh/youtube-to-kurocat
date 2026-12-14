#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
if ! command -v python3 >/dev/null; then
  echo "Cần Python 3 để chạy bộ kết nối: https://www.python.org/downloads/"
  read -r -p "Nhấn Enter để đóng. "
  exit 1
fi
exec python3 kurocat_bridge.py
