#!/usr/bin/env bash
# sync.sh pull | push "message" : the character library lives on its own branch "character-library", main is never touched by a job
set -e
cd "$(dirname "$0")/.."
if [ "$1" = pull ]; then
  if git fetch -q --depth 1 origin character-library 2>/dev/null; then git archive FETCH_HEAD library | tar x; echo "library loaded"; else echo "no saved library yet"; fi; exit 0
fi
python -m assetlib.cli validate
export GIT_AUTHOR_NAME=library-bot GIT_AUTHOR_EMAIL=library-bot@users.noreply.github.com GIT_COMMITTER_NAME=library-bot GIT_COMMITTER_EMAIL=library-bot@users.noreply.github.com
for n in 1 2 3; do
  git fetch -q --depth 1 origin character-library 2>/dev/null && P="-p $(git rev-parse FETCH_HEAD)" || P=""
  IDX=$(mktemp -u); GIT_INDEX_FILE=$IDX git add -f library; TR=$(GIT_INDEX_FILE=$IDX git write-tree); rm -f "$IDX"
  C=$(git commit-tree "$TR" $P -m "$2"); git push -q origin "$C:refs/heads/character-library" && { echo "library saved"; exit 0; }; sleep 3
done
exit 1
