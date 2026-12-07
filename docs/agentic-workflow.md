# How Impedance Atlas was built with AI agents

Everything in this repository was written by Claude Code (Anthropic's coding agent), directed by the
author in plain language, working across two machines. The agent used the PICO CLI and PICO's
Claude Code plugin (Spatial skills plus an on-disk SDK knowledge base) as its tools. This page records
what the agent actually did, in order, including what didn't work.

## 1. Planning (laptop, 2026-11-28)

- Read the competition pages and wrote the project plan (`PLAN.md`, kept out of the public repo because it holds
  personal notes): prizes, the four judging criteria, eligibility,
  milestones, and a zero-cost rule (no paid services, no headset, no hardware).
- Chose the idea from the author's own work: an EIS analysis tool and one real PalmSens measurement.
- Wrote `eis-assets/build_assets.py`: fits a coating circuit to the real spectrum (0.29 % relative
  RMSE), simulates 24 months of ageing at 8 spots, and exports the dataset with self-checks.
- Wrote `setup-build-pc.ps1` and tested it. The emulator could not run on the 16 GB laptop (it would
  not start with its default 6 GB of RAM; at 4 GB the PICO shell crash-looped at ~90 % CPU). The agent
  recorded this in the plan and moved the work to a desktop PC.

## 2. Setup on the build PC (2026-11-29)

- Cloned the repo and ran the setup script: PICO CLI 0.7.0, `pico-cli setup --agent-tool claude-code`
  (PICO plugin, MCP servers, Spatial knowledge base), the 3.35 GB emulator bundle, and an AVD.
- Read `pico-cli doctor`'s report. Four items were flagged and none blocks the Kotlin entry: the store
  CLIs aren't offered for US Windows, and the Unity CLI and perf tools aren't needed.
- The rebuilt dataset differed from the committed one only by floating-point noise (≤ 2 × 10⁻⁶
  relative, a different CPU). The agent kept the committed copy rather than commit a noisy diff.

## 3. Learning the SDK from PICO's own sources

The PICO knowledge MCP server only loads in a new session, so the agent followed the skill's documented
fallback and read the same corpus on disk (`%LOCALAPPDATA%\PICO\sdk\6.2\agent-vault\spatial`): the
container and space-state docs, SpatialView, MeshModel, materials, the interaction and accessibility
guides, and sample snippets. It checked exact signatures against the SDK's AARs with `javap` before
writing code. It followed the plugin's rules (SpatialUI only, `PicoTheme`, no Material, main-thread ECS).

## 4. Smoke test: find out what the emulator really renders

The plan left open whether the SDK loads GLB and draws vertex colours. Instead of guessing, the agent
wrote a throwaway smoke-test scene: the exported girder GLB, a GLB surface with `COLOR_0`, `MeshModel`
quads with per-vertex colours under unlit and PBR materials, an emissive sphere, an attachment panel and
a tap handler. It installed the scene with `pico-cli app install` and looked at it with
`pico-cli capture screenshot --spatial` and `pico-cli camera move --text "move forward 1 meter"`.

![Smoke test on the emulator: the girder GLB, a GLB surface with vertex colours, MeshModel quads with vertex colours (unlit and PBR), an emissive sphere](media/smoke-test-glb-and-vertex-colours.jpg)

Findings, from the screenshots and logcat:
- GLB loads, and node names survive (`marker_bearing_n` …).
- Vertex colours work in GLB and in `MeshModel`, under both unlit and PBR materials.
- The 960 dp volume measured 0.768 m per side.
- Colours passed straight from sRGB looked washed out, so material colours need sRGB→linear conversion.
- GLBs without normals shade flat. The girder is therefore built from SDK primitives instead.

## 5. Build, look, fix

The agent then wrote the real app (two volumes, procedural meshes, textured Bode walls, SpatialUI panels)
and checked each build on the emulator from screenshots:

| Seen in the screenshot | Fix |
|---|---|
| Painted steel rendered almost black (metallic paint reflecting the room's dim lighting) | Lighter, non-metallic paint and concrete |
| Bearing stiffeners hid the bearing markers and the spot label | Stiffeners moved inboard, bearing spots moved onto the bottom flange over the bearings, label floats in front of all steel |
| The weld-toe marker hid behind its stiffener | Moved to the stiffener's visible side |
| Rust appeared on spots still rated Healthy | Rust starts at ~30 % damage, when spots turn Caution |
| `set_progress 6` on the slider jumped to month 24 | The slider's accessibility range is 0–1; use `index / 8` |
| During Play the accessibility root sometimes didn't answer within 2 s: each month rebuilt 9 tubes and two large textures on the UI thread | Spot-level content (thin tubes, wall textures) is rebuilt only when the spot changes; a month change replaces one highlighted tube and its two shadow tubes, and the Nyquist bitmap is drawn off the main thread |

![Build 1 as the agent saw it: near-black steel, and the north bearing's spot and label hidden behind a stiffener](media/agent-fix-before.jpg)

![After the fixes: lighter paint, the bearing spot on the bottom flange, its label in front of the steel](media/agent-fix-after.jpg)

The verifier also caught a crash that the screenshots couldn't: the marker colours are shared materials,
and the SDK releases a resource when no entity uses it any more. When every Caution marker had turned
red, the Caution material was released, and stepping back a month crashed. The fix is to make the
shared materials global (`toGlobal()`), and the test now steps back from month 18 to 12 on purpose.

## 6. Accessibility as the agent's hands

Spatial windows can't be driven by `adb input tap`. The agent gave every inspection spot an
`AccessibilityComponent` with a live value ("Caution: 659 kΩ at 0.1 Hz, month 12") and an *Inspect*
action, and gave the plot *Turn left / Turn right / Reset view*. This makes the app usable with a screen
reader, and lets an agent operate it through `pico-cli interact` with the same actions a person uses.

## 7. The verifier

`tools/emulator_e2e.py` is the verification loop. It installs the APK, then works only through
published actions: it sets the month, inspects the north bearing, switches to the landscape, steps to
month 18, turns the plot and presses Play. It checks every spot's published value against
`eis_dataset.json` and saves a screenshot per step for a person (or a reviewing agent) to look at.

The demo video ends with one real run of it. `tools/record_verifier.py` records the emulator while the
verifier runs and timestamps every line it prints. The video replays that output sped up, beside the
screenshots the verifier saved during the same run, each appearing as it was taken.
