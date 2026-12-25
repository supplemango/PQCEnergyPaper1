# PQCEnergyPaper1

Code, analysis and results for the paper *Energy Benchmarking of Post-Quantum Cryptography: A Cross-Architecture Experimental Evaluation* (J. Cameron Patterson, William J. Buchanan and Naghmeh Moradpoor, Edinburgh Napier University).

The paper measures the energy of classical, post-quantum and hybrid key generation and key establishment on five platforms spanning ARM, x86 and RISC-V. It builds on [Patterson, Buchanan and Turino (2025)](https://www.mdpi.com/2624-800X/5/3/42) and its source repository, [billbuchanan/energy_pqc](https://github.com/billbuchanan/energy_pqc).

**Status: in preparation.** This repository is being populated alongside the draft paper.

## Where to start

| To find out | Read |
|---|---|
| What was run, in what order, and why | [EXPERIMENTS.md](EXPERIMENTS.md) |
| What every experimenter option does | [EXPERIMENTER_OPTIONS.md](EXPERIMENTER_OPTIONS.md) |
| What the Collector, calibration and analysis programs take | [TOOLS.md](TOOLS.md) |
| Which sessions feed the paper, and which were left out | [SESSIONS.md](SESSIONS.md) |
| How to turn the results into the paper's tables and figures | [REPRODUCE.md](REPRODUCE.md) |

## The four experiments

The paper numbers its experiments 1 to 4. The code, the file names and the session names use older labels (E2, E2b, E2d, E2c), so use this table to move between them.

| No. | Name | What it measures | Code label |
|---|---|---|---|
| 1 | Per-process | Key generation with `openssl genpkey` started once per key | E2 |
| 2 | In-process | Key generation through the OpenSSL library in one process, including X448 and four hybrids | E2b |
| 3 | Key establishment | Encapsulation, decapsulation and shared-secret derivation | E2d |
| 4 | Clock sweep | Key generation at fixed processor clocks | E2c |

One program, `code/E2/experimenter_e2d.py`, runs all four. It runs as root on the board under test, while `code/collector/collector.py` runs on the Collector that has that board's power meter. The experiment is chosen by `--method`, the conditions file and a few options. The exact command of every session is in [EXPERIMENTS.md](EXPERIMENTS.md).

## Platforms

Raspberry Pi 5, Raspberry Pi Compute Module 5, Orange Pi RV2 (RISC-V), GMKtec G5 NucBox (Intel N97) and Apple Mac mini (M4). Every board runs OpenSSL 3.5.8. All but the Mac run Ubuntu 24.04 LTS, and the Mac keeps its native macOS. Energy is measured with a Ruideng TC66C USB meter in each board's supply and logged by a separate Collector.

![The testbed with the Pi CM5 on test](docs/images/setup-photo.jpg)

*The testbed with the Pi CM5 on test: the TC66C energy meter, the Sabrent power supply, the isolated TP-Link switch, the Arctic external fan and a Raspberry Pi Collector. The RISC-V board at the top left is unused in this run and disconnected.*

## Method in brief

Each measured run (LIVE) is followed by a run (NULL) that has the same loop and the same duration but replaces the cryptographic operations with timed waits. The delta energy per operation is (E_LIVE − E_NULL) / N. Results are reported in joules per 1M operations, which equals microjoules per operation.

Results are pooled over the repeats of one session (total delta energy divided by total operations) and reported with a 95 % t-interval. The interval uses the larger of the spread between repeats and the half-width that the meter's 3.6 J step alone would give. A half-width above 10 % is treated as not converged. Results from different sessions are never pooled. Where a later session replaces a cell, that cell comes from the later session alone.

Before these experiments, a general benchmarking of the boards was run to set expectations of what each can do. It is outside this repository and is not needed to reproduce the results here.

## Contents

```
code/
  E2/          the experimenter, its conditions files, per-board calibration files,
               and the analysis, table and figure scripts
  lib/         platform_env.py and harness.py, the shared board set-up and run harness
  collector/   collector.py, which records the meter stream and the run markers
docs/
  images/      the setup photo, the block diagram and the run-sequence diagram (PNG for the pages, PDF for the full page)
results/
  collector1/  AllResults.csv, one row per run, for the sessions used in the paper
  collector2/  AllResults.csv, the same for the second Collector and meter
  screen/      the experimenter's and the Collector's screen output for each session
  tables/
    used/      the LaTeX tables behind the paper's tables and figures
    unused/    generated tables the paper does not use
    supplement.tex   a short document that includes the unused tables and plots
```

Only the runs behind the paper are included. Per-run meter traces, the experimenter's per-run JSON files and sessions that fed no result are not.

Versions of the code that produced the results: `experimenter_e2d.py` v20261210.1800, `e2_common.py` v20261014.2301, `platform_env.py` v20261020.2345, `harness.py` v20261013.1537 and `collector.py` v20261016.1410. Only `experimenter_e2d.py` is included. Most sessions of Exp 1, 2 and 4 ran under its earlier names, `experimenter_e2.py` and `experimenter_e2b.py`, which `experimenter_e2d.py` was built up from, and it takes the same options. [EXPERIMENTS.md](EXPERIMENTS.md) gives each command as run and as the equivalent for this file.

## Scope

ML-DSA signing and verification, and handshake-level measurements, are future work. One unit of each board was tested, so unit-to-unit variation is not separated from platform differences.

## Licence

The code is under the MIT licence (see `LICENSE`). The results and tables are under CC BY 4.0. Both are provisional and to be confirmed with the co-authors before release.

## Citation

See `CITATION.cff`.
