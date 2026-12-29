#!/usr/bin/env bash
# sync.sh pull | push : the character library is kept in the private database (assetlib/sync.py), not in the repository
set -e
cd "$(dirname "$0")/.."
exec python3 -m assetlib.sync "$@"
