# PICO "Build with AI" Space Program: entry plan

Goal: win prize money in the PICO Space Program "Build with AI" competition, at no cost.
Started 2026-11-28. **Submissions close Sunday, 2027-02-01, 12:00 PT.** Aim to submit by Jan 30.

## Why this competition
- **$50,000 over 32 prizes**, online, no entry fee ("no purchase necessary").
- **No headset needed.** Entries are built and judged on the free PICO emulator.
- **AI agents are invited.** The site names Claude Code. A quarter of the score is "smart use of AI agents and the PICO CLI", and there is a separate prize for "Best Use of Agentic Workflow".
- **Up to 5 substantially different entries per person.**
- **Small field:** 482 registrants as of 2026-11-28. That number will grow before Feb 1.
- **Eligibility:** 18+, legal resident of the US, Canada (not Quebec), the EU/EEA, the UK, Switzerland or Türkiye.

| Prize | Amounts |
|---|---|
| Android/Kotlin track (PICO Spatial SDK) | $10,000 · $5,000 · 8 × $1,000 |
| Unity track | $5,000 · $2,000 · 8 × $1,000 |
| Best Use of Frontier Models (a frontier model inside the app) | $1,500 · $1,000 |
| Best Use of Agentic Workflow | $1,500 · $1,000 |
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
- [Devpost page](https://pico-space-program.devpost.com/) and its [official rules](https://pico-space-program.devpost.com/rules) (read 2026-11-29 through Claude in Chrome; Devpost blocks other automated reading). Summary under "Submission prep" below.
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
6. **Optional AI inspector (Frontier Models prize).** It writes the inspection summary from the numbers. Use the free AI credits (a Program benefit for those registered at app.picospaceprogram.com; details in December), or leave it out.

**Agentic Workflow prize.** Build it with a documented Claude Code multi-agent loop: a designer agent, a builder agent, and a verifier agent that checks emulator screenshots against the spec. You already use this pattern in cookieforge. Record it for the video and the README.

## Entry 2 (decide by mid-December)
- **CookieForge Spatial:** see a cutter and stamp from cookieforge at real size on the kitchen counter before buying the print or STL. The rules define Best Mobile App Port as an existing iOS/Android app ported to PICO, so a web shop alone doesn't qualify.
- The rules allow at most 2 prizes per entrant and 1 per track or category, so a second Android-track entry can't win a second Android-track prize. Aim entry 2 at the Unity track or a different category.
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

**Submission prep (2026-11-29, evening):**
- The competition site's FAQ says a submission is "A GitHub repo, APK, testing instructions and a demo video".
- APK: `impedance-atlas-v1.0.apk` is on the GitHub release v1.0 (tag on `edc4c49`). It passed the end-to-end check again.
- Demo video v2 (2:20): the camera comes closer on the girder, and a new segment shows how the agent built and verified the
  app: a before/after of build 1, then a real verifier run at 6× speed with its output in sync
  (`tools/record_verifier.py`). v1 is kept as `setup-logs\video\impedance-atlas-demo-v1.mp4`.
- The official rules were read on Devpost (through Claude in Chrome) the same evening. What matters:
  - The categories are "Best Use of Agentic Workflow" and "Best Use of Frontier Models". Frontier Models needs a
    frontier model inside the app, not just used to build it.
  - Each entrant can win at most 2 prizes, and at most 1 per track or category.
  - Required: join the PICO Space Program Discord before submitting.
  - Register at app.picospaceprogram.com for the AI credits (a Program benefit, details in December) and the
    finale: finalists must be registered by Feb 1.
  - Repo: public, or private with `@picospaceprogram-judge` as a read-only collaborator. It must show a license in
    its About section. Keep the repo and the APK unchanged until the winners are announced.
  - Video: under 3 minutes, public on YouTube, no third-party trademarks or copyrighted music without permission.
    For the Agentic Workflow category it must explain how the agent built the app.
  - Description: list the AI tools and models used. The sponsor may ask for prompt logs or chat history.
  - Drafts can be saved on Devpost and changed until Feb 1; nothing can change after that. Bot- or
    script-created submissions are void, so the owner submits the form.
  - Stage 1 of judging is pass/fail: complete, runs as submitted, fits the theme, uses the PICO tools. The Stage 2
    criteria mention clear onboarding (Spatial Experience Design) and sound (Polish & Presentation).

**v1.1 (2026-12-05): owner's decisions applied.**
- License: MIT (`LICENSE`). Claude Code transcripts are kept 365 days (`cleanupPeriodDays` in `~/.claude/settings.json`).
- The app and the video say "potentiostat" instead of the PalmSens brand (the rules bar third-party trademarks in the
  video). Re-verified on the emulator, video re-recorded (2:18), APK `impedance-atlas-v1.1.apk` on release v1.1.
  Release v1.0 is superseded.
- Repo made public on 2026-12-05 (the owner's choice), so judges need no collaborator invite. The history was
  checked first: only the noreply author address, no keys or tokens.
- Joined the PICO XR Developer Community Discord. The demo video is public on YouTube: https://youtu.be/jAcRcO6A5j8
  (kraftyrocks channel, restored for this). app.picospaceprogram.com sign-in still says "Coming soon".

**Left for the owner (needs your accounts or decisions):**
1. Register at app.picospaceprogram.com once sign-in opens: sign in with GitHub, connect Discord, add the repo.
2. Paste `docs/submission.md` into the Devpost form (video link https://youtu.be/jAcRcO6A5j8) and submit it yourself:
   the rules void submissions created by bots or scripts. Press Submit (a saved draft is not an entry), then save the
   submission page as a PDF: the rules say to keep a copy, and the sponsor won't provide one.
3. Before Dec 28, on the laptop: add `"cleanupPeriodDays": 365` to `~/.claude/settings.json` there, or copy its
   transcripts for this project somewhere safe. Claude Code deletes sessions after 30 days by default, the sponsor may
   ask for the chat history, and the Nov 28 sessions (plan, asset pipeline, app scaffold) exist only on the laptop.
   The build PC already keeps everything for a year.
4. From Feb 1, 12:00 PT until the winners are announced (around Feb 25): no commits, and no changes to the APK release
   or the video. Answer sponsor emails promptly: they may ask for the chat history, and winners for ID and tax forms.
5. Optional: verify the YouTube channel by phone so the GitHub link in the video description becomes clickable.
6. Optional: AI inspector for the Frontier Models prize once the AI credits arrive (December).
7. Entry 2 decision by mid-December. Point it at a different track or category than entry 1.

## Milestones
| By | Milestone |
|---|---|
| Dec 7 | ✅ (Nov 29) Toolchain installed. Smoke test runs on the emulator. GLB loading confirmed. |
| Dec 14 | ✅ (Nov 29) Girder in passthrough with markers and a working time slider |
| Dec 16 | Watch the live session "Bring Your App to Any Platform with AI" (10:00 PT) |
| Dec 21 | ✅ (Nov 29) Spectrum volume with Nyquist/Bode projections; landscape surface |
| Jan 4 | Report panel, hand interactions, polish. Decide on entry 2. |
| Jan 11 | AI inspector (if credits come through). Agentic-workflow write-up. |
| Jan 18 | ✅ (Nov 29) Demo video v1 (1:50, captioned) and README; v2 adds the agent segment (`setup-logs\video\impedance-atlas-demo.mp4`) |
| Jan 25 | Entry 2 finished |
| Jan 30 | Final videos, APKs, testing instructions; submit (deadline Feb 1, 12:00 PT) |
