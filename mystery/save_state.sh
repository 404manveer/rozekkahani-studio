#!/usr/bin/env bash
# save_state.sh state.json "message": stores ONLY that file on the branch evening-state (its own history, main is never touched)
set -e
F=$(realpath "$1"); T=$(mktemp -d); URL="https://x-access-token:${GH_TOKEN:-}@github.com/${GITHUB_REPOSITORY:-}"
python3 -c "import json,sys;json.load(open(sys.argv[1]))" "$F"
for n in 1 2 3; do
  git fetch -q --depth 1 origin evening-state 2>/dev/null && P="-p $(git rev-parse FETCH_HEAD)" || P=""
  B=$(git hash-object -w "$F"); TR=$(printf '100644 blob %s\tstate.json\n' "$B" | git mktree)
  C=$(GIT_AUTHOR_NAME=evening-bot GIT_AUTHOR_EMAIL=evening-bot@users.noreply.github.com GIT_COMMITTER_NAME=evening-bot GIT_COMMITTER_EMAIL=evening-bot@users.noreply.github.com git commit-tree "$TR" $P -m "$2")
  git push -q origin "$C:refs/heads/evening-state" && { echo "memory saved"; exit 0; }; sleep 3
done
exit 1
