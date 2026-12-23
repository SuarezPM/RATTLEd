#!/bin/bash
# TR-T011 cost grid (reduced, see STATUS-TR D-TR-06): N ∈ {1, 105} × (JOBS, JOB_MEMORY) ∈ {(4,4), (4,8), (8,4)}.
# (8,8) is left out: up to 64 GiB on a 46 GiB host. Each run is capped at 38 GiB by its own cgroup (--mem-gib).
root=$(cd "$(dirname "$0")/../../.." && pwd)
cd "$root/workspaces/rattle-lab"
for n in 1 105; do for jm in "4 4" "4 8" "8 4"; do set -- $jm
  uv run lab run --project TR --task TR-T011 --kind tr.stage0.cost --lane heavy --mem-gib 38 --timeout 21600 \
    --metric n=$n --metric jobs=$1 --metric job_memory=$2 -- \
    bash -c "cd $root/workspaces/twinrattle && uv run twinrattle cost-point --n $n --jobs $1 --job-memory $2"
done; done
