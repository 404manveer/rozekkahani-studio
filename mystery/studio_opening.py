"""The first ten seconds of a reel, checked before anything is drawn. The owner's viewers leave there.

Only what can really be counted in a shot script: how soon the picture changes, whether something strange is visible, whether
somebody acts, whether it is clear what can be lost. A good result does not prove that people stay; only their numbers do.
The finished film is measured by qa_opening.py."""
import re

from . import studio_rules as R

SECONDS, PICTURES, EVIDENCE_BY, STAKE_BY = 10, 3, 3, 5
STRANGE_FX = {"window_lit", "door_open", "shadow", "eyes"}
STRANGE_TYPES = {"ghost_child", "white_lady"}
STAKES = {"stakes", "urgency", "obstacle", "race", "warning", "turn"}
SLOW = re.compile(r"^\W*(एक (दिन|रात|गाँव|गांव|शहर|आदमी|औरत|लड़का|लड़की) (था|थी|की बात|में)|बहुत (समय|साल) पहले|यह कहानी|ये कहानी|आज (की|मैं)|(ठंडी|अँधेरी|काली) रात थी|रात का समय था|बारिश हो रही थी|हवा चल रही थी)")


def timeline(script, rate=None):
    "estimated start and end of every shot, with the measured speed of our voice"
    out, now = [], 0.0
    for shot in script["shots"]:
        end = now + max(1.9, len(R.words(shot["narration"])) / (rate or R.RULES["episodes"]["words_per_second"]) + R.RULES["episodes"]["shot_pause"])
        out.append((round(now, 2), round(end, 2)))
        now = end
    return out


def picture(shot):
    "what makes one picture different from the last one"
    scene, camera = shot.get("scene") or {}, shot.get("camera") or {}
    return scene.get("set"), camera.get("view"), (scene.get("insert") or {}).get("prop"), tuple(sorted(a.get("name", "") for a in scene.get("actors") or []))


def strange(shot, cast):
    "is there a thing or a sign to look at?"
    scene = shot.get("scene") or {}
    actors = scene.get("actors") or []
    return bool(scene.get("insert") or STRANGE_FX & set(scene.get("fx") or []) or any(a.get("hold") for a in actors) or any((cast.get(a.get("name")) or {}).get("type") in STRANGE_TYPES for a in actors))


def check(script):
    "-> [(rule, message)]; the messages name the shots, so that only these are repaired"
    shots, cast, out = script["shots"], script.get("cast") or {}, []
    if len(shots) < STAKE_BY:
        return out                                         # the scene rules already refuse it
    first = [s for s, (begin, _) in zip(shots, timeline(script)) if begin < SECONDS]
    n = len(first)
    if SLOW.search(shots[0]["narration"]):
        out.append(("OPENING-001", "shot 1 begins like an introduction; begin with the strange thing itself"))
    if len({picture(s) for s in first}) < PICTURES:
        out.append(("OPENING-002", f"shot {max(1, n - 1)} and shot {n}: only {len({picture(s) for s in first})} different picture(s) in the first ten seconds; at least {PICTURES}. Reallocate unchanged spoken words across visual shots and use another view, place or a close-up"))
    if not any(strange(s, cast) for s in shots[:EVIDENCE_BY]):
        out.append(("OPENING-003", "shot 2: nothing strange can be SEEN in the first three shots; show an object close-up (insert), a thing in the hand (hold), a lit window, a shadow or eyes"))
    if not any((a.get("do") or "stand") != "stand" for s in shots[:EVIDENCE_BY] for a in (s.get("scene") or {}).get("actors") or []) and not any((s.get("scene") or {}).get("insert") for s in shots[:EVIDENCE_BY]):
        out.append(("OPENING-004", "shot 1: everybody stands still in the first three shots; let somebody do something"))
    urgent = ((script.get("beats") or {}).get("urgency") or {}).get("shot")
    if not (isinstance(urgent, int) and urgent <= STAKE_BY + 1) and not any(s.get("purpose") in STAKES for s in shots[:STAKE_BY]):
        out.append(("OPENING-005", f"shot 3: by shot {STAKE_BY} it must be clear what can be lost or why there is no time (purpose stakes, urgency, obstacle or turn)"))
    long = [i for i, s in enumerate(shots[:2], 1) if len(R.words(s["narration"])) / R.RULES["episodes"]["words_per_second"] + R.RULES["episodes"]["shot_pause"] > R.RULES["visual_pacing"]["target_seconds"] + 1]
    if long:
        out.append(("OPENING-006", f"shot {long[0]}: estimated long opening visual hold; change the framing or divide the existing narration at a natural boundary, never rewrite it"))
    return out

