#!/bin/bash
# mir.sh CRATES OUT: the compiler's MIR of a whole program (as bootstrap/recheck/mir.sh, for a stage0 list of crates)
set -euo pipefail; cd "$(dirname "$1")"; words=() folders=()
while read -r n r d; do r=$(realpath --no-symlinks "$r"); words+=("$n=$r$(for b in core $d; do [ "$b" = "$n" ] && continue; printf ,%s "$b"; done)"); folders+=("$(dirname "$r")"); done < "$1"
find "${folders[@]}" -name '*.rt' | tar c --format=ustar --dereference --hard-dereference -P -T - | "${LISTING:-$(dirname "$0")/listing-names}" mir --threads 4 --library-crates core,os,access,heap,global,alloc,std "${words[@]}" > "$2"
