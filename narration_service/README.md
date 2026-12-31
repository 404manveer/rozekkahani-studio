# Independent Hindi narration
The 31 Dec private CPU pilot (run 52990360181) generated two real WAVs and Telegram accepted both. Owner approved warm and suspense, requesting slightly slower suspense. Warm is unchanged; proposed pitch-preserving tempo is 0.90 horror, 0.92 suspense/psychological and 0.95 mystery/interactive. The actual slower voice and full-reel output still require owner inspection.

Chatterbox Multilingual 0.1.7 runs locally on Python 3.11 and CPU PyTorch 2.6.0, using the stock Hindi voice (no cloning). Model: https://huggingface.co/ResembleAI/chatterbox (MIT). Snapshot is pinned in download.py, and constraints.txt captures the versions installed by the successful pilot. The pilot used the model's then-current main revision, so byte-identical weights are not independently guaranteed; the pin must be revalidated by the real preview.

```sh
python -m pip install -c narration_service/constraints.txt torch==2.6.0 torchaudio==2.6.0 --index-url https://download.pytorch.org/whl/cpu
python -m pip install -c narration_service/constraints.txt -r narration_service/requirements.txt
python -m narration_service.download
python -m unittest narration_service.test_backend
python -m narration_service --out /tmp/voice-pilot
```

The download is public weights only, no speech inference endpoint. Private preparation uses a separate virtual environment and offline model load. CPU synthesis, silence/clipping/PCM validation, atempo and pause-aware word-safe splitting precede visual generation. Each segment uses the existing private D1 clip checkpoint, keyed by exact segment, slot, scope, fixed model, stock voice and tempo. No audio is in Git or artifacts. Local CPU generation has a 32-new-segment/35-minute soft pre-call budget and a 64-new-segment UTC-day cap; the job timeout is the final hard limit. Storage/lease/data/duration errors hold rather than silently substituting a voice.

Gacrux is a whole-narrator-track fallback only on local installation/inference failure; no mixed narrator providers within an episode. Existing free-tier caps and cooldowns still apply. Previously saved local clips remain reusable. Existing evening character-dialogue Kokoro voices remain unchanged. Morning approved punctuation is restored from the private export; no approved wording is rewritten. Exact text inputs do not prove the model actually pronounced every word; owner listening remains mandatory.

The shared private preview is the only integration changed. Do not change the production scheduler, publishing, or permanent outro until the owner approves a full video. The earlier short pilot measured ~10x realtime CPU; use free standard runners with bounded time, not an always-on service. No paid inference, paid runners, extra keys, or new database.
