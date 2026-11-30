# PICO "Build with AI" Space Program: entry plan

Goal: win prize money in the PICO Space Program "Build with AI" competition, at no cost.
Started 2026-11-28. **Submissions close Sunday, 2027-02-01, 12:00 PT.** Aim to submit by Jan 30.

## Why this competition
- **$50,000 over 32 prizes**, online, no entry fee ("no purchase necessary").
- **No headset needed.** Entries are built and judged on the free PICO emulator.
- **AI agents are invited.** The site names Claude Code. A quarter of the score is "smart use of AI agents and the PICO CLI", and there is a separate prize for "Best use of Agentic Work".
- **Up to 5 substantially different entries per person.**
- **Small field:** 482 registrants as of 2026-11-28. That number will grow before Feb 1.
- **Eligibility:** 18+, legal resident of the US, Canada (not Quebec), the EU/EEA, the UK, Switzerland or Türkiye.

| Prize | Amounts |
|---|---|
| Android/Kotlin track (PICO Spatial SDK) | $10,000 · $5,000 · 8 × $1,000 |
| Unity track | $5,000 · $2,000 · 8 × $1,000 |
| Best use of Frontier Models | $1,500 · $1,000 |
| Best use of Agentic Work | $1,500 · $1,000 |
| Best mobile app port | $1,500 · $1,000 |
| Best XR app port | $1,500 · $1,000 |
| Most viral on social (needs a public post; skipped) | 4 × $500 |

Judging uses four criteria at 25% each:
- Innovation
- Spatial Experience Design
- Technical Implementation: runs reliably on the emulator, with smart use of AI agents and the PICO CLI
- Polish & Presentation: a demo video under 3 minutes showing the real app

Winners are announced around Feb 25. The top 20 finalists get a flight to the San Jose finale.

**Honest odds.** I estimate 150–450 submissions by the deadline (10–15% of registrants usually submit) for 28 non-viral prizes. That gives an average entry about a 6–19% chance. Most hackathon entries don't run reliably or have a weak video, so a polished entry should beat that. Two entries roughly double the chance. Nothing is guaranteed.

Sources:
- [picospaceprogram.com](https://picospaceprogram.com/)
- [Devpost page](https://pico-space-program.devpost.com/) (**read the official rules there**; Devpost blocks automated reading, so the rules weren't checked directly)
- [VR.org](https://vr.org/articles/pico-space-program-build-with-ai-50000-kotlin-double-unity-2026)
- [Auganix](https://www.auganix.org/xr-news-pico-build-with-ai-competition/)

## Entry 1 (flagship, Kotlin track): "Impedance Atlas" (working title)
A mixed-reality coating-inspection app built on the EIS Analysis Tool's science and a real PalmSens measurement.

**The idea judges won't see elsewhere.** An impedance spectrum is a 3D object: frequency, magnitude and phase (or Z′, Z″ and f). On a flat screen it has to be split into a Nyquist plot and two Bode plots. In space it's one curve, and the classic 2D plots are its shadows on the walls. A series of inspections over time becomes a surface you can walk around.

**Scene:**
1. **The girder.** A 1.2 m steel girder sits on the real table (passthrough). It has 8 glowing inspection markers coloured green, amber or red, using the same 10 MΩ / 100 kΩ rule as the EIS app.
2. **Time slider.** A pinch-drag control runs from month 0 to 24. Markers change colour as the coating ages: the drip edge fails first, then the bearings, while the web and flanges stay healthy.
3. **Spectrum.** Tapping a marker opens its spectrum. The 3D curve floats in a volume, with its Nyquist and Bode projections drawn on two side planes. The curve can be grabbed and rotated.
4. **Landscape.** The |Z| landscape surface shows that spot over 24 months, coloured by phase.
5. **Report panel.** Shows the spot's health, |Z| at 0.1 Hz, its trend, and the projected month it fails. The north-bearing month-12 run carries a "REAL MEASUREMENT" badge.
6. **Optional AI inspector (Frontier Models prize).** It writes the inspection summary from the numbers. Use the free model credits for the first 200 submissions (details in December), or leave it out.

**Agentic Work prize.** Build it with a documented Claude Code multi-agent loop: a designer agent, a builder agent, and a verifier agent that checks emulator screenshots against the spec. You already use this pattern in cookieforge. Record it for the video and the README.

## Entry 2 (decide by mid-December)
- **CookieForge Spatial:** see a cutter and stamp from cookieforge at real size on the kitchen counter before buying the print or STL. Possible fit for the mobile app port prize if a mobile build of the shop counts (check the rules).
- Or something small and fun, done well. A reliable, polished entry beats an ambitious, buggy one.

## Already built (this folder)
`eis-assets/build_assets.py` takes the real measurement (`data/real_measurement_2025-11-12.csv`, from the EIS Analysis Tool) and builds:
- **The fit.** The circuit is Rs + [CPEc || (Rpo + [CPEdl || (Rct + W)])], with 0.29% relative RMSE (max 0.6%).
- **The ageing.** 8 inspection spots × 9 inspections (months 0–24). The new coating reads 760 MΩ at 0.1 Hz, your sample 659 kΩ, and the failed state 19 kΩ. **Every spectrum except the anchor is simulated, and the dataset says so.** Keep that disclosure in the app and the video.
- **The outputs:**
  - `out/eis_dataset.json`: spectra, health labels, fitted circuits, axis ranges, and the measured points
  - `out/models/*.glb`: 8 |Z| landscapes, 8 sets of spectrum curves (one node per inspection), and `girder.glb` with named `marker_<id>` nodes. Dimensions are in metres with +Y up.
  - `out/preview.png`: a sanity-check figure

To rebuild: `eis-assets\.venv\Scripts\python eis-assets\build_assets.py`

`setup-build-pc.ps1` sets up the build PC in one command. It works in Windows PowerShell 5.1 and 7, and its check-only mode was tested on the laptop.

The PICO Spatial SDK's glTF/GLB loading and vertex-colour support haven't been confirmed yet. Check them in the first emulator test. If vertex colours aren't supported, bake the surface colours into a texture.

## Status and to-dos
**Done (2026-11-28):**
- Registered on Devpost and read the rules
- PICO developer account created
- PICO CLI install approved
- Build machine chosen: the NVIDIA PC

**Costs: none.**
- No headset: entries must run on the free PICO Emulator.
- No PalmSens: the app uses the one existing measurement plus simulation.
- The tools are free, and building uses the Claude Code plan you already have.
- The optional AI inspector needs model credits. Use PICO's free credits or leave it out.

**Laptop test (2026-11-28): the laptop can't run the emulator, so use the NVIDIA PC.**
- The full toolchain works on the laptop: PICO CLI, `pico-cli setup`, the `app/` project, and a successful APK build.
- The emulator couldn't start with its default 6 GB of RAM (16 GB laptop, 1 GB page file). With 4 GB it booted, but the emulator took about 90% of the i5-1135G7's CPU and PICO's shell crash-looped, so no app could open.
- The laptop is still fine for code, assets and APK builds. Running and recording need a stronger PC. `setup-logs\` on the laptop has the logs.

**On the NVIDIA PC:**
1. Copy this folder somewhere that isn't synced, e.g. `C:\Users\<you>\AndroidStudioProjects\pico-space-program` (not Dropbox or OneDrive).
2. Check what's missing:
   `powershell -NoProfile -ExecutionPolicy Bypass -File .\setup-build-pc.ps1 -CheckOnly`
   It lists anything to install, all free. The Claude Code CLI (`irm https://claude.ai/install.ps1 | iex`, then run `claude` once to sign in) is needed because PICO's plugin installs into it.
3. Run the same command without `-CheckOnly`. It installs the PICO CLI, runs `pico-cli setup --agent-tool claude-code --region us`, rebuilds the EIS assets, creates and configures the `app/` project (volumetric template, package `com.sourishv.impedanceatlas`), installs the emulator and an AVD, and writes `setup-logs\doctor.json`.
4. Open a new terminal and start Claude Code in this folder. Approve the PICO MCP servers, then say: "Read PLAN.md, run the PICO smoke test on the emulator, then start the Impedance Atlas build."

**Later:** narrate or approve the demo video, and click Submit on Devpost. US prizes need a W-9, and the winnings are taxable income.

**Build PC (2026-11-29): the app runs on the emulator.**
- PC: i7-14700F, 32 GB RAM, RTX 4060. Setup script passed; emulator 6.2.1 boots in about 2 minutes. AVD `ImpedanceAtlas_Emu`.
- `pico-cli doctor` flags 4 items, none needed: store CLIs (not offered for US Windows), Unity CLI, perf tools, plugin doctor.
- Smoke test answered the open questions: GLB loads with node names; vertex colours work in GLB and `MeshModel` (unlit and PBR).
  Material colours need sRGB→linear conversion. GLBs without normals shade flat, so the girder is built from SDK primitives.
- Impedance Atlas v1 is built: the girder volume (true-scale girder, 8 markers, rust, month slider, Play) and the spectrum
  volume beside it (3D curves with Bode shadows on the walls, real measured points, landscape view, report, Nyquist).
  Every spot and the plot are accessibility nodes; `tools/emulator_e2e.py` drives the app through them and checks the data.
- Gradle needs JDK 21: `$env:JAVA_HOME = 'C:\Program Files\Android\Android Studio\jbr'`.
- This repo commits as `sourishv <15707178+sourishv@users.noreply.github.com>` (repo-local git config): GitHub blocks
  pushes that expose the private email.

**Left for the owner (needs your accounts or decisions):**
1. Watch the demo video v1; narrate over it or ask for changes. Upload it (YouTube, unlisted is fine).
2. Decide how judges get the app: make this repo public, or attach the APK and share the repo. It is private now.
3. Read the official rules on Devpost (Claude couldn't), then paste `docs/submission.md` into the form and submit.
4. Optional: AI inspector for the Frontier Models prize once PICO's free model credits arrive (December).
5. Entry 2 decision by mid-December.

## Milestones
| By | Milestone |
|---|---|
| Dec 7 | ✅ (Nov 29) Toolchain installed. Smoke test runs on the emulator. GLB loading confirmed. |
| Dec 14 | ✅ (Nov 29) Girder in passthrough with markers and a working time slider |
| Dec 16 | Watch the live session "Bring Your App to Any Platform with AI" (10:00 PT) |
| Dec 21 | ✅ (Nov 29) Spectrum volume with Nyquist/Bode projections; landscape surface |
| Jan 4 | Report panel, hand interactions, polish. Decide on entry 2. |
| Jan 11 | AI inspector (if credits come through). Agentic-workflow write-up. |
| Jan 18 | ✅ (Nov 29) Demo video v1 (1:50, captioned, `setup-logs\video\impedance-atlas-demo.mp4`) and README |
| Jan 25 | Entry 2 finished |
| Jan 30 | Final videos, APKs, testing instructions; submit (deadline Feb 1, 12:00 PT) |
