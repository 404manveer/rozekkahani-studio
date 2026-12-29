#!/usr/bin/env bash
# Instagram takes a cover only from a public address. Puts out/cover.jpg alone on the branch "reel-covers" (own history, always only the newest picture) and prints its address.
# Called only at the moment of posting, so no cover is public before its reel. Prints nothing if anything is wrong: then Instagram uses a frame of the film as before.
F=out/cover.jpg; [ -s "$F" ] && [ "${SEO_ENGINE,,}" != "off" ] || exit 0
export GIT_AUTHOR_NAME=cover-bot GIT_AUTHOR_EMAIL=cover-bot@users.noreply.github.com GIT_COMMITTER_NAME=cover-bot GIT_COMMITTER_EMAIL=cover-bot@users.noreply.github.com
B=$(git hash-object -w "$F") && T=$(printf '100644 blob %s\tcover.jpg\n' "$B" | git mktree) && C=$(git commit-tree "$T" -m "cover of the newest reel") || exit 0
git push -q -f origin "$C:refs/heads/reel-covers" >&2 || exit 0
U="https://raw.githubusercontent.com/${GITHUB_REPOSITORY}/${C}/cover.jpg"
for n in 1 2 3 4 5; do
  curl -sIL --max-time 20 "$U" | tr -d '\r' | grep -qi '^content-type: image/jpeg' && { echo "$U"; exit 0; }; sleep 4
done
exit 0
