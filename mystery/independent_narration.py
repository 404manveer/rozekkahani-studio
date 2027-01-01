"""Owner-only approved Chatterbox narrator, whole-track Gacrux fallback.

No story writing, publishing, or voice cloning. Keep all successful segments in
the existing D1 checkpoint. Only local inference failures can select fallback.
"""
import argparse
from contextlib import redirect_stdout, redirect_stderr
import hashlib
import io
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import time
import wave

from .gacrux import (Session, VoiceUnavailable, safe_cache_error, validate_wav,
                     prepare_morning, report_failure)
from .narration_cache import private_cache

MODEL = "chatterbox-0.1.7-v2-5bb1f6ee58e50c3b8d408bc82a6d3740c2db6e18"
MAX_SEGMENTS = 32
MAX_SECONDS = 2100
CHARS = 220
TEMPO = {"horror": .90, "mystery": .95, "suspense": .92,
         "psychological": .92, "interactive": .95}
VOICE = "stock-hi-seed42"


class LocalUnavailable(VoiceUnavailable):
    pass


def direction(slot, genre):
    if slot == "morning":
        return "warm", 1.0
    if slot == "evening":
        return "suspense", TEMPO.get(genre, .92)
    raise VoiceUnavailable("unknown narration slot")


def split_word_safe(text):
    """Prefer sentence/clause boundaries, no dropped/reordered words."""
    if not isinstance(text, str) or not text.strip():
        raise VoiceUnavailable("empty narration")
    words = text.split()
    if any(len(w) > CHARS for w in words):
        raise VoiceUnavailable("narration contains an oversized word")
    parts = []
    while words:
        n = 0
        size = -1
        for w in words:
            if size + len(w) + 1 > CHARS:
                break
            size += len(w) + 1
            n += 1
        if n < len(words):
            cuts = [i for i in range(1, n+1)
                    if words[i-1][-1] in "।.!?;,:…" and i >= max(1,n//2)]
            if cuts:
                n = cuts[-1]
        parts.append(" ".join(words[:n]))
        words = words[n:]
    return parts


def join_pcm(clips, delay=.12):
    dest = io.BytesIO()
    with wave.open(dest, "wb") as out:
        out.setnchannels(1); out.setsampwidth(2)
        for i, raw in enumerate(clips):
            validate_wav(raw)
            with wave.open(io.BytesIO(raw), "rb") as w:
                if i == 0:
                    rate = w.getframerate()
                    out.setframerate(rate)
                elif rate != w.getframerate():
                    raise VoiceUnavailable("inconsistent local sample rate")
                else:
                    out.writeframes(b"\0" * (round(delay*rate)*2))
                out.writeframes(w.readframes(w.getnframes()))
    raw = dest.getvalue()
    try:
        validate_wav(raw)
    except ValueError:
        raise VoiceUnavailable("joined clip exceeds allowed narration duration") from None
    return raw


def stretch(source, target, tempo):
    # FFmpeg atempo preserves pitch rather than resampling sample rate.
    subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-i", str(source),
                    "-af", f"atempo={tempo:.2f}", "-ac", "1", "-c:a", "pcm_s16le",
                    str(target)], check=True, timeout=60,
                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


class LocalSession:
    provider = "independent"
    def __init__(self, slot, genre, cache, factory=None, clock=time.monotonic):
        self.slot, self.cache, self.clock = slot, cache, clock
        self.mode, self.tempo = direction(slot, genre)
        self.style = f"{self.mode}:tempo={self.tempo}:v1-split220"
        self.factory = factory
        self.narrator = None
        self.calls = self.hits = 0
        self.start = clock()

    def key(self, text):
        return self.cache.key(self.slot, MODEL, VOICE, self.style, text)

    def preflight(self, texts):
        if not texts:
            raise VoiceUnavailable("empty narration")
        segments = {p for t in texts for p in split_word_safe(t)}
        try:
            missing = sum(not self.cache.has(self.key(p)) for p in segments)
        except Exception as exc:
            raise safe_cache_error(exc) from None
        if self.calls + missing > MAX_SEGMENTS:
            raise VoiceUnavailable("episode exceeds private local speech segment cap")

    def segment(self, text):
        key = self.key(text)
        try:
            data = self.cache.get(key)
            if data is not None:
                validate_wav(data)
                self.hits += 1
                return data
        except Exception as exc:
            raise safe_cache_error(exc) from None
        if self.clock()-self.start > MAX_SECONDS:
            raise VoiceUnavailable("private local speech compute time allowance reached")
        if self.calls >= MAX_SEGMENTS:
            raise VoiceUnavailable("private local speech segment allowance reached")
        try:
            self.cache.reserve_local()
        except Exception as exc:
            raise safe_cache_error(exc) from None
        self.calls += 1
        try:
            from narration_service.backend import Narrator, check_audio
            with open(os.devnull, "w") as quiet, redirect_stdout(quiet), redirect_stderr(quiet):
                if self.narrator is None:
                    self.narrator = (self.factory or Narrator)()
            with tempfile.TemporaryDirectory() as d:
                raw_path = Path(d)/"raw.wav"
                with open(os.devnull, "w") as quiet, redirect_stdout(quiet), redirect_stderr(quiet):
                    self.narrator.synthesize(text, self.mode, raw_path)
                output = raw_path
                if self.tempo != 1:
                    output = Path(d)/"slower.wav"
                    stretch(raw_path, output, self.tempo)
                check_audio(output)
                data = output.read_bytes()
                validate_wav(data)
        except Exception as exc:
            raise LocalUnavailable("independent voice unavailable (" + type(exc).__name__ + ")") from None
        try:
            self.cache.save(key, data)
        except Exception as exc:
            raise safe_cache_error(exc) from None
        return data

    def speak(self, text, path):
        self.preflight([text])
        parts = [self.segment(p) for p in split_word_safe(text)]
        Path(path).write_bytes(parts[0] if len(parts) == 1 else join_pcm(parts))


def narrator_lines(story):
    if story.get("custom"):
        raise VoiceUnavailable("custom evening renderer cannot use independent voice")
    types = {n:c["type"] for n,c in story["cast"].items()}
    return [v["text"] for s in story["shots"] for v in s["voices"]
            if types.get(v["who"], "narrator") == "narrator"]


def digest(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def prepare_evening(path, session, provider):
    story = json.loads(Path(path).read_text(encoding="utf-8"))
    texts = narrator_lines(story)
    session.preflight(texts)
    folder = Path(path).parent / ("speech-" + provider)
    folder.mkdir(exist_ok=True)
    entries = {}
    for text in dict.fromkeys(texts):
        name = digest(text) + ".wav"
        session.speak(text, folder/name)
        entries[digest(text)] = name
    manifest = Path(path).parent/"prepared-narration.json"
    tmp = manifest.with_suffix(".tmp")
    tmp.write_text(json.dumps({"provider":provider,"folder":folder.name,"clips":entries}))
    tmp.replace(manifest)
    print(f"Narration ready: {len(texts)} clips; provider={provider}; {session.calls} new segments; {session.hits} hits")


class PreparedSession:
    """Evening renderer only reads validated, exact-text private audio."""
    def __init__(self, story_path):
        root = Path(story_path).parent
        self.root = root
        self.manifest = json.loads((root/"prepared-narration.json").read_text())
        provider = self.manifest["provider"]
        if provider not in ("independent","gacrux","ananya") or self.manifest["folder"] != "speech-"+provider:
            raise VoiceUnavailable("invalid prepared speech provider")

    def raw(self,text):
        key = digest(text)
        if self.manifest["clips"].get(key) != key+".wav":
            raise VoiceUnavailable("prepared narration does not match approved text")
        raw = (self.root/self.manifest["folder"]/(key+".wav")).read_bytes()
        validate_wav(raw)
        return raw

    def preflight(self,texts):
        for text in texts:
            self.raw(text)

    def speak(self,text,path):
        Path(path).write_bytes(self.raw(text))


class CleanedSession:
    """Clean private render copies only; leave raw provider checkpoints reusable."""
    def __init__(self, session):
        self.session = session
        self.reports = []

    @property
    def calls(self):
        return self.session.calls

    @property
    def hits(self):
        return self.session.hits

    def preflight(self, texts):
        return self.session.preflight(texts)

    def speak(self, text, path):
        from .narration_cleanup import clean
        path = Path(path)
        with tempfile.TemporaryDirectory(dir=path.parent) as d:
            raw = Path(d)/"raw.wav"
            cooked = Path(d)/"clean.wav"
            self.session.speak(text, raw)
            try:
                report = clean(raw, cooked)
                validate_wav(cooked.read_bytes())
            except Exception:
                # This is not a provider failure: do not spend quota on fallback.
                raise VoiceUnavailable("private narration cleanup held; cached audio preserved") from None
            cooked.replace(path)
            self.reports.append(report)


def run_track(slot, path, session, provider):
    if provider != "ananya":
        session = CleanedSession(session)
    if slot == "morning":
        prepare_morning(path, session, provider=provider)
    else:
        prepare_evening(path, session, provider)
    if provider == "ananya":
        return
    print(f"Narration cleanup: {len(session.reports)} clips processed; "
          f"{sum(r['tail_status']=='REVIEW_TAIL' for r in session.reports)} endings need listening.",
          flush=True)


class DadiMorningSession:
    """Authorized Dadi B voice for private morning render only; no voice cache."""
    def __init__(self, cache, narrator, clock=time.monotonic):
        self.cache,self.narrator,self.clock=cache,narrator,clock
        self.calls,self.hits=0,0
        self.start=clock()

    def preflight(self,texts):
        if not texts or any(not t.strip() or len(t)>CHARS for t in texts):
            raise VoiceUnavailable("invalid Dadi narration input")
        if self.calls+len(texts)>MAX_SEGMENTS:
            raise VoiceUnavailable("episode exceeds private local speech segment cap")

    def speak(self,text,path):
        from .dadi_voice_preview import PROFILES
        from narration_service.backend import check_audio
        self.preflight([text])
        if self.clock()-self.start>MAX_SECONDS:
            raise VoiceUnavailable("private Dadi compute time allowance reached")
        try:
            self.cache.reserve_local()
        except Exception as exc:
            raise safe_cache_error(exc) from None
        self.calls+=1
        with tempfile.TemporaryDirectory() as d:
            raw=Path(d)/"raw.wav"
            out=Path(d)/"paced.wav"
            try:
                with open(os.devnull,"w") as quiet,redirect_stdout(quiet),redirect_stderr(quiet):
                    self.narrator.synthesize(text,"warm",raw)
                stretch(raw,out,PROFILES["B"]["tempo"])
                check_audio(out)
                validate_wav(out.read_bytes())
                Path(path).write_bytes(out.read_bytes())
            except Exception:
                raise VoiceUnavailable("private Dadi B synthesis held; no automatic voice switch") from None


def prepare_dadi_morning(path,cache,local_ready):
    """Use the already approved voice and keep the reference in private temp files."""
    if not local_ready:
        raise VoiceUnavailable("private Dadi CPU installation unavailable")
    from .dadi_voice_preview import decode_reference, PROFILES
    from .narrator_direction_preview import ProfileBackend
    from narration_service.backend import ChatterboxCPU, Narrator
    with tempfile.TemporaryDirectory() as d:
        try:
            ref=decode_reference(os.environ.pop("DADI_VOICE_REFERENCE",""),Path(d))
            with open(os.devnull,"w") as quiet,redirect_stdout(quiet),redirect_stderr(quiet):
                shared=ChatterboxCPU()
                shared.model.prepare_conditionals(str(ref),exaggeration=PROFILES["B"]["exaggeration"])
            ref.unlink()
            session=DadiMorningSession(cache,Narrator(ProfileBackend(shared,PROFILES["B"])))
        except Exception:
            raise VoiceUnavailable("private Dadi reference or model held; no automatic voice switch") from None
        run_track("morning",path,session,"dadi")
    return "dadi"


def prepare(slot, path, genre, cache, local_ready=True, primary="independent",
            local_factory=LocalSession, fallback_factory=Session):
    # Success is atomic at the track level. Never mix local and fallback voices.
    if primary == "ananya":
        if not local_ready:
            raise VoiceUnavailable("Ananya installation unavailable; no voice switch")
        from .ananya_narration import AnanyaSession
        run_track(slot,path,AnanyaSession(slot,genre,cache),"ananya")
        return "ananya"
    if primary == "dadi":
        if slot != "morning":
            raise VoiceUnavailable("private Dadi renderer trial is morning only")
        return prepare_dadi_morning(path,cache,local_ready)
    if primary == "independent":
        try:
            if not local_ready:
                raise LocalUnavailable("independent voice install unavailable")
            run_track(slot,path,local_factory(slot,genre,cache),"independent")
            return "independent"
        except LocalUnavailable as exc:
            print(str(exc) + "; evaluating whole-track Gacrux fallback", flush=True)
    elif primary != "gacrux":
        raise VoiceUnavailable("unknown narrator selection")
    try:
        run_track(slot,path,fallback_factory(slot,cache=cache),"gacrux")
    except VoiceUnavailable as exc:
        if primary == "independent":
            raise VoiceUnavailable("independent voice unavailable; Gacrux fallback held: "+str(exc)) from None
        raise
    return "gacrux"


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("slot",choices=["morning","evening"])
    parser.add_argument("path",type=Path)
    parser.add_argument("--primary",choices=["independent","gacrux","dadi","ananya"],default="independent")
    parser.add_argument("--metadata",type=Path)
    a=parser.parse_args()
    try:
        story=json.loads(a.path.read_text(encoding="utf-8"))
        meta=json.loads(a.metadata.read_text(encoding="utf-8")) if a.metadata else story
        # Morning conversion historically replaces the Hindi danda with a dot;
        # restore punctuation from the approved export, not a generated rewrite.
        if a.slot=="morning" and a.metadata:
            approved=[s["narration"] for s in meta["shots"]]
            rendered=[s["text"] for s in story["shots"]]
            if len(approved)!=len(rendered) or [t.replace("।",".") for t in approved]!=rendered:
                raise VoiceUnavailable("morning narration differs from approved export")
            for s,t in zip(story["shots"],approved):
                s["text"]=t
            story["preview_quality"]="tight-v1"
            tmp=a.path.with_suffix(".tmp")
            tmp.write_text(json.dumps(story,ensure_ascii=False))
            tmp.replace(a.path)
        c=private_cache()
        with c.locked():
            provider=prepare(a.slot,a.path,meta.get("genre"),c,
                             local_ready=os.getenv("STUDIO_LOCAL_READY")=="yes",primary=a.primary)
        print("Private narrator selected: "+provider,flush=True)
        if os.getenv("STUDIO_NARRATION_PROVIDER"):
            Path(os.environ["STUDIO_NARRATION_PROVIDER"]).write_text(provider)
    except VoiceUnavailable as exc:
        raise SystemExit(report_failure(exc)) from None
    except Exception:
        raise SystemExit(report_failure(VoiceUnavailable("private narration preparation failed; no further requests"))) from None


if __name__=="__main__":
    main()
