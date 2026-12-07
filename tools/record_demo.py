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

    # Hold each shot as long as its narration (tools/make_narration.py) runs, plus a margin for the edit.
    speech = json.loads((out / "narration" / "narration.json").read_text(encoding="utf-8"))

    def hold(key: str, extra: float = 1.5) -> None:
        time.sleep(speech[key] + extra)

    s = Story(a.device)
    print("== fresh start at month 0")
    run(["camera", "reset", "--device", a.device])
    run(["app", "stop", PKG, "--device", a.device])
    try:
        run(["app", "launch", PKG, "--device", a.device])
    except RuntimeError:
        pass
    time.sleep(12)

    # The recorder runs at ~13 fps, so every move on camera is slow and continuous (make_video.py fills in
    # the missing frames); moves between shots happen off camera and the edit dissolves across them.
    print("== recording")
    run(["capture", "record", "start", "--device", a.device, "--session", SESSION, "--out", str(mp4)])
    s.t0 = time.time()
    try:
        s.mark("room")
        time.sleep(1.5)
        # make_video.py finds where this first move starts in the footage to line the marks up with it.
        s.mark("approach")
        s.camera({"kind": "move", "direction": "forward", "distanceMeters": 0.7, "durationMs": 4500})
        time.sleep(max(0.0, speech["room"] - 4.0))
        s.mark("girder")
        hold("girder")
        s.mark("play")
        s.act(text="▶ Play 24 months")
        time.sleep(13)  # Play steps through the 9 inspections
        s.mark("aged")
        hold("aged")
        s.mark("inspect")
        s.month(6)
        s.act(semantic_id="girder.spot.bearing_n")
        hold("inspect", 1.0)
        s.mark("to_spectrum")  # off camera: to a close view of the spectrum, from its left
        s.camera({"kind": "move", "direction": "backward", "distanceMeters": 0.7, "durationMs": 900},
                 {"kind": "in-place", "horizontalDegrees": 46, "verticalDegrees": -3, "durationMs": 900},
                 {"kind": "move", "direction": "forward", "distanceMeters": 1.25, "durationMs": 900},
                 {"kind": "move", "direction": "left", "distanceMeters": 0.12, "durationMs": 600})
        time.sleep(1.0)
        s.mark("spectrum")
        hold("spectrum")
        s.mark("walk")  # walk past the curve: one slow sideways move, so parallax shows its depth
        s.camera({"kind": "move", "direction": "right", "distanceMeters": 0.42,
                  "durationMs": int(max(7.0, speech["walk"]) * 1000)})
        time.sleep(1.5)
        s.mark("month18")
        s.act(text="Later ▶")
        # Step back to bring the report panel (the failed reading) into view.
        s.camera({"kind": "move", "direction": "backward", "distanceMeters": 0.4, "durationMs": 3000})
        hold("month18")
        s.mark("landscape")
        s.act(text="24-month landscape")
        hold("landscape", 4.0)
        s.mark("end")
        time.sleep(1)
    finally:
        run(["capture", "record", "stop", "--session", SESSION], timeout=300)
        run(["camera", "reset", "--device", a.device])
    (out / "raw-demo-marks.json").write_text(json.dumps(s.marks, indent=1), encoding="utf-8")
    print(f"wrote {mp4} ({mp4.stat().st_size / 1e6:.1f} MB) and raw-demo-marks.json")


if __name__ == "__main__":
    main()
