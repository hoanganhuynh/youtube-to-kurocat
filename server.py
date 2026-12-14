from __future__ import annotations

import asyncio
import base64
import hashlib
import io
import json
import os
import re
import secrets
import signal
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
import uuid
import zipfile
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from fastapi import Depends, FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, ValidationError, field_validator
from kurocat_link import import_midi, kurocat_status

ROOT = Path(__file__).resolve().parent
SHARED_MODE = os.getenv("PHIM_SHARED") == "1"
PUBLIC_HOST = os.getenv("PHIM_PUBLIC_HOST", "")
DATA = Path(os.getenv("PHIM_DATA_DIR", str(ROOT / "data" / ("shared" if SHARED_MODE else "")))).resolve()
JOBS = DATA / "jobs"
JOBS.mkdir(parents=True, exist_ok=True)
KEY_FILE = DATA / "connection-key"
if not KEY_FILE.exists():
    KEY_FILE.write_text(secrets.token_urlsafe(24))
    KEY_FILE.chmod(0o600)
TOKEN = KEY_FILE.read_text().strip()
POOL = ThreadPoolExecutor(max_workers=1, thread_name_prefix="converter")
LOCK = threading.Lock()
CANCELLED: set[str] = set()
PENDING: set[str] = set()
PAUSE_ON_STOP: set[str] = set()
GUEST_LOCK = threading.Lock()
GUEST_FILE = DATA / "guests.json"
GUESTS = json.loads(GUEST_FILE.read_text()) if SHARED_MODE and GUEST_FILE.exists() else {}


@asynccontextmanager
async def lifespan(app):
    resume_stored_jobs()
    yield
    with LOCK:
        for job_id in PENDING:
            state = json.loads((JOBS / job_id / 'progress.json').read_text())
            if state['stage'] not in ('completed', 'failed', 'cancelled'):
                PAUSE_ON_STOP.add(job_id)
                save_json(JOBS / job_id / 'progress.json', dict(stage='paused', progress=state.get('progress',0),
                    message='Đã giữ bài đang chuyển. Sẽ tiếp tục khi bật server.'))
        CANCELLED.update(PENDING)
    POOL.shutdown(wait=False, cancel_futures=True)

app = FastAPI(title="Phím — YouTube to KuroCat", docs_url=None, redoc_url=None,
              openapi_url=None, lifespan=lifespan)
origins = ["http://127.0.0.1:8765", "http://localhost:8765", "https://hoanganhuynh.github.io"]
origins += [s.strip() for s in os.getenv("PHIM_ALLOWED_ORIGINS", "").split(",") if s.strip()]
if SHARED_MODE and PUBLIC_HOST:
    origins.append("https://" + PUBLIC_HOST)
app.add_middleware(CORSMiddleware, allow_origins=origins,
                   allow_methods=["GET", "POST", "OPTIONS"],
                   allow_headers=["Authorization", "X-Phim-Token", "Content-Type", "ngrok-skip-browser-warning"], allow_private_network=True)


@app.middleware("http")
async def local_host_only(request: Request, call_next):
    allowed_hosts = ("127.0.0.1", "localhost", "testserver") + ((PUBLIC_HOST,) if SHARED_MODE and PUBLIC_HOST else ())
    if request.url.hostname not in allowed_hosts:
        return JSONResponse({"detail": "Máy chủ chỉ nhận kết nối localhost."}, status_code=403)
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Cache-Control"] = "no-store"
    response.headers["Referrer-Policy"] = "no-referrer"
    return response


def authorize(request: Request):
    value = request.headers.get("X-Phim-Token", "")
    if not value:
        value = request.headers.get("Authorization", "").removeprefix("Bearer ")
    if SHARED_MODE:
        digest = hashlib.sha256(value.encode()).hexdigest()
        if not value or digest not in GUESTS:
            raise HTTPException(401, "Chưa nhận diện được phiên kết nối. Trang sẽ tự kết nối lại.")
        return digest
    if not secrets.compare_digest(value, TOKEN):
        raise HTTPException(401, "Chưa ghép nối được máy xử lý. Hãy kết nối lại.")
    return "local"


def require_job(job_id: str, owner: str) -> Path:
    folder = job_dir(job_id)
    if SHARED_MODE:
        record = json.loads((folder / "request.json").read_text())
        if record.get("owner") != owner:
            raise HTTPException(404, "Không tìm thấy bản chuyển đổi.")
    return folder


def youtube_url(value: str) -> str:
    try:
        parsed = urlparse(value.strip())
        if parsed.scheme != "https" or parsed.username or parsed.password or parsed.port or parsed.params:
            raise ValueError()
        if parsed.hostname in ("youtu.be", "www.youtu.be"):
            video_id = parsed.path.strip("/")
        elif parsed.hostname in ("youtube.com", "www.youtube.com", "m.youtube.com", "music.youtube.com"):
            if parsed.path == "/watch":
                video_id = parse_qs(parsed.query).get("v", [""])[0]
            elif re.fullmatch(r"/(shorts|live|embed)/[A-Za-z0-9_-]{11}/?", parsed.path):
                video_id = parsed.path.strip("/").split("/")[1]
            else:
                raise ValueError()
        else:
            raise ValueError()
        if not re.fullmatch(r"[A-Za-z0-9_-]{11}", video_id):
            raise ValueError()
        return f"https://www.youtube.com/watch?v={video_id}"
    except ValueError:
        raise ValueError("Dán link một video YouTube (youtu.be hoặc youtube.com/watch?v=…).")


class ConvertRequest(BaseModel):
    url: str
    start: float = Field(0, ge=0, le=43200)
    duration: float = Field(600, ge=1, le=600)
    mode: str = "poly"
    threshold: float = Field(0.5, ge=0.2, le=0.8)

    @field_validator("url")
    @classmethod
    def validate_url(cls, value):
        return youtube_url(value)

    @field_validator("mode")
    @classmethod
    def validate_mode(cls, value):
        if value not in ("poly", "melody"):
            raise ValueError("Chế độ phải là poly hoặc melody")
        return value


def save_json(path: Path, value):
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, suffix=".tmp", delete=False) as output:
        temp = Path(output.name)
        try:
            json.dump(value, output, ensure_ascii=False)
            output.close()
            temp.replace(path)
        finally:
            temp.unlink(missing_ok=True)


def job_dir(job_id: str) -> Path:
    if not re.fullmatch(r"[0-9a-f]{32}", job_id):
        raise HTTPException(404, "Không tìm thấy bản chuyển đổi.")
    folder = JOBS / job_id
    if not (folder / "request.json").exists():
        raise HTTPException(404, "Không tìm thấy bản chuyển đổi.")
    return folder


def status(job_id: str):
    folder = job_dir(job_id)
    state = json.loads((folder / "progress.json").read_text())
    request = json.loads((folder / "request.json").read_text())
    state.update(id=job_id, created=request["created"], url=request.get("url"), mode=request["mode"])
    result = folder / "result.json"
    if result.exists() and state["stage"] == "completed":
        state["result"] = json.loads(result.read_text())
    return state


def run_job(job_id: str):
    folder = JOBS / job_id
    process = None
    try:
        with LOCK:
            if job_id in CANCELLED:
                return
        with (folder / "worker.log").open("a") as logfile:
            env = {**os.environ, "PYTHONUNBUFFERED": "1", "OMP_NUM_THREADS": "4",
                   "NUMBA_CACHE_DIR": str(DATA / "numba-cache")}
            process = subprocess.Popen([sys.executable, str(ROOT / "worker.py"), str(folder)],
                                       cwd=ROOT, stdout=logfile, stderr=logfile, env=env,
                                       start_new_session=True)
            deadline = time.monotonic() + 4 * 3600
            while process.poll() is None:
                with LOCK:
                    cancelled = job_id in CANCELLED
                if cancelled or time.monotonic() > deadline:
                    os.killpg(process.pid, signal.SIGTERM)
                    try:
                        process.wait(timeout=5)
                    except subprocess.TimeoutExpired:
                        os.killpg(process.pid, signal.SIGKILL)
                        process.wait()
                    paused = job_id in PAUSE_ON_STOP
                    save_json(folder / "progress.json", dict(stage="paused" if paused else "cancelled", progress=0,
                        message="Đã giữ bài đang chuyển. Sẽ tiếp tục khi bật server." if paused else "Đã dừng chuyển đổi."))
                    return
                time.sleep(0.25)
        current = status(job_id)
        if current["stage"] not in ("completed", "failed", "cancelled"):
            save_json(folder / "progress.json", dict(stage="failed", progress=0,
                      message="Bộ xử lý đã dừng. Kiểm tra bộ nhớ trống và thử đoạn ngắn hơn."))
    except Exception:
        save_json(folder / "progress.json", dict(stage="failed", progress=0, message="Không mở được bộ xử lý âm thanh."))
    finally:
        with LOCK:
            PENDING.discard(job_id)
            CANCELLED.discard(job_id)
            PAUSE_ON_STOP.discard(job_id)


def create_job(request: dict, enqueue=True, owner="local"):
    with LOCK:
        if len(PENDING) >= 8:
            raise HTTPException(429, "Đang có 8 bản chờ chuyển. Hãy đợi một bản hoàn tất.")
        job_id = uuid.uuid4().hex
        folder = JOBS / job_id
        folder.mkdir()
        save_json(folder / "request.json", {**request, "owner": owner, "created": time.time()})
        save_json(folder / "progress.json", dict(stage="queued", progress=0, message="Đang chờ bộ xử lý…"))
        PENDING.add(job_id)
    if enqueue:
        POOL.submit(run_job, job_id)
    return job_id


@app.get("/api/health")
def health():
    return dict(name="Phím", version="1.0.0", ffmpeg=bool(shutil.which("ffmpeg")),
                engine="Basic Pitch / ONNX", max_duration=600, youtube_video_limit_exclusive=600,
                shared=SHARED_MODE)


@app.get("/api/pair")
def pair(request: Request):
    """Pair only the owned Pages origin or this server's own local interface."""
    origin = request.headers.get("Origin")
    if origin:
        if origin not in origins:
            raise HTTPException(403, "Trang web này không được phép ghép nối.")
    else:
        fetch_site = request.headers.get("Sec-Fetch-Site")
        if fetch_site not in ("same-origin", "none"):
            raise HTTPException(403, "Chỉ ghép nối từ giao diện Phím.")
    if SHARED_MODE:
        provided = request.headers.get("X-Phim-Token", "")
        digest = hashlib.sha256(provided.encode()).hexdigest()
        if provided and digest in GUESTS:
            return dict(token=provided, connected=True, shared=True)
        with GUEST_LOCK:
            token = secrets.token_urlsafe(32)
            GUESTS[hashlib.sha256(token.encode()).hexdigest()] = dict(created=time.time())
            save_json(GUEST_FILE, GUESTS)
        return dict(token=token, connected=True, shared=True)
    return dict(token=TOKEN, connected=True, shared=False)


@app.get("/api/connection", dependencies=[Depends(authorize)])
def connection():
    return dict(connected=True, shared=SHARED_MODE)


@app.post("/api/jobs", dependencies=[Depends(authorize)], status_code=202)
def convert(request: ConvertRequest, owner: str = Depends(authorize)):
    return dict(id=create_job(request.model_dump(), owner=owner))


@app.post("/api/upload", dependencies=[Depends(authorize)], status_code=202)
async def upload(file: UploadFile = File(...), start: float = Form(0), duration: float = Form(600),
                 mode: str = Form("poly"), threshold: float = Form(0.5)):
    if SHARED_MODE:
        raise HTTPException(403, "Trang chia sẻ chỉ nhận link YouTube dưới 10 phút.")
    # Apply the same numeric/mode validation as YouTube jobs.
    try:
        options = ConvertRequest(url="https://youtu.be/dHUrwtLIScE", start=start,
                                 duration=duration, mode=mode, threshold=threshold).model_dump()
    except ValidationError:
        raise HTTPException(422, "Độ dài phải từ 1 đến 600 giây, mốc bắt đầu từ 0 đến 12 giờ, ngưỡng từ 0.2 đến 0.8.")
    options.pop("url")
    extension = Path(file.filename or "").suffix.lower()
    if extension not in (".mp3", ".wav", ".flac", ".m4a", ".mp4", ".ogg", ".aac", ".webm"):
        raise HTTPException(400, "Chọn tệp MP3, WAV, FLAC, M4A, MP4, OGG, AAC hoặc WebM.")
    job_id = create_job({**options, "filename": Path(file.filename).name}, enqueue=False)
    folder = JOBS / job_id
    total = 0
    try:
        with (folder / "upload.audio").open("wb") as destination:
            while chunk := await file.read(1024 * 1024):
                total += len(chunk)
                if total > 200 * 1024 * 1024:
                    raise HTTPException(413, "Tệp lớn hơn 200 MB. Hãy chọn đoạn ngắn hơn.")
                destination.write(chunk)
        if not total:
            raise HTTPException(400, "Tệp trống. Hãy chọn lại tệp âm thanh.")
        POOL.submit(run_job, job_id)
    except Exception:
        save_json(folder / "progress.json", dict(stage="failed", progress=0, message="Tệp tải lên không hợp lệ hoặc vượt 200 MB."))
        with LOCK:
            PENDING.discard(job_id)
        (folder / "upload.audio").unlink(missing_ok=True)
        raise
    return dict(id=job_id)


@app.get("/api/jobs", dependencies=[Depends(authorize)])
def history(owner: str = Depends(authorize)):
    with LOCK:
        folders = sorted(JOBS.glob("*/request.json"), key=lambda p: p.stat().st_mtime, reverse=True)
        if SHARED_MODE:
            records = [(p, json.loads(p.read_text())) for p in folders]
            folders = [p for p, record in records if record.get("owner") == owner]
        folders = [p for p in folders if not (p.parent / 'delivery.json').exists()]
        return [status(p.parent.name) for p in folders]


@app.get("/api/jobs/{job_id}", dependencies=[Depends(authorize)])
def get_job(job_id: str, owner: str = Depends(authorize)):
    require_job(job_id, owner)
    return status(job_id)


@app.post('/api/jobs/{job_id}/delivered', dependencies=[Depends(authorize)])
def mark_delivered(job_id: str, data: dict, owner: str = Depends(authorize)):
    folder = require_job(job_id, owner)
    if status(job_id)['stage'] != 'completed':
        raise HTTPException(409, 'Bài chưa chuyển xong nên vẫn được giữ trong danh sách.')
    kind = data.get('kind')
    if kind not in ('midi', 'json', 'kurocat'):
        raise HTTPException(400, 'Hình thức nhận bản nhạc chưa hợp lệ.')
    save_json(folder / 'delivery.json', dict(kind=kind, time=time.time()))
    return dict(ok=True)


@app.post("/api/jobs/{job_id}/cancel", dependencies=[Depends(authorize)])
def cancel_job(job_id: str, owner: str = Depends(authorize)):
    require_job(job_id, owner)
    current = status(job_id)
    if current["stage"] not in ("completed", "failed", "cancelled"):
        with LOCK:
            CANCELLED.add(job_id)
        save_json(job_dir(job_id) / "progress.json", dict(stage="cancelled", progress=0, message="Đã dừng chuyển đổi."))
    return dict(ok=True)


@app.get("/api/jobs/{job_id}/files/{kind}", dependencies=[Depends(authorize)])
def download(job_id: str, kind: str, owner: str = Depends(authorize)):
    require_job(job_id, owner)
    names = {"midi": ("score.mid", "audio/midi"), "json": ("score.json", "application/json"),
             "audio": ("audio.wav", "audio/wav")}
    if kind not in names or status(job_id)["stage"] != "completed":
        raise HTTPException(404, "Tệp chưa sẵn sàng.")
    folder = job_dir(job_id)
    title = json.loads((folder / "result.json").read_text())["title"]
    title = re.sub(r"[\x00-\x1f/\\:*?\"<>|]", "", title)[:90] or "score"
    name, mime = names[kind]
    return FileResponse(folder / name, media_type=mime, filename=f"{title}{Path(name).suffix}")


@app.post("/api/jobs/{job_id}/kurocat", dependencies=[Depends(authorize)])
async def push_kurocat(job_id: str):
    if SHARED_MODE:
        raise HTTPException(403, "Chế độ chia sẻ không điều khiển KuroCat trên máy chủ. Hãy tải MIDI để nhập trên máy của bạn.")
    if status(job_id)["stage"] != "completed":
        raise HTTPException(400, "Chờ chuyển đổi hoàn tất trước khi gửi.")
    folder = job_dir(job_id)
    result = json.loads((folder / "result.json").read_text())
    return await import_to_local_kurocat(dict(id=f'phim-{job_id}', title=result['title'],
        composer=result['composer'], midiBase64=base64.b64encode((folder / 'score.mid').read_bytes()).decode()))


@app.post('/api/kurocat/import', dependencies=[Depends(authorize)])
async def import_to_local_kurocat(data: dict):
    if SHARED_MODE:
        raise HTTPException(403, 'Server chia sẻ không được điều khiển KuroCat trên máy chủ.')
    try:
        return await asyncio.to_thread(import_midi, data)
    except ValueError as error:
        raise HTTPException(400, str(error))
    except ConnectionError as error:
        raise HTTPException(503, str(error))


@app.get('/api/kurocat/status', dependencies=[Depends(authorize)])
async def local_kurocat_status():
    if SHARED_MODE:
        raise HTTPException(403, 'KuroCat được kết nối trên máy người dùng, không phải máy chủ.')
    return await asyncio.to_thread(kurocat_status)


@app.get('/downloads/kurocat-connector.zip')
def download_connector():
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, 'w', zipfile.ZIP_DEFLATED) as archive:
        for name in ['kurocat_bridge.py', 'Connect KuroCat.command', 'Connect KuroCat.cmd', 'README.md']:
            archive.write(ROOT / 'bridge' / name, 'KuroCat Connector/' + name)
        archive.write(ROOT / 'kurocat_link.py', 'KuroCat Connector/kurocat_link.py')
    return Response(stream.getvalue(), media_type='application/zip',
                    headers={'Content-Disposition':'attachment; filename="KuroCat Connector.zip"'})


def resume_stored_jobs():
    """Resume unfinished requests with their original IDs, owners and source files."""
    for request_file in sorted(JOBS.glob('*/request.json'), key=lambda p:p.stat().st_mtime):
        folder = request_file.parent
        state = json.loads((folder / 'progress.json').read_text())
        interrupted = state['stage'] in ('queued','downloading','preparing','transcribing','exporting','paused')
        interrupted = interrupted or (state['stage']=='failed' and state.get('message','').startswith('Server đã khởi động lại.'))
        if not interrupted:
            continue
        if all((folder / name).exists() for name in ('result.json','score.mid','score.json')):
            save_json(folder / 'progress.json', dict(stage='completed', progress=100, message='Đã chuyển xong.'))
            continue
        job_id = folder.name
        with LOCK:
            if job_id in PENDING:
                continue
            PENDING.add(job_id)
            save_json(folder / 'progress.json', dict(stage='queued', progress=0, message='Đang tiếp tục bài đã giữ từ phiên trước…'))
        POOL.submit(run_job, job_id)

app.mount("/", StaticFiles(directory=ROOT / "web", html=True), name="web")
