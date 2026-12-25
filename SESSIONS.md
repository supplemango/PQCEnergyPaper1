# Sessions

A session is one run of the experimenter on one board, from start to finish. Its name is `<date>-<time>-<board>[-<suffix>]`, for example `20261016-140000-DUT-Pi5`. This file lists every session behind a result in the paper, and the kinds of session that were left out and why. The commands are in [EXPERIMENTS.md](EXPERIMENTS.md).

Collector 1 is 192.168.55.200 and Collector 2 is 192.168.55.201. Each has its own meter.

## Sessions behind the paper

### Exp 1: per-process

| Board | Session | Collector | Pairs | Note |
|---|---|---|---|---|
| Pi 5 | 20261016-140000-DUT-Pi5 | 1 | 51 | |
| CM5 | 20261017-123613-DUT-CM5 | 1 | 51 | |
| RISC-V | 20261017-120727-DUT-RISCV | 2 | 51 | |
| PC | 20261016-135612-DUT-PC | 2 | 51 | |
| Mac | 20261018-103659-DUT-Mac | 1 | 51 | |
| Pi 5 | 20261018-170518-DUT-Pi5 | 2 | 6 | ML-KEM long run, analysed on its own |

### Exp 2: in-process

| Board | Session | Collector | Pairs | Note |
|---|---|---|---|---|
| Pi 5 | 20261019-172448-DUT-Pi5-E2B | 2 | 33 | |
| CM5 | 20261020-173656-DUT-CM5-E2B | 1 | 33 | |
| RISC-V | 20261020-105221-DUT-RISCV-E2B | 2 | 33 | |
| PC | 20261020-110542-DUT-PC-E2B | 1 | 33 | |
| Mac | 20261019-171606-DUT-Mac-E2B | 1 | 33 | |
| RISC-V | 20261212-182345-DUT-RISCV-E2B | 1 | 18 | top-up, replaces three cells (P-256, P-521, ML-DSA-44) |

### Exp 2 extension: X448 and the hybrids

| Board | Session | Collector | Pairs | Note |
|---|---|---|---|---|
| Pi 5 | 20261209-174711-DUT-Pi5-E2B | 1 | 20 | 4 repeats |
| CM5 | 20261210-133943-DUT-CM5-E2B | 2 | 25 | |
| RISC-V | 20261210-015511-DUT-RISCV-E2B | 1 | 25 | |
| PC | 20261211-000731-DUT-PC-E2B | 2 | 25 | |
| Mac | 20261210-142725-DUT-Mac-E2B | 1 | 20 of 25 | stopped by hand after 4 repeats. `AllResults.csv` also holds the flagged, unpaired LIVE row of pair 21 |

### Exp 3: key establishment

| Board | Session | Collector | Pairs | Note |
|---|---|---|---|---|
| Pi 5 | 20261211-105213-DUT-Pi5-E2B | 1 | 57 | |
| CM5 | 20261211-220207-DUT-CM5-E2B | 2 | 76 | |
| RISC-V | 20261211-233529-DUT-RISCV-E2B | 1 | 76 | |
| PC | 20261211-102929-DUT-PC-E2B | 2 | 57 | |
| Mac | 20261210-235154-DUT-Mac-E2B and 20261211-001936-DUT-Mac-E2B | 1 | 1 and 56 | one logical session, resumed. The first session's rows include the flagged, unpaired LIVE row of pair 2, which the resume ran again |
| RISC-V | 20261212-150117-DUT-RISCV-E2B | 1 | 16 | top-up, replaces two cells (ML-KEM-768-encaps and ML-KEM-1024-encaps) |

### Exp 4: clock sweep

| Board | Session | Collector | Pairs | Note |
|---|---|---|---|---|
| Pi 5 | 20261020-232800-DUT-Pi5-E2C | 2 | 75 | |
| CM5 | 20261021-023157-DUT-CM5-E2C | 1 | 75 | |
| RISC-V | 20261021-141335-DUT-RISCV-E2C | 2 | 60 | |
| PC | 20261021-220625-DUT-PC-E2C | 1 | 210 | 60 s runs |

## Sessions left out

Each of these is in the archive of raw logs but feeds no table or figure.

| Kind | Sessions | Why it is left out |
|---|---|---|
| Calibration | `...-CAL` sessions of 14 and 15 Oct, one or more per board | They set the number of keys per run for Exp 1 and hold no energy data |
| Smoke | every `...-SMOKE` session | Short end-to-end tests of the chain, not results |
| Aborted and re-run | Pi 5 20261016-010149 and 20261016-010657, PC 20261016-010358 and 20261016-010630, CM5 20261017-123506 and 20261017-123603, Mac 20261016-005552 and 20261018-103608, Pi 5 20261019-171502, PC 20261020-105128 | Terminated, interrupted or stopped before they finished, and the full session was run again |
| Trial runs of the last condition | Pi 5 20261015-131903 and 20261015-140734 | Trials of RSA-15360 before the full Exp 1 session |
| Complete but replaced | RISC-V 20261020-020704-E2B and PC 20261020-020950-E2B | Run again later the same day with the two Collectors swapped, for convenience |
| Pilot | Pi 5 20261019-124304-E2B | Short pilot without a target length |
| Session check | Pi 5 20261210-115330-E2B and its resume 20261210-131947-E2B | A second Pi 5 session of the extension. All five values were 1.0 to 3.7 % higher than in the first session, so the two were not combined |
| Meter comparison | the `...-M1-...` sessions on the PC and the Pi 5 | A comparison of the two meters, not used by the paper |
| Earliest sessions | Mac and RISC-V sessions of 12 and 13 Oct without a recorded command line | Made before the session record held the command line. They belong to the earlier capability baseline, which is not part of this repository. |

The register of the dissertation-era sessions, with the reason for each, is the audit log written on 22 Oct 2026. This file extends it with the sessions of the paper's extension.
