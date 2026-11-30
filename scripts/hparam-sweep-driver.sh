#!/usr/bin/env bash
# CMA-ES one-factor-at-a-time sweep (experiments/h7-cmaes-hparam-sweep-selectv1-v1.json).
# Waits for the DVR-cap sweep to finish so the two campaigns do not compete for CPU.
set -uo pipefail
ROOT=/home/user01/MECSim-UAV-DRL-h7-stage2-v1
cd "$ROOT"
CFG=experiments/h7-cmaes-hparam-sweep-selectv1-v1.json
OUT=target/mec/h7-cmaes-hparam-sweep-selectv1-v1
MAX_PARALLEL=4
WORKERS=8
test ! -e "$OUT/runs" || exit 91
while [ ! -e target/mec/h7-dvr-cap-sweep-selectv1-v1/exit-code.txt ]; do sleep 120; done
mkdir -p "$OUT/runs" "$OUT/logs"
cp "$CFG" "$OUT/protocol.json"
sha256sum "$OUT/protocol.json" drl/mec_evo.py drl/mec_rl.py experiments/selection-v1.json > "$OUT/source.sha256"
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
exec >>"$OUT/campaign.log" 2>&1
echo "STARTED $(date -Is)"
mapfile -t settings < <(python3 -c 'import json,sys;[print(*s) for s in json.load(open(sys.argv[1]))["settings"]]' "$CFG")
fail=0
run_one() {
  local sg=$1 pop=$2 ep=$3 seed=$4 name rc
  name="sigma${sg}-pop${pop}-ep${ep}-s${seed}"
  echo "START $name"
  .venv-drl/bin/python -u -m drl.mec_evo train --out "$OUT/runs/$name" --algo cmaes \
    --policy linear-reduced --objective energy-constrained --dvr-cap 0.05 --seed "$seed" \
    --sigma0 "$sg" --popsize "$pop" --episodes "$ep" --budget 57600 --val-every 3840 \
    --workers "$WORKERS" >"$OUT/logs/$name.log" 2>&1
  rc=$?; echo "FINISH $name exit=$rc"; return $rc
}
for seed in 5 6 7 8 9; do
  for s in "${settings[@]}"; do
    read -r sg pop ep <<<"$s"
    while (( $(jobs -rp | wc -l) >= MAX_PARALLEL )); do wait -n || fail=1; done
    run_one "$sg" "$pop" "$ep" "$seed" &
  done
done
while (( $(jobs -rp | wc -l) > 0 )); do wait -n || fail=1; done
echo "$fail" > "$OUT/exit-code.txt"
echo "TRAINING_DONE fail=$fail $(date -Is)"
