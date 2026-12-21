"""Draws slides, caption frames and the thumbnail with Pillow (Devanagari shaped via Raqm)."""
import re
from functools import lru_cache
from pathlib import Path
from typing import List, Tuple

from PIL import Image, ImageDraw, ImageFont

from .config import FONTS_DIR

DEVA = re.compile(r"[\u0900-\u097F\uA8E0-\uA8FF\u1CD0-\u1CFF\u200C\u200D\u20B9]")


@lru_cache(maxsize=None)
def font(size: int, bold: bool, script: str) -> ImageFont.FreeTypeFont:
    weight = 700 if bold else 400
    path = FONTS_DIR / f"noto-sans-devanagari-{script}-{weight}-normal.woff"
    return ImageFont.truetype(str(path), size, layout_engine=ImageFont.Layout.RAQM)


def _runs(text: str) -> List[Tuple[str, str]]:
    """Split text into (script, chunk) runs; spaces and punctuation join the run before them."""
    runs: List[Tuple[str, str]] = []
    for ch in text:
        if DEVA.match(ch):
            script = "devanagari"
        elif ch.isspace():
            script = runs[-1][0] if runs else "latin"
        else:
            script = "latin"
        if runs and runs[-1][0] == script:
            runs[-1] = (script, runs[-1][1] + ch)
        else:
            runs.append((script, ch))
    return runs


def text_width(text: str, size: int, bold: bool) -> float:
    return sum(font(size, bold, s).getlength(t) for s, t in _runs(text))


def draw_text(draw: ImageDraw.ImageDraw, xy, text: str, size: int, bold: bool, fill,
              stroke: int = 0, stroke_fill=None) -> None:
    x, y = xy
    for script, chunk in _runs(text):
        f = font(size, bold, script)
        draw.text((x, y), chunk, font=f, fill=fill, stroke_width=stroke, stroke_fill=stroke_fill)
        x += f.getlength(chunk)


def wrap(text: str, size: int, bold: bool, max_width: int) -> List[str]:
    lines, line = [], ""
    for word in text.split():
        trial = f"{line} {word}".strip()
        if line and text_width(trial, size, bold) > max_width:
            lines.append(line)
            line = word
        else:
            line = trial
    if line:
        lines.append(line)
    return lines


def _hex(c: str):
    c = c.lstrip("#")
    return tuple(int(c[i:i + 2], 16) for i in (0, 2, 4))


def _draw_centered(draw, cx, y, text, size, bold, fill, **kw):
    w = text_width(text, size, bold)
    draw_text(draw, (cx - w / 2, y), text, size, bold, fill, **kw)


def slide(
    out: Path, *, vertical: bool, colors: dict, channel: str, heading: str, points: List[str],
    footer: str, caption: str = "",
) -> None:
    W, H = (1080, 1920) if vertical else (1920, 1080)
    dark, accent, light = _hex(colors["dark_color"]), _hex(colors["brand_color"]), _hex(colors["light_color"])
    im = Image.new("RGB", (W, H), dark)
    d = ImageDraw.Draw(im)
    s = 1.0 if not vertical else 1.05
    margin = int(90 * s)

    # Brand strip and channel name.
    d.rectangle([0, 0, W, int(14 * s)], fill=accent)
    draw_text(d, (margin, int(48 * s)), channel, int(40 * s), True, accent)

    # Heading.
    y = int(170 * s) if not vertical else 360
    head_size = 76 if not vertical else 84
    for line in wrap(heading, head_size, True, W - 2 * margin):
        draw_text(d, (margin, y), line, head_size, True, light)
        y += int(head_size * 1.45)
    d.rectangle([margin, y + 10, margin + 160, y + 18], fill=accent)
    y += 70

    # Points.
    pt_size = 50 if not vertical else 56
    for p in points:
        lines = wrap(p, pt_size, False, W - 2 * margin - 60)
        d.ellipse([margin, y + pt_size * 0.55, margin + 22, y + pt_size * 0.55 + 22], fill=accent)
        for line in lines:
            draw_text(d, (margin + 50, y), line, pt_size, False, light)
            y += int(pt_size * 1.5)
        y += 24

    # Caption band.
    if caption:
        cap_size = 50 if not vertical else 58
        cap_lines = wrap(caption, cap_size, True, W - 2 * margin)[:2]
        band_h = int(len(cap_lines) * cap_size * 1.5 + 50)
        band_y = H - band_h - (110 if not vertical else 420)
        d.rounded_rectangle([margin - 30, band_y, W - margin + 30, band_y + band_h], radius=24, fill=(0, 0, 0))
        cy = band_y + 22
        for line in cap_lines:
            _draw_centered(d, W / 2, cy, line, cap_size, True, (255, 230, 120))
            cy += int(cap_size * 1.5)

    # Footer with the GR reference.
    f_size = 30 if not vertical else 36
    f_lines = wrap(footer, f_size, False, W - 2 * margin)[:2]
    fy = H - (70 if not vertical else 300) - (len(f_lines) - 1) * int(f_size * 1.5)
    for line in f_lines:
        draw_text(d, (margin, fy), line, f_size, False, (170, 180, 200))
        fy += int(f_size * 1.5)
    im.save(out, quality=92)


def thumbnail(out: Path, *, colors: dict, text: str, gr_date: str, channel: str) -> None:
    W, H = 1280, 720
    accent, dark = _hex(colors["brand_color"]), _hex(colors["dark_color"])
    im = Image.new("RGB", (W, H), accent)
    d = ImageDraw.Draw(im)
    d.rectangle([0, H - 120, W, H], fill=dark)
    d.rounded_rectangle([60, 50, 290, 150], radius=20, fill=dark)
    _draw_centered(d, 175, 62, "GR", 64, True, (255, 255, 255))
    size = 120
    lines = wrap(text, size, True, W - 120)
    while len(lines) > 3 and size > 70:
        size -= 10
        lines = wrap(text, size, True, W - 120)
    y = 190 + (3 - len(lines)) * size * 0.6
    for line in lines[:3]:
        _draw_centered(d, W / 2, y, line, size, True, (255, 255, 255), stroke=6, stroke_fill=dark)
        y += size * 1.35
    draw_text(d, (60, H - 95), channel, 48, True, accent)
    w = text_width(gr_date, 44, False)
    draw_text(d, (W - 60 - w, H - 92), gr_date, 44, False, (255, 255, 255))
    im.save(out, quality=92)
