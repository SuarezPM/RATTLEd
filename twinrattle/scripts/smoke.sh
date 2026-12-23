#!/bin/bash
# Three programs through R, C and I, two known faults and one Rung A proof: about 25 minutes and 16 GB, or 2 minutes with --no-r.
set -euo pipefail
cd "$(dirname "$0")/.."
export PYTHONPATH=src:../rattle-lab/src LAB_DATA=${LAB_DATA:-$(mktemp -d)} ANTT_CACHE_DIR=${ANTT_CACHE_DIR:-$(mktemp -d)}
[ -d ../../rattle/rattle/build/mounts ] || ../../rattle/rattle/bootstrap/mounts/generate.sh  # links that the reference and the proofs load
python3 scripts/smoke.py ${SMOKE_ARGS:-} "$@"
