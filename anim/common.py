"""Shared helpers for the animated diagrams: fonts, easing, colours, encoding to MP4 and GIF with ffmpeg."""
import shutil, subprocess
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

OUT = Path(__file__).parents[1] / "figures" / "anim"
FFMPEG = shutil.which("ffmpeg") or "ffmpeg"
INK, MUTED, LINE, BG = "#1d2228", "#6b7280", "#e3e1d9", "#f7f6f2"
JEV, DET, CODE = "#257de0", "#f47230", "#7a7f87"
OK, REV, BAD = "#2e7d5b", "#c48a12", "#c8432b"


def font(size, bold=False):
    return ImageFont.truetype("C:/Windows/Fonts/segoeuib.ttf" if bold else "C:/Windows/Fonts/segoeui.ttf", size)


def ease(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


def lerp(a, b, t):
    return a + (b - a) * t


def rounded(d, box, fill=None, outline=None, r=14, width=2):
    d.rounded_rectangle(box, r, fill=fill, outline=outline, width=width)


def thumb(path, w, h):
    im = Image.open(path).convert("RGB")
    im.thumbnail((w * 2, h * 2))
    return im.resize((w, h), Image.LANCZOS)


def encode(frames_dir, name, fps=30):
    OUT.mkdir(parents=True, exist_ok=True)
    mp4, gif = OUT / f"{name}.mp4", OUT / f"{name}.gif"
    subprocess.run([FFMPEG, "-y", "-loglevel", "error", "-framerate", str(fps), "-i", str(frames_dir / "%05d.png"),
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "20", str(mp4)], check=True)
    pal = frames_dir / "palette.png"
    subprocess.run([FFMPEG, "-y", "-loglevel", "error", "-i", str(mp4), "-vf", "fps=15,scale=720:-1:flags=lanczos,palettegen=max_colors=128", str(pal)], check=True)
    subprocess.run([FFMPEG, "-y", "-loglevel", "error", "-i", str(mp4), "-i", str(pal), "-lavfi", "fps=15,scale=720:-1:flags=lanczos[x];[x][1:v]paletteuse=dither=bayer:bayer_scale=4", str(gif)], check=True)
    return mp4, gif
