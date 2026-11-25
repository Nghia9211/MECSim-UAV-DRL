#!/usr/bin/env bash
# H6 (experiments/h6-evo.json): evolutionary policy search, 20 runs, then full validation, one evaluation, verify, report.
# Usage: [PY=python] [PAR=10] [WORKERS=6] bash scripts/h6_evo.sh     (finished runs are skipped, unfinished restarted)
set -u
cd "$(dirname "$0")/.."
PY=${PY:-.venv-drl/Scripts/python.exe}; PAR=${PAR:-10}; WORKERS=${WORKERS:-6}
root=target/evo/h6; mkdir -p $root
for cfg in "cmaes linear" "ga linear" "de linear" "cmaes mlp8"; do
  set -- $cfg
  for s in 0 1 2 3 4; do
    d=$root/$1-$2-s$s
    if [ -f "$d/train.json" ] && grep -q '"finished"' "$d/train.json"; then continue; fi
    while [ "$(jobs -rp | wc -l)" -ge "$PAR" ]; do wait -n; done
    rm -rf "$d"
    $PY -m drl.mec_evo train --out "$d" --algo $1 --policy $2 --seed $s --workers $WORKERS > "$root/$1-$2-s$s.log" 2>&1 &
  done
done
wait
runs=$(ls -d $root/*-s[0-4] | sort)
$PY -m drl.mec_evo select --runs $runs --out $root/selection.json --workers $((PAR * WORKERS)) || exit 1
rm -rf target/mec/h6-evo-eval21
$PY -m drl.mec_evo evaluate --runs $runs --out target/mec/h6-evo-eval21 --variant e0-pre-circle \
  --with-baselines target/mec/h4-baselines-eval21 || exit 1
$PY scripts/verify_mec.py target/mec/h6-evo-eval21 > $root/verify.txt
$PY scripts/mec_report.py target/mec/h6-evo-eval21 --reference "SHORTEST_FINISH+EDF+NONE" > $root/report.txt
echo "[$(date '+%F %T')] H6 DONE"
