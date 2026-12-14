"""Export measured notes; never invent a score from a song title."""
from __future__ import annotations

import json
import math
from collections import defaultdict
from pathlib import Path


def clean_notes(notes: list[dict], duration: float, mode: str = "poly") -> list[dict]:
    by_pitch = defaultdict(list)
    for raw in notes:
        start, end = float(raw["start"]), min(float(raw["end"]), duration)
        pitch, amplitude = int(raw["pitch"]), float(raw["amplitude"])
        if not all(math.isfinite(x) for x in (start, end, amplitude)):
            continue
        if not 21 <= pitch <= 108 or end - start < 0.08 or start < 0:
            continue
        by_pitch[pitch].append(dict(start=start, end=end, pitch=pitch, amplitude=amplitude))
    merged = []
    for values in by_pitch.values():
        stack = []
        for note in sorted(values, key=lambda n: n["start"]):
            if stack and note["start"] < stack[-1]["end"]:
                stack[-1]["end"] = max(stack[-1]["end"], note["end"])
                stack[-1]["amplitude"] = max(stack[-1]["amplitude"], note["amplitude"])
            else:
                stack.append(note.copy())
        merged.extend(stack)
    merged.sort(key=lambda n: (n["start"], n["pitch"]))
    if mode == "melody":
        # A sparse arrangement, not source separation or guaranteed vocal isolation.
        groups = defaultdict(list)
        for note in merged:
            groups[round(note["start"] / 0.10)].append(note)
        sparse = []
        for values in groups.values():
            candidates = [n for n in values if n["pitch"] >= 48] or values
            sparse.append(max(candidates, key=lambda n: n["amplitude"]))
        for i in range(len(sparse) - 1):
            sparse[i]["end"] = min(sparse[i]["end"], sparse[i + 1]["start"])
        merged = [n for n in sparse if n["end"] - n["start"] >= 0.08]
    return merged


def export_score(notes: list[dict], destination: Path, title: str, composer: str,
                 source: dict, duration: float) -> dict:
    import pretty_midi

    if not notes:
        raise ValueError("Không nhận ra nốt nhạc. Hãy chọn đoạn khác hoặc giảm ngưỡng nhận diện.")
    midi = pretty_midi.PrettyMIDI(initial_tempo=120)
    piano = pretty_midi.Instrument(program=0, name="Piano")
    for n in notes:
        piano.notes.append(pretty_midi.Note(
            velocity=max(32, min(120, round(n["amplitude"] * 127))),
            pitch=n["pitch"], start=n["start"], end=n["end"]))
    midi.instruments.append(piano)
    midi.write(str(destination / "score.mid"))

    # KuroCat v1 clamps t to [0.125, 6] beats and skips rest-only steps.
    # Use its supported 1/32-note grid, preserve exact timing separately below.
    grid_seconds = 0.0625
    groups = defaultdict(list)
    for n in notes:
        groups[round(n["start"] / grid_seconds)].append(n)
    ticks = sorted(groups)
    steps, long_rests = [], 0
    for i, tick in enumerate(ticks):
        group = groups[tick]
        next_start = ticks[i + 1] * grid_seconds if i + 1 < len(ticks) else max(n["end"] for n in group)
        gap = max(grid_seconds, next_start - tick * grid_seconds)
        if gap > 3:
            long_rests += 1
        row = dict(t=round(min(6, gap * 2), 4),
                   d=round(min(8, max(n["end"] - n["start"] for n in group) * 2), 4),
                   v=round(max(0.25, min(1, max(n["amplitude"] for n in group))), 3))
        for hand, pitches in (("l", sorted({n["pitch"] for n in group if n["pitch"] < 60})),
                              ("r", sorted({n["pitch"] for n in group if n["pitch"] >= 60}))):
            if pitches:
                row[hand] = pitches
        steps.append(row)
    warnings = ["AI ước lượng nốt từ âm thanh; không bảo đảm đúng bản phối.",
                "MIDI giữ thời điểm và độ dài từng nốt. JSON KuroCat làm tròn theo nhịp và bỏ im lặng đầu đoạn."]
    if long_rests:
        warnings.append("JSON KuroCat rút ngắn khoảng nghỉ trên 3 giây; dùng MIDI để giữ nguyên.")
    if len(steps) > 8000:
        # Do not silently return a JSON KuroCat would truncate.
        warnings.append("Vượt 8.000 cụm nốt của KuroCat JSON; hãy nhập MIDI hoặc chuyển đoạn ngắn hơn.")
    score = dict(format="kurocat-piano-v1", title=title[:100], composer=composer[:100],
                 bpm=120, timeSig="4/4", steps=steps, source=source,
                 transcription=dict(engine="Spotify Basic Pitch / ONNX", duration=duration,
                                    warnings=warnings),
                 notes=[dict(start=round(n["start"], 5), end=round(n["end"], 5),
                             midi=n["pitch"], velocity=max(32, min(120, round(n["amplitude"] * 127))))
                        for n in notes])
    (destination / "score.json").write_text(json.dumps(score, ensure_ascii=False, indent=2), encoding="utf-8")
    return dict(title=title, composer=composer, duration=round(duration, 2), note_count=len(notes),
                step_count=len(steps), warnings=warnings, json_compatible=len(steps) <= 8000)
