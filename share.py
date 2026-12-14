"""Terminal-controlled public converter. Never tunnels the owner's private API."""
from __future__ import annotations

import argparse
import fcntl
import json
import os
import signal
import subprocess
import sys
import time
import urllib.request
import webbrowser
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
STATE = DATA / "sharing-state.json"
STOP = DATA / "stop-sharing"
PAGE = "https://hoanganhuynh.github.io/youtube-to-kurocat/"


def read_json(url):
    with urllib.request.urlopen(url, timeout=2) as response:
        return json.load(response)


def stop_child(child):
    if not child or child.poll() is not None:
        return
    os.killpg(child.pid, signal.SIGINT)
    try:
        child.wait(timeout=10)
    except subprocess.TimeoutExpired:
        os.killpg(child.pid, signal.SIGKILL)
        child.wait()


def run(no_browser=False):
    DATA.mkdir(exist_ok=True)
    with (DATA / "sharing.lock").open("w") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            print("Server chia sẻ đang bật trong Terminal khác. Dùng Dừng chia sẻ.command để tắt.")
            return
        try:
            if read_json("http://127.0.0.1:8766/api/health"):
                raise RuntimeError("Cổng 8766 đang được dùng. Chưa mở tunnel để tránh trỏ nhầm dịch vụ.")
        except OSError:
            pass
        STOP.unlink(missing_ok=True)
        children = []
        state = dict(running=False, pid=os.getpid())
        old_signal = signal.getsignal(signal.SIGTERM)
        def interrupt(*_):
            raise KeyboardInterrupt()
        signal.signal(signal.SIGTERM, interrupt)
        try:
            print("Đang bật đường kết nối chia sẻ…", flush=True)
            with (DATA / "sharing-tunnel.log").open("w") as tunnel_log, (DATA / "sharing-server.log").open("w") as server_log:
                # Only the isolated public API on 8766 is reachable through this tunnel.
                tunnel = subprocess.Popen(["ngrok", "http", "http://127.0.0.1:8766",
                    "--inspect=false", "--log=stdout", "--log-format=json"],
                    cwd=ROOT, stdout=tunnel_log, stderr=tunnel_log, start_new_session=True)
                children.append(tunnel)
                public_url = None
                deadline = time.monotonic() + 60
                while time.monotonic() < deadline:
                    if tunnel.poll() is not None:
                        raise RuntimeError("ngrok chưa kết nối được. Kiểm tra ngrok config check và tệp data/sharing-tunnel.log.")
                    try:
                        entries = read_json("http://127.0.0.1:4040/api/tunnels").get("tunnels", [])
                        for entry in entries:
                            upstream = entry.get("config", {}).get("addr", "")
                            if upstream in ("http://127.0.0.1:8766", "127.0.0.1:8766") and entry.get("public_url", "").startswith("https://"):
                                public_url = entry["public_url"].rstrip("/")
                    except OSError:
                        pass
                    if public_url:
                        break
                    time.sleep(.5)
                if not public_url:
                    raise RuntimeError("Chưa lấy được địa chỉ HTTPS từ ngrok. Chưa mở server chia sẻ.")
                env = {**os.environ, "PHIM_SHARED": "1", "PHIM_DATA_DIR": str(DATA / "shared"),
                       "PHIM_PUBLIC_HOST": urlparse(public_url).hostname}
                backend = subprocess.Popen([sys.executable, "-m", "uvicorn", "server:app", "--host", "127.0.0.1",
                                            "--port", "8766", "--log-level", "warning"],
                    cwd=ROOT, env=env, stdout=server_log, stderr=server_log, start_new_session=True)
                children.append(backend)
                deadline = time.monotonic() + 30
                while time.monotonic() < deadline:
                    if backend.poll() is not None:
                        raise RuntimeError("Bộ xử lý chia sẻ chưa mở được. Kiểm tra data/sharing-server.log.")
                    try:
                        if read_json("http://127.0.0.1:8766/api/health").get("shared") is True:
                            break
                    except OSError:
                        time.sleep(.3)
                else:
                    raise RuntimeError("Bộ xử lý chia sẻ chưa sẵn sàng.")
                config_path = ROOT / "web/runtime.json"
                config = json.loads(config_path.read_text())
                if config.get("shared_server") != public_url:
                    config_path.write_text(json.dumps(dict(shared_server=public_url), indent=2) + "\n")
                    print("Đã cập nhật web/runtime.json. Cần push file này để Pages dùng địa chỉ server mới.", flush=True)
                state.update(running=True, public_url=public_url, started=time.time())
                STATE.write_text(json.dumps(state))
                print("\nServer chia sẻ ĐANG BẬT.\nLink gửi cho mọi người: " + PAGE +
                      "\nBấm Ctrl+C hoặc mở Dừng chia sẻ.command để tắt.\nMáy Mac cần bật và có mạng.\n", flush=True)
                if not no_browser:
                    webbrowser.open(PAGE)
                while not STOP.exists():
                    if any(child.poll() is not None for child in children):
                        raise RuntimeError("Server hoặc đường kết nối đã dừng. Bật chia sẻ lại để khôi phục.")
                    time.sleep(.5)
        except KeyboardInterrupt:
            pass
        finally:
            for child in reversed(children):
                stop_child(child)
            state["running"] = False
            STATE.write_text(json.dumps(state))
            STOP.unlink(missing_ok=True)
            signal.signal(signal.SIGTERM, old_signal)
            print("Đã TẮT server chia sẻ. Server riêng trên máy và KuroCat không bị tắt.", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--stop", action="store_true")
    parser.add_argument("--status", action="store_true")
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()
    if args.stop:
        DATA.mkdir(exist_ok=True)
        STOP.touch()
        print("Đã yêu cầu tắt chia sẻ. Cửa sổ server sẽ dừng trong vài giây.")
    elif args.status:
        try:
            state = json.loads(STATE.read_text())
            print("Đang bật" if state["running"] and read_json("http://127.0.0.1:8766/api/health").get("shared") else "Đang tắt")
        except (OSError, ValueError):
            print("Đang tắt")
    else:
        try:
            run(args.no_browser)
        except Exception as error:
            print(str(error), file=sys.stderr)
            sys.exit(1)
