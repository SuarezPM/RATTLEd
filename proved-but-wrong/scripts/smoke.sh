#!/bin/bash
# The lint on the calibration set, and one probe certificate with its control: about a minute.
set -euo pipefail
cd "$(dirname "$0")/.."
export PYTHONPATH=src:scripts:../rattle-lab/src LAB_DATA=${LAB_DATA:-$(mktemp -d)} ANTT_CACHE_DIR=${ANTT_CACHE_DIR:-$(mktemp -d)}
[ -d ../../rattle/rattle/build/call-table ] || ../../rattle/rattle/bootstrap/mounts/generate.sh  # the table of system calls, from the x86 model
python3 scripts/smoke.py
