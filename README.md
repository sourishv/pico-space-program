# Impedance Atlas

**See a steel coating age, in 3D, from its electrochemical impedance.**
A PICO OS 6 spatial app (Kotlin, PICO Spatial SDK 6.2.8) for the PICO *Build with AI* competition.
**[Watch the 2-minute demo](https://youtu.be/X7m4Vzu5lxo)**, or [run it on the free PICO Emulator](#run-it-on-the-pico-emulator-windows-free).

Electrochemical impedance spectroscopy (EIS) is how corrosion engineers check whether a protective
coating still protects. Each measurement is a spectrum: impedance magnitude and phase over six decades
of frequency. On a flat screen that one spectrum has to be split into three plots (Nyquist, Bode
magnitude, Bode phase) and engineers learn to read them side by side.

In space it is **one curve**. Impedance Atlas draws each spectrum as a 3D curve in
(log frequency, log |Z|, phase) and puts the classic plots where they belong: the **Bode magnitude
plot is the curve's shadow on the back wall, and the Bode phase plot is its shadow on the floor.**
Twenty-four months of inspections become a landscape you can turn in your hands.

![Inspecting the north bearing at month 12: the 3D spectrum with its Bode shadows, the real PalmSens points, and the report](docs/media/spectrum-north-bearing-month-12.jpg)

## What you can do

1. **The girder.** A 1.2 m steel I-girder stands at true scale on two piers in your room, with 8
   glowing inspection spots (bearings, drip edge, weld toe, splice, web, flanges). Spot colour is the
   coating's health from |Z| at 0.1 Hz: green ≥ 10 MΩ, amber, red < 100 kΩ.
2. **Time.** Drag the month slider (or press *Play 24 months*) and watch the coating age: the drip
   edge fails first, then the bearings, while the web and flanges stay healthy. Rust spreads where
   the coating has failed.
3. **Inspect.** Tap a spot. A second volume opens beside the girder with that spot's spectrum:
   every inspection as a thin tube, the selected month as a thick one, the Bode shadows on the walls,
   and a report card (health, |Z| at 0.1 Hz, change since the last inspection, modelled damage, and
   when it crossed or will cross the 100 kΩ failure line, projected only from inspections made so far).
   Drag the plot to turn it.
4. **Landscape.** Switch to *24-month landscape*: |Z| over frequency and months as a surface,
   coloured by phase, with the selected inspection riding on it.
5. **The real measurement.** The north bearing at month 12 is a real spectrum measured on
   2025-11-12 with a PalmSens potentiostat, using the author's
   [EIS Analysis Tool](https://github.com/sourishv/eis-analysis-tool). Its 26 measured points float on the fitted curve as
   white beads and appear on the Nyquist plot, marked ★ REAL MEASUREMENT.

![The girder at month 12 with the time controls](docs/media/girder-month-12.jpg)

![The 24-month landscape for the north bearing, coloured by phase, with month 12 highlighted](docs/media/landscape-north-bearing-24-months.jpg)

## Honest data

Only one spectrum is measured. `eis-assets/build_assets.py` fits a coating circuit,
Rs + [CPEc ‖ (Rpo + [CPEdl ‖ (Rct + W)])], to the real measurement (0.29 % relative RMSE), then
**simulates** coating ageing at 8 spots over 9 inspections (months 0–24) by moving that fitted
circuit between an intact and a failed state, with 0.5 % noise. The app labels the real run, and
says on the main panel and in every report that the other spectra are simulated.

## Run it on the PICO Emulator (Windows, free)

To try it without building, download `impedance-atlas-v1.1.apk` from the
[v1.1 release](https://github.com/sourishv/pico-space-program/releases/tag/v1.1). With the emulator running, run
`pico-cli app install impedance-atlas-v1.1.apk`, then `pico-cli app launch com.sourishv.impedanceatlas`.

To build it yourself:

1. One-time setup: `powershell -NoProfile -ExecutionPolicy Bypass -File .\setup-build-pc.ps1`
   (PICO CLI 0.7.0, `pico-cli setup`, the EIS assets, the emulator and an AVD). Needs 24+ GB RAM for the
   emulator, plus Node 20+, Python 3.10+ and a JDK 21 (Android Studio's `jbr` works).
2. Start the emulator: `pico-cli emulator start --avd ImpedanceAtlas_Emu`
3. Build, install and launch:
   ```powershell
   cd app
   $env:JAVA_HOME = 'C:\Program Files\Android\Android Studio\jbr'
   .\gradlew assembleDebug
   pico-cli app install app\build\outputs\apk\debug\app-debug.apk
   pico-cli app launch com.sourishv.impedanceatlas
   ```
4. Optional end-to-end check: `python tools\emulator_e2e.py --build` drives the app through its
   accessibility actions, checks every state against `eis_dataset.json`, and saves a screenshot per step.

In the emulator, aim with the mouse and click to pinch: click a spot to inspect it, drag the spectrum box to turn it.

The demo video is made the same way. `tools\.venv\Scripts\python tools\make_narration.py` speaks the
narration with Kokoro, a free open-source text-to-speech model that runs locally (setup in the script).
`python tools\record_demo.py` plays a fixed story through the app's accessibility actions and typed
emulator camera moves while `pico-cli` records, holding each shot as long as its narration.
`python tools\record_verifier.py` records a real run of the end-to-end check, with every line it prints.
Then `tools\.venv\Scripts\python tools\make_video.py` cuts the shots, fills in frames during camera moves
(the emulator records at ~13 fps), lays in the narration and captions, and adds the segment on how the
agent built and verified the app (free ffmpeg from `imageio-ffmpeg`).

## How it is built

- **Two volumes.** `girder` (1.4 × 0.8 × 0.5 m, the default container) and `spectrum`
  (1.4 × 0.8 × 0.7 m), opened beside it with `Placement.right`. Both read one Compose state object
  (`AtlasState`), so the slider, taps and report stay in step across windows.
- **Geometry in code.** The girder is built from SDK primitives. Spectrum tubes (parallel-transport
  frames, smooth normals) and the double-sided landscape (per-vertex phase colours) are `MeshModel`s
  generated from the dataset at runtime.
- **Shadows that line up.** The Bode walls are drawn with `android.graphics` into textures whose plot
  area maps 1:1 onto the box faces, so the drawn curves sit exactly where the 3D curve projects.
- **Interaction.** Spots are `CollisionComponent` + `InteractableComponent` + `HoverEffectComponent`
  entities handled by `detectSpatialTapGesture`; the plot turns with `detectSpatialDragGesture`.
- **Accessible.** Every spot is an accessibility node (`AccessibilityComponent` +
  `setAccessibilityActions`) with a live value such as "Caution: 659 kΩ at 0.1 Hz, month 12" and an
  *Inspect* action. The plot exposes *Turn left / Turn right / Reset view*. Screen readers can use the
  whole app, and so can `pico-cli interact`, which the end-to-end test uses.
- **UI.** SpatialUI only (`PicoTheme`, `Slider`, `Button`, `ToggleableChip`), on glass panels
  attached to the scene.

```
app/app/src/main/java/com/sourishv/impedanceatlas/
  Main.kt               containers (girder volume, spectrum volume)
  AtlasState.kt         shared state (spot, month, play, view mode)
  data/EisDataset.kt    dataset parser, failure-line projection, formatting
  scene/GirderScene.kt  girder, markers, rust, selection ring
  scene/SpectrumScene.kt 3D curves, landscape, textured Bode walls
  scene/Geometry.kt     tube and surface meshes
  scene/PlotBitmaps.kt  Bode walls and Nyquist plot rendering
  ui/Panels.kt          header, spot label, report
eis-assets/             fit + ageing simulation -> eis_dataset.json (packaged as an app asset)
tools/emulator_e2e.py   end-to-end check on the emulator
```

## Built with AI agents

Built with Claude Code and the PICO CLI's agent tooling (PICO's Spatial skills and knowledge base).
See [docs/agentic-workflow.md](docs/agentic-workflow.md) for how the agent planned, built and
verified the app on the emulator, including how it found what the emulator's rendering supports.

## License

MIT. See [LICENSE](LICENSE).
