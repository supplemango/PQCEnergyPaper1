import csv, os, sys
USED = """
20261016-140000-DUT-Pi5 51
20261017-123613-DUT-CM5 51
20261017-120727-DUT-RISCV 51
20261016-135612-DUT-PC 51
20261018-103659-DUT-Mac 51
20261018-170518-DUT-Pi5 6
20261019-172448-DUT-Pi5-E2B 33
20261020-173656-DUT-CM5-E2B 33
20261020-105221-DUT-RISCV-E2B 33
20261020-110542-DUT-PC-E2B 33
20261019-171606-DUT-Mac-E2B 33
20261212-182345-DUT-RISCV-E2B 18
20261209-174711-DUT-Pi5-E2B 20
20261210-133943-DUT-CM5-E2B 25
20261210-015511-DUT-RISCV-E2B 25
20261211-000731-DUT-PC-E2B 25
20261210-142725-DUT-Mac-E2B 20
20261211-105213-DUT-Pi5-E2B 57
20261211-220207-DUT-CM5-E2B 76
20261211-233529-DUT-RISCV-E2B 76
20261211-102929-DUT-PC-E2B 57
20261210-235154-DUT-Mac-E2B 1
20261211-001936-DUT-Mac-E2B 56
20261212-150117-DUT-RISCV-E2B 16
20261020-232800-DUT-Pi5-E2C 75
20261021-023157-DUT-CM5-E2C 75
20261021-141335-DUT-RISCV-E2C 60
20261021-220625-DUT-PC-E2C 210
"""
used = {l.split()[0]: int(l.split()[1]) for l in USED.strip().splitlines()}
src = {"collector1": "~/data/Collector/E2/AllResults.csv",
       "collector2": "~/data/Collector2/E2/AllResults.csv"}
found = {}
for name, path in src.items():
    path = os.path.expanduser(path)
    outdir = os.path.expanduser("~/repo-results/" + name)
    os.makedirs(outdir, exist_ok=True)
    with open(path, newline="") as f, open(outdir + "/AllResults.csv", "w", newline="") as g:
        rd = csv.reader(f)
        w = csv.writer(g, lineterminator="\n")
        head = next(rd)
        w.writerow(head)
        if "Experiment_ID" not in head:
            sys.exit("no Experiment_ID column. Header is: " + ",".join(head))
        k = head.index("Experiment_ID")
        n_in = n_out = 0
        for row in rd:
            n_in += 1
            sid = row[k].split("-Exp")[0]
            if sid in used:
                w.writerow(row)
                n_out += 1
                found.setdefault(sid, {}).setdefault(name, 0)
                found[sid][name] += 1
    print("%s: %d rows read, %d kept" % (name, n_in, n_out))
print()
bad = 0
for sid, pairs in used.items():
    where = found.get(sid, {})
    n = sum(where.values())
    ok = (n == 2 * pairs and len(where) == 1)
    bad += not ok
    print("%-34s expected %4d  found %4d  %-18s %s" % (sid, 2 * pairs, n, ",".join(where), "ok" if ok else "CHECK"))
print("\n%d of %d sessions ok" % (len(used) - bad, len(used)))
