"""App-level contracts: no heavyweight inference imports or network calls."""
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol
import re

STYLES = {
    "motivation": "warm and hopeful, quietly encouraging, natural unhurried storytelling",
    "lesson": "warm, patient and expressive storytelling, gently curious, natural unhurried speech",
    "emotional": "tender and reflective, restrained heartfelt emotion, natural unhurried storytelling",
    "horror": "quiet unease, gradual tension, controlled delivery without shouting or rushing",
    "suspense": "controlled tension, slow build, conversational and clearly articulated",
    "mystery": "curious, measured suspense, meaningful pauses, conversational delivery",
}
PERSONA = ("An original elderly Indian woman, native Hindi speaker, warm lower-pitched "
           "grandmotherly voice, clearly articulated words, expressive but unhurried, "
           "intimate storytelling, clean close microphone, no background sound")
MAX_CHARS = 220

@dataclass(frozen=True)
class Sample:
    style: str
    text: str

    def __post_init__(self):
        if self.style not in STYLES or not isinstance(self.text,str) or not 1 <= len(self.text) <= MAX_CHARS:
            raise ValueError("INVALID_SAMPLE")
        if not re.search(r"[\u0900-\u097f]", self.text) or self.text != " ".join(self.text.split()):
            raise ValueError("INVALID_HINDI_TEXT")
        if any(ord(c)<32 for c in self.text):
            raise ValueError("INVALID_HINDI_TEXT")

@dataclass(frozen=True)
class Reference:
    wav: Path
    text: str

class Backend(Protocol):
    """One model/one environment. Speech-only output, no publishing."""
    name: str
    reference_mode: str  # design, preset, clone
    style_control: bool
    def synthesize(self, sample: Sample, output: Path, reference: Reference | None) -> None: ...
