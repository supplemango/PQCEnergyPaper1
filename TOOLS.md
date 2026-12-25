# Other programs

The options of the experimenter are in [EXPERIMENTER_OPTIONS.md](EXPERIMENTER_OPTIONS.md). This file covers the rest. Only the options that need more than their name are explained, and each program prints the full list with `--help`.

## Collector: `code/collector/collector.py` (v20261016.1410)

Runs on the Collector Pi that has the meter and runs until stopped with Ctrl+C. It listens for the experimenter's messages (GETREADY, START, STOP, SUMMARY), reads the TC66C about once a second, and writes one row per run to `<outroot>/E<experiment>/AllResults.csv`, plus a trace file per run. On Ctrl+C it prints one line per row it wrote, grouped by session, with the LIVE minus NULL delta under each pair. That printout is the Collector screen output in `results/screen/`.

| Option | Default | Meaning |
|---|---|---|
| `--device PATH` | the TC66C's `/dev/serial/by-id/` path | Serial device of the meter. |
| `--port N` | 65432 | UDP port to listen on. The experimenter's `--port` must match. |
| `--outroot DIR` | `~` | Folder in which `E2`, `E3` and so on are created at the first GETREADY. |
| `--summary-timeout S` | 10 | Seconds after STOP before a row is written without a SUMMARY. The row is then flagged `no_summary`. |
| `--nonet-delaystart S`, `--nonet-duration S` | off | Self-test with no board attached. The Collector simulates one run with these delays. |

Both Collectors ran the same program, v20261016.1410, except for the Exp 1 sessions of the Pi 5 and the PC, which ran v20261015.2234. Collector 1 is 192.168.55.200 and Collector 2 is 192.168.55.201.

## Calibration: `code/E2/calibrate_e2.py` (v20261014.2301)

Used for Exp 1 only. It runs as root on the board and times single `openssl genpkey` calls for every condition of `conditions.csv`, then writes `calibration_<board>.csv` next to the program. The experimenter divides the target run length by seconds per key to get the number of keys per run. If the file already has an entry for a condition, it asks whether to redo it.

| Option | Default | Meaning |
|---|---|---|
| `--seconds S` | 60 | Measure each condition for at least this long, finishing the key in progress. |
| `--cap-seconds S` | 900 | Give up on a condition after this long. A single RSA-15360 key can take many minutes on the slower boards. |
| `--openssl PATH`, `--conditions FILE`, `--fan-confirmed`, `--cpu-clock X` | as the experimenter | Same meaning as the experimenter options of that name. |

## Analysis: `code/E2/e2_analyse.py`

Reads the Collector's `AllResults.csv` files and writes the report folder, including `e2_summary.csv` (one row per board, method, clock and condition). Every report in [REPRODUCE.md](REPRODUCE.md) names its sessions explicitly with `--sessions`.

| Option | Meaning |
|---|---|
| `csv ...` | One or more `AllResults.csv` files. The two Collectors' files are given together. |
| `--out DIR` | Report folder (required). |
| `--sessions ID ...` | Allow-list of session ids. Without it every non-smoke session in the files is used, which would pool sessions, so it is always given. |
| `--drop ID ...` | Session ids to leave out. |
| `--include-smoke` | Include the smoke sessions, which are skipped by default. |
| `--exclude-flags F ...` | Also drop pairs carrying these flags, for example `freq_off gate_plateau`. |
| `--converge-pct P` | Half-width limit, in percent, for calling a cell converged. The paper uses 10. |
| `--baseline-pct`, `--min-base-s` | Limits of the baseline sanity checks. Left at their defaults for every report. |

## Tables and figures: `e2_tables.py`, `e2_figs.py`

Both read `e2_summary.csv` and write into an output folder.

```
python3 e2_tables.py E2_SUMMARY.csv OUTDIR [--method shell|library] [--tag TAG] [--quant-floor] [--sweep]
python3 e2_figs.py   E2_SUMMARY.csv OUTDIR [--method shell|library] [--tag TAG] [--quant-floor] [--per 1000|1000000] [--ymin-energy N] [--sweep] [--auto-y] [--platforms P ...]
```

| Option | Meaning |
|---|---|
| `--method` | Which rows to use. Rows with a clock are never used unless `--sweep` is given. Default shell. |
| `--tag` | Prefix of the files and of the LaTeX labels. The paper's tags are `e2` (Exp 1), `e2b` (Exp 2) and `e2c` (Exp 4). |
| `--quant-floor` | Show as the interval the larger of the t-interval and the half-width of the meter's 3.6 J step. Used for every library table and figure. |
| `--sweep` | The clock-sweep tables or figures (Exp 4). Use with `--tag e2c`. |
| `--per` | Figures only. The number of keys the axes refer to, 1000 or 1000000 (joules per 1M keys). |
| `--ymin-energy N` | Figures only. Lower limit of the energy axis of the main figure. |

The tables script writes the main, baseline, floor, Patterson, cross and shell-versus-library tables, plus a separability CSV. The figures script writes the time and energy figures, with RSA on a pair of its own. `e2_figs.py` writes the Exp 1, 2 and 4 figures only. The Exp 2 extension and Exp 3 figures come from `e2b_hybrid_keygen_fig.py` and `e2d_exchange_fig.py`, which hold their values in the file.

## Exp 3 and helpers

- `e2d_compare.py SUMMARY.csv [--keygen SUMMARY.csv ...] [--latex FILE]` pools the Exp 3 sessions and puts them beside the key-generation results given with `--keygen`, one per summary. The text report goes to standard output and the LaTeX rows to `--latex`. It has no `--help`.
- `rec_e2.py ALLRESULTS.csv SESSION` prints the Collector's listing of one session from the CSV, in the same form as the screen output.
- `cm5_vs_pi5.py` compares the Pi CM5 with the Pi 5 from a summary. The header of the script says how it is called.

## combine_summaries.py

```
python3 combine_summaries.py OUT.csv IN1.csv [IN2.csv ...]
```

Joins summaries row by row. A row that appears in a later input replaces the same row from an earlier one. Nothing is recomputed.

## cut_results.py

Cuts a Collector's `AllResults.csv` down to the sessions used in the paper. It is how the two files in `results/` were made.
