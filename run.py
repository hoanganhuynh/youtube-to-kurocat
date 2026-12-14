"""Launch the local helper and open the paired interface."""
import argparse
import threading
import webbrowser
from urllib.parse import urlencode

import uvicorn
from server import TOKEN, app

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--no-browser", action="store_true")
    parser.add_argument("--pages", action="store_true")
    args = parser.parse_args()
    base = "https://hoanganhuynh.github.io/youtube-to-kurocat/" if args.pages else "http://127.0.0.1:8765/"
    url = base + "#" + urlencode(dict(key=TOKEN, server="http://127.0.0.1:8765"))
    if not args.no_browser:
        threading.Timer(1.5, lambda: webbrowser.open(url)).start()
    print("Phím đang chạy tại http://127.0.0.1:8765 — Ctrl+C để dừng.", flush=True)
    uvicorn.run(app, host="127.0.0.1", port=8765, log_level="warning")
