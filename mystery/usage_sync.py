"""Opt-in local Claude Code status line. No chat or account data is stored."""
import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys
import time

REPO = "404manveer/rozekkahani-studio"


def reading(payload, now):
    rates = payload.get("rate_limits") or {}
    week, session = rates.get("seven_day") or {}, rates.get("five_hour") or {}
    result = {"weekly": week.get("used_percentage"), "session": session.get("used_percentage"),
              "at": now}
    resets = [window.get("resets_at") for window in (week, session)]
    if not all(type(x) in (int, float) and 0 <= x <= 100
               for x in (result["weekly"], result["session"])):
        return None
    if not all(type(x) in (int, float) and now < x <= now + 8*86400 for x in resets):
        return None
    return dict(result, expires=min(resets))


def write_file(path, text):
    temp = path.with_name(path.name + "." + str(os.getpid()))
    temp.write_text(text, encoding="utf-8")
    temp.replace(path)


def sync(payload, home, now):
    data = reading(payload, now)
    if not data:
        return "Studio: waiting for Claude usage"
    state = home / "studio-usage.json"
    label = f"Claude 5h {data['session']}% | weekly {data['weekly']}%"
    try:
        old = json.loads(state.read_text(encoding="utf-8"))
        if (0 <= now - old["at"] < 300 and old["expires"] > now
                and all(data[k] == old[k] for k in ("weekly", "session", "expires"))):
            return label
    except (OSError, KeyError, ValueError, TypeError):
        pass
    body = json.dumps(data, allow_nan=False)
    subprocess.run(["gh", "variable", "set", "STUDIO_USAGE_JSON", "--repo", REPO],
                   input=body, text=True, check=True, capture_output=True, timeout=8,
                   cwd=home, env=dict(os.environ, GH_PROMPT_DISABLED="1"))
    write_file(state, body)
    return label + " | Studio synced"


def configure(home, remove=False):
    settings = home / "settings.json"
    target = home / "studio_usage_sync.py"
    config = json.loads(settings.read_text(encoding="utf-8")) if settings.exists() else {}
    current = config.get("statusLine")
    args = [sys.executable, str(target)]
    command = shlex.join([x.replace("\\", "/") if os.name == "nt" else x for x in args])
    entry = {"type": "command", "command": command}
    if current is not None and current != entry:
        raise SystemExit("Existing status line left unchanged. Use the README integration notes.")
    if remove:
        if current == entry:
            del config["statusLine"]
            write_file(settings, json.dumps(config, indent=2))
        target.unlink(missing_ok=True)
        (home / "studio-usage.json").unlink(missing_ok=True)
        return
    home.mkdir(exist_ok=True, parents=True)
    subprocess.run(["gh", "auth", "status", "--hostname", "github.com"],
                   capture_output=True, check=True, timeout=15, cwd=home)
    if settings.exists() and not current:
        backup = home / "settings.before-studio.json"
        if not backup.exists():
            shutil.copy2(settings, backup)
    write_file(target, Path(__file__).read_text(encoding="utf-8"))
    config["statusLine"] = entry
    write_file(settings, json.dumps(config, indent=2))


if __name__ == "__main__":
    root = Path(os.getenv("CLAUDE_CONFIG_DIR") or Path.home() / ".claude").expanduser().resolve()
    try:
        if sys.argv[1:] in (["--install"], ["--remove"]):
            configure(root, sys.argv[1] == "--remove")
            print("Restart Claude Code to apply the change.")
        elif len(sys.argv) == 1:
            print(sync(json.load(sys.stdin), root, int(time.time())))
        else:
            sys.exit("Usage: python usage_sync.py --install or --remove")
    except (OSError, ValueError, TypeError, AttributeError, subprocess.SubprocessError):
        sys.exit("Studio sync failed. Check gh auth status, permissions and Claude settings.")
