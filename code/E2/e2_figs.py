#!/usr/bin/env python3
"""
e2_figs.py -- E2 figures for the dissertation (Ch 5, E2 / E2b), from e2_summary.csv.

Usage:  python3 e2_figs.py E2_SUMMARY.csv OUTDIR [--method shell|library] [--tag e2] [--quant-floor] [--per 1000|1000000]
                    [--ymin-energy N]            (default --per 1000000: energy and time per 1M keys)
        python3 e2_figs.py E2_SUMMARY.csv OUTDIR --sweep [--tag e2c] [--per ...] [--quant-floor] [--auto-y] [--platforms P ...] [--watermark TEXT]
  --sweep        the E2c clock-sweep figures instead (library rows with a clock): <tag>_delta.pdf and <tag>_gross.pdf, a grid of panels
                 (X25519, P-256, ML-KEM-512, ML-KEM-768, ML-DSA-65), one line per platform against the pinned clock (x 800 to 3600 MHz).
                 Delta = the energy the keygen causes (LIVE - NULL, bars = 95 % interval), gross = LIVE energy including the idle baseline.
                 Y ranges are fixed in two groups (YFIX): P-256 and ML-DSA-65 together, the other three together, tops on an unlabelled
                 minor tick; --auto-y scales each panel to its own data. Open marker = not converged. --watermark writes TEXT across each
                 figure (mock-ups).
  --method       which rows to draw (default shell); clock-sweep rows (freq_mhz set) are never drawn here
  --tag          file prefix (default e2; use e2b for the library figures)
  --per          keys the time and energy axes refer to (default 1000; 1000000 for J per 1M keys)
  --ymin-energy  lower limit of the energy axis on the main (non-RSA) figure when a whole power of ten leaves too much empty space
  --quant-floor  draw the larger of the t-interval and the meter-step half-width (see e2_tables.py)
  OUTDIR receives:
    <tag>_time.pdf    mean time per key (log axis) by condition and platform. Marker = mean (total time / total keys);
                      bar = from the shortest key to the median 95th-percentile key time.
    <tag>_energy.pdf  joules per 1000 keys (both methods; 1 J per 1000 keys = 1 mJ per key). Log axis, 95 % interval across repeats.
                      An open marker is a condition that has not converged (half-width above the limit set in
                      e2_analyse.py) or has a single repeat (no interval drawn).

Source data for both is e2_summary.csv. Same palette and markers as the E1 figures. A value at or below zero
(possible when the delta is within the meter's 3.6 J step) cannot be drawn on a log axis; it is listed on the console.
Condition order (left to right): X25519, P-256, P-384, P-521, secp160r1, then ML-KEM, ML-DSA.
When RSA is present it is drawn on its own pair of figures (<tag>_rsa_time.pdf, <tag>_rsa_energy.pdf) together with P-521,
ML-KEM-1024 and ML-DSA-87 for scale. Each y axis starts at the whole power of ten below its lowest marker and ends just above the highest point.
Platform label "Pi-CM5" marks the Compute Module 5 as the same family as the Pi 5.
"""
import csv
import datetime
import hashlib
import math
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import NullFormatter

PLATS = ["DUT-Pi5", "DUT-CM5", "DUT-RISCV", "DUT-PC", "DUT-Mac"]
SHORT = {"DUT-Pi5": "Pi 5", "DUT-CM5": "Pi-CM5", "DUT-Mac": "Mac mini M4", "DUT-PC": "N97 PC", "DUT-RISCV": "RISC-V"}
COL = {"DUT-Pi5": "#000000", "DUT-CM5": "#0072B2", "DUT-Mac": "#D55E00", "DUT-PC": "#009E73", "DUT-RISCV": "#CC79A7"}
MRK = {"DUT-Pi5": "o", "DUT-CM5": "s", "DUT-Mac": "D", "DUT-PC": "^", "DUT-RISCV": "v"}
ALL_CONDS = ["X25519", "P-256", "P-384", "P-521", "secp160r1", "ML-KEM-512", "ML-KEM-768", "ML-KEM-1024",
             "ML-DSA-44", "ML-DSA-65", "ML-DSA-87",
             "RSA-1024", "RSA-2048", "RSA-3072", "RSA-4096", "RSA-7680", "RSA-15360"]
PITCH = 1.33                                      # distance between neighbouring conditions (was 1.0; 21 Oct: wider gaps)
ALL_CONDS += ["X448", "X25519MLKEM768", "SecP256r1MLKEM768", "SecP384r1MLKEM1024", "X448MLKEM1024"]   # 10 Dec 2026: E2b extension labels
GAPS_CORE = {"ML-KEM-512": 0.6}                  # extra space before these groups (shell and library figures)
GAPS_CORE["X448"] = 0.6
RSA_REF = ["P-521", "ML-KEM-1024", "ML-DSA-87"]   # the most expensive of each family, drawn beside RSA for scale
GAPS_RSA = {"ML-KEM-1024": 0.6, "ML-DSA-87": 0.6, "RSA-1024": 0.6}
FIGS_VERSION = "v20261022.1100"
XTICKS = [800, 1200, 1600, 2000, 2400, 2800, 3200, 3600]       # sweep figures: same x axis on every panel
SWEEP_CONDS = ["X25519", "P-256", "ML-KEM-512", "ML-KEM-768", "ML-DSA-65"]
# Sweep y ranges (J per 1M keys), fixed in two groups so every panel of a group is comparable. Group A = the two expensive
# conditions on the slower boards (P-256 on the RISC-V, ML-DSA-65), group B = the rest. Tops sit on a log minor tick.
GROUP_A = ("P-256", "ML-DSA-65")
YFIX = {"delta": {"A": (10, 3000), "B": (10, 600)}, "gross": {"A": (100, 40000), "B": (100, 4000)}}
OPT = {"method": "shell", "tag": None, "quant": False, "per": 1000000, "ymin_energy": None, "sweep": False, "mark": None, "auto_y": False, "plats": None}


def f(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def load(path):
    rows = {}
    for r in csv.DictReader(open(path, newline="")):
        if (r.get("method") or "shell") != OPT["method"] or (r.get("freq_mhz") or "").strip():
            continue
        rows[(r["platform"], r["label"])] = r
    return rows


def positions(conds, gaps):
    x, pos = 0.0, {}
    for c in conds:
        if c in gaps and x > 0:
            x += gaps[c]
        pos[c] = x
        x += PITCH
    return pos


def frame(ax, pos, conds, ylabel, plats, gaps, lowest, ylow=None):
    ax.set_xticks([pos[c] for c in conds])
    ax.set_xticklabels(conds, rotation=55, ha="right", fontsize=7)
    ax.set_xlim(-0.7, max(pos.values()) + 0.7)
    ax.set_yscale("log")
    ax.set_ylabel(ylabel)
    ax.grid(axis="y", which="major", color="0.88", lw=0.5)
    for c in gaps:
        if c in pos and pos[c] > 0:
            ax.axvline(pos[c] - 0.5 - gaps[c] / 2, color="0.75", lw=0.6, ls=":")
    top = ax.dataLim.y1 * 1.25                              # bottom: whole power of ten below the lowest marker (set by caller); top floats just above the data
    ax.set_ylim(ylow if ylow else 10 ** math.floor(math.log10(lowest)), top)
    if ylow and ylow != 10 ** math.floor(math.log10(ylow)):   # bottom is not a power of ten: one 5x10^3-style label for it, decades as usual
        decades = [e for e in range(-3, 15) if ylow < 10 ** e <= top]
        ax.set_yticks([ylow] + [10 ** e for e in decades])
        e0 = int(math.floor(math.log10(ylow)))
        ax.set_yticklabels(["$%g\\times10^{%d}$" % (ylow / 10 ** e0, e0)] + ["$10^{%d}$" % e for e in decades])
        ax.yaxis.set_minor_formatter(NullFormatter())
    ax.legend(handles=[plt.Line2D([], [], marker=MRK[p], color=COL[p], ls="", ms=4.5, label=SHORT[p]) for p in plats],
              loc="lower center", bbox_to_anchor=(0.5, 1.0), ncol=5, fontsize=7, frameon=False)


def offset(i, n):
    return (i - (n - 1) / 2) * 0.15


def interval(r):
    """(low, high) of the 95 % interval in J per 1000 keys, or (None, None)."""
    v, h = f(r["J_per_1000_keys"]), f(r["ci95_halfwidth"])
    if h is None or v is None:
        return None, None
    if OPT["quant"]:
        h = max(h, f(r.get("meter_step_ci95_J_per_key")) or 0.0)
    return v - h * 1000, v + h * 1000


def draw(rows, conds, plats, sfx, gaps, skipped, out):
    pos = positions(conds, gaps)
    per = OPT["per"]
    sc = per / 1000.0                                           # summary energy is J per 1000 keys (Patterson2025 unit)
    lab = {1000: "1000 keys", 1000000: "1M keys"}.get(per, "%d keys" % per)

    tvals, evals = [], []
    # ---- time per key
    fig, ax = plt.subplots(figsize=(6.3, 4.0))
    for i, p in enumerate(plats):
        for c in conds:
            r = rows.get((p, c))
            if not r:
                continue
            m, lo, hi = [None if v is None else v * per for v in (f(r["s_per_key"]), f(r["iter_min_s"]), f(r["iter_p95_s_median"]))]
            x = pos[c] + offset(i, len(plats))
            if lo and hi:
                ax.plot([x, x], [lo, max(hi, m)], color=COL[p], lw=0.9, alpha=0.8)
            ax.plot(x, m, MRK[p], color=COL[p], ms=3.4)
            tvals.append(m)
    frame(ax, pos, conds, "Time per %s (s)" % lab, plats, gaps, min(tvals))
    fig.tight_layout()
    fig.savefig(out / (OPT["tag"] + sfx + "_time.pdf"))
    plt.close(fig)

    # ---- energy
    fig, ax = plt.subplots(figsize=(6.3, 4.0))
    for i, p in enumerate(plats):
        for c in conds:
            r = rows.get((p, c))
            if not r:
                continue
            v = f(r["J_per_1000_keys"])
            lo, hi = interval(r)
            if v is None or v <= 0:
                skipped.append((p, c, v))
                continue
            x = pos[c] + offset(i, len(plats))
            open_ = bool(r["not_converged"]) or lo is None
            if lo is not None and hi is not None:
                ax.plot([x, x], [max(lo, v * 0.02) * sc, hi * sc], color=COL[p], lw=0.9, alpha=0.8)
                ax.plot([x - 0.04, x + 0.04], [max(lo, v * 0.02) * sc] * 2, color=COL[p], lw=0.8)
                ax.plot([x - 0.04, x + 0.04], [hi * sc] * 2, color=COL[p], lw=0.8)
            ax.plot(x, v * sc, MRK[p], color=COL[p], ms=3.6, mfc="white" if open_ else COL[p], mew=0.8)
            evals.append(v * sc)
    frame(ax, pos, conds, "Energy per %s (J)" % lab, plats, gaps, min(evals),
          OPT["ymin_energy"] if not sfx else None)
    fig.tight_layout()
    fig.savefig(out / (OPT["tag"] + sfx + "_energy.pdf"))
    plt.close(fig)


def sweep_panel(ax, rows, cond, plats, key, bars, sc, ylim=None):   # ylim in J per 1M keys (scaled by sc/1000)
    vals, tops = [], []
    for k, p in enumerate(plats):
        pts = sorted((m, r) for (pp, c, m), r in rows.items() if pp == p and c == cond)
        xs, ys = [], []
        for m, r in pts:
            v = f(r[key])
            if v is None or v <= 0:
                continue
            v *= sc
            xs.append(m); ys.append(v); vals.append(v); tops.append(v)
            if bars:
                h = f(r["ci95_halfwidth"])
                if OPT["quant"]:
                    h = max(h or 0.0, f(r.get("meter_step_ci95_J_per_key")) or 0.0) if h is not None else None
                if h is not None:
                    h *= 1000.0 * sc
                    ax.plot([m, m], [max(v - h, v * 0.02), v + h], color=COL[p], lw=0.8, alpha=0.8, zorder=1)
                    tops.append(v + h)
        ax.plot(xs, ys, color=COL[p], lw=0.8, zorder=2)
        for m, v in zip(xs, ys):
            r = rows[(p, cond, m)]
            op = bool(r.get("not_converged")) or (bars and f(r["ci95_halfwidth"]) is None)
            ax.plot(m, v, MRK[p], color=COL[p], ms=3.8, mfc="white" if op else COL[p], mew=0.8, zorder=3)
    if not vals:
        return
    ax.set_yscale("log")
    ax.set_ylim(ylim[0] * sc / 1000.0, ylim[1] * sc / 1000.0) if ylim else ax.set_ylim(10 ** math.floor(math.log10(min(vals))), max(tops) * 1.25)
    ax.yaxis.set_minor_formatter(NullFormatter())
    ax.grid(axis="y", which="major", color="0.88", lw=0.5)
    ax.set_title(cond, fontsize=8)


def sweep_figure(rows, conds, plats, key, bars, name, out, kind=None):
    sc = OPT["per"] / 1000.0
    ncol = 3
    nrow = math.ceil((len(conds) + 1) / ncol)                 # one extra cell for the legend
    fig, axs = plt.subplots(nrow, ncol, figsize=(6.3, 2.2 * nrow), sharex=True)
    axs = axs.ravel()
    for ax, c in zip(axs, conds):
        sweep_panel(ax, rows, c, plats, key, bars, sc, None if (kind is None or OPT["auto_y"]) else YFIX[kind]["A" if c in GROUP_A else "B"])
    for ax in axs[len(conds) + 1:]:
        ax.set_visible(False)
    lg = axs[len(conds)]
    lg.axis("off")
    lg.legend(handles=[plt.Line2D([], [], marker=MRK[p], color=COL[p], lw=0.8, ms=4.5, label=SHORT[p]) for p in plats],
              loc="center", fontsize=7.5, frameon=False)
    lab = {1000: "1000 keys", 1000000: "1M keys"}.get(OPT["per"], "%d keys" % OPT["per"])
    for i, ax in enumerate(axs[:len(conds)]):
        if i % ncol == 0:
            ax.set_ylabel("Energy per %s (J)" % lab)
        if i >= len(conds) - ncol or True:
            ax.tick_params(labelbottom=True)
            ax.set_xlim(700, 3700)
            ax.set_xticks(XTICKS)
            ax.set_xticklabels([str(t) for t in XTICKS], rotation=45, ha="right", fontsize=7)
            ax.set_xlabel("Pinned clock (MHz)", fontsize=7.5)
    if OPT["mark"]:
        fig.text(0.5, 0.5, OPT["mark"], fontsize=30, color="0.5", alpha=0.25, rotation=25, ha="center", va="center", zorder=10)
    fig.tight_layout()
    fig.savefig(out / name)
    plt.close(fig)


def sweep_main(path, out):
    rows = {}
    for r in csv.DictReader(open(path, newline="")):
        m = f(r.get("freq_mhz"))
        if m is None or (r.get("method") or "shell") != "library":
            continue
        rows[(r["platform"], r["label"], round(m, 1))] = r
    plats = [p for p in PLATS if any(k[0] == p for k in rows) and (OPT["plats"] is None or p in OPT["plats"])]
    conds = [c for c in SWEEP_CONDS if any(k[1] == c for k in rows)]
    if not rows or not plats:
        sys.exit("no library clock-sweep rows in " + path)
    plt.rcParams.update({"font.size": 8, "axes.linewidth": 0.6, "font.family": "serif"})
    sweep_figure(rows, conds, plats, "J_per_1000_keys", True, OPT["tag"] + "_delta.pdf", out, "delta")
    sweep_figure(rows, conds, plats, "gross_J_per_1000_keys", False, OPT["tag"] + "_gross.pdf", out, "gross")
    return plats, conds


def main():
    args = sys.argv[1:]
    pos_args = []
    i = 0
    while i < len(args):
        if args[i] == "--method":
            OPT["method"] = args[i + 1]; i += 2
        elif args[i] == "--tag":
            OPT["tag"] = args[i + 1]; i += 2
        elif args[i] == "--ymin-energy":
            OPT["ymin_energy"] = float(args[i + 1]); i += 2
        elif args[i] == "--per":
            OPT["per"] = int(args[i + 1]); i += 2
        elif args[i] == "--quant-floor":
            OPT["quant"] = True; i += 1
        elif args[i] == "--sweep":
            OPT["sweep"] = True; i += 1
        elif args[i] == "--auto-y":
            OPT["auto_y"] = True; i += 1
        elif args[i] == "--watermark":
            OPT["mark"] = args[i + 1]; i += 2
        elif args[i] == "--platforms":
            OPT["plats"] = []; i += 1
            while i < len(args) and not args[i].startswith("--") and len(pos_args) >= 2:
                OPT["plats"].append(args[i]); i += 1
        else:
            pos_args.append(args[i]); i += 1
    if len(pos_args) != 2 or OPT["method"] not in ("shell", "library"):
        sys.exit(__doc__)
    if OPT["tag"] is None:
        OPT["tag"] = "e2c" if OPT["sweep"] else "e2"
    out = Path(pos_args[1])
    out.mkdir(parents=True, exist_ok=True)
    if OPT["sweep"]:
        plats, conds = sweep_main(pos_args[0], out)
        (out / (OPT["tag"] + "_figs_params.txt")).write_text(
            "e2_figs %s (sweep)\ngenerated %s\ncommand: python3 e2_figs.py %s\nsummary csv md5: %s\nper=%d keys quant_floor=%s auto_y=%s\nplatforms: %s\nconditions: %s\n" % (
                FIGS_VERSION, datetime.datetime.now().isoformat(timespec="seconds"), " ".join(args),
                hashlib.md5(open(pos_args[0], "rb").read()).hexdigest(), OPT["per"], OPT["quant"], OPT["auto_y"],
                ", ".join(plats), ", ".join(conds)))
        print("e2_figs %s: clock-sweep figures %s_delta.pdf, %s_gross.pdf (%s) -> %s" % (
            FIGS_VERSION, OPT["tag"], OPT["tag"], ", ".join(SHORT[p] for p in plats), out))
        return
    rows = load(pos_args[0])
    plt.rcParams.update({"font.size": 8, "axes.linewidth": 0.6, "font.family": "serif"})
    allc = [c for c in ALL_CONDS if any(k[1] == c for k in rows)]
    plats = [p for p in PLATS if any(k[0] == p for k in rows)]
    skipped = []
    has_rsa = any(c.startswith("RSA") for c in allc)
    core = [c for c in allc if not c.startswith("RSA")]
    draw(rows, core, plats, "", GAPS_CORE, skipped, out)
    if has_rsa:                                                  # RSA grows too fast to share an axis with the rest
        rsa = [c for c in allc if c.startswith("RSA") or c in RSA_REF]
        draw(rows, rsa, plats, "_rsa", GAPS_RSA, skipped, out)
    if skipped:
        print("not drawn (value <= 0):", skipped)
    stamp = out / (OPT["tag"] + "_figs_params.txt")           # record of exactly how these figures were made
    stamp.write_text("e2_figs %s\ngenerated %s\ncommand: python3 e2_figs.py %s\nsummary csv md5: %s\nmethod=%s tag=%s per=%d keys quant_floor=%s ymin_energy=%s\nconditions: %s\n" % (
        FIGS_VERSION, datetime.datetime.now().isoformat(timespec="seconds"), " ".join(args),
        hashlib.md5(open(pos_args[0], "rb").read()).hexdigest(), OPT["method"], OPT["tag"], OPT["per"], OPT["quant"],
        OPT["ymin_energy"], ", ".join(allc)))
    print("e2_figs %s: %d platform x condition rows (%s) -> %s" % (FIGS_VERSION, len(rows), OPT["method"], out))


if __name__ == "__main__":
    main()
