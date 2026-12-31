"""Private benchmark. The fixed diagnostic phrase is not a story or production script."""
import argparse
from pathlib import Path
import sys
import time
from .backend import Narrator

# Same phrase for both styles; allows pronunciation and delivery comparisons.
DIAGNOSTIC = "कृपया ध्यान से सुनिए। दरवाज़े के बाहर कौन है? ज़रा ठहरिए, अभी सब स्पष्ट हो जाएगा।"


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--out", required=True, type=Path)
    p.add_argument("--text-file", type=Path, help="Private local UTF-8 input; never commit to Git")
    p.add_argument("--mode", choices=["warm", "suspense"], default="warm")
    a = p.parse_args()
    started = time.monotonic()
    narrator = Narrator()
    print(f"Model ready; load seconds: {time.monotonic()-started:.1f}", flush=True)
    texts = [(a.mode, a.text_file.read_text(encoding="utf-8"))] if a.text_file else [(m, DIAGNOSTIC) for m in ("warm","suspense")]
    for mode, text in texts:
        result = narrator.synthesize(text, mode, a.out / (mode+".wav"))
        print(f"Validated {result.mode}: {result.seconds:.2f}s speech; {result.generation_seconds:.1f}s CPU generation", flush=True)


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        # Never print arbitrary narration or provider response bodies.
        print("Independent narrator benchmark failed: " + type(exc).__name__, file=sys.stderr)
        sys.exit(1)
