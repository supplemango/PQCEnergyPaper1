# Reproducing the results

This file gives the commands that turn the Collectors' `AllResults.csv` files into the tables and figures of the paper. They are the commands as run, on the jump host, from `~/pqc/E2`. In this repository `~/pqc/E2` is `code/E2` and the two `AllResults.csv` files are in `results/`.

Collector 1 is `~/data/Collector/E2/AllResults.csv` and Collector 2 is `~/data/Collector2/E2/AllResults.csv`. The analysis is given both and picks the rows by session name.

## Step 1: analyse the sessions

`e2_analyse.py` reads the Collectors' files and a list of sessions (`--sessions`) and writes a report folder holding `e2_summary.csv`, one row per platform, method, clock and condition. Only the sessions named are used. The session names are in [SESSIONS.md](SESSIONS.md).

| Report folder | Sessions |
|---|---|
| `report-e2-5board` | Exp 1: the five main sessions |
| `report-e2-mlkem-long` | Exp 1: the ML-KEM long run (Collector 2 only) |
| `report-e2b-vs-e2` | Exp 2 and Exp 1 together: the five Exp 2 and the five Exp 1 sessions |
| `report-e2b-ext-11dec` | Exp 2 extension: the five extension sessions |
| `report-e2b-topup-12dec` | Exp 2 top-up: the RISC-V session |
| `report-e2c-pi5-cm5`, `report-e2c-riscv`, `report-e2c-pc` | Exp 4: one report per platform group |
| `report-e2d-mac-11dec`, `report-e2d-pi5-11dec`, `report-e2d-cm5-12dec`, `report-e2d-pc-11dec`, `report-e2d-riscv-12dec`, `report-e2d-riscv-topup-12dec` | Exp 3: one report per board, and the RISC-V top-up on its own |

For example, the Exp 1 report was made with:

```
python3 e2_analyse.py ~/data/Collector/E2/AllResults.csv ~/data/Collector2/E2/AllResults.csv \
  --sessions 20261016-140000-DUT-Pi5 20261017-123613-DUT-CM5 20261017-120727-DUT-RISCV 20261016-135612-DUT-PC 20261018-103659-DUT-Mac \
  --out ~/report-e2-5board
```

and the Exp 2 extension report with:

```
python3 e2_analyse.py ~/data/Collector/E2/AllResults.csv ~/data/Collector2/E2/AllResults.csv --out ~/report-e2b-ext-11dec/ \
  --sessions 20261209-174711-DUT-Pi5-E2B 20261210-015511-DUT-RISCV-E2B 20261210-142725-DUT-Mac-E2B 20261210-133943-DUT-CM5-E2B 20261211-000731-DUT-PC-E2B
```

The other reports follow the same pattern. The `--sessions` list of each is in the table above and in `SESSIONS.md`. The Exp 3 Mac report names both of its sessions (the first and the resume).

## Step 2: combine the summaries

Three tables need results from more than one report, so their summaries are made by joining reports row by row. Each row stays one session's own result and nothing is recomputed. This was checked: every row of each combined file is identical to a row of a per-session summary.

| Combined summary | Made from |
|---|---|
| `report-e2c-all/e2_summary.csv` | the three Exp 4 reports |
| `report-e2d-all/e2_summary_v2.csv` | the six Exp 3 reports, with the RISC-V top-up replacing two RISC-V cells |
| `report-e2b-topup-merged/e2_summary.csv` | `report-e2b-vs-e2` with the RISC-V top-up replacing three RISC-V cells |

The joining is done by `code/E2/combine_summaries.py`. It reads the summaries in the order given and a row (platform, condition, method, clock) that appears again later replaces the earlier one. For the Exp 2 table:

```
python3 combine_summaries.py ~/report-e2b-topup-merged/e2_summary.csv \
  ~/report-e2b-vs-e2/e2_summary.csv ~/report-e2b-topup-12dec/e2_summary.csv
```

The other two combined summaries are made the same way:

```
python3 combine_summaries.py ~/report-e2c-all/e2_summary.csv \
  ~/report-e2c-pi5-cm5/e2_summary.csv ~/report-e2c-riscv/e2_summary.csv ~/report-e2c-pc/e2_summary.csv
python3 combine_summaries.py ~/report-e2d-all/e2_summary_v2.csv \
  ~/report-e2d-pi5-11dec/e2_summary.csv ~/report-e2d-cm5-12dec/e2_summary.csv ~/report-e2d-riscv-12dec/e2_summary.csv \
  ~/report-e2d-pc-11dec/e2_summary.csv ~/report-e2d-mac-11dec/e2_summary.csv ~/report-e2d-riscv-topup-12dec/e2_summary.csv
```

The Exp 3 order matters, because the RISC-V top-up goes last so that it replaces its two cells. The three combined summaries were regenerated this way from the `AllResults.csv` files in this repository. The Exp 2 main table, the Exp 4 ratio table and the Exp 3 rows file (`e2d_rows_v3.tex`) came out identical to the ones the paper used, apart from the comment line.

## Step 3: tables and figures

Exp 1, per-process:

```
python3 e2_tables.py ~/report-e2b-vs-e2/e2_summary.csv ~/tables-e2-floor --method shell --tag e2 --quant-floor
python3 e2_figs.py ~/report-e2b-vs-e2/e2_summary.csv ~/figs-e2 --method shell --tag e2 --per 1000000 --ymin-energy 5000
```

Exp 2, in-process, and the per-process against in-process factors:

```
python3 e2_tables.py ~/report-e2b-topup-merged/e2_summary.csv ~/tables-e2b-v2 --method library --tag e2b --quant-floor
python3 e2_figs.py ~/report-e2b-topup-merged/e2_summary.csv ~/figs-e2b-v2 --method library --quant-floor --tag e2b --per 1000000
```

Exp 4, clock sweep:

```
python3 e2_tables.py ~/report-e2c-all/e2_summary.csv ~/tables-e2c --method library --tag e2c --sweep
python3 e2_figs.py ~/report-e2c-all/e2_summary.csv ~/figs-e2c --sweep --method library --tag e2c --per 1000000 --quant-floor
```

Exp 3, key establishment. `e2d_compare.py` pools the key-establishment cells and takes the key-generation values from the Exp 2 reports:

```
python3 e2d_compare.py ~/report-e2d-all/e2_summary_v2.csv \
  --keygen ~/report-e2b-vs-e2/e2_summary.csv \
  --keygen ~/report-e2b-ext-11dec/e2_summary.csv \
  --keygen ~/report-e2b-topup-12dec/e2_summary.csv \
  --latex ~/tables-e2d/e2d_rows_v3.tex > ~/e2d_compare_12dec_c.txt
```

The two figures with the extension and the complete exchange are drawn by scripts with the pooled values typed in. Each script's header says which table the numbers come from.

```
python3 e2b_hybrid_keygen_fig_v4.py <output.pdf>        # Exp 2 extension, key generation
python3 e2d_exchange_fig.py yellow                      # Exp 3, complete exchange
```

The Pi-CM5 against Pi 5 comparison reads any summary:

```
python3 cm5_vs_pi5.py <e2_summary.csv>
```

The paper's 9 % for the Pi-CM5 against the Pi 5 is the mean of this script's delta-energy ratios. For Exp 1 it reads `report-e2b-vs-e2/e2_summary.csv` (shell rows, mean 0.904) and for Exp 2 `report-e2b-topup-merged/e2_summary.csv` (library rows, mean 0.912). For the clock sweep it reads `report-e2c-all/e2_summary.csv`. The per-process floor table of Fig. 3 is the `e2_tables.py ... --quant-floor` command in Step 3 above.

## The rule behind every table

Every `.tex` file written by `e2_tables.py` starts with a comment line holding the script version, the date, the md5 of the summary it was made from, and the command. So each table in `tables/` can be traced to its summary.
