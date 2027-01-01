"""Bounded phrase direction for the rehearsal; not genuine emotion/phoneme control."""
from narration_service.audition.directed import Direction, plan, has_phrase, words

ANGER = Direction("anger", .94, 1.2, "speaker's angry acting direction")
AFFECTION = Direction("affection", .86, -.8, "speaker's affectionate phrasing")
SUSPICION = Direction("suspicion", .87, .3, "speaker's suspicious or thinking direction")
FEAR = Direction("fear", .89, .6, "speaker's fearful reaction")
SAD = Direction("sad", .86, -.6, "speaker's sad acting direction")

SHOCK = Direction("shock", .94, 1.4, "startled phrase direction")
QUIET = Direction("whisper", .85, -1.3, "quiet fearful phrasing; not synthesized whisper")
EXPLICIT = {"anger": ANGER, "affection": AFFECTION, "suspicion": SUSPICION,
            "fear": FEAR, "sad": SAD, "shock": SHOCK, "whisper": QUIET}

AFFECTION_CUES = ("प्यार", "प्यारी", "मेरे बच्चे", "मेरी बच्ची", "मेरे साथ", "चिंता मत करो", "माफ कर दो")
SUSPICION_CUES = ("सच बताओ", "तुमने", "किसने", "कैसे", "क्यों", "यकीन", "झूठ")

def delivery(shots):
    """Keep narrator D as approved; use actual speaker's visual mood for each line.
    A listener's mood may never affect the other's voice. No random pitch shift.
    The mood and lexical cues are advisory; actual acting needs human listening.
    """
    turns=[(v,s) for s in shots for v in s["voices"]]
    baseline=plan([v["text"] for v,_ in turns])
    result=[]
    for (v,shot),default in zip(turns,baseline):
        actor=next((a for a in shot["scene"].get("actors",[]) if a["name"]==v["who"]),None)
        mood=(actor or {}).get("mood")
        tokens=words(v["text"])
        if v["who"]=="narrator":
            direction=default
        elif v.get("emotion") in EXPLICIT:
            direction=EXPLICIT[v["emotion"]]
        elif mood=="angry":
            direction=ANGER
        elif mood in ("scared","shocked"):
            direction=FEAR
        elif mood=="sad":
            direction=SAD
        elif mood in ("thinking","worried") and ("?" in v["text"] or has_phrase(tokens,SUSPICION_CUES)):
            direction=SUSPICION
        elif mood in ("happy","calm") and has_phrase(tokens,AFFECTION_CUES):
            direction=AFFECTION
        else:
            direction=default
        result.append(direction)
    return result
