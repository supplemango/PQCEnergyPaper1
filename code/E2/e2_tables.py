#!/usr/bin/env python3
"""
e2_tables.py -- E2 LaTeX tables for the dissertation (Ch 5, E2 / E2b), from e2_summary.csv.

Usage:  python3 e2_tables.py E2_SUMMARY.csv OUTDIR [--method shell|library] [--tag e2] [--quant-floor] [--sweep]
  --sweep         E2c clock-sweep tables instead (library rows with a clock): one table per platform <tag>_<Plat>_table.tex (delta and gross, conditions by clock; transposed when a platform has more than 7 clocks), and <tag>_ratio_table.tex (highest clock over lowest). Use --tag e2c.
  E2_SUMMARY.csv  written by e2_analyse.py (one row per platform x method x clock x condition)
  --method        which rows to use (default shell). Rows with a clock (E2c/E2d sweeps) are never used here.
  --tag           file and label prefix (default e2; use e2b for the library tables, so the shell tables are not overwritten)
  --quant-floor   show, as the interval, the larger of the t-interval and the half-width the meter's 3.6 J step alone would
                  give (column meter_step_ci95_J_per_key). Without it, identical repeats print as +/- 0 (footnoted).
  OUTDIR receives table environments and one audit csv:
      <tag>_main_table.tex      tab:<tag>_main      energy per 1M keys (J), 95 % interval
      <tag>_baseline_table.tex  tab:<tag>_baseline  baseline watts per platform (NULL runs, controlled state)
      <tag>_floor_table.tex     tab:<tag>_floor     shortest key, mean key time, fast conditions told apart
      <tag>_patterson_table.tex tab:<tag>_patterson Pi 5 against Patterson2025 Table 2 (shell only)
      <tag>_cross_table.tex     tab:<tag>_cross     (library) energy relative to the Pi 5 and the Pi-CM5-to-Pi 5 ratio
      <tag>_shell_library_table.tex tab:<tag>_shell_library  (only when the summary holds both methods) shell / library energy
      <tag>_separability.csv    every pair of fast conditions on every platform, overlap yes/no

Nothing here computes a statistic that e2_analyse.py has not already written, except the pairwise overlap of
the 95 % intervals of the fast conditions (the same rule as the analyser's separability section) and simple ratios.
A cell with a single repeat has no interval and is marked with a double dagger; a cell whose half-width exceeds
the convergence limit is marked with a dagger. Missing cells are "--".
"""
import csv
import math
import sys
from itertools import combinations
from pathlib import Path

PLATS = ["DUT-Pi5", "DUT-CM5", "DUT-RISCV", "DUT-PC", "DUT-Mac"]
HEAD = {"DUT-Pi5": r"Pi~5", "DUT-CM5": "Pi-CM5", "DUT-RISCV": "RISC-V", "DUT-PC": "PC (N97)", "DUT-Mac": "Mac (M4)"}
CONDS = ["X25519", "P-256", "P-384", "P-521", "secp160r1",             # same order as the figures (21 Oct 2026)
         "ML-KEM-512", "ML-KEM-768", "ML-KEM-1024", "ML-DSA-44", "ML-DSA-65", "ML-DSA-87",
         "RSA-1024", "RSA-2048", "RSA-3072", "RSA-4096", "RSA-7680", "RSA-15360"]
TABLES_VERSION = "v20261022.1100"
CONDS += ["X448", "X25519MLKEM768", "SecP256r1MLKEM768", "SecP384r1MLKEM1024", "X448MLKEM1024"]   # 10 Dec 2026: E2b extension labels
SWEEP_CONDS = ["X25519", "P-256", "ML-KEM-512", "ML-KEM-768", "ML-DSA-65"]
FAST = ("X25519", "P-", "secp", "ML-")
PATTERSON = {"ML-KEM-512": 7.61, "ML-KEM-768": 7.76, "ML-KEM-1024": 7.89, "ML-DSA-44": 8.36, "ML-DSA-65": 8.97,
             "ML-DSA-87": 9.82, "P-256": 7.33, "secp160r1": 8.69, "P-384": 17.05, "P-521": 33.76,
             "RSA-1024": 218.64, "RSA-2048": 1093.08, "RSA-3072": 4014.84, "RSA-4096": 11952.0}
WORDS = {1: "one", 2: "two", 3: "three", 4: "four", 5: "five", 6: "six"}
NOTE_SHELL = r"{\footnotesize $^{\dagger}$\,half-width above the convergence limit; $^{\ddagger}$\,one repeat, no interval; $\pm$\,0, the repeats were identical to the meter's resolution (not zero uncertainty); ``--'', not measured.}"
NOTE_FLOOR = r"{\footnotesize $^{\dagger}$\,half-width above the convergence limit; $^{\ddagger}$\,one repeat, no interval; the interval shown is the larger of the spread between repeats and the half-width that the meter's 3.6\,J counter step alone would give; ``--'', not measured.}"

OPT = {"method": "shell", "tag": "e2", "quant": False, "sweep": False}


def f(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def sig(x, n=3):
    """x to n significant figures, thousands separated by a thin space, as LaTeX text."""
    if x is None:
        return "--"
    if x == 0:
        return "0"
    d = n - 1 - int(math.floor(math.log10(abs(x))))
    r = round(x, d)
    s = f"{r:,.{max(d, 0)}f}".replace(",", r"\,")
    return s


def load(path):
    rows = {}
    for r in csv.DictReader(open(path, newline="")):
        if (r.get("method") or "shell") != OPT["method"]:
            continue
        if (r.get("freq_mhz") or "").strip():
            continue                                   # clock-sweep rows have their own tables
        rows[(r["platform"], r["label"])] = r
    return rows


def lib():
    return OPT["method"] == "library"


def unit_scale():
    """Energies are shown as joules per 1M keys (= 1000 x the J-per-1000-keys figure of the summary), for both methods."""
    return 1000.0


def half(r):
    """The interval half-width in J per key, or None (one repeat)."""
    h = f(r["ci95_halfwidth"])
    v = f(r["J_per_key_pooled"])
    if h is not None and v is not None and abs(h) < 1e-6 * abs(v):
        h = 0.0                                        # identical repeats: rounding residue, not a width
    if OPT["quant"] and h is not None:
        h = max(h, f(r.get("meter_step_ci95_J_per_key")) or 0.0)
    return h


def cell(r, with_ci=True, sc=None):
    if r is None:
        return "--"
    sc = unit_scale() if sc is None else sc
    v = f(r["J_per_1000_keys"])
    h = half(r)
    s = sig(v * sc if v is not None else None)
    if h is None:
        return s + r"$^{\ddagger}$"
    if with_ci:
        s += r" $\pm$ " + sig(h * 1000 * sc, 2)
    if r["not_converged"]:
        s += r"$^{\dagger}$"
    return s


def nrep_word(rows):
    ns = [int(r["n_repeats"]) for r in rows.values()]
    if not ns:
        return "the"
    lo, hi = min(ns), max(ns)
    return WORDS.get(lo, str(lo)) if lo == hi else f"{WORDS.get(lo, lo)} to {WORDS.get(hi, hi)}"


def conds_present(rows):
    return [c for c in CONDS if any(k[1] == c for k in rows)]


def note():
    return NOTE_FLOOR if OPT["quant"] else NOTE_SHELL


def main_table(rows, out):
    plats = [p for p in PLATS if any(k[0] == p for k in rows)]
    tag = OPT["tag"]
    lines = [r"\begin{table}[htbp]", r"\centering", r"\scriptsize",
             r"\captionsetup{justification=raggedright,singlelinecheck=false}",
             r"\caption{%s energy per 1M keys (J), pooled over %s repeats, with the 95\,\%% interval (half-width).}" %
             ("E2b (in-process)" if lib() else "E2", nrep_word(rows)),
             r"\label{tab:%s_main}" % tag,
             r"\begin{tabularx}{\textwidth}{l *{%d}{>{\centering\arraybackslash}X}}" % len(plats), r"\toprule",
             r"\textbf{Condition} & " + " & ".join(r"\textbf{%s}" % HEAD[p] for p in plats) + r" \\", r"\midrule"]
    for c in conds_present(rows):
        if c in ("ML-KEM-512", "X448", "RSA-1024") and c != conds_present(rows)[0]:
            lines.append(r"\addlinespace")
        lines.append(c + " & " + " & ".join(cell(rows.get((p, c))) for p in plats) + r" \\")
    lines += [r"\bottomrule", r"\end{tabularx}", note(), r"\end{table}"]
    (out / f"{tag}_main_table.tex").write_text("\n".join(lines) + "\n")


def baseline_table(rows, out):
    plats = [p for p in PLATS if any(k[0] == p for k in rows)]
    tag = OPT["tag"]
    lines = [r"\begin{table}[htbp]", r"\centering", r"\footnotesize",
             r"\captionsetup{justification=raggedright,singlelinecheck=false}",
             r"\caption{%s baseline power: the mean power of the NULL runs, with the external fan running and the CPU governor set to performance (where the platform has one). The clock was fixed at 2.6\,GHz on the PC and left at the board's default on the others. "
             r"The range is over the conditions of one platform.}" % ("E2b" if lib() else "E2"),
             r"\label{tab:%s_baseline}" % tag,
             r"\begin{tabular}{l c c c}", r"\toprule",
             r"\textbf{Platform} & \textbf{Baseline (W)} & \textbf{Range over conditions (W)} & \textbf{Conditions} \\", r"\midrule"]
    for p in plats:
        rs = [r for k, r in rows.items() if k[0] == p]
        b = [f(r["baseline_W"]) for r in rs]
        w = [f(r["keys"]) * f(r["s_per_key"]) for r in rs]            # NULL seconds are equal to LIVE seconds by design
        mean = sum(x * y for x, y in zip(b, w)) / sum(w)
        lines.append(f"{HEAD[p]} & {mean:.2f} & {min(b):.2f}--{max(b):.2f} & {len(rs)} " + r"\\")
    lines += [r"\bottomrule", r"\end{tabular}", r"\end{table}"]
    (out / f"{tag}_baseline_table.tex").write_text("\n".join(lines) + "\n")


def overlap(a, b):
    ha, hb = half(a), half(b)
    va, vb = f(a["J_per_key_pooled"]), f(b["J_per_key_pooled"])
    # the separability rule always widens to the meter-step floor (a zero-width interval would separate everything)
    ha = max(ha, f(a.get("meter_step_ci95_J_per_key")) or 0.0)
    hb = max(hb, f(b.get("meter_step_ci95_J_per_key")) or 0.0)
    return not (va + ha < vb - hb or vb + hb < va - ha)


def floor_table(rows, out):
    plats = [p for p in PLATS if any(k[0] == p for k in rows)]
    tag = OPT["tag"]
    sep = []
    if lib():
        cap = (r"E2b fast conditions (X25519, the elliptic curves, ML-KEM, ML-DSA), generated in-process: the range of the mean time per key "
               r"on each platform, and how many of the pairs of conditions have 95\,\% intervals (widened to the meter-step floor) that do not overlap. "
               r"The last column lists the pairs that cannot be told apart.")
        lines = [r"\begin{table}[htbp]", r"\centering", r"\footnotesize",
                 r"\captionsetup{justification=raggedright,singlelinecheck=false}",
                 r"\caption{%s}" % cap, r"\label{tab:%s_floor}" % tag,
                 r"\begin{tabular}{l >{\centering\arraybackslash}p{2.9cm} >{\centering\arraybackslash}p{2.9cm} >{\centering\arraybackslash}p{1.8cm} >{\raggedright\arraybackslash}p{4.2cm}}", r"\toprule",
                 r"\textbf{Platform} & \textbf{Fastest condition ($\mu$s per key)} & \textbf{Slowest condition (ms per key)} & \textbf{Pairs told apart} & \textbf{Not told apart} \\",
                 r"\midrule"]
        for p in plats:
            fs = [r for (pl, l), r in rows.items() if pl == p and l.startswith(FAST)]
            if not fs:
                continue
            lo = min(fs, key=lambda r: f(r["s_per_key"]))
            hi = max(fs, key=lambda r: f(r["s_per_key"]))
            ok = [r for r in fs if f(r["ci95_halfwidth"]) is not None]
            tot = apart = 0
            same = []
            if len(ok) == len(fs) and len(fs) > 1:
                for a, b in combinations(fs, 2):
                    o = overlap(a, b)
                    tot += 1
                    apart += (not o)
                    sep.append((p, a["label"], b["label"], "yes" if o else "no"))
                    if o:
                        same.append(a["label"] + " / " + b["label"])
                told = f"{apart} of {tot}"
            else:
                told = "no intervals yet"
            lines.append("%s & %.1f (%s) & %.2f (%s) & %s & %s " % (HEAD[p], f(lo["s_per_key"]) * 1e6, lo["label"], f(hi["s_per_key"]) * 1e3, hi["label"],
                                                                   told, "; ".join(same) if same else "none") + r"\\")
        lines += [r"\bottomrule", r"\end{tabular}", r"\end{table}"]
        (out / f"{tag}_floor_table.tex").write_text("\n".join(lines) + "\n")
        with open(out / f"{tag}_separability.csv", "w", newline="") as fh:
            w = csv.writer(fh)
            w.writerow(["platform", "condition_a", "condition_b", "intervals_overlap"])
            w.writerows(sep)
        return
    # ---- shell method (unchanged)
    if lib():
        cap = (r"E2b fast conditions (X25519, the elliptic curves, ML-KEM, ML-DSA), generated in-process. The shortest key is the shortest "
               r"time any single batch took, per key; the mean time per key is shown as the range over the fast conditions. "
               r"The last column counts the pairs of fast conditions whose 95\,\% intervals (widened to the meter-step floor) do not overlap.")
        unit, k = r"\textbf{Shortest key ($\mu$s)}", 1e6
        mean_h = r"\textbf{Mean time per key ($\mu$s)}"
    else:
        cap = (r"E2 fast conditions (X25519, the elliptic curves, ML-KEM, ML-DSA). The shortest key is the shortest "
               r"time any single key took; it includes the key generation itself, so it is an upper bound on the process start-up time. The mean time per key is shown as the range over the fast conditions. The last column counts "
               r"the pairs of fast conditions whose 95\,\% intervals do not overlap.")
        unit, k = r"\textbf{Shortest key (ms)}", 1e3
        mean_h = r"\textbf{Mean time per key (ms)}"
    lines = [r"\begin{table}[htbp]", r"\centering", r"\footnotesize",
             r"\captionsetup{justification=raggedright,singlelinecheck=false}",
             r"\caption{%s}" % cap, r"\label{tab:%s_floor}" % tag,
             r"\begin{tabular}{l >{\centering\arraybackslash}p{2.1cm} >{\centering\arraybackslash}p{2.6cm} >{\centering\arraybackslash}p{2.1cm} >{\centering\arraybackslash}p{2.1cm}}", r"\toprule",
             r"\textbf{Platform} & " + unit + " & " + mean_h + r" & \textbf{Shortest / mean} & \textbf{Pairs told apart} \\",
             r"\midrule"]
    for p in plats:
        fs = [r for (pl, l), r in rows.items() if pl == p and l.startswith(FAST)]
        if not fs:
            continue
        fl = min(f(r["iter_min_s"]) for r in fs if f(r["iter_min_s"]))
        mt = [f(r["s_per_key"]) for r in fs]
        ratios = [f(r["iter_min_s"]) / f(r["s_per_key"]) for r in fs if f(r["iter_min_s"])]
        ok = [r for r in fs if f(r["ci95_halfwidth"]) is not None]
        if len(ok) == len(fs) and len(fs) > 1:
            tot = apart = 0
            for a, b in combinations(fs, 2):
                o = overlap(a, b)
                tot += 1
                apart += (not o)
                sep.append((p, a["label"], b["label"], "yes" if o else "no"))
            told = f"{apart} of {tot}"
        else:
            told = "no intervals yet"
        lines.append(f"{HEAD[p]} & {fl * k:.2f} & {min(mt) * k:.2f}--{max(mt) * k:.2f} & "
                     f"{min(ratios):.2f}--{max(ratios):.2f} & {told} " + r"\\")
    lines += [r"\bottomrule", r"\end{tabular}", r"\end{table}"]
    (out / f"{tag}_floor_table.tex").write_text("\n".join(lines) + "\n")
    with open(out / f"{tag}_separability.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["platform", "condition_a", "condition_b", "intervals_overlap"])
        w.writerows(sep)


def patterson_table(rows, out):
    if lib():
        return
    tag = OPT["tag"]
    lines = [r"\begin{table}[htbp]", r"\centering", r"\footnotesize",
             r"\captionsetup{justification=raggedright,singlelinecheck=false}",
             r"\caption{Raspberry Pi~5: this work against \citet{Patterson2025} (joules per 1000 keys, the unit of that paper). "
             r"The RSA rows are not expected to agree (see text).}",
             r"\label{tab:%s_patterson}" % tag,
             r"\begin{tabularx}{\textwidth}{l >{\centering\arraybackslash}X >{\centering\arraybackslash}X >{\centering\arraybackslash}X}",
             r"\toprule",
             r"\textbf{Condition} & \textbf{This work} & \textbf{\citet{Patterson2025}} & \textbf{Ratio} \\", r"\midrule"]
    order = ["ML-KEM-512", "ML-KEM-768", "ML-KEM-1024", "ML-DSA-44", "ML-DSA-65", "ML-DSA-87",
             "P-256", "P-384", "P-521", "secp160r1", "RSA-1024", "RSA-2048", "RSA-3072", "RSA-4096"]
    for c in order:
        r = rows.get(("DUT-Pi5", c))
        v = f(r["J_per_1000_keys"]) if r else None
        ratio = f"{v / PATTERSON[c]:.2f}" if v is not None else "--"
        if c == "RSA-1024":
            lines.append(r"\addlinespace")
        pat = (("{:,}".format(round(PATTERSON[c]))).replace(",", r"\,") if PATTERSON[c] >= 1000 else sig(PATTERSON[c]))
        lines.append("%s & %s & %s & %s " % (c, cell(r, sc=1.0), pat, ratio) + r"\\")
    lines += [r"\bottomrule", r"\end{tabularx}", note(), r"\end{table}"]
    (out / f"{tag}_patterson_table.tex").write_text("\n".join(lines) + "\n")


def cross_table(rows, out):
    """Library only: energy per key relative to the Pi 5 for every other board, and Pi-CM5 / Pi 5 with its range."""
    if not lib():
        return
    tag = OPT["tag"]
    plats = [p for p in PLATS if any(k[0] == p for k in rows)]
    others = [p for p in plats if p != "DUT-Pi5"]
    if "DUT-Pi5" not in plats or not others:
        return
    lines = [r"\begin{table}[htbp]", r"\centering", r"\footnotesize",
             r"\captionsetup{justification=raggedright,singlelinecheck=false}",
             r"\caption{E2b energy per key relative to the Raspberry Pi~5 (pooled delta joules per key; a ratio above 1 means more energy than the Pi~5). "
             r"The ratio is of pooled values; the intervals of Table~\ref{tab:%s_main} are not propagated.}" % tag,
             r"\label{tab:%s_cross}" % tag,
             r"\begin{tabularx}{\textwidth}{l *{%d}{>{\centering\arraybackslash}X}}" % len(others), r"\toprule",
             r"\textbf{Condition} & " + " & ".join(r"\textbf{%s}" % HEAD[p] for p in others) + r" \\", r"\midrule"]
    ratios = {p: [] for p in others}
    for c in conds_present(rows):
        base = rows.get(("DUT-Pi5", c))
        cells = []
        for p in others:
            r = rows.get((p, c))
            if base and r and f(base["J_per_key_pooled"]):
                x = f(r["J_per_key_pooled"]) / f(base["J_per_key_pooled"])
                ratios[p].append(x)
                cells.append(f"{x:.2f}")
            else:
                cells.append("--")
        lines.append(c + " & " + " & ".join(cells) + r" \\")
    lines.append(r"\midrule")
    lines.append(r"Range & " + " & ".join((f"{min(ratios[p]):.2f}--{max(ratios[p]):.2f}" if ratios[p] else "--") for p in others) + r" \\")
    lines += [r"\bottomrule", r"\end{tabularx}", r"\end{table}"]
    (out / f"{tag}_cross_table.tex").write_text("\n".join(lines) + "\n")


def shell_library_table(all_rows, out):
    """Both methods in one summary: shell energy / library energy for every platform and condition."""
    tag = OPT["tag"]
    sh = {(r["platform"], r["label"]): r for r in all_rows if (r.get("method") or "shell") == "shell" and not (r.get("freq_mhz") or "").strip()}
    li = {(r["platform"], r["label"]): r for r in all_rows if r.get("method") == "library" and not (r.get("freq_mhz") or "").strip()}
    plats = [p for p in PLATS if any(k[0] == p for k in sh) and any(k[0] == p for k in li)]
    conds = [c for c in CONDS if any((p, c) in sh and (p, c) in li for p in plats)]
    if not plats or not conds:
        return
    lines = [r"\begin{table}[htbp]", r"\centering", r"\footnotesize",
             r"\captionsetup{justification=raggedright,singlelinecheck=false}",
             r"\caption{Energy per key of the shell method (one \texttt{openssl genpkey} process per key) divided by that of the in-process library method, on the same board. "
             r"A ratio of 100 means the process launch and its surroundings account for 99\,\% of the shell figure.}",
             r"\label{tab:%s_shell_library}" % tag,
             r"\begin{tabularx}{\textwidth}{l *{%d}{>{\centering\arraybackslash}X}}" % len(plats), r"\toprule",
             r"\textbf{Condition} & " + " & ".join(r"\textbf{%s}" % HEAD[p] for p in plats) + r" \\", r"\midrule"]
    for c in conds:
        cells = []
        for p in plats:
            a, b = sh.get((p, c)), li.get((p, c))
            cells.append(f"{f(a['J_per_key_pooled']) / f(b['J_per_key_pooled']):.0f}" if a and b and f(b["J_per_key_pooled"]) else "--")
        lines.append(c + " & " + " & ".join(cells) + r" \\")
    lines += [r"\bottomrule", r"\end{tabularx}", r"\end{table}"]
    (out / f"{tag}_shell_library_table.tex").write_text("\n".join(lines) + "\n")


def sweep_rows(all_rows):
    d = {}
    for r in all_rows:
        m = f(r.get("freq_mhz"))
        if m is None or r.get("method") != "library":
            continue
        d[(r["platform"], r["label"], round(m, 1))] = r
    return d


def sweep_tables(all_rows, out):
    """E2c: per platform a delta table and a gross table (conditions x pinned clocks), and a table of the clock effect."""
    tag = OPT["tag"]
    d = sweep_rows(all_rows)
    plats = [p for p in PLATS if any(k[0] == p for k in d)]
    if not plats:
        print("no library clock-sweep rows in the summary")
        return
    ratio_cells = {}
    for p in plats:
        clocks = sorted({k[2] for k in d if k[0] == p})
        conds = [c for c in SWEEP_CONDS if any(k[0] == p and k[1] == c for k in d)]
        name = p.replace("DUT-", "")

        def dcell(r):
            if r is None:
                return "--"
            v = f(r["J_per_1000_keys"])
            t = sig(v * 1000 if v is not None else None)
            h = f(r["ci95_halfwidth"])
            if OPT["quant"] and h is not None:
                h = max(h, f(r.get("meter_step_ci95_J_per_key")) or 0.0)
            if h is None:
                return t + r"$^{\ddagger}$"
            t += r" $\pm$ " + sig(h * 1e6, 2)
            return t + (r"$^{\dagger}$" if r["not_converged"] else "")

        def gcell(r):
            if r is None:
                return "--"
            v = f(r["gross_J_per_1000_keys"])
            return sig(v * 1000 if v is not None else None)

        cap = ("E2c %s: energy per 1M keys (J) at each pinned clock. Delta is the energy that the key generation causes (LIVE minus NULL), "
               "pooled over the repeats with the 95\\,\\%% interval (half-width); gross is the LIVE energy including the idle baseline at that clock." % HEAD[p])
        lines = [r"\begin{table}[htbp]", r"\centering", r"\scriptsize",
                 r"\captionsetup{justification=raggedright,singlelinecheck=false}",
                 r"\caption{%s}" % cap, r"\label{tab:%s_%s}" % (tag, name)]
        if len(clocks) <= 7:                      # conditions down, clocks across; delta block above gross block
            ncol = len(clocks)
            lines += [r"\begin{tabularx}{\textwidth}{l *{%d}{>{\centering\arraybackslash}X}}" % ncol, r"\toprule",
                      r"\textbf{Condition} & " + " & ".join(r"\textbf{%g MHz}" % m for m in clocks) + r" \\", r"\midrule",
                      r"\multicolumn{%d}{l}{\textit{Delta (J per 1M keys)}} \\" % (ncol + 1)]
            lines += [c + " & " + " & ".join(dcell(d.get((p, c, m))) for m in clocks) + r" \\" for c in conds]
            lines += [r"\midrule", r"\multicolumn{%d}{l}{\textit{Gross (J per 1M keys)}} \\" % (ncol + 1)]
            lines += [c + " & " + " & ".join(gcell(d.get((p, c, m))) for m in clocks) + r" \\" for c in conds]
        else:                                     # many clocks: clocks down, conditions across; delta columns then gross columns
            n = len(conds)
            lines += [r"\begin{tabularx}{\textwidth}{r *{%d}{>{\centering\arraybackslash}X}}" % (2 * n), r"\toprule",
                      r" & \multicolumn{%d}{c}{\textbf{Delta (J per 1M keys)}} & \multicolumn{%d}{c}{\textbf{Gross (J per 1M keys)}} \\" % (n, n),
                      r"\cmidrule(lr){2-%d}\cmidrule(lr){%d-%d}" % (n + 1, n + 2, 2 * n + 1),
                      r"\textbf{MHz} & " + " & ".join(conds + conds) + r" \\", r"\midrule"]
            for m in clocks:
                lines.append("%g & " % m + " & ".join([dcell(d.get((p, c, m))) for c in conds] + [gcell(d.get((p, c, m))) for c in conds]) + r" \\")
        lines += [r"\bottomrule", r"\end{tabularx}", note(), r"\end{table}"]
        (out / ("%s_%s_table.tex" % (tag, name))).write_text("\n".join(lines) + "\n")
        for c in conds:
            lo, hi = clocks[0], clocks[-1]
            a, b = d.get((p, c, lo)), d.get((p, c, hi))
            if a and b:
                ratio_cells[(p, c)] = (f(b["J_per_1000_keys"]) / f(a["J_per_1000_keys"]),
                                       f(b["gross_J_per_1000_keys"]) / f(a["gross_J_per_1000_keys"]), lo, hi)
    if ratio_cells:
        lines = [r"\begin{table}[htbp]", r"\centering", r"\footnotesize",
                 r"\captionsetup{justification=raggedright,singlelinecheck=false}",
                 r"\caption{E2c effect of the clock: energy per key at the highest swept clock divided by that at the lowest "
                 r"(pooled values; the clock range of each platform is in the header). Delta is the energy the key generation causes, gross includes the idle baseline. "
                 r"A ratio above 1 means the higher clock uses more energy per key; below 1, less. For example, a delta ratio of 1.37 means that at the highest clock the key generation causes 37\,\% more energy per key than at the lowest. The ratio compares only the two ends of the range: the PC's gross energy falls and then rises over its range, with its minimum near 3000\,MHz, so its gross ratio is not a ratio to its minimum.}",
                 r"\label{tab:%s_ratio}" % tag,
                 r"\begin{tabularx}{\textwidth}{l *{%d}{>{\centering\arraybackslash}X}}" % (2 * len(plats)), r"\toprule",
                 " & " + " & ".join(r"\multicolumn{2}{c}{\textbf{%s}}" % HEAD[p] for p in plats) + r" \\",
                 " & " + " & ".join("%g--%g MHz" % (min(k[2] for k in d if k[0] == p), max(k[2] for k in d if k[0] == p)) + "" for p in plats for _ in (0,))[:0] + "",
                 ]
        lines.pop()
        lines.append(" & " + " & ".join(r"\multicolumn{2}{c}{%g--%g\,MHz}" % (min(k[2] for k in d if k[0] == p), max(k[2] for k in d if k[0] == p)) for p in plats) + r" \\")
        lines.append(r"\textbf{Condition} & " + " & ".join(r"Delta & Gross" for _ in plats) + r" \\")
        lines.append(r"\midrule")
        for c in SWEEP_CONDS:
            cells = []
            for p in plats:
                x = ratio_cells.get((p, c))
                cells += ["%.2f" % x[0], "%.2f" % x[1]] if x else ["--", "--"]
            lines.append(c + " & " + " & ".join(cells) + r" \\")
        lines += [r"\bottomrule", r"\end{tabularx}", r"\end{table}"]
        (out / ("%s_ratio_table.tex" % tag)).write_text("\n".join(lines) + "\n")
    print("e2_tables %s: clock-sweep tables for %s -> %s" % (TABLES_VERSION, ", ".join(HEAD[p] for p in plats), out))


def stamp(out, summary, args):
    """First line of every table file records how it was made."""
    import datetime
    import hashlib
    md5 = hashlib.md5(open(summary, "rb").read()).hexdigest()
    head = "%% e2_tables.py %s | %s | summary md5 %s | python3 e2_tables.py %s\n" % (
        TABLES_VERSION, datetime.datetime.now().isoformat(timespec="seconds"), md5, " ".join(args))
    for p in out.glob(OPT["tag"] + "_*.tex"):
        t = p.read_text()
        if not t.startswith("% e2_tables.py"):
            p.write_text(head + t)


def main():
    args = sys.argv[1:]
    pos = []
    i = 0
    while i < len(args):
        if args[i] == "--method":
            OPT["method"] = args[i + 1]; i += 2
        elif args[i] == "--tag":
            OPT["tag"] = args[i + 1]; i += 2
        elif args[i] == "--quant-floor":
            OPT["quant"] = True; i += 1
        elif args[i] == "--sweep":
            OPT["sweep"] = True; i += 1
        else:
            pos.append(args[i]); i += 1
    if len(pos) != 2 or OPT["method"] not in ("shell", "library"):
        sys.exit(__doc__)
    out = Path(pos[1])
    out.mkdir(parents=True, exist_ok=True)
    if OPT["sweep"]:
        sweep_tables(list(csv.DictReader(open(pos[0], newline=""))), out)
        stamp(out, pos[0], args)
        return
    rows = load(pos[0])
    main_table(rows, out)
    baseline_table(rows, out)
    floor_table(rows, out)
    patterson_table(rows, out)
    cross_table(rows, out)
    shell_library_table(list(csv.DictReader(open(pos[0], newline=""))), out)
    stamp(out, pos[0], args)
    print("e2_tables %s: %d platform x condition rows (%s) -> %s" % (TABLES_VERSION, len(rows), OPT["method"], out))


if __name__ == "__main__":
    main()
