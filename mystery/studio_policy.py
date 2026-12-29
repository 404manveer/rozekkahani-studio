"""The one place that decides whether an open point stops a story. Every gate asks here: after the review, before the
episodes, before the reserve and when the owner says yes. A reviewer's word 'minor' never makes a critical point harmless."""
import re

from . import studio_rules as R

ORDER = {"critical": 0, "major": 1, "minor": 2}


def kind_of(raw):
    "the known name of a kind, also when the AI wrote it a little differently; '' when nobody knows it"
    word = re.sub(r"[^a-z]+", "_", str(raw or "").lower()).strip("_")
    if word in R.KINDS:
        return word
    flat = word.replace("_", "")
    for kind in sorted(R.CRITICAL):
        if kind.replace("_", "") in flat:
            return kind
    return "safety" if "unsafe" in flat or "danger" in flat else ""


def severity_of(kind, raw):
    "critical kinds are always critical; an unknown kind or word is at least major, so it is worked on and never waved through"
    if kind in R.CRITICAL:
        return "critical"
    word = str(raw or "").strip().lower()
    return "major" if word not in ORDER or (not kind and word == "minor") else word


def is_critical(issue):
    return issue["state"] == "open" and (issue["severity"] == "critical" or issue["kind"] in R.CRITICAL)


def blocks(issue):
    "stops the automatic approval"
    return is_critical(issue) or (issue["state"] == "open" and issue["severity"] != "minor")


def open_critical(issues):
    "not even the owner's yes goes past these"
    return [i for i in issues if is_critical(i)]


def open_blocking(issues):
    return [i for i in issues if blocks(i)]
