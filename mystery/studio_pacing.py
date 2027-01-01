"""Measure actual visual holds independently of narration; advisory, never rewrites prose.
Pixel changes are a proxy for motion, not evidence of meaningful acting.
"""
import argparse
import json


def analyze(samples, threshold=1.0, target=4.0):
    """samples: iterable of (seconds, mean difference vs previous frame)."""
    start = last = 0.0
    holds = []
    for t, change in samples:
        last = t
        if change >= threshold:
            if t-start >= target:
                holds.append({"start": round(start, 2), "end": round(t, 2)})
            start = t
    if last-start >= target:
        holds.append({"start": round(start, 2), "end": round(last, 2)})
    return holds


def measure(video, end=None):
    import cv2
    import numpy as np
    cap = cv2.VideoCapture(video)
    fps = cap.get(cv2.CAP_PROP_FPS)
    if not cap.isOpened() or not fps or fps <= 0:
        raise ValueError("video unavailable")
    stride = max(1, round(fps/4))
    prior, index, samples = None, -1, []
    try:
        while True:
            ok = cap.grab()
            if not ok:
                break
            index += 1
            t = index/fps
            if end is not None and t >= end:
                break
            if index % stride:
                continue
            ok, frame = cap.retrieve()
            if not ok:
                raise ValueError("video frame unavailable")
            small = cv2.cvtColor(cv2.resize(frame,(54,96)),cv2.COLOR_BGR2GRAY).astype(np.float32)
            if prior is not None:
                samples.append((t, float(np.abs(small-prior).mean())))
            prior = small
    finally:
        cap.release()
    if not samples:
        raise ValueError("no frame samples")
    return {"method":"4 fps reduced-frame difference; visual-motion proxy, not semantic quality",
            "inspected_seconds":round(samples[-1][0],2),"low_motion_holds":analyze(samples),
            "opening_low_motion_holds":analyze((t,d) for t,d in samples if t<=10),
            "status":"review"}


if __name__ == "__main__":
    p=argparse.ArgumentParser()
    p.add_argument("video")
    p.add_argument("out")
    p.add_argument("--end",type=float)
    a=p.parse_args()
    try:
        result=measure(a.video,a.end)
    except Exception:
        result={"status":"unverified","reason":"measurement unavailable"}
    with open(a.out,"w",encoding="utf-8") as f:
        json.dump(result,f,indent=2)
