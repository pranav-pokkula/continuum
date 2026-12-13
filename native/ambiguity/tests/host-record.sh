#!/bin/sh
set -eu
src=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
dir=$(mktemp -d "${TMPDIR:-/tmp}/continuum-counter-test.XXXXXXXX")
cleanup() {
    rm -f "$dir/test" "$dir/counter" "$dir/counter.next"
    rmdir "$dir"
}
trap cleanup EXIT
cd "$dir"
"${CC:-cc}" -std=c11 -D_POSIX_C_SOURCE=200809L -Wall -Wextra -Werror \
    -I"$src" "$src/tests/record_test.c" "$src/record.c" -o test
./test
