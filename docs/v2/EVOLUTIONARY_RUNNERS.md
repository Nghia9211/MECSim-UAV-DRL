# Safe H6/H7 evolutionary launchers

## Contract

The generic launchers run exactly one explicit evolutionary training run:

- Linux/macOS/Git Bash: `scripts/run-evo.sh`
- Windows PowerShell: `scripts/run-evo.ps1`
- `scripts/h6_evo.sh` is now only a safe H6 wrapper around `run-evo.sh`.

They never delete, resume, select, or evaluate runs. Both fail if the output
directory or sibling log already exists and write `launcher-exit-code.txt`
inside a created output. A failed partial run is retained for diagnosis; retry
must use a new output path.

Linux resolves `.venv-drl/bin/python` first. The Windows fallback exists only
for Git Bash. PowerShell resolves `.venv-drl\Scripts\python.exe` first. Both
invoke the corresponding classpath builder and fail if Java artifacts are not
created. Before building, they import-check NumPy and, for CMA-ES only, `cma`;
the error points to `drl/requirements.txt` instead of leaving a partially
initialized training run.

## Commands

H7 smoke on Linux:

```bash
bash scripts/run-evo.sh h7 \
  --output target/smoke/h7-cmaes-s0-UNIQUE \
  --algo cmaes --policy linear --seed 0 --workers 2 --smoke --offline
```

H7 full single run on Windows:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/run-evo.ps1 `
  -Mode h7 -Output target/mec/h7-cmaes-linear-s0-UNIQUE `
  -Algorithm cmaes -Policy linear -Seed 0 -Workers 6 -Offline
```

Use `--dry-run` or `-DryRun` first. A five-seed campaign must allocate a unique
output per seed and must not mark `final-holdout-v1` READY during training.

## Local verification 2026-11-25/26

- Static safety contract: 3/3 tests PASS.
- PowerShell dry-run PASS; calling it on an existing output returned nonzero and
  preserved the prior `train.json` SHA-256.
- WSL Ubuntu dry-run PASS with Linux-style Python path.
- Git Bash H7 smoke PASS: 66 total training/reference/validation episodes,
  output `target/smoke/launcher-bash-h7-s2-20261125`, exit marker `0`.
- A second call to the same Bash output returned exit `1`; the existing
  `train.json` remained SHA-256
  `99E06C6C7E93B15BA9682D68FD0D61BA4092F2D4660C04AA8A873A4BDDDABB91`.

The server/Linux verification must cite its isolated checkout commit, output
path and exit marker; local Git Bash evidence alone is not labelled a server
smoke.

## aiotlab92 verification 2026-11-26

Verification used an isolated bundle clone and did not pull or modify the main
server checkout:

- clone: `/mnt/disk1/nghialt2/MECSim-UAV-DRL/target/launcher-verify-aabe550/checkout`
- final verified commit: `c0b0473958adeeb05f66266d4f6ba00be67ab8c8`
- runtime: JDK 17, Maven 3.9.16, Python 3.11.9
- GA H7 smoke output: `target/server-smoke-h7-c0b0473`
- exit marker: `0`; `train.json` contains `finished`
- `train.json` SHA-256:
  `7234c7496d3c568bc3aa64f42f5b16e241813c2f1d24e8ae8ffbed18501660ec`
- negative CMA-ES preflight: the server venv lacked `cma`; launcher returned
  exit `1`, printed the `drl/requirements.txt` instruction, and created neither
  output nor log.

The main server checkout stayed at its existing commit and retained its sole
pre-existing modification, `scripts/train-paper-server.sh`. A future CMA-ES
campaign must install the tracked requirements into the project venv with
explicit authorization; the launcher does not mutate that environment.
