# Experimenter options

Reference for `code/experimenter_e2d.py` (version v20261210.1800). This one program runs all four experiments of the paper. The exact command used for each session is in [EXPERIMENTS.md](EXPERIMENTS.md). This file explains what every option does.

Run it on the board under test, as root, with the Collector already running on the Collector that has this board's meter:

```
sudo python3 experimenter_e2d.py --method shell|library [options]
```

`--method` is required. There is no default. The program refuses to start unless it is run as root, and it does that check before it touches anything.

## What each experiment uses

| Paper | What it measures | Method | Typical options |
|---|---|---|---|
| Exp 1, per-process | Key generation, one `openssl genpkey` process per key | `shell` | `--conditions` default |
| Exp 2, in-process | Key generation in a loop inside one process | `library` | `--target-seconds 300` |
| Exp 3, key establishment | Encapsulation, decapsulation and key derivation | `library` | `--conditions conditions_e2d.csv` |
| Exp 4, clock sweep | Key generation at pinned CPU clocks | `library` | `--freqs ...` |

## How a run works

Every entry in the schedule is a **pair**. First a LIVE run does N operations. Then a NULL run of the same duration in which the board only waits. The Collector measures the energy of both and the analysis subtracts the NULL from the LIVE.

Each run goes through the same steps: clock sync, GETREADY to the Collector, a short ready-wait, a thermal gate (the board is held until it reaches the reference temperature), START, the loop, STOP, and after a short delay SUMMARY. Nothing is printed, written or sampled between START and STOP.

The order is: the `first` conditions repeated `--repeats` times, then `--repeats` blocks that each hold every `shuffled` condition once in random order, then the `last` conditions repeated `--repeats` times. The shuffle seed is recorded in `session.json`.

## Required

| Option | Meaning |
|---|---|
| `--method shell` | Starts `openssl genpkey <args> -out /dev/null` for every key. The time per key includes starting the program. Needs a `calibration_<hostname>.csv` made once per platform with `calibrate_e2.py`. Used for Exp 1. |
| `--method library` | Loads OpenSSL's `libcrypto` into Python (ctypes) and runs the operation in a loop in one process. For each key it makes a new context, initialises it, sets options, generates, and frees. Nothing is written out. The keys per second are measured at the start of the session. Used for Exp 2, 3 and 4. |

## What to run

| Option | Default | Meaning |
|---|---|---|
| `--conditions FILE` | `conditions.csv` (shell), `conditions_e2b.csv` (library), `conditions_e2c.csv` (with `--freqs`) | The conditions file. Columns are `label`, `openssl_args`, `unit`, `execute_order`. |
| `--freqs MHZ,MHZ,...` | none | An explicit comma list of CPU clocks in MHz. No ranges. Every condition is run at every listed clock. Each value is snapped to the nearest step the board offers if that is within 1 %, otherwise the run refuses to start. Between pairs the clock is pinned (`scaling_min` equals `scaling_max` on every cpufreq policy, read back), and the starting limits are restored at the end. The number of keys scales with the clock so that every run lasts about the target. Not available on the Mac. Cannot be combined with `--resume` or `--cpu-clock`. |
| `--only GROUPS` | all | Run only these `execute_order` groups (`first`, `shuffled`, `last`, as a comma list). |
| `--skip GROUPS` | none | Leave out these groups. Use `--only` or `--skip`, not both. Neither can be combined with `--resume`. |
| `--unshuffled` | off | Keep the file order inside every group, with no shuffling. |

### The conditions file for Exp 3

A library condition understands `-algorithm NAME` and `-pkeyopt name:value`. For Exp 3 it also understands `-op keygen|encaps|decaps|derive`. The default is `keygen`, so every key-generation conditions file works unchanged. Each operation is checked once at the start (the two sides must agree on the secret) and the result is written to `session.log` as `op check ...`. The setup (the key pair, the buffers, the ciphertext, the peer key) happens before any timer, so the timed loop is the operation alone.

## How long

| Option | Default | Meaning |
|---|---|---|
| `--target-seconds S` | 600 (smoke: 10) | Target length of one LIVE run. The number of operations per run is chosen to fill this. |
| `--repeats R` | 3 (smoke: 1) | How many passes over the conditions. Three is the minimum used. |
| `--calibrate-seconds S` | 10 (smoke: 2) | Library only. Seconds spent per condition at the start measuring the in-process rate. |
| `--max-duration-factor X` | 3.0 | A LIVE run is stopped, and flagged `max_duration`, after X times its expected length. |
| `--ready-wait S` | 3.0 | Seconds between GETREADY and the thermal gate, so the meter can open. |
| `--summary-delay S` | 2.0 | Minimum seconds between STOP and SUMMARY. |

## Planning and resuming

| Option | Meaning |
|---|---|
| `--plan` | Print the schedule and the time estimates, then exit. Touches nothing. |
| `--smoke` | Bare minimum counts (one pass, 10 second runs) to prove the whole flow. The session name ends `-SMOKE`. |
| `--resume SCHEDULE.CSV` | Start a **new** session at the first undone pair of an earlier `schedule.csv`. It takes the key counts from the schedule. It reads the conditions file, the sub-experiment letter and the target length from its own command line, so repeat them. A session that aborts prints the full resume command, ready to paste. |

## Where results go and who receives them

| Option | Default | Meaning |
|---|---|---|
| `--collector IP` | 192.168.55.200 | Address of the Collector that has this board's meter. |
| `--port N` | 65432 | Collector UDP port. |
| `--experiment N` | 2 | Experiment number sent to the Collector. |
| `--subexp LETTER` | by method | Sub-experiment letter sent to the Collector, and used in the file names. By default `shell` sends none, `shell` with `--freqs` sends `d`, `library` sends `b` and `library` with `--freqs` sends `c`. |
| `--out DIR` | `<invoking user's home>/E2` | Data folder on the board. |

The energy results are written by the Collector (`AllResults.csv`). The board writes only the files below, in `<out>/<session_id>/`:

| File | Content |
|---|---|
| `session.log` | Everything the program did. Routine lines go here only. The screen shows results, warnings and errors. |
| `session.json` | The full record of the session: versions, git commit, the exact command line, seed, conditions file, OpenSSL version, environment, and all arguments. |
| `schedule.csv` | The schedule with a done flag for each pair, used by `--resume`. |
| `results.csv` | One row per run from the board's side. |
| `run_<slot>-<LIVE or NULL>.json` | The per-key or per-batch times, the gate, the clock sync and the throttle state. |

`<out>/STATUS` always holds the current state of the session.

## Board settings

| Option | Default | Meaning |
|---|---|---|
| `--cpu-clock` | `default` | Library only. `default`, `turbo`, `noturbo`, or a number in MHz. On the N97 PC the default is a fixed 2600 MHz. Not with `--freqs`. |
| `--ntp-server IP` | 192.168.55.100 | The clock-sync server (JUMP). |
| `--libcrypto PATH` | first of the usual places under `/usr/local/ssl` | Library only. The `libcrypto` of the benchmark build. It must be OpenSSL 3.5.8. |
| `--openssl PATH` | `/usr/local/ssl/bin/openssl` | Shell only. The `openssl` program. It must be 3.5.8. |
| `--internet-always` | off | For a board with no separate internet cable (the Mac on Wi-Fi). Skips the check that the internet is unreachable. The Collector must still answer. |

## Operator checks

At the start the program asks, once, whether the testbed cable is connected and the internet cable is disconnected, whether the TC66 meter is in this board's power path, and whether the external fan is in place. These flags answer for an unattended run:

| Option | Meaning |
|---|---|
| `--meter-confirmed` | Skip the meter question. |
| `--fan-confirmed` | Skip the external-fan question. |

## Safety limits

The session stops by itself after three failed pairs in a row, three runs in a row where the thermal gate was not met, or three throttled runs in a row. It prints the reason and the command to resume.

## Debugging only

These are for testing the program, not for results. Any run made with them is flagged.

| Option | Meaning |
|---|---|
| `--no-sync` | Skip the clock sync. Every run is flagged `sync_skipped`. |
| `--no-gate` | Skip the thermal gate. Runs are flagged `gate_skipped`. |
| `--no-prompts` | No operator pauses and no network checks. |
| `--any-lib-version` | Accept a `libcrypto` that is not 3.5.8. |
| `--verbose` | Show the per-second thermal gate lines on screen. |
| `--version` | Print the versions of the experimenter and its libraries, then exit. |

## Run flags

Every run carries flags in `results.csv` and in the Collector's `AllResults.csv`. The ones set by the experimenter:

| Flag | Meaning |
|---|---|
| `throttled` | The board throttled during the run. |
| `gate_not_met` | The thermal gate was not reached in time. |
| `gate_plateau` | The burn stopped rising below the target, so the run started at the plateau temperature. |
| `t_ref_unconverged` | The reference temperature did not converge. |
| `clocksync_failed` | The clock sync did not succeed. |
| `cpufreq_changed` | The CPU frequency settings changed during the run. |
| `freq_off` | The measured clock was more than 3 % from the target. |
| `length_off` | A LIVE run was more than 25 % longer or shorter than expected. |
| `clock_step` | The wall clock stepped during the run. |
| `max_duration` | The run was stopped at the maximum duration. |
| `internet_left_connected` | The operator overrode the internet check. |
| `interrupted` | The run was interrupted. |
