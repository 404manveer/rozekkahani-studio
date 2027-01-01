"""Opt-in acting cues for a private rehearsal, not phoneme alignment."""

def active_clip(clips, time):
    return next((clip for clip in clips if clip["t"] <= time < clip["t"] + clip["d"]), None)


def speaker_at(clips, time):
    clip = active_clip(clips, time)
    return clip["who"] if clip else None


def turn_focus(clips, time, visible, minimum=1.2):
    """Use a readable speaker framing only after a meaningful speaking turn.
    Short replies remain in the two-shot; no camera jitter from audio energy."""
    eligible = []
    for clip in clips:
        if clip["who"] in visible and clip["d"] >= minimum and clip["t"] <= time:
            eligible.append(clip)
    return eligible[-1]["who"] if eligible else None


def gesture_weight(level, speaking):
    return max(0., min(1., level)) if speaking else 0.
