#!/usr/bin/env bash
# rung_b.py on the library of the program in lab/scratch/tr-tv/p2. usage: rung_b_library.sh OUT [options of rung_b.py]
set -euo pipefail
cd "$(dirname "$0")/.."
t=../lab/scratch/tr-tv
PYTHONPATH=tv exec uv run python tv/rung_b.py $t/p2/work $t/p2/c.mir $t/listing-names $t/lib/graph.json $t/lib/phi "$@"
