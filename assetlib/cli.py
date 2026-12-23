"""python -m assetlib.cli validate | select need.json | usage ids story video"""
import json, sys
from . import registry as R, selector, grow


def main(argv):
    cmd = argv[1] if len(argv) > 1 else "validate"
    reg = R.load()
    if cmd == "validate":
        f = R.validate(reg)
        for l, i, m in f:
            print("%s %s: %s" % (l, i, m))
        print("RESULT:", "PASS" if R.ok(f) else "FAIL", "(%d assets)" % len(reg["assets"]))
        return 0 if R.ok(f) else 1
    if cmd == "select":
        need = json.load(open(argv[2]))
        recent = argv[3].split(",") if len(argv) > 3 else []
        print(json.dumps(selector.select(reg, need, recent_stories=recent), ensure_ascii=False, indent=2, default=str))
        return 0
    if cmd == "usage":
        grow.record_usage(reg, argv[2].split(","), argv[3], argv[4]); R.save(reg); return 0
    print(__doc__); return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
