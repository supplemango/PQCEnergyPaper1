#!/usr/bin/env python3
# VERSION v20261211.2300b   (vYYYYMMDD.HHMM, UK local time of the last edit)
"""
e2d_compare.py -- the comparisons behind the key-establishment (E2d) results text, from e2_summary.csv files.

Usage:
  python3 e2d_compare.py E2D_SUMMARY.csv [--keygen E2B_SUMMARY.csv [--keygen MORE.csv ...]] [--latex OUT.tex] [--no-floor]

  E2D_SUMMARY.csv  e2_summary.csv from e2_analyse.py for the E2d sessions (labels like ML-KEM-512-encaps, X25519-derive).
                   Several boards may be joined into one file (header once), as for E2c.
  --keygen         e2_summary.csv holding the in-process key-generation rows (E2b and the E2b extension, labels like
                   X25519, ML-KEM-512, X25519MLKEM768). Needed for the key-generation ratios, the hybrid additivity
                   check and the complete-exchange totals. May be given more than once (e.g. the original in-process
                   report and the X448/hybrid extension report); a later file replaces rows of an earlier one.
                   Without it only the E2d-only sections are printed.
  --latex          also write the body rows of the E2d main table (tab:e2d_main) to this file.
  --no-floor       use the t-interval alone (default: the larger of the t-interval and the meter-step floor, as
                   e2_tables.py --quant-floor does).

Everything is joules per 1M operations (= microjoules per operation) unless stated. Nothing here is a new statistic:
ratios use the pooled values, and a difference is judged against the combined 95 % half-width,
sqrt(h_a^2 + h_b^2), which is the same rule the analyser applies to separability.
"""
import csv
import math
import sys
from pathlib import Path

PLATS = ["DUT-Pi5", "DUT-CM5", "DUT-RISCV", "DUT-PC", "DUT-Mac"]
HEAD = {"DUT-Pi5": "Pi 5", "DUT-CM5": "Pi-CM5", "DUT-RISCV": "RISC-V", "DUT-PC": "PC", "DUT-Mac": "Mac"}
KEM = ["ML-KEM-512", "ML-KEM-768", "ML-KEM-1024"]
HYB = [("X25519MLKEM768", "ML-KEM-768", "X25519"), ("SecP256r1MLKEM768", "ML-KEM-768", "P-256"),
       ("X448MLKEM1024", "ML-KEM-1024", "X448"), ("SecP384r1MLKEM1024", "ML-KEM-1024", "P-384")]
CLASSICAL = ["X25519", "P-256", "P-384", "X448", "P-521"]
# (KEM or hybrid, classical it is compared with) for the complete-exchange section
EXCH = [("ML-KEM-512", "X25519"), ("ML-KEM-768", "X25519"), ("ML-KEM-768", "P-256"), ("ML-KEM-1024", "P-384"),
        ("ML-KEM-1024", "P-521"), ("X25519MLKEM768", "X25519"), ("SecP256r1MLKEM768", "P-256"),
        ("X448MLKEM1024", "X448"), ("SecP384r1MLKEM1024", "P-384")]
TABLE_ORDER = ([x for k in KEM for x in (k + "-encaps", k + "-decaps")] + ["|"]
               + [x for h, _, _ in HYB for x in (h + "-encaps", h + "-decaps")] + ["|"]
               + [c + "-derive" for c in CLASSICAL])
FLOOR = {"on": True}


def f(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def load(path):
    """{(platform, label): (J per 1M, half-width J per 1M or None, not_converged, n_repeats)}"""
    d = {}
    for r in csv.DictReader(open(path, newline="")):
        if (r.get("method") or "library") != "library" or (r.get("freq_mhz") or "").strip():
            continue
        v, h = f(r.get("J_per_key_pooled")), f(r.get("ci95_halfwidth"))
        if v is None:
            continue
        v1000 = f(r.get("J_per_1000_keys"))              # as e2_tables.py: J per 1M = 1000 x J per 1000 keys (same rounding as the tables)
        if h is not None and abs(h) < 1e-6 * abs(v):
            h = 0.0
        if FLOOR["on"] and h is not None:
            h = max(h, f(r.get("meter_step_ci95_J_per_key")) or 0.0)
        d[(r["platform"], r["label"])] = ((v1000 * 1000 if v1000 is not None else v * 1e6), None if h is None else h * 1e6,
                                          bool(r.get("not_converged")), int(r.get("n_repeats") or 0))
    return d


def sig(x, n=3):
    if x is None:
        return "--"
    if x == 0:
        return "0"
    dp = n - 1 - int(math.floor(math.log10(abs(x))))
    return f"{round(x, dp):,.{max(dp, 0)}f}"


def val(d, p, lab):
    return d.get((p, lab))


def show_cell(c):
    if c is None:
        return "--"
    v, h, nc, _ = c
    return sig(v) + ("" if h is None else " ±" + sig(h, 2)) + ("†" if nc else "")


def plats_in(*ds):
    return [p for p in PLATS if any(k[0] == p for d in ds for k in d)]


def head(t):
    print("\n" + t + "\n" + "-" * len(t))


def main():
    a = sys.argv[1:]
    pos, kg_paths, tex = [], [], None
    i = 0
    while i < len(a):
        if a[i] == "--keygen":
            kg_paths.append(a[i + 1]); i += 2
        elif a[i] == "--latex":
            tex = a[i + 1]; i += 2
        elif a[i] == "--no-floor":
            FLOOR["on"] = False; i += 1
        else:
            pos.append(a[i]); i += 1
    if len(pos) != 1:
        sys.exit(__doc__)
    e = load(pos[0])
    k = {}
    for kp in kg_paths:                                  # several files may be given; a later file replaces an earlier row
        k.update(load(kp))
    plats = plats_in(e)
    print("e2d_compare v20261211.2300b  boards: " + ", ".join(HEAD[p] for p in plats)
          + "   interval: " + ("larger of t-interval and meter-step floor" if FLOOR["on"] else "t-interval only"))
    miss = sorted({lab for lab in [x for x in TABLE_ORDER if x != "|"] for p in plats if (p, lab) not in e})
    if miss:
        print("E2d labels missing on some board:", ", ".join(miss))

    head("1. Energy per 1M operations (J), pooled, 95 % half-width; † = not converged; n = repeats")
    print("%-26s" % "condition" + "".join("%-22s" % HEAD[p] for p in plats))
    for lab in TABLE_ORDER:
        if lab == "|":
            print()
            continue
        print("%-26s" % lab + "".join("%-22s" % show_cell(val(e, p, lab)) for p in plats))
    print("%-26s" % "n repeats" + "".join("%-22s" % ("/".join(sorted({str(v[3]) for kk, v in e.items() if kk[0] == p}))) for p in plats))

    head("2. Decapsulation over encapsulation (same algorithm)")
    for lab in KEM + [h for h, _, _ in HYB]:
        print("%-22s" % lab + "".join("%s %5s   " % (HEAD[p], ("%.2f" % (val(e, p, lab + "-decaps")[0] / val(e, p, lab + "-encaps")[0]))
                                                    if val(e, p, lab + "-decaps") and val(e, p, lab + "-encaps") else "--") for p in plats))

    head("3. Derive over key generation (classical)  [needs --keygen]")
    for c in CLASSICAL:
        print("%-10s" % c + "".join("%s %5s   " % (HEAD[p], ("%.2f" % (val(e, p, c + "-derive")[0] / val(k, p, c)[0]))
                                                  if val(e, p, c + "-derive") and val(k, p, c) else "--") for p in plats))

    head("4. KEM encapsulation and decapsulation over key generation  [needs --keygen]")
    for lab in KEM:
        for op in ("encaps", "decaps"):
            print("%-22s" % (lab + " " + op) + "".join("%s %5s   " % (HEAD[p], ("%.2f" % (val(e, p, lab + "-" + op)[0] / val(k, p, lab)[0]))
                                                                      if val(e, p, lab + "-" + op) and val(k, p, lab) else "--") for p in plats))

    head("5. Hybrid against the sum of its parts  (encaps = KEM encaps + classical keygen + derive; decaps = KEM decaps + derive)")
    print("   'out' = the difference exceeds the combined 95 % half-width of the hybrid and the sum  [needs --keygen]")
    for hy, kem, cl in HYB:
        for op in ("encaps", "decaps"):
            row = []
            for p in plats:
                H = val(e, p, hy + "-" + op)
                Mo, Dv, Kg = val(e, p, kem + "-" + op), val(e, p, cl + "-derive"), val(k, p, cl)
                parts = [Mo, Dv] + ([Kg] if op == "encaps" else [])
                if not H or None in parts or H[1] is None or any(x[1] is None for x in parts):
                    row.append("%s --" % HEAD[p])
                    continue
                s = sum(x[0] for x in parts)
                hs = math.sqrt(sum(x[1] ** 2 for x in parts))
                diff = H[0] - s
                tol = math.sqrt(H[1] ** 2 + hs ** 2)
                row.append("%s %+5.1f%% %s" % (HEAD[p], 100 * diff / s, "out" if abs(diff) > tol else "in "))
            print("%-30s" % (hy + " " + op) + "   ".join(row))

    head("6. Complete exchange, both parties, J per 1M exchanges  [needs --keygen]")
    print("   ECDH = 2 x (keygen + derive);  KEM = keygen + decaps + encaps;  hybrid = hybrid keygen + hybrid decaps + hybrid encaps")
    print("   ratio = (KEM or hybrid exchange) / (classical ECDH exchange)")
    for kem, cl in EXCH:
        row = []
        for p in plats:
            Kk, Kd, Ke = val(k, p, kem), val(e, p, kem + "-decaps"), val(e, p, kem + "-encaps")
            Ck, Cd = val(k, p, cl), val(e, p, cl + "-derive")
            if None in (Kk, Kd, Ke, Ck, Cd):
                row.append("%s --" % HEAD[p])
                continue
            kx = Kk[0] + Kd[0] + Ke[0]
            cx = 2 * (Ck[0] + Cd[0])
            row.append("%s %5.2fx" % (HEAD[p], kx / cx))
        print("%-34s" % (kem + " vs " + cl) + "   ".join(row))
    print("   absolute (J per 1M exchanges):")
    for lab in KEM + CLASSICAL + [h for h, _, _ in HYB]:
        row = []
        for p in plats:
            if lab in CLASSICAL:
                x = (val(k, p, lab), val(e, p, lab + "-derive"))
                row.append("%s %9s" % (HEAD[p], sig(2 * (x[0][0] + x[1][0])) if None not in x else "--"))
            else:
                x = (val(k, p, lab), val(e, p, lab + "-decaps"), val(e, p, lab + "-encaps"))
                row.append("%s %9s" % (HEAD[p], sig(sum(y[0] for y in x)) if None not in x else "--"))
        print("   %-22s" % (lab + ("  (ECDH)" if lab in CLASSICAL else "")) + "   ".join(row))

    head("7. Each board over the Pi 5 (J per operation ratio), and the cheapest and dearest board per condition")
    if "DUT-Pi5" in plats:
        others = [p for p in plats if p != "DUT-Pi5"]
        print("%-26s" % "condition" + "".join("%-10s" % HEAD[p] for p in others))
        for lab in [x for x in TABLE_ORDER if x != "|"]:
            b = val(e, "DUT-Pi5", lab)
            print("%-26s" % lab + "".join("%-10s" % (("%.2f" % (val(e, p, lab)[0] / b[0])) if b and val(e, p, lab) else "--") for p in others))
    else:
        print("   no Pi 5 rows yet")
    print("   cheapest / dearest board:")
    for lab in [x for x in TABLE_ORDER if x != "|"]:
        vs = sorted((val(e, p, lab)[0], HEAD[p]) for p in plats if val(e, p, lab))
        if len(vs) > 1:
            print("   %-26s %s (%s)  ...  %s (%s)  [%.1fx]" % (lab, vs[0][1], sig(vs[0][0]), vs[-1][1], sig(vs[-1][0]), vs[-1][0] / vs[0][0]))

    head("8. Flags")
    for (p, lab), (v, h, nc, n) in sorted(e.items()):
        notes = []
        if nc:
            notes.append("not converged (half-width > 10 %)")
        if h is not None and h == 0:
            notes.append("zero interval")
        if h is not None and v and h / v > 0.05:
            notes.append("half-width %.1f %%" % (100 * h / v))
        if n < 3:
            notes.append("only %d repeats" % n)
        if notes:
            print("   %-10s %-26s %s" % (HEAD[p], lab, "; ".join(notes)))

    if tex:
        lines = []
        for lab in TABLE_ORDER:
            if lab == "|":
                lines.append(r"\addlinespace")
                continue
            cells = []
            for p in PLATS:
                c = val(e, p, lab)
                if c is None:
                    cells.append(r"[[ ]]")
                    continue
                v, h, nc, _ = c
                s = sig(v).replace(",", r"\,") + ("" if h is None else r" $\pm$ " + sig(h, 2).replace(",", r"\,"))
                cells.append(s + (r"$^{\dagger}$" if nc else ""))
            name = lab.replace("-encaps", " encaps").replace("-decaps", " decaps").replace("-derive", " derive")
            lines.append(name + " & " + " & ".join(cells) + r" \\")
        Path(tex).write_text("\n".join(lines) + "\n")
        print("\nwrote", tex, "(table body rows; '[[ ]]' where a board has no data yet; columns Pi 5, Pi-CM5, RISC-V, PC, Mac)")


if __name__ == "__main__":
    main()
