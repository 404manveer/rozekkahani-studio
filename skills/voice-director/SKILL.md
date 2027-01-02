---
name: voice-director
description: Direct natural Hindi Dadi narration, safely compare local TTS providers and validate speech before any video or publication.
---
# Voice director
- Read the audition guide and latest README. No paid service, old rejected reference, real person's unauthorized voice, or private text in Git.
- Use the exact approved prose. Narration pace and visual shot duration are different responsibilities; do not shorten the story to fit an arbitrary visual scene.
- Dadi should sound like a warm older Hindi-speaking storyteller, not a rushed announcer. Emotion and a natural pause must fit the meaning, and words must be clear.
- Compare identical approved excerpts, no music, no added dramatic sound. Use private model-labelled speech and reports. Prefer stable voice identity within the episode.
- Score pronunciation/completeness, naturalness, emotion, pace, noise, and voice fit by listening. Waveform validation cannot establish any of these alone. ASR is advisory, never proof.
- Keep the renderer and production voice unchanged until the owner approves a full connected episode. A provider outage is not permission to select a different narrator silently.
- Keep provider SDKs in isolated environment adapters. Store only code and rules in Git; no weights, reference audio, embeddings, private excerpts or audio artifacts.

- Owner casting choice (1 Jan 2027): Kitten TTS 2 Mini Hindi Ananya, INT8 CPU, speed 0.90, model revision 8e89ae2a718ee4bb893c67d67657e520e6112faf. This is the selected candidate, not production approval until the complete connected audition is accepted. Prefer gentle deterministic pause correction; do not change gain, pitch, speaker or story to force fit.

- Owner preferred original A over cleaned B. Keep natural pauses. For emphasis or gentleness, only experiment with contextual, confidently aligned cues and bounded smooth local dynamics; loudness alone is not emotion. Do not add random pitch modulation or rewrite words. Confirm real listening before changing the accepted baseline.

- Word-aligned C experimental gate yielded no trusted edits in real audio. Do not lower safety checks just to deliver. Prefer native model speed on connected thoughts with explicit semantic cues and narrative structure; keep a continuous thought at the same rate. This is heuristic phrase-level direction, not word-level emotional acting. Only use an accepted voice profile after owner review.

- Quality first (owner, 2 Jan 2027): prefer the highest-quality feasible decoder; do not silently select compressed audio for speed or footprint. Check below-full-scale flat peaks as well as PCM clipping. For the private Kitten Ternary experiment, use the stock flow and the pinned SDK's guarded pre-PCM waveform with one attenuation-only story-wide gain and -3 dBFS peak headroom. Reject saturation; attenuation after clipping cannot repair lost peaks. Listen to full character conversations, not isolated lines, before adopting a voice. No change to approved production voice without owner listening.

- Owner accepted the high-quality Kitten default decoder baseline at 98% (2 Jan 2027). Keep that exact candidate available. Only subtle, semantic emphasis and tender phrase dynamics remain to refine; avoid random gain/pitch/tempo or a fresh voice overhaul. Native emphasis is beta, so human listening is mandatory. Character-to-character dialogue and stable distinct cast voices are a separate next audition.

- Owner approved the refined full-story audition from run 53264349726. Keep the high-quality default decoder, guarded waveform and subtle native emphasis/phrase softening as our accepted reference. Next: full private character-to-character dialogue with stable distinct voices and minimal narration; do not automatically publish or replace production.

- Private full character story: narrator retains accepted Ternary default settings; a/b cast distinct native Hindi voices Ananya/Priya on Mini float32 Torch as candidates. Explicit private speaker/feeling labels; dialogue-majority and exact text validation. Mini has native speed rather than native emotion tags, so do not claim true emotion or change voices without listening. Keep actual speaker timings for later lip-sync; no open posting or review.
