import csv, sys, math, collections
path = sys.argv[1]
rows = list(csv.DictReader(open(path)))
def f(x):
    try: return float(x)
    except (TypeError, ValueError): return None
d = {}
for r in rows:
    if r["platform"] not in ("DUT-Pi5", "DUT-CM5"): continue
    key = (r.get("method") or "shell", r["label"], f(r.get("freq_mhz")))
    d.setdefault(key, {})[r["platform"]] = r
def rel(r):   # relative 95 % half-width of the pooled value, floored at the meter step
    p = f(r["J_per_key_pooled"]); h = f(r["ci95_halfwidth"]) or 0.0
    q = f(r.get("meter_step_ci95_J_per_key")) or 0.0
    return max(h, q) / abs(p) if p else float("nan")
print("method label freq | Pi5 dJ/1000  CM5 dJ/1000  CM5/Pi5 (+/-) | Pi5 dW  CM5 dW  Pi5-CM5 W | s/key ratio")
byfreq = collections.defaultdict(list)
for key in sorted(d, key=lambda k: (k[0], k[2] or 0, k[1])):
    if "DUT-Pi5" not in d[key] or "DUT-CM5" not in d[key]: continue
    a, b = d[key]["DUT-Pi5"], d[key]["DUT-CM5"]
    ja, jb = f(a["J_per_1000_keys"]), f(b["J_per_1000_keys"])
    wa, wb = f(a["delta_W"]), f(b["delta_W"])
    ra = jb / ja
    err = ra * math.sqrt(rel(a)**2 + rel(b)**2)
    sk = f(b["s_per_key"]) / f(a["s_per_key"])
    byfreq[(key[0], key[2])].append(ra)
    print("%-7s %-12s %-6s | %10.4g %10.4g  %.3f (+/-%.3f) | %6.3f %6.3f %7.3f | %.3f" %
          (key[0], key[1], "-" if key[2] is None else "%g" % key[2], ja, jb, ra, err, wa, wb, wa - wb, sk))
print()
print("mean CM5/Pi5 delta-energy ratio over conditions, per method and clock")
for k in sorted(byfreq, key=lambda k: (k[0], k[1] or 0)):
    v = byfreq[k]
    print("%-7s %-6s  n=%2d  mean %.3f  min %.3f  max %.3f" % (k[0], "-" if k[1] is None else "%g" % k[1], len(v), sum(v)/len(v), min(v), max(v)))
