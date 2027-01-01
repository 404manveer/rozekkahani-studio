"""Read-only private New Year recovery report. No AI, audio, or publisher."""
import json
import os
import time

from . import studio_episodes as episodes, studio_rules as R
from .poetry_preview import KEY
from .studio_store import connect, scrub
from .studio import telegram

STORY = "mot-261231-a93012"

def report(store):
    poem=json.loads(store.get(KEY) or "{}")
    s=store.load(STORY)
    out=["# New Year private review — not published"]
    if poem:
        p=poem.get("poem",{})
        print("Poetry state:", poem.get("status") if poem.get("status") in {"approved","rejected","draft","raw"} else "unknown")
        out+=["\n## Poetry: "+str(p.get("title","")),"Status: "+str(poem.get("status","")),"Editor: "+str(poem.get("review_reason",""))]
        out += [f"\n{n}. {x.get('text','')}" for n,x in enumerate(p.get("stanzas",[]),1)]
    else:
        print("Poetry state: unavailable")
    if s and s.get("drafts"):
        text=s["drafts"][-1]["story"]
        rate=store.get("words_per_second")
        rate=float(rate) if rate else None
        words=len(R.words(text))
        clips=len(episodes.spoken_lines(text))
        seconds=episodes.morning_seconds(text,rate)
        fits=episodes.morning_fits(text,rate)
        print(f"Motivation: words={words}, clips={clips}, estimated_seconds={seconds:.1f}, fits={fits}")
        out+=["\n## Motivation: "+str(s.get("title","")),f"{words} words, {clips} clips, estimated {seconds:.1f} seconds; default cap 90 seconds / 16 clips.", "Reason: "+str(s.get("reason",""))]
        out+=["\nPlanning checks:",*["- "+str(x) for x in s.get("checks",[])], "\n### Approved narration",text]
    else:
        print("Motivation: unavailable")
    return scrub("\n".join(out)).encode("utf-8")

def main():
    if not all(os.getenv(k) for k in ("STUDIO_D1_ID","STUDIO_D1_TOKEN","BOT_TOKEN","OWNER_CHAT_ID")):
        raise SystemExit("Private recovery configuration unavailable")
    data=report(connect())
    for n in range(3):
        if telegram("sendDocument",{"caption":"Both New Year drafts and exact blockers. Private, no AI calls or publication."},("new-year-private-review.md",data)):
            print("Telegram accepted private recovery report")
            return
        time.sleep(3*(n+1))
    raise SystemExit("Telegram report delivery failed after bounded retry")

if __name__=="__main__":
    try:
        main()
    except SystemExit:
        raise
    except Exception:
        raise SystemExit("Private recovery report unavailable") from None
