"""Reference-based variant requests (for Gemini image editing) + acceptance criteria."""
MUST_KEEP_DEFAULT = ["art style and line quality", "3D-cartoon proportions and head-to-body ratio", "pose compatibility with the base rig", "plain simple background", "no text or logos"]
ANIMATION_NEEDS = ["eyes fully visible and separate from hair (so they can blink)", "mouth visible", "limbs not merged with the body", "tail and ears readable as separate shapes (animals)"]


def build_edit_request(base, changes, extra_constraints=()):
    """changes: {attribute: new value}. Returns the prompt + machine-checkable acceptance criteria."""
    if not changes:
        raise ValueError("a variant must change something")
    keep = list(MUST_KEEP_DEFAULT)
    for k, v in base.get("attributes", {}).items():
        if k not in changes:
            keep.append("%s: %s" % (k, v))
    prompt = ("Edit the reference character image. Create a NEW, clearly different character from the same base.\n"
              "CHANGE ONLY: " + "; ".join("%s -> %s" % (k, v) for k, v in changes.items()) + ".\n"
              "KEEP UNCHANGED: " + "; ".join(keep) + ".\n"
              "ANIMATION READY: " + "; ".join(ANIMATION_NEEDS) + ".\n"
              + (" ".join(extra_constraints) + "\n" if extra_constraints else "")
              + "The result must be a different person, not a recolour: change facial structure and hair shape too if hair or face is listed.")
    criteria = [dict(name="changed:" + k, expect="the %s is now %s" % (k, v)) for k, v in changes.items()]
    criteria += [dict(name="kept:" + x.split(":")[0], expect="unchanged: " + x) for x in keep[:6]]
    criteria += [dict(name=n, expect=n) for n in ("identity", "opacity", "style")]
    return dict(base_id=base["id"], prompt=prompt, criteria=criteria, changes=changes)


def distinct_enough(base, changes, minimum=3):
    """Cheap guard against 'just a colour change': need >= minimum changed attributes, at least one structural."""
    structural = {"hair", "face", "facial_structure", "body_type", "height", "age_range", "eye_shape", "distinguishing"}
    return len(changes) >= minimum and any(k in structural for k in changes)
