# Historical Azfar and RescueNet evidence snapshot

This file preserves the claims that `THESIS_REQUIREMENTS.md` previously linked through the sibling checkout `../MECSim-paper`. It is historical evidence, not the active v2 protocol and not proof for H7. The active LOCAL/UAV model starts at [MODEL.md](../v2/MODEL.md).

## Provenance and limitation

The four source reports and four protocol files were inspected on 2026-11-26 in a sibling worktree whose Git `HEAD` was `e65b78c45436a8c0b11fa05015bf6ca4f8e33bc9`. Those files were untracked there, so that commit does **not** contain them. Their SHA-256 values identify the exact inspected bytes. Raw traces and checkpoints were not copied here. Therefore the tables below are a self-contained audit snapshot, while full rerun provenance remains incomplete.

| Source file | SHA-256 |
|---|---|
| `PAPER_REPRO_C8P8.md` | `d94b2db83311332de4cd3adb7d524e344e5fcae4f71a257109a612aab53a66c6` |
| `PAPER_REPRO_THREE_CONFIGS.md` | `a8ffe2a4807c2d66748bd4f126253ecd3580a84efc9f824db0afe5f754138fa3` |
| `PAPER_DISASTER_WORKLOAD_V1.md` | `0531fc7d6103ec07038af1aac35b39820b30ead4d7a38e6d77ab358258bcd6cc` |
| `PAPER_DISASTER_DELIVERY_V1.md` | `37e76996b84323727d442ed1798631e2ca7019da1c312b98fa5d24e4ab2c1037` |
| `paper-repro.json` | `cbcc3dafd5093003843c5209b7a6912e2ee72d60971e79c44c8c9eea638d2e79` |
| `paper-disaster-workload-v1.json` | `71102d76bb88056c228c0663ce440329a5976c4a1fe23e76caf303b06288fef9` |
| `paper-disaster-delivery-v1.json` | `d5d9d30e48974af23649f413fb960768d54695cf558df24c5030c6ad8fc8a35e` |
| `paper-route-encoding-v1.json` | `3a7573eb9bde32eb353311d7adf9abd9314fc1f84f7467698d376543cb6bb9df` |

## Azfar reproduction

The historical study used Azfar's device-selection action, reward `U+log(A/O)`, five layout/training seeds per configuration, one million DQN steps per seed, and 30 new task seeds per trained layout. `Oldest Data`, Round Robin, and Random were group-added comparators, not baselines claimed by Azfar.

| Configuration | Paper mean, slots | Reproduced DQN mean [95% t-CI] | Paper max | Reproduced max test |
|---|---:|---:|---:|---:|
| c6p6 | 17.3 | 12.23 [8.92, 15.54] | 18 | 17 |
| c8p8 | 18.3 | 20.13 [7.91, 32.36] | 28 | 31 |
| c8p10 | 18.7 | 23.60 [12.68, 34.52] | 30 | 31 |

The mean absolute discrepancy across these three cells was 3.93 slots, and the paper mean lay inside the reported CI for two of three configurations. The verifier replayed 2,250 episodes across 15 runs. This was partial reproduction of three Table 5 cells and one Table 6 reward column, not a full-paper reproduction. Ambiguities remained around unpublished layout seeds, data-age boundary, logging timing, `log(0)`, and the paper's maximum-selection convention.

## RescueNet workload benchmark

The workload study held the c8p8 DQN policy fixed and paired synthetic 2--4 MB payloads with replacement samples from 449 RescueNet validation-image sizes. RescueNet sizes had median 5.00 MB, mean 5.32 MB, and range 4.62--10.66 MB. Deadline was a scenario parameter, not an observed SLA.

| Metric | Synthetic | RescueNet |
|---|---:|---:|
| Episodes | 150 | 150 |
| Mean lifetime, slots | 20.13 | 18.80 |
| Offered tasks | 36,240 | 33,840 |
| System energy, MJ | 244.17 | 230.63 |
| kJ / offered task | 6.737 | 6.815 |
| Service-milestone DVR at 300 s | 54.58% | 59.57% |
| On-time service tasks at 300 s | 16,921 | 13,951 |

The verifier inspected 5,840 slots and 70,080 task records. Workload substitution increased paired mean DVR by 4.99 percentage points, but the reported five-layout 95% CI included zero; it did not establish a statistically conclusive policy improvement or degradation.

## End-to-end delivery extension

The follow-on study added FIFO UAV inference and result transmission to a common control station. Its scenario assumed 0.524349 s per image at 20 W, a 50 kB result, 1 Mbit/s backhaul, and 0.1 W transmit power. These were scenario assumptions/reference measurements rather than Azfar parameters.

| Deadline | Episode-mean end-to-end DVR | On-time results | kJ / on-time result |
|---|---:|---:|---:|
| 120 s | 84.77% | 4,891 | 47.16 |
| 300 s | 76.01% | 8,485 | 27.18 |
| 600 s | 73.67% | 9,510 | 24.25 |

Across 150 episodes, 33,840 tasks were offered and 9,510 results reached the station. The verifier checked 2,820 slots and all 33,840 tasks. Total system energy was 230.664 MJ (147.149 MJ UAV); the added inference/result-transfer energy was about 0.015% under this configuration, so hardware/backhaul sensitivity was still required.

## LOCAL/UAV route encoding and unavailable artifacts

The sibling prototype also encoded one LOCAL/UAV bit per device per slot and evaluated energy in that decision path. Its recorded first-slot check selected the same mask for two policies and consumed 92,739.86 J; it did not establish an episode-level benefit or satisfy a benchmark-level DVR constraint. The source `paper/route_policy.py`, its raw outputs, checkpoints, and the 18-slide `Bao_cao_UAV_Moc_2_2.pptx` are not tracked here. They must not be cited as reproducible current-v2 artifacts.

## Interpretation for current work

These results support historical model alignment and workload motivation only. Current claims about energy-aware LOCAL/UAV offloading, scheduling, H7 feasibility, or published comparators must use the tracked v2 protocols, verifier, and fresh holdout defined in this repository.
