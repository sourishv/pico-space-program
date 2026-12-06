<!-- pico-cli:plugin-context:pico-spatial-agentic-tools:start -->
@./PICO-SPATIAL-AGENTIC-TOOLS.AGENTS.md
<!-- pico-cli:plugin-context:pico-spatial-agentic-tools:end -->

# Impedance Atlas: PICO "Build with AI" entry
Read @PLAN.md first (local only, gitignored: it holds personal notes): goal, prize targets, judging, milestones and to-dos. Deadline 2027-02-01 12:00 PT.
- Zero-cost rule: no paid services, hardware or APIs. The owner has no PICO headset or PalmSens; everything runs on the PICO Emulator.
- `eis-assets/`: Python pipeline producing the dataset JSON and GLB models (`eis-assets\.venv\Scripts\python eis-assets\build_assets.py`). Only the bearing_n month-12 spectrum is real. Keep the "simulated" disclosure in the app and the video.
- `app/`: PICO Spatial SDK 6.2.8 project (volumetric template). Gradle needs a JDK 21 in JAVA_HOME (on the laptop: `C:\Program Files\Android\Android Studio1\jbr`; on the build PC: `C:\Program Files\Android\Android Studio\jbr`). The app packages `eis-assets/out` as its assets.
- Build: `cd app; .\gradlew assembleDebug`. Emulator: `pico-cli emulator start --avd ImpedanceAtlas_Emu` (~2 min), then
  `pico-cli app install app\build\outputs\apk\debug\app-debug.apk` and `pico-cli app launch com.sourishv.impedanceatlas`.
- Check every change on the emulator: `python tools\emulator_e2e.py --build` (drives the app through accessibility actions,
  checks values against the dataset, screenshots in `setup-logs\e2e\`). Look at the screenshots too: the test can't see colour or layout.
- Spatial screenshots: `pico-cli capture screenshot --spatial --size 1920x1080 --out <png>`; get closer with
  `pico-cli camera move --text "move forward 0.9 meters" --screenshot <png>` (then `pico-cli camera reset`).
- Material and vertex colours are linear: convert sRGB with `srgb()` (scene/Materials.kt). SpatialUI only (no Material/Material3).
