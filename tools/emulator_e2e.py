"""End-to-end check of Impedance Atlas on the PICO Emulator, driven only through public accessibility
semantics (pico-cli interact) and checked against eis_dataset.json. Saves a screenshot per step.

    python tools/emulator_e2e.py [--build] [--device emulator-5554] [--out setup-logs/e2e]

Needs: the emulator running (pico-cli emulator start --avd ImpedanceAtlas_Emu), pico-cli on PATH or in
%APPDATA%/npm, and (with --build) JAVA_HOME pointing at a JDK 21 (Android Studio's jbr).
Exit code 0 = every check passed.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PKG = "com.sourishv.impedanceatlas"
APK = ROOT / "app" / "app" / "build" / "outputs" / "apk" / "debug" / "app-debug.apk"
DATASET = ROOT / "eis-assets" / "out" / "eis_dataset.json"


def pico_cli() -> str:
    found = shutil.which("pico-cli") or shutil.which("pico-cli.cmd")
    if found:
        return found
    fallback = Path(os.environ.get("APPDATA", "")) / "npm" / "pico-cli.cmd"
    if fallback.exists():
        return str(fallback)
    sys.exit("pico-cli not found (npm install -g @picoxr/pico-cli@0.7.0)")


PICO = pico_cli()
ENV = dict(os.environ, PICO_CLI_NO_TELEMETRY="1")


def run(args: list[str], timeout: int = 180) -> str:
    r = subprocess.run([PICO, *args], capture_output=True, text=True, encoding="utf-8", errors="replace",
                       timeout=timeout, env=ENV)
    if r.returncode != 0:
        raise RuntimeError(f"pico-cli {' '.join(args)} failed ({r.returncode}): {r.stdout[-400:]} {r.stderr[-400:]}")
    return r.stdout


def format_ohms(ohm: float) -> str:
    """Same rule as data/EisDataset.kt formatOhms()."""
    for scale, unit in ((1e9, "GΩ"), (1e6, "MΩ"), (1e3, "kΩ"), (1.0, "Ω")):
        if ohm >= scale or unit == "Ω":
            v = ohm / scale
            break
    digits = 0 if v >= 100 else (1 if v >= 10 else 2)
    return f"{v:.{digits}f} {unit}"


def format_month(m: float) -> str:
    return str(int(m)) if m == int(m) else f"{m:.1f}"


HEALTH = {"healthy": "Healthy", "caution": "Caution", "fail": "Failed"}


class Session:
    last: "Session | None" = None

    def __init__(self, device: str, out: Path):
        Session.last = self
        self.device = device
        self.out = out
        self.step = 0
        self.failures: list[str] = []
        self.data = json.loads(DATASET.read_text(encoding="utf-8"))
        self.months = self.data["inspections_months"]

    # ---- pico-cli wrappers ---------------------------------------------------------------------
    def query(self, attempts: int = 3) -> dict:
        """Published controls. A busy UI thread can miss the 2 s accessibility-root window; retries are
        logged so a janky build is still visible in the output."""
        for i in range(attempts):
            try:
                return json.loads(run(["interact", "query", "--package", PKG, "--device", self.device, "--format", "json"]))
            except RuntimeError as e:
                if "TARGET_ROOT_TIMEOUT" not in str(e) or i == attempts - 1:
                    raise
                print(f"   (accessibility root busy, retry {i + 1})")
                time.sleep(1.0)
        raise AssertionError("unreachable")

    def act(self, *, text: str | None = None, semantic_id: str | None = None, action: str = "click",
            arguments: dict | None = None) -> None:
        args = ["interact", "act", "--package", PKG, "--device", self.device, "--action", action, "--compact"]
        args += ["--text", text] if text else ["--semantic-id", semantic_id]
        if arguments is not None:
            args += ["--arguments", json.dumps(arguments)]
        res = json.loads(run(args))
        if not res.get("performed"):
            raise RuntimeError(f"action not performed: {text or semantic_id} {action}: {res}")

    def shot(self, name: str, camera: str | None = None) -> None:
        """Screenshot from the default viewpoint, or after a natural-language camera move (then reset)."""
        self.step += 1
        path = self.out / f"{self.step:02d}-{name}.png"
        if path.exists():
            path.unlink()
        if camera:
            run(["camera", "move", "--device", self.device, "--text", camera, "--screenshot", str(path),
                 "--format", "plain"], timeout=300)
            run(["camera", "reset", "--device", self.device])
        else:
            run(["capture", "screenshot", "--device", self.device, "--spatial", "--size", "1920x1080",
                 "--out", str(path)])
        print(f"   screenshot {path.relative_to(ROOT)}")

    # ---- checks ----------------------------------------------------------------------------------
    def control(self, q: dict, *, semantic_id: str | None = None, name: str | None = None) -> dict | None:
        for c in q.get("controls", []):
            if (semantic_id and c.get("semanticId") == semantic_id) or (name and c.get("name") == name):
                return c
        return None

    def check(self, ok: bool, what: str) -> None:
        print(("  PASS " if ok else "  FAIL ") + what)
        if not ok:
            self.failures.append(what)

    def expect_spot_values(self, month_index: int) -> None:
        q = self.query()
        month = format_month(self.months[month_index])
        for loc in self.data["locations"]:
            run_ = loc["runs"][month_index]
            want = f"{HEALTH[run_['health']]}: {format_ohms(run_['z_mag_lowest_f_ohm'])} at 0.1 Hz, month {month}"
            c = self.control(q, semantic_id=f"girder.spot.{loc['id']}")
            got = (c or {}).get("value")
            self.check(got == want, f"girder.spot.{loc['id']} = {want!r}" + ("" if got == want else f" (got {got!r})"))

    def set_month(self, month_index: int) -> None:
        last = len(self.months) - 1
        self.act(text="Inspection month", action="set_progress",
                 arguments={"android.view.accessibility.action.ARGUMENT_PROGRESS_VALUE": month_index / last})
        time.sleep(1.5)

    def wait_for(self, predicate, what: str, timeout_s: float = 20) -> None:
        end = time.time() + timeout_s
        while time.time() < end:
            try:
                if predicate(self.query()):
                    self.check(True, what)
                    return
            except Exception:
                pass
            time.sleep(1.0)
        self.check(False, what)


def adb() -> str:
    found = shutil.which("adb")
    if found:
        return found
    for root in (os.environ.get("ANDROID_HOME"), os.environ.get("ANDROID_SDK_ROOT"),
                 str(Path(os.environ.get("LOCALAPPDATA", "")) / "Android" / "Sdk")):
        if root and (Path(root) / "platform-tools" / "adb.exe").exists():
            return str(Path(root) / "platform-tools" / "adb.exe")
    sys.exit("adb not found (Android SDK platform-tools)")


def crash_log(device: str, *args: str) -> str:
    r = subprocess.run([adb(), "-s", device, "logcat", "-b", "crash", *args], capture_output=True,
                       text=True, encoding="utf-8", errors="replace")
    return r.stdout


def crashes(device: str) -> list[str]:
    """'Process: <package>' lines of FATAL EXCEPTION blocks in the crash buffer (cleared at start)."""
    return [ln.strip() for ln in crash_log(device, "-d").splitlines() if f"Process: {PKG}" in ln]


def main() -> Session:
    ap = argparse.ArgumentParser()
    ap.add_argument("--build", action="store_true", help="assembleDebug before installing")
    ap.add_argument("--device", default="emulator-5554")
    ap.add_argument("--out", default=str(ROOT / "setup-logs" / "e2e"))
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)

    if a.build:
        gradlew = ROOT / "app" / ("gradlew.bat" if os.name == "nt" else "gradlew")
        print("== build")
        subprocess.run([str(gradlew), "assembleDebug", "-q"], cwd=ROOT / "app", check=True)

    s = Session(a.device, out)
    print("== install + launch")
    crash_log(a.device, "-c")
    run(["camera", "reset", "--device", a.device])
    run(["app", "stop", PKG, "--device", a.device])
    run(["app", "install", str(APK), "--device", a.device], timeout=300)
    try:
        run(["app", "launch", PKG, "--device", a.device])
    except RuntimeError as e:  # the spatial shell can take a moment to create the process
        print(f"   (launch reported: {str(e)[:160]})")
    s.wait_for(lambda q: s.control(q, semantic_id="girder.spot.bearing_n") is not None,
               "girder volume published its 8 inspection spots", timeout_s=40)
    s.shot("girder-month-0", camera="move forward 0.9 meters")

    print("== month 0: every spot healthy")
    s.expect_spot_values(0)

    print("== month 12 (slider via accessibility)")
    s.set_month(6)
    s.expect_spot_values(6)
    s.shot("girder-month-12", camera="move forward 0.9 meters")

    print("== inspect the north bearing (the real measurement)")
    s.act(semantic_id="girder.spot.bearing_n", action="click")
    loc = next(l for l in s.data["locations"] if l["id"] == "bearing_n")
    r12 = loc["runs"][6]
    want = f"Bearing area (north), month 12: {HEALTH[r12['health']]}, {format_ohms(r12['z_mag_lowest_f_ohm'])} at 0.1 Hz. Spectrum curve."
    s.wait_for(lambda q: (s.control(q, semantic_id="spectrum.plot") or {}).get("value") == want,
               f"spectrum.plot = {want!r}")
    s.wait_for(lambda q: any(c.get("name", "").startswith("★ REAL MEASUREMENT") or c.get("name") == "Real measurement"
                             for c in q.get("content", []) + q.get("controls", [])),
               "report shows the REAL MEASUREMENT badge")
    s.shot("spectrum-bearing-n-month-12", camera="turn right 38 degrees, then move forward 1.1 meters")

    print("== landscape view")
    s.act(text="24-month landscape")
    s.wait_for(lambda q: (s.control(q, semantic_id="spectrum.plot") or {}).get("value", "").endswith("24-month landscape."),
               "spectrum.plot switched to the 24-month landscape")
    s.shot("landscape-bearing-n", camera="turn right 38 degrees, then move forward 1.1 meters")
    s.act(text="Spectrum curve")

    def plot_starts(prefix: str):
        return lambda q: (s.control(q, semantic_id="spectrum.plot") or {}).get("value", "").startswith(prefix)

    print("== Later -> month 18")
    s.act(text="Later ▶")
    r18 = loc["runs"][7]
    s.wait_for(plot_starts(f"Bearing area (north), month 18: {HEALTH[r18['health']]}"),
               f"month 18 is {HEALTH[r18['health']]}")

    print("== Earlier -> back to month 12 (a health colour coming back into use)")
    s.act(text="◀ Earlier")
    s.wait_for(plot_starts(f"Bearing area (north), month 12: {HEALTH[r12['health']]}"),
               f"back at month 12, {HEALTH[r12['health']]} again")
    s.expect_spot_values(6)

    print("== plot rotation actions")
    for act in ("Turn left", "Turn right", "Reset view"):
        s.act(semantic_id="spectrum.plot", action=act.lower().replace(" ", "_"))
    s.check(True, "turn_left / turn_right / reset_view performed")

    print("== play 24 months from month 0")
    s.set_month(0)
    s.act(text="▶ Play 24 months")
    time.sleep(4.5)
    q = s.query()
    st = (s.control(q, name="Inspection month") or {}).get("state", [])
    pct = int(st[0].split()[0]) if st and st[0].split()[0].isdigit() else 0
    s.check(pct > 0, f"Play advanced the month slider (now {pct} %)")
    s.shot("playing", camera="move forward 0.9 meters")
    time.sleep(10)  # let Play reach month 24, through every health change
    s.wait_for(lambda q: (s.control(q, name="Inspection month") or {}).get("state", [""])[0].startswith("100"),
               "Play reached month 24")
    s.expect_spot_values(len(s.months) - 1)

    return s


def report(s: Session) -> int:
    crash = crashes(s.device)
    s.check(not crash, "no app crash in the crash log" + (f": {crash[0]}" if crash else ""))
    print()
    if s.failures:
        print(f"{len(s.failures)} check(s) FAILED:")
        for f in s.failures:
            print("  - " + f)
        return 1
    print("All checks passed.")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(line_buffering=True)
    session = None
    try:
        session = main()
    except Exception as e:  # a step could not run: record it, then still check for crashes
        print(f"  FAIL step aborted: {e}")
        session = Session.last
        if session is not None:
            session.failures.append(f"step aborted: {str(e)[:200]}")
    sys.exit(report(session) if session is not None else 2)
