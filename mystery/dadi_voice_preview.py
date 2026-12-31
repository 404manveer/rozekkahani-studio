"""Consented private speaker-reference audition; no publishing or production use."""
import argparse
import base64
import binascii
import json
import os
from pathlib import Path
import subprocess
import time
from contextlib import redirect_stdout, redirect_stderr

from .connected_voice_preview import edits, words, ASR_REVISION
from .narrator_direction_preview import excerpt, ProfileBackend
from .independent_narration import stretch, validate_wav
from .narration_timing import trim_edges

PROFILES = {
    "B": {"label":"Loving Dadi", "exaggeration":.60, "cfg":.35, "tempo":.86},
    "C": {"label":"Expressive Dadi", "exaggeration":.75, "cfg":.30, "tempo":.85},
    "D": {"label":"Mysterious Dadi", "exaggeration":.70, "cfg":.25, "tempo":.88},
}
SECRET_LIMIT = 48 * 1024


class ReferenceError(ValueError):
    """Fixed allow-listed diagnostic; never includes the reference or raw errors."""


def reference_bytes(encoded):
    # GitHub secret input may be a PowerShell line or a certutil-wrapped file.
    # Permit ASCII wrapping only; do not guess other encodings or recursively decode.
    if not encoded or not encoded.strip():
        raise ReferenceError("REFERENCE_MISSING")
    if len(encoded.encode("utf-8")) > SECRET_LIMIT:
        raise ReferenceError("REFERENCE_OVERSIZE")
    encoded=encoded.strip().lstrip("\ufeff").strip()
    if encoded.startswith("-----BEGIN CERTIFICATE-----") and encoded.endswith("-----END CERTIFICATE-----"):
        encoded=encoded[len("-----BEGIN CERTIFICATE-----"):-len("-----END CERTIFICATE-----")]
    encoded="".join(encoded.split())
    if not encoded:
        raise ReferenceError("REFERENCE_MISSING")
    try:
        raw=base64.b64decode(encoded,validate=True)
    except (ValueError,binascii.Error):
        raise ReferenceError("REFERENCE_INVALID_BASE64") from None
    if not raw.startswith(b"OggS"):
        raise ReferenceError("REFERENCE_NOT_OGG")
    return raw


def decode_reference(encoded,root):
    """Decode bounded, owner-configured voice; remove working copies on failure."""
    raw=reference_bytes(encoded)
    source=root/"reference.ogg"
    wav=root/"reference.wav"
    try:
        source.write_bytes(raw)
        try:
            subprocess.run(["ffmpeg","-nostdin","-v","error","-y","-f","ogg","-i",str(source),
                            "-t","16","-vn","-ac","1","-ar","24000","-c:a","pcm_s16le",
                            "-map_metadata","-1",str(wav)],check=True,timeout=20,
                           stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        except (subprocess.SubprocessError,OSError):
            raise ReferenceError("REFERENCE_CODEC_ERROR") from None
        try:
            duration=validate_wav(wav.read_bytes())
        except (ValueError,OSError):
            raise ReferenceError("REFERENCE_INVALID_WAV") from None
        if not 8 <= duration <= 15:
            raise ReferenceError("REFERENCE_DURATION")
        from narration_service.backend import check_audio
        try:
            check_audio(wav)
        except (ValueError,OSError):
            raise ReferenceError("REFERENCE_AUDIO_LEVEL") from None
        return wav
    except Exception:
        wav.unlink(missing_ok=True)
        raise
    finally:
        source.unlink(missing_ok=True)


def reference_preflight(root):
    root.mkdir(mode=0o700,parents=True,exist_ok=True)
    ref=decode_reference(os.environ.pop("DADI_VOICE_REFERENCE",""),root)
    ref.unlink(missing_ok=True)
    print("Private voice reference passed format, duration and level checks.")


def save_manifest(root, manifest):
    tmp=root/"manifest.partial.json"
    tmp.write_text(json.dumps(manifest,ensure_ascii=False),encoding="utf-8")
    tmp.replace(root/"manifest.json")


def audition(root):
    from .studio_store import connect
    from .studio_preview import select_ready, ready_script
    from .narration_cache import private_cache
    from narration_service.backend import ChatterboxCPU, Narrator, check_audio
    root.mkdir(mode=0o700,parents=True,exist_ok=True)
    if not os.getenv("STUDIO_D1_ID") or not os.getenv("STUDIO_D1_TOKEN"):
        raise ReferenceError("PRIVATE_STORE_CONFIG")
    # Remove secret from process environment before spawning FFmpeg/model code.
    encoded=os.environ.pop("DADI_VOICE_REFERENCE", "")
    ref=decode_reference(encoded,root)
    del encoded
    print("Private voice reference validated.")
    try:
        store=connect()
        selected=select_ready(store,"lesson",exact_genre=True)
        if not selected:
            raise ReferenceError("APPROVED_LESSON_UNAVAILABLE")
        story_id,slot=selected
        script=ready_script(store,story_id,1,slot)
        text=excerpt([s["narration"] for s in script["shots"]])
        os.environ["STUDIO_NARRATION_SCOPE"]=story_id+":1"
        cache=private_cache()
        print("Approved private passage selected.")
        started=time.monotonic()
        manifest={"story_id":story_id,"text":text,"word_count":len(words(text)),
                  "voice":"owner-authorized private Dadi reference; audition only",
                  "candidates":{}}
        # Reuse quota/lease only, not durable storage of a person's generated voice.
        with cache.locked():
            with open(os.devnull,"w") as quiet, redirect_stdout(quiet), redirect_stderr(quiet):
                shared=ChatterboxCPU()
                shared.model.prepare_conditionals(str(ref),exaggeration=.60)
            ref.unlink(missing_ok=True)
            print("Private speaker conditioning completed.")
            for tag,p in PROFILES.items():
                if time.monotonic()-started>25*60:
                    break
                cache.reserve_local()
                raw=root/(tag+".raw.wav")
                temp=root/(tag+".partial.wav")
                try:
                    with open(os.devnull,"w") as quiet, redirect_stdout(quiet), redirect_stderr(quiet):
                        Narrator(ProfileBackend(shared,p)).synthesize(text,"warm",raw)
                    stretch(raw,temp,p["tempo"])
                    trim_edges(temp)
                    seconds=check_audio(temp)
                    validate_wav(temp.read_bytes())
                    temp.replace(root/(tag+".wav"))
                    manifest["candidates"][tag]=dict(p,seconds=round(seconds,2),
                        intended_words_per_minute=round(len(words(text))*60/seconds))
                    save_manifest(root,manifest)
                finally:
                    raw.unlink(missing_ok=True)
                    temp.unlink(missing_ok=True)
        if set(manifest["candidates"])!=set(PROFILES):
            raise ReferenceError("AUDITION_INCOMPLETE")
        print("Private Dadi candidates generated.")
    finally:
        ref.unlink(missing_ok=True)


def verify(root,model_path):
    from faster_whisper import WhisperModel
    report=json.loads((root/"manifest.json").read_text(encoding="utf-8"))
    m=WhisperModel(str(model_path),device="cpu",compute_type="int8",
                   cpu_threads=4,local_files_only=True)
    for tag,c in report["candidates"].items():
        if tag not in PROFILES:
            raise ValueError("unknown sample")
        segments,_=m.transcribe(str(root/(tag+".wav")),language="hi",
                beam_size=3,vad_filter=False,condition_on_previous_text=False)
        heard=" ".join(s.text for s in segments)
        diff=edits(report["text"],heard)
        c.update(recognized=heard,possible_differences=diff,
                 indicative_wer=round(len(diff)/max(1,report["word_count"]),3))
    report.update(status="OWNER_LISTENING_REQUIRED",asr_revision=ASR_REVISION,
        limitation="ASR is advisory; owner must verify identity, pronunciation and expressive delivery. Intended WPM assumes every word was spoken. No production approval.")
    tmp=root/"report.partial.json"
    tmp.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
    tmp.replace(root/"report.json")
    print("Private Hindi ASR comparison completed.")


def main():
    p=argparse.ArgumentParser()
    p.add_argument("mode",choices=["check","audition","verify"])
    p.add_argument("root",type=Path)
    p.add_argument("--model",type=Path)
    a=p.parse_args()
    try:
        if a.mode=="check":
            reference_preflight(a.root)
        elif a.mode=="audition":
            audition(a.root)
        else:
            verify(a.root,a.model)
    except Exception as exc:
        # Only our fixed codes are safe to print or send; arbitrary errors are not.
        code=str(exc) if isinstance(exc,ReferenceError) else (
            "AUDITION_ERROR" if a.mode=="audition" else
            "REFERENCE_CHECK_ERROR" if a.mode=="check" else "ASR_ERROR")
        if a.mode!="verify":
            a.root.mkdir(mode=0o700,parents=True,exist_ok=True)
            (a.root/"status.txt").write_text(code,encoding="ascii")
        print("Private Dadi audition held: "+code)
        raise SystemExit(1) from None


if __name__=="__main__":
    main()
