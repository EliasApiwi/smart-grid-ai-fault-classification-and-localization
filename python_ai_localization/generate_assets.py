"""Generate the five 300 DPI engineering figures into ../assets and benchmark_results.json."""
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pywt
from matplotlib.patches import Circle, FancyBboxPatch, Rectangle

import line_sim as ls
import wavelet_ai_pipeline as pipe

ASSETS = Path(__file__).resolve().parent.parent / "assets"
ASSETS.mkdir(exist_ok=True)
DPI = 300
plt.rcParams.update({"font.family": "DejaVu Sans", "axes.grid": True, "grid.alpha": 0.3})


def fig_single_line():
    fig, ax = plt.subplots(figsize=(14, 8.2))
    ax.set_xlim(0, 100); ax.set_ylim(0, 60); ax.axis("off")
    fig.patch.set_facecolor("#0b1620"); ax.set_facecolor("#0b1620")
    c, t = "#7fe0ff", "#e8f1f7"
    ax.text(50, 57, "225 kV / 110 kV, 50 Hz, 100 km Transmission Line  |  Single-Line Diagram & 6-Language Architecture",
            ha="center", color=t, fontsize=13, weight="bold")
    # source bus, line, remote bus
    ax.plot([4, 4], [38, 50], color=c, lw=4); ax.text(4, 52, "Bus A (225 kV)", color=t, ha="center", fontsize=9)
    ax.plot([96, 96], [38, 50], color=c, lw=4); ax.text(96, 52, "Bus B (225 kV)", color=t, ha="center", fontsize=9)
    ax.plot([4, 96], [44, 44], color=c, lw=2.2)
    for x, lab in [(14, "CB-A"), (86, "CB-B")]:
        ax.add_patch(Rectangle((x - 1.2, 42.8), 2.4, 2.4, fc="#0b1620", ec="#ffd166", lw=2)); ax.text(x, 47, lab, color="#ffd166", ha="center", fontsize=8)
    for x in (22, 78):
        ax.add_patch(Circle((x, 41), 1.3, fc="none", ec="#a0ff9c", lw=1.5)); ax.add_patch(Circle((x + 1.6, 41), 1.3, fc="none", ec="#a0ff9c", lw=1.5))
        ax.plot([x, x], [41.8, 44], color="#a0ff9c", lw=1)
    ax.text(22.8, 37.8, "Line CT / CVT", color="#a0ff9c", ha="center", fontsize=8)
    ax.text(78.8, 37.8, "Line CT / CVT", color="#a0ff9c", ha="center", fontsize=8)
    ax.annotate("", xy=(64.2 + 4 * 0.92, 44), xytext=(64.2 + 4 * 0.92, 50), arrowprops=dict(arrowstyle="->", color="#ff5a5f", lw=2))
    ax.text(64.2 + 4 * 0.92, 51, "Fault F1 @ 64.2 km", color="#ff5a5f", ha="center", fontsize=9, weight="bold")
    ax.text(38, 45.2, "R=0.03 ohm/km  L=1.02 mH/km  C=11.5 nF/km  (Z1)   |   100 km", color=t, ha="center", fontsize=8.5)
    boxes = [
        (3, 4, "FPGA DFR\nVerilog HDL\n20 kHz db4 wavelet\ntransient trigger", "#1f6f8b"),
        (21, 4, "Protection IED\nC++17\nFortescue I0/I1/I2\nANSI 21 Mho / 50", "#2a9d8f"),
        (39, 4, "Bay PLC\nIEC 61131-3 ST\nANSI 79 / 25 / 86\nSP/TP auto-recloser", "#8a5cc2"),
        (57, 4, "Python AI engine\ndb4 D1-D4 + I0\nRF classifier\nGB distance regressor", "#c9772b"),
        (75, 4, "Control-room HMI\nTypeScript+HTML5\nfault pin (km)\nbreaker status", "#b5446e"),
    ]
    for x, y, txt, col in boxes:
        ax.add_patch(FancyBboxPatch((x, y), 17, 17, boxstyle="round,pad=0.4", fc=col, ec="white", lw=1.2, alpha=0.92))
        ax.text(x + 8.5, y + 8.5, txt, color="white", ha="center", va="center", fontsize=8.6, weight="bold")
    for i in range(4):
        ax.annotate("", xy=(boxes[i + 1][0] - 0.3, 12.5), xytext=(boxes[i][0] + 17.3, 12.5), arrowprops=dict(arrowstyle="->", color="white", lw=1.6))
    ax.text(50, 24.5, "MATLAB/Octave distributed-parameter model (lattice traveling waves) generates the training waveforms",
            color="#ffd166", ha="center", fontsize=9, style="italic")
    for x in (11.5,):
        ax.annotate("", xy=(x, 21.5), xytext=(22, 40), arrowprops=dict(arrowstyle="->", color=c, lw=1, ls="--"))
    ax.annotate("", xy=(29.5, 21.5), xytext=(23, 40), arrowprops=dict(arrowstyle="->", color=c, lw=1, ls="--"))
    ax.text(50, 1.2, "Signal chain: CT/CVT -> DFR (trigger) -> IED (trip) -> PLC (reclose) -> AI (class + km) -> HMI", color=t, ha="center", fontsize=9)
    fig.savefig(ASSETS / "smart_grid_ai_dfr_single_line.png", dpi=DPI, facecolor=fig.get_facecolor()); plt.close(fig)


def fig_oscillogram():
    rng = np.random.default_rng(3)
    sig, inc = ls.simulate("AG", 64.2, 40.0, 5.0, rng)
    t = (np.arange(sig.shape[1]) - inc) / ls.FS * 1e3
    i0 = sig.sum(axis=0) / 3
    xs = sig[0]
    fig, axs = plt.subplots(5, 1, figsize=(12, 10), sharex=True)
    for p, (lab, col) in enumerate([("Ia", "#d62828"), ("Ib", "#e9b800"), ("Ic", "#1d4ed8")]):
        axs[p].plot(t, sig[p] / 1e3, color=col, lw=1); axs[p].set_ylabel(f"{lab} [kA]")
    axs[3].plot(t, i0 / 1e3, color="#555", lw=1); axs[3].set_ylabel("I0 [kA]")
    cA = pywt.swt(xs, "db4", level=1)[0][1]
    cA[:12] = 0; cA[-12:] = 0   # suppress periodic-boundary edge artifacts
    d1 = np.abs(cA)
    axs[4].plot(t, cA / 1e3, color="#7b2cbf", lw=1)
    axs[4].set_ylabel("db4 D1 [kA]"); axs[4].set_xlabel("time relative to fault inception [ms]")
    for a in axs:
        a.axvline(0, color="red", ls="--", lw=1)
    axs[0].set_title("DFR oscillogram: AG fault at 64.2 km (Rf = 5 ohm, inception 40 deg), 20 kHz sampling")
    axs[4].annotate("inception", xy=(0, d1.max() / 1e3 * 0.9), xytext=(2.5, d1.max() / 1e3 * 0.9), color="red", arrowprops=dict(arrowstyle="->", color="red"))
    fig.tight_layout(); fig.savefig(ASSETS / "three_phase_fault_oscillogram_dwt.png", dpi=DPI); plt.close(fig)


def fig_confusion(out):
    cm = out["cm"].astype(float)
    cmn = cm / cm.sum(axis=1, keepdims=True)
    fig, ax = plt.subplots(figsize=(9, 8))
    im = ax.imshow(cmn, cmap="Blues", vmin=0, vmax=1)
    ax.set_xticks(range(11)); ax.set_yticks(range(11)); ax.set_xticklabels(ls.CLASSES, rotation=45); ax.set_yticklabels(ls.CLASSES)
    ax.grid(False)
    for i in range(11):
        for j in range(11):
            ax.text(j, i, f"{cmn[i, j]:.2f}", ha="center", va="center", color="white" if cmn[i, j] > 0.5 else "black", fontsize=8)
    ax.set_xlabel("Predicted class"); ax.set_ylabel("True class")
    ax.set_title(f"Normalized confusion matrix (held-out set, n={int(cm.sum())}, accuracy={out['res']['accuracy'] * 100:.2f}%)")
    fig.colorbar(im, fraction=0.046); fig.tight_layout(); fig.savefig(ASSETS / "fault_classification_confusion_matrix.png", dpi=DPI); plt.close(fig)


def fig_regression(out):
    d, p = out["d_true"], out["d_pred"]
    fig, axs = plt.subplots(1, 2, figsize=(13, 5.5))
    axs[0].scatter(d, p, s=8, alpha=0.6, color="#1d4ed8"); axs[0].plot([0, 100], [0, 100], "r--", lw=1)
    axs[0].set_xlabel("Actual fault distance [km]"); axs[0].set_ylabel("AI predicted distance [km]")
    axs[0].set_title(f"Fault distance regression, MAE = {out['res']['distance_mae_km']:.3f} km")
    err = p - d
    axs[1].hist(err, bins=50, color="#2a9d8f", edgecolor="white")
    axs[1].axvline(0, color="k", lw=1)
    axs[1].set_xlabel("Error (predicted - actual) [km]"); axs[1].set_ylabel("count")
    axs[1].set_title(f"Error distribution, 95th pct |err| = {out['res']['distance_p95_abs_err_km']:.2f} km")
    fig.tight_layout(); fig.savefig(ASSETS / "fault_distance_km_regression.png", dpi=DPI); plt.close(fig)


def fig_mho_recloser():
    z1 = ls.Z1_KM * ls.LINE_KM
    zr = 0.8 * z1
    ang = np.angle(zr); r = abs(zr) / 2
    th = np.linspace(0, 2 * np.pi, 400)
    cx, cy = (zr / 2).real, (zr / 2).imag
    fig, axs = plt.subplots(1, 2, figsize=(14, 5.8))
    ax = axs[0]
    ax.plot(cx + r * np.cos(th), cy + r * np.sin(th), color="#2a9d8f", lw=2, label="Zone 1 Mho (80% of line)")
    z2 = 1.2 * z1; ax.plot((z2 / 2).real + abs(z2) / 2 * np.cos(th), (z2 / 2).imag + abs(z2) / 2 * np.sin(th), color="#e9b800", lw=1.5, ls="--", label="Zone 2 Mho (120%)")
    ax.plot([0, z1.real], [0, z1.imag], color="gray", ls=":", label="Line impedance")
    rng = np.random.default_rng(5)
    t = np.linspace(0, 1, 40)
    load_z = 60 * np.exp(1j * np.deg2rad(18)) * 1.0
    fz = 64.2 * ls.Z1_KM + 5.0
    traj = load_z * (1 - t) ** 3 + fz * (1 - (1 - t) ** 3) + (rng.normal(0, 0.25, 40) + 1j * rng.normal(0, 0.25, 40)) * (1 - t)
    ax.plot(traj.real, traj.imag, "-o", ms=3, color="#d62828", label="Apparent Z trajectory (AG fault, 64.2 km)")
    ax.plot(load_z.real, load_z.imag, "ks"); ax.annotate("load", (load_z.real, load_z.imag), xytext=(5, 5), textcoords="offset points")
    ax.plot(fz.real, fz.imag, "r*", ms=14); ax.annotate("enters Zone 1", (fz.real, fz.imag), xytext=(10, -15), textcoords="offset points", color="#d62828")
    ax.axhline(0, color="k", lw=0.6); ax.axvline(0, color="k", lw=0.6); ax.set_aspect("equal")
    ax.set_xlabel("R [ohm]"); ax.set_ylabel("X [ohm]"); ax.set_title("ANSI 21 Mho distance relay, R-X plane"); ax.legend(fontsize=8, loc="lower right")
    ax = axs[1]
    # single-pole auto-reclose sequence (breaker pole A) with dead time and successful reclose
    tt = np.array([0, 0, 0.0064, 0.0064, 0.0064 + 0.0, 0.0, 0.0])
    ev = [(-0.05, 1), (0.0, 1), (0.0064, 1), (0.0064, 0), (0.8, 0), (0.8, 1), (1.4, 1)]
    ax.step([e[0] for e in ev], [e[1] * 1 + 3.0 for e in ev], where="post", color="#1d4ed8", label="Pole A breaker (1 = closed)")
    fault = [(-0.05, 0), (0.0, 0), (0.0, 1), (0.0064 + 0.025, 1), (0.0064 + 0.025, 0), (1.4, 0)]
    ax.step([e[0] for e in fault], [e[1] + 1.5 for e in fault], where="post", color="#d62828", label="Fault current present")
    trip = [(-0.05, 0), (0.0064, 0), (0.0064, 1), (0.1, 1), (0.1, 0), (1.4, 0)]
    ax.step([e[0] for e in trip], [e[1] for e in trip], where="post", color="#e9b800", label="Trip command (6.4 ms)")
    ax.axvspan(0.0064, 0.8, color="#8a5cc2", alpha=0.15); ax.text(0.4, 4.35, "SP dead time 0.8 s\n(ANSI 25 sync-check OK)", ha="center", color="#8a5cc2", fontsize=9)
    ax.set_yticks([]); ax.set_xlabel("time [s]"); ax.set_title("ANSI 79 single-pole auto-recloser sequence"); ax.legend(fontsize=8, loc="center right")
    ax.set_ylim(-0.3, 5)
    fig.tight_layout(); fig.savefig(ASSETS / "ansi21_impedance_mho_and_recloser_sequence.png", dpi=DPI); plt.close(fig)


if __name__ == "__main__":
    out = pipe.train_and_evaluate()
    (Path(__file__).parent / "benchmark_results.json").write_text(json.dumps(out["res"], indent=2))
    print(json.dumps(out["res"], indent=2))
    fig_single_line(); fig_oscillogram(); fig_confusion(out); fig_regression(out); fig_mho_recloser()
    print("figures written to", ASSETS)
