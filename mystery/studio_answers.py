"""Strict readers for what the AI models send back. An answer in a wrong form is Malformed: it is asked again and is
never a yes, and it never crashes the job. A 'no' that can be recognised stays a 'no', also in a bad form."""
import re

from . import studio_policy as policy, studio_rules as R
from .story_studio import Malformed

MOST_ISSUES = 40                                          # kept per review, the critical ones first


def text_of(value, most):
    "readable words of a plain value; lists and objects hold no words"
    return " ".join(str(value).split())[:most] if isinstance(value, (str, int, float)) and not isinstance(value, bool) else ""


def rows_of(value, what):
    "a list of rows. One single row without its list is accepted, anything else is not"
    if value is None:
        return []
    if isinstance(value, (str, dict)):
        return [value] if value else []
    if not isinstance(value, list):
        raise Malformed(f"'{what}' is not a list")
    return value


def read_issue(row, flat):
    "one objection. Nothing that a reviewer wrote may disappear silently"
    if isinstance(row, str):
        row = dict(problem=row)
    if not isinstance(row, dict):
        raise Malformed("an issue is neither text nor an object")
    problem = text_of(row.get("problem"), 400) or text_of(row.get("fix"), 400) or text_of(row.get("quote"), 400)
    kind = policy.kind_of(row.get("kind"))
    if not problem:
        if not any(row.values()):
            return None                                   # an empty line of the form
        if not kind:
            raise Malformed("an issue does not say what is wrong")
        problem = f"{kind} problem without an explanation"
    quote = text_of(row.get("quote"), 200)
    return dict(kind=kind or "logic", severity=policy.severity_of(kind, row.get("severity")), quote=quote,
                quoted=bool(quote) and quote.strip("।!?\"”“ ") in flat, problem=problem, fix=text_of(row.get("fix"), 400))


def read_review(data, story, known):
    """Turns a reviewer's answer into facts. Raises Malformed when there is no clear verdict: silence is never a yes."""
    if not isinstance(data, dict) or type(data.get("approved")) is not bool:
        raise Malformed("the review has no clear verdict")
    given, scores = data.get("scores"), {}
    if not isinstance(given, dict):
        raise Malformed("the review has no scores")
    for name, most in R.WEIGHTS.items():
        got = given.get(name)
        points, evidence = (got.get("points"), text_of(got.get("evidence"), 240)) if isinstance(got, dict) else (got, "")
        if isinstance(points, bool) or not isinstance(points, (int, float)) or not 0 <= points <= most:
            raise Malformed(f"the score '{name}' is missing or impossible")
        scores[name] = dict(points=round(float(points), 1), evidence=evidence)
    flat = " ".join(story.split())
    issues = [i for i in (read_issue(row, flat) for row in rows_of(data.get("issues"), "issues")) if i]
    issues = sorted(issues, key=lambda i: policy.ORDER[i["severity"]])[:MOST_ISSUES]          # every one is read before anything is cut
    checked = {}
    for c in rows_of(data.get("checked"), "checked"):
        if isinstance(c, dict) and str(c.get("id")) in known:
            answer = dict(resolved=c.get("resolved") is True, evidence=text_of(c.get("evidence"), 240))
            before = checked.get(str(c["id"]))
            if not before or before["resolved"]:          # named twice: 'not solved' wins
                checked[str(c["id"])] = answer
    approved = data["approved"] and not any(i["severity"] == "critical" for i in issues)       # yes with a critical point is a no
    if not approved and not any(i["severity"] != "minor" for i in issues) and all(c["resolved"] for c in checked.values()):
        note = text_of(data.get("feedback"), 400) or (issues[0]["problem"] if issues else "")
        if not note:
            raise Malformed("rejected without saying why")
        issues.append(dict(kind="logic", severity="major", quote="", quoted=False, problem=note, fix=""))
    if approved and set(known) - set(checked):
        raise Malformed("approved without checking every earlier point")
    return dict(approved=approved, scores=scores, total=round(sum(s["points"] for s in scores.values()), 1), issues=issues, checked=checked)


def read_faith(data, parts):
    """-> dict(faithful, problems, loose). `problems` name an existing part, `loose` ones do not.
    Any problem makes it a no, whatever the word 'faithful' says."""
    if not isinstance(data, dict) or type(data.get("faithful")) is not bool:
        raise Malformed("no clear answer about the episodes")
    rows, problems, loose = data.get("problems"), [], []
    if data["faithful"] and not isinstance(rows, (list, str, dict)):
        raise Malformed("a yes without its list of problems")
    for row in rows_of(rows, "problems"):
        if isinstance(row, str):
            row = dict(problem=row)
        if not isinstance(row, dict):
            raise Malformed("a problem is neither text nor an object")
        what = text_of(row.get("problem"), 400) or text_of(row.get("fix"), 400)
        if not what:
            if data["faithful"]:
                raise Malformed("a yes that names a problem without saying which")
            continue
        number = re.search(r"\d+", text_of(row.get("part"), 40))
        if number and int(number.group()) in parts:
            problems.append(dict(part=int(number.group()), problem=what, fix=text_of(row.get("fix"), 400)))
        else:
            loose.append(what)
    return dict(faithful=data["faithful"] and not problems and not loose, problems=problems, loose=loose)
