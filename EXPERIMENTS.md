# The experiments

## The setup

![Block diagram of the experimental setup](docs/images/Schematic.png)

*Block diagram of the setup. The devices under test (DUTs) run the cryptographic experiments, and the Collectors record supply voltage and current from the TC66C meters. Trigger messages over the network (GETREADY, START, STOP) mark each measurement window. The SSH jump host also serves GPS-disciplined NTP. The full-page PDF is [docs/images/Schematic.pdf](docs/images/Schematic.pdf), and a photo of the hardware is in the [README](README.md).*

This file tells the story of the experiments behind the paper in the order they were done, with the exact command for each session. Every option is explained in [EXPERIMENTER_OPTIONS.md](EXPERIMENTER_OPTIONS.md).

**Program names.** The session records name the program that ran. That is `experimenter_e2.py` for Exp 1, the extension, Exp 4 and the top-ups, `experimenter_e2b.py` for the October Exp 2 sessions and `experimenter_e2d.py` for Exp 3. This repository holds only `code/E2/experimenter_e2d.py` (v20261210.1800), which was built up from those and runs all four experiments with the same options. Every command below is given as run and, where the program differs, as the equivalent for `experimenter_e2d.py`.

Each experiment grew out of what the one before it showed.

1. **Exp 1, per-process.** Measure key generation the way a shell script would, one `openssl` process per key. It showed that process start-up swamps the key generation itself for every fast algorithm.
2. **Exp 2, in-process.** Remove the start-up by generating keys in a loop inside one process. This separates the algorithms and the parameter sets that Exp 1 could not. The extension adds X448 and four hybrid key exchanges. Top-up sessions on the RISC-V board re-run the cells that had not converged.
3. **Exp 4, clock sweep.** Repeat the in-process measurement at pinned CPU clocks, to see how energy per key changes with the clock.
4. **Exp 3, key establishment.** Measure the other half of a key exchange: encapsulation, decapsulation and key derivation, for the same algorithms and hybrids.

The numbers in the paper are labelled Exp 1 to 4. The code and the data folders use older internal labels.

| Paper | Internal label | Question |
|---|---|---|
| Exp 1 per-process | E2 | What does a key cost when each key is a new `openssl` process? |
| Exp 2 in-process | E2b | What does the key generation itself cost? |
| Exp 3 key establishment | E2d (sub-experiment `kem`) | What do encapsulation, decapsulation and derivation cost? |
| Exp 4 clock sweep | E2c | How does the cost change with the CPU clock? |

## Shared method

- **Five boards:** Raspberry Pi 5, Raspberry Pi Compute Module 5 (CM5), Orange Pi RV2 (RISC-V), N97 PC and Mac mini M4. The Mac has no clock control, so it is not in Exp 4.
- **Software:** OpenSSL 3.5.8, the same build on every board.
- **Pairs.** Each measurement is a LIVE run (N operations) followed by a NULL run of the same duration in which the board only waits. The energy of the NULL run is subtracted, which removes the idle draw.
- **Energy** is read from a TC66C USB meter in the board's power path. A Collector (a small computer per meter) records it and writes one row per run to `AllResults.csv`. Collector 1 is 192.168.55.200 and Collector 2 is 192.168.55.201, each with its own meter. The board and the Collector talk over UDP.
- **Control.** Each run starts only when the board has reached its reference temperature (the thermal gate), the clock is synced from the jump host, and the internet cable is disconnected.
- **Repeats and order.** Each condition is repeated in shuffled blocks. A cell counts as converged when the half-width of its 95 % interval is within 10 % of its value.
- **One result per session.** A session is never merged with another to make a cell. Where a later session replaces a cell, that cell comes from the later session alone.

![The sequence of a measurement session](docs/images/run-sequence.png)

*The sequence of a session. Green: the steps of every run, LIVE or NULL, on the board (left) and the Collector (right). The dashed arrows are messages sent over UDP with no reply. Dashed outline: a pair, a LIVE run and its NULL run. Purple: the blocks of repeats that wrap the pairs. Every run follows the same steps, so any effect of the preparation is the same in both runs of a pair and cancels in the difference. The full-page PDF and the TikZ source are in [docs/images](docs/images).*

## Exp 1: per-process

**Method.** `--method shell`. For every key the program starts `openssl genpkey <args> -out /dev/null`, so the time per key includes starting the program. There were 17 conditions with 3 repeats, 51 pairs per board. The last condition (RSA-15360) is run after the others.

**Calibration.** The shell method needs to know how long one key takes on each board, so every board first ran `calibrate_e2.py` (v20261014.2301) once. It times each of the 17 conditions for 60 s (capped at 900 s) and writes `calibration_DUT-<board>.csv`, which the experimenter reads to set the number of keys in each run. The screen output of each calibration is in `results/screen/`. The later experiments have no separate step. The experimenter calibrates in-line at the start of every session (`--calibrate-seconds`, 10 s per condition), and the screen shows it as the `Calibrating` line. Exp 1 kept the separate step because it includes the RSA conditions.

**Program and command as run.** `experimenter_e2.py` (v20261015.1244, v20261017.1620 on the Mac) was run on each board as:

```
sudo python3 ~/pqc/E2/experimenter_e2.py --repeats 3 [--collector IP] [--internet-always]
```

The equivalent with the current program is `experimenter_e2d.py --method shell --repeats 3`. `--internet-always` is used on the Mac, which has no separate internet cable.

| Board | Session | Collector | Pairs |
|---|---|---|---|
| Pi 5 | 20261016-140000-DUT-Pi5 | 1 | 51 |
| CM5 | 20261017-123613-DUT-CM5 | 1 | 51 |
| RISC-V | 20261017-120727-DUT-RISCV | 2 | 51 |
| PC | 20261016-135612-DUT-PC | 2 | 51 |
| Mac | 20261018-103659-DUT-Mac | 1 | 51 |

**Supporting run: ML-KEM long.** Process start-up hides the small differences between the three ML-KEM parameter sets. To see whether much longer runs would reveal them, the Pi 5 ran each set twice for 500,000 keys (6 pairs, about an hour per run), resumed from a hand-made schedule, `sched_mlkem_long.csv`.

```
sudo python3 ~/pqc/E2/experimenter_e2.py --resume ~/sched_mlkem_long.csv --collector 192.168.55.201
```

Session 20261018-170518-DUT-Pi5, analysed on its own. ML-KEM-512 came out slightly lower in both blocks, but ML-KEM-768 and ML-KEM-1024 were not separated.

**What it led to.** The shell method cannot separate fast keys, because starting the program is almost all of each key's time. Exp 2 removes it.

## Exp 2: in-process

**Method.** `--method library`. The program loads OpenSSL's `libcrypto` into Python and generates keys in a loop in one process. It makes a new context, initialises it, sets the options, generates the key and frees it for every key, and writes nothing out. The number of keys per run is chosen from a rate measured at the start of the session so that each run lasts the target (300 s). This calibration is in-line, with 10 s per condition at the start of every session.

**Program and command as run.** `experimenter_e2b.py` (v20261019.1230), 11 conditions with 3 repeats, 33 pairs per board:

```
sudo python3 ~/pqc/E2/experimenter_e2b.py --target-seconds 300 [--collector IP] [--libcrypto PATH] [--internet-always]
```

The equivalent with the current program is `experimenter_e2d.py --method library --target-seconds 300`.

| Board | Session | Collector | Pairs |
|---|---|---|---|
| Pi 5 | 20261019-172448-DUT-Pi5-E2B | 2 | 33 |
| CM5 | 20261020-173656-DUT-CM5-E2B | 1 | 33 |
| RISC-V | 20261020-105221-DUT-RISCV-E2B | 2 | 33 |
| PC | 20261020-110542-DUT-PC-E2B | 1 | 33 |
| Mac | 20261019-171606-DUT-Mac-E2B | 1 | 33 |

### Extension: X448 and the hybrids

After the dissertation the in-process experiment was extended with five more conditions: X448, and the hybrids X25519MLKEM768, SecP256r1MLKEM768, SecP384r1MLKEM1024 and X448MLKEM1024. The runs are 600 s long (the default). `experimenter_e2.py` (v20261020.2345) was run on each board as:

```
sudo python3 ~/pqc/E2/experimenter_e2.py --method library --conditions ~/pqc/E2/conditions_e2b_ext.csv --subexp bext --repeats 5 [--collector IP] [--internet-always]
```

The equivalent with the current program is the same command with `experimenter_e2d.py`.

| Board | Session | Collector | Repeats | Pairs | Time |
|---|---|---|---|---|---|
| Pi 5 | 20261209-174711-DUT-Pi5-E2B | 1 | 4 | 20 | 7 h 47 min |
| RISC-V | 20261210-015511-DUT-RISCV-E2B | 1 | 5 | 25 | 8 h 38 min |
| CM5 | 20261210-133943-DUT-CM5-E2B | 2 | 5 | 25 | 10 h 01 min |
| PC | 20261211-000731-DUT-PC-E2B | 2 | 5 | 25 | 8 h 49 min |
| Mac | 20261210-142725-DUT-Mac-E2B | 1 | 4 | 20 of 25 | stopped |

The Pi 5 was run with `--repeats 4`. The Mac session was stopped by hand after four repeats (20 of 25 pairs) to save time.

**Supporting run: Pi 5 session-to-session check.** Before settling on one session per board, a second Pi 5 session of the same five conditions was run with one repeat (20261210-115330-DUT-Pi5-E2B, `--repeats 1`). The meter's USB data link stopped answering partway through, so the session was terminated after 3 of 5 pairs and the schedule was resumed in a new session (20261210-131947-DUT-Pi5-E2B, 2 pairs, `--resume`). All five values were 1.0 to 3.7 % higher than in the first session, so the sessions were not combined. The paper's Pi 5 values come from the first session only.

### Top-up: RISC-V cells that had not converged

Three RISC-V cells of Exp 2 did not converge with 3 repeats: P-256, P-521 and ML-DSA-44. They were re-run in one session of their own with 6 repeats of 300 s (18 pairs, 3 h 12 min, no errors).

```
sudo python3 ~/pqc/E2/experimenter_e2.py --method library --conditions ~/conditions_e2b_topup.csv --subexp btop --repeats 6 --target-seconds 300
```

Session 20261212-182345-DUT-RISCV-E2B, Collector 1. The three cells come from this session alone and replace the original ones.

**What it led to.** In-process generation separates the ML-KEM sets, the elliptic curves and the ML-DSA sets that Exp 1 could not. The next question was how the cost depends on the CPU clock (Exp 4), and then what the other half of a key exchange costs (Exp 3).

## Exp 4: clock sweep

**Method.** The in-process method at pinned CPU clocks. Between pairs the clock is pinned (the minimum and maximum of every cpufreq policy are set equal and read back) and the starting limits are restored at the end. The number of keys scales with the clock so that every run lasts about the target. There were 5 conditions with 3 repeats. The conditions file is `conditions_e2c.csv`.

**Program and command as run.** `experimenter_e2.py` (v20261020.2345):

```
sudo python3 ~/pqc/E2/experimenter_e2.py --method library --freqs <clocks> --target-seconds <seconds> --collector <IP>
```

The equivalent with the current program is the same command with `experimenter_e2d.py`.

| Board | Session | Clocks (MHz) | Run length | Collector | Pairs |
|---|---|---|---|---|---|
| Pi 5 | 20261020-232800-DUT-Pi5-E2C | 1600, 1800, 2000, 2200, 2400 | 300 s | 2 | 75 |
| CM5 | 20261021-023157-DUT-CM5-E2C | 1600, 1800, 2000, 2200, 2400 | 300 s | 1 | 75 |
| RISC-V | 20261021-141335-DUT-RISCV-E2C | 819, 1000, 1228, 1600 | 300 s | 2 | 60 |
| PC | 20261021-220625-DUT-PC-E2C | 1000 to 3600 in 200 steps (14 clocks) | 60 s | 1 | 210 |

A requested clock is snapped to the nearest step the board offers if it is within 1 %. The RISC-V step typed as 1228 is 1228.8 MHz. The PC runs are shorter (60 s) because of the number of clocks.

## Exp 3: key establishment

**Method.** The in-process method, extended with an operation for each condition. A condition is an algorithm plus `-op encaps`, `-op decaps` or `-op derive`. The one-off setup (the key pair, the buffers, the ciphertext and the peer key) happens before any timer and only the operation is timed. Each operation is checked once at the start, and the two sides must agree on the secret. There are 19 conditions in `conditions_e2d.csv`: encapsulation and decapsulation for ML-KEM-512, 768 and 1024 and for the four hybrids (14), and derivation for X25519, X448, P-256, P-384 and P-521 (5). Runs are 300 s.

**Program and command as run.** `experimenter_e2d.py` (v20261210.1800):

```
sudo python3 ~/pqc/E2/experimenter_e2d.py --method library --conditions ~/pqc/E2/conditions_e2d.csv --subexp kem --repeats R --target-seconds 300 [--collector IP] [--internet-always]
```

| Board | Session | Collector | Repeats | Pairs | Time |
|---|---|---|---|---|---|
| Pi 5 | 20261211-105213-DUT-Pi5-E2B | 1 | 3 | 57 | 12 h 21 min |
| CM5 | 20261211-220207-DUT-CM5-E2B | 2 | 4 | 76 | 15 h 53 min |
| RISC-V | 20261211-233529-DUT-RISCV-E2B | 1 | 4 | 76 | 13 h 18 min |
| PC | 20261211-102929-DUT-PC-E2B | 2 | 3 | 57 | 10 h 33 min |
| Mac | 20261210-235154-DUT-Mac-E2B, then 20261211-001936-DUT-Mac-E2B | 1 | 3 | 1, then 56 | 10 h 23 min for the resume |

The Mac session was terminated after its first pair and resumed three minutes later from its own schedule with `--resume`. The two sessions are one logical session of 57 pairs, and the analysis treats them as one row set.

The session suffix `-E2B` is used for all of these so that the analysis treats them as in-process sessions. The sub-experiment letter `kem` distinguishes them in the Collector's files.

### Top-up: RISC-V encapsulation cells

Two RISC-V encapsulation cells did not converge with 4 repeats. They were re-run in a session of their own with 8 repeats (16 pairs, 2 h 48 min, no errors):

```
sudo python3 ~/pqc/E2/experimenter_e2d.py --method library --conditions ~/conditions_e2d_topup.csv --subexp kem --repeats 8 --target-seconds 300
```

Session 20261212-150117-DUT-RISCV-E2B, Collector 1. The two cells, ML-KEM-768-encaps and ML-KEM-1024-encaps, come from this session alone.

## What is not here

Every session that did not feed a table or figure of the paper is left out of the repository. That covers the calibration and smoke sessions (short end-to-end tests of the chain), sessions aborted before they finished and then re-run in full, complete sessions that were replaced by a later one, and the meter-comparison experiment between the two Collectors. The full register of used and unused sessions, with the reason for each, is in [SESSIONS.md](SESSIONS.md).

## From sessions to tables

The chain is the same for every experiment.

1. The experimenter on the board and the Collector write the session's runs. The Collector's `AllResults.csv` holds one row per run.
2. `code/E2/e2_analyse.py` reads the Collectors' `AllResults.csv` for a list of sessions (`--sessions`) and writes a summary, `e2_summary.csv`, with one row per cell.
3. `code/E2/e2_tables.py` and `e2_figs.py` read the summary and write the LaTeX tables and the figures. `e2d_compare.py` and `cm5_vs_pi5.py` read a summary for the comparisons.

Several summaries are combined row by row so that one table can hold results from different sessions. Each row stays one session's own result, and nothing is recomputed: every row of the combined files is identical to a row in the per-session summaries. The summaries behind the paper's tables are `report-e2-5board` (Exp 1), `report-e2b-topup-merged` (Exp 1 against Exp 2, with the RISC-V top-up cells), `report-e2c-all` (Exp 4) and `report-e2d-all` (Exp 3, with the RISC-V top-up cells). The exact commands are in [REPRODUCE.md](REPRODUCE.md).

| Combined summary | Feeds |
|---|---|
| `report-e2b-topup-merged` | the Exp 2 main table (`tab:e2b_main`), Fig. `fig:e2b_energy`, and the Pi-CM5 against Pi 5 comparison for Exp 2 |
| `report-e2c-all` | the clock-sweep ratio table (`tab:e2c_ratio`) and Figs. `fig:e2c_delta` and `fig:e2c_gross` |
| `report-e2d-all` | the Exp 3 table (`tab:e2d_main`), through `e2d_compare.py`, and Fig. `fig:e2d_exchange` |

The Exp 1 table and Fig. `fig:e2_energy` come from `report-e2b-vs-e2` directly, with the Pi-CM5 against Pi 5 comparison for Exp 1.
