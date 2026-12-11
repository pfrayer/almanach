#!/usr/bin/env bash
# Claude Code Stop hook: run the CI gate (`scripts/build.sh`) once Claude
# is done, if the site sources changed. Exit 2 keeps Claude working and sends
# the build errors back to it.
set -uo pipefail

cd "$(dirname "$0")/../.." || exit 0

# already continuing because of this hook: do not loop
[[ $(jq -r '.stop_hook_active // false') == "true" ]] && exit 0

# nothing to build if no site source changed (tracked or new files)
[[ -n $(git status --porcelain -- src zensical.toml overrides extensions scripts requirements.txt) ]] || exit 0

if ! log=$(scripts/build.sh 2>&1); then
    # drop colour codes and blank lines, keep the errors
    printf 'scripts/build.sh failed:\n%s\n' \
        "$(sed -E 's/\x1b\[[0-9;]*m//g' <<<"${log}" | grep -v '^\s*$')" >&2
    exit 2
fi
exit 0
