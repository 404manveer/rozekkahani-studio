"""Private performance audition, not voice casting or a production change."""
import argparse
import json
import os
from pathlib import Path
import re
import time
from .connected_voice_preview import group_text, edits, words, ASR_REVISION
from .independent_narration import LocalSession, validate_wav
from .narration_timing import trim_edges

# Compare the same passage, same voice and seed. These are intended performances,
# not age or emotion guarantees. Tempo is pitch-preserving post-processing.
PROFILES = {
    "A": {"label": "Calm current narrator", "exaggeration": .50, "cfg": .50, "tempo": .85},
    "B": {"label": "Gentle storytelling", "exaggeration": .60, "cfg": .35, "tempo": .86},
    "C": {"label": "Expressive storytelling", "exaggeration": .75, "cfg": .30, "tempo": .83},
    "D": {"label": "Suspenseful storytelling", "exaggeration": .70, "cfg": .25, "tempo": .88},
}


def excerpt(lines):
    first = group_text(lines)[0]
    # Preserve complete thoughts where there is a sentence ending in the first
    # bounded group. Do not write, paraphrase or shorten a sentence.
    ends = list(re.finditer(r'[।!?…]["”’\']?(?=\s|$)', first))
    if ends:
        candidate = first[:ends[-1].end()]
        if len(words(candidate)) >= 8:
            return candidate
    return first


def style_key(p):
    return "stock-direction-v1:ex={:.2f}:cfg={:.2f}:tempo={:.2f}:seed=42".format(
        p["exaggeration"], p["cfg"], p["tempo"])


class ProfileBackend:
    """Reuse the pinned CPU model while keeping audition settings out of production."""
    def __init__(self, shared, profile):
        self.shared, self.profile = shared, profile

    def generate(self, text, mode, path):
        import torchaudio
        model = self.shared
        model.torch.manual_seed(42)
        with model.torch.inference_mode():
            audio = model.model.generate(text, language_id="hi",
                exaggeration=self.profile["exaggeration"], cfg_weight=self.profile["cfg"])
        if not model.torch.isfinite(audio).all():
            raise ValueError("nonfinite output")
        torchaudio.save(str(path), audio.detach().cpu(), model.model.sr,
                        encoding="PCM_S", bits_per_sample=16)


def audition(root):
    from .studio_store import connect
    from .studio_preview import select_ready, ready_script
    from .narration_cache import private_cache
    from narration_service.backend import ChatterboxCPU, Narrator, check_audio
    if not os.getenv("STUDIO_D1_ID") or not os.getenv("STUDIO_D1_TOKEN"):
        raise ValueError("private store required")
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    store = connect()
    selected = select_ready(store, "lesson", exact_genre=True)
    if not selected:
        raise ValueError("exactly one approved lesson required")
    story_id, slot = selected
    script = ready_script(store, story_id, 1, slot)
    text = excerpt([s["narration"] for s in script["shots"]])
    os.environ["STUDIO_NARRATION_SCOPE"] = story_id + ":1"
    cache = private_cache()
    shared = None
    started = time.monotonic()
    manifest = {"story_id": story_id, "text": text, "word_count": len(words(text)),
                "voice": "existing Chatterbox stock Hindi; not an elderly voice",
                "candidates": {}}
    def factory(profile):
        nonlocal shared
        if shared is None:
            shared = ChatterboxCPU()
        return Narrator(ProfileBackend(shared, profile))
    with cache.locked():
        for tag, profile in PROFILES.items():
            if time.monotonic() - started > 25 * 60:
                break
            session = LocalSession(slot, "lesson", cache, factory=lambda p=profile: factory(p))
            session.tempo = profile["tempo"]
            session.style = style_key(profile)
            session.preflight([text])
            raw = session.segment(text)
            tmp = root / (tag + ".partial.wav")
            tmp.write_bytes(raw)
            trim_edges(tmp)
            seconds = check_audio(tmp)
            validate_wav(tmp.read_bytes())
            tmp.replace(root / (tag + ".wav"))
            manifest["candidates"][tag] = dict(profile, seconds=round(seconds, 2),
                intended_words_per_minute=round(len(words(text))*60/seconds),
                cached=bool(session.hits))
            (root/"manifest.partial.json").write_text(json.dumps(manifest, ensure_ascii=False), encoding="utf-8")
            (root/"manifest.partial.json").replace(root/"manifest.json")
    if len(manifest["candidates"]) != len(PROFILES):
        raise ValueError("incomplete audition")
    print("Private performance candidates generated.")


def verify(root, model_path):
    from faster_whisper import WhisperModel
    report = json.loads((root/"manifest.json").read_text(encoding="utf-8"))
    model = WhisperModel(str(model_path), device="cpu", compute_type="int8",
                         cpu_threads=4, local_files_only=True)
    for tag, candidate in report["candidates"].items():
        segments, _ = model.transcribe(str(root/(tag+".wav")), language="hi",
            beam_size=3, vad_filter=False, condition_on_previous_text=False)
        heard = " ".join(s.text for s in segments)
        diff = edits(report["text"], heard)
        candidate.update(recognized=heard, possible_differences=diff,
                         indicative_wer=round(len(diff)/max(1,report["word_count"]),3))
    report.update(status="OWNER_LISTENING_REQUIRED", asr_revision=ASR_REVISION,
                  limitation="ASR is advisory. Intended WPM assumes all words were spoken. No guarantee of emotional delivery, pronunciation or age. Same existing stock voice; final Dadi casting pending.")
    tmp = root/"report.partial.json"
    tmp.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
    tmp.replace(root/"report.json")
    print("Private ASR comparison complete.")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("mode", choices=["audition","verify"])
    p.add_argument("root",type=Path)
    p.add_argument("--model",type=Path)
    a = p.parse_args()
    try:
        if a.mode == "audition":
            audition(a.root)
        else:
            verify(a.root,a.model)
    except Exception as exc:
        print("Private narration audition held: "+type(exc).__name__)
        raise SystemExit(1) from None


if __name__ == "__main__":
    main()
