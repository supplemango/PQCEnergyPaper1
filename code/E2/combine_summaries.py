#!/usr/bin/env python3
# VERSION v20261225.1400
"""
combine_summaries.py -- join per-session e2_summary.csv files into one summary, row by row.

Usage:  python3 combine_summaries.py OUT.csv IN1.csv [IN2.csv ...]

A row is identified by (platform, label, method, freq_mhz). The inputs are read in order and a row that appears in a
later input REPLACES the same row from an earlier one, so a top-up session's cells replace the cells it topped up. Rows
that are new are added. Every output row is an input row exactly as written: nothing is recomputed, so each cell still
belongs to one session alone. The columns are those of the first input (a later input may not add any).
"""
import csv
import sys

KEY = ("platform", "label", "method", "freq_mhz")


def main(argv):
    if len(argv) < 3:
        print(__doc__)
        return 2
    out, ins = argv[1], argv[2:]
    rows, order, header, replaced, added = {}, [], None, 0, 0
    for path in ins:
        with open(path, newline="") as f:
            rd = csv.DictReader(f)
            if header is None:
                header = rd.fieldnames
            elif rd.fieldnames != header:
                sys.exit("%s: columns differ from the first input" % path)
            for r in rd:
                k = tuple(r[c] for c in KEY)
                if k in rows:
                    replaced += 1
                else:
                    order.append(k)
                    added += 1
                rows[k] = r
    with open(out, "w", newline="") as g:
        w = csv.DictWriter(g, fieldnames=header, lineterminator="\n")
        w.writeheader()
        for k in order:
            w.writerow(rows[k])
    print("combine_summaries: %d rows written (%d replaced) -> %s" % (len(order), replaced, out))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
