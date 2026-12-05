"""Record the end-to-end verifier running on the PICO Emulator, for the demo video's agent segment.

Starts a pico-cli screen recording, runs tools/emulator_e2e.py (it installs the APK and drives the app only
through its published accessibility actions), and keeps every line the verifier prints with its time from
the start of the recording. tools/make_video.py plays the footage sped up with that output beside it.

    tools\\.venv\\Scripts\\python tools\\record_verifier.py [--device emulator-5554] [--out setup-logs/video]

Writes raw-verifier.mp4 and raw-verifier-lines.json. The exit code is the verifier's.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path

from emulator_e2e import ROOT, run


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--device", default="emulator-5554")
    ap.add_argument("--out", default=str(ROOT / "setup-logs" / "video"))
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    mp4 = out / "raw-verifier.mp4"
    if mp4.exists():
        mp4.unlink()

    session = f"impedance-atlas-verifier-{int(time.time())}"  # a session can own only one recording
    run(["camera", "reset", "--device", a.device])
    run(["capture", "record", "start", "--device", a.device, "--session", session, "--out", str(mp4)])
    t0 = time.time()
    lines: list[dict] = []
    code = 2
    try:
        env = dict(os.environ, PYTHONIOENCODING="utf-8", PICO_CLI_NO_TELEMETRY="1")
        p = subprocess.Popen([sys.executable, "-u", str(ROOT / "tools" / "emulator_e2e.py"), "--device", a.device],
                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8",
                             errors="replace", env=env, cwd=ROOT)
        assert p.stdout is not None
        for ln in p.stdout:
            lines.append({"t": round(time.time() - t0, 2), "line": ln.rstrip("\r\n")})
            print(f"{lines[-1]['t']:6.1f}s  {lines[-1]['line']}")
        code = p.wait()
        time.sleep(2)  # a little footage after the verdict
    finally:
        run(["capture", "record", "stop", "--session", session], timeout=300)
        run(["camera", "reset", "--device", a.device])
    (out / "raw-verifier-lines.json").write_text(
        json.dumps({"exit_code": code, "lines": lines}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"wrote {mp4} ({mp4.stat().st_size / 1e6:.1f} MB) and raw-verifier-lines.json; verifier exit code {code}")
    return code


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", line_buffering=True)
    sys.exit(main())
