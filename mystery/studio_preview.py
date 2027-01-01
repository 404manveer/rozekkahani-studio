"""Private bridge from the shared reserve to the two test renderers.
Never claims an episode, changes publishing state or calls a public publisher.
"""
import argparse
from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import re
import secrets
import time

from . import studio_flow, studio_morning, studio_opening, studio_episodes, studio_rules as R, studio_repair as repair
from .studio import LEASE, tell
from . import studio_campaign, studio_pause
from .studio_providers import Providers
from .studio_store import Changed, connect
from .story_studio import Hold, Unavailable
from check import problems as evening_problems


def lane(genre):
    if genre not in R.TYPES:
        raise Hold("unknown story type")
    return R.TYPES[genre]["slot"]


def ready_script(store, story_id, part, slot):
    if not re.fullmatch(r"[a-z0-9-]{1,100}", story_id) or part < 1 or slot not in ("morning", "evening"):
        raise Hold("invalid preview selection")
    s = store.load(story_id)
    if not s or s["status"] != "ready" or s["stage"] != "done" or lane(s["genre"]) != slot:
        raise Hold("no approved reserve story for this slot")
    if s.get("faith_open") or (s.get("faith_by") or {}).get("faithful") is not True:
        raise Hold("the episodes have not passed independent comparison")
    if any(i.get("state") == "open" and i.get("severity") in ("critical", "major") for i in s["issues"]):
        raise Hold("open editorial issues")
    if not s.get("drafts") or not s.get("parts") or R.check_parts(s["drafts"][-1]["story"], s["parts"], s["genre"]):
        raise Hold("episode plan is incomplete")
    row = next((x for x in s["scripts"] if x["part"] == part), None)
    if not row or part > len(s["parts"]):
        raise Hold("episode does not exist")
    script = row["script"]
    series = script.get("series") or {}
    if series.get("id") != story_id or series.get("part") != part or series.get("of") != len(s["parts"]) or script.get("genre") != s["genre"]:
        raise Hold("episode identity is inconsistent")
    found = studio_morning.problems(script, s["parts"][part-1]["text"]) if slot == "morning" else evening_problems(script) + studio_opening.check(script)
    if found:
        raise Hold("episode fails the current renderer checks")
    return script


def select_ready(store, genre, exact_genre=False):
    """Reuse an independently cleared episode in this slot before spending AI quota."""
    slot = lane(genre)
    candidates = [s for s in store.find("ready") if R.TYPES.get(s.get("genre"), {}).get("slot") == slot and (not exact_genre or s.get("genre") == genre)]
    # Prefer the requested genre, then the newest approved ready story in the same slot.
    candidates.sort(key=lambda s: (s["genre"] == genre, s.get("created", 0)), reverse=True)
    approved = []
    for story in candidates:
        try:
            ready_script(store, story["id"], 1, slot)
        except Hold:
            continue
        if not exact_genre:
            return story["id"], slot
        approved.append((story["id"], slot))
    return approved[0] if len(approved) == 1 else None


def write_selection(selection, story_id, slot):
    if selection is not None:
        with selection.open("x", encoding="utf-8") as f:
            os.chmod(selection, 0o600)
            f.write(story_id + "\n" + slot + "\n")


# Diagnostics are deliberately restricted to known enum values. Never echo a
# provider response, a private story ID, its words, raw reason, or a secret.
STAGES = {"concepts", "write", "check", "repair", "review", "split", "shots", "faith", "release", "done"}
STATES = {"working", "paused", "held", "rejected", "ready"}
KINDS = {"skipped", "quota", "outage", "malformed", "unusable", "auth", "config", "refusal"}
HOLDS = {"setup", "budget", "safety", "reviewer", "error", "episode_fit", "shots", "faith", "policy", "repair"}
PROVIDERS = ("gemini", "claude", "groq", "cloudflare")
AVAILABILITY = {"", "no key", "usage protection", "usage reading too old", "no usage reading",
                "this story has used its share of Claude", "studio allowance for today used up", "cooling down"}


def known(value, allowed):
    return value if isinstance(value, str) and value in allowed else "unknown"


# Only exact compiler messages or gate identifiers are allowed in public CI.
# Never echo arbitrary provider details, which may contain private source text.
MORNING_FAILURES = {
    "visual direction must be an object": "VISUAL_OBJECT",
    "visual identity must match the approved cast": "CAST_KEYS",
    "visual identity changed across episodes": "CAST_LOCK",
    "character names must be simple latin identifiers": "CAST_IDENTIFIER",
    "episode narration is incomplete": "SOURCE_TEXT",
    "one visual direction per numbered spoken line": "SHOT_COUNT",
    "visual directions must be in order": "SHOT_ORDER",
    "unknown framing or character": "SHOT_ENUM",
    "vary the shot framing": "SHOT_FRAMING",
    "invalid single-line visual field": "VISUAL_FIELD",
    "no usable JSON": "JSON",
    "Groq answer incomplete": "REPAIR_INCOMPLETE",
    "repair base does not match the current draft": "REPAIR_BASE",
    "repair tried to change a prohibited field": "REPAIR_FIELD",
    "invalid sentence patch shape": "REPAIR_SENTENCE_FORM",
    "sentence patch is outside scope or duplicated": "REPAIR_SENTENCE_SCOPE",
    "whole staging replacement is outside scope": "REPAIR_STAGE_SCOPE",
    "invalid staging replacement fields": "REPAIR_STAGE_FIELDS",
    "invalid staging patch shape": "REPAIR_STAGE_FORM",
    "staging patch is outside scope or duplicated": "REPAIR_STAGE_SCOPE",
    "invalid staging row fields": "REPAIR_STAGE_FIELDS",
    "repair changed nothing": "REPAIR_NO_CHANGE",
    "editorial patch introduced or worsened a code defect": "REPAIR_REGRESSION",
    "repair did not reduce code defects without regression": "REPAIR_NO_PROGRESS",

}


def safe_visual_failure(detail):
    if not isinstance(detail, str):
        return "UNCLASSIFIED"
    if detail in MORNING_FAILURES:
        return MORNING_FAILURES[detail]
    if re.fullmatch(r"morning plan failed: MORNING-00[1-8](?:, MORNING-00[1-8])*", detail):
        return detail.removeprefix("morning plan failed: ")
    # Exact, finite Director categories and registry concept IDs only.
    from director.validate_plan import LEX
    tags = set(studio_morning.DIRECTOR_REPAIRS) | {"CONCEPT-" + c["id"].upper() for c in LEX["concepts"]}
    if detail.startswith("morning plan failed: "):
        entries = detail.removeprefix("morning plan failed: ").split(", ")
        if 1 <= len(entries) <= 2 and all(
                re.fullmatch(r"MORNING-008/(?:[1-9][0-9]?|plan):[A-Z0-9_-]+", e)
                and e.split(":")[-1] in tags for e in entries):
            return ", ".join(entries)
    return "UNCLASSIFIED"


def diagnostic(store, genre, now, ai, out=print):
    slot = lane(genre)
    rows = [s for s in store.find("working", "paused", "held", "rejected", "ready")
            if R.TYPES.get(s.get("genre"), {}).get("slot") == slot]
    out("Private " + slot + " reserve: " + ", ".join(
        f"{state}={sum(s['status'] == state for s in rows)}" for state in sorted(STATES)))
    # Diagnose the same saved story the preparation step will resume, if any.
    target = next((s for s in rows if s["genre"] == genre and s["status"] in ("working", "paused")), None)
    if target is None:
        target = next((s for s in reversed(rows) if s["genre"] == genre), None)
    if target:
        out("Saved story: status=" + known(target["status"], STATES)
            + " stage=" + known(target.get("stage"), STAGES))
        if target["status"] == "held":
            out("Hold category: " + known(target.get("hold"), HOLDS))
        if target["status"] == "paused":
            until = target.get("next_try", 0)
            if isinstance(until, (int, float)) and 0 < until < 4102444800:
                ts = datetime.fromtimestamp(until, timezone(timedelta(hours=5, minutes=30)))
                out("Next eligible: " + ts.isoformat(timespec="minutes") +
                    (" (cooldown active)" if until > now else " (cooldown elapsed)"))
        for row in (target.get("repair_history") or [])[-4:]:
            out("Repair outcome: " + known(row.get("mode"), {"deterministic","local","editorial_local","connected"})
                + " / " + known(row.get("outcome"), {"accepted","rolled_back","interrupted","attempted"}))
        for f in (target.get("fallbacks") or [])[-8:]:
            provider = str(f.get("provider", "")).split("/", 1)[0]
            out("Previous provider outcome: " + known(provider, PROVIDERS)
                + " / " + known(f.get("kind"), KINDS)
                + " / " + safe_visual_failure(f.get("detail")))
    for provider in PROVIDERS:
        status = ai.why_not(provider)
        out("Provider " + provider + ": " + (known(status, AVAILABILITY) or "eligible"))
    # No model is called by this function.



def needs_renderer_replan(s):
    # An explicit, one-time recovery of a deterministic compiler incompatibility.
    # Never reset a safety hold, a provider cooldown, or an already prepared story.
    outcomes = [x for x in s.get("fallbacks", []) if x.get("stage") == "shots"][-8:]
    return (s.get("status") == "paused" and s.get("stage") == "shots"
            and R.TYPES.get(s.get("genre"), {}).get("slot") == "morning"
            and not s.get("renderer_replan_locked") and not s.get("renderer_replan_attempted")
            and bool(s.get("parts"))
            and any(not studio_episodes.morning_fits(p["text"]) for p in s["parts"])
            and any(safe_visual_failure(x.get("detail")) == "MORNING-007" for x in outcomes)
            and any(safe_visual_failure(x.get("detail")) == "MORNING-007" for x in outcomes[-2:]))


def replan_for_renderer(engine, s):
    engine._gate(s)
    # Story, drafts, cast, reviews, budget, and provider cooldowns are preserved.
    # Superseded episode breakdown remains in private history for inspection.
    s["renderer_previous_plan"] = s.get("plan")
    s.update(stage="split", status="working", checks=[], scripts=[], faith_open=[], faith=0,
             renderer_replan_locked=True, renderer_replan_attempted=True, reason="")
    s.pop("faith_by", None)
    engine.save(s)


def eligible_protocol_recovery(s,genre):
    """Exactly one remaining attempt after the confirmed old base-echo protocol fault."""
    return (s.get("genre")==genre and s.get("status")=="held" and s.get("stage")=="repair"
            and s.get("hold")=="repair" and s.get("repair_recovery_attempted")
            and not s.get("repair_protocol_recovery") and not s.get("reviews") and not s.get("refusals")
            and not s.get("owner_ok") and bool(s.get("drafts")) and bool(s.get("repair_history"))
            and s["repair_history"][-1].get("outcome")=="rolled_back"
            and s.get("repair_counts",{}).get("local",0)<repair.CFG["local_rounds"]
            and bool(s.get("fallbacks")) and s["fallbacks"][-1].get("detail")=="repair base does not match the current draft"
            and bool(repair.local_plan(s["drafts"][-1],repair.diagnose(s["drafts"][-1],genre))))


def eligible_technical_recovery(s, genre):
    """One-time migration for a pre-repair-engine code-only rejection, never an editorial/safety veto."""
    return (s.get("genre")==genre and s.get("status")=="rejected" and s.get("stage")=="review"
            and not s.get("repair_recovery_attempted") and not s.get("reviews") and not s.get("refusals")
            and not s.get("owner_ok") and bool(s.get("drafts"))
            and s.get("reason","").startswith("revision limit reached: the code checks still fail:")
            and bool(s.get("issues")) and all(i.get("by")=="code" and i.get("severity")!="critical" for i in s["issues"])
            and bool(repair.local_plan(s["drafts"][-1],repair.diagnose(s["drafts"][-1],genre))))


def eligible_clip_recovery(s):
    """Only recover the exact preflight hold that spent no AI call."""
    return (s.get("final_replan_attempted") and not s.get("clip_recovery_attempted")
            and s.get("reason")=="Unchanged approved story exceeds estimated single-reel duration/clip limits; no additional AI call made.")


def prepare(store, genre, selection=None, reuse_ready=False, resume_only=False, renderer_replan=False, repair_rejected=False, campaign=None, owner_replan=None, final_replan=False):
    studio_campaign.check(campaign,genre)
    if final_replan and not owner_replan:
        raise Hold("final replan needs explicit owner draft ID")
    if owner_replan and (campaign != studio_campaign.NEW_YEAR or not re.fullmatch(r"mot-[a-z0-9-]{1,80}", owner_replan)):
        raise Hold("invalid owner replan selection")
    if campaign and (reuse_ready or resume_only or renderer_replan or repair_rejected):
        raise Hold("campaign must use its own saved story, not a reserve or recovery")
    if reuse_ready:
        chosen = select_ready(store, genre, exact_genre=resume_only)
        if chosen is not None:
            write_selection(selection, *chosen)
            print("Existing independently cleared episode selected for private preview")
            return True

    from research_engine.store import Research as ResearchStore
    from research_engine.ideas import Research
    now = time.time()
    owner = secrets.token_hex(12)
    if not store.lease("studio", owner, now, LEASE):
        print("Preparation held: another studio job owns the lease.")
        return False
    try:
        existing = [s for s in store.find("working", "paused") if s["genre"] == genre]
        if campaign:
            matches=studio_campaign.matching(store,campaign)
            if len(matches)>1:
                raise Hold("multiple private campaign records")
            if owner_replan and (not matches or matches[0]["id"] != owner_replan):
                raise Hold("owner decision does not match the seasonal draft")
            if matches and matches[0]["status"]=="ready":
                ready=matches[0]
                if len(ready["parts"]) != 1:
                    raise Hold("campaign must fit one complete reel")
                ready_script(store,ready["id"],1,lane(genre))
                write_selection(selection,ready["id"],lane(genre))
                return True
            if matches and matches[0]["status"] not in ("working","paused") and not (
                    owner_replan and matches[0]["status"]=="rejected"
                    and matches[0]["stage"]=="review"
                    and matches[0].get("reason","").startswith("revision limit reached: episode plan:")
                    and not matches[0].get("owner_replan_attempted")) and not (
                    final_replan and matches[0].get("status")=="held"
                    and matches[0].get("stage")=="split" and matches[0].get("hold")=="episode_fit"
                    and matches[0].get("owner_ok") and matches[0].get("owner_replan_attempted")
                    and (not matches[0].get("final_replan_attempted") or eligible_clip_recovery(matches[0]))):
                tell(matches[0])
                print("Private campaign held: existing record is not resumable.")
                return False
            existing=matches
        recovered=False
        if repair_rejected:
            if existing or not resume_only or reuse_ready:
                print("Preparation held: technical recovery requires no competing active draft and resume-only.")
                return False
            existing=[s for s in store.find("rejected","held") if eligible_technical_recovery(s,genre) or eligible_protocol_recovery(s,genre)]
            if len(existing)!=1:
                print("Preparation held: exactly one eligible code-only rejection required.")
                return False
            recovered=True
        if resume_only and len(existing) != 1:
            print("Preparation held: recovery requires exactly one resumable story; no replacement created.")
            return False
        replan = bool(renderer_replan and existing and needs_renderer_replan(existing[0]))
        if existing and existing[0]["status"] == "paused" and existing[0].get("next_try", 0) > now and not replan:
            print("Preparation held: saved story cooldown has not elapsed.")
            return False
        research = ResearchStore(store.db, time.time)
        research.sync_library()
        if campaign:
            studio_campaign.record_research(research)
        ai = Providers(store, log=lambda *_: None)
        def guard():
            if not store.lease("studio", owner, time.time(), LEASE):
                raise Changed("studio lease expired")
        ai.before = guard
        engine = studio_flow.Studio(store, ai, research=Research(research))
        story = existing[0] if existing else (engine.new(genre,campaign=campaign) if campaign else engine.new(genre))
        if final_replan and story["status"]=="held":
            if engine.blockers(story):
                tell(story)
                return False
            rate=store.get("words_per_second")
            text=story["drafts"][-1]["story"]
            if eligible_clip_recovery(story):
                story["clip_recovery_attempted"]=True
            story["final_replan_attempted"]=True
            if not studio_episodes.morning_fits(text,float(rate) if rate else None):
                story["reason"]="Unchanged approved story exceeds estimated single-reel duration/clip limits; no additional AI call made."
                engine.save(story)
                tell(story)
                return False
            story.update(status="working",renderer_replan_locked=True,reason="",hold="")
            engine.save(story)
            print("Final bounded annotation-only replan; no story rewrite.")
        if owner_replan and story["status"]=="rejected":
            if engine.blockers(story):
                tell(story)
                print("Owner replan held: critical or code checks remain.")
                return False
            # Owner asked to film this particular draft; use the existing owner-decision
            # gate, preserve prior checks, never grant another creative rewrite.
            engine.owner({"story_id":story["id"],"action":"approve"})
            story=store.load(story["id"])
            if story["status"]!="working" or story["stage"]!="split" or not story.get("owner_ok"):
                raise Hold("owner approval did not clear the draft")
            story.update(owner_replan_attempted=True,renderer_replan_locked=True)
            engine.save(story)
            print("One bounded replan of owner-approved words; all hard gates remain.")
        if recovered:
            if eligible_protocol_recovery(story,genre):
                story["repair_protocol_recovery"]=True
            story["repair_recovery_attempted"]=True
            story["repair_recovery_previous_reason"]=story["reason"]
            story.update(status="working",stage="check",reason="")
            engine.save(story)
            print("One-time scoped recovery of existing code-only rejection; original versions and budgets preserved.")
        if replan:
            print("Replanning incompatible approved episode; original text and provider limits unchanged.")
            replan_for_renderer(engine, story)
        story = engine.resume(story)
        print("Private story status", known(story["status"], STATES))
        if not tell(story):
            print("Preparation held: owner-only report delivery failed.")
            return False
        if story["status"] != "ready":
            diagnostic(store, genre, time.time(), ai)
            return False
        if selection is not None:
            ready_script(store, story["id"], 1, lane(genre))
            write_selection(selection, story["id"], lane(genre))
        return True
    finally:
        store.unlease("studio", owner)


def main():
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("prepare")
    p.add_argument("--genre", choices=list(R.TYPES), required=True)
    p.add_argument("--campaign", choices=[studio_campaign.NEW_YEAR])
    p.add_argument("--owner-replan", help="Explicit owner-approved seasonal draft ID; never a creative rewrite")
    p.add_argument("--final-replan", action="store_true", help="One final annotation-only retry after corrected episode planner")
    p.add_argument("--selection", type=Path, help="private first-episode selection for the preview runner")
    p.add_argument("--reuse-ready", action="store_true", help="reuse a verified ready episode in this slot before writing")
    p.add_argument("--resume-only", action="store_true", help="do not create a replacement story")
    p.add_argument("--repair-rejected", action="store_true", help="one-time migration of exactly one old code-only rejection")
    p.add_argument("--renderer-replan", action="store_true", help="one-time recovery of verified static duration mismatch")
    p = sub.add_parser("diagnose")
    p.add_argument("--genre", choices=list(R.TYPES), required=True)
    p = sub.add_parser("export")
    p.add_argument("--story", required=True)
    p.add_argument("--part", type=int, default=1)
    p.add_argument("--slot", choices=["morning", "evening"], required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--seo-source", type=Path, help="optional private structured SEO input")
    a = parser.parse_args()
    if a.command == "prepare" and studio_pause.REVIEW_PAUSED:
        print(studio_pause.PAUSE_CODE)
        return 3
    if not os.getenv("STUDIO_D1_ID") or not os.getenv("STUDIO_D1_TOKEN"):
        raise Hold("private D1 is required for preview")
    store = connect()
    if a.command == "diagnose":
        diagnostic(store, a.genre, time.time(), Providers(store, log=lambda *_: None))
        return 0
    if a.command == "prepare":
        if os.getenv("STUDIO_FREE_ONLY_CONFIRMED") != "yes":
            raise Hold("free-only provider accounts must be confirmed")
        return 0 if prepare(store, a.genre, a.selection, a.reuse_ready, a.resume_only, a.renderer_replan, a.repair_rejected, a.campaign, a.owner_replan, a.final_replan) else 3
    script = ready_script(store, a.story, a.part, a.slot)
    a.out.parent.mkdir(parents=True, exist_ok=True)
    with a.out.open("x", encoding="utf-8") as f:
        os.chmod(a.out, 0o600)
        f.write(studio_morning.to_text(script) if a.slot == "morning" else json.dumps(script, ensure_ascii=False))
    if a.seo_source:
        with a.seo_source.open("x", encoding="utf-8") as f:
            os.chmod(a.seo_source, 0o600)
            json.dump(script, f, ensure_ascii=False)
    print("Private approved episode exported")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception:
        raise SystemExit("Private studio stopped. Check the saved record and configuration.") from None
