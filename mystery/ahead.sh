#!/usr/bin/env bash
# ahead.sh out/state.json out/story.json|- : writes the coming parts early and sends their text to the owner's Telegram. Run from the repo root.
S=$(realpath "$1"); ST="$2"; [ "$ST" = "-" ] || ST=$(realpath "$ST"); O=$(mktemp -d)
(cd "$(dirname "$0")" && python episode.py ahead "$S" "$ST" "$O"); CODE=$?
say() { curl -s --retry 3 --retry-all-errors -X POST "https://api.telegram.org/bot${BOT_TOKEN}/sendMessage" --data-urlencode "chat_id=${CHAT_ID}" --data-urlencode "text=$1" | cut -c1-60; echo; }
for f in "$O"/part_*.txt; do [ -s "$f" ] && say "✍️ Prepared for a coming evening (read it if you like):"$'\n\n'"$(python3 -c 'import sys;print(open(sys.argv[1],encoding="utf-8").read()[:3500])' "$f")"; done
[ -s "$O/stock.txt" ] && say "$(cat "$O/stock.txt")"
exit $CODE
