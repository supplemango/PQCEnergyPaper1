# e2_analyse.py  v20261021.1240  (UK local time of the last edit)
#
# E2 (key generation) analysis. Reads the Collector's AllResults.csv (one or more files; one Collector per file),
# pairs each LIVE run with its NULL run, and writes a report, a per-condition summary and a per-pair audit file.
#
#   python3 ~/pqc/E2/e2_analyse.py ~/data/Collector/E2/AllResults.csv [~/data/Collector2/E2/AllResults.csv ...] \
#           --out ~/report-e2-<name>/  [--sessions ID ID ...] [--drop ID ...] [--include-smoke] [--converge-pct 10]
#           [--exclude-flags FLAG ...]
#
# Rules (see e2-experimenter-decisions.md section 12):
#   * Unit of replication = one LIVE/NULL pair = one repeat; a repeat is identified by (session, block).
#   * delta J = LIVE J - NULL J (same key count and duration by construction); J/key = delta J / keys.
#   * Pooled J/key = total delta J / total keys. Interval = t-based 95 % on the per-repeat J/key values (n-1 df).
#     With n = 1 there is no interval; with n = 3 no p-values are claimed.
#   * Groups. A group is (platform, method, clock): method is shell (openssl genpkey per key) or library (in-process
#     libcrypto), taken from method_EX or, for sessions before it existed, from the session name (-E2B / -E2C = library);
#     clock is freq_mhz_EX (an E2c/E2d sweep run) or none. Groups are never pooled with each other.
#   * Meter resolution (new, v20261021). The meter counts in 3.6 J steps, so each run's energy is uncertain by about
#     3.6/sqrt(6) J and a pair's delta by 3.6/sqrt(3) = 2.08 J (rectangular errors of the two counter readings).
#     "Meter-step 95 %" is 1.96 x 2.08 J x sqrt(n) / (total keys): the 95 % half-width the quantisation alone would give
#     the pooled J/key. When the t-interval is narrower than that (identical repeats are the extreme case), the
#     interval is not a measure of uncertainty and the row is marked "below meter resolution". Reported values and
#     t-intervals are NOT changed; e2_tables.py --quant-floor shows the larger of the two.
#   * Gross J/key (new) = LIVE energy / keys, including the idle baseline over the run; delta J/key is the energy the
#     keygen causes, gross is what the whole board used. At a pinned clock they differ by baseline W x s/key.
#   * Smoke (-SMOKE) and calibration (-CAL) sessions are left out unless --include-smoke. --sessions is an allow-list,
#     --drop a block-list. Name sessions explicitly for final results (never rely on a folder holding only good data).
#   * A pair is EXCLUDED if either run has Status != ok, Throttled = 1, or a flag in EXCLUDE_FLAGS (plus any given with
#     --exclude-flags, e.g. freq_off), or the other run is missing. Other flags (duration_mismatch, max_duration,
#     gate_not_met, gate_plateau, freq_off, length_off, clocksync_failed, internet_left_connected ...) keep the pair
#     and are listed in the report.
#   * Self-checks (printed under "Checks"): negative delta, LIVE energy == NULL energy, baseline (NULL watts) far from the
#     median of its session AND clock (runs of >= 120 s only: in short runs the meter's 3.6 J step alone moves the watts
#     by ~10 %), baseline differing between sessions of one platform/method/clock, incomplete pairs.
import argparse, csv, json, math, os, re, statistics as st, sys, collections, datetime

VERSION = "v20261021.1240"
STEP_J = 3.6                      # TC66C cumulative counter step (mWh -> 3.6 J)
PAIR_QUANT_SD_J = STEP_J / math.sqrt(3.0)     # sd of a pair's delta from counter quantisation (two runs, four readings)
EXCLUDE_FLAGS = ("throttled", "interrupted", "openssl_rc", "key_timeout", "no_stop", "no_summary", "no_getready")
PLATFORM_ORDER = ["DUT-Pi5", "DUT-CM5", "DUT-RISCV", "DUT-PC", "DUT-Mac"]
METHOD_ORDER = ["shell", "library"]
FAST_PREFIXES = ("X25519", "P-", "secp", "ML-")        # conditions dominated by process start-up (shell) or very short
# Patterson2025 Table 2 (Pi 5), J per 1000 key generations
PATTERSON = {"ML-KEM-512": 7.61, "ML-KEM-768": 7.76, "ML-KEM-1024": 7.89, "ML-DSA-44": 8.36, "ML-DSA-65": 8.97,
             "ML-DSA-87": 9.82, "P-256": 7.33, "secp160r1": 8.69, "P-384": 17.05, "P-521": 33.76,
             "RSA-1024": 218.64, "RSA-2048": 1093.08, "RSA-3072": 4014.84, "RSA-4096": 11952.0}
T95 = {1: 12.706, 2: 4.303, 3: 3.182, 4: 2.776, 5: 2.571, 6: 2.447, 7: 2.365, 8: 2.306, 9: 2.262, 10: 2.228,
       11: 2.201, 12: 2.179, 13: 2.160, 14: 2.145, 15: 2.131, 16: 2.120, 17: 2.110, 18: 2.101, 19: 2.093, 20: 2.086,
       25: 2.060, 30: 2.042}


def tcrit(df):
    if df < 1:
        return None
    if df in T95:
        return T95[df]
    keys = sorted(T95)
    for k in keys:
        if k >= df:
            return T95[k]
    return 1.96


def fnum(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def split_flags(s):
    return [f for f in re.split(r"[;,|\s]+", (s or "").strip()) if f]


def mhz_txt(f):
    return "-" if f is None else ("%g" % round(f, 1))


def method_of(ex, session):
    m = str(ex.get("method_EX") or "").strip().lower()
    if m in ("shell", "library"):
        return m
    s = session.upper()
    if s.endswith(("-E2B", "-E2C")) or "-E2B-" in s or "-E2C-" in s:
        return "library"
    return "shell"


def load(paths):
    rows = []
    for p in paths:
        with open(p, newline="") as fh:
            for i, r in enumerate(csv.DictReader(fh), 2):
                try:
                    ex = json.loads(r.get("Extra") or "{}")
                except json.JSONDecodeError:
                    ex = {}
                r["_ex"] = ex
                r["_src"] = "%s:%d" % (os.path.basename(os.path.dirname(os.path.abspath(p))) or p, i)
                rows.append(r)
    return rows


def pair_key(r):
    pid = r["_ex"].get("pair_id_EX")
    if pid:
        return pid
    m = re.match(r"(.+)-Exp\d+[a-z]?-(\d{4})-(LIVE|NULL)_", r.get("Experiment_ID", ""))
    return "%s-%s" % (m.group(1), m.group(2)) if m else None


def build_pairs(rows, args, notes):
    by = collections.defaultdict(dict)
    for r in rows:
        k = pair_key(r)
        if k is None:
            notes.append("row without a pair id (%s)" % r["_src"]); continue
        role = r.get("Role", "")
        if role in by[k]:
            notes.append("duplicate %s row for pair %s (%s); the first is kept" % (role, k, r["_src"])); continue
        by[k][role] = r
    pairs = []
    for k, d in sorted(by.items()):
        sess, slot = k.rsplit("-", 1)
        L, N = d.get("LIVE"), d.get("NULL")
        ref = L or N
        fq = fnum(ref["_ex"].get("freq_mhz_EX"))
        p = dict(pair=k, session=sess, slot=slot, platform=ref["Platform"], label=ref["Algorithm"],
                 block=ref["_ex"].get("block_EX"), live=L, null=N, excl=[], notes=[],
                 method=method_of(ref["_ex"], sess), freq=None if fq is None else round(fq, 1))
        p["smoke"] = ("-SMOKE" in sess or "-CAL" in sess)
        pairs.append(p)
    return pairs


def evaluate(p, extra_excl=()):
    L, N = p["live"], p["null"]
    if L is None or N is None:
        p["excl"].append("incomplete pair (missing %s)" % ("NULL" if N is None else "LIVE"))
        return
    excl_flags = EXCLUDE_FLAGS + tuple(extra_excl)
    for role, r in (("LIVE", L), ("NULL", N)):
        if r.get("Status", "ok") != "ok":
            p["excl"].append("%s status %s" % (role, r.get("Status")))
        if (r.get("Throttled") or "0").strip() not in ("0", "", "False", "false"):
            p["excl"].append("%s throttled" % role)
        for f in split_flags(r.get("Flags")):
            if f.startswith(excl_flags):
                p["excl"].append("%s flag %s" % (role, f))
            else:
                p["notes"].append("%s flag %s" % (role, f))
    jl, jn = fnum(L["TotalJoules"]), fnum(N["TotalJoules"])
    dl, dn = fnum(L["DurationSeconds"]), fnum(N["DurationSeconds"])
    if None in (jl, jn, dl, dn) or not (L.get("Iterations") or "").strip() or not (N.get("Iterations") or "").strip():
        p["excl"].append("missing energy, duration or key count in a run")
        return
    n = int(float(L["Iterations"]))
    p.update(keys=n, nkeys_null=int(float(N["Iterations"])), jl=jl, jn=jn, dur=dl, dur_null=dn)
    p["dJ"] = jl - jn
    p["jkey"] = p["dJ"] / n if n else None
    p["j1000"] = p["jkey"] * 1000 if n else None
    p["gross_j1000"] = jl / n * 1000 if n else None
    p["dW"] = p["dJ"] / dl if dl else None
    p["base_W"] = jn / dn if dn else None
    p["s_key"] = dl / n if n else None
    p["p50"] = fnum(L.get("IterP50Sec")); p["p95"] = fnum(L.get("IterP95Sec")); p["pmax"] = fnum(L.get("IterMaxSec"))
    p["cv"] = fnum(L.get("IterCV")); p["floor"] = fnum(L["_ex"].get("iter_min_s_EX"))
    p["steps"] = abs(p["dJ"]) / STEP_J
    p["gap_live"] = (fnum(L["_ex"].get("window_s_EX")) or dl) - dl
    p["gap_null"] = (fnum(N["_ex"].get("window_s_EX")) or dn) - dn
    p["collector"] = L["_ex"].get("collector_version_EX", "")
    p["e2_version"] = L["_ex"].get("e2_version_EX", "")
    p["meas"] = fnum(L.get("MeasuredMHz"))
    p["tgt"] = p["freq"] if p["freq"] is not None else fnum(L.get("TargetMHz"))
    if p["nkeys_null"] != n:
        p["notes"].append("NULL key count differs (%d vs %d)" % (p["nkeys_null"], n))


def ci(vals):
    n = len(vals)
    m = st.mean(vals)
    if n < 2:
        return m, None, None
    sd = st.stdev(vals)
    h = tcrit(n - 1) * sd / math.sqrt(n)
    return m, sd, h


def fmt(x, nd=3):
    if x is None:
        return "-"
    if abs(x) >= 1000:
        return "{:,.0f}".format(x)
    if abs(x) >= 100:
        return "{:.1f}".format(x)
    if abs(x) >= 10:
        return "{:.2f}".format(x)
    return "{:.{nd}g}".format(x, nd=nd + 1) if abs(x) < 0.1 else "{:.{nd}f}".format(x, nd=nd)


def main():
    ap = argparse.ArgumentParser(description="E2 analysis (LIVE/NULL pairs from Collector AllResults.csv)")
    ap.add_argument("csv", nargs="+")
    ap.add_argument("--out", required=True)
    ap.add_argument("--sessions", nargs="*", help="allow-list of session IDs (default: every non-smoke session)")
    ap.add_argument("--drop", nargs="*", default=[], help="session IDs to leave out")
    ap.add_argument("--include-smoke", action="store_true")
    ap.add_argument("--exclude-flags", nargs="*", default=[], help="also exclude pairs with these flags (e.g. freq_off gate_plateau)")
    ap.add_argument("--converge-pct", type=float, default=10.0)
    ap.add_argument("--baseline-pct", type=float, default=10.0)
    ap.add_argument("--min-base-s", type=float, default=120.0, help="shortest run used for the baseline checks")
    ap.add_argument("--version", action="version", version=VERSION)
    a = ap.parse_args()

    notes = []
    rows = load(a.csv)
    pairs = build_pairs(rows, a, notes)
    sess_all = sorted({p["session"] for p in pairs})
    use = []
    for p in pairs:
        if a.sessions is not None and p["session"] not in a.sessions:
            continue
        if p["session"] in a.drop:
            continue
        if p["smoke"] and not a.include_smoke and a.sessions is None:
            continue
        use.append(p)
    for p in use:
        evaluate(p, a.exclude_flags)
    if a.sessions:
        for s in a.sessions:
            if s not in sess_all:
                notes.append("requested session %s is not in the input" % s)
    good = [p for p in use if not p["excl"]]
    bad = [p for p in use if p["excl"]]

    # ---- checks
    checks = []
    small_neg = 0
    for p in good:
        if p["dJ"] < -STEP_J * 1.01:
            checks.append("NEGATIVE delta beyond one meter step: %s %s %s  (%.1f J)" % (p["platform"], p["label"], p["pair"], p["dJ"]))
        elif p["dJ"] < 0:
            small_neg += 1
    if small_neg:
        checks.append("%d pair(s) with a negative delta within one meter step (3.6 J): quantisation, listed in e2_pairs.csv" % small_neg)
    for s_ in sorted({p["session"] for p in good}):
        ps_ = [p for p in good if p["session"] == s_]
        same = [p for p in ps_ if p["jl"] == p["jn"]]
        if len(same) > 0.5 * len(ps_) and len(ps_) >= 4:
            checks.append("SUSPECT METER: %d of %d pairs in %s have identical LIVE and NULL energy (the meter may not be on this board)"
                          % (len(same), len(ps_), s_))
    # baseline: the idle draw depends on the pinned clock, so every baseline check is made within one (session, clock)
    sess_base = {}
    sf_keys = sorted({(p["session"], p["freq"]) for p in good}, key=lambda k: (k[0], -1.0 if k[1] is None else k[1]))
    for (s, fq) in sf_keys:
        tag = s if fq is None else "%s @ %s MHz" % (s, mhz_txt(fq))
        allp = [p for p in good if p["session"] == s and p["freq"] == fq]
        ps = [p for p in allp if p["dur"] >= a.min_base_s]
        if ps:
            sess_base[(s, fq)] = st.median(p["base_W"] for p in ps)
            for p in ps:
                dev = 100 * (p["base_W"] - sess_base[(s, fq)]) / sess_base[(s, fq)]
                if abs(dev) > a.baseline_pct:
                    checks.append("BASELINE %.1f W is %+.0f %% from the median %.2f W of %s: %s %s" %
                                  (p["base_W"], dev, sess_base[(s, fq)], tag, p["label"], p["pair"]))
        else:
            sess_base[(s, fq)] = None
            checks.append("%s has no run of >= %.0f s: baseline checks skipped" % (tag, a.min_base_s))
    byplat = collections.defaultdict(list)
    for (s, fq), b in sess_base.items():
        if b is not None:
            q = next(p for p in good if p["session"] == s and p["freq"] == fq)
            byplat[(q["platform"], q["method"], fq)].append((s, b))
    for (plat, meth, fq), l in byplat.items():
        if len(l) > 1:
            lo, hi = min(b for _, b in l), max(b for _, b in l)
            if (hi - lo) / lo * 100 > a.baseline_pct:
                checks.append("BASELINE differs between sessions of %s (%s%s): %s" %
                              (plat, meth, "" if fq is None else ", %s MHz" % mhz_txt(fq), "; ".join("%s %.2f W" % (s, b) for s, b in l)))
    for p in bad:
        if any(e.startswith("incomplete") for e in p["excl"]):
            checks.append("incomplete pair: %s %s" % (p["platform"], p["pair"]))
    for n_ in notes:
        checks.append(n_)

    # ---- per group (platform, method, clock) and condition
    plats = [x for x in PLATFORM_ORDER if any(p["platform"] == x for p in good)] + \
            sorted({p["platform"] for p in good} - set(PLATFORM_ORDER))
    labels_order = []
    for p in good:
        if p["label"] not in labels_order:
            labels_order.append(p["label"])

    def lab_key(l):
        m = re.match(r"RSA-(\d+)", l)
        if m: return (2, int(m.group(1)), l)
        if l.startswith(("ML-KEM", "ML-DSA")): return (1, 0, l)
        return (0, 0, l)
    labels_order.sort(key=lab_key)
    summ = []
    for plat in plats:
        gset = sorted({(p["method"], p["freq"]) for p in good if p["platform"] == plat},
                      key=lambda g: (METHOD_ORDER.index(g[0]) if g[0] in METHOD_ORDER else 9, -1.0 if g[1] is None else g[1]))
        for (meth, fq) in gset:
            for lab in labels_order:
                ps = [p for p in good if p["platform"] == plat and p["label"] == lab and p["method"] == meth and p["freq"] == fq]
                if not ps:
                    continue
                reps = {}
                for p in ps:
                    reps[(p["session"], p["block"])] = p        # last wins; duplicates are reported below
                if len(reps) != len(ps):
                    checks.append("repeated (session, block) for %s %s %s%s: %d pairs, %d distinct" %
                                  (plat, meth, lab, "" if fq is None else " @ %s MHz" % mhz_txt(fq), len(ps), len(reps)))
                ps = list(reps.values())
                jk = [p["jkey"] for p in ps]
                keys = sum(p["keys"] for p in ps); dJ = sum(p["dJ"] for p in ps); dur = sum(p["dur"] for p in ps)
                pooled = dJ / keys
                m, sd, h = ci(jk)
                half_pct = (100 * h / abs(pooled)) if (h is not None and pooled) else None
                q95 = 1.96 * PAIR_QUANT_SD_J * math.sqrt(len(ps)) / keys
                meas = [p["meas"] for p in ps if p["meas"] is not None]
                tg = [p["tgt"] for p in ps if p["tgt"]]
                dev = max((abs(100.0 * (p["meas"] - p["tgt"]) / p["tgt"]) for p in ps if p["meas"] is not None and p["tgt"]), default=None)
                summ.append(dict(platform=plat, method=meth, freq=fq, label=lab, n=len(ps), keys=keys, pooled_j_key=pooled,
                                 mean_of_repeats_j_key=m, sd=sd, half95=h, half_pct=half_pct,
                                 j1000=pooled * 1000, j1000_lo=(pooled - h) * 1000 if h is not None else None,
                                 j1000_hi=(pooled + h) * 1000 if h is not None else None,
                                 gross_j1000=sum(p["jl"] for p in ps) / keys * 1000,
                                 quant95=q95, quant95_pct=(100 * q95 / abs(pooled)) if pooled else None,
                                 below_res=(h is not None and h < q95),
                                 dW=dJ / dur, base_W=sum(p["jn"] for p in ps) / sum(p["dur_null"] for p in ps),
                                 s_key=dur / keys, floor=min((p["floor"] for p in ps if p["floor"]), default=None),
                                 p95=st.median(p["p95"] for p in ps if p["p95"] is not None) if any(p["p95"] is not None for p in ps) else None,
                                 cv=st.median(p["cv"] for p in ps if p["cv"] is not None) if any(p["cv"] is not None for p in ps) else None,
                                 meas_med=st.median(meas) if meas else None, meas_dev=dev,
                                 target=st.median(tg) if tg else None,
                                 n_freq_off=sum(1 for p in ps if any(x.endswith("flag freq_off") for x in p["notes"])),
                                 repeats=jk, sessions=sorted({p["session"] for p in ps}),
                                 not_converged=(half_pct is not None and half_pct > a.converge_pct),
                                 notes=sorted({n_ for p in ps for n_ in p["notes"]})))

    os.makedirs(a.out, exist_ok=True)
    # ---- pairs csv
    with open(os.path.join(a.out, "e2_pairs.csv"), "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["platform", "label", "session", "slot", "block", "used", "excluded_because", "keys", "live_J", "null_J",
                    "delta_J", "J_per_key", "J_per_1000_keys", "delta_W", "baseline_W", "duration_s", "s_per_key",
                    "iter_p50_s", "iter_p95_s", "iter_max_s", "iter_cv_pct", "iter_min_s", "meter_steps_in_delta",
                    "collector_gap_live_s", "collector_gap_null_s", "notes", "collector_version", "e2_version",
                    "method", "freq_mhz", "measured_mhz", "gross_J_per_1000_keys"])
        for p in use:
            if p.get("keys") is None:
                w.writerow([p["platform"], p["label"], p["session"], p["slot"], p["block"], "no", "; ".join(p["excl"])]); continue
            w.writerow([p["platform"], p["label"], p["session"], p["slot"], p["block"], "no" if p["excl"] else "yes",
                        "; ".join(p["excl"]), p["keys"], p["jl"], p["jn"], round(p["dJ"], 3), p["jkey"], p["j1000"], p["dW"],
                        p["base_W"], p["dur"], p["s_key"], p["p50"], p["p95"], p["pmax"], p["cv"], p["floor"],
                        round(p["steps"], 1), round(p["gap_live"], 3), round(p["gap_null"], 3), "; ".join(p["notes"]),
                        p["collector"], p["e2_version"], p["method"], "" if p["freq"] is None else p["freq"],
                        "" if p["meas"] is None else p["meas"], p["gross_j1000"]])
    # ---- summary csv (new columns are appended; readers go by header name)
    with open(os.path.join(a.out, "e2_summary.csv"), "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["platform", "label", "n_repeats", "keys", "J_per_key_pooled", "sd_between_repeats", "ci95_halfwidth",
                    "halfwidth_pct", "J_per_1000_keys", "J_per_1000_lo", "J_per_1000_hi", "delta_W", "baseline_W", "s_per_key",
                    "iter_min_s", "iter_p95_s_median", "iter_cv_pct_median", "not_converged", "repeat_J_per_key", "sessions", "notes",
                    "method", "freq_mhz", "gross_J_per_1000_keys", "meter_step_ci95_J_per_key", "meter_step_ci95_pct",
                    "below_meter_resolution", "target_mhz", "measured_mhz_median", "measured_mhz_max_dev_pct", "freq_off_pairs"])
        for s in summ:
            w.writerow([s["platform"], s["label"], s["n"], s["keys"], s["pooled_j_key"], s["sd"], s["half95"], s["half_pct"],
                        s["j1000"], s["j1000_lo"], s["j1000_hi"], s["dW"], s["base_W"], s["s_key"], s["floor"], s["p95"], s["cv"],
                        "yes" if s["not_converged"] else "", " ".join("%.6g" % x for x in s["repeats"]),
                        " ".join(s["sessions"]), "; ".join(s["notes"]),
                        s["method"], "" if s["freq"] is None else s["freq"], s["gross_j1000"], s["quant95"], s["quant95_pct"],
                        "yes" if s["below_res"] else "", "" if s["target"] is None else s["target"],
                        "" if s["meas_med"] is None else s["meas_med"], "" if s["meas_dev"] is None else round(s["meas_dev"], 2),
                        s["n_freq_off"]])

    # ---- report
    methods_used = sorted({s["method"] for s in summ}, key=lambda m: METHOD_ORDER.index(m) if m in METHOD_ORDER else 9)
    have_freq = any(s["freq"] is not None for s in summ)
    L = []
    L.append("# E2 key generation results  (e2_analyse %s)\n" % VERSION)
    L.append("Energy per key is the paired delta (LIVE - NULL, equal key count and duration) divided by the keys generated; "
             "\"J/1000 keys\" is the same number x 1000 (the unit of Patterson2025). Pooled value = total delta J / total keys. "
             "The 95 %% interval is a t-interval on the per-repeat J/key (n-1 degrees of freedom); with one repeat there is no interval. "
             "\"Not converged\" marks a half-width above %.0f %% of the pooled value. \"Gross J/1000\" is LIVE energy per 1000 keys "
             "including the idle baseline. \"Meter-step 95 %%\" is the half-width the meter's 3.6 J counter step alone would give the pooled "
             "J/key (see the header of e2_analyse.py); a t-interval below it is marked \"below meter resolution\" and is not a measure of "
             "uncertainty. Methods: %s.%s\n" %
             (a.converge_pct, ", ".join(methods_used) if methods_used else "none",
              " Rows are grouped by platform, method and (for sweeps) clock; groups are never pooled." if (len(methods_used) > 1 or have_freq) else ""))
    L.append("Input: %s.  Pairs used: %d; excluded: %d; smoke/calibration sessions %s.\n" %
             (", ".join(a.csv), len(good), len(bad), "included" if (a.include_smoke or a.sessions) else "left out"))
    L.append("## Sessions\n")
    L.append("| Session | Platform | Method | Pairs used | Excluded | Collector | e2 version |\n|---|---|---|---|---|---|---|")
    for s in sorted({p["session"] for p in use}):
        ps = [p for p in use if p["session"] == s]
        g = [p for p in ps if not p["excl"]]
        fs = sorted({p["freq"] for p in ps if p["freq"] is not None})
        L.append("| %s | %s | %s%s | %d | %d | %s | %s |" % (s, ps[0]["platform"], ps[0]["method"],
                 (" (%s MHz)" % ", ".join(mhz_txt(f) for f in fs)) if fs else "", len(g), len(ps) - len(g),
                 g[0]["collector"] if g else "", g[0]["e2_version"] if g else ""))
    L.append("")

    def table_head(meth):
        floor_name = "Start-up floor s" if meth == "shell" else "Shortest key s"
        return ("| Condition | n | Keys | J/key (pooled) | 95 % interval | Meter-step 95 % | J/1000 keys | Gross J/1000 | Delta W | Baseline W | "
                "s/key | " + floor_name + " | Repeats J/key | Note |\n|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")

    def table_row(s):
        iv = (("+/- %s (%s)" % (fmt(s["half95"]), ("%.0f %%" % s["half_pct"]) if s["half_pct"] is not None else "n/a")) if s["half95"] is not None else "n=1")
        nt = "not converged" if s["not_converged"] else ""
        if s["below_res"]:
            nt = (nt + "; " if nt else "") + "below meter resolution"
        if s["notes"]:
            nt = (nt + "; " if nt else "") + "; ".join(s["notes"])
        return ("| %s | %d | %s | %s | %s | +/- %s (%s) | %s | %s | %s | %s | %s | %s | %s | %s |" %
                (s["label"], s["n"], "{:,}".format(s["keys"]), fmt(s["pooled_j_key"]), iv, fmt(s["quant95"]),
                 ("%.1f %%" % s["quant95_pct"]) if s["quant95_pct"] is not None else "n/a",
                 fmt(s["j1000"]), fmt(s["gross_j1000"]), fmt(s["dW"]), fmt(s["base_W"]), fmt(s["s_key"]), fmt(s["floor"]),
                 ", ".join(fmt(x) for x in s["repeats"]), nt))

    for plat in plats:
        for meth in methods_used:
            ss = [s for s in summ if s["platform"] == plat and s["method"] == meth and s["freq"] is None]
            if not ss:
                continue
            L.append("## %s%s\n" % (plat, (" (%s)" % meth) if len(methods_used) > 1 else ""))
            L.append(table_head(meth))
            for s in ss:
                L.append(table_row(s))
            L.append("")
    # ---- clock sweeps
    if have_freq:
        L.append("## Clock sweeps\n")
        L.append("One block per platform and method. Cells are pooled values over the repeats of that clock (n in the last table). "
                 "Delta J is what the keygen causes; gross includes the idle baseline, which rises with the clock, so the two can rank the clocks "
                 "differently. The measured clock is the busy-core frequency read at the gate, against the pinned target.\n")
        for plat in plats:
            for meth in methods_used:
                ss = [s for s in summ if s["platform"] == plat and s["method"] == meth and s["freq"] is not None]
                if not ss:
                    continue
                fqs = sorted({s["freq"] for s in ss})
                labs = [l for l in labels_order if any(s["label"] == l for s in ss)]
                get = {(s["label"], s["freq"]): s for s in ss}
                head = "| Condition | " + " | ".join("%s MHz" % mhz_txt(f) for f in fqs) + " |\n|---|" + "---|" * len(fqs)

                def block(title, fn):
                    L.append("**%s, %s: %s**\n" % (plat, meth, title))
                    L.append(head)
                    for l in labs:
                        cells = []
                        for f in fqs:
                            s = get.get((l, f))
                            cells.append(fn(s) if s else "-")
                        L.append("| %s | %s |" % (l, " | ".join(cells)))
                    L.append("")
                block("delta J per 1000 keys (+/- 95 %)", lambda s: (fmt(s["j1000"]) + (" +/- " + fmt(s["half95"] * 1000) if s["half95"] is not None else "")
                                                                       + ("*" if s["not_converged"] else "") + ("^" if s["below_res"] else "")))
                block("delta W", lambda s: fmt(s["dW"]))
                block("gross J per 1000 keys", lambda s: fmt(s["gross_j1000"]))
                block("baseline W", lambda s: fmt(s["base_W"]))
                block("n repeats", lambda s: "%d" % s["n"])
                # clock check
                L.append("**%s, %s: clock check (target / measured median MHz, largest deviation, pairs flagged freq_off)**\n" % (plat, meth))
                L.append("| Clock | Target | Measured median | Largest deviation | freq_off pairs |\n|---|---|---|---|---|")
                for f in fqs:
                    sf = [s for s in ss if s["freq"] == f]
                    med = [s["meas_med"] for s in sf if s["meas_med"] is not None]
                    dv = [s["meas_dev"] for s in sf if s["meas_dev"] is not None]
                    L.append("| %s | %s | %s | %s | %d |" % (mhz_txt(f), mhz_txt(f), ("%g" % st.median(med)) if med else "-",
                                                             ("%.1f %%" % max(dv)) if dv else "-", sum(s["n_freq_off"] for s in sf)))
                L.append("")
        L.append("`*` not converged; `^` below meter resolution.\n")
    # ---- shell against library, same platform, no clock sweep
    pairs_sl = []
    for plat in plats:
        for lab in labels_order:
            sh = next((s for s in summ if s["platform"] == plat and s["label"] == lab and s["method"] == "shell" and s["freq"] is None), None)
            li = next((s for s in summ if s["platform"] == plat and s["label"] == lab and s["method"] == "library" and s["freq"] is None), None)
            if sh and li and li["j1000"] > 0:
                pairs_sl.append((plat, lab, sh, li))
    if pairs_sl:
        L.append("## Shell against library (same platform, no clock sweep)\n")
        L.append("The shell method generates each key with a new `openssl genpkey` process; the library method calls libcrypto in-process. "
                 "The ratio is the factor by which process launch and I/O inflate the energy of a key; the launch share is 1 - library/shell.\n")
        L.append("| Platform | Condition | Shell J/1000 | Library J/1000 | Shell / library | Launch share |\n|---|---|---|---|---|---|")
        for plat, lab, sh, li in pairs_sl:
            L.append("| %s | %s | %s | %s | %.0f | %.1f %% |" % (plat, lab, fmt(sh["j1000"]), fmt(li["j1000"]), sh["j1000"] / li["j1000"],
                                                              100 * (1 - li["j1000"] / sh["j1000"])))
        L.append("")
    # separability
    L.append("## Which fast conditions can be told apart\n")
    L.append("The fast conditions (X25519, the EC curves, ML-KEM, ML-DSA) take microseconds to milliseconds per key; with the shell method most of "
             "that is OpenSSL process start-up (the floor column is the shortest key time seen), with the library method it is the key generation "
             "itself. Two conditions are listed as indistinguishable when their 95 % intervals overlap. Needs at least two repeats. "
             "Intervals below meter resolution are widened to the meter-step half-width for this test.\n")
    for plat in plats:
        gset = sorted({(s["method"], s["freq"]) for s in summ if s["platform"] == plat},
                      key=lambda g: (METHOD_ORDER.index(g[0]) if g[0] in METHOD_ORDER else 9, -1.0 if g[1] is None else g[1]))
        for (meth, fq) in gset:
            fs = [s for s in summ if s["platform"] == plat and s["method"] == meth and s["freq"] == fq and s["label"].startswith(FAST_PREFIXES)]
            if not fs:
                continue
            name = plat + (" (%s)" % meth if len(methods_used) > 1 else "") + ("" if fq is None else " @ %s MHz" % mhz_txt(fq))
            if any(s["half95"] is None for s in fs):
                L.append("- %s: at least one condition has a single repeat; no intervals yet.\n" % name)
                continue
            hw = lambda s: max(s["half95"], s["quant95"])
            L.append("**%s**\n" % name)
            for s in sorted(fs, key=lambda x: x["pooled_j_key"]):
                lo, hi = s["pooled_j_key"] - hw(s), s["pooled_j_key"] + hw(s)
                ov = [o["label"] for o in fs if o is not s and not (o["pooled_j_key"] + hw(o) < lo or o["pooled_j_key"] - hw(o) > hi)]
                L.append("- %s: overlaps with %s" % (s["label"], ", ".join(ov) if ov else "none"))
            L.append("")
    # patterson
    pp = [s for s in summ if s["platform"] == "DUT-Pi5" and s["method"] == "shell" and s["freq"] is None and s["label"] in PATTERSON]
    if pp:
        L.append("## Pi 5 against Patterson2025 (Table 2), J per 1000 keys (shell method)\n")
        L.append("| Condition | This work | Patterson2025 | Ratio |\n|---|---|---|---|")
        for s in pp:
            L.append("| %s | %s | %s | %.2f |" % (s["label"], fmt(s["j1000"]), fmt(PATTERSON[s["label"]]), s["j1000"] / PATTERSON[s["label"]]))
        L.append("\nThe RSA figures are not expected to match: the earlier NULL matched only the iteration count (5 ms sleeps), so its "
                 "RSA delta contains idle energy; ours matches count and duration.\n")
    elif any(s["platform"] == "DUT-Pi5" and s["method"] == "library" and s["freq"] is None for s in summ):
        L.append("## Pi 5 against Patterson2025\n")
        L.append("Not shown: Patterson2025 used one `openssl` process per key, so it is comparable with the shell method only; "
                 "compare the library numbers with it only through the shell-against-library table.\n")
    L.append("## Checks\n")
    if checks:
        for c in checks:
            L.append("- " + c)
    else:
        L.append("No check fired.")
    L.append("")
    L.append("## Pairs left out\n")
    if bad:
        for p in bad:
            L.append("- %s %s %s: %s" % (p["platform"], p["label"], p["pair"], "; ".join(p["excl"])))
    else:
        L.append("None.")
    L.append("")
    fl = collections.Counter(n_ for p in good for n_ in p["notes"])
    if fl:
        L.append("## Flags kept (pair used, noted)\n")
        for k, v in fl.most_common():
            L.append("- %s: %d" % (k, v))
        L.append("")
    open(os.path.join(a.out, "e2_report.md"), "w").write("\n".join(L) + "\n")
    print("e2_analyse %s: %d pairs used, %d excluded, %d checks fired -> %s" % (VERSION, len(good), len(bad), len(checks), a.out))
    for c in checks[:12]:
        print("  check:", c)


if __name__ == "__main__":
    main()
