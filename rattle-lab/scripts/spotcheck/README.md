# Reproducer spot-checks (OR-T035)

Each script runs the commands of a filed issue in a bare `ubuntu:24.04` (sha256:541f4bc68ba6724c7bbf055e3f8e9fd1be134f690a5521a22e7904249ed82f09), whose
root is `docker export`ed to `lab/scratch/spotcheck/ubuntu-24.04`, with only the pinned compiler, the library and the crate mounted. Community code stays in
`lab run --trust untrusted`; the Ubuntu root is a second bwrap inside it:

    lab run … --kind spotcheck.reproducer --trust untrusted --scratch W --ro ROOT --ro LIBRARY --ro CHECKOUT -- \
      bwrap --unshare-user --unshare-pid --die-with-parent --ro-bind ROOT / --proc /proc --dev /dev --tmpfs /tmp --bind /work /work \
        --ro-bind /opt/rattle/rattle/build/rattle /rattle --ro-bind LIBRARY /library --ro-bind CHECKOUT /src --setenv PATH /usr/bin bash /work/run.sh
