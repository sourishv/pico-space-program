"""Record raw demo footage of Impedance Atlas on the PICO Emulator.

Plays a fixed story through the app's public accessibility actions (pico-cli interact) and emulator
camera moves (pico-cli camera move), while pico-cli records the screen. Writes the MP4 and a JSON of
step timestamps (seconds from the start of the recording) for captioning with tools/make_video.py.

    python tools/record_demo.py [--device emulator-5554] [--out setup-logs/video]
"""
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

from emulator_e2e import PKG, ROOT, run

SESSION = f"impedance-atlas-demo-{int(time.time())}"  # a session can own only one recording


class Story:
    def __init__(self, device: str):
        self.device = device
        self.t0 = 0.0
        self.marks: list[dict] = []

    def mark(self, key: str) -> None:
        self.marks.append({"key": key, "t": round(time.time() - self.t0, 2)})
        print(f"  {self.marks[-1]['t']:6.1f}s  {key}")

    def act(self, *, text: str | None = None, semantic_id: str | None = None, action: str = "click",
            arguments: dict | None = None) -> None:
        args = ["interact", "act", "--package", PKG, "--device", self.device, "--action", action, "--compact"]
        args += ["--text", text] if text else ["--semantic-id", semantic_id]
        if arguments is not None:
            args += ["--arguments", json.dumps(arguments)]
        run(args)

    def camera(self, *steps: dict) -> None:
        """Typed camera plan (moves use the current camera axes); durations make the motion smooth."""
        plan = json.dumps({"version": 1, "steps": list(steps)})
        run(["camera", "move", "--device", self.device, "--intent-json", plan, "--format", "plain", "--ttl", "1800"],
            timeout=300)

    def month(self, index: int) -> None:
        self.act(text="Inspection month", action="set_progress",
                 arguments={"android.view.accessibility.action.ARGUMENT_PROGRESS_VALUE": index / 8})


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--device", default="emulator-5554")
    ap.add_argument("--out", default=str(ROOT / "setup-logs" / "video"))
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    mp4 = out / "raw-demo.mp4"
    if mp4.exists():
        mp4.unlink()

    s = Story(a.device)
    print("== fresh start at month 0")
    run(["camera", "reset", "--device", a.device])
    run(["app", "stop", PKG, "--device", a.device])
    try:
        run(["app", "launch", PKG, "--device", a.device])
    except RuntimeError:
        pass
    time.sleep(12)

    print("== recording")
    run(["capture", "record", "start", "--device", a.device, "--session", SESSION, "--out", str(mp4)])
    s.t0 = time.time()
    try:
        s.mark("room")
        time.sleep(3)
        # The recording's square eye view is wider than a square spatial screenshot: at 0.5 m the girder
        # filled only ~63 % of the frame, and at 0.75 m the piers touched its edges.
        s.camera({"kind": "move", "direction": "forward", "distanceMeters": 0.7, "durationMs": 3000})
        s.mark("girder")
        time.sleep(4)
        s.act(text="▶ Play 24 months")
        s.mark("play")
        time.sleep(12.5)
        s.mark("aged")
        time.sleep(2)
        s.month(6)
        s.mark("month12")
        time.sleep(3)
        s.act(semantic_id="girder.spot.bearing_n")
        s.mark("inspect")
        time.sleep(3)
        # One continuous move to the spectrum volume, which opens to the right of the girder.
        s.camera({"kind": "move", "direction": "backward", "distanceMeters": 0.7, "durationMs": 1800},
                 {"kind": "in-place", "horizontalDegrees": 52, "verticalDegrees": 0, "durationMs": 2200},
                 {"kind": "move", "direction": "forward", "distanceMeters": 0.7, "durationMs": 2200})
        s.mark("spectrum")
        time.sleep(6)
        s.mark("turning")
        for act in ("turn_left", "turn_left", "turn_right", "turn_right", "reset_view"):
            s.act(semantic_id="spectrum.plot", action=act)
            time.sleep(0.9)
        s.act(text="Later ▶")
        s.mark("month18")
        time.sleep(4)
        # The landscape comes last, so its caption never sits over the curve view.
        s.act(text="24-month landscape")
        s.mark("landscape")
        time.sleep(6)
        s.mark("end")
        time.sleep(2)
    finally:
        run(["capture", "record", "stop", "--session", SESSION], timeout=300)
        run(["camera", "reset", "--device", a.device])
    (out / "raw-demo-marks.json").write_text(json.dumps(s.marks, indent=1), encoding="utf-8")
    print(f"wrote {mp4} ({mp4.stat().st_size / 1e6:.1f} MB) and raw-demo-marks.json")


if __name__ == "__main__":
    main()
