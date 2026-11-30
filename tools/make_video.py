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
        "room": "A 1.2 m steel girder at true scale in your room. EIS inspects its coating at 8 spots.",
        "girder": "Each spot glows with its coating health, from |Z| at 0.1 Hz: green ≥ 10 MΩ, red < 100 kΩ.",
        "play": "Play 24 months. The coating ages: the drip edge fails first, then the bearings.",
        "aged": "Month 24. Rust has spread where the coating failed.",
        "month12": "Back to month 12.",
        "inspect": f"Tap the north bearing. Its month-12 spectrum is a real PalmSens measurement ({ohms(bn[6]['z_mag_lowest_f_ohm'])}).",
        "spectrum": "One spectrum is one 3D curve: frequency, |Z| and phase. The Bode plots are its shadows on the wall and the floor.",
        "turning": "Turn it in your hands. The white beads are the 26 measured points, sitting on the fitted circuit.",
        "landscape": "24 months as a landscape: |Z| over frequency and time, coloured by phase.",
        "month18": f"Month 18: the bearing has failed ({ohms(bn[7]['z_mag_lowest_f_ohm'])} at 0.1 Hz).",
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


PANEL_W = W - H  # right-hand panel beside the square headset view


def wrap(d: ImageDraw.ImageDraw, text: str, f: ImageFont.FreeTypeFont, width: int) -> list[str]:
    lines, cur = [], ""
    for word in text.split():
        trial = (cur + " " + word).strip()
        if d.textlength(trial, font=f) <= width:
            cur = trial
        else:
            lines.append(cur)
            cur = word
    return lines + [cur] if cur else lines


def panel_png(path: Path, text: str | None, step: str = "") -> None:
    """The panel to the right of the square view: title, the current caption, footer."""
    img = Image.new("RGB", (PANEL_W, H), (16, 22, 30))
    d = ImageDraw.Draw(img)
    d.text((56, 70), "Impedance Atlas", font=font(44, True), fill=(255, 255, 255))
    d.text((56, 128), "PICO OS 6 spatial app · PICO Emulator", font=font(26), fill=(140, 155, 170))
    d.line([(56, 182), (PANEL_W - 56, 182)], fill=(50, 62, 76), width=2)
    if step:
        d.text((56, 230), step, font=font(26, True), fill=(110, 170, 255))
    if text:
        f = font(46, True)
        y = 290
        for ln in wrap(d, text, f, PANEL_W - 112):
            d.text((56, y), ln, font=f, fill=(240, 244, 248))
            y += 64
    for i, ln in enumerate(["Recorded on the PICO Emulator.", "Driven by an agent through the app's",
                            "public accessibility actions."]):
        d.text((56, H - 150 + i * 36), ln, font=font(26), fill=(120, 135, 150))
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

    # Square headset view on the left, caption panel on the right. The recording runs ~3.3 s behind
    # the step marks (measured from frame differences), so captions shift by LAG.
    LAG = 2.8
    panel_png(work / "panel-base.png", None)
    inputs = ["-i", str(raw), "-i", str(work / "panel-base.png")]
    chain = ("[0:v]scale=1080:1080,fps=30,pad=1920:1080:0:0:color=0x10161e[v0];"
             "[v0][1:v]overlay=1080:0[v1]")
    last, n = "v1", 2
    shown = [m for m in marks if m["key"] in caps]
    for i, m in enumerate(marks):
        text = caps.get(m["key"])
        if not text:
            continue
        start = m["t"] + LAG
        end = (marks[i + 1]["t"] + LAG) if i + 1 < len(marks) else total
        end = min(max(end, start + 2.5), total)
        png = work / f"panel-{n:02d}-{m['key']}.png"
        panel_png(png, text, f"{shown.index(m) + 1} / {len(shown)}")
        inputs += ["-i", str(png)]
        chain += f";[{last}][{n}:v]overlay=1080:0:enable='between(t,{start:.2f},{end:.2f})'[v{n}]"
        last = f"v{n}"
        n += 1
    ff(*inputs, "-filter_complex", chain, "-map", f"[{last}]", "-an", "-c:v", "libx264", "-pix_fmt", "yuv420p",
       "-preset", "medium", "-crf", "20", "-r", str(FPS), str(work / "main.mp4"))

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
