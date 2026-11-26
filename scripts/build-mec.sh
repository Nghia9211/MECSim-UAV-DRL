#!/usr/bin/env bash
set -Eeuo pipefail
ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

offline=0
if [[ "${1:-}" == "--offline" ]]; then offline=1; shift; fi
[[ $# -eq 0 ]] || { echo "Usage: bash scripts/build-mec.sh [--offline]" >&2; exit 2; }

maven=(mvn -q compile exec:java -Dexec.mainClass=uav.mec.MecGymBridge
  -Dexec.classpathScope=compile -Dexec.args=--classpath)
if (( offline )); then maven=(mvn -o "${maven[@]:1}"); fi
"${maven[@]}"
[[ -s target/drl-classpath.txt && -s target/drl-java.txt ]] || {
  echo "Build did not create target/drl-classpath.txt and target/drl-java.txt" >&2
  exit 1
}
printf 'Built MecGymBridge classpath with %s\n' "$(<target/drl-java.txt)"
