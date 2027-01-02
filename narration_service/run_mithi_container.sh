#!/usr/bin/env bash
# Shared isolated Mithi runtime for public diagnosis and private inference.
set -euo pipefail
if [[ $# -lt 4 || $# -gt 5 ]]; then exit 2; fi
image="$1"; model="$2"; out="$3"; stage="$4"
mounts=()
if [[ "$stage" == synthesize && $# == 5 ]]; then
  mounts+=(--mount "type=bind,source=$5,target=/input/turns.json,readonly")
  args=(--source /input/turns.json)
elif [[ "$stage" == probe && $# == 4 ]]; then
  args=()
else
  exit 2
fi
# Phonemizer copies libespeak-ng.so into tempfile and dlopens the copy.
# Keep /tmp non-executable; only its dedicated anonymous tmpfs permits mapping code.
exec docker run --rm --network none --read-only --cap-drop ALL \
  --security-opt no-new-privileges --user "$(id -u):$(id -g)" \
  --tmpfs /tmp:rw,noexec,nosuid,nodev,mode=1777,size=512m \
  --tmpfs /phonemizer-tmp:rw,exec,nosuid,nodev,mode=1777,size=256m \
  --env TMPDIR=/phonemizer-tmp --cpus 4 --pids-limit 512 \
  --mount "type=bind,source=$model,target=/model,readonly" \
  --mount "type=bind,source=$out,target=/output" \
  "${mounts[@]}" "$image" "$stage" /model \
  --dest /output --expected-uid "$(id -u)" --expected-gid "$(id -g)" "${args[@]}"
