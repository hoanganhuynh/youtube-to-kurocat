"""Isolated CPU worker. No shell invocation or credentials from browsers."""
from __future__ import annotations

import json
import math
import os
import subprocess
import sys
import tempfile
from pathlib import Path

from score import clean_notes, export_score


def write_json(path, value):
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, suffix=".tmp", delete=False) as output:
        temp = Path(output.name)
        try:
            json.dump(value, output, ensure_ascii=False)
            output.close()
            temp.replace(path)
        finally:
            temp.unlink(missing_ok=True)


def process(folder: Path):
    request = json.loads((folder / "request.json").read_text())
    def progress(stage, percent, message):
        write_json(folder / "progress.json", dict(stage=stage, progress=percent, message=message))

    start, length = request["start"], request["duration"]
    title, composer = "Bản nhạc của anh", "AI transcription"
    if request.get("url"):
        import yt_dlp
        from yt_dlp.utils import download_range_func
        progress("downloading", 3, "Đang kiểm tra video dưới 10 phút…")
        def download_hook(info):
            if info["status"] == "downloading":
                total = info.get("total_bytes") or info.get("total_bytes_estimate") or 0
                percent = min(22, 5 + 17 * info.get("downloaded_bytes", 0) / total) if total else 10
                progress("downloading", round(percent), "Đang tải đoạn nhạc đã chọn…")
        options = dict(format="bestaudio/best", noplaylist=True, quiet=True, no_warnings=True,
                       outtmpl=str(folder / "source.%(ext)s"), socket_timeout=20, retries=2,
                       fragment_retries=2, max_filesize=500 * 1024 * 1024,
                       progress_hooks=[download_hook],
                       js_runtimes={"node": {}},
                       download_ranges=download_range_func(None, [(start, start + length)]))
        with yt_dlp.YoutubeDL(options) as ydl:
            info = ydl.extract_info(request["url"], download=False)
            validate_youtube_duration(info, start)
            # Validation happens before downloading any media bytes.
            ydl.process_info(info)
        title = info.get("title", title)
        composer = info.get("artist") or info.get("uploader") or composer
        source_file = next(p for p in folder.glob("source.*") if p.suffix not in (".part", ".ytdl"))
        # yt-dlp/ffmpeg already selected the requested range.
        seek = 0
        source = dict(url=request["url"], start_seconds=start, requested_seconds=length)
    else:
        source_file = folder / "upload.audio"
        title = Path(request["filename"]).stem
        source = dict(filename=request["filename"], start_seconds=start, requested_seconds=length)
        seek = start
    progress("preparing", 25, "Đang chuẩn hóa âm thanh…")
    audio_file = folder / "audio.wav"
    subprocess.run(["ffmpeg", "-nostdin", "-y", "-hide_banner", "-loglevel", "error",
                    "-ss", str(seek), "-i", str(source_file), "-t", str(length),
                    "-vn", "-ac", "1", "-ar", "22050", str(audio_file)],
                   check=True, timeout=max(120, length * 2))
    os.environ.setdefault("NUMBA_CACHE_DIR", str(folder.parent.parent / "numba-cache"))
    import numpy as np
    import soundfile as sf
    from basic_pitch import FilenameSuffix, build_icassp_2022_model_path
    from basic_pitch.inference import Model, predict
    progress("transcribing", 30, "Đang mở mô hình nhận diện nốt nhạc…")
    model = Model(build_icassp_2022_model_path(FilenameSuffix.onnx))
    metadata = sf.info(str(audio_file))
    duration = metadata.frames / metadata.samplerate
    if duration < 0.5:
        raise ValueError("Đoạn chọn quá ngắn hoặc nằm ngoài bài hát. Hãy đổi mốc bắt đầu.")
    total = math.ceil(duration / 20)
    events = []
    with sf.SoundFile(str(audio_file)) as stream:
        for index in range(total):
            begin = index * 20
            window_start = max(0, begin - 1)
            stream.seek(int(window_start * metadata.samplerate))
            audio = stream.read(int(22 * metadata.samplerate), dtype="float32")
            if len(audio) == 0:
                continue
            clip = folder / "chunk.wav"
            sf.write(str(clip), audio, metadata.samplerate)
            if np.max(np.abs(audio)) >= 0.0001:
                _, _, notes = predict(str(clip), model,
                    onset_threshold=request["threshold"], frame_threshold=0.3,
                    minimum_note_length=100,
                    minimum_frequency=27.5, maximum_frequency=4186.01,
                    multiple_pitch_bends=False, midi_tempo=120)
                for onset, end, pitch, amplitude, _ in notes:
                    onset, end = float(onset) + window_start, float(end) + window_start
                    # Assign ownership by onset to avoid double notes in overlap.
                    if begin <= onset < min(begin + 20, duration):
                        events.append(dict(start=onset, end=end, pitch=int(pitch), amplitude=float(amplitude)))
            progress("transcribing", round(30 + 60 * (index + 1) / total),
                     f"Đã nhận diện {min(round(begin + 20), round(duration))}/{round(duration)} giây…")
    notes = clean_notes(events, duration, request["mode"])
    progress("exporting", 94, "Đang xuất MIDI và JSON cho KuroCat…")
    result = export_score(notes, folder, title, composer, source, duration)
    write_json(folder / "result.json", result)
    for path in (source_file, folder / "chunk.wav"):
        if path.exists():
            path.unlink()
    progress("completed", 100, "Đã chuyển xong. Anh có thể nghe thử hoặc tải bản nhạc.")


def validate_youtube_duration(info: dict, start: float) -> None:
    duration = info.get("duration")
    if info.get("is_live") or info.get("live_status") in ("is_live", "is_upcoming"):
        raise ValueError("Chỉ hỗ trợ video YouTube đã đăng, có thời lượng dưới 10 phút; không hỗ trợ livestream.")
    if not isinstance(duration, (int, float)) or not math.isfinite(duration) or duration <= 0:
        raise ValueError("Không xác định được thời lượng video. Anh chọn video YouTube khác dưới 10 phút nhé.")
    if duration >= 600:
        raise ValueError("Chỉ hỗ trợ video YouTube dưới 10 phút. Link này dài từ 10 phút trở lên; anh chọn video ngắn hơn nhé.")
    if start >= duration:
        raise ValueError("Mốc bắt đầu nằm ngoài video. Anh chọn mốc nhỏ hơn thời lượng bài nhé.")


if __name__ == "__main__":
    folder = Path(sys.argv[1]).resolve()
    try:
        process(folder)
    except Exception as error:
        import traceback
        traceback.print_exc()
        detail = str(error)
        if any(word in detail.lower() for word in ("sign in", "bot", "403", "429", "confirm", "unavailable")):
            message = "YouTube từ chối tải video này. Anh có thể tải tệp âm thanh có sẵn lên để chuyển, hoặc thử video khác."
        elif "ffmpeg" in detail.lower():
            message = "Không đọc được âm thanh. Kiểm tra FFmpeg đã cài và tệp không bị hỏng."
        else:
            message = detail[:300] or "Chuyển đổi thất bại. Hãy thử đoạn nhạc ngắn hơn."
        write_json(folder / "progress.json", dict(stage="failed", progress=0, message=message))
        sys.exit(1)
