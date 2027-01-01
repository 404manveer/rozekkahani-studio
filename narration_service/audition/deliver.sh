#!/usr/bin/env bash
# Send only inspected private WAVs for the requested model, not the source or reference.
set -euo pipefail
umask 077
P="$1"
MODEL="$2"
case "$MODEL" in pocket-hindi|indicf5|indic-parler|voxcpm2) ;; *) exit 2;; esac
mkdir -p "$P"
test -n "$BOT_TOKEN" && test -n "$CHAT_ID"
send() {
  local method="$1"; shift
  curl -sS --fail --retry 2 --retry-all-errors --max-time 40 -X POST "https://api.telegram.org/bot${BOT_TOKEN}/$method" -F "chat_id=$CHAT_ID" "$@" > "$P/telegram.json"
  jq -e '.ok == true' "$P/telegram.json" >/dev/null
}
count=0
report="$P/$MODEL/report.json"
if [ -s "$report" ]; then
  while IFS= read -r genre; do
    case "$genre" in motivation|lesson|emotional|horror|suspense|mystery) ;; *) continue;; esac
    file="$P/$MODEL/$genre.wav"
    [ -s "$file" ] || continue
    if [ ! -f "$file.sent" ]; then
      send sendDocument -F "document=@$file" --form-string "caption=Private voice audition — $MODEL / $genre. Listen for pronunciation, pace, emotion and noise. Not published."
      touch "$file.sent"
    fi
    count=$((count+1))
  done < <(jq -r '.checks[] | select(.status=="OWNER_LISTENING_REQUIRED") | .style' "$report")
  if [ ! -f "$P/$MODEL/report.sent" ]; then
    send sendDocument -F "document=@$report" --form-string "caption=Private $MODEL audio report; owner listening required."
    touch "$P/$MODEL/report.sent"
  fi
fi
if [ "$count" -eq 0 ]; then
  send sendMessage --form-string "text=Private voice audition — $MODEL held (synthesis=${MODEL_STATUS:-unknown}). No validated audio yet. Continuing with next model; nothing posted."
fi
echo "$MODEL: $count private samples accepted by Telegram"
