# RNG protocol for evolutionary training

## Problem found

The historical H6 trainer used one NumPy generator both to initialize/update the
optimizer and to draw `(layout_seed, task_seed)` pairs. CMA-ES, GA and DE consume
different numbers of random values, so equal run seeds did **not** imply equal
training scenarios. Common random numbers were enforced only among candidates
inside one generation, not across algorithms.

Historical H6 results remain labelled `shared-v0`; they are not recomputed or
silently relabelled. New H7 and later runs use `split-v1`.

## `split-v1`

- Optimizer and scenario streams are derived from separate NumPy `SeedSequence`
  namespaces (`OPT` and `SCN`). Consuming either stream cannot advance the other.
- Before training starts, the runner materializes the complete scenario schedule
  implied by `seed`, `budget`, `popsize` and `episodes`.
- The schedule is saved as `training-schedule.json` with a canonical SHA-256.
- CMA-ES, GA and DE with the same seed/config receive the same schedule by
  generation. DE may consume a shorter prefix because it evaluates targets and
  trials; the log therefore records both the full hash and consumed-prefix hash.
- Candidates within a generation still share exactly the same episode pairs.

This fixes scenario fairness. It does not make optimizer compute budgets equal:
DE evaluates twice as many candidates per generation, which remains reported as
training episodes.

## Verification gate

`drl/test_mec_evo.py` must prove that:

1. consuming 10 versus 10,000 optimizer random values leaves the scenario stream
   unchanged;
2. CMA-ES, GA and DE receive byte-identical schedules for the same seed;
3. different seeds and different consumed prefixes produce different hashes;
4. a smoke run writes the advertised schedule hashes and completes normally.

No final evaluation partition is opened by this gate.
