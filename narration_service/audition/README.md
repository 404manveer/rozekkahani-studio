# Private Hindi voice lab

Owner-only experiment, not the production narrator. There is no posting path. The previous Dadi reference is never fetched, and model weights and speech are not committed. The owner must separately revoke the obsolete Actions secret; the lab never reads it.

## Candidates
| Engine | Casting/control | Runtime | Access |
| --- | --- | --- | --- |
| [VoxCPM2](https://huggingface.co/openbmb/VoxCPM2) | synthetic voice design and reference conditioning; style directions | CPU trial, optional CUDA | open download |
| [Kitten TTS 2 Mini](https://huggingface.co/KittenML/kitten-tts-2-mini) | Priya and Ananya Hindi presets, speed 0.90; no age or explicit emotion control | ONNX INT8 CPU, 82.7 MB graph | Apache-2.0 model and voice packs |
| [Pocket Hindi](https://huggingface.co/saryps-labs/pocket-tts-hindi) | reference conditioning, Hindi community checkpoint; no explicit emotion control | CPU | open download; confirm checkpoint rights before production |
| [IndicF5](https://huggingface.co/ai4bharat/IndicF5) | reference audio plus its exact transcript | CPU trial, optional CUDA | gated; accept terms |
| [Indic Parler](https://huggingface.co/ai4bharat/indic-parler-tts) | Divya preset and description prompt | CPU trial, optional CUDA | gated; accept terms |
| Existing Chatterbox | rejected quality baseline | CPU/CUDA | intentionally not reused with old voice |

The upstream Indic Parler card recommends newer Indic-Speak; evaluate it next after checking independent hosting, weight license and API. Explicitly test each shortlisted candidate, not every public TTS implementation. No engine is automatically approved for commercial production. Check exact revisions and model/voice rights before monetizing.

## Design
Single responsibility: contracts, approved read-only source, download/provenance, model adapters, orchestration and private delivery. Open/closed: add a backend and entry to the registry instead of changing story writing. Dependency inversion: runner consumes the Backend protocol; SDK installation and device choice remain outside. A failed backend does not replace another. Each engine has a separate venv; weights removed after use. Kitten is tested first for early results and may provide a fresh synthetic preset anchor. VoxCPM2 replaces that anchor only after successfully designing and validating a new fictional voice; if its design fails the Kitten anchor remains. Presets do not use that anchor themselves. All candidates compare the same excerpts; unavailable genres are reported rather than fabricated. Audio checks reject invalid WAVs; clips need owner listening.

## Private run
Actions > Private Hindi voice lab > Run workflow, experiment/shared-story-studio branch. Uses existing D1 read-only selection and owner Telegram delivery. Each ready story must pass current preview checks; the lab writes nothing to D1. If gated access blocks IndicF5/Parler, accept their model terms with a Hugging Face account, create a free read token, and set Actions secret VOICE_LAB_HF_TOKEN locally. Never paste the token into chat.

## Owner Windows PC (RTX 3050)
Start with free GitHub-hosted CPU tests; for larger models, use a separate local Python 3.11 environment, not the system Python 3.14. Check CUDA/VRAM with `nvidia-smi`; RTX 3050 VRAM variants differ. Install supported PyTorch CUDA wheels per upstream instructions. Do not register a self-hosted runner on a public repo. Use a local private source manifest containing a reference object and samples array (each item has style and text); source must be owner-approved Hindi prose, with a different anchor excerpt. Keep outside Git. CLI:
```powershell
py -3.11 -m venv .venv-voice
.\.venv-voice\Scripts\python.exe -m pip install kittenml==0.9.9 soundfile
.\.venv-voice\Scripts\python.exe -m narration_service.audition download kitten-mini "$env:TEMP\voice-kitten-model"
.\.venv-voice\Scripts\python.exe -m narration_service.audition run kitten-mini "$env:TEMP\voice-results" "$env:TEMP\private-source.json" "$env:TEMP\voice-kitten-model"
```
Other adapters use the dependency commands in the private workflow; CUDA-capable adapters accept --device cuda after a compatible torch installation. GPU feasibility and real inference are unverified. Use separate output folders for reruns.

## Listening gate
Rate 1–5: correct Hindi/full words, believable Dadi, natural flow, emotion, unhurried delivery, clean audio. Reject missing words, distracting noise, or unstable speaker identity. Select by listening first, latency/resource use second. Retest a full episode with the selected voice and exact approved script before any production integration. Local WAV structure and levels do not prove naturalness; no made-up reviewer scores.

## Quick follow-up audition
After the owner liked both Kitten presets, the workflow was changed to test one approved paragraph per remaining engine. A fresh Kitten preset is synthesized only as a private reference; no duplicate Kitten sample is sent. Pocket runs first, IndicF5 and Parler next, then VoxCPM2 last (15-minute synthesis cap). Each model sends a private sample or hold notice immediately; the final step retries undelivered files. A newer run supersedes an older private audition. For full episode evaluation use the selected backend on the local PC after the owner chooses a voice. Quick audio quality is not full episode approval.

## Ananya full-story audition
The owner selected Ananya (clear, loud voice). The exact tested model revision is now pinned. Run **Private Ananya full story** on experiment/shared-story-studio. It reads a complete approved one-part morning story, keeps every word, synthesizes once at 0.90 speed, and delivers A (untrimmed connected narration) and B (gentle edge and long exact-zero gap cleanup). No gain/pitch modification. Optional local Hindi ASR follows delivery. No production voice change until owner approves the full sample. The completed multi-model run confirmed both gated Indic downloads returned GatedRepoError; Pocket and Vox yielded samples.

## C: expressive audition
The owner chose A and requested more purposeful emphasis and gentle delivery. The private expressive workflow uses the same pinned Ananya casting, original pacing and exact approved prose, and local Hindi ASR words/timing. Only exact high-confidence lexical cues are eligible for smooth bounded gain (up to +1.8 dB or -1.4 dB, with headroom protection). It preserves pitch and duration, intentionally does not manufacture emotion by random processing, and holds if no reliable cue exists. The private cue report explains which words were edited. Voice expression beyond these dynamics requires a better-supported control or separate experiment; C is not approved until listened to.

Runtime recovery: first C run failed after speech synthesis with TypeError. CPU word-alignment runtime is bounded to faster-whisper 1.2.1, CTranslate2 4.6.0, NumPy 1.26.4. Metadata is converted to serializable Python floats and invalid timings/confidence are ineligible. Diagnostics show only exception type/known code and basename/line/function, never private words. Exact prior failure line remains unverified until live retry. Approved A remains the baseline.

Decoder recovery: run 53144280837 located the TypeError in faster-whisper's file decoding (`audio.py` / PyAV `open`). The expression path now supplies a validated 16 kHz float32 NumPy waveform using SciPy polyphase resampling. This conversion is only for alignment; delivery still uses the original full-quality WAV. No relaxation of cue confidence or coverage. Live C still needs verification.

## D: native connected-phrase performance
C's final run reached recognition but yielded `NO_RELIABLY_ALIGNED_CUES`. D avoids this dependency instead of loosening alignment. The same approved Ananya model reads the exact original connected groups at native speed selected for gentle, urgent/contrast, curious, warm or neutral delivery (0.86–0.94). The director uses explicit cues or narrative position and keeps direction continuous across a mid-sentence boundary. Small headroom-protected dynamics are applied to the whole phrase, not arbitrarily timed words. No pitch shift, ASR requirement, artificial gap or rewrite. Delivery includes a private report of actual directions, speed and measured duration. This is only a conservative heuristic, not an expressive model; user listening is required. A remains the approved baseline.
