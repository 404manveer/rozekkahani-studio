"""Private preview gate: confirmed defects hold; unknowns require owner review.

Never changes provider results, never offers publishing.
"""
import argparse
import json
from pathlib import Path

VALID={"PASS","FAIL","UNVERIFIED"}

def image_status(report,expected):
    rows=report["results"]
    if len(rows)!=expected or {r["shot"] for r in rows}!=set(range(1,expected+1)):
        raise ValueError("INCOMPLETE_IMAGE_QA")
    statuses={r["status"] for r in rows}
    if not statuses<=VALID: raise ValueError("INVALID_IMAGE_QA")
    return "FAIL" if "FAIL" in statuses else "UNVERIFIED" if "UNVERIFIED" in statuses else "PASS"

def video_status(report,visual,expected):
    rows=report["results"]
    if not rows or any(r["status"] not in VALID for r in rows):
        raise ValueError("INCOMPLETE_VIDEO_QA")
    samples=visual["shots"]
    if len(samples)!=expected or {r["shot"] for r in samples}!=set(range(1,expected+1)):
        raise ValueError("INCOMPLETE_RENDER_QA")
    if visual["status"] not in VALID or any(r["status"] not in VALID for r in samples):
        raise ValueError("INVALID_RENDER_QA")
    relevant=[r["status"] for r in rows if r.get("critical") is True]
    if not relevant: raise ValueError("MISSING_CRITICAL_QA")
    relevant+= [visual["status"]]+[r["status"] for r in samples]
    return "FAIL" if "FAIL" in relevant else "UNVERIFIED" if "UNVERIFIED" in relevant else "PASS"

def main():
    p=argparse.ArgumentParser(); p.add_argument("stage",choices=("images","video")); p.add_argument("out",type=Path)
    a=p.parse_args()
    try:
        load=lambda name:json.loads((a.out/name).read_text())
        expected=len(load("plan.json")["shots"])
        status=image_status(load("image_check.json"),expected) if a.stage=="images" else video_status(load("qa/qa_report.json"),load("preview-quality.json"),expected)
        (a.out/f"{a.stage}-review-status.txt").write_text(status,encoding="ascii")
        print("Private",a.stage,"review:",status)
        return int(status=="FAIL")
    except Exception as exc:
        print("Private preview review held:",type(exc).__name__)
        return 1
if __name__=="__main__":raise SystemExit(main())
