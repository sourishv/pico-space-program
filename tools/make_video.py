"""Turn the raw emulator recording into the demo video: title card, captions timed from the recorded
step marks, closing card. Uses the ffmpeg bundled with imageio-ffmpeg (free) and Pillow.

    tools\\.venv\\Scripts\\python tools\\make_video.py
    (setup: py -3 -m venv tools\\.venv && tools\\.venv\\Scripts\\pip install imageio-ffmpeg pillow)

Input:  setup-logs/video/raw-demo.mp4 + raw-demo-marks.json (from tools/record_demo.py)
Output: setup-logs/video/impedance-atlas-demo.mp4
"""
from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

import imageio_ffmpeg
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
VID = ROOT / "setup-logs" / "video"
W, H, FPS = 1920, 1080, 30
FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()
FONT = "C:/Windows/Fonts/segoeui.ttf"
FONT_BOLD = "C:/Windows/Fonts/segoeuib.ttf"


def font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(FONT_BOLD if bold else FONT, size)


def ohms(v: float) -> str:
    for scale, unit in ((1e9, "GΩ"), (1e6, "MΩ"), (1e3, "kΩ"), (1.0, "Ω")):
        if v >= scale or unit == "Ω":
            x = v / scale
            return f"{x:.{0 if x >= 100 else (1 if x >= 10 else 2)}f} {unit}"
    return f"{v} Ω"


def captions() -> dict[str, str]:
    data = json.loads((ROOT / "eis-assets" / "out" / "eis_dataset.json").read_text(encoding="utf-8"))
    bn = next(l for l in data["locations"] if l["id"] == "bearing_n")["runs"]
    return {
        "room": "A steel girder at true scale (1.2 m), with 8 spots inspected by EIS",
        "girder": "Each spot's colour is its coating health: |Z| at 0.1 Hz",
        "play": "Play 24 months: the drip edge fails first, then the bearings",
        "aged": "Month 24: rust has spread where the coating failed",
        "month12": "Back to month 12",
        "inspect": f"Tap the north bearing: month 12 is a real PalmSens measurement ({ohms(bn[6]['z_mag_lowest_f_ohm'])})",
        "spectrum": "One spectrum is one 3D curve. The Bode plots are its shadows on the walls",
        "turning": "Turn it in your hands. White beads: the 26 measured points on the fitted circuit",
        "landscape": "24 months as a landscape: |Z| over frequency and time, coloured by phase",
        "month18": f"Month 18: the bearing has failed ({ohms(bn[7]['z_mag_lowest_f_ohm'])} at 0.1 Hz)",
    }


def card(path: Path, title: str, lines: list[str], small: str) -> None:
    img = Image.new("RGB", (W, H), (16, 22, 30))
    d = ImageDraw.Draw(img)
    for y in range(H):  # soft vertical gradient
        c = int(16 + 14 * y / H)
        d.line([(0, y), (W, y)], fill=(c, c + 8, c + 18))
    d.text((W // 2, 380), title, font=font(110, True), fill=(255, 255, 255), anchor="mm")
    y = 520
    for ln in lines:
        d.text((W // 2, y), ln, font=font(44), fill=(220, 230, 240), anchor="mm")
        y += 70
    d.text((W // 2, H - 90), small, font=font(30), fill=(150, 165, 180), anchor="mm")
    img.save(path)


def caption_png(path: Path, text: str) -> None:
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    f = font(46, True)
    tw = d.textlength(text, font=f)
    box = (W / 2 - tw / 2 - 36, H - 170, W / 2 + tw / 2 + 36, H - 82)
    d.rounded_rectangle(box, radius=22, fill=(10, 14, 20, 200))
    d.text((W / 2, (box[1] + box[3]) / 2), text, font=f, fill=(255, 255, 255, 255), anchor="mm")
    img.save(path)


def duration(path: Path) -> float:
    r = subprocess.run([FFMPEG, "-i", str(path)], capture_output=True, text=True, errors="replace")
    m = re.search(r"Duration: (\d+):(\d+):([\d.]+)", r.stderr)
    return int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))


def ff(*args: str) -> None:
    subprocess.run([FFMPEG, "-y", "-loglevel", "error", *args], check=True)


def main() -> None:
    raw = VID / "raw-demo.mp4"
    marks = json.loads((VID / "raw-demo-marks.json").read_text(encoding="utf-8"))
    work = VID / "build"
    work.mkdir(exist_ok=True)
    total = duration(raw)
    caps = captions()

    card(work / "title.png", "Impedance Atlas",
         ["An impedance spectrum is one 3D curve.", "The classic Bode plots are its shadows."],
         "PICO OS 6 · Kotlin · PICO Spatial SDK 6.2.8 · recorded on the PICO Emulator")
    card(work / "outro.png", "Impedance Atlas",
         ["One real PalmSens measurement: north bearing, month 12.",
          "Every other spectrum is simulated from its fitted circuit.",
          "Built with Claude Code and the PICO CLI; tested by an agent",
          "through the app's accessibility actions."],
         "PICO Build with AI · Android/Kotlin track")

    # Captions: each from its mark to the next mark (the raw video's own timeline).
    inputs, chain, last = ["-i", str(raw)], "[0:v]scale=1920:1080:force_original_aspect_ratio=decrease," \
        "pad=1920:1080:(ow-iw)/2:(oh-ih)/2,fps=30[v0]", "v0"
    n = 1
    for i, m in enumerate(marks):
        text = caps.get(m["key"])
        if not text:
            continue
        start = m["t"]
        end = marks[i + 1]["t"] if i + 1 < len(marks) else total
        end = max(end, start + 2.5)
        png = work / f"cap-{n:02d}-{m['key']}.png"
        caption_png(png, text)
        inputs += ["-i", str(png)]
        chain += f";[{last}][{n}:v]overlay=0:0:enable='between(t,{start:.2f},{end:.2f})'[v{n}]"
        last = f"v{n}"
        n += 1
    ff(*inputs, "-filter_complex", chain, "-map", f"[{last}]", "-an", "-c:v", "libx264", "-pix_fmt", "yuv420p",
       "-preset", "medium", "-crf", "20", str(work / "main.mp4"))

    for name, secs in (("title", 4), ("outro", 7)):
        ff("-loop", "1", "-i", str(work / f"{name}.png"), "-t", str(secs), "-r", str(FPS),
           "-vf", "fade=t=in:st=0:d=0.6,format=yuv420p", "-c:v", "libx264", "-preset", "medium", "-crf", "20",
           str(work / f"{name}.mp4"))

    lst = work / "concat.txt"
    lst.write_text("".join(f"file '{(work / f).as_posix()}'\n" for f in ("title.mp4", "main.mp4", "outro.mp4")),
                   encoding="utf-8")
    out = VID / "impedance-atlas-demo.mp4"
    ff("-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy", str(out))
    print(f"wrote {out} ({duration(out):.1f} s, {out.stat().st_size / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
