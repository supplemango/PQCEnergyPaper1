# PQCEnergyPaper1

Code, analysis and results for the paper *The Energy Cost of Post-Quantum Cryptography: A Cross-Architecture Experimental Evaluation* (J. Cameron Patterson and William J. Buchanan and Naghmeh Moradpoor, Edinburgh Napier University).

The paper measures the energy of classical, post-quantum and hybrid key generation and key establishment on five platforms spanning ARM, x86 and RISC-V. It builds on [Patterson, Buchanan and Turino (2025)](https://www.mdpi.com/2624-800X/5/3/42) and its source repository, [billbuchanan/energy_pqc](https://github.com/billbuchanan/energy_pqc).

**Status: in preparation.** This repository is being populated alongside the draft paper. The code, summary results and raw-data archive will be added here.

## Experiments

| No. | Name | What it measures |
|---|---|---|
| 1 | Per-process | Key generation with `openssl genpkey` started once per key |
| 2 | In-process | Key generation through the OpenSSL library in a single process |
| 3 | Key establishment | Encapsulation, decapsulation and shared-secret derivation |
| 4 | Clock sweep | Key generation at fixed processor clocks |

## Platforms

Raspberry Pi 5, Raspberry Pi Compute Module 5, Orange Pi RV2 (RISC-V), GMKtec G5 NucBox (Intel N97) and Apple Mac mini (M4). Every board runs OpenSSL 3.5.8. Energy is measured with a Ruideng TC66C USB meter on each board's supply and logged by a separate Collector.

## Method in brief

Each measured run (LIVE) is followed by a run (NULL) that has the same loop and the same duration but replaces the cryptographic operations with timed waits. The delta energy per operation is (E_LIVE - E_NULL) / N. Results are reported in joules per 1M operations, which equals microjoules per operation.

## Contents

To be added:

- `code/` experimenter, collector and analysis scripts
- `results/` summary tables and figures used in the paper
- Release assets: the raw-data archive (see below)

## Raw data

The raw data from the campaign is a single archive, to be attached to a release of this repository.

| File | SHA-256 |
|---|---|
| `data-13Dec.tgz` | `91292feb6a1211564e696e1b40ef5e72d13d89f8dd4323693c891d8ca06816d1` |
| `analysis-13Dec.tgz` | `ed29cb77d49e84599758de4a0e24f95072ce7c87bf5f12452a49a5684dbf372b` |

Verify a download with `sha256sum data-13Dec.tgz` (Linux) or `shasum -a 256 data-13Dec.tgz` (macOS).

## Licence

To be confirmed.
