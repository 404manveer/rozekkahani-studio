from mystery import studio_pacing as P


def test_long_static_visual_hold_and_motion_are_distinct():
    frames = [(i/4, 0.0 if i<24 else 3.0) for i in range(1,41)]
    assert P.analyze(frames)==[{"start":0.0,"end":6.0}]
    assert P.analyze((i/4,3.0) for i in range(1,41))==[]
