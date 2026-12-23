#!/usr/bin/env bash
# Rung B on three functions of spike.rt, with nothing from the cache. usage: rung_b.sh PROJECT (a folder that rung_a.py has filled)
# The proofs have to pass whole. Of the controls, exactly the four `*_wrong` have to be refused.
set -uo pipefail
here=$(cd "$(dirname "$0")" && pwd)
project=$(cd "$1" && pwd)
antt=$(realpath "$here/../../../rattle/rattle")/build/cargo/release/antt
cp "$here/lib_Promote.antt" "$project/src/Promote.antt"
cp "$here/lib_Outcome.antt" "$project/src/Outcome.antt"
for name in Larger RungB RungBWrong; do
  cp "$here/rung_b_$name.antt" "$project/src/$name.antt"
  grep -q "^pub mod $name\$" "$project/src/Lib.antt" || echo "pub mod $name" >> "$project/src/Lib.antt"
done
cd "$project"
"$antt" check --no-cache src/RungB.antt > rung_b.good.log 2>&1 & good=$!
"$antt" check --no-cache src/RungBWrong.antt > rung_b.wrong.log 2>&1 & wrong=$!
wait $good; good=$?
wait $wrong; wrong=$?
grep 'declaration(s) admitted' rung_b.good.log rung_b.wrong.log | cut -c1-260
refused=$(grep -oE '^[^ ]+: [A-Za-z]+: in `[^`]+`' rung_b.wrong.log | grep -o '`.*`' | tr -d '`' | sort -u | tr '\n' ' ')
echo "proofs: exit $good; controls: exit $wrong, refused: $refused"
[ $good = 0 ] && [ $wrong = 1 ] && [ "$refused" = "doubles_wrong exchanged_false_wrong exchanged_true_wrong subtracts_wrong " ] || { echo FAILED; exit 1; }
echo OK
