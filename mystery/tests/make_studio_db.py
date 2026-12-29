"""Writes a small pretend archive for tests/test_worker_studio.mjs: python -m mystery.tests.make_studio_db FOLDER"""
import json
import pathlib
import sys

import pytest

from mystery import studio
from mystery.tests.studio_fakes import World, issue, review

if __name__ == "__main__":
    with pytest.MonkeyPatch.context() as m:
        w = World(m, pathlib.Path(sys.argv[1]))
        w.plan["groq", "review"] = [review(False, 72, [issue()])]
        studio.refill(w.store, w.ai, clock=w.clock, notify=lambda s: None, say=lambda t: None)
        w.ai.budget["claude"]["calls"] = 99
        for kind in ("emotion", "plot_hole"):
            w.plan["claude", "review"] = lambda user: review(False, 80, [] if "P1" in user else [issue(kind=kind)], [(i["id"], False) for i in json.loads(user)["raised_before"]])
            w.run("mystery")
