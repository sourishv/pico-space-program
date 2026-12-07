"""Speak the demo video's narration with Kokoro, a free, open (Apache 2.0) text-to-speech model that runs
locally: no account, no API, no cost. Writes one WAV per part of the story and their lengths, which
tools/record_demo.py uses to hold each shot long enough and tools/make_video.py uses to lay the voice in.

    tools\\.venv\\Scripts\\python tools\\make_narration.py
    (setup: tools\\.venv\\Scripts\\pip install kokoro-onnx soundfile, then download kokoro-v1.0.onnx and
     voices-v1.0.bin from https://github.com/thewh1teagle/kokoro-onnx/releases/tag/model-files-v1.0
     into tools/tts/)

Output: setup-logs/video/narration/<part>.wav + narration.json ({part: seconds})
"""
from __future__ import annotations

import json

import numpy as np
import soundfile as sf
from kokoro_onnx import Kokoro

from make_video import ROOT, VID, story

TTS = ROOT / "tools" / "tts"
VOICE, SPEED = "af_heart", 1.0
RATE = 24000  # Kokoro's sample rate


def main() -> None:
    out = VID / "narration"
    out.mkdir(parents=True, exist_ok=True)
    kokoro = Kokoro(str(TTS / "kokoro-v1.0.onnx"), str(TTS / "voices-v1.0.bin"))
    lengths: dict[str, float] = {}
    for key, (_, spoken) in story().items():
        samples, rate = kokoro.create(spoken, voice=VOICE, speed=SPEED, lang="en-us")
        assert rate == RATE, rate
        # Trim the model's leading/trailing near-silence so timings are the voice itself.
        loud = np.flatnonzero(np.abs(samples) > 0.01)
        samples = samples[max(0, loud[0] - 600): loud[-1] + 2400] if loud.size else samples
        sf.write(out / f"{key}.wav", samples, RATE)
        lengths[key] = round(len(samples) / RATE, 2)
        print(f"  {key:10s} {lengths[key]:5.2f} s  {spoken}")
    (out / "narration.json").write_text(json.dumps(lengths, indent=1), encoding="utf-8")
    print(f"total {sum(lengths.values()):.1f} s of narration")


if __name__ == "__main__":
    main()
