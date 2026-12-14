#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
export PATH="/opt/homebrew/bin:/usr/local/bin:$HOME/.local/bin:$PATH"
if ! command -v uv >/dev/null; then
  echo "Cần cài uv trước: https://docs.astral.sh/uv/getting-started/installation/"
  exit 1
fi
if ! command -v ffmpeg >/dev/null; then
  echo "Cần FFmpeg. Với Homebrew: brew install ffmpeg"
  exit 1
fi
if ! command -v node >/dev/null; then
  echo "Cần Node.js cho yt-dlp. Với Homebrew: brew install node"
  exit 1
fi
if [ ! -x .venv/bin/python ]; then
  export UV_PYTHON_INSTALL_DIR="$PWD/.runtime"
  uv venv --python 3.10 .venv
fi
# The lock includes all runtime dependencies, with ONNX instead of TensorFlow/CoreML.
uv pip install --python .venv/bin/python --no-deps -r requirements.lock.txt
echo "Đã cài xong. Mở file Mở Phím.command để dùng."
