"""Turn the raw emulator recordings into the narrated demo video: title card, the app (shots cut from the
recording, joined by dissolves, captions in step with the narration), how the agent built and verified it,
closing card. Uses the ffmpeg bundled with imageio-ffmpeg, Pillow and numpy (all free).

    tools\\.venv\\Scripts\\python tools\\make_video.py
    (setup: py -3 -m venv tools\\.venv && tools\\.venv\\Scripts\\pip install imageio-ffmpeg pillow numpy soundfile)

Input:  setup-logs/video/raw-demo.mp4 + raw-demo-marks.json (from tools/record_demo.py)
        setup-logs/video/narration/*.wav + narration.json (from tools/make_narration.py)
        setup-logs/video/raw-verifier-lines.json + the screenshots it names (from tools/record_verifier.py)
        docs/media/agent-fix-before.jpg + agent-fix-after.jpg (the agent's screenshots of builds 1 and 2)
Output: setup-logs/video/impedance-atlas-demo.mp4
"""
from __future__ import annotations

import hashlib
import json
import math
import re
import subprocess
from pathlib import Path

import imageio_ffmpeg
import numpy as np
import soundfile as sf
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
ENCODE = ["-an", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "medium", "-crf", "18", "-r", str(FPS)]
XFADE = 0.5   # dissolve between shots and parts
GAP = 0.45    # least silence between two narration lines
RATE = 24000  # narration sample rate (make_narration.py)
# The emulator records at ~13 fps, unevenly. Shots with camera motion get the missing frames filled in by
# motion-compensated interpolation; elsewhere repeating frames is invisible.
INTERP = "minterpolate=fps=30:mi_mode=mci:mc_mode=aobmc:me_mode=bidir:vsbmc=1"

# The app shots, in raw-recording time. A time is (mark from record_demo.py, seconds after it): after the mark
# plus the recorder's lag, or with "change", after the first visible change in the footage following the mark
# (a pico-cli interact call takes 1-3 s, varying, before its effect shows). Each shot: where it starts, its
# narration lines (each starts at its time, or GAP after the line before, whichever is later), whether it
# has camera motion, and how long it runs on after its last line.
SHOTS = [
    (("room", 0.2), [("room", ("room", 0.5)), ("girder", ("girder", -3.0))], True, 0.9),
    (("play", -0.6, "change"), [("play", ("play", -0.1, "change")), ("aged", ("aged", -2.4))], False, 0.9),
    (("inspect", -0.5, "change"), [("inspect", ("inspect", -0.2, "change"))], False, 0.9),
    (("spectrum", 0.3), [("spectrum", ("spectrum", 0.5)), ("walk", ("walk", 0.0))], True, 0.8),
    (("month18", -0.4, "change"), [("month18", ("month18", -0.1, "change"))], True, 1.0),
    (("landscape", -0.5, "change"), [("landscape", ("landscape", 0.0, "change"))], False, 2.5),
]
CAPTIONED = [key for _, lines, _, _ in SHOTS for key, _ in lines]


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


def spoken_ohms(v: float) -> str:
    """ohms() for the narrator: 659 kΩ -> '659 kilo-ohms'."""
    num, unit = ohms(v).split()
    num = num[:-2] if num.endswith(".0") else num
    return f"{num} {dict(GΩ='giga-ohms', MΩ='mega-ohms', kΩ='kilo-ohms', Ω='ohms')[unit]}"


def story() -> dict[str, tuple[str, str]]:
    """Each part of the video: (on-screen caption, what the narrator says). Kept in step on purpose, so the
    captions are also subtitles. The spoken text spells out what a text-to-speech voice would misread."""
    data = json.loads((ROOT / "eis-assets" / "out" / "eis_dataset.json").read_text(encoding="utf-8"))
    bn = next(l for l in data["locations"] if l["id"] == "bearing_n")["runs"]
    m12, m18 = bn[6]["z_mag_lowest_f_ohm"], bn[7]["z_mag_lowest_f_ohm"]
    n_meas = len(data["measured"]["frequency_hz"])
    return {
        "title": ("",
                  "Impedance Atlas. An impedance spectrum is one three-D curve, and the classic Bodie plots are "
                  "its shadows."),
        "room": ("A 1.2 m steel girder at true scale in your room. Impedance spectroscopy (EIS) inspects its "
                 "coating at 8 spots.",
                 "A one point two metre steel girder sits at true scale in your room. Impedance spectroscopy "
                 "inspects its coating at eight spots."),
        "girder": ("Each spot glows with its coating health, from |Z| at 0.1 Hz: green ≥ 10 MΩ, red < 100 kΩ.",
                   "Each spot glows with its coating health, read at a tenth of a hertz. Green is above ten "
                   "mega-ohms. Red is below a hundred kilo-ohms."),
        "play": ("Play 24 months. The coating ages: the drip edge fails first, then the bearings.",
                 "Play twenty-four months, and the coating ages. The drip edge fails first, then the bearings."),
        "aged": ("Month 24. Rust has spread where the coating failed.",
                 "By month twenty-four, rust has spread wherever the coating failed."),
        "inspect": (f"Back at month 12, tap the north bearing. Its spectrum is a real potentiostat measurement "
                    f"({ohms(m12)} at 0.1 Hz).",
                    f"Back at month twelve, tap the north bearing. Its spectrum is a real potentiostat "
                    f"measurement: {spoken_ohms(m12)}."),
        "spectrum": ("One spectrum is one 3D curve: frequency, |Z| and phase. The Bode plots are its shadows on "
                     "the wall and the floor.",
                     "Here, one spectrum is one curve through frequency, impedance and phase. The Bodie plots "
                     "are its shadows, on the wall and on the floor."),
        "walk": (f"Walk past it: it holds its shape in space. The white beads are the {n_meas} measured points, "
                 f"sitting on the fitted circuit.",
                 f"Walk past it, and it holds its shape in space. The white beads are the {n_meas} measured "
                 f"points, sitting on the fitted circuit."),
        "month18": (f"Month 18: the bearing has failed ({ohms(m18)} at 0.1 Hz).",
                    f"Step forward to month eighteen. The bearing has failed: {spoken_ohms(m18)}."),
        "landscape": ("All 24 months as one landscape: |Z| over frequency and time, coloured by phase.",
                      "And here are all twenty-four months as one landscape, coloured by phase."),
        "fix": ("It took spatial screenshots with the PICO CLI, saw near-black steel and a bearing spot hidden "
                "behind a stiffener, and fixed both.",
                "Claude Code built this app, and checked every build on the emulator with spatial screenshots "
                "from the Pico C L I. In build one, it saw near-black steel and a hidden bearing spot, and fixed "
                "both."),
        "verifier": ("The agent's verifier drives the app only through its accessibility actions, and checks "
                     "every value against the dataset.",
                     "Its verifier drives the app only through accessibility actions, and checks every value "
                     "against the dataset. This is one real run, sped up."),
        "outro": ("",
                  "One spectrum is a real measurement. Every other spectrum is simulated from its fitted "
                  "circuit. Built with Claude Code and the Pico C L I."),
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


def gray_frames(path: Path, start: float, length: float, fps: int = 10) -> np.ndarray:
    r = subprocess.run([FFMPEG, "-loglevel", "error", "-ss", f"{start:.2f}", "-t", f"{length:.2f}", "-i", str(path),
                        "-vf", f"fps={fps},scale=216:216,format=gray", "-f", "rawvideo", "-"],
                       capture_output=True, check=True)
    return np.frombuffer(r.stdout, np.uint8).reshape(-1, 216, 216).astype(np.float32)


def recorder_lag(raw: Path, marks: dict[str, float]) -> float:
    """Seconds the footage runs behind the marks: where the first camera move (mark 'approach') starts."""
    start = marks["approach"]
    a = gray_frames(raw, start, 15)
    moving = np.flatnonzero(np.abs(np.diff(a, axis=0)).mean(axis=(1, 2)) > 1.0)
    if not moving.size:
        raise SystemExit("could not find the first camera move in raw-demo.mp4")
    return round(moving[0] / 10, 2)


def first_change(raw: Path, start: float, within: float = 8.0) -> float:
    """Raw time of the first visible change in a still view after start (an action's effect showing)."""
    a = gray_frames(raw, start, within)
    changed = np.flatnonzero(np.abs(np.diff(a, axis=0)).max(axis=(1, 2)) > 40)
    if not changed.size:
        raise SystemExit(f"no change in raw-demo.mp4 within {within} s of {start:.1f} s")
    return start + (changed[0] + 1) / 10


Part = tuple[Path, float, list[tuple[str, float]]]  # clip, its length, (narration, start within the clip)


def app_shots(work: Path, speech: dict[str, float], caps: dict[str, str]) -> list[Part]:
    raw = VID / "raw-demo.mp4"
    marks = {m["key"]: m["t"] for m in json.loads((VID / "raw-demo-marks.json").read_text(encoding="utf-8"))}
    lag = recorder_lag(raw, marks)
    print(f"  recorder lag {lag:.2f} s")
    total = duration(raw)
    changes: dict[str, float] = {}

    def at(ref: tuple) -> float:
        if len(ref) == 3:  # after the action's first visible effect
            if ref[0] not in changes:
                changes[ref[0]] = first_change(raw, marks[ref[0]] + lag)
                print(f"  {ref[0]}: first change {changes[ref[0]] - marks[ref[0]] - lag:.1f} s after its mark")
            return changes[ref[0]] + ref[1]
        return marks[ref[0]] + lag + ref[1]

    parts: list[Part] = []
    for n, (start_ref, lines, moving, run_on) in enumerate(SHOTS):
        t0 = at(start_ref)
        placed, end = [], t0
        for key, ref in lines:
            t = max(at(ref), end + GAP if placed else at(ref))
            placed.append((key, t - t0))
            end = t + speech[key]
        length = end + run_on - t0
        if t0 + length > total:
            print(f"  shot {n}: footage ends {t0 + length - total:.1f} s early; holding its last frame")
        pngs = []
        for key, _ in placed:
            pngs.append(work / f"panel-{key}.png")
            panel_png(pngs[-1], caps[key], f"{CAPTIONED.index(key) + 1} / {len(CAPTIONED)}")
        inputs = ["-ss", f"{t0:.2f}", "-t", f"{length + 1:.2f}", "-i", str(raw)]
        for png in pngs:
            inputs += ["-i", str(png)]
        chain = (f"[0:v]scale=1080:1080,setsar=1,{INTERP if moving else f'fps={FPS}'},"
                 f"tpad=stop_mode=clone:stop_duration=3,trim=duration={length:.2f},setpts=PTS-STARTPTS,"
                 f"pad={W}:{H}:0:0:color=0x10161e[v0]")
        last = "v0"
        for i, (key, t) in enumerate(placed, 1):
            when = "" if i == 1 else f":enable='gte(t,{max(0.0, t - 0.2):.2f})'"
            chain += f";[{last}][{i}:v]overlay=1080:0{when}[v{i}]"
            last = f"v{i}"
        out = work / f"shot-{n}.mp4"
        # Re-encode only when something that goes into the shot changed (interpolation is slow).
        key = json.dumps([inputs, chain, ENCODE, raw.stat().st_mtime, [hashlib.sha1(png.read_bytes()).hexdigest() for png in pngs]])
        stamp = out.with_suffix(".key")
        if not (out.exists() and stamp.exists() and stamp.read_text(encoding="utf-8") == key):
            ff(*inputs, "-filter_complex", chain, "-map", f"[{last}]", *ENCODE, str(out))
            stamp.write_text(key, encoding="utf-8")
        parts.append((out, length, placed))
        print(f"  shot {n}: raw {t0:6.1f}-{t0 + length:6.1f} s ({length:4.1f} s), "
              + ", ".join(f"{k}@{t:.1f}" for k, t in placed))
    return parts


def still_part(work: Path, name: str, frames: list[tuple[Path, float]], length: float) -> Path:
    """A clip from stills: each frame dissolves in at its time."""
    inputs: list[str] = []
    for png, _ in frames:
        inputs += ["-loop", "1", "-t", f"{length:.2f}", "-i", str(png)]
    chain = f"[0:v]fps={FPS},format=yuv420p,setsar=1[s0]"
    for i, (_, t) in enumerate(frames[1:], 1):
        chain += (f";[{i}:v]fps={FPS},format=yuv420p,setsar=1[i{i}];"
                  f"[s{i - 1}][i{i}]xfade=transition=fade:duration=0.6:offset={t:.2f}[s{i}]")
    out = work / f"{name}.mp4"
    ff(*inputs, "-filter_complex", chain, "-map", f"[s{len(frames) - 1}]", "-t", f"{length:.2f}",
       *ENCODE, str(out))
    return out


def fix_part(work: Path, speech: dict[str, float], caps: dict[str, str]) -> Part:
    """The agent's screenshot of build 1; the fixed build fades in beside it as the narration says so."""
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
        for i in range(k):
            img.paste(shots[i], (xs[i], top))
            d.rectangle([xs[i] - 2, top - 2, xs[i] + iw + 1, top + ih + 1], outline=(60, 74, 90), width=2)
            d.text((xs[i], top + ih + 22), labels[i], font=font(32, True), fill=(225, 232, 240))
        y = 856
        for ln in wrap(d, caps["fix"], font(40), W - 144):
            d.text((72, y), ln, font=font(40), fill=(220, 230, 240))
            y += 56
        frames.append(work / f"agent-fix-{k}.png")
        img.save(frames[-1])
    lead = 0.6
    length = lead + speech["fix"] + 2.4
    after = lead + speech["fix"] - 1.8  # about when the narration reaches "and fixed both"
    return still_part(work, "agent-fix", [(frames[0], 0.0), (frames[1], after)], length), length, [("fix", lead)]


def gallery_png(path: Path, shot: Path | None) -> None:
    """The left pane of the verifier part: the newest screenshot the verifier took, as it saved it."""
    img = Image.new("RGB", (H, H), (12, 17, 24))
    d = ImageDraw.Draw(img)
    d.text((60, 120), "WHAT THE VERIFIER SAW", font=font(26, True), fill=(110, 170, 255))
    if shot is None:
        d.text((H // 2, H // 2), "installing and launching the app…", font=font(34), fill=(130, 145, 160),
               anchor="mm")
    else:
        sw = H - 120
        pic = Image.open(shot).convert("RGB")
        pic = pic.resize((sw, round(pic.height * sw / pic.width)), Image.LANCZOS)
        top = (H - pic.height) // 2
        img.paste(pic, (60, top))
        d.rectangle([58, top - 2, 60 + sw + 1, top + pic.height + 1], outline=(60, 74, 90), width=2)
        d.text((60, top + pic.height + 24), "screenshot " + shot.name, font=mono(24), fill=(150, 165, 180))
    img.save(path)


def verifier_part(work: Path, speech: dict[str, float], caps: dict[str, str]) -> Part:
    """One real verifier run, sped up: its output beside the screenshots it took along the way."""
    log = json.loads((VID / "raw-verifier-lines.json").read_text(encoding="utf-8"))
    if log["exit_code"] != 0:
        raise SystemExit("The recorded verifier run did not pass; record it again with tools/record_verifier.py")
    lines = log["lines"]
    t_first, t_last = lines[0]["t"], lines[-1]["t"]
    lead, hold = 0.6, 2.5
    speed = math.ceil((t_last - t_first) / max(15.0, speech["verifier"] + 4))
    run_len = (t_last - t_first) / speed
    length = lead + run_len + hold
    step = f"THE VERIFIER · ONE REAL RUN AT {speed}× SPEED"

    events: list[tuple[float, int, Path | None]] = []  # (time in the clip, lines printed, newest screenshot)
    shot: Path | None = None
    for i, ln in enumerate(lines):
        m = re.match(r"\s*screenshot (\S+\.png)", ln["line"])
        if m:
            shot = ROOT / m.group(1).replace("\\", "/")
        t = lead + (ln["t"] - t_first) / speed
        if events and t - events[-1][0] < 1 / FPS:
            events[-1] = (events[-1][0], i + 1, shot)
        else:
            events.append((t, i + 1, shot))
    events.insert(0, (0.0, 0, None))

    # Left: each new screenshot dissolves in. Right: the terminal, a new frame whenever a line is printed.
    gallery: list[tuple[Path, float]] = []
    seen: list[Path | None] = []
    for t, _, shot in events:
        if not seen or shot != seen[-1]:
            seen.append(shot)
            gallery.append((work / f"verifier-left-{len(gallery):02d}.png", max(0.0, t - 0.3)))
            gallery_png(gallery[-1][0], shot)
    left = still_part(work, "verifier-left", gallery, length)

    lst, body = work / "verifier-frames.txt", ""
    for k, (t, count, _) in enumerate(events):
        png = work / f"verifier-right-{k:03d}.png"
        verifier_panel(png, caps["verifier"], step, [ln["line"] for ln in lines[:count]])
        until = events[k + 1][0] if k + 1 < len(events) else length
        body += f"file '{png.as_posix()}'\nduration {max(until - t, 1 / FPS):.3f}\n"
    body += f"file '{png.as_posix()}'\n"  # the concat demuxer needs the last file repeated
    lst.write_text(body, encoding="utf-8")
    out = work / "agent-verifier.mp4"
    ff("-i", str(left), "-f", "concat", "-safe", "0", "-i", str(lst), "-filter_complex",
       f"[1:v]fps={FPS},format=yuv420p,setsar=1[r];[0:v][r]hstack=inputs=2[v]", "-map", "[v]",
       "-t", f"{length:.2f}", *ENCODE, str(out))
    return out, length, [("verifier", lead)]


def card_part(work: Path, name: str, title: str, lines: list[str], small: str, speech: dict[str, float],
              lead: float, run_on: float, least: float = 0.0) -> Part:
    card(work / f"{name}.png", title, lines, small)
    length = max(least, lead + speech[name] + run_on)
    return still_part(work, name, [(work / f"{name}.png", 0.0)], length), length, [(name, lead)]


def main() -> None:
    work = VID / "build"
    work.mkdir(exist_ok=True)
    speech = json.loads((VID / "narration" / "narration.json").read_text(encoding="utf-8"))
    tale = story()
    caps = {k: c for k, (c, _) in tale.items()}
    spoken = {k: s for k, (_, s) in tale.items()}
    stale = [k for k in spoken if not (VID / "narration" / f"{k}.wav").exists() or k not in speech]
    if stale:
        raise SystemExit(f"no narration for {stale}: run tools/make_narration.py")

    parts: list[Part] = [card_part(
        work, "title", "Impedance Atlas",
        ["An impedance spectrum is one 3D curve.", "The classic Bode plots are its shadows."],
        "PICO OS 6 · Kotlin · PICO Spatial SDK 6.2.8 · recorded on the PICO Emulator", speech, 0.7, 1.0, 4.5)]
    parts += app_shots(work, speech, caps)
    parts.append(fix_part(work, speech, caps))
    parts.append(verifier_part(work, speech, caps))
    parts.append(card_part(
        work, "outro", "Impedance Atlas",
        ["One real potentiostat measurement: north bearing, month 12.",
         "Every other spectrum is simulated from its fitted circuit.",
         "Built with Claude Code and the PICO CLI; tested by an agent",
         "through the app's accessibility actions."],
        "PICO Build with AI · Android/Kotlin track · narration: synthetic voice (Kokoro TTS)",
        speech, 0.6, 2.6))

    # Join the parts with dissolves; each part starts XFADE before the previous one ends.
    starts, t = [], 0.0
    for _, length, _ in parts:
        starts.append(t)
        t += length - XFADE
    total = t + XFADE
    inputs, chain = [], ""
    for i, (clip, _, _) in enumerate(parts):
        inputs += ["-i", str(clip)]
    last = "0:v"
    for i in range(1, len(parts)):
        chain += f"[{last}][{i}:v]xfade=transition=fade:duration={XFADE}:offset={starts[i]:.3f}[x{i}];"
        last = f"x{i}"
    chain = chain.rstrip(";")

    # The narration track: every line at its place, then loudness-normalised in the final encode.
    voice = np.zeros(int((total + 1) * RATE), np.float32)
    for (_, _, lines), start in zip(parts, starts):
        for key, at in lines:
            s, rate = sf.read(VID / "narration" / f"{key}.wav", dtype="float32")
            assert rate == RATE
            i = int((start + at) * RATE)
            voice[i:i + len(s)] += s[: len(voice) - i]
    wav = work / "narration-track.wav"
    sf.write(wav, voice, RATE)

    out = VID / "impedance-atlas-demo.mp4"
    ff(*inputs, "-i", str(wav), "-filter_complex", chain, "-map", f"[{last}]", "-map", f"{len(parts)}:a",
       "-af", "loudnorm=I=-16:TP=-1.5:LRA=11,aresample=48000",
       "-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "medium", "-crf", "18", "-r", str(FPS),
       "-c:a", "aac", "-b:a", "160k", "-t", f"{total:.2f}", "-movflags", "+faststart", str(out))
    print(f"wrote {out} ({duration(out):.1f} s, {out.stat().st_size / 1e6:.1f} MB)")
    for (clip, length, lines), start in zip(parts, starts):
        print(f"  {start:6.1f} s  {clip.name:20s} {length:5.1f} s  " + ", ".join(k for k, _ in lines))


if __name__ == "__main__":
    main()
