#!/bin/sh
# Run only inside the newly allocated guest directory. Git uses no remote.
set -eu
export GIT_CONFIG_NOSYSTEM=1 GIT_CONFIG_GLOBAL=/dev/null GIT_EDITOR=true
export GIT_AUTHOR_NAME=Test GIT_COMMITTER_NAME=Test
export GIT_AUTHOR_EMAIL=test@example.invalid GIT_COMMITTER_EMAIL=test@example.invalid
export GIT_AUTHOR_DATE=2020-01-01T00:00:00Z GIT_COMMITTER_DATE=2020-01-01T00:00:00Z
g() { /system/bin/git -c core.hooksPath=/dev/null "$@"; }
g init -q -b main repo
cd repo
echo base > setting
g add setting
g commit -qm base
g checkout -qb update
echo upstream > setting
g commit -qam proposed
proposal=$(g rev-parse HEAD)
g checkout -q main
echo local > setting
g commit -qam deployed
prior=$(g rev-parse HEAD)
rc=0
g cherry-pick "$proposal" >&2 || rc=$?
test "$rc" = 1
test "$(g rev-parse CHERRY_PICK_HEAD)" = "$proposal"
test "$(g rev-parse HEAD)" = "$prior"
stages=$(g ls-files -u | wc -l | tr -d ' ')
test "$stages" = 3
printf '{"check":"pick.conflict","observed":"unmerged","verdict":"PASS","status":%d,"stages":%s,"head":"%s","proposal":"%s"}\n' "$rc" "$stages" "$prior" "$proposal"
g cherry-pick --abort
test "$(g rev-parse HEAD)" = "$prior"
test ! -e .git/CHERRY_PICK_HEAD
test -z "$(g status --porcelain)"
value=$(cat setting)
test "$value" = local
printf '{"check":"pick.abort","observed":"restored","verdict":"PASS","setting":"%s","head":"%s","status":"clean","pending":false}\n' "$value" "$prior"
