"""Turn the raw emulator recordings into the demo video: title card, the app with captions timed from the
recorded step marks, how the agent built and verified it, closing card. Uses the ffmpeg bundled with
imageio-ffmpeg (free) and Pillow.

    tools\\.venv\\Scripts\\python tools\\make_video.py
    (setup: py -3 -m venv tools\\.venv && tools\\.venv\\Scripts\\pip install imageio-ffmpeg pillow)

Input:  setup-logs/video/raw-demo.mp4 + raw-demo-marks.json (from tools/record_demo.py)
        setup-logs/video/raw-verifier.mp4 + raw-verifier-lines.json (from tools/record_verifier.py)
        docs/media/agent-fix-before.jpg + agent-fix-after.jpg (the agent's screenshots of builds 1 and 2)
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
MEDIA = ROOT / "docs" / "media"
W, H, FPS = 1920, 1080, 30
FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()
FONT = "C:/Windows/Fonts/segoeui.ttf"
FONT_BOLD = "C:/Windows/Fonts/segoeuib.ttf"
MONO = "C:/Windows/Fonts/consola.ttf"
MONO_BOLD = "C:/Windows/Fonts/consolab.ttf"
# The recordings run ~3 s behind the step marks and the verifier's output lines (measured from frame
# differences), so captions and output lines shift by LAG.
LAG = 2.8
ENCODE = ["-an", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "medium", "-crf", "20", "-r", str(FPS)]


def font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(FONT_BOLD if bold else FONT, size)


def mono(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(MONO_BOLD if bold else MONO, size)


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
        "inspect": f"Tap the north bearing. Its month-12 spectrum is a real potentiostat measurement ({ohms(bn[6]['z_mag_lowest_f_ohm'])}).",
        "spectrum": "One spectrum is one 3D curve: frequency, |Z| and phase. The Bode plots are its shadows on the wall and the floor.",
        "turning": "Turn it in your hands. The white beads are the 26 measured points, sitting on the fitted circuit.",
        "landscape": "24 months as a landscape: |Z| over frequency and time, coloured by phase.",
        "month18": f"Month 18: the bearing has failed ({ohms(bn[7]['z_mag_lowest_f_ohm'])} at 0.1 Hz).",
    }


def background() -> Image.Image:
    img = Image.new("RGB", (W, H))
    d = ImageDraw.Draw(img)
    for y in range(H):  # soft vertical gradient
        c = int(16 + 14 * y / H)
        d.line([(0, y), (W, y)], fill=(c, c + 8, c + 18))
    return img


def card(path: Path, title: str, lines: list[str], small: str) -> None:
    img = background()
    d = ImageDraw.Draw(img)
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


def fit(d: ImageDraw.ImageDraw, text: str, f: ImageFont.FreeTypeFont, width: float) -> str:
    """The text, cut with an ellipsis if it is wider than width."""
    if d.textlength(text, font=f) <= width:
        return text
    while text and d.textlength(text + "…", font=f) > width:
        text = text[:-1]
    return text + "…"


def panel_header(d: ImageDraw.ImageDraw, title: str, subtitle: str, step: str) -> None:
    d.text((56, 70), title, font=font(44, True), fill=(255, 255, 255))
    d.text((56, 128), subtitle, font=font(26), fill=(140, 155, 170))
    d.line([(56, 182), (PANEL_W - 56, 182)], fill=(50, 62, 76), width=2)
    if step:
        d.text((56, 230), step, font=font(26, True), fill=(110, 170, 255))


def panel_png(path: Path, text: str | None, step: str = "") -> None:
    """The panel to the right of the square view: title, the current caption, footer."""
    img = Image.new("RGB", (PANEL_W, H), (16, 22, 30))
    d = ImageDraw.Draw(img)
    panel_header(d, "Impedance Atlas", "PICO OS 6 spatial app · PICO Emulator", step)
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


def term_style(line: str) -> tuple[tuple[int, int, int], bool]:
    s = line.strip()
    if s.startswith("=="):
        return (130, 180, 255), True
    if s.startswith("FAIL"):
        return (240, 95, 95), True
    if s.startswith("screenshot"):
        return (115, 130, 146), False
    if s.startswith("("):
        return (225, 180, 90), False
    if s.startswith("All checks passed"):
        return (90, 210, 130), True
    return (205, 213, 222), False


def verifier_panel(path: Path, caption: str, step: str, printed: list[str]) -> None:
    """Caption plus a terminal showing the verifier's command and the newest lines it has printed."""
    img = Image.new("RGB", (PANEL_W, H), (16, 22, 30))
    d = ImageDraw.Draw(img)
    panel_header(d, "Built with AI agents", "Claude Code · PICO CLI · PICO Emulator", step)
    f = font(36, True)
    y = 284
    for ln in wrap(d, caption, f, PANEL_W - 112):
        d.text((56, y), ln, font=f, fill=(240, 244, 248))
        y += 50
    top, bottom, step_y = y + 26, H - 40, 23
    d.rounded_rectangle([40, top, PANEL_W - 40, bottom], radius=14, fill=(9, 12, 17), outline=(44, 56, 70), width=2)
    m, mb = mono(17), mono(17, True)
    x0, right = 60, PANEL_W - 60
    y = top + 16
    d.text((x0, y), "> python tools/emulator_e2e.py", font=mb, fill=(235, 240, 245))
    y += step_y + 8
    rows = (bottom - 12 - y) // step_y
    for line in printed[-rows:] if rows > 0 else []:
        color, bold = term_style(line)
        s = line.rstrip()
        body = s.lstrip()
        if body.startswith("PASS "):
            x = x0 + d.textlength(s[: len(s) - len(body)], font=m)
            d.text((x, y), "PASS", font=mb, fill=(90, 210, 130))
            x += d.textlength("PASS ", font=mb)
            d.text((x, y), fit(d, body[5:], m, right - x), font=m, fill=color)
        else:
            f2 = mb if bold else m
            d.text((x0, y), fit(d, s, f2, right - x0), font=f2, fill=color)
        y += step_y
    img.save(path)


def duration(path: Path) -> float:
    r = subprocess.run([FFMPEG, "-i", str(path)], capture_output=True, text=True, errors="replace")
    m = re.search(r"Duration: (\d+):(\d+):([\d.]+)", r.stderr)
    return int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))


def ff(*args: str) -> None:
    subprocess.run([FFMPEG, "-y", "-loglevel", "error", *args], check=True)


def app_segment(work: Path) -> Path:
    """Square headset view on the left, caption panel on the right."""
    raw = VID / "raw-demo.mp4"
    marks = json.loads((VID / "raw-demo-marks.json").read_text(encoding="utf-8"))
    total = duration(raw)
    caps = captions()
    panel_png(work / "panel-base.png", None)
    inputs = ["-i", str(raw), "-i", str(work / "panel-base.png")]
    chain = ("[0:v]scale=1080:1080,setsar=1,fps=30,pad=1920:1080:0:0:color=0x10161e[v0];"
             "[v0][1:v]overlay=1080:0[v1]")
    last, n = "v1", 2
    shown = [m for m in marks if m["key"] in caps]
    for i, m in enumerate(marks):
        text = caps.get(m["key"])
        if not text:
            continue
        start = m["t"] + LAG
        later = [mm for mm in marks[i + 1:] if mm["key"] != "end"]  # the last caption runs to the end
        end = (later[0]["t"] + LAG) if later else total
        end = min(max(end, start + 2.5), total)
        png = work / f"panel-{n:02d}-{m['key']}.png"
        panel_png(png, text, f"{shown.index(m) + 1} / {len(shown)}")
        inputs += ["-i", str(png)]
        chain += f";[{last}][{n}:v]overlay=1080:0:enable='between(t,{start:.2f},{end:.2f})'[v{n}]"
        last = f"v{n}"
        n += 1
    out = work / "main.mp4"
    ff(*inputs, "-filter_complex", chain, "-map", f"[{last}]", *ENCODE, str(out))
    return out


def fix_segment(work: Path) -> Path:
    """The agent's screenshot of build 1, then the fixed build beside it."""
    iw, ih, top = 864, 486, 262
    xs = (72, W - 72 - iw)
    shots = [Image.open(MEDIA / name).convert("RGB").resize((iw, ih), Image.LANCZOS)
             for name in ("agent-fix-before.jpg", "agent-fix-after.jpg")]
    labels = ("Build 1, as the agent saw it", "After its fixes")
    frames = []
    for k in (1, 2):
        img = background()
        d = ImageDraw.Draw(img)
        d.text((72, 70), "HOW IT WAS BUILT", font=font(26, True), fill=(110, 170, 255))
        d.text((72, 112), "Claude Code built the app, looking at every build on the emulator.",
               font=font(48, True), fill=(255, 255, 255))
        for i in range(2):
            box = [xs[i] - 2, top - 2, xs[i] + iw + 1, top + ih + 1]
            if i < k:
                img.paste(shots[i], (xs[i], top))
                d.rectangle(box, outline=(60, 74, 90), width=2)
                d.text((xs[i], top + ih + 22), labels[i], font=font(32, True), fill=(225, 232, 240))
            else:
                d.rectangle(box, fill=(20, 27, 36), outline=(45, 56, 70), width=2)
        y = 856
        for ln in wrap(d, "It took spatial screenshots with the PICO CLI, saw near-black steel and a bearing spot "
                          "hidden behind a stiffener, and fixed both.", font(40), W - 144):
            d.text((72, y), ln, font=font(40), fill=(220, 230, 240))
            y += 56
        frames.append(work / f"agent-fix-{k}.png")
        img.save(frames[-1])
    out = work / "agent-fix.mp4"
    ff("-loop", "1", "-t", "3.0", "-i", str(frames[0]), "-loop", "1", "-t", "5.6", "-i", str(frames[1]),
       "-filter_complex", "[0:v]fps=30,format=yuv420p,setsar=1[a];[1:v]fps=30,format=yuv420p,setsar=1[b];"
       "[a][b]xfade=transition=fade:duration=0.6:offset=2.4,fade=t=in:st=0:d=0.5[v]",
       "-map", "[v]", *ENCODE, str(out))
    return out


def verifier_segment(work: Path) -> Path:
    """The recorded verifier run, sped up, with the lines it printed appearing in step beside it."""
    raw = VID / "raw-verifier.mp4"
    log = json.loads((VID / "raw-verifier-lines.json").read_text(encoding="utf-8"))
    if log["exit_code"] != 0:
        raise SystemExit("The recorded verifier run did not pass; record it again with tools/record_verifier.py")
    lines = log["lines"]
    start = max(0.0, lines[0]["t"] + LAG - 1.0)
    end = min(duration(raw), lines[-1]["t"] + LAG + 2.0)
    speed = max(1, round((end - start) / 24))
    hold = 2.5  # freeze on the verdict
    seg = (end - start) / speed
    step = f"THE VERIFIER · ONE REAL RUN AT {speed}× SPEED"
    caption = ("The agent's verifier drives the app only through its accessibility actions, and checks every "
               "value against the dataset.")

    # One panel per moment the output changed; lines printed within one frame share a panel.
    events: list[tuple[float, int]] = []
    for i, ln in enumerate(lines):
        t = max(0.0, (ln["t"] + LAG - start) / speed)
        if events and t - events[-1][0] < 1 / FPS:
            events[-1] = (events[-1][0], i + 1)
        else:
            events.append((t, i + 1))
    frames = [(0.0, work / "verifier-000.png")]
    verifier_panel(frames[0][1], caption, step, [])
    for k, (t, count) in enumerate(events, 1):
        png = work / f"verifier-{k:03d}.png"
        verifier_panel(png, caption, step, [ln["line"] for ln in lines[:count]])
        frames.append((t, png))
    lst = work / "verifier-panels.txt"
    body = ""
    for k, (t, png) in enumerate(frames):
        until = frames[k + 1][0] if k + 1 < len(frames) else seg + hold
        body += f"file '{png.as_posix()}'\nduration {max(until - t, 1 / FPS):.3f}\n"
    body += f"file '{frames[-1][1].as_posix()}'\n"  # the concat demuxer needs the last file repeated
    lst.write_text(body, encoding="utf-8")

    out = work / "agent-verifier.mp4"
    ff("-ss", f"{start:.2f}", "-t", f"{end - start:.2f}", "-i", str(raw),
       "-f", "concat", "-safe", "0", "-i", str(lst),
       "-filter_complex",
       f"[0:v]setpts=(PTS-STARTPTS)/{speed},scale=1080:1080,setsar=1,fps=30,"
       f"tpad=stop_mode=clone:stop_duration={hold},format=yuv420p[l];"
       "[1:v]fps=30,format=yuv420p,setsar=1[p];[l][p]hstack=inputs=2,fade=t=in:st=0:d=0.5[v]",
       "-map", "[v]", "-t", f"{seg + hold:.2f}", *ENCODE, str(out))
    return out


def main() -> None:
    work = VID / "build"
    work.mkdir(exist_ok=True)
    card(work / "title.png", "Impedance Atlas",
         ["An impedance spectrum is one 3D curve.", "The classic Bode plots are its shadows."],
         "PICO OS 6 · Kotlin · PICO Spatial SDK 6.2.8 · recorded on the PICO Emulator")
    card(work / "outro.png", "Impedance Atlas",
         ["One real potentiostat measurement: north bearing, month 12.",
          "Every other spectrum is simulated from its fitted circuit.",
          "Built with Claude Code and the PICO CLI; tested by an agent",
          "through the app's accessibility actions."],
         "PICO Build with AI · Android/Kotlin track")
    for name, secs in (("title", 4), ("outro", 7)):
        ff("-loop", "1", "-i", str(work / f"{name}.png"), "-t", str(secs),
           "-vf", "fade=t=in:st=0:d=0.6,format=yuv420p,setsar=1", *ENCODE, str(work / f"{name}.mp4"))

    parts = [work / "title.mp4", app_segment(work), fix_segment(work), verifier_segment(work), work / "outro.mp4"]
    lst = work / "concat.txt"
    lst.write_text("".join(f"file '{p.as_posix()}'\n" for p in parts), encoding="utf-8")
    out = VID / "impedance-atlas-demo.mp4"
    ff("-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy", str(out))
    print(f"wrote {out} ({duration(out):.1f} s, {out.stat().st_size / 1e6:.1f} MB)")
    for p in parts:
        print(f"  {p.name}: {duration(p):.1f} s")


if __name__ == "__main__":
    main()
