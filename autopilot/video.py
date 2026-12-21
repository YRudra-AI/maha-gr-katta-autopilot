"""Turns a VideoPlan into a long video, a Short and a thumbnail."""
import re
import subprocess
from pathlib import Path
from typing import List

from . import render, tts
from .models import Section, VideoPlan


def _run(cmd: List[str]) -> None:
    subprocess.run(cmd, check=True)


def caption_chunks(text: str, max_words: int) -> List[str]:
    sentences = [s.strip() for s in re.split(r"(?<=[।.?!])\s+", text) if s.strip()]
    chunks = []
    for s in sentences:
        words = s.split()
        for i in range(0, len(words), max_words):
            chunks.append(" ".join(words[i:i + max_words]))
    return chunks or [text]


def _section_clip(section: Section, idx: int, work: Path, cfg: dict, plan: VideoPlan,
                  vertical: bool, narration: str) -> Path:
    tag = f"{'s' if vertical else 'l'}{idx:02d}"
    audio = work / f"{tag}.mp3"
    seconds = tts.speak(narration, audio, cfg)

    chunks = caption_chunks(narration, 5 if vertical else 8)
    total_chars = sum(len(c) for c in chunks)
    footer = f"GR क्र. {plan.gr_number} · {plan.gr_date} · {plan.department_mr}"
    concat = work / f"{tag}.txt"
    lines = []
    for j, chunk in enumerate(chunks):
        img = work / f"{tag}_{j:03d}.jpg"
        render.slide(
            img, vertical=vertical, colors=cfg["video"], channel=cfg["channel"]["name"],
            heading=section.heading_mr, points=section.points_mr, footer=footer, caption=chunk,
        )
        dur = seconds * len(chunk) / total_chars
        lines += [f"file '{img.name}'", f"duration {dur:.3f}"]
    lines.append(f"file '{img.name}'")  # concat demuxer needs the last file repeated
    concat.write_text("\n".join(lines) + "\n", encoding="utf-8")

    clip = work / f"{tag}.mp4"
    _run([
        "ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", str(concat), "-i", str(audio),
        "-vf", "fps=30,format=yuv420p", "-c:v", "libx264", "-preset", "medium", "-crf", "20",
        "-c:a", "aac", "-b:a", "160k", "-ar", "44100", "-shortest", str(clip),
    ])
    return clip


def _join(clips: List[Path], out: Path, work: Path) -> None:
    lst = work / f"{out.stem}_clips.txt"
    lst.write_text("".join(f"file '{c.resolve()}'\n" for c in clips), encoding="utf-8")
    _run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", str(lst),
          "-c", "copy", "-movflags", "+faststart", str(out)])


def duration(path: Path) -> float:
    return tts._duration(path)


def build(plan: VideoPlan, cfg: dict, out_dir: Path) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    work = out_dir / "work"
    work.mkdir(exist_ok=True)

    long_clips = [
        _section_clip(s, i, work, cfg, plan, False, s.narration_mr)
        for i, s in enumerate(plan.long_sections)
    ]
    long_path = out_dir / "long.mp4"
    _join(long_clips, long_path, work)

    short_clips = []
    for i, s in enumerate(plan.short_sections):
        narration = f"{plan.short_hook_mr} {s.narration_mr}" if i == 0 else s.narration_mr
        short_clips.append(_section_clip(s, i, work, cfg, plan, True, narration))
    short_path = out_dir / "short.mp4"
    _join(short_clips, short_path, work)

    thumb = out_dir / "thumbnail.jpg"
    render.thumbnail(thumb, colors=cfg["video"], text=plan.thumbnail_text_mr,
                     gr_date=plan.gr_date, channel=cfg["channel"]["name"])
    return {"long": long_path, "short": short_path, "thumbnail": thumb,
            "long_seconds": duration(long_path), "short_seconds": duration(short_path)}
