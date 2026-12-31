"""Draw -> check -> redraw ONLY the failed pictures (corrected prompt), with hard limits.
   python -m director.image_loop out/plan.json out/        (run after scripts/images.py made out/scene_NN.jpg)
Limits: 2 correction rounds, at most 4 redraws in total (each redraw uses about 270 of the 10,000 free Cloudflare neurons a day).
Writes out/image_check.json and out/needs_human.json (critical checks that stayed FAIL or UNVERIFIED). Exit 0 always."""
import json, os, subprocess, sys
from . import validate_images as V
MAX_ROUNDS, MAX_REDRAWS = 2, 4
def main():
    plan = json.load(open(sys.argv[1])); outdir = sys.argv[2]; shots = {s["shot_id"]: s for s in plan["shots"]}; redraws = 0; history = []
    res = V.validate(plan, outdir)
    for rnd in range(1, MAX_ROUNDS + 1):
        fail = [r for r in res if r["status"] == "FAIL"]
        if not fail or redraws >= MAX_REDRAWS: break
        fail = fail[:MAX_REDRAWS - redraws]; ov = {str(r["shot"]): V.corrected_prompt(shots[r["shot"]], r["items"]) for r in fail}
        json.dump(ov, open("overrides.json", "w"), ensure_ascii=False)
        env = dict(os.environ, ONLY=",".join(ov), OVERRIDES="overrides.json", PAYLOAD=json.dumps(dict(id="redo", title=plan["title"], lang="hi", script=open(os.environ["STORY_FILE"], encoding="utf-8").read()), ensure_ascii=False))
        print(f"round {rnd}: redrawing shots {list(ov)}"); subprocess.run([sys.executable, "scripts/images.py"], env=env)
        redraws += len(ov); history.append(dict(round=rnd, shots=list(ov)))
        again = V.validate(dict(plan, shots=[shots[int(k)] for k in ov]), outdir); keep = {r["shot"]: r for r in again}
        res = [keep.get(r["shot"], r) for r in res]
    json.dump(dict(results=res, redraws=redraws, history=history), open(os.path.join(outdir, "image_check.json"), "w"), ensure_ascii=False, indent=1)
    need = [dict(shot=r["shot"], status=r["status"], items=[i for i in r["items"] if i["status"] != "PASS" and i["critical"]]) for r in res if r["status"] != "PASS"]
    json.dump(need, open(os.path.join(outdir, "needs_human.json"), "w"), ensure_ascii=False, indent=1)
    if os.getenv("STUDIO_STRICT_VISUALS") == "yes" and (not res or any(r["status"] != "PASS" for r in res)):
        raise SystemExit("private image quality hold: failed or unverified shot; no animation")
    print("picture check final:", {k: sum(1 for r in res if r["status"] == k) for k in ("PASS", "FAIL", "UNVERIFIED")}, "redraws:", redraws)
if __name__ == "__main__": main()
