"""Build the data and 3D assets for the spatial EIS app from one real measurement.

1. Fit a two-time-constant coating circuit to the real spectrum:
       Rs + [ CPEc || ( Rpo + [ CPEdl || Rct ] ) ]
2. Age that coating: 8 inspection spots on a steel girder, each degrading at its own rate, measured
   at 9 inspections over 24 months. One spot/inspection is anchored to the real measurement; every
   other spectrum is SIMULATED from the fitted model (labelled as such in the data).
3. Export:
       out/eis_dataset.json              all spectra, fits, health labels
       out/models/bode_surface_<id>.glb  |Z| landscape over (frequency, time), coloured by phase
       out/models/spectra_<id>.glb       one 3D curve per inspection (log f, log|Z|, phase)
       out/models/girder.glb             the structure with a named marker per inspection spot
       out/preview.png                   sanity-check figure

Run:  .venv\\Scripts\\python build_assets.py
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
import trimesh
from scipy.optimize import least_squares

HERE = Path(__file__).resolve().parent
REAL_CSV = HERE / "data" / "real_measurement_2025-11-12.csv"
OUT = HERE / "out"
MODELS = OUT / "models"

# Health bands: same rule as the EIS Analysis Tool (|Z| at the lowest frequency).
HEALTHY_MIN, CAUTION_MIN = 1e7, 1e5
HEALTH_RGBA = {"healthy": (46, 160, 67, 255), "caution": (230, 170, 20, 255), "fail": (215, 48, 39, 255)}

FREQS = np.logspace(5, -1, 31)                 # 100 kHz -> 0.1 Hz, 5 points/decade
MONTHS = np.array([0, 1, 2, 3, 6, 9, 12, 18, 24], dtype=float)
NOISE = 0.005                                   # 0.5 % complex noise on simulated spectra
RNG = np.random.default_rng(20251112)

# Plot volume for the 3D models (metres, glTF: +Y up).
LOGF_RANGE = (-1.0, 5.0)        # x axis
LOGZ_RANGE = (2.0, 11.0)        # y axis
PHASE_RANGE = (0.0, 90.0)       # z axis of the spectrum curves
SIZE_X, SIZE_Y, SIZE_Z = 0.60, 0.40, 0.40

# Inspection spots on a 1.2 m girder: (id, name, position on girder [m], months to 50 % damage, spread).
SPOTS = [
    ("bearing_n", "Bearing area (north)", (-0.55, 0.05, 0.0), 12.0, 3.0),   # anchored to the real run
    ("bearing_s", "Bearing area (south)", (0.55, 0.05, 0.0), 15.0, 3.5),
    ("drip_edge", "Bottom flange drip edge", (0.15, 0.01, 0.13), 8.0, 2.5),
    ("weld_toe", "Stiffener weld toe", (-0.20, 0.17, 0.02), 18.0, 4.0),
    ("splice", "Bolted splice plate", (0.30, 0.17, 0.02), 22.0, 4.0),
    ("web_mid", "Web, midspan", (0.00, 0.20, 0.02), 40.0, 6.0),
    ("top_flange", "Top flange", (-0.35, 0.335, 0.08), 55.0, 8.0),
    ("bottom_mid", "Bottom flange, midspan", (-0.05, 0.01, -0.13), 30.0, 5.0),
]
ANCHOR = ("bearing_n", 12.0)   # the real measurement is this spot at this month


# ----------------------------------------------------------------------------- circuit model
PARAM_NAMES = ["Rs", "Yc", "nc", "Rpo", "Ydl", "ndl", "Rct", "Yw", "nw"]
LOG_PARAMS = {"Rs", "Yc", "Rpo", "Ydl", "Rct", "Yw"}


def coating_z(f: np.ndarray, p: dict) -> np.ndarray:
    """Rs + [CPEc || (Rpo + [CPEdl || (Rct + Zw)])], Zw = diffusion-type CPE (n near 0.5)."""
    w = 2 * np.pi * f
    jw = 1j * w
    z_w = 1.0 / (p["Yw"] * jw ** p["nw"])
    z_inner = 1.0 / (p["Ydl"] * jw ** p["ndl"] + 1.0 / (p["Rct"] + z_w))
    z_branch = p["Rpo"] + z_inner
    return p["Rs"] + 1.0 / (p["Yc"] * jw ** p["nc"] + 1.0 / z_branch)


def to_vec(p: dict) -> np.ndarray:
    return np.array([np.log10(p[k]) if k in LOG_PARAMS else p[k] for k in PARAM_NAMES])


def from_vec(v: np.ndarray) -> dict:
    return {k: (10 ** x if k in LOG_PARAMS else x) for k, x in zip(PARAM_NAMES, v)}


def load_real(path: Path) -> tuple[np.ndarray, np.ndarray]:
    df = pd.read_csv(path, encoding="utf-8-sig")
    cols = {c: c.strip() for c in df.columns}
    df = df.rename(columns=cols)
    f = df["Frequency (Hz)"].to_numpy(float)
    zr = df["Z' (Ω)"].to_numpy(float)
    zi_neg = df["-Z'' (Ω)"].to_numpy(float)
    return f, zr - 1j * zi_neg


def fit_coating(f: np.ndarray, z: np.ndarray) -> tuple[dict, dict]:
    def resid(v):
        zm = coating_z(f, from_vec(v))
        r = (zm - z) / np.abs(z)
        return np.concatenate([r.real, r.imag])

    lo = [-2, -12, 0.3, 1, -11, 0.3, 1, -10, 0.25]
    hi = [5, -4, 1.0, 9, -3, 1.0, 11, -3, 0.75]
    best = None
    for yc in (-9.0, -7.5, -6.0):
        for nc in (0.6, 0.85):
            for rpo in (3.5, 4.5, 5.5):
                for ydl in (-8.0, -6.5, -5.0):
                    for rct in (3.0, 5.0, 7.0):
                        for yw in (-7.0, -5.5):
                            x0 = [1.5, yc, nc, rpo, ydl, 0.8, rct, yw, 0.5]
                            r = least_squares(resid, x0, bounds=(lo, hi), method="trf", max_nfev=3000)
                            if best is None or r.cost < best.cost:
                                best = r
    p = from_vec(best.x)
    rel = np.abs(coating_z(f, p) - z) / np.abs(z)
    stats = {"rel_rmse": float(np.sqrt(np.mean(rel ** 2))), "rel_max": float(rel.max())}
    return p, stats


# ----------------------------------------------------------------------------- ageing model
def anchor_states(p_real: dict) -> tuple[dict, dict]:
    """Intact (damage 0) and failed (damage 1) coatings around the fitted real one (damage 0.5)."""
    # Intact: a near-ideal barrier coating (capacitive, n ~ 0.95, tiny pore/defect conduction).
    intact = dict(p_real, Rpo=p_real["Rpo"] * 1e4, Rct=p_real["Rct"] * 1e3, Yc=p_real["Yc"] * 1e-3,
                  Ydl=p_real["Ydl"] * 1e-3, Yw=p_real["Yw"] * 1e-3, nc=0.95)
    # Failed: pores open, corrosion under the film (low pore and charge-transfer resistance).
    failed = dict(p_real, Rpo=p_real["Rpo"] * 1e-2, Rct=p_real["Rct"] * 5e-3, Yc=p_real["Yc"] * 4.0,
                  Ydl=p_real["Ydl"] * 20.0, Yw=p_real["Yw"] * 20.0, nc=max(0.3, p_real["nc"] - 0.05),
                  ndl=max(0.4, p_real["ndl"] - 0.1))
    return intact, failed


def params_at(damage: float, intact: dict, real: dict, failed: dict) -> dict:
    a, b, t = (intact, real, damage / 0.5) if damage <= 0.5 else (real, failed, (damage - 0.5) / 0.5)
    out = {}
    for k in PARAM_NAMES:
        if k in LOG_PARAMS:
            out[k] = 10 ** ((1 - t) * np.log10(a[k]) + t * np.log10(b[k]))
        else:
            out[k] = (1 - t) * a[k] + t * b[k]
    return out


def damage_at(month: float, t50: float, spread: float) -> float:
    """Logistic damage curve, rescaled so damage(0) = 0 exactly."""
    raw = lambda m: 1.0 / (1.0 + np.exp(-(m - t50) / spread))
    d0 = raw(0.0)
    return float((raw(month) - d0) / (1.0 - d0))


def health_of(zmag_low: float) -> str:
    return "healthy" if zmag_low >= HEALTHY_MIN else ("caution" if zmag_low >= CAUTION_MIN else "fail")


# ----------------------------------------------------------------------------- geometry
def _norm(v, rng, size):
    return (np.clip(v, *rng) - rng[0]) / (rng[1] - rng[0]) * size


def tube(points: np.ndarray, radius: float, sides: int = 10) -> trimesh.Trimesh:
    """Closed tube along a polyline (caps included so the mesh is watertight)."""
    n = len(points)
    tangents = np.gradient(points, axis=0)
    tangents /= np.linalg.norm(tangents, axis=1, keepdims=True)
    ref = np.array([0.0, 0.0, 1.0])
    rings = []
    normal = np.cross(tangents[0], ref)
    if np.linalg.norm(normal) < 1e-6:
        normal = np.cross(tangents[0], [0.0, 1.0, 0.0])
    normal /= np.linalg.norm(normal)
    for i in range(n):  # parallel transport keeps the tube from twisting
        t = tangents[i]
        normal = normal - np.dot(normal, t) * t
        normal /= np.linalg.norm(normal)
        binormal = np.cross(t, normal)
        ang = np.linspace(0, 2 * np.pi, sides, endpoint=False)
        rings.append(points[i] + radius * (np.outer(np.cos(ang), normal) + np.outer(np.sin(ang), binormal)))
    verts = np.vstack(rings + [points[0][None], points[-1][None]])
    faces = []
    for i in range(n - 1):
        for k in range(sides):
            a, b = i * sides + k, i * sides + (k + 1) % sides
            c, d = a + sides, b + sides
            faces += [[a, c, b], [b, c, d]]
    s0, s1 = n * sides, n * sides + 1
    for k in range(sides):
        faces.append([s0, (k + 1) % sides, k])
        faces.append([s1, (n - 1) * sides + k, (n - 1) * sides + (k + 1) % sides])
    m = trimesh.Trimesh(verts, np.array(faces), process=True)
    m.fix_normals()
    return m


def phase_rgba(phase_deg: np.ndarray) -> np.ndarray:
    """Phase 0 -> 90 deg mapped onto a dark-blue -> teal -> pale-yellow ramp (resistive -> capacitive)."""
    stops = np.array([[0.0, 37, 52, 148], [0.5, 44, 162, 155], [1.0, 255, 237, 160]])
    x = np.clip(phase_deg / 90.0, 0, 1)
    rgb = np.stack([np.interp(x, stops[:, 0], stops[:, c]) for c in (1, 2, 3)], axis=-1)
    return np.concatenate([rgb, np.full((len(x), 1), 255)], axis=1).astype(np.uint8)


def bode_surface(spectra: list[np.ndarray]) -> trimesh.Trimesh:
    """Rows = inspections (z axis, time), columns = frequency (x axis), height = log10|Z|.
    Double-sided so it reads from both sides in XR."""
    nt, nf = len(spectra), len(FREQS)
    xs = _norm(np.log10(FREQS), LOGF_RANGE, SIZE_X)
    zs = _norm(MONTHS, (MONTHS[0], MONTHS[-1]), SIZE_Z)
    verts, cols = [], []
    for ti, z in enumerate(spectra):
        ys = _norm(np.log10(np.abs(z)), LOGZ_RANGE, SIZE_Y)
        verts += [[xs[fi], ys[fi], zs[ti]] for fi in range(nf)]
        cols.append(phase_rgba(-np.degrees(np.angle(z))))
    faces = []
    for ti in range(nt - 1):
        for fi in range(nf - 1):
            a = ti * nf + fi
            b, c, d = a + 1, a + nf, a + nf + 1
            faces += [[a, c, b], [b, c, d], [a, b, c], [b, d, c]]
    m = trimesh.Trimesh(np.array(verts), np.array(faces), process=False)
    m.visual.vertex_colors = np.vstack(cols)
    return m


def spectrum_points(z: np.ndarray) -> np.ndarray:
    return np.column_stack([
        _norm(np.log10(FREQS), LOGF_RANGE, SIZE_X),
        _norm(np.log10(np.abs(z)), LOGZ_RANGE, SIZE_Y),
        _norm(-np.degrees(np.angle(z)), PHASE_RANGE, SIZE_Z),
    ])


def coloured(mesh: trimesh.Trimesh, rgba) -> trimesh.Trimesh:
    mesh.visual = trimesh.visual.TextureVisuals(material=trimesh.visual.material.PBRMaterial(
        baseColorFactor=list(rgba), metallicFactor=0.1, roughnessFactor=0.6))
    return mesh


def girder_scene() -> trimesh.Scene:
    steel = (150, 158, 166, 255)
    scene = trimesh.Scene()
    parts = {  # I-beam 1.2 m long, 0.34 m deep, 0.30 m flanges (x along span, y up, z across)
        "bottom_flange": ((1.2, 0.02, 0.30), (0, 0.01, 0)),
        "top_flange": ((1.2, 0.02, 0.30), (0, 0.33, 0)),
        "web": ((1.2, 0.30, 0.012), (0, 0.17, 0)),
        "stiffener": ((0.012, 0.30, 0.14), (-0.20, 0.17, 0.075)),
        "splice_plate": ((0.18, 0.22, 0.008), (0.30, 0.17, 0.010)),
    }
    for name, (ext, pos) in parts.items():
        box = coloured(trimesh.creation.box(extents=ext), steel)
        scene.add_geometry(box, node_name=name, geom_name=name, transform=trimesh.transformations.translation_matrix(pos))
    for sid, _name, pos, *_ in SPOTS:
        s = coloured(trimesh.creation.icosphere(subdivisions=3, radius=0.022), (255, 255, 255, 255))
        scene.add_geometry(s, node_name=f"marker_{sid}", geom_name=f"marker_{sid}",
                           transform=trimesh.transformations.translation_matrix(pos))
    return scene


# ----------------------------------------------------------------------------- main
def main() -> None:
    MODELS.mkdir(parents=True, exist_ok=True)
    f_real, z_real = load_real(REAL_CSV)
    p_real, stats = fit_coating(f_real, z_real)
    intact, failed = anchor_states(p_real)
    print("fit:", {k: f"{v:.4g}" for k, v in p_real.items()}, stats)
    for label, p in (("intact", intact), ("real", p_real), ("failed", failed)):
        print(f"  {label:7s} |Z|(0.1 Hz) = {abs(coating_z(np.array([0.1]), p))[0]:.3g} ohm")

    locations, surfaces, curves = [], {}, {}
    for sid, name, pos, t50, spread in SPOTS:
        # Shift this spot's curve so the anchor spot is at damage 0.5 exactly at the anchor month.
        runs, spectra = [], []
        for m in MONTHS:
            d = damage_at(m, t50, spread)
            if sid == ANCHOR[0]:
                d = d * 0.5 / damage_at(ANCHOR[1], t50, spread) if m <= ANCHOR[1] else \
                    0.5 + (d - damage_at(ANCHOR[1], t50, spread)) * 0.5 / (1 - damage_at(ANCHOR[1], t50, spread))
            p = params_at(min(max(d, 0.0), 1.0), intact, p_real, failed)
            z = coating_z(FREQS, p)
            measured = sid == ANCHOR[0] and m == ANCHOR[1]
            if not measured:
                z = z * (1 + NOISE * (RNG.standard_normal(len(z)) + 1j * RNG.standard_normal(len(z))))
            zlow = float(np.abs(z[-1]))
            runs.append({
                "month": float(m),
                "source": "model fitted to the real measurement" if measured else "simulated",
                "damage": round(float(d), 4),
                "z_real_ohm": np.round(z.real, 3).tolist(),
                "z_imag_neg_ohm": np.round(-z.imag, 3).tolist(),
                "z_mag_ohm": np.round(np.abs(z), 3).tolist(),
                "phase_neg_deg": np.round(-np.degrees(np.angle(z)), 3).tolist(),
                "z_mag_lowest_f_ohm": round(zlow, 3),
                "health": health_of(zlow),
                "circuit": {k: float(f"{v:.5g}") for k, v in p.items()},
            })
            spectra.append(z)
        locations.append({"id": sid, "name": name, "marker_position_m": list(pos),
                          "months_to_half_damage": t50, "runs": runs})
        surfaces[sid] = bode_surface(spectra)
        curves[sid] = spectra

    dataset = {
        "meta": {
            "title": "Coating health of a steel girder: 8 inspection spots x 9 inspections",
            "disclaimer": ("One spectrum (bearing_n, month 12) comes from a real measurement made on "
                           "2025-11-12 with a PalmSens potentiostat; the app shows the model fitted to it, "
                           "with the measured points in 'measured'. All other spectra are SIMULATED by ageing "
                           "that fitted coating model, for demonstration."),
            "circuit": "Rs + [CPEc || (Rpo + [CPEdl || Rct])]",
            "health_rule": {"evaluated_at": "lowest frequency (0.1 Hz)", "healthy_min_ohm": HEALTHY_MIN,
                            "caution_min_ohm": CAUTION_MIN},
            "health_rgba": HEALTH_RGBA,
            "axes": {"x": {"quantity": "log10 frequency (Hz)", "range": LOGF_RANGE, "size_m": SIZE_X},
                     "y": {"quantity": "log10 |Z| (ohm)", "range": LOGZ_RANGE, "size_m": SIZE_Y},
                     "z_surface": {"quantity": "months", "range": [float(MONTHS[0]), float(MONTHS[-1])], "size_m": SIZE_Z},
                     "z_curves": {"quantity": "-phase (deg)", "range": PHASE_RANGE, "size_m": SIZE_Z}},
        },
        "fit_to_real_measurement": {"params": {k: float(f"{v:.5g}") for k, v in p_real.items()}, **stats},
        "frequencies_hz": np.round(FREQS, 6).tolist(),
        "inspections_months": MONTHS.tolist(),
        "locations": locations,
        "measured": {"location_id": ANCHOR[0], "month": ANCHOR[1],
                     "frequency_hz": f_real.round(6).tolist(),
                     "z_real_ohm": z_real.real.round(3).tolist(),
                     "z_imag_neg_ohm": (-z_real.imag).round(3).tolist()},
    }
    (OUT / "eis_dataset.json").write_text(json.dumps(dataset, indent=1), encoding="utf-8")

    # GLB models
    for sid, surf in surfaces.items():
        surf.export(MODELS / f"bode_surface_{sid}.glb")
        scene = trimesh.Scene()
        loc = next(l for l in locations if l["id"] == sid)
        for i, (run, z) in enumerate(zip(loc["runs"], curves[sid])):
            t = coloured(tube(spectrum_points(z), radius=0.0035), HEALTH_RGBA[run["health"]])
            scene.add_geometry(t, node_name=f"run_{i}_m{int(run['month'])}", geom_name=f"run_{i}")
        scene.export(MODELS / f"spectra_{sid}.glb")
    girder_scene().export(MODELS / "girder.glb")

    # quick self-checks
    for p in sorted(MODELS.glob("*.glb")):
        loaded = trimesh.load(p)
        geoms = loaded.geometry if isinstance(loaded, trimesh.Scene) else {"mesh": loaded}
        assert geoms and all(len(g.faces) > 0 for g in geoms.values()), p
        ext = loaded.extents
        assert np.all(ext < 1.5), (p, ext)
    for loc in locations:
        for r in loc["runs"]:
            assert np.all(np.isfinite(r["z_mag_ohm"])) and r["z_mag_lowest_f_ohm"] > 0
    print("checks ok:", len(list(MODELS.glob('*.glb'))), "GLB files")

    make_preview(f_real, z_real, p_real, stats, locations, curves)
    summary = {l["id"]: [r["health"][0].upper() for r in l["runs"]] for l in locations}
    for sid, h in summary.items():
        print(f"  {sid:11s} {' '.join(h)}")


def make_preview(f_real, z_real, p_real, stats, locations, curves) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig = plt.figure(figsize=(15, 10), dpi=110)
    fd = np.logspace(np.log10(f_real.max()), np.log10(f_real.min()), 200)
    zfit = coating_z(fd, p_real)

    ax = fig.add_subplot(2, 2, 1)
    ax.plot(z_real.real / 1e3, -z_real.imag / 1e3, "o", ms=5, label="measured (2025-11-12)")
    ax.plot(zfit.real / 1e3, -zfit.imag / 1e3, "-", label=f"fit, rel. RMSE {stats['rel_rmse']*100:.1f}%")
    ax.set_xlabel("Z' (kΩ)"); ax.set_ylabel("-Z'' (kΩ)"); ax.set_title("Real measurement vs coating-circuit fit")
    ax.set_aspect("equal", adjustable="datalim"); ax.legend(); ax.grid(alpha=0.3)

    ax = fig.add_subplot(2, 2, 2)
    ax.loglog(f_real, np.abs(z_real), "o", ms=5, label="|Z| measured")
    ax.loglog(fd, np.abs(zfit), "-", label="|Z| fit")
    ax2 = ax.twinx()
    ax2.semilogx(f_real, -np.degrees(np.angle(z_real)), "s", ms=4, color="tab:red", label="-phase measured")
    ax2.semilogx(fd, -np.degrees(np.angle(zfit)), "-", color="tab:red", alpha=0.7)
    ax.set_xlabel("Frequency (Hz)"); ax.set_ylabel("|Z| (Ω)"); ax2.set_ylabel("-phase (°)")
    ax.set_title("Bode: measured vs fit"); ax.legend(loc="lower left"); ax.grid(alpha=0.3, which="both")

    ax = fig.add_subplot(2, 2, 3, projection="3d")
    anchor = next(l for l in locations if l["id"] == ANCHOR[0])
    L, M = np.meshgrid(np.log10(FREQS), MONTHS)
    Zs = np.log10(np.array([r["z_mag_ohm"] for r in anchor["runs"]]))
    ph = np.array([r["phase_neg_deg"] for r in anchor["runs"]])
    ax.plot_surface(L, M, Zs, facecolors=plt.cm.viridis(ph / 90), linewidth=0, antialiased=True, shade=False)
    ax.set_xlabel("log10 f (Hz)"); ax.set_ylabel("month"); ax.set_zlabel("log10 |Z| (Ω)")
    ax.set_title(f"{anchor['name']}: |Z| landscape over 24 months\n(colour = phase; month 12 = real)")
    ax.view_init(elev=24, azim=-128)

    ax = fig.add_subplot(2, 2, 4)
    ax.axhspan(HEALTHY_MIN, 1e12, color="green", alpha=0.08)
    ax.axhspan(CAUTION_MIN, HEALTHY_MIN, color="orange", alpha=0.10)
    ax.axhspan(1e2, CAUTION_MIN, color="red", alpha=0.08)
    for l in locations:
        ax.semilogy(MONTHS, [r["z_mag_lowest_f_ohm"] for r in l["runs"]], "o-", ms=4, label=l["name"])
    ax.plot([ANCHOR[1]], [next(r for r in anchor["runs"] if r["month"] == ANCHOR[1])["z_mag_lowest_f_ohm"]],
            "k*", ms=16, label="real measurement")
    ax.set_xlabel("months in service"); ax.set_ylabel("|Z| at 0.1 Hz (Ω)")
    ax.set_title("8 spots on the girder: health over time (simulated except ★)")
    ax.legend(fontsize=7, ncol=2, loc="lower left"); ax.grid(alpha=0.3, which="both"); ax.set_ylim(1e3, 1e11)

    fig.tight_layout()
    fig.savefig(OUT / "preview.png")
    plt.close(fig)


if __name__ == "__main__":
    main()
