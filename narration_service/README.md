# Independent Hindi TTS pilot

This is a reusable local inference process, not a public web API. The experiment uses Chatterbox Multilingual 0.1.7 (MIT; see https://github.com/resemble-ai/chatterbox and https://huggingface.co/ResembleAI/chatterbox). The public downloadable weights are loaded on CPU. No Gemini, Groq, Claude, Cloudflare inference or paid TTS requests are made. The model is not fine-tuned or cloned. Its stock voice is not yet approved.

## Run on a CPU machine

Use Python 3.11, in a virtual environment.

```sh
python -m pip install torch==2.6.0 torchaudio==2.6.0 --index-url https://download.pytorch.org/whl/cpu
python -m pip install -r narration_service/requirements.txt
python -m unittest narration_service.test_backend -v
python -m narration_service --out /tmp/voice-pilot
```

The benchmark generates two short versions of the same diagnostic phrase (warm and suspense). For private inputs, use `--text-file PATH --mode warm`; the file must contain a short UTF-8 Hindi segment, maximum 220 characters. Keep private text/audio outside Git. We validate format, duration, RMS, clipping and completeness; these checks cannot prove intelligibility, naturalness, pronunciation or emotion.

The branch-specific pilot workflow runs on a standard GitHub-hosted CPU runner with a bounded timeout. It sends only validated sample WAVs to the owner's Telegram using existing secrets and removes temporary audio. It writes no D1 data, changes no production configuration and does not generate/post a reel. A GitHub runner is ephemeral; it is not an always-on server. Verify effective runner cost/free allowance and measure actual speed before planning daily use.

## Acceptance gates before integration

- Listen to both samples; owner approves the voice, Hindi pronunciation, pacing and emotions. A female narrator is desired but the stock voice may not meet that requirement.
- Pin the model snapshot and dependency transitive versions, verify licenses, measure cold/warm CPU time and memory, and test complete segments and safe sentence grouping. Do not assume numerical determinism across hardware.
- Preserve exact story text, segment at natural pauses (never rewrite the story to fit speech), retain one voice across segments, measure audio durations and check joins.
- Integrate only after approval with the existing private audio checkpoints, provider quotas, pause/resume, and Telegram-only reel review. Keep the existing Gacrux route available as rollback and keep all publishing disabled until owner approval.
