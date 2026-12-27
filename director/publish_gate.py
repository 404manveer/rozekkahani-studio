#!/usr/bin/env python3
"""Decides whether the morning video may post itself at 7:00 AM.   usage: python3 -m director.publish_gate OUTDIR
STOP (waits for the owner's tap): things a viewer would notice as broken - in OUTDIR/stop.txt (plan rules, no closing card, slideshow), a picture that is still WRONG after redrawing, a real FAIL of the finished video.
NOTE (posts, but is told to the owner): things nobody could check because the free Gemini was busy, and small motion details (a parrot without a wagging tail).
Prints and writes OUTDIR/gate.json = {"hold": bool, "stop": [...], "note": [...]}."""
import json, os, sys
SMALL = {"tail rig", "blink rig", "character moves by itself", "frame rate ~30"}
def decide(out):
    p = lambda n: os.path.join(out, n); stop, note = [], []
    load = lambda n: json.load(open(p(n), encoding="utf-8")) if os.path.exists(p(n)) and os.path.getsize(p(n)) else None
    if os.path.exists(p("stop.txt")): stop += [l.strip() for l in open(p("stop.txt"), encoding="utf-8") if l.strip()]
    if os.path.exists(p("note.txt")): note += [l.strip() for l in open(p("note.txt"), encoding="utf-8") if l.strip()]
    pics = (load("image_check.json") or {}).get("results")
    if pics is None: note.append("pictures were not checked")
    else:
        bad = [str(r["shot"]) for r in pics if r["status"] == "FAIL"]; un = [str(r["shot"]) for r in pics if r["status"] == "UNVERIFIED"]
        if bad: stop.append("wrong picture in shot " + ", ".join(bad))
        if un: note.append(f"{len(un)} of {len(pics)} pictures not checked (Gemini busy)")
    qa = load("qa/qa_report.json")
    if qa is None: stop.append("the finished video was not checked")
    else:
        for r in qa["results"]:
            if r["status"] == "FAIL":
                t = r["check"] + (f" (shot {r['shot']})" if r.get("shot") else ""); (note if r["check"] in SMALL else stop).append(t)
    return dict(hold=bool(stop), stop=stop, note=note)
if __name__ == "__main__":
    g = decide(sys.argv[1]); json.dump(g, open(os.path.join(sys.argv[1], "gate.json"), "w"), ensure_ascii=False); print(json.dumps(g, ensure_ascii=False))
