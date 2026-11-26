#!/usr/bin/env bash
# Safe single-run launcher for H6/H7. It never deletes, resumes, or overwrites a run.
set -Eeuo pipefail
ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

mode="${1:-}"
[[ "$mode" == h6 || "$mode" == h7 ]] || {
  echo "Usage: bash scripts/run-evo.sh h6|h7 --output DIR [--algo cmaes|ga|de] [--policy linear|mlp8] [--seed N] [--workers N] [--smoke] [--offline] [--dry-run]" >&2
  exit 2
}
shift

output= algo=cmaes policy=linear seed=0 workers=6 smoke=0 offline=0 dry_run=0
while (($#)); do
  case "$1" in
    --output) [[ $# -ge 2 ]] || exit 2; output=$2; shift 2 ;;
    --algo) [[ $# -ge 2 ]] || exit 2; algo=$2; shift 2 ;;
    --policy) [[ $# -ge 2 ]] || exit 2; policy=$2; shift 2 ;;
    --seed) [[ $# -ge 2 ]] || exit 2; seed=$2; shift 2 ;;
    --workers) [[ $# -ge 2 ]] || exit 2; workers=$2; shift 2 ;;
    --smoke) smoke=1; shift ;;
    --offline) offline=1; shift ;;
    --dry-run) dry_run=1; shift ;;
    *) echo "Unknown argument: $1" >&2; exit 2 ;;
  esac
done

[[ -n "$output" ]] || { echo "--output is required" >&2; exit 2; }
[[ "$algo" =~ ^(cmaes|ga|de)$ && "$policy" =~ ^(linear|mlp8)$ ]] || { echo "Invalid algorithm or policy" >&2; exit 2; }
[[ "$seed" =~ ^(0|[1-9][0-9]*)$ && "$workers" =~ ^[1-9][0-9]*$ ]] || { echo "Seed/workers must be integers" >&2; exit 2; }

if [[ -n "${PYTHON:-}" ]]; then
  py=$PYTHON
elif [[ -x .venv-drl/bin/python ]]; then
  py=.venv-drl/bin/python
elif [[ -x .venv-drl/Scripts/python.exe ]]; then
  py=.venv-drl/Scripts/python.exe
else
  echo "Missing .venv-drl Python; set PYTHON explicitly" >&2
  exit 1
fi

objective=(--objective dvr)
[[ "$mode" == h7 ]] && objective=(--objective energy-constrained --dvr-cap 0.05)
size=(--budget 57600 --episodes 16 --popsize 24 --val-every 3840)
(( smoke )) && size=(--budget 6 --episodes 1 --popsize 6 --val-every 6)
command=("$py" -u -m drl.mec_evo train --out "$output" --algo "$algo" --policy "$policy"
  --seed "$seed" --workers "$workers" "${objective[@]}" "${size[@]}")

if (( dry_run )); then
  printf 'Working directory: %q\nCommand: ' "$ROOT"
  printf '%q ' "${command[@]}"
  printf '\n'
  exit 0
fi

[[ ! -e "$output" && ! -e "${output}.log" ]] || {
  echo "Output or log already exists; choose a new --output. Nothing was deleted." >&2
  exit 1
}

"$py" -c 'import numpy' >/dev/null || { echo "Python environment is missing numpy" >&2; exit 1; }
if [[ "$algo" == cmaes ]]; then
  "$py" -c 'import cma' >/dev/null || {
    echo "CMA-ES requires cma from drl/requirements.txt in the selected Python environment" >&2
    exit 1
  }
fi

build=(bash scripts/build-mec.sh)
(( offline )) && build+=(--offline)
"${build[@]}"
mkdir -p -- "$(dirname -- "$output")"

exit_code=1
record_exit() {
  exit_code=$?
  if [[ -d "$output" ]]; then printf '%s\n' "$exit_code" > "$output/launcher-exit-code.txt"; fi
}
trap record_exit EXIT
"${command[@]}" 2>&1 | tee "${output}.log"
exit_code=0
