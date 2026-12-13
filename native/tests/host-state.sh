#!/bin/sh
set -eu
src=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
dir=$(mktemp -d "${TMPDIR:-/tmp}/continuum-state.XXXXXXXX")
cleanup() {
    rm -f "$dir/state-test" "$dir/threshold.record" "$dir/threshold.snapshot" \
        "$dir/threshold.candidate" "$dir/threshold.staging"
    rmdir "$dir"
}
trap cleanup EXIT
cd "$dir"
"${CC:-cc}" -std=c11 -D_POSIX_C_SOURCE=200809L -Wall -Wextra -Werror -I"$src/include" \
    "$src/tests/state_test.c" "$src/services/state.c" -o state-test
./state-test
