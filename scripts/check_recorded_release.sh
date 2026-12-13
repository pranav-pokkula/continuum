#!/bin/sh
# Verify the recorded paths used by CI and the owner handoff.
set -eu
cd "$(dirname "$0")/.."
scratch=$(mktemp -d)
trap 'rm -r "$scratch"' EXIT
for adapter in industrial counter sqlite-catalog industrial-pair git-pick; do
    python3 bin/continuum init --adapter "$adapter-v1" "$scratch/$adapter.json"
    python3 bin/continuum validate "$scratch/$adapter.json"
    python3 bin/continuum gate "$scratch/$adapter.json" --output "$scratch/$adapter"
done
counter=challenges/counter.json
bundle=evidence/challenges/qnx-counter
expect() {
    expected=$1
    shift
    result=0
    "$@" || result=$?
    test "$result" -eq "$expected" || { printf 'Expected exit %s, received %s\n' "$expected" "$result"; exit 1; }
    printf 'Verified exit %s\n' "$result"
}
expect 1 python3 -m engine.passport "$counter" --bundle "$bundle" --require-native
expect 2 python3 -m engine.passport scenarios/examples/industrial.json --require-native
expect 0 python3 -m engine.challenges.check "$counter" "$bundle" evidence/certificates/counter-diagnosis.json
expect 3 python3 -m engine.challenges.check "$counter" "$bundle" evidence/certificates/rejected/omitted-observation-branch.json
