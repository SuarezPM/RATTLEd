#!/bin/bash
# The published crate, the body `0` with its test, the exact contract, and `0` under it. Fresh output base and AnTT cache.
. /etc/os-release; echo "$PRETTY_NAME"; export HOME=/work ANTT_CACHE_DIR=/work/antt-cache LC_ALL=C
L=$1; b() { "$L/bin/bazel" --output_user_root=/work/.bazel --host_jvm_args=-Xmx3g "$@"; }
F="--repository_cache=$L/bazel-repo-cache --repo_contents_cache= --disk_cache=/work/disk-cache --spawn_strategy=local --local_resources=memory=HOST_RAM*.25 --local_resources=cpu=4 --jobs=4"
for n in cycles orderbook; do for v in published zero exact exact-zero; do
  cd /work/$n/$v/wrap
  b build $F @rattle_$n//:rattle_$n > /work/$n-$v.log 2>&1; echo "$n $v: build exit $?"; grep -m3 -E 'goal|error:' /work/$n-$v.log | cut -c1-160
  if [ $v = published ] || [ $v = zero ]; then b test $F --test_output=errors @rattle_$n//:${n}_test > /work/$n-$v.test.log 2>&1; echo "$n $v: test exit $?"; grep -m4 -E 'panicked|FAIL|failed' /work/$n-$v.test.log | cut -c1-160; fi
  b shutdown
done; done
