#!/usr/bin/env python3
"""E2b in-process key generation: energy per 1M keys (J), existing 7 conditions + X448 and four hybrids.
Usage: python3 e2b_hybrid_keygen_fig.py [outputfile.png|.pdf] [--wide]
  default: two stacked panels sized for \\textwidth (6.5 x 8.4 in), same y axis in both
  --wide : the single 14 in wide figure (revision 4)
Order mirrors each hybrid between its two parents (PQC in the middle of each block):
  panel (a): ML-KEM-512 | X25519 . X25519MLKEM768 . ML-KEM-768 . SecP256r1MLKEM768 . P-256
  panel (b): X448 . X448MLKEM1024 . ML-KEM-1024 . SecP384r1MLKEM1024 . P-384 | P-521
Values: J per 1M keys, delta (LIVE - NULL), mean +/- 95 % half-width, platform order PLATFORMS.
  Existing seven conditions: dissertation E2b Table 5.3 (3 repeats, 300 s runs); RISC-V P-256 and P-521 from the 12 Dec top-up session (6 repeats).
  New five conditions: e2_report.md of ~/report-e2b-ext-11dec (e2_analyse v20261021.1240; extension sessions,
  600 s runs; repeats: Pi 5 4, CM5 5, RISC-V 5, PC 5, Mac 4); J/key x 1e6, half-width = the report's 95 % interval.
Flag (third item) = 1 when the half-width is above the 10 % convergence limit (marked with a dagger).
"""
import sys
import math
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patheffects as pe
from matplotlib.patches import Patch

PLATFORMS = ["Pi 5", "Pi-CM5", "RISC-V", "N97 PC", "Mac mini M4"]

DATA = {
    # existing (dissertation Table 5.3)
    "X25519":      [(41.9, 1.5, 0), (37.4, 0.84, 0), (101, 5.2, 0), (161, 2.3, 0), (120, 3.7, 0)],
    "P-256":       [(37.3, 1.3, 0), (34.3, 1.5, 0), (1850, 33, 0), (123, 1.8, 0), (81.9, 0.42, 0)],
    "P-384":       [(1590, 18, 0), (1500, 39, 0), (3690, 330, 0), (4100, 19, 0), (3090, 120, 0)],
    "P-521":       [(4030, 100, 0), (3650, 180, 0), (4990, 130, 0), (9490, 170, 0), (7320, 200, 0)],
    "ML-KEM-512":  [(36.4, 1.3, 0), (33.1, 1.5, 0), (105, 5.9, 0), (145, 0.77, 0), (96.8, 3.3, 0)],
    "ML-KEM-768":  [(52.9, 1.1, 0), (47.8, 2.9, 0), (163, 3.9, 0), (207, 2.9, 0), (145, 5.2, 0)],
    "ML-KEM-1024": [(75.2, 1.5, 0), (68.0, 2.7, 0), (237, 12, 0), (304, 3.2, 0), (208, 6.4, 0)],
    # new (extension)
    "X448":               [(392.7, 2.605, 0), (362.0, 3.231, 0), (561.3, 13.55, 0), (1183, 5.669, 0), (158.5, 1.529, 0)],
    "X25519MLKEM768":     [(92.03, 1.007, 0), (83.12, 1.066, 0), (276.7, 5.025, 0), (361.8, 2.041, 0), (269.3, 0.7249, 0)],
    "SecP256r1MLKEM768":  [(93.27, 1.954, 0), (84.51, 0.876, 0), (2032, 51.58, 0), (323.4, 1.686, 0), (228.4, 3.492, 0)],
    "X448MLKEM1024":      [(474.4, 2.74, 0), (425.2, 2.287, 0), (785.4, 7.292, 0), (1483, 7.829, 0), (363.6, 7.221, 0)],
    "SecP384r1MLKEM1024": [(1672, 21.36, 0), (1516, 14.55, 0), (3990, 93.33, 0), (4406, 9.071, 0), (3297, 14.09, 0)],
}

# left to right; None = gap between blocks
PANEL_A = ["ML-KEM-512", None, "X25519", "X25519MLKEM768", "ML-KEM-768", "SecP256r1MLKEM768", "P-256"]
PANEL_B = ["X448", "X448MLKEM1024", "ML-KEM-1024", "SecP384r1MLKEM1024", "P-384", None, "P-521"]
WIDE = PANEL_A + [None] + PANEL_B

FAMILY = {c: "PQC" for c in ("ML-KEM-512", "ML-KEM-768", "ML-KEM-1024")}
FAMILY.update({c: "Hybrid" for c in ("X25519MLKEM768", "SecP256r1MLKEM768", "X448MLKEM1024", "SecP384r1MLKEM1024")})
TINT = {"Classical": "#f9dde6", "PQC": "#dde9f7", "Hybrid": "#f8e08e"}
LABEL = {"X25519MLKEM768": "X25519\nMLKEM768", "SecP256r1MLKEM768": "SecP256r1\nMLKEM768",
         "X448MLKEM1024": "X448\nMLKEM1024", "SecP384r1MLKEM1024": "SecP384r1\nMLKEM1024"}
COLOURS = ["#000000", "#0072B2", "#CC79A7", "#009E73", "#D55E00"]
YLIM = (10, 3e4)


def sig3(v):
    """mean to 3 significant figures, thousands separated"""
    d = math.floor(math.log10(v))
    if d >= 3:
        return "{:,.0f}".format(round(v, -(d - 2)))
    return "{:.{p}f}".format(v, p=max(0, 2 - d))


def draw(ax, order, w, vfont, tfont, wide):
    xs, conds, pos = [], [], 0.0
    for c in order:
        if c is None:
            pos += 0.45
            continue
        xs.append(pos); conds.append(c); pos += 1.0
    x = np.array(xs)
    for xi, c in zip(x, conds):
        ax.axvspan(xi - 0.5, xi + 0.5, color=TINT[FAMILY.get(c, "Classical")], zorder=0, lw=0)
    for i, p in enumerate(PLATFORMS):
        m = np.array([DATA[c][i][0] for c in conds])
        e = np.array([DATA[c][i][1] for c in conds])
        bc = ax.bar(x + (i - 2) * w, m, w, yerr=e, capsize=1.6, label=p, color=COLOURS[i],
                    error_kw={"lw": 0.7}, zorder=3)
        # white halo round the error bars so they show on the dark bars (Pi 5 black, CM5 blue)
        halo = [pe.Stroke(linewidth=1.7, foreground="white"), pe.Normal()]
        for ln in bc.errorbar.lines[1]:
            ln.set_path_effects(halo)
        for lc in bc.errorbar.lines[2]:
            lc.set_path_effects(halo)
        for xi, c in zip(x, conds):
            mean, hw, flag = DATA[c][i]
            ax.annotate(("† " if flag else "") + sig3(mean), (xi + (i - 2) * w, mean + hw),
                        xytext=(0, 6), textcoords="offset points", rotation=90,
                        ha="center", va="bottom", fontsize=vfont, zorder=5)
    ax.set_yscale("log")
    ax.set_ylim(*YLIM)
    ax.set_xlim(x[0] - 0.55, x[-1] + 0.55)
    ax.set_xticks(x)
    ax.set_xticklabels([LABEL.get(c, c) for c in conds], fontsize=tfont)
    ax.tick_params(axis="y", labelsize=tfont)
    ax.set_ylabel("Energy per 1M keys (J, log scale)", fontsize=tfont + 1)
    ax.grid(axis="y", which="major", alpha=0.3, zorder=1)


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    wide = "--wide" in sys.argv
    out = args[0] if args else ("e2b_keygen_energy_ext_wide.png" if wide else "e2b_keygen_energy_ext.png")
    fam = [Patch(facecolor=TINT[k], edgecolor="#bbbbbb", label=k) for k in ("Classical", "PQC", "Hybrid")]
    note1 = "Existing conditions: 3 repeats, 300 s runs. X448 and hybrids: 4–5 repeats (Pi 5, Mac 4), 600 s runs."
    note2 = "Bars start at 10 J; labels are the mean."
    title = "In-process key generation energy (E2b, with X448 and hybrids): delta over idle, mean ± 95 % interval"

    if wide:
        fig, ax = plt.subplots(figsize=(14, 5.6), dpi=200)
        draw(ax, WIDE, 0.16, 7.8, 8, True)
        ax.set_title(title)
        h, _ = ax.get_legend_handles_labels()
        leg1 = ax.legend(handles=h, ncol=5, frameon=False, loc="upper left", fontsize=8)
        ax.add_artist(leg1)
        ax.legend(handles=fam, ncol=3, frameon=False, loc="upper left", bbox_to_anchor=(0.0, 0.915), fontsize=8)
        fig.tight_layout()
        fig.subplots_adjust(bottom=0.14)
        fig.text(0.01, 0.01, note1, ha="left", va="bottom", fontsize=7)
        fig.text(0.99, 0.01, note2, ha="right", va="bottom", fontsize=7)
    else:
        fig, (axa, axb) = plt.subplots(2, 1, figsize=(6.5, 8.4), dpi=300)
        draw(axa, PANEL_A, 0.165, 6.3, 6.5, False)
        draw(axb, PANEL_B, 0.165, 6.3, 6.5, False)
        for ax, tag in ((axa, "(a)"), (axb, "(b)")):
            ax.text(0.008, 0.975, tag, transform=ax.transAxes, ha="left", va="top", fontsize=8, fontweight="bold")
        h, _ = axa.get_legend_handles_labels()
        fig.legend(handles=h, ncol=5, frameon=False, loc="upper center", bbox_to_anchor=(0.5, 0.985), fontsize=7.5)
        fig.legend(handles=fam, ncol=3, frameon=False, loc="upper center", bbox_to_anchor=(0.5, 0.958), fontsize=7.5)
        fig.tight_layout(rect=(0, 0.02, 1, 0.94))
        fig.text(0.01, 0.006, note2, ha="left", va="bottom", fontsize=5.8)
    fig.savefig(out)
    print("wrote", out)


main()
