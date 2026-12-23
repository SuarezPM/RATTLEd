#!/bin/bash
# TR-F-0001, items 1 to 3, in a bare Ubuntu 24.04. The programs are written from the issue's text.
. /etc/os-release; echo "$PRETTY_NAME"; cd /work
LIBS=(core os access heap global alloc std); a=(); prev=
for c in "${LIBS[@]}"; do a+=("$c=/library/$c/$c.rti$prev"); prev+=",$c"; done
for O in -O0 -O3; do for q in rust.rs plain.rt box.rs kfb2.rt; do p=${q%.*}
  echo "== $q $O"
  /rattle build --crate-name $p --unproved $O --output /work/$p --library-crates "$(IFS=,; echo "${LIBS[*]}")" "${a[@]}" "$p=/work/$q$prev" 2>&1 | grep -A2 '^error'
  ./$p; echo "exit $?"
done; done
