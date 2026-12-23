#!/bin/bash
# PB-F-0005: build the published crate in a fresh Ubuntu 24.04, then the issue's three commands.
set -eu
. /etc/os-release; echo "$PRETTY_NAME"
LIBS=(core os access heap global alloc std); a=(); prev=
for c in "${LIBS[@]}"; do a+=("$c=/library/$c/$c.rti$prev"); prev+=",$c"; done
/rattle build --crate-name base32 --unproved -O3 --output /work/base32 --library-crates "$(IFS=,; echo "${LIBS[*]}")" "${a[@]}" "rattle_base32=/src/src/lib.rt$prev" "base32=/src/cli/src/main.rt$prev,rattle_base32"
cd /work
for t in MZXW6YTB MZXW6YTBO T; do echo "\$ ./base32 decode $t"; ./base32 decode $t; echo "exit $?"; done
