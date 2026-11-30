#!/usr/bin/env bash
# Backward-compatible safe entry point. One explicit run only; no deletion, resume, selection or final evaluation.
set -Eeuo pipefail
exec "$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)/run-evo.sh" h6 "$@"
