# Devpost submission draft: Impedance Atlas

Track: **Best Android Track Submission (PICO Spatial SDK / Kotlin)**. Award category: **Best Use of Agentic
Workflow** (the official rules' names).

## Project name
Impedance Atlas

## Elevator pitch (≤ 200 characters)
An impedance spectrum is one 3D curve; Bode plots are its shadows. Inspect a true-scale steel girder's
coating as it ages, spot by spot, in your room.

## About the project

### Inspiration
Corrosion engineers check protective coatings with electrochemical impedance spectroscopy (EIS). One
measurement is a spectrum over six decades of frequency, and on a screen it has to be split into three
plots (Nyquist, Bode magnitude, Bode phase) that you learn to read side by side. I build EIS analysis
software and have a real coating measurement from a PalmSens potentiostat. In space, the spectrum
doesn't need splitting: it is one curve, and the classic plots are its shadows.

### What it does
- A 1.2 m steel girder stands at true scale in your room with 8 inspection spots, coloured by coating
  health (|Z| at 0.1 Hz).
- A month slider (or Play) ages the coating over 24 months: the drip edge fails first, then the
  bearings. Rust spreads where the coating has failed.
- Tap a spot: a second volume opens beside the girder with that spot's spectrum as a 3D curve in
  (log f, log |Z|, phase). The Bode magnitude plot is its shadow on the back wall and the Bode phase plot
  its shadow on the floor. Every inspection is shown, with the selected one highlighted, and the plot
  turns in your hands.
- A report gives health, |Z| at 0.1 Hz, change since the last inspection, modelled damage, and when the
  spot crossed (or, from inspections so far, is projected to cross) the 100 kΩ failure line. It also
  shows the Nyquist plot.
- A 24-month landscape view shows |Z| over frequency and time as a surface coloured by phase.
- The north bearing at month 12 is a **real measurement**: its 26 points float on the fitted curve.
  Every other spectrum is simulated from the circuit fitted to it, and the app says so.

### How we built it
Kotlin and PICO Spatial SDK 6.2.8: two volumetric WindowContainers sharing Compose state, with ECS
entities built in code. The spectrum tubes and the phase-coloured landscape are `MeshModel`s generated at
runtime from the dataset. The Bode walls are textures whose plot area maps 1:1 onto the box faces, so
the drawn curves sit exactly where the 3D curve's shadows fall. Interaction uses collision + interactable
components with spatial tap and drag gestures; UI is SpatialUI on glass panels. A Python pipeline fits a
coating circuit to the real spectrum (0.29 % relative error) and simulates the ageing.

### Built with AI agents
The whole app was written by Claude Code (Anthropic's coding agent) running the Claude Opus 5.5 model, with
the PICO CLI and PICO's agent plugin (Spatial skills and SDK knowledge base). The agent:
- tested what the emulator renders before designing (GLB loading, vertex colours, materials);
- built the app and checked every build in spatial screenshots, moving the emulator camera with
  `pico-cli camera move`;
- made every inspection spot an accessibility node with a live value and an *Inspect* action, so screen
  readers and agents can operate the app;
- wrote an end-to-end test that drives the app only through those actions (`pico-cli interact`) and
  checks every value against the dataset. On its first run it caught a crash (a shared material released
  when no marker used it), which the agent then fixed.
The demo video's last 33 seconds show this: the agent's screenshot of build 1 next to the fixed build, then
a real run of the verifier with its output. The full log is in `docs/agentic-workflow.md`.

### Challenges
- The emulator would not run on a 16 GB laptop; the work moved to a desktop PC.
- Spatial windows can't be tapped with `adb input`. Accessibility semantics solved this for people and
  agents alike.
- Resource lifetimes: a shared material is released when no entity uses it, so shared materials are
  made global.

### What's next
Live data from a potentiostat, more structures, and an AI inspector that writes the inspection summary
from the numbers.

### Track and categories
Best Android Track Submission (PICO Spatial SDK / Kotlin), and the Best Use of Agentic Workflow category.

## Built with
kotlin, android, jetpack-compose, pico-spatial-sdk, pico-cli, pico-emulator, claude-code, claude-opus,
python, scipy, numpy

## Image gallery (upload in this order, from `docs/media/`)
Devpost captions are limited to 140 characters; each one below is 134 to 138.
1. `spectrum-north-bearing-month-12.jpg`: One spectrum, one 3D curve: the Bode plots are its shadows on wall and
   floor. White beads: real measured points (north bearing, month 12).
2. `girder-month-12.jpg`: True-scale 1.2 m girder, 8 spots coloured by coating health. Month 12: the drip edge failed
   and rusted; the north bearing is at Caution.
3. `landscape-north-bearing-24-months.jpg`: 24 months as one surface: |Z| over frequency and time, coloured by phase.
   Orange: month 12, fitted to real data. The rest is simulated.
4. `agent-fix-before.jpg`: Build 1 as Claude Code saw it in an emulator screenshot: near-black steel and a bearing
   spot hidden behind a stiffener. It fixed both.
5. Optional: `smoke-test-glb-and-vertex-colours.jpg`: The agent's first emulator test, before any design: does GLB
   load, and do vertex colours render under unlit and PBR materials? Both did.

Skip `agent-fix-after.jpg`: it looks the same as image 2. Images 1 to 3 were retaken from v1.1 on 2026-12-05.

## Testing instructions (for judges)
1. Download `impedance-atlas-v1.1.apk` from the v1.1 release
   (https://github.com/sourishv/pico-space-program/releases/tag/v1.1) and install it on the PICO Emulator 6.2:
   `pico-cli app install impedance-atlas-v1.1.apk`, then `pico-cli app launch com.sourishv.impedanceatlas`.
2. Aim with the mouse and click to pinch. Click a coloured spot on the girder to open its spectrum.
   Drag the month slider or press *Play 24 months*. Drag the spectrum box to turn it. Switch between
   *Spectrum curve* and *24-month landscape* in the report.
3. For the real measurement, set the month to 12 and click the leftmost spot, on the bottom flange
   over the left pier (Bearing area, north).
4. Automated check: `python tools/emulator_e2e.py` (needs the repo).

## Checklist before submitting
From the official rules (read on Devpost on 2026-11-29):
- [x] Join the PICO Space Program Discord (https://discord.gg/bCFgjmjKCr) before you submit. Joined 2026-12-05.
- [ ] Register at app.picospaceprogram.com (sign in with GitHub, connect Discord, add the repo). On 2026-12-05 its
      sign-in still said "Coming soon". Entry doesn't need it, but the AI credits do, and finalists must have
      registered by Feb 1 to be invited to the finale.
- [x] License: MIT (`LICENSE`), shown in the repo's About section.
- [x] Repo: public (https://github.com/sourishv/pico-space-program), so the judge needs no invite. Don't change the
      repo after the submission period ends until the winners are announced (around Feb 25).
- [x] APK: `impedance-atlas-v1.1.apk` on the v1.1 GitHub release (passed the end-to-end check on 2026-12-05). It must
      stay available and unchanged until the winners are announced.
- [x] Video: public on YouTube, https://youtu.be/jAcRcO6A5j8 (2:18, uploaded 2026-12-05 to the kraftyrocks channel).
      For Best Use of Agentic Workflow it must explain how the agent built the app; the last 33 s do that.
      The source is `setup-logs/video/impedance-atlas-demo.mp4`; the upload is a 9.4 MB re-encode of it
      (`impedance-atlas-demo-youtube.mp4`, both git-ignored). To redo it: `python tools/record_demo.py` and
      `python tools/record_verifier.py` (emulator running), then `tools\.venv\Scripts\python tools\make_video.py`.
- [ ] Description: inspiration, how it was built (AI tools and models), track and categories, future plans. All of
      these are above.
- [x] Keep the Claude Code chat history (the sponsor may ask for it): kept 365 days via `cleanupPeriodDays`.
- [ ] Eligibility (yours to confirm): 18+, a legal resident of an eligible country, not an employee (or family or
      household member of one) of the sponsor XR Bootcamp, of PICO or its affiliates (ByteDance included), of Devpost
      or of a judge, and no contract that bars you from entering.
- [ ] Fill in and submit the form yourself. The rules void submissions created by bots or scripts. Press Submit (a
      saved draft is not an entry), then save the submission page as a PDF: the rules say to keep a copy.
- [ ] Screenshots: `docs/media/`
