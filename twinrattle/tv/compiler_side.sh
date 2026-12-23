#!/usr/bin/env bash
# The compiler's MIR of a batch, with every item's path and term. usage: compiler_side.sh DIR LISTING-NAMES — reads DIR/crates, writes DIR/{c.mir,c.names,all.ids,all.terms}
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd); d=$(cd "$1" && pwd); l=$(realpath "$2")
# The helper `declared` is the reference's own dialect, which the compiler refuses; no program of these batches uses it.
if grep -lq 'declared::' "$d"/cases/*.rt; then echo "a case uses declared" >&2; exit 1; fi
sed '/^declared /d; s/ declared$//' "$d/crates" > "$d/crates.compiler"
LISTING=$l bash "$here/mir.sh" "$d/crates.compiler" "$d/c.mir"
"$l" names < "$d/c.mir" > "$d/c.names"
# One line for each crate, empty or not: the terms are numbered by crate, in the order of the names.
awk '{l[$1] = l[$1] $3 " "; if ($1 > n) n = $1} END {for (i = 0; i <= n; i++) print l[i]}' "$d/c.names" > "$d/all.ids"
"$l" terms "$d/all.ids" < "$d/c.mir" > "$d/all.terms"
wc -c "$d"/{c.mir,c.names,all.ids,all.terms}
